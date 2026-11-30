"""Exercise the real47 source-import dispatcher with owned, offline API fixtures.

The inherited package/network phase and later native evidence phases are stubbed.
The structured source fetch, Git blob checks, snapshot checks, and filesystem
verification remain real. These tests do not claim native or release acceptance.
"""
import base64
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


TOOLS = Path(__file__).resolve().parent
RELEASE = runpy.run_path(str(TOOLS / 'mouse647-release.py'))
IMPORT = RELEASE['import_candidate']
SOURCE = IMPORT.__globals__['_source645']
SOURCE_COMMIT = '3e16f32c015f708a34885743c5d5161826dfd76a'
SOURCE_REPO = 'jeep-jim/OSMINOG'


class SourceImport47(unittest.TestCase):
    def dispatch(self, output, *, corruption=None):
        state = IMPORT.__globals__
        self.events = []
        self.requests = []
        first = next(iter(SOURCE['FILES']))

        def inherited_import():
            self.events.append('inherited')
            # The real preceding phase leaves these flat helpers in OUT. Use
            # exact reviewed bytes wherever they overlap the structured graph;
            # unrelated legacy helpers are explicitly owned fixture content.
            for name in SOURCE['FLAT_HELPERS']:
                source_name = 'tools/' + name
                raw = (SOURCE['checked'](source_name)
                       if source_name in SOURCE['FILES'] else
                       ('# Owned inherited-import fixture: ' + name + '\n').encode())
                (output / name).write_bytes(raw)
            self.assertFalse((output / 'desktop').exists())
            self.assertFalse((output / 'tools').exists())

        def api(repository, route):
            self.assertEqual(self.events, ['inherited'])
            self.assertEqual(repository, SOURCE_REPO)
            prefix, suffix = 'contents/', '?ref=' + SOURCE_COMMIT
            self.assertTrue(route.startswith(prefix) and route.endswith(suffix))
            name = route[len(prefix):-len(suffix)]
            self.assertIn(name, SOURCE['FILES'])
            self.assertNotIn(name, self.requests)
            self.requests.append(name)
            raw = SOURCE['checked'](name)
            if name == first and corruption == 'reviewed-bytes':
                raw += b'\n# Owned corruption fixture\n'
            blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            if name == first and corruption == 'blob-sha':
                blob = '0' * 40
            return {'type': 'file', 'encoding': 'base64', 'sha': blob,
                    'content': base64.b64encode(raw).decode('ascii')}

        def later_import(name, scope, platform=None):
            self.assertIs(scope, state)
            if name == 'extra':
                self.assertEqual(platform, 'darwin')
            # This fails on the old dispatcher before it can hand an absent
            # source tree to the actual extra/RTC/new47 evidence importers.
            SOURCE['verify'](output)
            self.assertEqual(self.requests, list(SOURCE['FILES']))
            self.events.append(name)

        with patch.dict(state, {
            'OUT': output, 'HEAD': SOURCE_COMMIT, 'SOURCE': SOURCE_REPO,
            'api': api, '_original638_import': inherited_import,
        }), patch.dict(state['_extra638'], {
            'import_extra': lambda scope, platform: later_import('extra', scope, platform),
        }), patch.dict(state['_rtc645'], {
            'import_source': lambda scope: later_import('rtc', scope),
        }), patch.dict(state['_new647'], {
            'import_source': lambda scope: later_import('new47', scope),
        }):
            IMPORT()

    def test_dispatcher_fetches_and_verifies_complete_graph_before_extra_imports(self):
        with tempfile.TemporaryDirectory(prefix='mouse647-import-') as folder:
            output = Path(folder)
            self.dispatch(output)
            self.assertEqual(self.events, ['inherited', 'extra', 'rtc', 'new47'])
            self.assertEqual(len(self.requests), len(SOURCE['FILES']))
            SOURCE['verify'](output)
            for name in SOURCE['FILES']:
                self.assertEqual((output / name).read_bytes(), SOURCE['checked'](name))

    def test_dispatcher_rejects_wrong_git_blob_before_extra_imports(self):
        with tempfile.TemporaryDirectory(prefix='mouse647-import-') as folder:
            with self.assertRaisesRegex(ValueError, 'Git blob / reviewed source mismatch'):
                self.dispatch(Path(folder), corruption='blob-sha')
            self.assertEqual(self.events, ['inherited'])
            self.assertEqual(self.requests, [next(iter(SOURCE['FILES']))])

    def test_dispatcher_rejects_changed_bytes_even_with_matching_git_blob(self):
        with tempfile.TemporaryDirectory(prefix='mouse647-import-') as folder:
            with self.assertRaisesRegex(ValueError, 'Git blob / reviewed source mismatch'):
                self.dispatch(Path(folder), corruption='reviewed-bytes')
            self.assertEqual(self.events, ['inherited'])
            self.assertEqual(self.requests, [next(iter(SOURCE['FILES']))])

    def corrupted_graph_blocks_phase(self, phase):
        with tempfile.TemporaryDirectory(prefix='mouse647-import-') as folder:
            output = Path(folder)
            self.dispatch(output)
            changed = output / next(iter(SOURCE['FILES']))
            changed.write_bytes(changed.read_bytes() + b'\n# Owned post-import corruption\n')
            operation = RELEASE[phase]
            state = operation.__globals__
            callbacks = []

            def forbidden(*_args, **_kwargs):
                self.fail('Corrupted source reached a later native/publication callback')

            with patch.dict(state, {
                'OUT': output, 'validate_template': lambda: callbacks.append('template'),
                '_original638_publish': forbidden, '_original645_channel': forbidden,
            }), patch.dict(state['_extra638'], {'fresh': forbidden}), \
                    patch.dict(state['_new647'], {'fresh': forbidden}), \
                    patch.dict(state['_rtc645'], {'before_publication': forbidden}), \
                    patch.dict(state['_services645'], {'require_ready': forbidden}):
                with self.assertRaisesRegex(ValueError, 'imported source graph changed'):
                    operation()
            self.assertEqual(callbacks, ['template'])

    def test_publish_rechecks_imported_graph_before_native_or_publication_callbacks(self):
        self.corrupted_graph_blocks_phase('publish')

    def test_channel_rechecks_imported_graph_before_channel_callbacks(self):
        self.corrupted_graph_blocks_phase('channel')


if __name__ == '__main__':
    unittest.main()
