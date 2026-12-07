"""Narrow fake-API tests of the actual662 predecessor and one-leaf663 CAS."""
import base64
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_mouse663_android_contract import P, pin_value, record


class ExactAndroidFeed(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.before = (Path(__file__).parent / 'testfixtures/home63/previous-feed.json').read_bytes()
        self.pin = pin_value()
        self.assertEqual(record(self.before), {key: self.pin['existingFeed'][key] for key in ('size', 'sha256')})

    def test_missing_replaced_or_symlink_feed_refuses_before_api(self):
        for entries in ({}, {P.FEED: ('100644', 'blob', '0' * 40)},
                        {P.FEED: ('120000', 'blob', self.pin['existingFeed']['gitBlobSha'])}):
            with self.subTest(entries=entries), patch.object(P, 'api') as api, self.assertRaises(ValueError):
                P.require_existing_feed(self.pin, 'parent', entries)
            api.assert_not_called()

    def transport(self, *, concurrent=False, changed_other=False, changed_previous=False):
        prior = self.pin['existingFeed']
        leaves = [{'path': name, 'mode': '100644', 'type': 'blob', 'sha': 'old-' + str(index)}
                  for index, name in enumerate(('channels/mouse/macos-arm64.json', 'channels/mouse/windows-x64.json',
                                                'channels/mouse/linux-x64.json', 'channels/mouse/tv-android.json',
                                                'registry.json', 'site/index.html'))]
        leaves.append({'path': P.FEED, 'mode': '100644', 'type': 'blob', 'sha': prior['gitBlobSha']})
        captured = {'refs': 0, 'patches': []}
        def api(endpoint, method='GET', payload=None, **kwargs):
            if endpoint.endswith('/git/ref/heads/main'):
                captured['refs'] += 1
                return {'object': {'sha': 'other-main' if concurrent and captured['refs'] == 2 else 'fresh-main'}}
            if endpoint.endswith('/git/commits/fresh-main'): return {'tree': {'sha': 'old-tree'}}
            if endpoint.endswith('/git/trees/old-tree?recursive=1'): return {'truncated': False, 'tree': copy.deepcopy(leaves)}
            if endpoint.endswith('/contents/' + P.FEED + '?ref=fresh-main'):
                return {'type': 'file', 'path': P.FEED, 'sha': prior['gitBlobSha'], 'size': prior['size'],
                        'encoding': 'base64', 'content': base64.b64encode(self.before + (b' ' if changed_previous else b'')).decode()}
            if endpoint.endswith('/git/blobs'):
                self.assertEqual(method, 'POST'); captured['raw'] = base64.b64decode(payload['content'])
                return {'sha': 'new-feed-blob'}
            if endpoint.endswith('/git/trees'):
                self.assertEqual(method, 'POST')
                self.assertEqual(payload, {'base_tree': 'old-tree', 'tree': [
                    {'path': P.FEED, 'mode': '100644', 'type': 'blob', 'sha': 'new-feed-blob'}]})
                return {'sha': 'new-tree'}
            if endpoint.endswith('/git/trees/new-tree?recursive=1'):
                rows = [copy.deepcopy(row) for row in leaves if row['path'] != P.FEED]
                if changed_other: rows[0]['sha'] = 'unexpected-mac-mutation'
                return {'truncated': False, 'tree': rows + [{'path': P.FEED, 'mode': '100644', 'type': 'blob', 'sha': 'new-feed-blob'}]}
            if endpoint.endswith('/git/commits'):
                self.assertEqual(method, 'POST'); self.assertEqual(payload['parents'], ['fresh-main'])
                return {'sha': 'new-commit', 'parents': [{'sha': 'fresh-main'}]}
            if endpoint.endswith('/git/refs/heads/main'):
                self.assertEqual(method, 'PATCH'); self.assertEqual(payload, {'sha': 'new-commit', 'force': False})
                captured['patches'].append(payload); return {}
            if endpoint.endswith('/contents/' + P.FEED + '?ref=new-commit'):
                return {'sha': 'new-feed-blob', 'content': base64.b64encode(captured['raw']).decode()}
            raise AssertionError('Unexpected fake API call: ' + endpoint)
        return api, captured

    def activate(self, api, captured):
        release = {'published_at': '2026-12-05T00:00:00Z', 'assets': [{'name': P.APK,
            'browser_download_url': 'https://github.com/' + P.RELEASE_REPO + '/releases/download/' + P.TAG + '/' + P.APK}]}
        with patch.object(P, 'api', side_effect=api), patch.object(P, 'public_get', side_effect=lambda *_: (
                {**record(captured['raw']), 'anonymousFullGet': True}, captured['raw'])):
            return P.activate_feed(self.pin, release, {P.APK: record(b'Explicit synthetic unit APK')}, self.root)

    def test_only_android_leaf_advances_with_actual661_bytes_and_nonforce_parent(self):
        api, captured = self.transport()
        review = self.activate(api, captured)
        self.assertEqual(len(captured['patches']), 1)
        self.assertTrue(review['allOtherLeavesPreserved'])
        self.assertEqual(review['previousFeed'], self.pin['existingFeed'])
        self.assertEqual(json.loads(captured['raw'])['versionCode'], 663)
        self.assertEqual(json.loads(captured['raw'])['signerSha256'], P.SIGNER)
        self.assertEqual(json.loads((self.root / 'feed-intent.json').read_text())['onlyChangedPath'], P.FEED)

    def test_concurrent_main_other_channel_mutation_or_changed661_bytes_refuse_ref_update(self):
        for options in ({'concurrent': True}, {'changed_other': True}, {'changed_previous': True}):
            api, captured = self.transport(**options)
            with self.subTest(options=options), self.assertRaises(ValueError): self.activate(api, captured)
            self.assertEqual(captured['patches'], [])


if __name__ == '__main__':
    unittest.main()
