"""Owned synthetic unit fixtures for the Mac47 keychain reader, not native evidence."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import unittest


TOOLS = Path(__file__).resolve().parent
READER = runpy.run_path(str(TOOLS / 'mouse647-update-button-evidence.py'))
KEYCHAIN = 'mouse-637-keychain.json'
SCOPE_FLAGS = ('enabled', 'oldWriteInsideScope', 'newReadBeforeRestore')
EXIT_FLAGS = ('rawLifecycleVerified', 'profileNativeExitsVerified',
              'fourDistinctNativeProcessesVerified', 'ownedBundleEmpty', 'confirmedBeforeRestore')
CLEANUP_FLAGS = ('activated', 'scenarioSucceeded', 'restored', 'restoredAfterRemoval',
                 'ownedProcessesExitedBeforeRestore', 'ownedKeychainRemoved', 'cleanupSucceeded', 'ok')


def fixture():
    # Deliberately fabricated unit data: this never proves a native process,
    # original keychain selection, or installed updater actually ran.
    receipt = {'schema': 1, 'testOnly': True, 'loginKeychainModified': False,
               'originalSelectionStoredInMemoryOnly': True,
               'originalSelectionSHA256': 'a' * 64,
               'originalSearchCount': 2, 'isolatedSearchCount': 1,
               'cleanupErrors': [], 'cleanupDiagnostics': [],
               **{name: True for name in CLEANUP_FLAGS}}
    facts = {'keychain': copy.deepcopy(receipt),
             'keychainScope': {'boundary': 'oldWrite -> native46 -> native47 -> newRead',
                              **{name: True for name in SCOPE_FLAGS}},
             'keychainNativeExit': {name: True for name in EXIT_FLAGS}}
    return facts, receipt


def verify(facts, receipt):
    raw = json.dumps(receipt, sort_keys=True, indent=2).encode()
    return READER['keychain_evidence']({KEYCHAIN: raw}.__getitem__, facts), raw


class Mac47UpdateKeychain(unittest.TestCase):
    def test_exact_46_to_47_scope_accepts_and_binds_the_raw_receipt(self):
        facts, receipt = fixture()
        digest, raw = verify(facts, receipt)
        self.assertEqual(digest, hashlib.sha256(raw).hexdigest())

    def test_legacy_45_to_46_scope_is_rejected(self):
        facts, receipt = fixture()
        facts['keychainScope']['boundary'] = 'oldWrite -> native45 -> native46 -> newRead'
        with self.assertRaisesRegex(ValueError, 'one keychain for all four native processes'):
            verify(facts, receipt)

    def test_scope_requires_each_exact_boolean_and_the_complete_boundary(self):
        for name in SCOPE_FLAGS:
            for value in (False, 1, None, 'missing'):
                with self.subTest(field=name, value=value):
                    facts, receipt = fixture()
                    if value == 'missing':
                        facts['keychainScope'].pop(name)
                    else:
                        facts['keychainScope'][name] = value
                    with self.assertRaisesRegex(ValueError, 'one keychain for all four native processes'):
                        verify(facts, receipt)
        for change in ('missing-boundary', 'extra-field', 'missing-scope'):
            with self.subTest(change=change):
                facts, receipt = fixture()
                if change == 'missing-boundary':
                    facts['keychainScope'].pop('boundary')
                elif change == 'extra-field':
                    facts['keychainScope']['newReadAfterRestore'] = True
                else:
                    facts.pop('keychainScope')
                with self.assertRaisesRegex(ValueError, 'one keychain for all four native processes'):
                    verify(facts, receipt)

    def test_all_four_process_exit_and_pre_restore_proofs_are_required(self):
        for name in EXIT_FLAGS:
            for value in (False, 1, None, 'missing'):
                with self.subTest(field=name, value=value):
                    facts, receipt = fixture()
                    if value == 'missing':
                        facts['keychainNativeExit'].pop(name)
                    else:
                        facts['keychainNativeExit'][name] = value
                    with self.assertRaisesRegex(ValueError, 'lifecycles or owned-process absence'):
                        verify(facts, receipt)
        facts, receipt = fixture()
        facts.pop('keychainNativeExit')
        with self.assertRaisesRegex(ValueError, 'lifecycles or owned-process absence'):
            verify(facts, receipt)

    def test_missing_failed_or_truthy_cleanup_and_restoration_are_rejected(self):
        for name in CLEANUP_FLAGS:
            for value in (False, 1, None, 'missing'):
                with self.subTest(field=name, value=value):
                    facts, receipt = fixture()
                    if value == 'missing':
                        receipt.pop(name)
                    else:
                        receipt[name] = value
                    facts['keychain'] = copy.deepcopy(receipt)
                    with self.assertRaisesRegex(ValueError, 'activation, process exit or exact cleanup'):
                        verify(facts, receipt)
        for name in ('cleanupErrors', 'cleanupDiagnostics'):
            for value in (['owned-unit-cleanup-failure'], None, 'missing'):
                with self.subTest(field=name, value=value):
                    facts, receipt = fixture()
                    if value == 'missing':
                        receipt.pop(name)
                    else:
                        receipt[name] = value
                    facts['keychain'] = copy.deepcopy(receipt)
                    with self.assertRaises(ValueError):
                        verify(facts, receipt)

    def test_individually_valid_but_mismatched_raw_receipt_is_rejected(self):
        for name, value in (('originalSelectionSHA256', 'b' * 64), ('originalSearchCount', 3)):
            with self.subTest(field=name):
                facts, receipt = fixture()
                receipt[name] = value
                with self.assertRaisesRegex(ValueError, 'embedded keychain receipt differs from its raw artifact'):
                    verify(facts, receipt)


if __name__ == '__main__':
    unittest.main()
