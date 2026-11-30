#!/usr/bin/env python3
"""Retain the immutable acceptance lineage for current Mac 6.0.47."""
import runpy
import json
import re
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("mouse647-reuse.py")))["execute"]('mouse637-update-button-evidence.py', globals())

_verify_retained = verify
KEYCHAIN = 'mouse-637-keychain.json'


def keychain_evidence(read, facts):
    """Bind the CI-only Mac scope without replacing any native update proof."""
    raw, receipt = U['read_json'](read, KEYCHAIN)
    required = ('activated', 'scenarioSucceeded', 'restored', 'restoredAfterRemoval',
                'ownedProcessesExitedBeforeRestore', 'ownedKeychainRemoved', 'cleanupSucceeded', 'ok')
    need(type(receipt.get('schema')) is int and receipt['schema'] == 1
         and all(receipt.get(key) is True for key in required) and receipt.get('cleanupErrors') == [],
         'Mac updater keychain activation, process exit or exact cleanup did not complete')
    need(receipt.get('testOnly') is True and receipt.get('loginKeychainModified') is False
         and receipt.get('originalSelectionStoredInMemoryOnly') is True
         and receipt.get('cleanupDiagnostics') == []
         and type(receipt.get('isolatedSearchCount')) is int and receipt['isolatedSearchCount'] == 1
         and type(receipt.get('originalSearchCount')) is int and 0 <= receipt['originalSearchCount'] <= 64
         and isinstance(receipt.get('originalSelectionSHA256'), str)
         and re.fullmatch('[0-9a-f]{64}', receipt['originalSelectionSHA256']),
         'Mac updater did not prove one disposable keychain and unchanged original selection')
    need(json.dumps(facts.get('keychain'), sort_keys=True) == json.dumps(receipt, sort_keys=True),
         'Mac updater embedded keychain receipt differs from its raw artifact')
    scope = facts.get('keychainScope')
    need(isinstance(scope, dict)
         and set(scope) == {'enabled', 'boundary', 'oldWriteInsideScope', 'newReadBeforeRestore'}
         and scope.get('boundary') == 'oldWrite -> native45 -> native46 -> newRead'
         and all(scope.get(key) is True for key in ('enabled', 'oldWriteInsideScope', 'newReadBeforeRestore')),
         'Mac updater profile must use one keychain for all four native processes')
    exit_ = facts.get('keychainNativeExit')
    exits = ('rawLifecycleVerified', 'profileNativeExitsVerified', 'fourDistinctNativeProcessesVerified',
             'ownedBundleEmpty', 'confirmedBeforeRestore')
    need(isinstance(exit_, dict)
         and set(exit_) == set(exits) and all(exit_.get(key) is True for key in exits),
         'Mac updater lifecycles or owned-process absence were not confirmed before restoration')
    return sha(raw)


def verify(read, *, expected_platform, expected_arch, expected_package=None, expected_packages=None):
    result = _verify_retained(read, expected_platform=expected_platform, expected_arch=expected_arch,
                              expected_package=expected_package, expected_packages=expected_packages)
    if expected_platform == 'darwin':
        raw, facts = U['read_json'](read, NAME)
        need(result['inputs'].get(NAME) == sha(raw), 'Mac updater report changed during independent verification')
        result['inputs'][KEYCHAIN] = keychain_evidence(read, facts)
    return result
