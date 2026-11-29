"""Synthetic Mac cleanup rejection checks; these are not native release evidence."""
import copy
import ast
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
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
               'cleanupSucceeded': True, 'ok': True, 'cleanupErrors': [], 'cleanupDiagnostics': [],
               'isolatedSearchCount': 1, 'originalSearchCount': 2,
               'originalSelectionSHA256': 'a' * 64}
    facts = {'keychain': copy.deepcopy(receipt),
             'keychainScope': {'enabled': True,
                              'boundary': 'oldWrite -> native45 -> native46 -> newRead',
                              'oldWriteInsideScope': True, 'newReadBeforeRestore': True},
             'keychainNativeExit': {'rawLifecycleVerified': True, 'profileNativeExitsVerified': True,
                                    'fourDistinctNativeProcessesVerified': True, 'ownedBundleEmpty': True,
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

    def test_original_keychain_and_single_disposable_selection_are_required(self):
        changes = [('testOnly', False), ('testOnly', 1), ('loginKeychainModified', True),
                   ('loginKeychainModified', 0), ('originalSelectionStoredInMemoryOnly', False),
                   ('cleanupDiagnostics', [{'phase': 'restore-search'}]),
                   ('isolatedSearchCount', 0), ('isolatedSearchCount', 2), ('isolatedSearchCount', True),
                   ('originalSearchCount', -1), ('originalSearchCount', 65), ('originalSearchCount', True),
                   ('originalSelectionSHA256', 'bad'), ('originalSelectionSHA256', 'a' * 65)]
        for key, value in changes:
            facts, receipt = fixture(); receipt[key] = value; facts['keychain'] = copy.deepcopy(receipt)
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                READER['keychain_evidence'](encoded(facts, receipt).get, facts)
        for key in ('testOnly', 'loginKeychainModified', 'originalSelectionStoredInMemoryOnly',
                    'cleanupDiagnostics', 'isolatedSearchCount', 'originalSearchCount', 'originalSelectionSHA256'):
            facts, receipt = fixture(); receipt.pop(key); facts['keychain'] = copy.deepcopy(receipt)
            with self.subTest(missing=key), self.assertRaises(ValueError):
                READER['keychain_evidence'](encoded(facts, receipt).get, facts)

    def test_detached_receipt_or_wrong_profile_and_process_boundary_is_rejected(self):
        changes = [(section, key, value)
                   for section, fields in (
                       ('keychainScope', ('enabled', 'oldWriteInsideScope', 'newReadBeforeRestore')),
                       ('keychainNativeExit', ('rawLifecycleVerified', 'profileNativeExitsVerified',
                                              'fourDistinctNativeProcessesVerified', 'ownedBundleEmpty', 'confirmedBeforeRestore')))
                   for key in fields for value in (False, 1, None)]
        changes += [('keychainScope', 'boundary', 'native updater only, after oldWrite and before newRead'),
                    ('keychainScope', 'profileWriterExitedBeforeScope', True),
                    ('keychainScope', 'newReadAfterRestore', True),
                    ('keychainNativeExit', 'unobservedProcess', True),
                    ('keychain', 'cleanupSucceeded', False), ('keychain', 'ok', 1)]
        for section, key, value in changes:
            facts, receipt = fixture(); facts[section][key] = value
            with self.subTest(section=section, key=key, value=value), self.assertRaises(ValueError):
                READER['keychain_evidence'](encoded(facts, receipt).get, facts)
        facts, receipt = fixture()
        facts['keychainScope'] = {'enabled': True,
                                 'boundary': 'native updater only, after oldWrite and before newRead',
                                 'profileWriterExitedBeforeScope': True, 'newReadAfterRestore': True}
        with self.assertRaisesRegex(ValueError, 'one keychain for all four'):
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
                self.assertEqual(KEYCHAIN in schema['required'], required)
                self.assertEqual(KEYCHAIN in schema['x-currentUpdateButtonGate']['inputFiles'], required)
        windows = runpy.run_path(str(TOOLS / 'mouse646-windows-update-button-evidence.py'))
        self.assertNotIn('keychain_evidence', windows)

    def test_template_preserves_every_retained_requirement_and_adds_only_mac_receipt(self):
        reuse = runpy.run_path(str(TOOLS / 'mouse646-reuse.py'))
        def inventory(tree):
            function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                            and node.name == 'validate_template')
            return next(node.value for node in function.body if isinstance(node, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == 'required' for target in node.targets))
        before = inventory(reuse['legacy']()['adapted_tree']('mouse637-release.py'))
        after = inventory(reuse['adapted_tree']('mouse637-release.py'))
        self.assertIsInstance(after, ast.BinOp)
        self.assertIsInstance(after.op, ast.BitOr)
        self.assertEqual(ast.dump(after.left), ast.dump(before))
        self.assertEqual(ast.literal_eval(after.right), {KEYCHAIN})
        windows = inventory(reuse['adapted_tree']('mouse637-release.py', platform='win32'))
        self.assertEqual(ast.dump(windows), ast.dump(before))
        reuse['verify_frozen']()

    def test_real_template_rejects_missing_or_extra_raw_requirements(self):
        publisher = runpy.run_path(str(TOOLS / 'mouse646-release.py'))
        retained_template = publisher['_original638_validate_template']
        stage = TOOLS.parent / 'staging/mouse/6.0.46-arm64'
        schema = json.loads((stage / 'evidence.schema.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory)
            (candidate / 'RELEASE_NOTES.md').write_bytes((stage / 'RELEASE_NOTES.md').read_bytes())
            def verify(value):
                (candidate / 'evidence.schema.json').write_text(json.dumps(value))
                with patch.dict(retained_template.__globals__, {'STAGE': candidate}):
                    retained_template()
            verify(schema)
            for name in (KEYCHAIN, 'mouse-637-update-button-native.json', 'mouse-637-upgrade.json'):
                changed = copy.deepcopy(schema); changed['required'].remove(name)
                with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'Evidence schema mismatch'):
                    verify(changed)
            changed = copy.deepcopy(schema); changed['required'].append('unreviewed-raw.json')
            with self.assertRaisesRegex(ValueError, 'Evidence schema mismatch'):
                verify(changed)


if __name__ == '__main__':
    unittest.main()
