"""Synthetic archive-boundary tests; these PNGs are not native acceptance."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from test_mouse662_android_contract import P, E


def synthetic_png(width, height, color=bytes((40, 60, 80, 255))):
    def chunk(kind, raw):
        return struct.pack('>I', len(raw)) + kind + raw + struct.pack('>I', zlib.crc32(kind + raw) & 0xffffffff)
    pixels = (b'\0' + color * width) * height
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b'')


class ArchivedSearchProof(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.native = self.root / 'screens/home54-evidence'
        self.native.mkdir(parents=True)
        example = P.read_json(Path(__file__).with_name('testfixtures') / 'home61-search-native/schema-example.json')
        self.assertIs(example['exampleOnly'], True); self.assertIs(example['executed'], False)
        raw = (json.dumps(example['proofShape']) + '\n').encode()
        for directory in (self.root, self.native): (directory / 'home61-search.json').write_bytes(raw)
        self.receipt = {'searchTests': 1, 'searchProviderIconsVerified': True, 'searchSuggestionsFixtureVerified': True,
            'searchProviderCount': 12, 'searchSuggestionAdapterCount': 11, 'searchUnavailableProviders': ['yahoo-jp'],
            'searchLiveProviderAvailabilityVerified': False, 'searchEvidenceSha256': hashlib.sha256(raw).hexdigest(),
            'searchScreenshots': []}
        image = synthetic_png(1080, 2400)
        for theme in ('light', 'dark'):
            name = 'home61-search-' + theme + '.png'
            for directory in (self.root, self.native): (directory / name).write_bytes(image)
            self.receipt['searchScreenshots'].append({'file': name, 'size': len(image), 'sha256': hashlib.sha256(image).hexdigest()})
        (self.root / 'search-instrumentation.txt').write_text(
            'INSTRUMENTATION_STATUS: test=originalLogosOwnedSuggestionsAndPrivacyBoundaries\nOK (1 test)\n')

    def verify(self, receipt=None):
        return E.verify_search(self.root, P.read_json, self.receipt if receipt is None else receipt, P.glass_helper())

    def test_original_reader_complete_transport_and_actual_png_dimensions_are_required(self):
        self.verify()
        name = 'home61-search-dark.png'
        for directory in (self.root, self.native): (directory / name).write_bytes(synthetic_png(1080, 2399))
        with self.assertRaisesRegex(ValueError, 'PNG dimensions'): self.verify()

    def test_changed_native_captures_or_receipt_hashes_cannot_be_hidden_by_pass_flags(self):
        changed = copy.deepcopy(self.receipt); changed['searchEvidenceSha256'] = '0' * 64
        with self.assertRaises(ValueError): self.verify(changed)
        changed = copy.deepcopy(self.receipt); changed['searchScreenshots'][0]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'bind both'): self.verify(changed)
        (self.native / 'home61-search-light.png').write_bytes(synthetic_png(1080, 2400, bytes((1, 2, 3, 255))))
        with self.assertRaisesRegex(ValueError, 'byte-identical'): self.verify()

    def test_fixture_cannot_claim_twelve_remote_adapters_live_availability_or_another_native_method(self):
        for alteration in ({'searchSuggestionAdapterCount': 12}, {'searchLiveProviderAvailabilityVerified': True},
                           {'searchUnavailableProviders': []}, {'searchTests': True}):
            value = copy.deepcopy(self.receipt); value.update(alteration)
            with self.subTest(alteration=alteration), self.assertRaises(ValueError): self.verify(value)
        (self.root / 'search-instrumentation.txt').write_text('INSTRUMENTATION_STATUS: test=unrelatedTest\nOK (1 test)\n')
        with self.assertRaisesRegex(ValueError, 'exact installed'): self.verify()


if __name__ == '__main__':
    unittest.main()
