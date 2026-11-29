"""Synthetic lineage rejection tests, never installed release evidence."""
import copy
import json
from pathlib import Path
import runpy
import unittest

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
LEGACY = runpy.run_path(str(TOOLS / 'test_mouse644_branding.py'))
READER = runpy.run_path(str(TOOLS / 'mouse646-branding-evidence.py'))


def fixture():
    values, build = LEGACY['fixture']()
    for value in values.values():
        value['version'] = '6.0.46'
    update = values['mouse-637-update-button.json']
    update.update(fromVersion='6.0.45', toVersion='6.0.46')
    update['updatedDisplayName']['version'] = '6.0.46'
    return values, build


class CurrentBrandingLineage(unittest.TestCase):
    def test_actual_published45_to46_path_binds_both_native_name_receipts(self):
        values, build = fixture()
        result = READER['verify'](LEGACY['encode'](values).__getitem__, build=build)
        self.assertTrue(result['ok'])
        self.assertEqual(result['version'], '6.0.46')
        self.assertEqual(result['updatedApplication'], values['mouse-644-branding-updated.json']['application'])
        self.assertFalse(result['physicalUserDeviceVerified'])

    def test_another_predecessor_or_detached_native_update_cannot_pass(self):
        mutations = [lambda value, version=version: value['mouse-637-update-button.json'].update(fromVersion=version)
                     for version in ('6.0.29', '6.0.42', '6.0.44', '6.0.46')]
        mutations += [lambda value: value['mouse-637-update-button.json']['oldInstallation'].update(target='/other/Mouse Browser.app'),
                      lambda value: value['mouse-637-update-button.json']['updatedDisplayName'].update(verifiedAt='2026-11-29T00:00:00Z'),
                      lambda value: value['mouse-644-branding-updated.json'].update(appId='changed.id')]
        for mutation in mutations:
            values, build = fixture()
            values = copy.deepcopy(values)
            mutation(values)
            with self.assertRaises(ValueError):
                READER['verify'](LEGACY['encode'](values).__getitem__, build=build)

    def test_old_profile_receipt_contract_uses_each_exact_published_predecessor(self):
        for folder in ('6.0.46-arm64', '6.0.46-windows-x64'):
            stage = ROOT / 'staging/mouse' / folder
            pin = json.loads((stage / 'pin.json').read_text(encoding='utf-8'))
            schema = json.loads((stage / 'evidence.schema.json').read_text(encoding='utf-8'))
            with self.subTest(folder=folder):
                self.assertEqual(schema['x-runtimeVersions']['mouse-637-update-button-profile-write.json'],
                                 pin['currentPrevious']['version'])


if __name__ == '__main__':
    unittest.main()
