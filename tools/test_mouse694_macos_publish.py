"""Offline refusal controls for the Mac94 publisher. No API mutations or native launches."""
import base64
import contextlib
from copy import deepcopy
import importlib.util
import hashlib
import io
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
                        jobs={key: dict(id=value, name=key, runner='macos-26' if key == 'mac-candidate' else 'ubuntu-24.04')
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

    def test_source_pin_requires_only_fixed_macos26(self):
        self.assertEqual(pub.KINDS['macos']['runner'], 'macos-26')
        self.load(self.doc)
        for runner in ('macos-15', 'macos-latest', 'macos-26-xlarge', ['macos-26'], None):
            invalid = deepcopy(self.doc)
            invalid['jobs']['mac-candidate']['runner'] = runner
            with self.subTest(runner=runner), patch.object(pub, 'api') as api, \
                    self.assertRaisesRegex(ValueError, 'Malformed native job pin: mac-candidate'):
                self.load(invalid)
            api.assert_not_called()

    def test_source_api_labels_require_exact_macos26(self):
        pin = deepcopy(self.doc)
        workflow = b'jobs:\n  mac-candidate:\n    runs-on: macos-26\n'
        pin['workflowSha256'] = hashlib.sha256(workflow).hexdigest()
        repo = {'full_name': pub.SOURCE_REPO, 'id': 1234}
        run = {'id': pin['run'], 'run_attempt': pin['attempt'], 'head_sha': pin['source'],
               'head_branch': pin['branch'], 'path': pub.SOURCE_WORKFLOW, 'event': 'push',
               'repository': repo, 'head_repository': repo, 'status': 'completed', 'conclusion': 'success'}
        jobs = {row['id']: {**row, 'run_id': pin['run'], 'run_attempt': pin['attempt'],
                           'head_sha': pin['source'], 'status': 'completed', 'conclusion': 'success',
                           'labels': [row['runner']], 'started_at': '2026-12-14T10:00:00Z',
                           'completed_at': '2026-12-14T11:00:00Z',
                           'steps': [dict(name=name, status='completed', conclusion='success')
                                     for name in pub.REQUIRED_NATIVE_STEPS]}
                for row in pin['jobs'].values()}
        artifacts = {row['id']: {'id': row['id'], 'name': row['name'], 'expired': False,
                                'size_in_bytes': row['size'], 'digest': 'sha256:' + row['sha256'],
                                'workflow_run': {'id': pin['run'], 'head_sha': pin['source'],
                                                 'repository_id': 1234, 'head_repository_id': 1234},
                                'created_at': '2026-12-14T10:30:00Z', 'updated_at': '2026-12-14T10:30:01Z'}
                     for row in pin['artifacts'].values()}
        base = f'repos/{pub.SOURCE_REPO}/actions'

        def remote(path):
            if path == f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}':
                return deepcopy(run)
            if path == f'repos/{pub.SOURCE_REPO}/contents/{pub.SOURCE_WORKFLOW}?ref={pin["source"]}':
                return {'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(workflow).decode()}
            if path.startswith(base + '/jobs/'):
                return deepcopy(jobs[int(path.rsplit('/', 1)[1])])
            if path.startswith(base + '/artifacts/'):
                return deepcopy(artifacts[int(path.rsplit('/', 1)[1])])
            raise AssertionError('Unexpected API request: ' + path)

        mac = jobs[pin['jobs']['mac-candidate']['id']]
        for labels in (['macos-26'], ['macos-15'], ['macos-latest'], ['macos-26', 'macos-15'],
                       ['macos-26', 'self-hosted'], ['macos-26', 'macos-26'], []):
            mac['labels'] = labels
            with self.subTest(labels=labels), patch.object(pub, 'verify_source_tip', return_value={}), \
                    patch.object(pub, 'api', side_effect=remote) as api:
                if labels == ['macos-26']:
                    result = pub.source_provenance(pin)
                    self.assertEqual(result['jobs']['mac-candidate']['labels'], ['macos-26'])
                    self.assertEqual(len(result['artifacts']), 4)
                else:
                    with self.assertRaisesRegex(ValueError, 'Native source job mismatch: mac-candidate'):
                        pub.source_provenance(pin)
                    self.assertFalse(any('/artifacts/' in call.args[0] for call in api.call_args_list))

    def test_fresh_api_labels_require_exact_macos26_before_download(self):
        publisher, run_id, attempt, artifact_id = 'b' * 40, 999, 2, 711
        repo = {'full_name': pub.RELEASE_REPO, 'id': 5678}
        run = {'id': run_id, 'head_sha': publisher, 'path': pub.WORKFLOW, 'head_branch': pub.BRANCH,
               'repository': repo, 'head_repository': repo}
        job = {'name': 'fresh-macos', 'head_sha': publisher, 'run_attempt': attempt,
               'status': 'completed', 'conclusion': 'success', 'labels': ['macos-26'],
               'started_at': '2026-12-14T10:00:00Z', 'completed_at': '2026-12-14T11:00:00Z'}
        item = {'id': artifact_id, 'name': 'mouse94-publisher-macos-2', 'expired': False,
                'size_in_bytes': 1000, 'digest': 'sha256:' + 'e' * 64,
                'workflow_run': {'id': run_id, 'head_sha': publisher, 'repository_id': 5678, 'head_repository_id': 5678},
                'created_at': '2026-12-14T10:30:00Z', 'updated_at': '2026-12-14T10:30:01Z'}
        base = f'repos/{pub.RELEASE_REPO}/actions'
        calls = {f'{base}/artifacts/{artifact_id}': item, f'{base}/runs/{run_id}/attempts/{attempt}': run,
                 f'{base}/runs/{run_id}/attempts/{attempt}/jobs?per_page=100': {'jobs': [job]}}
        env = {'GITHUB_RUN_ID': str(run_id), 'GITHUB_RUN_ATTEMPT': str(attempt)}
        output = self.temp / 'fresh-proof'

        def download(repo_name, expected, archive):
            self.assertEqual(repo_name, pub.RELEASE_REPO)
            self.assertEqual(expected['id'], artifact_id)
            archive.write_bytes(b'explicitly mocked archive; extraction is mocked separately')

        for labels in (['macos-26'], ['macos-15'], ['macos-latest'], ['macos-26', 'macos-15'],
                       ['macos-26', 'self-hosted'], ['macos-26', 'macos-26'], []):
            job['labels'] = labels
            with self.subTest(labels=labels), patch.dict(os.environ, env), \
                    patch.object(pub, 'api', side_effect=lambda path: deepcopy(calls[path])), \
                    patch.object(pub, 'download_artifact', side_effect=download) as transfer, \
                    patch.object(pub, 'extract') as extract:
                if labels == ['macos-26']:
                    report = pub.read_publisher_artifact(artifact_id, 'macos', output, publisher)
                    self.assertEqual(report['job']['labels'], ['macos-26'])
                    transfer.assert_called_once()
                    extract.assert_called_once()
                else:
                    with self.assertRaisesRegex(ValueError, 'Fresh publisher native job has not succeeded: macos'):
                        pub.read_publisher_artifact(artifact_id, 'macos', output, publisher)
                    transfer.assert_not_called()
                    extract.assert_not_called()

    def test_advanced_source_tip_blocks_remote_writes_despite_a_reviewed_green_run(self):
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
            with self.subTest(upload=ref), patch.object(pub, 'api', return_value=ref) as api, \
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
            'room-capture/room-capture-local.png', 'room-capture/relay-image-contract.json',
            'editor-transfer/editor-transfer-native.json', 'editor-transfer/editor-transfer-install.json',
            'editor-transfer/editor-transfer-before.png', 'editor-transfer/editor-transfer-preview.png',
            'editor-transfer/editor-transfer-pasted.png',
            'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',
            'upgrades/mac93/mouse-637-upgrade.json',
            'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',
            'upgrades/mac91/mouse-637-upgrade.json',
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
        for name in ('mouse-home-capture.cjs', 'native92.cjs', 'native93.cjs', 'native94.cjs', 'mouse-home-native-smoke.cjs', 'mouse-home-reader.cjs', 'mouse-home-mcp.cjs',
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
                        editorTransferMarker='MOUSE_694_EDITOR_TRANSFER_OK',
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
        for file in ('mac93/upgrade-acceptance.json', 'mac92/upgrade-acceptance.json', 'mac91/upgrade-acceptance.json', 'mac90/upgrade-acceptance.json', 'account92/account694-upgrade.json'):
            pub.write(proof / 'upgrades' / file, {})
        for name in ('control-native.json', 'control-keychain.json'):
            pub.write(proof / 'control' / name, {})
        for name in ('room-capture-native.json', 'room-capture-install.json', 'room-capture-keychain.json', 'relay-image-contract.json'):
            pub.write(proof / 'room-capture' / name, {})
        for name in ('native.json', 'install.json', 'before.png', 'preview.png', 'pasted.png'):
            pub.write(proof / 'editor-transfer' / ('editor-transfer-' + name), {})
        with patch.object(pub.subprocess, 'run') as launch, patch.dict(os.environ, {'GH_TOKEN': 'test'}), \
                patch.object(pub, 'registration_diagnostics', return_value={}), \
                patch.object(pub, 'native_stop_verify', return_value=True) as native_stop, \
                patch.object(pub, 'native_editor_verify', return_value=True) as native_editor:
            summary = pub.installed_verify(self.temp, proof, self.temp, self.doc,
                                           {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})
            self.assertEqual(set(summary), {'systemIcon', 'updater', 'previous93', 'previous91', 'previous90', 'account', 'control', 'roomCapture', 'editorTransfer', 'nativeStopCancellationVerified', 'nativeEditorTransferVerified'})
            self.assertIs(summary['nativeStopCancellationVerified'], True)
            self.assertIs(summary['nativeEditorTransferVerified'], True)
            native_stop.assert_called_once_with(self.temp.resolve(), proof.resolve())
            native_editor.assert_called_once_with(self.temp.resolve(), proof.resolve(), self.doc,
                                                  {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})
            args = launch.call_args.args[0]
            self.assertIn('--verify-only', args)
            self.assertNotIn('--bind', args)
            self.assertNotIn('GH_TOKEN', launch.call_args.kwargs['env'])
            self.assertEqual(args[args.index('--source') + 1], pub.SOURCE)
            self.assertEqual(args[args.index('--execution-source') + 1], 'b' * 40)

    def test_native_stop_reads_raw_cancellation_and_refuses_summary_only_claims(self):
        tree, proof = self.temp / 'source', self.temp / 'proof'
        reader = tree / 'tools/mouse694-room-capture-evidence.py'
        reader.parent.mkdir(parents=True)
        # This isolated reader sentinel proves delegation receives the raw
        # cancellation record. The reviewed source owns the full native schema.
        reader.write_text("def verify_native_cancellation(report):\n"
                          "    if report != {'rawCapturedPointer': 'checked'}:\n"
                          "        raise ValueError('strict cancellation reader refused raw facts')\n")
        raw = proof / 'room-capture/room-capture-native.json'
        pub.write(raw, {'nativeInput': {'cancellation': {'rawCapturedPointer': 'checked'}}})
        self.assertIs(pub.native_stop_verify(tree, proof), True)
        for value in ({'nativeStopCancellationVerified': True},
                      {'nativeInput': {'nativeStopCancellationVerified': True}},
                      {'nativeInput': {'cancellation': None}},
                      {'nativeInput': {'cancellation': True}},
                      {'nativeInput': {'cancellation': {}}}):
            with self.subTest(value=value):
                pub.write(raw, value)
                with self.assertRaises(ValueError):
                    pub.native_stop_verify(tree, proof)
        reader.write_text('nativeStopCancellationVerified = True\n')
        with self.assertRaisesRegex(ValueError, 'Source native Stop cancellation reader required'):
            pub.native_stop_verify(tree, proof)

    def test_failed_full_install_reader_cannot_emit_stop_verified_receipt(self):
        with patch.object(pub.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'reader')), \
                patch.object(pub, 'native_stop_verify') as native_stop, \
                self.assertRaises(subprocess.CalledProcessError):
            pub.installed_verify(self.temp, self.temp, self.temp, self.doc)
        native_stop.assert_not_called()

    def test_editor_requires_the_source_pixel_reader_and_exact_execution(self):
        tree, proof = self.temp / 'source', self.temp / 'proof'
        reader = tree / 'tools/mouse694-room-capture-evidence.py'
        reader.parent.mkdir(parents=True)
        pub.write(proof / 'upgrades/account92/account694-upgrade.json', {'installed94': {'asarSha256': '1' * 64}})
        source = {'sha': self.doc['source'], 'runId': str(self.doc['run']), 'attempt': str(self.doc['attempt'])}
        execution = {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'}
        result = {'nativeEditorTransferVerified': True, 'fixtureOnly': True, 'physicalUserDeviceVerified': False}
        prefix = ('def verify_editor_transfer(directory, installed, source, execution):\n'
                  '    if (str(directory), installed, source, execution) != ' +
                  repr((str(proof / 'editor-transfer'), {'asarSha256': '1' * 64}, source, execution)) + ':\n'
                  "        raise ValueError('another source or native execution')\n")
        reader.write_text(prefix + '    return ' + repr(result) + '\n')
        self.assertIs(pub.native_editor_verify(tree, proof, self.doc, execution), True)
        with self.assertRaisesRegex(ValueError, 'another source or native execution'):
            pub.native_editor_verify(tree, proof, self.doc)
        for field, value in [('nativeEditorTransferVerified', False), ('nativeEditorTransferVerified', 1),
                             ('fixtureOnly', False), ('physicalUserDeviceVerified', True)]:
            reader.write_text(prefix + '    return ' + repr({**result, field: value}) + '\n')
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                pub.native_editor_verify(tree, proof, self.doc, execution)
        reader.write_text('nativeEditorTransferVerified = True\n')
        with self.assertRaisesRegex(ValueError, 'Source native editor transfer reader required'):
            pub.native_editor_verify(tree, proof, self.doc, execution)

    def test_fresh_editor_wrapper_binds_new_process_package_and_publisher_execution(self):
        # Exercise the real inline witness writer with an explicitly simulated
        # child. The independent PNG reader has its own raw-pixel refusal tests.
        workflow = (ROOT / pub.WORKFLOW).read_text()
        step = workflow.split('    - name: Independently repeat native screenshot editing, exact private PNG paste and explicit send\n', 1)[1]
        step = step.split('    - uses: actions/setup-node@v4\n', 1)[0]
        script = textwrap.dedent(step.split("        python3 -B - <<'PY'\n", 1)[1].rsplit('        PY\n', 1)[0])
        code = compile(script, 'fresh-native-editor-witness', 'exec')
        markers = ['MOUSE_668_WELCOME_OK', 'MOUSE_694_VOICE_OFF_OK', 'MOUSE_694_WINDOW13_OK',
                   'MOUSE_694_PANEL_OK', 'MOUSE_694_LOCAL_DIALOGUE_OK', 'MOUSE_694_GRID_OK',
                   'MOUSE_694_HOME_SWITCH_OK', 'MOUSE_694_CHATGPT_ONLY_OK', 'MOUSE_694_SESSION_CONSENT_OK',
                   'MOUSE_694_MASCOT_OK', 'MOUSE_694_PERMISSIONS_OK', 'MOUSE_694_SHELL_FUNCTIONS_OK',
                   'MOUSE_694_EDITOR_TRANSFER_OK', 'MOUSE_694_CONTEXT_CONTINUITY_OK',
                   'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK', 'MOUSE_694_PRIVATE_OK',
                   'MOUSE_668_GESTURES_OK {"fixture":true}']
        for mode in ('valid', 'wrong-pid', 'wrong-executable', 'missing-marker', 'repeated-marker',
                     'package-changed', 'nonzero-exit', 'timeout'):
            with self.subTest(mode=mode):
                case = self.temp / mode
                bundle = case / 'mounted' / 'Mouse Browser.app'
                members = {'executable': bundle / 'Contents/MacOS/Mouse Browser',
                           'asar': bundle / 'Contents/Resources/app.asar',
                           'nativeAddon': bundle / 'Contents/Resources/app.asar.unpacked/mouse-native-menu.node'}
                for name, path in members.items():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(('installed-fixture-' + name).encode())
                profile = case / 'mouse-gesture-profile.ABC123'
                stage = profile / 'editor-transfer'
                stage.mkdir(parents=True)
                (profile / 'mouse-startup.log').write_text('MOUSE_READY 6.0.94\n')
                native = {'pid': 414 if mode == 'wrong-pid' else 413, 'profileName': profile.name,
                          'executable': '/another.app/Contents/MacOS/Mouse Browser' if mode == 'wrong-executable' else str(members['executable'])}
                pub.write(stage / 'editor-transfer-native.json', {'passed': True, 'native': native})
                for name in ('before', 'preview', 'pasted'):
                    (stage / ('editor-transfer-' + name + '.png')).write_bytes(('fixture-' + name).encode())
                lines = list(markers)
                if mode == 'missing-marker':
                    lines.remove('MOUSE_694_EDITOR_TRANSFER_OK')
                if mode == 'repeated-marker':
                    lines.append('MOUSE_694_EDITOR_TRANSFER_OK')
                stdout = '\n'.join(lines) + '\n'

                class Process:
                    args = [str(members['executable']), '--mouse-668-gesture-smoke']
                    pid = 413
                    returncode = 1 if mode == 'nonzero-exit' else 0
                    killed = False

                    def communicate(self, timeout=None):
                        if mode == 'timeout' and not self.killed:
                            raise subprocess.TimeoutExpired(self.args, timeout)
                        if mode == 'package-changed':
                            members['asar'].write_bytes(b'changed after native launch')
                        return stdout, None

                    def kill(self):
                        self.killed = True

                child = Process()
                env = {'RUNNER_TEMP': str(case), 'MAC_EXE': str(members['executable']),
                       'MOUSE_TEST_PROFILE': str(profile), 'MOUSE_694_SOURCE': self.doc['source'],
                       'MOUSE_694_SOURCE_RUN': str(self.doc['run']), 'MOUSE_694_SOURCE_ATTEMPT': str(self.doc['attempt']),
                       'GITHUB_SHA': 'b' * 40, 'GITHUB_RUN_ID': '999', 'GITHUB_RUN_ATTEMPT': '2'}
                with patch.dict(os.environ, env), patch.object(subprocess, 'Popen', return_value=child) as launch, \
                        contextlib.redirect_stdout(io.StringIO()):
                    if mode == 'valid':
                        exec(code, {'__name__': 'native_editor_wrapper_fixture'})
                    else:
                        with self.assertRaises((RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired)):
                            exec(code, {'__name__': 'native_editor_wrapper_fixture'})
                launch.assert_called_once()
                self.assertEqual(launch.call_args.args[0], child.args)
                witness = case / 'mouse94-publisher-macos/editor-transfer/editor-transfer-install.json'
                if mode != 'valid':
                    self.assertFalse(witness.exists())
                    if mode == 'timeout':
                        self.assertTrue(child.killed)
                    continue
                report = pub.read(witness)
                self.assertEqual(report['source'], self.doc['source'])
                self.assertEqual(report['sourceRun'], str(self.doc['run']))
                self.assertEqual(report['execution'], {'source': 'b' * 40, 'run': '999', 'attempt': '2'})
                self.assertEqual(report['installed'], {name: pub.identity(path) for name, path in members.items()})
                self.assertEqual(report['native'], {'pid': 413, 'executable': str(members['executable']),
                                                   'profileName': profile.name, 'sameOwnedExecutable': True,
                                                   'exit': {'code': 0, 'signal': None}})
                self.assertIs(report['physicalUserDeviceVerified'], False)
                self.assertEqual(report['files'], {path.name: pub.identity(path) for path in stage.iterdir()})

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
        self.assertIn('runs-on: macos-26', workflow)
        self.assertIn('    - ' + pub.BRANCH + '\n', workflow)
        self.assertEqual(workflow.count('contents: write'), 1)
        self.assertEqual(workflow.count('python3 -B tools/mouse694-prepare.py'), 3)
        self.assertEqual(pub.KINDS['macos']['previousVersion'], '6.0.93')
        self.assertEqual(pub.KINDS['macos']['previousBlob'], '112b81e23b32f4ad1efa42b172e4574dcf7802cc')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.89-arm64'], 'fa877096fe2fae9da220429c34a1a8fdc52229c5')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.90-arm64'], '3bcf6c1531eda1b5e603a48f63400d51d26e369a')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.91-arm64'], '850aaeb0d1f3df9b4c75df92f2e9c7a453072b19')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'], 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.93-arm64'], '99d4ef4ec50646962a35dd089d53adace3eb8f08')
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
                     'mouse-home-shell.cjs', 'mouse/home-shell.js', 'mouse-home-composer.cjs', 'mouse-home-native-guard.cjs',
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
        for tool in ('upgrade', 'update-button', 'upgrade-evidence', 'from93-upgrade', 'from93-update-button', 'from93-upgrade-evidence', 'account-upgrade', 'install-acceptance'):
            self.assertIn('mouse694-' + tool + '.py', workflow)
        self.assertIn('--execution-source "$GITHUB_SHA"', workflow)


if __name__ == '__main__':
    unittest.main()
