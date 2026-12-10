"""Byte-preserving export of independently accepted, pinned release evidence."""
import base64, importlib.util, hashlib, unittest, zlib
from pathlib import Path


def load(stage):
    f = Path(__file__).with_name('mouse665-windows-' + stage + '-review.py')
    spec = importlib.util.spec_from_file_location(stage, f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class OriginalTransport(unittest.TestCase):
    def test_exact_reader(self):
        h, q = load('source'), load('publication')
        raw = ('  {"время":9007199254740993,"payload":"' + 'á' * 4900 + '"}\r\n').encode()
        good = h.compressed_record(raw)
        self.assertEqual(good['encoding'], 'zlib+base64')
        self.assertEqual(q.original_record(good), raw)
        self.assertEqual(good['sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(q.compressed_record(raw), good)
        self.assertEqual(q.original_record(h.compressed_record(raw[:50])), raw[:50])
        b = base64.b64decode(good['data'], validate=True)
        for altered in (b'', b[:-1], b + b'\0', b + b, b'corrupt', zlib.compress(raw * 4)):
            with self.assertRaises((ValueError, zlib.error)):
                q.original_record(dict(good, data=base64.b64encode(altered).decode()))
        for item in (dict(good, size=True), dict(good, size=0), dict(good, size=len(raw) - 1),
                     dict(good, encoding='gzip'), dict(good, size=2**24 + 1)):
            with self.assertRaises(ValueError):
                q.original_record(item)

    def test_no_invented_shards(self):
        h, q = load('source'), load('publication')
        for mod in (h, q):
            totals = {}
            prefixes = ('proofs/windows/', 'proofs/windows-modern/')
            for name in prefixes + ('other/',):
                mod.charge_part(totals, name + 'a.json', 2**24, prefixes)
            for name in ('proofs/windows/b.json','proofs/windows-modern/b.json','more/b.json'):
                with self.assertRaises(ValueError):
                    mod.charge_part(totals, name, 1, prefixes)
