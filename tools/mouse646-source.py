#!/usr/bin/env python3
"""Import the reviewed645 fixture graph without flattening relative imports."""
import base64
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import stat
import sys

TOOLS = Path(__file__).resolve().parent
SNAPSHOT = TOOLS / 'mouse646-source'
def need(value, message):
    if not value:
        raise ValueError('Mouse645 source graph: ' + message)


def managed_root(value):
    # The caller approves this directory. System aliases above it (macOS /var
    # and /tmp) are allowed; the managed root itself must be a real directory.
    root = Path(value).absolute()
    info = root.lstat()
    need(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
         and not getattr(info, 'st_file_attributes', 0) & 0x400,
         'linked or invalid managed root: ' + str(root))
    return root.resolve(strict=True)


def guarded_path(root, name, *, allow_missing=False):
    root = managed_root(root)
    need(isinstance(name, str) and name and '\\' not in name and '\0' not in name, 'invalid relative file path')
    parts = PurePosixPath(name).parts
    need(parts and not PurePosixPath(name).is_absolute() and all(part not in ('', '.', '..') for part in parts),
         'file path escapes its managed root')
    target = root
    for index, part in enumerate(parts):
        target = target / part
        try:
            info = target.lstat()
        except FileNotFoundError:
            need(allow_missing, 'missing managed file: ' + name)
            continue
        need(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400,
             'linked managed path component: ' + str(target))
        need(stat.S_ISDIR(info.st_mode) if index < len(parts) - 1 else stat.S_ISREG(info.st_mode),
             'invalid managed path component: ' + str(target))
    need(target.resolve(strict=not allow_missing).is_relative_to(root), 'resolved file escapes its managed root')
    return target


@contextmanager
def parent_descriptor(root, name, *, create=False):
    # Descriptor-relative opens keep an intervening directory replacement from
    # redirecting a verified read/write through a newly installed child symlink.
    root = managed_root(root)
    guarded_path(root, name, allow_missing=create)
    parts = PurePosixPath(name).parts
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            if create:
                try:
                    os.mkdir(part, dir_fd=descriptor)
                except FileExistsError:
                    pass
            info = os.stat(part, dir_fd=descriptor, follow_symlinks=False)
            need(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode), 'linked managed parent')
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        yield descriptor, parts[-1]
    finally:
        os.close(descriptor)


def windows_api():
    """Open reparse points themselves and keep parents from being replaced."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                   wintypes.LPVOID, wintypes.DWORD]
    kernel.GetFileInformationByHandleEx.restype = wintypes.BOOL
    kernel.GetFileType.argtypes = [wintypes.HANDLE]
    kernel.GetFileType.restype = wintypes.DWORD
    kernel.SetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                 wintypes.LPVOID, wintypes.DWORD]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    return ctypes, wintypes, kernel


@contextmanager
def windows_handle(target, *, directory=False, write=False, delete=False):
    ctypes, wintypes, kernel = windows_api()
    # FILE_READ_ATTRIBUTES is required for the reparse/tag query even when the
    # data operation is write-only; GENERIC_WRITE does not grant that right.
    access = 0x80 | (0 if directory else (0x40000000 if write else 0x80000000))
    if delete:
        access |= 0x10000
    # FILE_SHARE_DELETE is intentionally absent: all retained parent handles
    # prevent a rename/reparse replacement until the final operation completes.
    handle = kernel.CreateFileW(str(target), access, 3 if directory else 1,
                                None, 4 if write else 3,
                                0x00200000 | (0x02000000 if directory else 0), None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        attributes = (wintypes.DWORD * 2)()
        if not kernel.GetFileInformationByHandleEx(handle, 9, attributes, ctypes.sizeof(attributes)):
            raise ctypes.WinError(ctypes.get_last_error())
        need(not attributes[0] & 0x400 and bool(attributes[0] & 0x10) == directory
             and kernel.GetFileType(handle) == 1, 'reparse point or invalid Windows managed handle')
        yield handle, kernel
    finally:
        kernel.CloseHandle(handle)


@contextmanager
def windows_parent(root, name, *, create=False):
    root = managed_root(root)
    guarded_path(root, name, allow_missing=create)
    parts = PurePosixPath(name).parts
    with ExitStack() as locked:
        locked.enter_context(windows_handle(root, directory=True))
        parent = root
        for part in parts[:-1]:
            parent = parent / part
            if create:
                parent.mkdir(exist_ok=True)
            locked.enter_context(windows_handle(parent, directory=True))
        yield parent / parts[-1]


def windows_read(root, name, limit):
    import ctypes
    with windows_parent(root, name) as target, windows_handle(target) as (handle, kernel):
        kernel.GetFileSizeEx.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_longlong)]
        kernel.GetFileSizeEx.restype = ctypes.c_int
        length = ctypes.c_longlong()
        if not kernel.GetFileSizeEx(handle, ctypes.byref(length)):
            raise ctypes.WinError(ctypes.get_last_error())
        need(0 <= length.value <= limit, 'oversized Windows managed file: ' + name)
        kernel.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong,
                                     ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
        kernel.ReadFile.restype = ctypes.c_int
        buffer = ctypes.create_string_buffer(limit + 1)
        count = ctypes.c_ulong()
        if not kernel.ReadFile(handle, buffer, limit + 1, ctypes.byref(count), None):
            raise ctypes.WinError(ctypes.get_last_error())
        need(count.value <= limit and count.value == length.value, 'Windows managed file changed size: ' + name)
        return buffer.raw[:count.value]


def windows_write(root, name, raw):
    import ctypes
    with windows_parent(root, name, create=True) as target, windows_handle(target, write=True) as (handle, kernel):
        kernel.SetEndOfFile.argtypes = [ctypes.c_void_p]
        kernel.SetEndOfFile.restype = ctypes.c_int
        if not kernel.SetEndOfFile(handle):
            raise ctypes.WinError(ctypes.get_last_error())
        kernel.WriteFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong,
                                      ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
        kernel.WriteFile.restype = ctypes.c_int
        count = ctypes.c_ulong()
        buffer = ctypes.create_string_buffer(raw)
        if not kernel.WriteFile(handle, buffer, len(raw), ctypes.byref(count), None):
            raise ctypes.WinError(ctypes.get_last_error())
        need(count.value == len(raw), 'short Windows managed write: ' + name)


def read_bytes(root, name, *, limit=8 * 1024**2):
    if os.name == 'nt':
        return windows_read(root, name, limit)
    with parent_descriptor(root, name) as (parent, leaf):
        descriptor = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            need(stat.S_ISREG(info.st_mode) and info.st_size <= limit, 'invalid or oversized managed file: ' + name)
            raw = stream.read(limit + 1)
            need(len(raw) <= limit, 'managed file grew beyond its limit: ' + name)
            return raw


def write_bytes(root, name, raw):
    if os.name == 'nt':
        return windows_write(root, name, raw)
    with parent_descriptor(root, name, create=True) as (parent, leaf):
        descriptor = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent)
        with os.fdopen(descriptor, 'wb') as stream:
            need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'invalid managed write target: ' + name)
            stream.truncate(0)
            stream.write(raw)


def remove_file(root, name):
    if os.name == 'nt':
        import ctypes
        with windows_parent(root, name) as target, windows_handle(target, delete=True) as (handle, kernel):
            disposition = ctypes.c_byte(1)
            if not kernel.SetFileInformationByHandle(handle, 4, ctypes.byref(disposition), ctypes.sizeof(disposition)):
                raise ctypes.WinError(ctypes.get_last_error())
        return
    with parent_descriptor(root, name) as (parent, leaf):
        os.unlink(leaf, dir_fd=parent)


FILES = json.loads(read_bytes(TOOLS, 'mouse646-source-files.json'))
FLAT_HELPERS = tuple(runpy.run_path(str(TOOLS / 'mouse646-current.py'))['HELPERS']) + (
    'mouse-verify.py', 'mouse-631-acceptance.py', 'mouse-update-verify.py',
    'mouse-install-update.cjs', 'mouse-update.cjs', 'legacy629-update.cjs', 'legacy645-update.cjs')


def checked(name):
    need(isinstance(name, str) and name in FILES, 'unreviewed dependency')
    relative = PurePosixPath(name)
    need(not relative.is_absolute() and '..' not in relative.parts and '\\' not in name
         and relative.parts[0] in ('tools', 'desktop', 'services', 'infra', '.github'), 'unsafe source path')
    raw = read_bytes(SNAPSHOT, name, limit=2 * 1024**2)
    need(0 < len(raw) <= 2 * 1024**2 and re.fullmatch('[a-f0-9]{64}', FILES[name])
         and hashlib.sha256(raw).hexdigest() == FILES[name], 'reviewed source bytes changed: ' + name)
    return raw


def validate():
    for name in FILES:
        checked(name)


def fetch(api, source_repo, source, output, *, flat_helpers=None):
    validate()
    need(source_repo == 'jeep-jim/OSMINOG' and isinstance(source, str)
         and re.fullmatch('[a-f0-9]{40}', source), 'source repository or immutable commit differs')
    output = managed_root(output)
    # Reject a pre-existing child link before even the first import is written.
    for name in FILES:
        guarded_path(output, name, allow_missing=True)
    helpers = FLAT_HELPERS if flat_helpers is None else tuple(flat_helpers)
    for name in helpers:
        guarded_path(output, name)
        guarded_path(output, 'tools/' + name, allow_missing=True)
    for name in FILES:
        record = api(source_repo, f'contents/{name}?ref={source}')
        need(record.get('type') == 'file' and record.get('encoding') == 'base64', 'non-file source response: ' + name)
        raw = base64.b64decode(record['content'], validate=False)
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        need(record.get('sha') == blob and raw == checked(name), 'Git blob / reviewed source mismatch: ' + name)
        write_bytes(output, name, raw)
    # Old gates still read their flat source copies. The actual645 driver runs
    # from tools/, where ../desktop and ../services now retain source semantics.
    for name in helpers:
        raw = read_bytes(output, name)
        target = guarded_path(output, 'tools/' + name, allow_missing=True)
        if target.exists():
            need(read_bytes(output, 'tools/' + name) == raw, 'conflicting helper bytes: ' + name)
        else:
            write_bytes(output, 'tools/' + name, raw)
    verify(output, flat_helpers=helpers)


def verify(output, *, flat_helpers=None):
    output = managed_root(output)
    for name in FILES:
        need(read_bytes(output, name) == checked(name),
             'imported source graph changed: ' + name)
    for name in FLAT_HELPERS if flat_helpers is None else tuple(flat_helpers):
        need(read_bytes(output, 'tools/' + name) == read_bytes(output, name), 'structured legacy helper changed: ' + name)


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'verify':
        raise SystemExit('Expected verify IMPORTED_DIRECTORY')
    verify(Path(sys.argv[2]))
    print('MOUSE_645_STRUCTURED_SOURCE_HELPERS_PASS')
