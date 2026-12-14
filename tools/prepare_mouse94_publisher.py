#!/usr/bin/env python3
"""Prepare local Mac94 publisher files from immutable publisher93 code.

This only writes local source files. Unknown source/run/artifact pins are null and
the resulting template refuses publication. --bind accepts a separately reviewed
real pin after successful CI, preserving the publisher's closed static checks.
"""
import argparse
import ast
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = '99d4ef4ec50646962a35dd089d53adace3eb8f08'
FEED93 = '112b81e23b32f4ad1efa42b172e4574dcf7802cc'
PUBLISH_BRANCH = 'mouse/publish94-macos-regression'
SOURCE_BRANCH = 'mouse/regression94-tests'
SOURCES = (
    '.github/workflows/publish-mouse693-macos.yml',
    'tools/mouse693-macos-publish.py',
    'tools/mouse693-macos-site.py',
    'tools/test_mouse693_macos_publish.py',
    'tools/test_mouse693_macos_site.py',
)


def change(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f'Template anchor changed: {old[:100]!r}: {text.count(old)} != {count}')
    return text.replace(old, new)


def assignments(text, replacements):
    lines = text.splitlines(keepends=True)
    spans = []
    for statement in ast.parse(text).body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if isinstance(target, ast.Name) and target.id in replacements:
                spans.append((statement.lineno - 1, statement.end_lineno,
                              target.id + ' = ' + repr(replacements[target.id]) + '\n'))
    if len(spans) != len(replacements):
        raise ValueError('Missing or duplicate static publication pins')
    for start, stop, replacement in reversed(spans):
        lines[start:stop] = [replacement]
    return ''.join(lines)


def read_base(path):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', BASE + ':' + path], text=True)


def bump(text):
    for old, new in (
        ('macos-15', 'macos-26'),
        ('mouse/chatgpt93-restore', SOURCE_BRANCH),
        ('mouse/publish93-macos-chatgpt', PUBLISH_BRANCH),
        ('mouse693', 'mouse694'), ('MOUSE_693', 'MOUSE_694'),
        ('mouse-macos-ui93.yml', 'mouse-macos-ui94.yml'),
        ('account693', 'account694'), ('account-upgrade93.json', 'account-upgrade94.json'),
        ('mouse93', 'mouse94'), ('Mouse93', 'Mouse94'), ('Mac93', 'Mac94'),
        ('mac93_', 'mac94_'), ('desktop93', 'desktop94'), ('source93', 'source94'),
        ('6.0.93', '6.0.94'), ('91 to 93', '91 to 94'), ('90 to 93', '90 to 94'),
    ):
        text = text.replace(old, new)
    return text


def source_tip_checks(text):
    guard = '''def verify_source_tip(pin):
    require(pin.get('branch') == SOURCE_BRANCH and pin.get('source') == SOURCE,
            'Current source tip requires the reviewed branch and source pin')
    ref = api(f'repos/{SOURCE_REPO}/git/ref/heads/{SOURCE_BRANCH}')
    require(isinstance(ref, dict) and ref.get('ref') == 'refs/heads/' + SOURCE_BRANCH
            and isinstance(ref.get('object'), dict) and ref['object'].get('type') == 'commit'
            and ref['object'].get('sha') == pin['source'],
            'Source branch advanced or changed; review a successful run of the current tip before publication')
    return ref


def source_bound_write(pin, operation, *args, **kwargs):
    # Do not reuse a check from preparation or a previous asset upload. A second
    # chat may advance the source during this run; each remote write reads it again.
    verify_source_tip(pin)
    return operation(*args, **kwargs)


'''
    text = change(text, 'def source_provenance(pin):\n', guard + 'def source_provenance(pin):\n    tip = verify_source_tip(pin)\n')
    text = change(text, "result = {'scope': pin['scope'], 'run': run, 'jobs': {}, 'artifacts': {}}",
                  "result = {'scope': pin['scope'], 'sourceTip': tip, 'run': run, 'jobs': {}, 'artifacts': {}}")
    for old, new in (
        ("release = api(f'{base}/releases', 'POST',", "release = source_bound_write(pin, api, f'{base}/releases', 'POST',"),
        ("upload_asset(release['id'], release_dir / name)", "source_bound_write(pin, upload_asset, release['id'], release_dir / name)"),
        ("release = api(f'{base}/releases/{item[\"id\"]}', 'PATCH',", "release = source_bound_write(pin, api, f'{base}/releases/{item[\"id\"]}', 'PATCH',"),
        ("tree = api(f'{base}/git/trees', 'POST',", "tree = source_bound_write(pin, api, f'{base}/git/trees', 'POST',"),
        ("commit = api(f'{base}/git/commits', 'POST',", "commit = source_bound_write(pin, api, f'{base}/git/commits', 'POST',"),
        ("api(f'{base}/git/refs/heads/main', 'PATCH',", "source_bound_write(pin, api, f'{base}/git/refs/heads/main', 'PATCH',"),
    ):
        text = change(text, old, new)
    return text


def source_tip_tests(text):
    tests = '''    def test_advanced_source_tip_blocks_remote_writes_despite_a_reviewed_green_run(self):
        self.load(self.doc)  # Exact reviewed SHA/run/artifact pins remain valid.
        endpoint = f'repos/{pub.SOURCE_REPO}/git/ref/heads/{pub.SOURCE_BRANCH}'
        expected = {'ref': 'refs/heads/' + pub.SOURCE_BRANCH,
                    'object': {'type': 'commit', 'sha': self.doc['source']}}
        invalid = [None, {}, {**expected, 'object': {'type': 'commit', 'sha': 'a' * 40}},
                   {**expected, 'ref': 'refs/heads/main'},
                   {**expected, 'object': {'type': 'tag', 'sha': self.doc['source']}}]
        for ref in invalid:
            with self.subTest(ref=ref), patch.object(pub, 'api', return_value=ref) as api:
                with self.assertRaisesRegex(ValueError, 'Source branch advanced or changed'):
                    pub.source_bound_write(self.doc, pub.api,
                                           f'repos/{pub.RELEASE_REPO}/releases', 'POST', {'draft': True})
                api.assert_called_once_with(endpoint)
            with self.subTest(upload=ref), patch.object(pub, 'api', return_value=ref) as api, \\
                    patch.object(pub, 'upload_asset') as upload:
                with self.assertRaisesRegex(ValueError, 'Source branch advanced or changed'):
                    pub.source_bound_write(self.doc, upload, 123, self.temp / 'candidate.dmg')
                api.assert_called_once_with(endpoint)
                upload.assert_not_called()

    def test_source_tip_is_rechecked_before_each_write_and_not_cached_from_preparation(self):
        endpoint = f'repos/{pub.SOURCE_REPO}/git/ref/heads/{pub.SOURCE_BRANCH}'
        head = {'ref': 'refs/heads/' + pub.SOURCE_BRANCH,
                'object': {'type': 'commit', 'sha': self.doc['source']}}
        writes = []

        def remote(path, method='GET', data=None):
            if path == endpoint:
                self.assertEqual(method, 'GET')
                return deepcopy(head)
            writes.append((path, method, data))
            return {'id': 123}

        release = f'repos/{pub.RELEASE_REPO}/releases'
        with patch.object(pub, 'api', side_effect=remote) as api:
            self.assertEqual(pub.source_bound_write(self.doc, pub.api, release, 'POST', {'draft': True}), {'id': 123})
            head['object']['sha'] = 'a' * 40
            with self.assertRaisesRegex(ValueError, 'Source branch advanced or changed'):
                pub.source_bound_write(self.doc, pub.api, release + '/123', 'PATCH', {'draft': False})
        self.assertEqual(writes, [(release, 'POST', {'draft': True})])
        self.assertEqual([call.args[0] for call in api.call_args_list].count(endpoint), 2)

'''
    return change(text, '    def test_current_source_and_fresh_upgrade_evidence_use_the_same_paths(self):\n',
                  tests + '    def test_current_source_and_fresh_upgrade_evidence_use_the_same_paths(self):\n')


def native_stop_checks(text):
    text = change(text, 'import hashlib\n', 'import hashlib\nimport importlib.util\n')
    text = change(text, 'def installed_verify(source_tree, proof, package, pin, execution=None):\n', "def native_stop_verify(source_tree, proof):\n    # The full installed reader below already binds these raw facts to the\n    # package, source and execution. Reuse its exact cancellation reader before\n    # emitting an explicit guarantee; a stored summary boolean is not evidence.\n    path = Path(source_tree) / 'tools/mouse694-room-capture-evidence.py'\n    require(path.is_file() and not path.is_symlink(), 'Exact source native Stop reader required')\n    spec = importlib.util.spec_from_file_location('mouse694_native_stop_evidence', path)\n    require(spec is not None and spec.loader is not None, 'Source native Stop reader cannot be loaded')\n    reader = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(reader)\n    checker = getattr(reader, 'verify_native_cancellation', None)\n    require(callable(checker), 'Source native Stop cancellation reader required')\n    raw = read(Path(proof) / 'room-capture/room-capture-native.json')\n    native = raw.get('nativeInput') if isinstance(raw, dict) else None\n    require(isinstance(native, dict), 'Raw native input proof required for Stop cancellation')\n    checker(native.get('cancellation'))\n    return True\n\n\ndef installed_verify(source_tree, proof, package, pin, execution=None):\n")
    text = change(text, "    return {'systemIcon': registration_diagnostics(proof),\n", "    return {'systemIcon': registration_diagnostics(proof),\n            'nativeStopCancellationVerified': native_stop_verify(source_tree, proof),\n")
    text = change(text, "                        'roomCaptureVerified': True, 'relayImageContractVerified': True,\n", "                        'roomCaptureVerified': True, 'relayImageContractVerified': True,\n                        'nativeStopCancellationVerified': True,\n")
    return text


def native_stop_tests(text):
    text = change(text, "                patch.object(pub, 'registration_diagnostics', return_value={}):\n", "                patch.object(pub, 'registration_diagnostics', return_value={}), \\\n                patch.object(pub, 'native_stop_verify', return_value=True) as native_stop:\n")
    text = change(text, "            self.assertEqual(set(summary), {'systemIcon', 'updater', 'previous93', 'previous91', 'previous90', 'account', 'control', 'roomCapture'})\n", "            self.assertEqual(set(summary), {'systemIcon', 'updater', 'previous93', 'previous91', 'previous90', 'account', 'control', 'roomCapture', 'nativeStopCancellationVerified'})\n            self.assertIs(summary['nativeStopCancellationVerified'], True)\n            native_stop.assert_called_once_with(self.temp.resolve(), proof.resolve())\n")
    text = change(text, '    def test_launch_services_records_each_upgrade_and_rejects_stale_icon(self):\n', '    def test_native_stop_reads_raw_cancellation_and_refuses_summary_only_claims(self):\n        tree, proof = self.temp / \'source\', self.temp / \'proof\'\n        reader = tree / \'tools/mouse694-room-capture-evidence.py\'\n        reader.parent.mkdir(parents=True)\n        # This isolated reader sentinel proves delegation receives the raw\n        # cancellation record. The reviewed source owns the full native schema.\n        reader.write_text("def verify_native_cancellation(report):\\n"\n                          "    if report != {\'rawCapturedPointer\': \'checked\'}:\\n"\n                          "        raise ValueError(\'strict cancellation reader refused raw facts\')\\n")\n        raw = proof / \'room-capture/room-capture-native.json\'\n        pub.write(raw, {\'nativeInput\': {\'cancellation\': {\'rawCapturedPointer\': \'checked\'}}})\n        self.assertIs(pub.native_stop_verify(tree, proof), True)\n        for value in ({\'nativeStopCancellationVerified\': True},\n                      {\'nativeInput\': {\'nativeStopCancellationVerified\': True}},\n                      {\'nativeInput\': {\'cancellation\': None}},\n                      {\'nativeInput\': {\'cancellation\': True}},\n                      {\'nativeInput\': {\'cancellation\': {}}}):\n            with self.subTest(value=value):\n                pub.write(raw, value)\n                with self.assertRaises(ValueError):\n                    pub.native_stop_verify(tree, proof)\n        reader.write_text(\'nativeStopCancellationVerified = True\\n\')\n        with self.assertRaisesRegex(ValueError, \'Source native Stop cancellation reader required\'):\n            pub.native_stop_verify(tree, proof)\n\n    def test_failed_full_install_reader_cannot_emit_stop_verified_receipt(self):\n        with patch.object(pub.subprocess, \'run\', side_effect=subprocess.CalledProcessError(1, \'reader\')), \\\n                patch.object(pub, \'native_stop_verify\') as native_stop, \\\n                self.assertRaises(subprocess.CalledProcessError):\n            pub.installed_verify(self.temp, self.temp, self.temp, self.doc)\n        native_stop.assert_not_called()\n\n    def test_launch_services_records_each_upgrade_and_rejects_stale_icon(self):\n')
    return text


def publication_workflow_guard(text):
    text = change(text, '  cancel-in-progress: false\n', "  cancel-in-progress: ${{ github.event.head_commit.message == 'Block outdated Mac94 publication pending urgent control fixes' }}\n")
    text = change(text, '    - name: Verify refusal cases before any publication mutation\n', "    - name: Refuse a source superseded by the requested urgent corrections\n      run: |\n        python3 -B - <<'PY'\n        import json, urllib.request\n        from pathlib import Path\n        pin = json.loads(Path('tools/mouse694-macos-pin.json').read_text())\n        expected_ref = 'refs/heads/mouse/regression94-tests'\n        request = urllib.request.Request(\n            'https://api.github.com/repos/jeep-jim/OSMINOG/git/ref/heads/mouse/regression94-tests',\n            headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'Mouse94-publication'})\n        with urllib.request.urlopen(request, timeout=30) as response:\n            actual = json.load(response)\n        if (actual.get('ref') != expected_ref or actual.get('object', {}).get('type') != 'commit'\n                or actual['object']['sha'] != pin['source']):\n            raise SystemExit('Publication blocked: reviewed source was superseded. Include urgent control and image corrections, then review the new successful run.')\n        print('Pinned source is still the requested source branch head.')\n        PY\n    - name: Verify refusal cases before any publication mutation\n")
    return text


def editor_transfer_files(files):
    # Exact additions to the immutable publisher93 adaptation. No source
    # receipt can replace the independent mounted-DMG editor execution.
    changes = {
        '.github/workflows/publish-mouse694-macos.yml': [
            ("        console.log('Verified app.asar resources:', names.length);\n        JS\n    - uses: actions/setup-node@v4\n      with: {node-version: '24'}\n", '        console.log(\'Verified app.asar resources:\', names.length);\n        JS\n    - name: Independently repeat native screenshot editing, exact private PNG paste and explicit send\n      working-directory: source/desktop\n      env:\n        MOUSE_694_SOURCE: ${{ needs.preflight.outputs.source }}\n        MOUSE_694_SOURCE_RUN: ${{ needs.preflight.outputs.source_run }}\n        MOUSE_694_SOURCE_ATTEMPT: ${{ needs.preflight.outputs.source_attempt }}\n      run: |\n        set -euo pipefail\n        dmg="$RUNNER_TEMP/mouse94-prepared/candidates/macos/Mouse-Browser-6.0.94-mac-arm64.dmg"\n        mount="$(mktemp -d "$RUNNER_TEMP/mouse94-editor-volume.XXXXXXXX")"\n        hdiutil attach "$dmg" -readonly -nobrowse -mountpoint "$mount"\n        trap \'hdiutil detach "$mount"\' EXIT\n        export MOUSE_TEST_PROFILE="$(mktemp -d "$RUNNER_TEMP/mouse-gesture-profile.XXXXXXXX")"\n        export MAC_EXE="$mount/Mouse Browser.app/Contents/MacOS/Mouse Browser"\n        python3 -B - <<\'PY\'\n        import hashlib, json, os, pathlib, shutil, subprocess\n        executable = pathlib.Path(os.environ[\'MAC_EXE\']).resolve()\n        bundle = executable.parents[2]\n        members = {\'executable\': \'Contents/MacOS/Mouse Browser\', \'asar\': \'Contents/Resources/app.asar\',\n                   \'nativeAddon\': \'Contents/Resources/app.asar.unpacked/mouse-native-menu.node\'}\n        def identity(path):\n            if not path.is_file() or path.is_symlink():\n                raise RuntimeError(\'Expected a regular installed proof member: \' + str(path))\n            with path.open(\'rb\') as stream:\n                digest = hashlib.file_digest(stream, \'sha256\').hexdigest()\n            return {\'size\': path.stat().st_size, \'sha256\': digest}\n        installed = {name: identity(bundle / path) for name, path in members.items()}\n        child = subprocess.Popen([str(executable), \'--mouse-668-gesture-smoke\'],\n                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors=\'replace\')\n        try:\n            stdout, _ = child.communicate(timeout=240)\n        except subprocess.TimeoutExpired:\n            child.kill()\n            stdout, _ = child.communicate()\n            print(stdout, flush=True)\n            raise\n        result = subprocess.CompletedProcess(child.args, child.returncode, stdout)\n        print(result.stdout, flush=True)\n        result.check_returncode()\n        if installed != {name: identity(bundle / path) for name, path in members.items()}:\n            raise RuntimeError(\'Fresh native editor changed installed package bytes\')\n        profile = pathlib.Path(os.environ[\'MOUSE_TEST_PROFILE\']).resolve()\n        log = (profile / \'mouse-startup.log\').read_text()\n        if \'MOUSE_READY 6.0.94\' not in log or \'STARTUP_FAILED\' in log or \'PRELOAD_ERROR\' in log:\n            raise RuntimeError(\'Fresh native editor startup failed\')\n        lines = result.stdout.splitlines()\n        for marker in (\'MOUSE_668_WELCOME_OK\', \'MOUSE_694_VOICE_OFF_OK\', \'MOUSE_694_WINDOW13_OK\',\n                       \'MOUSE_694_PANEL_OK\', \'MOUSE_694_LOCAL_DIALOGUE_OK\', \'MOUSE_694_GRID_OK\',\n                       \'MOUSE_694_HOME_SWITCH_OK\', \'MOUSE_694_CHATGPT_ONLY_OK\', \'MOUSE_694_SESSION_CONSENT_OK\',\n                       \'MOUSE_694_MASCOT_OK\', \'MOUSE_694_PERMISSIONS_OK\', \'MOUSE_694_SHELL_FUNCTIONS_OK\',\n                       \'MOUSE_694_EDITOR_TRANSFER_OK\', \'MOUSE_694_CONTEXT_CONTINUITY_OK\',\n                       \'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK\', \'MOUSE_694_PRIVATE_OK\'):\n            if lines.count(marker) != 1:\n                raise RuntimeError(\'Missing or ambiguous fresh native marker: \' + marker)\n        if sum(line.startswith(\'MOUSE_668_GESTURES_OK\') for line in lines) != 1:\n            raise RuntimeError(\'Missing or ambiguous full packaged gesture acceptance\')\n        proof = pathlib.Path(os.environ[\'RUNNER_TEMP\']) / \'mouse94-publisher-macos\'\n        proof.mkdir(parents=True, exist_ok=True)\n        editor = proof / \'editor-transfer\'\n        shutil.copytree(profile / \'editor-transfer\', editor)\n        raw = json.loads((editor / \'editor-transfer-native.json\').read_text())\n        native = raw.get(\'native\', {})\n        if (raw.get(\'passed\') is not True or native.get(\'pid\') != child.pid\n                or native.get(\'executable\') != str(executable) or native.get(\'profileName\') != profile.name):\n            raise RuntimeError(\'Screenshot editor proof belongs to another installed process\')\n        reports = {name: identity(editor / name) for name in\n                   (\'editor-transfer-native.json\', \'editor-transfer-before.png\',\n                    \'editor-transfer-preview.png\', \'editor-transfer-pasted.png\')}\n        witness = {\'schema\': 1, \'version\': \'6.0.94\', \'source\': os.environ[\'MOUSE_694_SOURCE\'],\n                   \'sourceRun\': os.environ[\'MOUSE_694_SOURCE_RUN\'], \'sourceAttempt\': os.environ[\'MOUSE_694_SOURCE_ATTEMPT\'],\n                   \'execution\': {\'source\': os.environ[\'GITHUB_SHA\'], \'run\': os.environ[\'GITHUB_RUN_ID\'],\n                                 \'attempt\': os.environ[\'GITHUB_RUN_ATTEMPT\']},\n                   \'fixtureOnly\': True, \'physicalUserDeviceVerified\': False, \'passed\': True,\n                   \'installed\': installed, \'files\': reports,\n                   \'native\': {\'pid\': child.pid, \'executable\': str(executable), \'profileName\': profile.name,\n                              \'sameOwnedExecutable\': True, \'exit\': {\'code\': child.returncode, \'signal\': None}}}\n        (editor / \'editor-transfer-install.json\').write_text(json.dumps(witness, indent=2) + \'\\n\')\n        PY\n    - uses: actions/setup-node@v4\n      with: {node-version: \'24\'}\n'),
        ],
        'tools/mouse694-macos-publish.py': [
            ("              'room-capture/room-capture-keychain.json', 'room-capture/room-capture-preview.png',\n              'room-capture/room-capture-local.png', 'room-capture/relay-image-contract.json',\n              'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',\n              'upgrades/mac93/mouse-637-upgrade.json',\n", "              'room-capture/room-capture-keychain.json', 'room-capture/room-capture-preview.png',\n              'room-capture/room-capture-local.png', 'room-capture/relay-image-contract.json',\n              'editor-transfer/editor-transfer-native.json', 'editor-transfer/editor-transfer-install.json',\n              'editor-transfer/editor-transfer-before.png', 'editor-transfer/editor-transfer-preview.png',\n              'editor-transfer/editor-transfer-pasted.png',\n              'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',\n              'upgrades/mac93/mouse-637-upgrade.json',\n"),
            ("                'permissionsMarker': 'MOUSE_694_PERMISSIONS_OK',\n                'shellFunctionsMarker': 'MOUSE_694_SHELL_FUNCTIONS_OK',\n                'contextContinuityMarker': 'MOUSE_694_CONTEXT_CONTINUITY_OK',\n                'permissionEditFixtureMarker': 'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',\n", "                'permissionsMarker': 'MOUSE_694_PERMISSIONS_OK',\n                'shellFunctionsMarker': 'MOUSE_694_SHELL_FUNCTIONS_OK',\n                'editorTransferMarker': 'MOUSE_694_EDITOR_TRANSFER_OK',\n                'contextContinuityMarker': 'MOUSE_694_CONTEXT_CONTINUITY_OK',\n                'permissionEditFixtureMarker': 'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',\n"),
            ('\n\ndef installed_verify(source_tree, proof, package, pin, execution=None):\n    source_tree, proof, package = map(lambda p: Path(p).resolve(), (source_tree, proof, package))\n', "\n\ndef native_editor_verify(source_tree, proof, pin, execution=None):\n    # Reuse the exact source's independent PNG reader. It verifies the freshly\n    # edited pixels and exact paste/send bytes, not a stored success boolean.\n    path = Path(source_tree) / 'tools/mouse694-room-capture-evidence.py'\n    require(path.is_file() and not path.is_symlink(), 'Exact source native editor reader required')\n    spec = importlib.util.spec_from_file_location('mouse694_native_editor_evidence', path)\n    require(spec is not None and spec.loader is not None, 'Source native editor reader cannot be loaded')\n    reader = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(reader)\n    checker = getattr(reader, 'verify_editor_transfer', None)\n    require(callable(checker), 'Source native editor transfer reader required')\n    source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}\n    installed = read(Path(proof) / 'upgrades/account92/account694-upgrade.json').get('installed94')\n    require(isinstance(installed, dict), 'Verified installed editor package identity required')\n    summary = checker(Path(proof) / 'editor-transfer', installed, source, execution or source)\n    require(isinstance(summary, dict) and summary.get('nativeEditorTransferVerified') is True\n            and summary.get('fixtureOnly') is True and summary.get('physicalUserDeviceVerified') is False,\n            'Independent installed editor transfer verification required')\n    return True\n\n\ndef installed_verify(source_tree, proof, package, pin, execution=None):\n    source_tree, proof, package = map(lambda p: Path(p).resolve(), (source_tree, proof, package))\n"),
            ("    return {'systemIcon': registration_diagnostics(proof),\n            'nativeStopCancellationVerified': native_stop_verify(source_tree, proof),\n            'updater': identity(proof / 'upgrades/mac92/upgrade-acceptance.json'),\n            'previous93': identity(proof / 'upgrades/mac93/upgrade-acceptance.json'),\n", "    return {'systemIcon': registration_diagnostics(proof),\n            'nativeStopCancellationVerified': native_stop_verify(source_tree, proof),\n            'nativeEditorTransferVerified': native_editor_verify(source_tree, proof, pin, execution),\n            'updater': identity(proof / 'upgrades/mac92/upgrade-acceptance.json'),\n            'previous93': identity(proof / 'upgrades/mac93/upgrade-acceptance.json'),\n"),
            ("                            'keychain': identity(proof / 'room-capture/room-capture-keychain.json'),\n                            'relay': identity(proof / 'room-capture/relay-image-contract.json')},\n            'control': {'native': identity(proof / 'control/control-native.json'),\n                        'keychain': identity(proof / 'control/control-keychain.json')}}\n", "                            'keychain': identity(proof / 'room-capture/room-capture-keychain.json'),\n                            'relay': identity(proof / 'room-capture/relay-image-contract.json')},\n            'editorTransfer': {name: identity(proof / 'editor-transfer' / ('editor-transfer-' + name + suffix))\n                               for name, suffix in (('native', '.json'), ('install', '.json'),\n                                                    ('before', '.png'), ('preview', '.png'), ('pasted', '.png'))},\n            'control': {'native': identity(proof / 'control/control-native.json'),\n                        'keychain': identity(proof / 'control/control-keychain.json')}}\n"),
            ("                                       {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'],\n                                        'attempt': os.environ['GITHUB_RUN_ATTEMPT']})\n            require(all(summary[key] != receipt['sourceVerified']['macos'][key] for key in ('account', 'updater', 'control', 'previous93', 'previous91', 'previous90', 'roomCapture')),\n                    'Reused source receipts cannot substitute for fresh publisher installation')\n            receipt['fresh'][kind] = {'provenance': provenance, 'summary': summary}\n", "                                       {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'],\n                                        'attempt': os.environ['GITHUB_RUN_ATTEMPT']})\n            require(all(summary[key] != receipt['sourceVerified']['macos'][key] for key in ('account', 'updater', 'control', 'previous93', 'previous91', 'previous90', 'roomCapture', 'editorTransfer')),\n                    'Reused source receipts cannot substitute for fresh publisher installation')\n            receipt['fresh'][kind] = {'provenance': provenance, 'summary': summary}\n"),
            ("                        'roomCaptureVerified': True, 'relayImageContractVerified': True,\n                        'nativeStopCancellationVerified': True,\n                        'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalTVVerified': False, 'pass': True})\n        record()\n", "                        'roomCaptureVerified': True, 'relayImageContractVerified': True,\n                        'nativeStopCancellationVerified': True,\n                        'nativeEditorTransferVerified': True,\n                        'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalTVVerified': False, 'pass': True})\n        record()\n"),
        ],
        'tools/mouse694-macos-site.py': [
            ("            and receipt.get('roomCaptureVerified') is True and receipt.get('relayImageContractVerified') is True\n            and receipt.get('nativeStopCancellationVerified') is True\n            and receipt.get('mouseTvPreserved') is True\n            and receipt.get('physicalPhoneVerified') is False and receipt.get('fullAcceptance') is False,\n", "            and receipt.get('roomCaptureVerified') is True and receipt.get('relayImageContractVerified') is True\n            and receipt.get('nativeStopCancellationVerified') is True\n            and receipt.get('nativeEditorTransferVerified') is True\n            and receipt.get('mouseTvPreserved') is True\n            and receipt.get('physicalPhoneVerified') is False and receipt.get('fullAcceptance') is False,\n"),
        ],
        'tools/test_mouse694_macos_publish.py': [
            ('"""Offline refusal controls for the Mac94 publisher. No API mutations or native launches."""\nimport base64\nfrom copy import deepcopy\nimport importlib.util\nimport hashlib\nimport json\nimport os\n', '"""Offline refusal controls for the Mac94 publisher. No API mutations or native launches."""\nimport base64\nimport contextlib\nfrom copy import deepcopy\nimport importlib.util\nimport hashlib\nimport io\nimport json\nimport os\n'),
            ("            'room-capture/room-capture-keychain.json', 'room-capture/room-capture-preview.png',\n            'room-capture/room-capture-local.png', 'room-capture/relay-image-contract.json',\n            'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',\n            'upgrades/mac93/mouse-637-upgrade.json',\n", "            'room-capture/room-capture-keychain.json', 'room-capture/room-capture-preview.png',\n            'room-capture/room-capture-local.png', 'room-capture/relay-image-contract.json',\n            'editor-transfer/editor-transfer-native.json', 'editor-transfer/editor-transfer-install.json',\n            'editor-transfer/editor-transfer-before.png', 'editor-transfer/editor-transfer-preview.png',\n            'editor-transfer/editor-transfer-pasted.png',\n            'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',\n            'upgrades/mac93/mouse-637-upgrade.json',\n"),
            ("                        permissionsMarker='MOUSE_694_PERMISSIONS_OK',\n                        shellFunctionsMarker='MOUSE_694_SHELL_FUNCTIONS_OK',\n                        contextContinuityMarker='MOUSE_694_CONTEXT_CONTINUITY_OK',\n                        permissionEditFixtureMarker='MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',\n", "                        permissionsMarker='MOUSE_694_PERMISSIONS_OK',\n                        shellFunctionsMarker='MOUSE_694_SHELL_FUNCTIONS_OK',\n                        editorTransferMarker='MOUSE_694_EDITOR_TRANSFER_OK',\n                        contextContinuityMarker='MOUSE_694_CONTEXT_CONTINUITY_OK',\n                        permissionEditFixtureMarker='MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',\n"),
            ("        for name in ('room-capture-native.json', 'room-capture-install.json', 'room-capture-keychain.json', 'relay-image-contract.json'):\n            pub.write(proof / 'room-capture' / name, {})\n        with patch.object(pub.subprocess, 'run') as launch, patch.dict(os.environ, {'GH_TOKEN': 'test'}), \\\n                patch.object(pub, 'registration_diagnostics', return_value={}), \\\n                patch.object(pub, 'native_stop_verify', return_value=True) as native_stop:\n            summary = pub.installed_verify(self.temp, proof, self.temp, self.doc,\n                                           {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})\n            self.assertEqual(set(summary), {'systemIcon', 'updater', 'previous93', 'previous91', 'previous90', 'account', 'control', 'roomCapture', 'nativeStopCancellationVerified'})\n            self.assertIs(summary['nativeStopCancellationVerified'], True)\n            native_stop.assert_called_once_with(self.temp.resolve(), proof.resolve())\n            args = launch.call_args.args[0]\n            self.assertIn('--verify-only', args)\n", "        for name in ('room-capture-native.json', 'room-capture-install.json', 'room-capture-keychain.json', 'relay-image-contract.json'):\n            pub.write(proof / 'room-capture' / name, {})\n        for name in ('native.json', 'install.json', 'before.png', 'preview.png', 'pasted.png'):\n            pub.write(proof / 'editor-transfer' / ('editor-transfer-' + name), {})\n        with patch.object(pub.subprocess, 'run') as launch, patch.dict(os.environ, {'GH_TOKEN': 'test'}), \\\n                patch.object(pub, 'registration_diagnostics', return_value={}), \\\n                patch.object(pub, 'native_stop_verify', return_value=True) as native_stop, \\\n                patch.object(pub, 'native_editor_verify', return_value=True) as native_editor:\n            summary = pub.installed_verify(self.temp, proof, self.temp, self.doc,\n                                           {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})\n            self.assertEqual(set(summary), {'systemIcon', 'updater', 'previous93', 'previous91', 'previous90', 'account', 'control', 'roomCapture', 'editorTransfer', 'nativeStopCancellationVerified', 'nativeEditorTransferVerified'})\n            self.assertIs(summary['nativeStopCancellationVerified'], True)\n            self.assertIs(summary['nativeEditorTransferVerified'], True)\n            native_stop.assert_called_once_with(self.temp.resolve(), proof.resolve())\n            native_editor.assert_called_once_with(self.temp.resolve(), proof.resolve(), self.doc,\n                                                  {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})\n            args = launch.call_args.args[0]\n            self.assertIn('--verify-only', args)\n"),
            ('            pub.installed_verify(self.temp, self.temp, self.temp, self.doc)\n        native_stop.assert_not_called()\n\n    def test_launch_services_records_each_upgrade_and_rejects_stale_icon(self):\n', '            pub.installed_verify(self.temp, self.temp, self.temp, self.doc)\n        native_stop.assert_not_called()\n\n    def test_editor_requires_the_source_pixel_reader_and_exact_execution(self):\n        tree, proof = self.temp / \'source\', self.temp / \'proof\'\n        reader = tree / \'tools/mouse694-room-capture-evidence.py\'\n        reader.parent.mkdir(parents=True)\n        pub.write(proof / \'upgrades/account92/account694-upgrade.json\', {\'installed94\': {\'asarSha256\': \'1\' * 64}})\n        source = {\'sha\': self.doc[\'source\'], \'runId\': str(self.doc[\'run\']), \'attempt\': str(self.doc[\'attempt\'])}\n        execution = {\'sha\': \'b\' * 40, \'runId\': \'123\', \'attempt\': \'1\'}\n        result = {\'nativeEditorTransferVerified\': True, \'fixtureOnly\': True, \'physicalUserDeviceVerified\': False}\n        prefix = (\'def verify_editor_transfer(directory, installed, source, execution):\\n\'\n                  \'    if (str(directory), installed, source, execution) != \' +\n                  repr((str(proof / \'editor-transfer\'), {\'asarSha256\': \'1\' * 64}, source, execution)) + \':\\n\'\n                  "        raise ValueError(\'another source or native execution\')\\n")\n        reader.write_text(prefix + \'    return \' + repr(result) + \'\\n\')\n        self.assertIs(pub.native_editor_verify(tree, proof, self.doc, execution), True)\n        with self.assertRaisesRegex(ValueError, \'another source or native execution\'):\n            pub.native_editor_verify(tree, proof, self.doc)\n        for field, value in [(\'nativeEditorTransferVerified\', False), (\'nativeEditorTransferVerified\', 1),\n                             (\'fixtureOnly\', False), (\'physicalUserDeviceVerified\', True)]:\n            reader.write_text(prefix + \'    return \' + repr({**result, field: value}) + \'\\n\')\n            with self.subTest(field=field, value=value), self.assertRaises(ValueError):\n                pub.native_editor_verify(tree, proof, self.doc, execution)\n        reader.write_text(\'nativeEditorTransferVerified = True\\n\')\n        with self.assertRaisesRegex(ValueError, \'Source native editor transfer reader required\'):\n            pub.native_editor_verify(tree, proof, self.doc, execution)\n\n    def test_fresh_editor_wrapper_binds_new_process_package_and_publisher_execution(self):\n        # Exercise the real inline witness writer with an explicitly simulated\n        # child. The independent PNG reader has its own raw-pixel refusal tests.\n        workflow = (ROOT / pub.WORKFLOW).read_text()\n        step = workflow.split(\'    - name: Independently repeat native screenshot editing, exact private PNG paste and explicit send\\n\', 1)[1]\n        step = step.split(\'    - uses: actions/setup-node@v4\\n\', 1)[0]\n        script = textwrap.dedent(step.split("        python3 -B - <<\'PY\'\\n", 1)[1].rsplit(\'        PY\\n\', 1)[0])\n        code = compile(script, \'fresh-native-editor-witness\', \'exec\')\n        markers = [\'MOUSE_668_WELCOME_OK\', \'MOUSE_694_VOICE_OFF_OK\', \'MOUSE_694_WINDOW13_OK\',\n                   \'MOUSE_694_PANEL_OK\', \'MOUSE_694_LOCAL_DIALOGUE_OK\', \'MOUSE_694_GRID_OK\',\n                   \'MOUSE_694_HOME_SWITCH_OK\', \'MOUSE_694_CHATGPT_ONLY_OK\', \'MOUSE_694_SESSION_CONSENT_OK\',\n                   \'MOUSE_694_MASCOT_OK\', \'MOUSE_694_PERMISSIONS_OK\', \'MOUSE_694_SHELL_FUNCTIONS_OK\',\n                   \'MOUSE_694_EDITOR_TRANSFER_OK\', \'MOUSE_694_CONTEXT_CONTINUITY_OK\',\n                   \'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK\', \'MOUSE_694_PRIVATE_OK\',\n                   \'MOUSE_668_GESTURES_OK {"fixture":true}\']\n        for mode in (\'valid\', \'wrong-pid\', \'wrong-executable\', \'missing-marker\', \'repeated-marker\',\n                     \'package-changed\', \'nonzero-exit\', \'timeout\'):\n            with self.subTest(mode=mode):\n                case = self.temp / mode\n                bundle = case / \'mounted\' / \'Mouse Browser.app\'\n                members = {\'executable\': bundle / \'Contents/MacOS/Mouse Browser\',\n                           \'asar\': bundle / \'Contents/Resources/app.asar\',\n                           \'nativeAddon\': bundle / \'Contents/Resources/app.asar.unpacked/mouse-native-menu.node\'}\n                for name, path in members.items():\n                    path.parent.mkdir(parents=True, exist_ok=True)\n                    path.write_bytes((\'installed-fixture-\' + name).encode())\n                profile = case / \'mouse-gesture-profile.ABC123\'\n                stage = profile / \'editor-transfer\'\n                stage.mkdir(parents=True)\n                (profile / \'mouse-startup.log\').write_text(\'MOUSE_READY 6.0.94\\n\')\n                native = {\'pid\': 414 if mode == \'wrong-pid\' else 413, \'profileName\': profile.name,\n                          \'executable\': \'/another.app/Contents/MacOS/Mouse Browser\' if mode == \'wrong-executable\' else str(members[\'executable\'])}\n                pub.write(stage / \'editor-transfer-native.json\', {\'passed\': True, \'native\': native})\n                for name in (\'before\', \'preview\', \'pasted\'):\n                    (stage / (\'editor-transfer-\' + name + \'.png\')).write_bytes((\'fixture-\' + name).encode())\n                lines = list(markers)\n                if mode == \'missing-marker\':\n                    lines.remove(\'MOUSE_694_EDITOR_TRANSFER_OK\')\n                if mode == \'repeated-marker\':\n                    lines.append(\'MOUSE_694_EDITOR_TRANSFER_OK\')\n                stdout = \'\\n\'.join(lines) + \'\\n\'\n\n                class Process:\n                    args = [str(members[\'executable\']), \'--mouse-668-gesture-smoke\']\n                    pid = 413\n                    returncode = 1 if mode == \'nonzero-exit\' else 0\n                    killed = False\n\n                    def communicate(self, timeout=None):\n                        if mode == \'timeout\' and not self.killed:\n                            raise subprocess.TimeoutExpired(self.args, timeout)\n                        if mode == \'package-changed\':\n                            members[\'asar\'].write_bytes(b\'changed after native launch\')\n                        return stdout, None\n\n                    def kill(self):\n                        self.killed = True\n\n                child = Process()\n                env = {\'RUNNER_TEMP\': str(case), \'MAC_EXE\': str(members[\'executable\']),\n                       \'MOUSE_TEST_PROFILE\': str(profile), \'MOUSE_694_SOURCE\': self.doc[\'source\'],\n                       \'MOUSE_694_SOURCE_RUN\': str(self.doc[\'run\']), \'MOUSE_694_SOURCE_ATTEMPT\': str(self.doc[\'attempt\']),\n                       \'GITHUB_SHA\': \'b\' * 40, \'GITHUB_RUN_ID\': \'999\', \'GITHUB_RUN_ATTEMPT\': \'2\'}\n                with patch.dict(os.environ, env), patch.object(subprocess, \'Popen\', return_value=child) as launch, \\\n                        contextlib.redirect_stdout(io.StringIO()):\n                    if mode == \'valid\':\n                        exec(code, {\'__name__\': \'native_editor_wrapper_fixture\'})\n                    else:\n                        with self.assertRaises((RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired)):\n                            exec(code, {\'__name__\': \'native_editor_wrapper_fixture\'})\n                launch.assert_called_once()\n                self.assertEqual(launch.call_args.args[0], child.args)\n                witness = case / \'mouse94-publisher-macos/editor-transfer/editor-transfer-install.json\'\n                if mode != \'valid\':\n                    self.assertFalse(witness.exists())\n                    if mode == \'timeout\':\n                        self.assertTrue(child.killed)\n                    continue\n                report = pub.read(witness)\n                self.assertEqual(report[\'source\'], self.doc[\'source\'])\n                self.assertEqual(report[\'sourceRun\'], str(self.doc[\'run\']))\n                self.assertEqual(report[\'execution\'], {\'source\': \'b\' * 40, \'run\': \'999\', \'attempt\': \'2\'})\n                self.assertEqual(report[\'installed\'], {name: pub.identity(path) for name, path in members.items()})\n                self.assertEqual(report[\'native\'], {\'pid\': 413, \'executable\': str(members[\'executable\']),\n                                                   \'profileName\': profile.name, \'sameOwnedExecutable\': True,\n                                                   \'exit\': {\'code\': 0, \'signal\': None}})\n                self.assertIs(report[\'physicalUserDeviceVerified\'], False)\n                self.assertEqual(report[\'files\'], {path.name: pub.identity(path) for path in stage.iterdir()})\n\n    def test_launch_services_records_each_upgrade_and_rejects_stale_icon(self):\n'),
        ],
        'tools/test_mouse694_macos_site.py': [
            ("               'roomCaptureVerified': True, 'relayImageContractVerified': True,\n               'nativeStopCancellationVerified': True,\n               'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,\n               'scope': 'macos', 'pin': {'scope': 'macos', 'protectedFeeds': protected}, 'releases': {'macos': {}},\n", "               'roomCaptureVerified': True, 'relayImageContractVerified': True,\n               'nativeStopCancellationVerified': True,\n               'nativeEditorTransferVerified': True,\n               'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,\n               'scope': 'macos', 'pin': {'scope': 'macos', 'protectedFeeds': protected}, 'releases': {'macos': {}},\n"),
            ("        with patch.object(M.publisher, 'check_registry_change'):\n            M.validate_receipt(row, 'a' * 40, 123, 1)\n            for field in ('ownerContinuityVerified', 'actual93UpgradeVerified', 'actual92UpgradeVerified', 'actual91UpgradeVerified', 'actual90UpgradeVerified', 'actualSignedIn92UpgradeVerified', 'roomCaptureVerified', 'relayImageContractVerified', 'nativeStopCancellationVerified'):\n                for value in (None, False, 1):\n                    with self.subTest(field=field, value=value), self.assertRaises(ValueError):\n", "        with patch.object(M.publisher, 'check_registry_change'):\n            M.validate_receipt(row, 'a' * 40, 123, 1)\n            for field in ('ownerContinuityVerified', 'actual93UpgradeVerified', 'actual92UpgradeVerified', 'actual91UpgradeVerified', 'actual90UpgradeVerified', 'actualSignedIn92UpgradeVerified', 'roomCaptureVerified', 'relayImageContractVerified', 'nativeStopCancellationVerified', 'nativeEditorTransferVerified'):\n                for value in (None, False, 1):\n                    with self.subTest(field=field, value=value), self.assertRaises(ValueError):\n"),
        ],
    }
    for relative, replacements in changes.items():
        for before, after in replacements:
            files[relative] = change(files[relative], before, after)
    return files

def macos26_tests(text):
    # A fixed source/fresh label is provenance, not an interchangeable pool.
    return change(text, '    def test_advanced_source_tip_blocks_remote_writes_despite_a_reviewed_green_run(self):\n', '    def test_source_pin_requires_only_fixed_macos26(self):\n        self.assertEqual(pub.KINDS[\'macos\'][\'runner\'], \'macos-26\')\n        self.load(self.doc)\n        for runner in (\'macos-15\', \'macos-latest\', \'macos-26-xlarge\', [\'macos-26\'], None):\n            invalid = deepcopy(self.doc)\n            invalid[\'jobs\'][\'mac-candidate\'][\'runner\'] = runner\n            with self.subTest(runner=runner), patch.object(pub, \'api\') as api, \\\n                    self.assertRaisesRegex(ValueError, \'Malformed native job pin: mac-candidate\'):\n                self.load(invalid)\n            api.assert_not_called()\n\n    def test_source_api_labels_require_exact_macos26(self):\n        pin = deepcopy(self.doc)\n        workflow = b\'jobs:\\n  mac-candidate:\\n    runs-on: macos-26\\n\'\n        pin[\'workflowSha256\'] = hashlib.sha256(workflow).hexdigest()\n        repo = {\'full_name\': pub.SOURCE_REPO, \'id\': 1234}\n        run = {\'id\': pin[\'run\'], \'run_attempt\': pin[\'attempt\'], \'head_sha\': pin[\'source\'],\n               \'head_branch\': pin[\'branch\'], \'path\': pub.SOURCE_WORKFLOW, \'event\': \'push\',\n               \'repository\': repo, \'head_repository\': repo, \'status\': \'completed\', \'conclusion\': \'success\'}\n        jobs = {row[\'id\']: {**row, \'run_id\': pin[\'run\'], \'run_attempt\': pin[\'attempt\'],\n                           \'head_sha\': pin[\'source\'], \'status\': \'completed\', \'conclusion\': \'success\',\n                           \'labels\': [row[\'runner\']], \'started_at\': \'2026-12-14T10:00:00Z\',\n                           \'completed_at\': \'2026-12-14T11:00:00Z\',\n                           \'steps\': [dict(name=name, status=\'completed\', conclusion=\'success\')\n                                     for name in pub.REQUIRED_NATIVE_STEPS]}\n                for row in pin[\'jobs\'].values()}\n        artifacts = {row[\'id\']: {\'id\': row[\'id\'], \'name\': row[\'name\'], \'expired\': False,\n                                \'size_in_bytes\': row[\'size\'], \'digest\': \'sha256:\' + row[\'sha256\'],\n                                \'workflow_run\': {\'id\': pin[\'run\'], \'head_sha\': pin[\'source\'],\n                                                 \'repository_id\': 1234, \'head_repository_id\': 1234},\n                                \'created_at\': \'2026-12-14T10:30:00Z\', \'updated_at\': \'2026-12-14T10:30:01Z\'}\n                     for row in pin[\'artifacts\'].values()}\n        base = f\'repos/{pub.SOURCE_REPO}/actions\'\n\n        def remote(path):\n            if path == f\'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}\':\n                return deepcopy(run)\n            if path == f\'repos/{pub.SOURCE_REPO}/contents/{pub.SOURCE_WORKFLOW}?ref={pin["source"]}\':\n                return {\'type\': \'file\', \'encoding\': \'base64\', \'content\': base64.b64encode(workflow).decode()}\n            if path.startswith(base + \'/jobs/\'):\n                return deepcopy(jobs[int(path.rsplit(\'/\', 1)[1])])\n            if path.startswith(base + \'/artifacts/\'):\n                return deepcopy(artifacts[int(path.rsplit(\'/\', 1)[1])])\n            raise AssertionError(\'Unexpected API request: \' + path)\n\n        mac = jobs[pin[\'jobs\'][\'mac-candidate\'][\'id\']]\n        for labels in ([\'macos-26\'], [\'macos-15\'], [\'macos-latest\'], [\'macos-26\', \'macos-15\'],\n                       [\'macos-26\', \'self-hosted\'], [\'macos-26\', \'macos-26\'], []):\n            mac[\'labels\'] = labels\n            with self.subTest(labels=labels), patch.object(pub, \'verify_source_tip\', return_value={}), \\\n                    patch.object(pub, \'api\', side_effect=remote) as api:\n                if labels == [\'macos-26\']:\n                    result = pub.source_provenance(pin)\n                    self.assertEqual(result[\'jobs\'][\'mac-candidate\'][\'labels\'], [\'macos-26\'])\n                    self.assertEqual(len(result[\'artifacts\']), 4)\n                else:\n                    with self.assertRaisesRegex(ValueError, \'Native source job mismatch: mac-candidate\'):\n                        pub.source_provenance(pin)\n                    self.assertFalse(any(\'/artifacts/\' in call.args[0] for call in api.call_args_list))\n\n    def test_fresh_api_labels_require_exact_macos26_before_download(self):\n        publisher, run_id, attempt, artifact_id = \'b\' * 40, 999, 2, 711\n        repo = {\'full_name\': pub.RELEASE_REPO, \'id\': 5678}\n        run = {\'id\': run_id, \'head_sha\': publisher, \'path\': pub.WORKFLOW, \'head_branch\': pub.BRANCH,\n               \'repository\': repo, \'head_repository\': repo}\n        job = {\'name\': \'fresh-macos\', \'head_sha\': publisher, \'run_attempt\': attempt,\n               \'status\': \'completed\', \'conclusion\': \'success\', \'labels\': [\'macos-26\'],\n               \'started_at\': \'2026-12-14T10:00:00Z\', \'completed_at\': \'2026-12-14T11:00:00Z\'}\n        item = {\'id\': artifact_id, \'name\': \'mouse94-publisher-macos-2\', \'expired\': False,\n                \'size_in_bytes\': 1000, \'digest\': \'sha256:\' + \'e\' * 64,\n                \'workflow_run\': {\'id\': run_id, \'head_sha\': publisher, \'repository_id\': 5678, \'head_repository_id\': 5678},\n                \'created_at\': \'2026-12-14T10:30:00Z\', \'updated_at\': \'2026-12-14T10:30:01Z\'}\n        base = f\'repos/{pub.RELEASE_REPO}/actions\'\n        calls = {f\'{base}/artifacts/{artifact_id}\': item, f\'{base}/runs/{run_id}/attempts/{attempt}\': run,\n                 f\'{base}/runs/{run_id}/attempts/{attempt}/jobs?per_page=100\': {\'jobs\': [job]}}\n        env = {\'GITHUB_RUN_ID\': str(run_id), \'GITHUB_RUN_ATTEMPT\': str(attempt)}\n        output = self.temp / \'fresh-proof\'\n\n        def download(repo_name, expected, archive):\n            self.assertEqual(repo_name, pub.RELEASE_REPO)\n            self.assertEqual(expected[\'id\'], artifact_id)\n            archive.write_bytes(b\'explicitly mocked archive; extraction is mocked separately\')\n\n        for labels in ([\'macos-26\'], [\'macos-15\'], [\'macos-latest\'], [\'macos-26\', \'macos-15\'],\n                       [\'macos-26\', \'self-hosted\'], [\'macos-26\', \'macos-26\'], []):\n            job[\'labels\'] = labels\n            with self.subTest(labels=labels), patch.dict(os.environ, env), \\\n                    patch.object(pub, \'api\', side_effect=lambda path: deepcopy(calls[path])), \\\n                    patch.object(pub, \'download_artifact\', side_effect=download) as transfer, \\\n                    patch.object(pub, \'extract\') as extract:\n                if labels == [\'macos-26\']:\n                    report = pub.read_publisher_artifact(artifact_id, \'macos\', output, publisher)\n                    self.assertEqual(report[\'job\'][\'labels\'], [\'macos-26\'])\n                    transfer.assert_called_once()\n                    extract.assert_called_once()\n                else:\n                    with self.assertRaisesRegex(ValueError, \'Fresh publisher native job has not succeeded: macos\'):\n                        pub.read_publisher_artifact(artifact_id, \'macos\', output, publisher)\n                    transfer.assert_not_called()\n                    extract.assert_not_called()\n\n    def test_advanced_source_tip_blocks_remote_writes_despite_a_reviewed_green_run(self):\n')


def prepare():
    files = {path.replace('693', '694'): bump(read_base(path)) for path in SOURCES}
    pubpath = 'tools/mouse694-macos-publish.py'
    text = files[pubpath]
    text = change(text,
                  '# Preserve immutable Mac92 assets; require source94 and fresh native proof.\n'
                  '# Reviewed source94 run49268539429/1: exact archives and portable raw proof readers passed.\n',
                  '# Preserve immutable Mac93 assets; require the reviewed source94 and fresh native proof.\n'
                  '# Unknown pins remain null in the NOT_READY template until a successful run is reviewed.\n')
    text = assignments(text, {
        'SOURCE': None, 'SOURCE_EXECUTION': (None, None, None), 'SOURCE_WORKFLOW_SHA256': None,
        'JOB_IDS': {}, 'ARCHIVES': {}, 'CANDIDATE_FILES': {},
    })
    text = change(text, "'previousVersion': '6.0.92', 'previousBlob': '531b84c36b15a5949349b2f948daa9900984d553'",
                  "'previousVersion': '6.0.93', 'previousBlob': '" + FEED93 + "'")
    text = change(text, "PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'] = 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09'",
                  "PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'] = 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09'\n"
                  "PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.93-arm64'] = '" + BASE + "'")
    text = change(text, "'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',",
                  "'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',\n"
                  "              'upgrades/mac93/mouse-637-upgrade.json',\n"
                  "              'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',")
    text = change(text, "                'permissionsMarker': 'MOUSE_694_PERMISSIONS_OK',\n",
                  "                'permissionsMarker': 'MOUSE_694_PERMISSIONS_OK',\n"
                  "                'shellFunctionsMarker': 'MOUSE_694_SHELL_FUNCTIONS_OK',\n"
                  "                'contextContinuityMarker': 'MOUSE_694_CONTEXT_CONTINUITY_OK',\n"
                  "                'permissionEditFixtureMarker': 'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',\n"
                  "                'permissionDialogResponses': 'fixture-supplied, cancel then apply; physical consent click not verified',\n")
    text = change(text, "    'Installed room capture, native layout and encrypted MCP image',\n",
                  "    'Installed room capture, native layout and encrypted MCP image',\n"
                  "    'Verify additional published 93 to 94 profile replacement and Settings update',\n"
                  "    'Bind exact package bytes to all independently checked installed proofs',\n")
    text = change(text, "            'previous91': identity(proof / 'upgrades/mac91/upgrade-acceptance.json'),\n",
                  "            'previous93': identity(proof / 'upgrades/mac93/upgrade-acceptance.json'),\n"
                  "            'previous91': identity(proof / 'upgrades/mac91/upgrade-acceptance.json'),\n")
    text = change(text, "manifest.get('actualInstalled') is True and manifest.get('actual92Upgrade') is True",
                  "manifest.get('actualInstalled') is True and manifest.get('actual93Upgrade') is True and manifest.get('actual92Upgrade') is True")
    text = change(text, "('account', 'updater', 'control', 'previous91', 'previous90', 'roomCapture')",
                  "('account', 'updater', 'control', 'previous93', 'previous91', 'previous90', 'roomCapture')")
    text = change(text, 'замена версий 6.0.90, 6.0.91 и 6.0.92', 'замена версий 6.0.90, 6.0.91, 6.0.92 и 6.0.93')
    text = change(text, "'ownerContinuityVerified': True, 'actual92UpgradeVerified': True",
                  "'ownerContinuityVerified': True, 'actual93UpgradeVerified': True, 'actual92UpgradeVerified': True")
    files[pubpath] = source_tip_checks(native_stop_checks(text))

    sitepath = 'tools/mouse694-macos-site.py'
    text = files[sitepath]
    text = change(text, "receipt.get('actual92UpgradeVerified') is True",
                  "receipt.get('actual93UpgradeVerified') is True and receipt.get('actual92UpgradeVerified') is True")
    text = change(text, "and receipt.get('roomCaptureVerified') is True and receipt.get('relayImageContractVerified') is True\n",
                  "and receipt.get('roomCaptureVerified') is True and receipt.get('relayImageContractVerified') is True\n            and receipt.get('nativeStopCancellationVerified') is True\n")
    files[sitepath] = text

    wfpath = '.github/workflows/publish-mouse694-macos.yml'
    text = files[wfpath]
    text = change(text, 'name: Publish verified Mouse94 macOS ChatGPT control and room screenshots',
                  'name: Publish verified Mouse94 macOS commands and context continuity')
    text = change(text, "'native92.cjs', 'native93.cjs', 'mouse-home-native-smoke.cjs'",
                  "'native92.cjs', 'native93.cjs', 'native94.cjs', 'mouse-home-native-smoke.cjs'")
    text = change(text, "          'mouse/overlays.js', 'mouse/settings-overlay.css', 'mouse/settings-overlay.js'\n",
                  "          'mouse/overlays.js', 'mouse/settings-overlay.css', 'mouse/settings-overlay.js',\n"
                  "          'mouse-home-shell.cjs', 'mouse/home-shell.js', 'mouse-home-composer.cjs', 'mouse-home-native-guard.cjs',\n"
                  "          'mouse-shell.cjs', 'mouse-settings.cjs', 'mouse-notebook.cjs', 'mouse/notebook.js', 'mouse-library.cjs',\n"
                  "          'mouse-documents.cjs', 'mouse/documents.js', 'mouse-browsing.cjs', 'mouse-input-language.cjs',\n"
                  "          'mouse/input-language-ui.js', 'mouse/chrome-surface-settings.js'\n")
    old = '    - name: Independently repeat published 91 to 94 replacement and Settings update\n'
    new = '''    - name: Independently repeat published 93 to 94 replacement and Settings update
      run: |
        set -euo pipefail
        dmg="$RUNNER_TEMP/mouse94-prepared/candidates/macos/Mouse-Browser-6.0.94-mac-arm64.dmg"
        tools="$GITHUB_WORKSPACE/source/tools"
        mkdir -p "$RUNNER_TEMP/mouse94-publisher-macos/upgrades/mac93"
        cd "$RUNNER_TEMP/mouse94-publisher-macos/upgrades/mac93"
        python3 -B "$tools/mouse694-from93-upgrade.py" "$dmg" --from-version 6.0.93
        python3 -B "$tools/mouse694-from93-update-button.py" "$dmg" --from-version 6.0.93
        python3 -B "$tools/mouse694-from93-upgrade-evidence.py" --directory "$PWD" --platform darwin --previous 6.0.93 --package "$dmg" --output "$PWD/upgrade-acceptance.json"
'''
    text = change(text, old, new + old)
    files[wfpath] = publication_workflow_guard(text)

    testpath = 'tools/test_mouse694_macos_publish.py'
    text = files[testpath]
    text = change(text, "'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',",
                  "'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',\n"
                  "            'upgrades/mac93/mouse-637-upgrade.json',\n"
                  "            'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',")
    text = change(text, "'native92.cjs', 'native93.cjs', 'mouse-home-native-smoke.cjs'",
                  "'native92.cjs', 'native93.cjs', 'native94.cjs', 'mouse-home-native-smoke.cjs'")
    text = change(text, "                        permissionsMarker='MOUSE_694_PERMISSIONS_OK',\n",
                  "                        permissionsMarker='MOUSE_694_PERMISSIONS_OK',\n"
                  "                        shellFunctionsMarker='MOUSE_694_SHELL_FUNCTIONS_OK',\n"
                  "                        contextContinuityMarker='MOUSE_694_CONTEXT_CONTINUITY_OK',\n"
                  "                        permissionEditFixtureMarker='MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',\n"
                  "                        permissionDialogResponses='fixture-supplied, cancel then apply; physical consent click not verified',\n")
    text = change(text, "('mac92/upgrade-acceptance.json', 'mac91/upgrade-acceptance.json'",
                  "('mac93/upgrade-acceptance.json', 'mac92/upgrade-acceptance.json', 'mac91/upgrade-acceptance.json'")
    text = change(text, "{'systemIcon', 'updater', 'previous91', 'previous90', 'account', 'control', 'roomCapture'}",
                  "{'systemIcon', 'updater', 'previous93', 'previous91', 'previous90', 'account', 'control', 'roomCapture'}")
    text = change(text, "self.assertEqual(pub.KINDS['macos']['previousVersion'], '6.0.92')",
                  "self.assertEqual(pub.KINDS['macos']['previousVersion'], '6.0.93')")
    text = change(text, '531b84c36b15a5949349b2f948daa9900984d553', FEED93)
    text = change(text, "        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'], 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09')",
                  "        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'], 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09')\n"
                  "        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.93-arm64'], '" + BASE + "')")
    text = change(text, "        for tool in ('upgrade', 'update-button', 'upgrade-evidence', 'account-upgrade', 'install-acceptance'):",
                  "        for tool in ('upgrade', 'update-button', 'upgrade-evidence', 'from93-upgrade', 'from93-update-button', 'from93-upgrade-evidence', 'account-upgrade', 'install-acceptance'):")
    text = change(text, "                     'mouse-main.cjs', 'mouse-preload.cjs', 'mouse/index.html', 'mouse/browser.js', 'mouse/home-access.js'):",
                  "                     'mouse-home-shell.cjs', 'mouse/home-shell.js', 'mouse-home-composer.cjs', 'mouse-home-native-guard.cjs',\n"
                  "                     'mouse-main.cjs', 'mouse-preload.cjs', 'mouse/index.html', 'mouse/browser.js', 'mouse/home-access.js'):")
    files[testpath] = source_tip_tests(native_stop_tests(text))

    testsitepath = 'tools/test_mouse694_macos_site.py'
    text = files[testsitepath]
    text = change(text, "'ownerContinuityVerified': True, 'actual92UpgradeVerified': True",
                  "'ownerContinuityVerified': True, 'actual93UpgradeVerified': True, 'actual92UpgradeVerified': True")
    text = change(text, "('ownerContinuityVerified', 'actual92UpgradeVerified'",
                  "('ownerContinuityVerified', 'actual93UpgradeVerified', 'actual92UpgradeVerified'")
    text = change(text, "               'roomCaptureVerified': True, 'relayImageContractVerified': True,\n",
                  "               'roomCaptureVerified': True, 'relayImageContractVerified': True,\n               'nativeStopCancellationVerified': True,\n")
    text = change(text, "'roomCaptureVerified', 'relayImageContractVerified'):",
                  "'roomCaptureVerified', 'relayImageContractVerified', 'nativeStopCancellationVerified'):")
    files[testsitepath] = text

    files = editor_transfer_files(files)
    files['tools/test_mouse694_macos_publish.py'] = macos26_tests(files['tools/test_mouse694_macos_publish.py'])

    pin = json.loads(read_base('tools/mouse693-macos-pin.json'))
    pin.update(version='6.0.94', source=None, workflow='.github/workflows/mouse-macos-ui94.yml',
               workflowSha256=None, branch=SOURCE_BRANCH, run=None, attempt=None,
               jobs={}, artifacts={}, files={}, template=True, readiness='NOT_READY')
    pin['changes'] = [
        'Исправлена привязка копируемого изображения при сдвиге сетки и замене элемента страницы, включая динамические результаты Google Картинок; другой ресурс или неоднозначная подмена отклоняются.',
        'PNG можно переносить через внутренний буфер между разрешёнными окнами и комнатами и отдельно вставлять в мессенджеры, ИИ-чаты и Figma; вставка сама не отправляет сообщение.',
        'Область штатного скриншотера и рисование передают точный итоговый PNG в предпросмотр и внутренний буфер ИИ; установленная проверка требует совпадения байтов после вставки и отдельной отправки в принадлежащую тесту переписку.',
        'Добавлены открытие и переключение переписок через доступные строки результатов поиска контактов с нативным кликом в выбранном окне.',
        'Нативный ввод охватывает кнопки, ссылки, checkbox/radio, точный выбор варианта select, наведение, правый и двойной клик, выделение и редактирование проверенного поля.',
        'Stop отзывает действия и подтверждённые контексты; отмена захваченного нажатия проверяется на отсутствие лишнего клика и повторного ввода.',
        'Дополнительные контексты ChatGPT подключаются через прежнюю строку кода. Прежнее «Управление Mouse» после локального подтверждения разрешает страницы и штатные панели, настройки, комнаты, окна, блокнот и скриншотер; действующие права автоматически не расширяются.',
        'Улучшены черновики, вложения и чтение длинных страниц; отправка сохраняет отдельную проверку того же редактора и новой записи в истории. Доступны действия с видимым холстом Figma и снимок разрешённой области комнаты.',
        'Сохраняются профиль, комнаты, страницы и пароли; выпуск требует установленных проверок обновления с Mac 6.0.90, 6.0.91, 6.0.92 и 6.0.93.',
        'Физический голосовой режим ChatGPT и работа в личных аккаунтах пользователя требуют отдельной проверки.',
        'Подпись ad hoc, без нотариального заверения Apple.',
    ]
    files['tools/mouse694-macos-pin.json'] = json.dumps(pin, ensure_ascii=False, indent=2) + '\n'
    for path, content in files.items():
        destination = ROOT / path
        if destination.exists():
            raise ValueError('Refusing to overwrite local work: ' + path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding='utf-8')
    print('Prepared six local publisher94 files with NOT_READY pins. No remote action performed.')


def bind(path):
    pin = json.loads(Path(path).read_text(encoding='utf-8'))
    if (pin.get('version') != '6.0.94' or pin.get('template') is not False or pin.get('readiness') != 'READY'
            or pin.get('branch') != SOURCE_BRANCH or pin.get('workflow') != '.github/workflows/mouse-macos-ui94.yml'
            or not re.fullmatch('[0-9a-f]{40}', str(pin.get('source', '')))
            or not re.fullmatch('[0-9a-f]{64}', str(pin.get('workflowSha256', '')))
            or any(type(pin.get(k)) is not int or pin[k] <= 0 for k in ('run', 'attempt'))):
        raise ValueError('Reviewed real successful source94 pins required')
    if set(pin.get('jobs', {})) != {'public-readiness', 'identity-contracts', 'mac-candidate'}:
        raise ValueError('All three successful source job pins required')
    if set(pin.get('artifacts', {})) != {'macos', 'macos-candidate', 'editor', 'public-readiness'}:
        raise ValueError('All four source artifact pins required')
    pubpath = ROOT / 'tools/mouse694-macos-publish.py'
    original = pubpath.read_text(encoding='utf-8')
    updated = assignments(original, {
        'SOURCE': pin['source'], 'SOURCE_EXECUTION': (pin['source'], pin['run'], pin['attempt']),
        'SOURCE_WORKFLOW_SHA256': pin['workflowSha256'],
        'JOB_IDS': {key: value['id'] for key, value in pin['jobs'].items()},
        'ARCHIVES': {key: (item['id'], item['size'], item['sha256']) for key, item in pin['artifacts'].items()},
        'CANDIDATE_FILES': pin['files']['macos'],
    })
    namespace = {'__name__': 'mouse94_reviewed_pin_check', '__file__': str(pubpath)}
    exec(compile(updated, str(pubpath), 'exec'), namespace)
    namespace['configure'](path)
    pubpath.write_text(updated, encoding='utf-8')
    (ROOT / 'tools/mouse694-macos-pin.json').write_text(json.dumps(pin, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound reviewed pins locally; no API calls or remote writes performed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', type=Path)
    args = parser.parse_args()
    bind(args.bind) if args.bind else prepare()
