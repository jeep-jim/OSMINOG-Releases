#!/usr/bin/env python3
"""Read the selected Gecko license without modifying the original APK or omni.

The archive policy functions below are copied unchanged from the reviewed source
repository tools/receive-gecko-production.py (SHA256 94cffbd7473b703a8e9ad8ff813f9d78756a257174e298dd057f17b848664335).
Only bounded ZIP/optimized-omni readers are reused; there is no engine admission,
network, signing or publishing code in this module. A temporary standard directory
view preserves the original offsets and bytes and is removed after the read.
"""
import contextlib
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import tempfile
import time
import zipfile

MIB=1024**2
GIB=1024**3
MAX_ARCHIVE=2*GIB
MAX_OMNI=256*MIB
MAX_LICENSE_PAGE=2*MIB
RESERVE=512*MIB
CHUNK=MIB
REL_RE=re.compile(r"[A-Za-z0-9._/-]+\Z")
LICENSE_PAGE='chrome/toolkit/content/global/license.html'

class Budget:
    def __init__(self, seconds=60):
        self.end=time.monotonic()+seconds
    def check(self):
        require(time.monotonic()<self.end, 'license-read-budget-exhausted')


class Refusal(Exception):
    """Only fixed program-authored messages may enter public errors."""


def require(ok, code):
    if not ok:
        raise Refusal(code)


def integer(value, maximum=None, positive=True):
    return (type(value) is int and value >= (1 if positive else 0)
            and (maximum is None or value <= maximum))


def relative(value):
    return (isinstance(value, str) and len(value) <= 1024
            and REL_RE.fullmatch(value) is not None and not value.startswith("/")
            and all(p not in ("", ".", "..") for p in value.split("/")))


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink(), "regular-file-required")
    return info


def free_space(root, additional):
    require(shutil.disk_usage(root).free >= additional + RESERVE, "insufficient-free-space")


def zip_members(archive, maximum_files, maximum_total, maximum_member):
    items = archive.infolist()
    require(0 < len(items) <= maximum_files, "zip-entry-count")
    seen, files, total = set(), {}, 0
    for item in items:
        name = item.filename[:-1] if item.is_dir() else item.filename
        # '$' is legitimate in nested Java class names, and does not alter POSIX paths.
        require(item.orig_filename == item.filename and relative(name.replace("$", "_")), "unsafe-zip-name")
        require(name not in seen, "duplicate-zip-name")
        seen.add(name)
        mode = stat.S_IFMT(item.external_attr >> 16)
        require(mode in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG), "zip-special-file")
        require(not item.flag_bits & 1 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                "zip-encryption-or-compression")
        require(integer(item.file_size, maximum_member, False)
                and integer(item.compress_size, MAX_ARCHIVE, False), "zip-member-size")
        if item.is_dir():
            require(item.file_size == 0, "zip-directory-data")
            continue
        files[name] = item
        total += item.file_size
        require(total <= maximum_total, "zip-expanded-bound")
    for name in seen:
        require(not any(str(p) in files for p in PurePosixPath(name).parents if str(p) != "."),
                "zip-file-directory-conflict")
    return files, total


def open_zip(path, maximum_files):
    """Bound the central directory BEFORE zipfile constructs all ZipInfo objects."""
    size = regular(path).st_size
    require(22 <= size <= MAX_ARCHIVE, "zip-container-bound")
    with path.open("rb") as stream:
        start = max(0, size - 65557)
        stream.seek(start)
        tail = stream.read(65557)
        offset = tail.rfind(b"PK\x05\x06")
        require(offset >= 0 and offset + 22 <= len(tail), "zip-end-record")
        end = struct.unpack_from("<4s4H2LH", tail, offset)
        _, disk, central_disk, disk_count, count, central_size, central_offset, comment = end
        require(offset + 22 + comment == len(tail) and disk == central_disk == 0,
                "zip-multidisk-or-trailing-data")
        boundary = start + offset
        has_sentinel = 0xffff in (disk_count, count) or 0xffffffff in (central_size, central_offset)
        locator = b""
        if boundary >= 20:
            stream.seek(boundary - 20)
            locator = stream.read(20)
        # Python also honors a ZIP64 locator when the ordinary counters are not sentinels.
        if has_sentinel or locator.startswith(b"PK\x06\x07"):
            require(len(locator) == 20 and locator.startswith(b"PK\x06\x07"), "zip64-locator")
            magic, locator_disk, position, disks = struct.unpack("<4sLQL", locator)
            require(magic == b"PK\x06\x07" and locator_disk == 0 and disks == 1
                    and position <= boundary - 76, "zip64-locator")
            stream.seek(position)
            raw = stream.read(56)
            require(len(raw) == 56, "zip64-end-record")
            (magic, record_size, _, _, disk, central_disk, disk_count, count,
             central_size, central_offset) = struct.unpack("<4sQ2H2L4Q", raw)
            require(magic == b"PK\x06\x06" and record_size == 44
                    and position + record_size + 12 == boundary - 20
                    and disk == central_disk == 0, "zip64-end-record")
            require(all(old == sentinel or old == new for old, sentinel, new in
                        ((end[3], 0xffff, disk_count), (end[4], 0xffff, count),
                         (end[5], 0xffffffff, central_size), (end[6], 0xffffffff, central_offset))),
                    "zip64-counter-disagreement")
            boundary = position
        require(0 < count == disk_count <= maximum_files and 0 < central_size <= 32 * MIB
                and central_offset + central_size == boundary, "zip-central-directory-bound")
        stream.seek(central_offset)
        central = stream.read(central_size)
        require(len(central) == central_size, "zip-central-directory-truncated")
    cursor, actual_count = 0, 0
    while cursor < len(central):
        require(actual_count < maximum_files and cursor + 46 <= len(central)
                and central[cursor:cursor + 4] == b"PK\x01\x02", "zip-central-entry")
        name_size, extra_size, comment_size = struct.unpack_from("<3H", central, cursor + 28)
        require(0 < name_size <= 1024, "zip-central-name-bound")
        cursor += 46 + name_size + extra_size + comment_size
        require(cursor <= len(central), "zip-central-entry-truncated")
        actual_count += 1
    require(actual_count == count, "zip-central-count-mismatch")
    return zipfile.ZipFile(path)


@contextlib.contextmanager
def open_license_omni(path, work, budget):
    """Read Mozilla's optimized layout without weakening ordinary archive checks.

    Validate the original duplicated directory/EOCD and every local range before
    appending a temporary standard directory view for Python's zip reader.
    Original member offsets and bytes are retained; the view is never published.
    """
    size = regular(path).st_size
    require(22 <= size <= MAX_OMNI, "license-omni-container-bound")
    with path.open("rb") as stream:
        stream.seek(max(0, size - 65557))
        tail = stream.read(65557)
        offset = tail.rfind(b"PK\x05\x06")
        require(offset >= 0 and offset + 22 <= len(tail), "license-omni-end-record")
        end = struct.unpack_from("<4s4H2LH", tail, offset)
        end_at = size - len(tail) + offset
        require(offset + 22 + end[7] == len(tail), "license-omni-trailing-data")
        optimized = end[6] == 4 and end[6] + end[5] != end_at
        if not optimized:
            with open_zip(path, 20000) as archive:
                yield archive
            return
        require(end[1] == end[2] == 0 and end[3] == end[4]
                and 0 < end[4] <= 20000 and 0 < end[5] <= 16 * MIB and end[7] == 0,
                "license-omni-optimized-counts")
        lower, upper = 4 + end[5] + 22, end_at
        require(lower < upper, "license-omni-local-bounds")
        stream.seek(4 + end[5])
        require(stream.read(22) == struct.pack("<4s4H2LH", *end), "license-omni-end-copy")
        stream.seek(0)
        require(lower <= struct.unpack("<L", stream.read(4))[0] <= upper,
                "license-omni-preload-bound")
        stream.seek(upper - 20)
        require(stream.read(4) != b"PK\x06\x07", "license-omni-zip64-refused")
        stream.seek(4)
        central = stream.read(end[5])
        require(len(central) == end[5], "license-omni-central-truncated")
        cursor, expanded, ranges, mapping = 0, 0, [], []
        for _ in range(end[4]):
            budget.check()
            require(cursor + 46 <= len(central), "license-omni-central-entry")
            row = struct.unpack_from("<4s6H3L5H2L", central, cursor)
            (magic, _, needed, flags, method, _, _, crc, compressed, unpacked,
             name_size, extra_size, comment_size, disk, _, _, local_at) = row
            next_at = cursor + 46 + name_size + extra_size + comment_size
            require(magic == b"PK\x01\x02" and needed < 45 and disk == 0
                    and not flags & ~0x080E and method in (0, 8)
                    and 0 < name_size <= 1024 and next_at <= len(central)
                    and compressed <= MAX_OMNI and unpacked <= MAX_OMNI
                    and (method != 0 or compressed == unpacked), "license-omni-entry-policy")
            name = central[cursor + 46:cursor + 46 + name_size]
            extra = central[cursor + 46 + name_size:cursor + 46 + name_size + extra_size]
            position = 0
            while position < len(extra):
                require(position + 4 <= len(extra), "license-omni-extra-truncated")
                kind, length = struct.unpack_from("<HH", extra, position)
                require(kind != 1 and position + 4 + length <= len(extra), "license-omni-zip64-extra")
                position += 4 + length
            expanded += unpacked
            require(expanded <= 512 * MIB and lower <= local_at < upper,
                    "license-omni-expanded-or-offset")
            stream.seek(local_at)
            raw = stream.read(30)
            require(len(raw) == 30, "license-omni-local-truncated")
            local = struct.unpack("<4s5H3L2H", raw)
            require(local[0] == b"PK\x03\x04" and local[2] == flags and local[3] == method
                    and local[9] == name_size and local_at + 30 + name_size + local[10] <= upper,
                    "license-omni-local-header")
            require(stream.read(name_size) == name, "license-omni-local-name")
            extra = stream.read(local[10]); position = 0
            while position < len(extra):
                require(position + 4 <= len(extra), "license-omni-extra-truncated")
                kind, length = struct.unpack_from("<HH", extra, position)
                require(kind != 1 and position + 4 + length <= len(extra), "license-omni-zip64-extra")
                position += 4 + length
            data_end = local_at + 30 + name_size + local[10] + compressed
            require(data_end <= upper, "license-omni-data-range")
            if flags & 8:
                require(local[6] in (0, crc) and local[7] in (0, compressed)
                        and local[8] in (0, unpacked), "license-omni-descriptor-sizes")
                stream.seek(data_end)
                descriptor = stream.read(min(16, upper - data_end))
                expected = struct.pack("<3L", crc, compressed, unpacked)
                if descriptor.startswith(b"PK\x07\x08" + expected):
                    data_end += 16
                else:
                    require(descriptor.startswith(expected), "license-omni-descriptor")
                    data_end += 12
            else:
                require(local[6:9] == (crc, compressed, unpacked), "license-omni-local-sizes")
            ranges.append((local_at, data_end))
            mapping.append((local_at, unpacked, compressed))
            cursor = next_at
        require(cursor == len(central), "license-omni-central-tail")
        ranges.sort()
        require(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])), "license-omni-overlap")
    with tempfile.TemporaryDirectory(prefix="license-omni-view-", dir=work) as temporary:
        view = Path(temporary) / "omni.zip"
        free_space(work, size + len(central) + 22)
        with path.open("rb") as source, view.open("xb") as output:
            count = 0
            while chunk := source.read(CHUNK):
                budget.check(); count += len(chunk)
                require(count <= size, "license-omni-grew")
                output.write(chunk)
            require(count == size, "license-omni-truncated")
            output.write(central)
            adjusted = list(end); adjusted[6] = size
            output.write(struct.pack("<4s4H2LH", *adjusted))
        with open_zip(view, 20000) as archive:
            require([(i.header_offset, i.file_size, i.compress_size) for i in archive.infolist()] == mapping,
                    "license-omni-reader-mapping")
            yield archive


def verify_apk_license(apk, expected):
    require(type(expected) is dict and set(expected)=={'path','bytes','sha256'}
            and expected['path']==LICENSE_PAGE and integer(expected['bytes'],MAX_LICENSE_PAGE),
            'exact-full-license-record-required')
    budget=Budget()
    with tempfile.TemporaryDirectory(prefix='mouse63-test-license-',dir=os.environ.get('RUNNER_TEMP')) as temporary:
        work=Path(temporary)
        omni=work/'omni.ja'
        with zipfile.ZipFile(apk) as package:
            require(package.namelist().count('assets/omni.ja')==1,'exact-apk-omni-required')
            member=package.getinfo('assets/omni.ja')
            require(22<=member.file_size<=MAX_OMNI,'apk-omni-bound')
            free_space(work,member.file_size)
            with package.open(member) as source,omni.open('xb') as output:
                copied=0
                while chunk:=source.read(CHUNK):
                    budget.check();copied+=len(chunk)
                    require(copied<=member.file_size,'apk-omni-grew')
                    output.write(chunk)
            require(copied==member.file_size,'apk-omni-truncated')
        with open_license_omni(omni,work,budget) as archive:
            entries,_=zip_members(archive,20000,512*MIB,MAX_OMNI)
            require(LICENSE_PAGE in entries,'full-license-missing')
            page=entries[LICENSE_PAGE]
            require(page.file_size==expected['bytes'],'full-license-size-differs')
            with archive.open(page) as stream:
                raw=stream.read(MAX_LICENSE_PAGE+1)
            observed={'path':LICENSE_PAGE,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
            require(observed==expected,'actual-full-license-bytes-differ')
    return observed
