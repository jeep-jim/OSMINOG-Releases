"""Offline refusal controls for the Mac66 publisher. No API mutations or native launches."""
import base64
from copy import deepcopy
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('mac66_publisher', ROOT / 'tools/mouse666-macos-publish.py')
pub = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pub)


class Publisher(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.doc = pub.read(ROOT / pub.PIN_PATH)
        self.doc.update(readiness='READY', template=False, windowsPublisher=pub.WINDOWS_PUBLISHER,
                        protectedFeeds={**pub.PROTECTED_BASELINE, pub.WINDOWS_FEED: pub.WINDOWS_FEED_BLOB})
        self.path = self.temp / 'fixture.json'

    def load(self, value):
        pub.write(self.path, value)
        return pub.configure(self.path)

    def test_expected_shape(self):
        self.assertEqual(self.load(self.doc), self.doc)

    def test_closed_source_and_publisher(self):
        for field, value in {
            'source': 'a' * 40, 'run': 48684663019, 'attempt': 2,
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

    def test_windows56_preserved_without_waiting_for_windows65(self):
        self.assertEqual(pub.WINDOWS_VERSION, '6.0.56')
        self.assertEqual(self.load(self.doc)['protectedFeeds'][pub.WINDOWS_FEED], pub.WINDOWS_FEED_BLOB)
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS[pub.WINDOWS_TAG], self.doc['windowsPublisher'])
        with patch.object(pub, 'release_snapshot', side_effect=lambda tag, commit: (tag, commit)) as snapshot:
            observed = pub.predecessor_state(self.doc)
        self.assertEqual(observed[pub.WINDOWS_TAG], (pub.WINDOWS_TAG, pub.WINDOWS_PUBLISHER))
        self.assertNotIn('mouse-windows-v6.0.65-x64', observed)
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
            z.writestr('mouse66-public-readiness.json', '{}')
        identity = pub.identity(zipped)
        directory = self.temp / 'proofs' / key
        pub.extract(zipped, directory)
        pin = {'artifacts': {key: identity}}
        self.assertEqual(pub.verify_source_archives(self.temp, pin)[key],
                         {'mouse66-public-readiness.json': pub.identity(directory / 'mouse66-public-readiness.json')})
        file = directory / 'mouse66-public-readiness.json'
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
        for file in ('mac65/upgrade-acceptance.json', 'account65/account666-upgrade.json'):
            pub.write(proof / 'upgrades' / file, {})
        with patch.object(pub.subprocess, 'run') as launch, patch.dict(os.environ, {'GH_TOKEN': 'test'}):
            pub.installed_verify(self.temp, proof, self.temp, self.doc,
                                 {'sha': 'b' * 40, 'runId': '123', 'attempt': '1'})
            args = launch.call_args.args[0]
            self.assertIn('--verify-only', args)
            self.assertNotIn('--bind', args)
            self.assertNotIn('GH_TOKEN', launch.call_args.kwargs['env'])
            self.assertEqual(args[args.index('--source') + 1], pub.SOURCE)
            self.assertEqual(args[args.index('--execution-source') + 1], 'b' * 40)

    def test_no_other_platform_feed_mutation(self):
        def state(mac, win, mode='100644'):
            blobs = {pub.KINDS['macos']['feed']: mac, pub.WINDOWS_FEED: win}
            return {'blobs': blobs, 'leaves': {p: [mode, 'blob', value] for p, value in blobs.items()}}
        expected = {pub.KINDS['macos']['feed']: 'new'}
        pub.check_registry_change(state('old', 'win'), state('new', 'win'), expected, 'macos')
        for after in (state('new', 'changed'), state('new', 'win', '100755'), state('wrong', 'win')):
            with self.assertRaises(ValueError):
                pub.check_registry_change(state('old', 'win'), after, expected, 'macos')

    def test_exact_push_context(self):
        env = {'GITHUB_SHA': 'a' * 40, 'GITHUB_REPOSITORY': pub.RELEASE_REPO,
               'GITHUB_REF': 'refs/heads/' + pub.BRANCH, 'GITHUB_EVENT_NAME': 'push',
               'GITHUB_WORKFLOW_REF': pub.RELEASE_REPO + '/' + pub.WORKFLOW + '@refs/heads/' + pub.BRANCH}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(pub.publisher_identity(), env['GITHUB_SHA'])
            for key in env:
                with patch.dict(os.environ, {key: 'wrong'}), self.assertRaises(ValueError):
                    pub.publisher_identity()

    def test_workflow_matches_source_contract(self):
        workflow = (ROOT / pub.WORKFLOW).read_text()
        self.assertIn('runs-on: macos-26', workflow)
        self.assertIn('    - ' + pub.BRANCH + '\n', workflow)
        self.assertEqual(workflow.count('contents: write'), 1)
        self.assertNotIn('electron-builder', workflow)
        self.assertNotIn('--bind', workflow)
        for tool in ('upgrade', 'update-button', 'upgrade-evidence', 'account-upgrade', 'install-acceptance'):
            self.assertIn('mouse666-' + tool + '.py', workflow)
        self.assertIn('--execution-source "$GITHUB_SHA"', workflow)


if __name__ == '__main__':
    unittest.main()
