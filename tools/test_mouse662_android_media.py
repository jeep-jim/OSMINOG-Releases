"""Reject incomplete compiled media support before signing a release candidate."""
import importlib.util
from pathlib import Path
import unittest


SPEC = importlib.util.spec_from_file_location('home62_media_reader',
                                             Path(__file__).with_name('home62-media-evidence.py'))
MEDIA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MEDIA)


def manifest():
    permissions = ''.join('  E: uses-permission\n'
                          f'    A: android:name="android.permission.{name}"\n'
                          for name in ('FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_MEDIA_PLAYBACK', 'WAKE_LOCK'))
    return ('N: android=http://schemas.android.com/apk/res/android\nE: manifest\n' + permissions +
            '  E: application\n    E: service\n'
            '      A: android:name="black.mouse.home.media.MediaPlaybackService"\n'
            '      A: android:exported=(type 0x12)0x0\n'
            '      A: android:foregroundServiceType=(type 0x11)0x2\n')


class MediaManifest(unittest.TestCase):
    def test_exact_compiled_media_service_is_accepted(self):
        self.assertEqual(MEDIA.verify_manifest(manifest()),
                         {'mediaServiceDeclared': True, 'mediaServiceExported': False, 'mediaPlaybackType': True})

    def test_old_wrong_type_or_exported_service_is_refused(self):
        for text in (manifest().replace('MediaPlaybackService', 'LegacyService'),
                     manifest().replace('(type 0x11)0x2', '(type 0x11)0x3'),
                     manifest().replace('(type 0x12)0x0', '(type 0x12)0xffffffff'),
                     manifest() + '      E: intent-filter\n'):
            with self.subTest(value=text), self.assertRaises(ValueError):
                MEDIA.verify_manifest(text)

    def test_metadata_or_duplicate_permissions_cannot_supply_media_capability(self):
        row = '  E: uses-permission\n    A: android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK"\n'
        for text in (manifest().replace(row, ''), manifest().replace(row, row + row),
                     manifest().replace(row, row.replace('  E:', '    E:'))):
            with self.subTest(value=text), self.assertRaises(ValueError):
                MEDIA.verify_manifest(text)

    def test_nested_service_cannot_impersonate_an_application_entry(self):
        text = manifest().replace('    E: service\n', '    E: meta-data\n      E: service\n')
        with self.assertRaises(ValueError):
            MEDIA.verify_manifest(text)


if __name__ == '__main__':
    unittest.main()
