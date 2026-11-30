"""Owned offline transport/unit checks, not native or full-import evidence."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parent
SOURCE = runpy.run_path(str(TOOLS / 'mouse647-source.py'))
REUSE = runpy.run_path(str(TOOLS / 'mouse647-reuse.py'))
TASK = runpy.run_path(str(TOOLS / 'mouse647-task-evidence.py'))
SOURCE_COMMIT = '3e16f32c015f708a34885743c5d5161826dfd76a'
SOURCE_REPO = 'jeep-jim/OSMINOG'


def compile_nodes(nodes, scope):
    tree = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    exec(compile(tree, '<exact-publisher-owned-unit>', 'exec'), scope)
    return scope


def stock_function(name):
    return next(node for node in REUSE['adapted_tree']('mouse632-release.py').body
                if isinstance(node, ast.FunctionDef) and node.name == name)


def phase_function(name, scope):
    tree = ast.parse((TOOLS / 'mouse647-release.py').read_text())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
    compile_nodes([function], scope)
    return scope[name]


def seed_flat(output):
    # The graph payload below is the actual hash-bound source snapshot. Flat
    # legacy payloads absent from that snapshot are explicit owned unit bytes;
    # they are never presented as real downloaded helpers or native evidence.
    for name in SOURCE['FLAT_HELPERS']:
        key = 'tools/' + name
        raw = SOURCE['checked'](key) if key in SOURCE['FILES'] else ('owned-flat-unit:' + name).encode()
        (output / name).write_bytes(raw)


def offline_graph_api(repo, endpoint):
    if repo != SOURCE_REPO or not endpoint.startswith('contents/') or '?ref=' not in endpoint:
        raise ValueError('Unexpected owned offline transport request')
    name, source = endpoint[len('contents/'):].split('?ref=')
    if source != SOURCE_COMMIT:
        raise ValueError('Offline transport source differs')
    raw = SOURCE['checked'](name)
    return {'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(raw).decode(),
            'sha': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


class ImportHelpers(unittest.TestCase):
    def test_mac47_identity_does_not_bypass_any_native_fixture_requirement(self):
        # Correct identity reaches the next unchanged gate; this deliberately
        # incomplete unit report must never become accepted native evidence.
        raw = json.dumps({'version': '6.0.47', 'platform': 'darwin', 'arch': 'arm64'}).encode()
        with self.assertRaisesRegex(ValueError, 'native fixture failed'):
            TASK['verify'](lambda name: raw, expected_platform='darwin', expected_arch='arm64')

    def test_stale_and_foreign_versions_are_rejected_by_the_actual_reader(self):
        for version in ('6.0.29', '6.0.46', '6.0.48', None):
            with self.subTest(version=version):
                raw = json.dumps({'version': version, 'platform': 'darwin', 'arch': 'arm64'}).encode()
                with self.assertRaisesRegex(ValueError, 'wrong installed version or native architecture'):
                    TASK['verify'](lambda name: raw, expected_platform='darwin', expected_arch='arm64')

    def test_stock_mac_wrapper_rejects_foreign_platform_before_the_task_reader(self):
        for platform, arch in (('win32', 'x64'), ('linux', 'x64'), ('darwin', 'x64')):
            with self.subTest(platform=platform, arch=arch):
                raw = json.dumps({'ok': True, 'version': '6.0.47', 'platform': platform, 'arch': arch}).encode()
                scope = {'json': json, 'V': '6.0.47'}
                compile_nodes([stock_function('verify_631')], scope)
                with self.assertRaisesRegex(ValueError, 'wrong identity'):
                    scope['verify_631'](lambda name: raw)

    def test_import_runs_the_real_source_materialization_before_other_import_gates(self):
        with tempfile.TemporaryDirectory() as folder:
            output, events = Path(folder), []
            def original():
                events.append('legacy-flat-import')
                seed_flat(output)
            def fetched(*args):
                events.append('source-fetch')
                SOURCE['fetch'](*args)
            def supplemental(module, platform):
                SOURCE['verify'](output)
                self.assertEqual(platform, 'darwin')
                events.append('extra')
            scope = {'OUT': output, 'SOURCE': SOURCE_REPO, 'HEAD': SOURCE_COMMIT, 'api': offline_graph_api,
                     '_original638_import': original, '_source645': {'fetch': fetched},
                     '_extra638': {'import_extra': supplemental},
                     '_rtc645': {'import_source': lambda module: events.append('rtc')},
                     '_new647': {'import_source': lambda module: events.append('new647')}}
            phase_function('import_candidate', scope)()
            self.assertEqual(events, ['legacy-flat-import', 'source-fetch', 'extra', 'rtc', 'new647'])
            SOURCE['verify'](output)

    def test_publish_and_channel_check_the_real_graph_before_side_effects(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            seed_flat(output)
            SOURCE['fetch'](offline_graph_api, SOURCE_REPO, SOURCE_COMMIT, output)
            name = next(iter(SOURCE['FILES']))
            original = (output / name).read_bytes()
            for phase in ('publish', 'channel'):
                for corrupt in (False, True):
                    with self.subTest(phase=phase, corrupt=corrupt):
                        (output / name).write_bytes(original + b'\n' if corrupt else original)
                        events = []
                        def verified(path):
                            events.append('source-verify')
                            SOURCE['verify'](path)
                        scope = {'OUT': output, 'STAGE': output,
                                 'validate_template': lambda: events.append('template'),
                                 '_source645': {'verify': verified},
                                 '_extra638': {'fresh': lambda module, platform: events.append('extra')},
                                 '_new647': {'fresh': lambda module: events.append('new647')},
                                 '_rtc645': {'before_publication': lambda module: events.append('rtc')},
                                 '_services645': {'require_ready': lambda *args, **kwargs: events.append('services')},
                                 '_original638_publish': lambda: events.append('publish-effect'),
                                 '_original645_channel': lambda: events.append('channel-effect')}
                        call = phase_function(phase, scope)
                        if corrupt:
                            with self.assertRaisesRegex(ValueError, 'imported source graph changed'):
                                call()
                            self.assertEqual(events, ['template', 'source-verify'])
                        else:
                            call()
                            expected = ['template', 'source-verify']
                            if phase == 'publish':
                                expected += ['extra', 'new647']
                            self.assertEqual(events, expected + ['rtc', 'services', phase + '-effect'])


if __name__ == '__main__':
    unittest.main()
