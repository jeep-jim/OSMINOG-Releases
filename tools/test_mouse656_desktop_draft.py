"""Observed draft-URL regression and offline refusal tests for one exact cleanup."""
import copy
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_mouse656_desktop_publish import p


CAPTURE = Path(__file__).with_name('mouse656-failed-macos-draft.json')
# The cleanup fixture must remain Mac14 when the live publication pin advances to Windows.
PIN = Path(__file__).parent / 'fixtures' / 'mouse656-macos-source14-pin.json'
BASE = f'repos/{p.RELEASE_REPO}'
ENDPOINT = f'{BASE}/releases/466593631'


class DraftURLTests(unittest.TestCase):
    def setUp(self):
        self.release = p.read(CAPTURE)['release']
        self.payload = {a['name']: {'size': a['size'], 'sha256': a['digest'].removeprefix('sha256:')}
                        for a in self.release['assets']}
        self.publisher = self.release['target_commitish']

    def verify(self, draft=True):
        p.verify_release(self.release, 'macos', self.publisher, self.payload, draft)

    def test_observed_temporary_urls_are_draft_only_and_final_urls_remain_exact(self):
        self.verify()
        self.release['draft'] = False
        with self.assertRaisesRegex(ValueError, 'hash/URL'):
            self.verify(False)
        for asset in self.release['assets']:
            asset['browser_download_url'] = (f'https://github.com/{p.RELEASE_REPO}/releases/download/'
                                             + self.release['tag_name'] + '/' + asset['name'])
        self.verify(False)
        self.release['draft'] = True
        self.verify()

    def test_draft_url_cannot_change_origin_repository_path_or_filename(self):
        asset = self.release['assets'][0]
        observed = asset['browser_download_url']
        wrong_urls = [
            observed.replace('https:', 'http:'),
            observed.replace('github.com/', 'github.com.evil.invalid/'),
            observed.replace('github.com/', 'user@github.com/'),
            observed.replace('github.com/', 'github.com:443/'),
            observed.replace(p.RELEASE_REPO, 'other/OSMINOG-Releases'),
            observed.replace('untagged-ad29bd9ad842df2c74c9', 'untagged-nothex'),
            observed.replace('untagged-ad29bd9ad842df2c74c9', 'quadro-macos-v6.0.55-arm64'),
            observed.replace('/' + asset['name'], '/nested/' + asset['name']),
            observed.replace('/' + asset['name'], '/../' + asset['name']),
            observed.replace('/' + asset['name'], '/%2e%2e%2f' + asset['name']),
            observed + '.other', observed + '?raw=1', observed + '#fragment',
        ]
        for url in wrong_urls:
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, 'hash/URL'):
                asset['browser_download_url'] = url
                self.verify()

    def test_draft_url_fix_preserves_asset_state_size_digest_and_release_identity(self):
        for key, value in (('state', 'starter'), ('size', 1), ('digest', 'sha256:' + '0' * 64)):
            original = self.release['assets'][0][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.release['assets'][0][key] = value
                self.verify()
            self.release['assets'][0][key] = original
        for key, value in (('tag_name', 'historical-tag'), ('target_commitish', '0' * 40),
                           ('draft', False), ('prerelease', False)):
            original = self.release[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.release[key] = value
                self.verify()
            self.release[key] = original


class FailedDraftCleanupTests(unittest.TestCase):
    def setUp(self):
        self.expected = p.read(CAPTURE)
        self.pin = p.read(PIN)
        self.assertEqual(p.json_sha(self.pin), self.expected['reviewedPinSHA256'])
        self.before = {'commit': self.expected['mainCommit'], 'tree': '1' * 40,
                       'blobs': {v['feed']: v['previousBlob'] for v in p.KINDS.values()}}
        self.predecessors = {tag: {'id': index, 'tag_name': tag} for index, tag in enumerate(p.PREDECESSOR_TAGS)}
        self.calls, self.audit, self.events = [], [], []

    def run_cleanup(self, release=None, absent=False, changed_second_read=None, persistent=False,
                    tag=None, states=None, history=None, pin=None, publisher='f' * 40, through_publish=False):
        release = copy.deepcopy(self.expected['release'] if release is None else release)
        deleted, reads = False, 0

        def api(endpoint, method='GET', data=None, missing=False):
            nonlocal deleted, reads
            self.calls.append((endpoint, method, data))
            self.events.append(method + ' ' + endpoint)
            if endpoint == ENDPOINT:
                if method == 'DELETE':
                    deleted = True
                    return None
                self.assertEqual(method, 'GET')
                reads += 1
                if absent or deleted and not persistent:
                    self.assertTrue(missing)
                    return None
                if changed_second_read and reads == 2:
                    return copy.deepcopy(changed_second_read)
                return copy.deepcopy(release)
            self.assertEqual(method, 'GET', 'No other external mutation is allowed in this test')
            self.assertTrue(missing)
            if endpoint == f'{BASE}/git/ref/tags/{p.KINDS["macos"]["tag"]}':
                return tag
            self.assertIn(endpoint, [f'{BASE}/{kind}/{definition["tag"]}'
                                     for kind in ('git/ref/tags', 'releases/tags')
                                     for definition in p.KINDS.values()])
            return None

        def registry():
            self.events.append('registry')
            return copy.deepcopy(next(states) if states is not None else self.before)

        def historical(name):
            self.events.append('historical ' + name)
            return copy.deepcopy((history or self.predecessors)[name])

        with ExitStack() as stack:
            stack.enter_context(patch.object(p, 'api', side_effect=api))
            stack.enter_context(patch.object(p, 'registry_state', side_effect=registry))
            stack.enter_context(patch.object(p, 'release_snapshot', side_effect=historical))
            if not through_publish:
                return p.cleanup_failed_macos_draft(pin or self.pin, publisher, self.before, self.predecessors,
                                                    lambda value: self.audit.append(copy.deepcopy(value)))
            # Exercise the real publish call boundary; all network/process functions are offline fakes.
            stack.enter_context(patch.object(p, 'publisher_identity', return_value=publisher))
            stack.enter_context(patch.dict(p.os.environ, {'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1'}))
            stack.enter_context(patch.object(p, 'read_publisher_artifact', return_value={}))
            stack.enter_context(patch.object(p, 'verify_prepared', side_effect=lambda *a: self.events.append('prepared')))
            stack.enter_context(patch.object(p, 'source_provenance', side_effect=lambda *a: self.events.append('source')))
            stack.enter_context(patch.object(p, 'native_verify', side_effect=lambda *a: self.events.append('native')))
            stack.enter_context(patch.object(p.subprocess, 'run', side_effect=lambda *a, **k: self.events.append('services')))
            stack.enter_context(patch.object(p.shutil, 'copyfile', side_effect=ValueError('Stop after cleanup before new payload')))
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / 'publication'
                with self.assertRaisesRegex(ValueError, 'Stop after cleanup'):
                    p.publish(output, Path(temporary) / 'source', self.pin, 10, 11, None)
                self.audit.append(p.read(output / 'receipt.json')['failedDraftCleanup'])

    def assert_no_delete(self):
        self.assertFalse(any(method != 'GET' for _, method, _ in self.calls), self.calls)

    def test_exact_unchanged_unpublished_draft_is_deleted_once_with_readback_and_preservation(self):
        self.run_cleanup()
        self.assertEqual([row for row in self.calls if row[1] != 'GET'], [(ENDPOINT, 'DELETE', None)])
        self.assertEqual([r['status'] for r in self.audit],
                         ['verified-delete-intent', 'deleted-awaiting-readback', 'deleted-and-preservation-verified'])
        self.assertIs(self.audit[-1]['deleted'], True)

    def test_already_absent_draft_does_not_delete_anything(self):
        self.run_cleanup(absent=True)
        self.assert_no_delete()
        self.assertEqual(self.audit[-1]['status'], 'already-absent')

    def test_changed_release_metadata_or_published_state_refuses_before_delete(self):
        for key, value in (('id', 444023765), ('tag_name', 'quadro-macos-v6.0.55-arm64'),
                           ('target_commitish', '0' * 40), ('name', 'Changed'), ('body', 'Changed'),
                           ('created_at', '2020-01-01T00:00:00Z'), ('updated_at', '2026-12-02T17:00:00Z'),
                           ('draft', False), ('published_at', '2026-12-02T17:00:00Z'), ('immutable', True)):
            with self.subTest(key=key):
                self.calls.clear()
                release = copy.deepcopy(self.expected['release'])
                release[key] = value
                with self.assertRaisesRegex(ValueError, 'changed'):
                    self.run_cleanup(release=release)
                self.assert_no_delete()

    def test_every_asset_identity_and_complete_set_must_match_before_delete(self):
        for key, value in (('id', 1), ('name', 'other.dmg'), ('state', 'starter'), ('size', 1),
                           ('digest', 'sha256:' + '0' * 64), ('browser_download_url', 'https://github.com/other'),
                           ('url', 'https://api.github.com/other'), ('created_at', '2020-01-01T00:00:00Z'),
                           ('updated_at', '2026-12-02T17:00:00Z'), ('missing', None), ('extra', None)):
            with self.subTest(key=key):
                self.calls.clear()
                release = copy.deepcopy(self.expected['release'])
                if key == 'missing':
                    release['assets'].pop()
                elif key == 'extra':
                    release['assets'].append(copy.deepcopy(release['assets'][0]))
                else:
                    release['assets'][0][key] = value
                with self.assertRaisesRegex(ValueError, 'changed'):
                    self.run_cleanup(release=release)
                self.assert_no_delete()

    def test_scope_pin_publisher_registry_history_and_existing_tag_are_not_waived(self):
        wrong_pin = copy.deepcopy(self.pin)
        wrong_pin['source'] = '0' * 40
        wrong_scope = copy.deepcopy(self.pin)
        wrong_scope['scope'] = 'windows'
        wrong_state = {**self.before, 'commit': '0' * 40}
        wrong_history = copy.deepcopy(self.predecessors)
        wrong_history[p.PREDECESSOR_TAGS[0]]['id'] = 999
        cases = [{'pin': wrong_pin}, {'pin': wrong_scope}, {'publisher': self.expected['origin']['publisher']},
                 {'states': iter([wrong_state])}, {'history': wrong_history}, {'tag': {'ref': 'existing'}}]
        for index, kwargs in enumerate(cases):
            with self.subTest(case=index):
                self.calls.clear()
                with self.assertRaises(ValueError):
                    self.run_cleanup(**kwargs)
                self.assert_no_delete()

    def test_second_read_changed_draft_refuses_without_delete(self):
        changed = copy.deepcopy(self.expected['release'])
        changed['draft'] = False
        with self.assertRaisesRegex(ValueError, 'changed before deletion'):
            self.run_cleanup(changed_second_read=changed)
        self.assert_no_delete()
        self.assertEqual(self.audit[-1]['status'], 'verified-delete-intent')

    def test_delete_requires_absent_readback_and_unchanged_registry(self):
        for kwargs in ({'persistent': True}, {'states': iter([self.before, self.before,
                                                            {**self.before, 'commit': '0' * 40}])}):
            with self.subTest(kwargs=list(kwargs)):
                self.calls.clear()
                with self.assertRaises(ValueError):
                    self.run_cleanup(**kwargs)
                self.assertEqual([row for row in self.calls if row[1] != 'GET'], [(ENDPOINT, 'DELETE', None)])
                self.assertEqual(self.audit[-1]['status'], 'deleted-awaiting-readback')

    def test_real_publish_calls_cleanup_only_after_all_new_native_source_and_preservation_gates(self):
        self.run_cleanup(through_publish=True)
        delete = self.events.index('DELETE ' + ENDPOINT)
        for event in ('prepared', 'source', 'native', 'services', 'registry',
                      *('historical ' + tag for tag in p.PREDECESSOR_TAGS)):
            self.assertLess(self.events.index(event), delete, event)
        self.assertEqual(self.audit[-1]['status'], 'deleted-and-preservation-verified')
        self.assertEqual([row for row in self.calls if row[1] != 'GET'], [(ENDPOINT, 'DELETE', None)])


class DeleteTransportTests(unittest.TestCase):
    def test_only_fixed_draft_delete_accepts_empty_204_body(self):
        response = subprocess.CompletedProcess([], 0, stdout='', stderr='')
        with patch.object(p.subprocess, 'run', return_value=response) as process:
            self.assertIsNone(p.api(ENDPOINT, 'DELETE'))
            self.assertEqual(process.call_count, 1)
            with self.assertRaises(json.JSONDecodeError):
                p.api(ENDPOINT)
        for endpoint in (f'{BASE}/releases/444023765', f'{BASE}/git/refs/tags/historical'):
            with patch.object(p.subprocess, 'run') as process, self.assertRaises(ValueError):
                p.api(endpoint, 'DELETE')
            process.assert_not_called()


if __name__ == '__main__':
    unittest.main()
