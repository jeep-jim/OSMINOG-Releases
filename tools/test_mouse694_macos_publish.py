"""Offline refusal controls for the Mac94 publisher. No API mutations or native launches."""
import base64
from copy import deepcopy
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('mac94_publisher', ROOT / 'tools/mouse694-macos-publish.py')
pub = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pub)


class Publisher(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.doc = pub.read(ROOT / pub.PIN_PATH)
        source, run, attempt, workflow_hash = 'c' * 40, 123456, 1, 'd' * 64
        job_ids = {'mac-candidate': 301, 'public-readiness': 302, 'identity-contracts': 303}
        archives = {key: (601 + index, 10000 + index, str(index + 1) * 64)
                    for index, key in enumerate(('editor', 'macos', 'macos-candidate', 'public-readiness'))}
        files = {name: dict(size=20000 + index, sha256=str(index + 5) * 64)
                 for index, name in enumerate(('Mouse-Browser-6.0.94-mac-arm64.dmg',
                                              'Mouse-Browser-6.0.94-mac-arm64.zip', 'SHA256SUMS', 'mouse-build.json'))}
        kinds = deepcopy(pub.KINDS)
        kinds['macos']['candidate'] = 'mouse94-macos-arm64-candidate-1'
        compiled = patch.multiple(pub, SOURCE=source, SOURCE_EXECUTION=(source, run, attempt),
                                  SOURCE_WORKFLOW_SHA256=workflow_hash, JOB_IDS=job_ids,
                                  ARCHIVES=archives, CANDIDATE_FILES=files, KINDS=kinds)
        compiled.start()
        self.addCleanup(compiled.stop)
        self.doc.update(source=source, run=run, attempt=attempt, workflowSha256=workflow_hash,
                        jobs={key: dict(id=value, name=key, runner='macos-15' if key == 'mac-candidate' else 'ubuntu-24.04')
                              for key, value in job_ids.items()}, files={'macos': files})
        self.doc['artifacts'] = {key: dict(id=value[0], size=value[1], sha256=value[2],
                                job='public-readiness' if key == 'public-readiness' else 'mac-candidate',
                                name=kinds['macos']['candidate'] if key == 'macos-candidate' else pub.PROOF_NAMES[key] + str(attempt))
                                for key, value in archives.items()}
        self.doc.update(readiness='READY', template=False, windowsPublisher=pub.WINDOWS_PUBLISHER,
                        protectedFeeds={**pub.PROTECTED_BASELINE, pub.WINDOWS_FEED: pub.WINDOWS_FEED_BLOB})
        self.path = self.temp / 'fixture.json'

    def load(self, value):
        pub.write(self.path, value)
        return pub.configure(self.path)

    def test_handoff_requires_browser_installed_control_and_room_capture_steps(self):
        valid = [dict(name=name, status='completed', conclusion='success') for name in pub.REQUIRED_NATIVE_STEPS]
        pub.verify_handoff({'steps': [dict(name='Set up job'), *valid]})
        for index, step in enumerate(valid):
            for change in (None, dict(step, status='in_progress'), dict(step, conclusion='failure'),
                           dict(step, conclusion='skipped'), dict(step, conclusion='cancelled'), dict(name=step['name'])):
                bad = deepcopy(valid)
                if change is None:
                    del bad[index]
                else:
                    bad[index] = change
                with self.subTest(name=step['name'], change=change), self.assertRaises(ValueError):
                    pub.verify_handoff({'steps': bad})
            with self.assertRaises(ValueError):
                pub.verify_handoff({'steps': [*valid, step]})

    def test_unreviewed_template_cannot_reach_api(self):
        with patch.object(pub, 'api') as api, self.assertRaisesRegex(ValueError, 'NOT_READY'):
            self.load({**self.doc, 'template': True, 'readiness': 'NOT_READY'})
        api.assert_not_called()

    def test_current_source_and_fresh_upgrade_evidence_use_the_same_paths(self):
        self.assertEqual(pub.SOURCE_BRANCH, 'mouse/regression94-tests')
        self.assertEqual(pub.BRANCH, 'mouse/publish94-macos-regression')
        self.assertEqual(pub.SOURCE_WORKFLOW, '.github/workflows/mouse-macos-ui94.yml')
        self.assertEqual(pub.REQUIRED_PROOF_MEMBERS['macos'], {
            'room-swipe.json', 'upgrades/mac92/upgrade-acceptance.json',
            'upgrades/mac92/mouse-637-update-button.json', 'upgrades/mac92/mouse-637-upgrade.json',
            'upgrades/account92/account694-upgrade.json', 'upgrades/account92/account-upgrade92.json',
            'upgrades/account92/account-upgrade94.json', 'control/control-native.json', 'control/control-keychain.json',
            'room-capture/room-capture-native.json', 'room-capture/room-capture-install.json',
            'room-capture/room-capture-keychain.json', 'room-capture/room-capture-preview.png',
            'room-capture/room-capture-local.png', 'room-capture/room-capture-region.png', 'room-capture/relay-image-contract.json',
            'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',
            'upgrades/mac91/mouse-637-upgrade.json',
              'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',
              'upgrades/mac93/mouse-637-upgrade.json',
            'upgrades/mac90/upgrade-acceptance.json', 'upgrades/mac90/mouse-637-update-button.json',
            'upgrades/mac90/mouse-637-upgrade.json'})
        for key in ('public-readiness', 'identity-contracts', 'mac-candidate'):
            doc = deepcopy(self.doc)
            doc['jobs'][key]['id'] += 1
            with self.assertRaises(ValueError):
                self.load(doc)

    def test_capture_extracted_from_mounted_application_and_verified_against_source(self):
        workflow = (ROOT / pub.WORKFLOW).read_text()
        names = workflow.split('const names = [', 1)[1].split('];', 1)[0]
        for name in ('mouse-home-capture.cjs', 'native92.cjs', 'native94.cjs', 'mouse-home-native-smoke.cjs', 'mouse-home-reader.cjs', 'mouse-home-mcp.cjs',
                     'mouse-home-controls.cjs', 'mouse-home-chat-runner.cjs', 'mouse-home-progress.cjs', 'mouse-home-chat-adapter.cjs',
                      'mouse-home-web.cjs', 'mouse-home-access.cjs', 'mouse-main.cjs',
                       'mouse/home-access.js', 'mouse/browser.js'):
            self.assertIn(repr(name), names)
        for name in ['mouse-home-orchestra.cjs', 'mouse/orchestration.js', 'mouse/orchestration.css', 'mouse/ai-switches.js', 'mouse/ai-switches.css']:
            self.assertNotIn(repr(name), names)
            self.assertIn(repr(name), workflow)
        self.assertIn("must not be shipped", workflow)
        self.assertIn('assert.deepEqual(asar.extractFile(process.env.ASAR, name), fs.readFileSync(name), name)', workflow)
        self.assertIn(r'mouse-home-.*', workflow)
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['mouse-windows-v6.0.85-x64'],
                         'f560ba529ac4e86242f1c2ad5f42734fe50256ea')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['mouse-windows-v6.0.89-x64'],
                         '1260d6926b09e9781c02072f4e0da7eec94063f1')

    def test_expected_shape(self):
        self.assertEqual(self.load(self.doc), self.doc)

    def test_signed_icon_check_rejects_stale_helper_and_fallback(self):
        workflow = (ROOT / pub.WORKFLOW).read_text()
        script = textwrap.dedent(workflow.split("""python3 - "$app" <<'PY'\n""", 1)[1].split('\n        PY\n', 1)[0])
        app = self.temp / 'Mouse Browser.app'
        icon = 'MouseSystem-v88.icns'
        sample = b'icns' + (19).to_bytes(4, 'big') + b'icp4' + (11).to_bytes(4, 'big') + b'xyz'
        for suffix in ('', 'Helper', 'Helper (Renderer)', 'Helper (GPU)', 'Helper (Plugin)'):
            bundle = app if not suffix else app / 'Contents/Frameworks' / ('Mouse Browser ' + suffix + '.app')
            resources = bundle / 'Contents/Resources'
            resources.mkdir(parents=True)
            info = bundle / 'Contents/Info.plist'
            info.write_bytes(plistlib.dumps({'CFBundleIconFile': icon}))
            for name in (icon, 'icon.icns'):
                (resources / name).write_bytes(sample)

        def check():
            return subprocess.run([sys.executable, '-B', '-', str(app)], input=script, text=True,
                                  capture_output=True, timeout=15)

        result = check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('MOUSE_694_SIGNED_ICON_OK 10 ' + hashlib.sha256(sample).hexdigest(), result.stdout)
        for name in (icon, 'icon.icns'):
            (resources / name).write_bytes(sample[:-1] + b'0')
            self.assertNotEqual(check().returncode, 0)
            (resources / name).write_bytes(sample)
        info.write_bytes(plistlib.dumps({'CFBundleIconFile': 'MouseSystem-v66.icns'}))
        self.assertNotEqual(check().returncode, 0)

    def test_closed_source_and_publisher(self):
        for field, value in {
            'source': 'a' * 40, 'run': 48684663019, 'attempt': self.doc['attempt'] + 1,
            'workflowSha256': 'b' * 64, 'scope': 'windows', 'template': True, 'fullAcceptance': True,
            'readiness': 'NOT_READY', 'branch': 'main', 'windowsPublisher': None, 'protectedFeeds': {}
        }.items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.load({**self.doc, field: value})

    def test_artifact_id_and_digest_bound(self):
        for name in self.doc['artifacts']:
            for key in ('name', 'id', 'size', 'sha256', 'job'):
                doc = deepcopy(self.doc)
                old = doc['artifacts'][name][key]
                doc['artifacts'][name][key] = old + 1 if isinstance(old, int) else 'a' * 64
                with self.subTest(artifact=name, key=key), self.assertRaises(ValueError):
                    self.load(doc)

    def test_wrong_candidate_member(self):
        for name in self.doc['files']['macos']:
            doc = deepcopy(self.doc)
            doc['files']['macos'][name]['sha256'] = '0' * 64
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.load(doc)

    def test_swipe_proof_tied_to_source_and_installed_package(self):
        pin = self.doc
        expected = dict(schema=1, version='6.0.94', source=pin['source'], runId=str(pin['run']),
                        attempt=str(pin['attempt']), marker='MOUSE_668_GESTURES_OK', panelMarker='MOUSE_694_PANEL_OK',
                        audioMarker='MOUSE_694_AUDIO_PERMISSION_OK', dialogueMarker='MOUSE_694_LOCAL_DIALOGUE_OK',
                        privateMarker='MOUSE_694_PRIVATE_OK', gridMarker='MOUSE_694_GRID_OK',
                        homeSwitchMarker='MOUSE_694_HOME_SWITCH_OK',
                        sessionConsentMarker='MOUSE_694_SESSION_CONSENT_OK',
                        chatGPTOnlyMarker='MOUSE_694_CHATGPT_ONLY_OK',
                        permissionsMarker='MOUSE_694_PERMISSIONS_OK',
                        shellFunctionsMarker='MOUSE_694_SHELL_FUNCTIONS_OK',
                        contextContinuityMarker='MOUSE_694_CONTEXT_CONTINUITY_OK',
                        permissionEditFixtureMarker='MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',
                        permissionDialogResponses='fixture-supplied, cancel then apply; physical consent click not verified',
                        mascotMarker='MOUSE_694_MASCOT_OK',
                        packageSha256=pin['files']['macos'][pub.KINDS['macos']['package']]['sha256'],
                        passed=True, physicalUserDeviceVerified=False)
        evidence = self.temp / 'room-swipe.json'
        self.assertIn(evidence.name, pub.REQUIRED_PROOF_MEMBERS['macos'])
        pub.write(evidence, expected)
        self.assertEqual(pub.verify_room_swipe(evidence, pin), pub.identity(evidence))
        obsolete = deepcopy(expected)
        del obsolete['chatGPTOnlyMarker']
        obsolete['localPlanMarker'] = 'MOUSE_694_LOCAL_PLAN_OK'
        pub.write(evidence, obsolete)
        with self.assertRaisesRegex(ValueError, 'Missing native room swipe proof'):
            pub.verify_room_swipe(evidence, pin)
        for key, value in expected.items():
            for invalid in (None, int(value) if type(value) is bool else 'incorrect'):
                pub.write(evidence, {**expected, key: invalid})
                with self.subTest(field=key, change=invalid), self.assertRaises(ValueError):
                    pub.verify_room_swipe(evidence, pin)

    def test_stale_or_replaced_channel(self):
        for path in pub.PROTECTED_FEEDS:
            doc = deepcopy(self.doc)
            doc['protectedFeeds'][path] = '0' * 40
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.load(doc)

    def test_predecessors(self):
        definition = pub.KINDS['macos']
        feed = {'platform': 'win32', 'arch': 'x64', 'version': pub.WINDOWS_VERSION,
                'url': f'https://github.com/{pub.RELEASE_REPO}/releases/download/{pub.WINDOWS_TAG}/{pub.WINDOWS_PACKAGE["name"]}',
                'size': pub.WINDOWS_PACKAGE['size'], 'digest': 'sha256:' + pub.WINDOWS_PACKAGE['sha256'], 'publisher': pub.WINDOWS_PUBLISHER,
                'freshPublisherInstallVerified': True}
        raw = json.dumps(feed).encode()
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        pin = deepcopy(self.doc)
        pin['protectedFeeds'][pub.WINDOWS_FEED] = blob
        state = {'commit': 'f' * 40,
                 'blobs': {**pin['protectedFeeds'], definition['feed']: definition['previousBlob']}}
        remote = {'sha': blob, 'encoding': 'base64',
                  'content': base64.b64encode(raw).decode()}
        snapshot = {'assets': [{'browser_download_url': feed['url'], 'size': pub.WINDOWS_PACKAGE['size'],
                                'digest': feed['digest'], 'state': 'uploaded'}]}
        with patch.object(pub, 'api', return_value=remote), patch.object(pub, 'release_snapshot', return_value=snapshot):
            pub.validate_previous_registry(state, pin)
            for key in state['blobs']:
                changed = deepcopy(state)
                changed['blobs'][key] = '1' * 40
                with self.subTest(key=key), self.assertRaises(ValueError):
                    pub.validate_previous_registry(changed, pin)
            with self.assertRaises(ValueError):
                pub.validate_previous_registry(state, {**pin, 'windowsPublisher': 'e' * 40})
            original = remote['content']
            remote['content'] = base64.b64encode(raw + b' ').decode()
            with self.assertRaisesRegex(ValueError, 'feed bytes differ'):
                pub.validate_previous_registry(state, pin)
            remote['content'] = original
            snapshot['assets'][0]['size'] += 1
            with self.assertRaises(ValueError):
                pub.validate_previous_registry(state, pin)

    def test_windows90_and_previous_windows85_and_windows65_and_windows56_preserved(self):
        self.assertEqual(pub.WINDOWS_VERSION, '6.0.90')
        self.assertEqual(self.load(self.doc)['protectedFeeds'][pub.WINDOWS_FEED], pub.WINDOWS_FEED_BLOB)
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS[pub.WINDOWS_TAG], self.doc['windowsPublisher'])
        with patch.object(pub, 'release_snapshot', side_effect=lambda tag, commit: (tag, commit)) as snapshot:
            observed = pub.predecessor_state(self.doc)
        self.assertEqual(observed[pub.WINDOWS_TAG], (pub.WINDOWS_TAG, pub.WINDOWS_PUBLISHER))
        self.assertIn('mouse-windows-v6.0.56-x64', observed)
        self.assertIn('mouse-windows-v6.0.65-x64', observed)
        self.assertIn('mouse-windows-v6.0.85-x64', observed)
        self.assertIn('mouse-windows-v6.0.90-x64', observed)
        self.assertIn('mouse-home-android-v6.0.67', observed)
        self.assertIn('mouse-home-android-v6.0.68', observed)
        self.assertEqual(self.doc['protectedFeeds']['channels/mouse/home-android.json'],
                         '5c32be7398e8d8d6dd360633aac2574a97bab6be')

    def test_unpublished_windows_source_or_channel_cannot_be_substituted(self):
        for changed in ({**self.doc, 'windowsPublisher': 'a' * 40},
                        {**self.doc, 'protectedFeeds': {**self.doc['protectedFeeds'], pub.WINDOWS_FEED: 'b' * 40}}):
            with self.assertRaises(ValueError):
                self.load(changed)

    def test_proof_archive_rechecked_for_every_downstream_job(self):
        key = 'public-readiness'
        zipped = self.temp / (key + '.zip')
        with zipfile.ZipFile(zipped, 'w') as z:
            z.writestr('mouse94-public-readiness.json', '{}')
        identity = pub.identity(zipped)
        directory = self.temp / 'proofs' / key
        pub.extract(zipped, directory)
        pin = {'artifacts': {key: identity}}
        self.assertEqual(pub.verify_source_archives(self.temp, pin)[key],
                         {'mouse94-public-readiness.json': pub.identity(directory / 'mouse94-public-readiness.json')})
        file = directory / 'mouse94-public-readiness.json'
        file.write_text('[]')
        with self.assertRaisesRegex(ValueError, 'members or exact bytes'):
            pub.verify_source_archives(self.temp, pin)
        file.write_text('{}')
        zipped.write_bytes(b'other archive')
        with self.assertRaisesRegex(ValueError, 'Original source archive changed'):
            pub.verify_source_archives(self.temp, pin)

    def test_no_unsafe_archives(self):
        for i, name in enumerate(('../path', '/etc/foo', 'a\\b', 'a//b', 'c:/temp', 'a/./b')):
            archive = self.temp / (str(i) + '.zip')
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr(name, 'test')
            with self.subTest(path=name), self.assertRaises(ValueError):
                pub.extract(archive, self.temp / ('test' + str(i)))

    def test_fresh_read_requires_distinct_publisher(self):
        execution = {'sha': self.doc['source'], 'runId': '1', 'attempt': '1'}
        with patch.object(pub.subprocess, 'run') as launch, self.assertRaises(ValueError):
            pub.installed_verify(self.temp, self.temp, self.temp, self.doc, execution)
        launch.assert_not_called()

    def test_portable_reader_cannot_rebind(self):
        proof = self.temp / 'proof'
        for file in ('mac92/upgrade-acceptance.json', 'mac91/upgrade-acceptance.json', 'mac90/upgrade-acceptance.json', 'mac93/upgrade-acceptance.json', 'account92/account694-upgrade.json'):
            pub.write(proof / 'upgrades' / file, {})
        for name in ('control-native.json', 'control-keychain.json'):
            pub.write(proof / 'control' / name, {})
        for name in ('room-capture-native.json', 'room-capture-install.json', 'room-capture-keychain.json', 'relay-image-contract.json', 'room-capture-region.png'):
            pub.write(proof / 'room-capture' / name, {})
        with patch.object(pub.subprocess, 'run') as launch, patch.dict(os.environ, {'GH_TOKEN': 'test'}), \
                patch.object(pub, 'registration_diagnostics', return_value={}), patch.object(pub, 'verify_room_swipe', return_value={}):
            summary = pub.installed_verify(self.temp, proof, self.temp, self.doc,
                                           {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})
            self.assertEqual(set(summary), {'systemIcon', 'updater', 'previous91', 'previous90', 'previous93', 'homeControls', 'account', 'control', 'roomCapture'})
            args = launch.call_args.args[0]
            self.assertIn('--verify-only', args)
            self.assertNotIn('--bind', args)
            self.assertNotIn('GH_TOKEN', launch.call_args.kwargs['env'])
            self.assertEqual(args[args.index('--source') + 1], pub.SOURCE)
            self.assertEqual(args[args.index('--execution-source') + 1], 'b' * 40)

    def test_launch_services_records_each_upgrade_and_rejects_stale_icon(self):
        path = self.temp / 'upgrades/mac92'
        good = {'helperRegistrations': 4, 'bundleSelectionBefore': 'different',
                'bundleSelection': 'current', 'iconFile': 'MouseSystem-v88.icns'}

        def record(mode, diagnostics):
            pub.write(path / ('mouse-637-' + mode + '.json'),
                      {'newRead': {'result': {'systemIcon': {'registration': diagnostics}}}})

        record('upgrade', good)
        record('update-button', {**good, 'helperRegistrations': 3, 'bundleSelection': 'unresolved'})
        with patch('builtins.print') as log:
            report = pub.registration_diagnostics(self.temp)
        self.assertEqual(report['upgrade']['helperRegistrations'], 4)
        self.assertEqual(report['update-button']['bundleSelection'], 'unresolved')
        self.assertEqual(sum('::warning::' in str(c) for c in log.call_args_list), 1)
        for key, value in [('iconFile', 'MouseSystem-v66.icns'), ('helperRegistrations', True),
                           ('helperRegistrations', 5), ('bundleSelection', 'unknown'), ('bundleSelectionBefore', None)]:
            record('upgrade', {**good, key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                pub.registration_diagnostics(self.temp)

    def test_no_other_platform_feed_mutation(self):
        def state(mac, win, mode='100644'):
            blobs = {pub.KINDS['macos']['feed']: mac, pub.WINDOWS_FEED: win}
            return {'blobs': blobs, 'leaves': {p: [mode, 'blob', value] for p, value in blobs.items()}}
        expected = {pub.KINDS['macos']['feed']: 'new'}
        pub.check_registry_change(state('old', 'win'), state('new', 'win'), expected, 'macos')
        for after in (state('new', 'changed'), state('new', 'win', '100755'), state('wrong', 'win')):
            with self.assertRaises(ValueError):
                pub.check_registry_change(state('old', 'win'), after, expected, 'macos')

    def test_transient_public_asset_visibility_only(self):
        retry = pub.urllib.error.HTTPError('https://example.test/', 404, 'not ready', {}, None)
        with patch.object(pub.time, 'sleep'), patch.object(pub, 'fetch_public_asset', side_effect=[retry, True]) as read:
            self.assertTrue(pub.anonymous_asset('a', {}))
            self.assertEqual(read.call_count, 2)
        for error in (ValueError('digest mismatch'),
                      pub.urllib.error.HTTPError('https://example.test/', 403, 'forbidden', {}, None)):
            with patch.object(pub, 'fetch_public_asset', side_effect=error) as read:
                with self.assertRaises(type(error)):
                    pub.anonymous_asset('a', {})
                read.assert_called_once()

    def test_exact_push_context(self):
        env = {'GITHUB_SHA': 'a' * 40, 'GITHUB_REPOSITORY': pub.RELEASE_REPO,
               'GITHUB_REF': 'refs/heads/' + pub.BRANCH, 'GITHUB_EVENT_NAME': 'push',
               'GITHUB_WORKFLOW_REF': pub.RELEASE_REPO + '/' + pub.WORKFLOW + '@refs/heads/' + pub.BRANCH}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(pub.publisher_identity(), env['GITHUB_SHA'])
            for key in env:
                with patch.dict(os.environ, {key: 'wrong'}), self.assertRaises(ValueError):
                    pub.publisher_identity()

    def test_reviewed_voice_and_windows(self):
        workflow = (ROOT / pub.WORKFLOW).read_text()
        for name in ("mouse685-voice-check.cjs", "mouse-voice-target.cjs", "mouse/voice-route.js", "mouse/voice-home.js", "mouse/voice-home.css", "mouse-voice-commands.cjs", "mouse-voice-profile.cjs", "mouse-voice-home.cjs"):
            self.assertIn(name, workflow)
        self.assertEqual(pub.WINDOWS_FEED_BLOB, '81469c1dea1d5362927ed3d0e71326ad1cc15dd9')
        self.assertEqual(pub.WINDOWS_PACKAGE['sha256'], '3cd4d36e31e8eb30216460fca3d3603489251e8acf683ccdd9cbbccc29aca0ed')
        self.assertEqual(pub.WINDOWS_PACKAGE['size'], 168417900)
        self.assertEqual(pub.WINDOWS_PUBLISHER, 'd28af2844692957ba26c381554a3aac01a864563')

    def test_workflow_matches_source_contract(self):
        workflow = (ROOT / pub.WORKFLOW).read_text()
        self.assertIn('runs-on: macos-15', workflow)
        self.assertIn('    - ' + pub.BRANCH + '\n', workflow)
        self.assertEqual(workflow.count('contents: write'), 1)
        self.assertEqual(workflow.count('python3 -B tools/mouse694-prepare.py'), 3)
        self.assertEqual(pub.KINDS['macos']['previousVersion'], '6.0.93')
        self.assertEqual(pub.KINDS['macos']['previousBlob'], '112b81e23b32f4ad1efa42b172e4574dcf7802cc')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.93-arm64'], '99d4ef4ec50646962a35dd089d53adace3eb8f08')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.89-arm64'], 'fa877096fe2fae9da220429c34a1a8fdc52229c5')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.90-arm64'], '3bcf6c1531eda1b5e603a48f63400d51d26e369a')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.91-arm64'], '850aaeb0d1f3df9b4c75df92f2e9c7a453072b19')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'], 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.86-arm64'], '92bbb9b9e80de8e959bfbd961d82ded90c176d7b')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['mouse-windows-v6.0.86-x64'], '22bbdadd398ae01e8010205cb5e485e33938db90')
        self.assertIn('MouseSystem-v88.icns', workflow)
        self.assertIn('MOUSE_694_SIGNED_ICON_OK', workflow)
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.85-arm64'], 'ba2b7851f470cc27ad062679a6bc044e993e1af3')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.84-arm64'], '19e0a865491c1713a72884c2ca110ca80c733fc2')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.83-arm64'], '596a0002061892abc99cdef2765f6737a0b3bdc3')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.82-arm64'], '440edc235eb1212993404d841ee7f801dcb28e6b')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.81-arm64'], '0c090d45a1f8464c347842a3a001c4fa74eaebf5')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.80-arm64'], 'fa202c4131d2048a6a3d24cf69c93a9e79d7255c')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.79-arm64'], '130561a4dc0070fad8d1101cda5d24ce339a8f07')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.78-arm64'], '8529a413cca11434cfa7d9eafcf3b931100ae7ea')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.77-arm64'], 'c568c8184a9be4860f45ea6ddea6251801d3c65a')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.76-arm64'], '4354953258399bd10894ef0425d5b5554e8c3ee1')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.75-arm64'], 'b93b5669367eea8fdc759e017d8f296b1953b3c2')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.74-arm64'], '16128fceee325a4f68521cc23d553523e3e4dc07')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.73-arm64'], '17a688348319f852fc7b0da82a53042fe2780bea')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.72-arm64'], '29740cdb3871b29c57fed97f90d6349bc2f2ca17')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.71-arm64'], '14847495e6dff34c2610783a25316c2fa7d1044a')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.70-arm64'], '04256aec0a9a3a8e91b6f7ae9256211f1906f38c')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.69-arm64'], 'b18bebda573e353deee5f42e6e207b0f63279813')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.68-arm64'], '09e8ae8a71cc547a9399f7cc1db3abe0d8449b85')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.66-arm64'], 'f5edde8b36b68a4cb113546eb11abb393c62ea19')
        self.assertIn('mouse-668-gesture-smoke.cjs', workflow)
        self.assertIn('mouse/home-access.css', workflow)
        for name in ('mouse-home-capture.cjs', 'mouse-home-reader.cjs', 'mouse-figma-copy.cjs', 'mouse/context-menu.js',  'mouse-home-progress.cjs', 'mouse-home-chat-adapter.cjs', 'mouse-home-chat-runner.cjs',

                     'mouse-page-translation.cjs', 'mouse-translation-language.cjs',
                     'mouse/page-translation.js', 'mouse/page-translation.css', 'mouse-context-menu.cjs',
                     'mouse-main.cjs', 'mouse-preload.cjs', 'mouse/index.html', 'mouse/browser.js', 'mouse/home-access.js'):
            self.assertIn(repr(name), workflow)
        self.assertIn(r'mouse-page-translation|mouse-translation-language|mouse-translation-ui|mouse-context-menu)\.test\.cjs', workflow)
        for name in ('browser.cjs', 'mouse-microphone.cjs', 'mouse-home-session.cjs', 'mouse-home-dialogue.cjs',
                     'mouse-home-controls.cjs', 'mouse-home-mcp.cjs', 'mouse-home-signin.cjs', 'mouse-home-indicator.cjs', 'mouse/extensions.js', 'mouse/extensions.css', 'mouse-home-extras.cjs', 'mouse-home-rooms.cjs', 'NSMicrophoneUsageDescription',
                     'com.apple.security.device.audio-input', 'MOUSE_694_AUDIO_PERMISSION_OK'):
            self.assertIn(name, workflow)
        for name in ('mouse-home-web.cjs', 'mouse-desktops.cjs', 'mouse/mouse-634-ai.css'):
            self.assertIn(name, workflow)
        self.assertNotIn('electron-builder', workflow)
        self.assertNotIn('--bind', workflow)
        for tool in ('upgrade', 'update-button', 'upgrade-evidence', 'account-upgrade', 'install-acceptance'):
            self.assertIn('mouse694-' + tool + '.py', workflow)
        self.assertIn('--execution-source "$GITHUB_SHA"', workflow)


if __name__ == '__main__':
    unittest.main()
