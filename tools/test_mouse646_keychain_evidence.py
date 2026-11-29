"""Synthetic Mac cleanup rejection checks; these are not native release evidence."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, patch

TOOLS = Path(__file__).resolve().parent
READER = runpy.run_path(str(TOOLS / 'mouse646-update-button-evidence.py'))
KEYCHAIN = 'mouse-637-keychain.json'
REPORT = 'mouse-637-update-button.json'


def fixture():
    receipt = {'schema': 1, 'testOnly': True, 'loginKeychainModified': False,
               'originalSelectionStoredInMemoryOnly': True, 'activated': True,
               'scenarioSucceeded': True, 'restored': True, 'restoredAfterRemoval': True,
               'ownedProcessesExitedBeforeRestore': True, 'ownedKeychainRemoved': True,
               'cleanupSucceeded': True, 'ok': True, 'cleanupErrors': [], 'cleanupDiagnostics': []}
    facts = {'keychain': copy.deepcopy(receipt),
             'keychainScope': {'enabled': True,
                              'boundary': 'native updater only, after oldWrite and before newRead',
                              'profileWriterExitedBeforeScope': True, 'newReadAfterRestore': True},
             'keychainNativeExit': {'rawLifecycleVerified': True, 'ownedBundleEmpty': True,
                                    'confirmedBeforeRestore': True}}
    return facts, receipt


def encoded(facts, receipt):
    return {REPORT: json.dumps(facts).encode(), KEYCHAIN: json.dumps(receipt).encode()}


class MacUpdaterKeychainEvidence(unittest.TestCase):
    def test_raw_receipt_is_bound_after_all_retained_native_checks(self):
        facts, receipt = fixture(); files = encoded(facts, receipt)
        retained = Mock(return_value={'ok': True, 'inputs': {REPORT: hashlib.sha256(files[REPORT]).hexdigest()}})
        read = files.__getitem__
        args = {'expected_platform': 'darwin', 'expected_arch': 'arm64', 'expected_package': {'native': 'retained'}}
        with patch.dict(READER['verify'].__globals__, {'_verify_retained': retained}):
            result = READER['verify'](read, **args)
        retained.assert_called_once_with(read, **args, expected_packages=None)
        self.assertEqual(result['inputs'][KEYCHAIN], hashlib.sha256(files[KEYCHAIN]).hexdigest())
        rejected = Mock(side_effect=ValueError('retained native proof rejected'))
        with patch.dict(READER['verify'].__globals__, {'_verify_retained': rejected}):
            with self.assertRaisesRegex(ValueError, 'retained native proof rejected'):
                READER['verify'](Mock(side_effect=AssertionError('must not bypass native proof')), **args)

    def test_failed_missing_and_truthy_cleanup_claims_are_rejected(self):
        fields = ('activated', 'scenarioSucceeded', 'restored', 'restoredAfterRemoval',
                  'ownedProcessesExitedBeforeRestore', 'ownedKeychainRemoved', 'cleanupSucceeded', 'ok')
        mutations = [(key, value) for key in fields for value in (False, 1, None)]
        mutations += [('cleanupErrors', ['restore-search']), ('cleanupErrors', None), ('schema', True)]
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                facts, receipt = fixture(); receipt[key] = value; facts['keychain'] = copy.deepcopy(receipt)
                with self.assertRaises(ValueError): READER['keychain_evidence'](encoded(facts, receipt).get, facts)
        for key in (*fields, 'cleanupErrors', 'schema'):
            facts, receipt = fixture(); receipt.pop(key); facts['keychain'] = copy.deepcopy(receipt)
            with self.subTest(missing=key), self.assertRaises(ValueError):
                READER['keychain_evidence'](encoded(facts, receipt).get, facts)
        facts, _receipt = fixture()
        with self.assertRaises(ValueError): READER['keychain_evidence'](lambda _name: None, facts)

    def test_detached_receipt_or_wrong_profile_and_process_boundary_is_rejected(self):
        changes = [(section, key, value)
                   for section, fields in (
                       ('keychainScope', ('enabled', 'profileWriterExitedBeforeScope', 'newReadAfterRestore')),
                       ('keychainNativeExit', ('rawLifecycleVerified', 'ownedBundleEmpty', 'confirmedBeforeRestore')))
                   for key in fields for value in (False, 1, None)]
        changes += [('keychainScope', 'boundary', 'whole verification including profile probes'),
                    ('keychain', 'cleanupSucceeded', False), ('keychain', 'ok', 1)]
        for section, key, value in changes:
            facts, receipt = fixture(); facts[section][key] = value
            with self.subTest(section=section, key=key, value=value), self.assertRaises(ValueError):
                READER['keychain_evidence'](encoded(facts, receipt).get, facts)
        for section in ('keychain', 'keychainScope', 'keychainNativeExit'):
            facts, receipt = fixture(); facts.pop(section)
            with self.subTest(missing=section), self.assertRaises(ValueError):
                READER['keychain_evidence'](encoded(facts, receipt).get, facts)

    def test_report_cannot_change_after_the_retained_native_reader(self):
        facts, receipt = fixture(); files = encoded(facts, receipt)
        with patch.dict(READER['verify'].__globals__, {'_verify_retained': lambda *_args, **_kwargs:
                        {'ok': True, 'inputs': {REPORT: '0' * 64}}}):
            with self.assertRaisesRegex(ValueError, 'report changed'):
                READER['verify'](files.__getitem__, expected_platform='darwin', expected_arch='arm64')

    def test_required_raw_artifact_is_mac_only(self):
        for folder, required in (('6.0.46-arm64', True), ('6.0.46-windows-x64', False)):
            schema = json.loads((TOOLS.parent / 'staging/mouse' / folder / 'evidence.schema.json').read_text())
            with self.subTest(platform=folder):
                self.assertEqual(KEYCHAIN in schema['x-currentUpdateButtonGate']['inputFiles'], required)
                # The inherited top-level inventory is frozen; the current
                # reader itself requires the added raw file on every Mac run.
                self.assertNotIn(KEYCHAIN, schema['required'])
        windows = runpy.run_path(str(TOOLS / 'mouse646-windows-update-button-evidence.py'))
        self.assertNotIn('keychain_evidence', windows)


if __name__ == '__main__':
    unittest.main()
