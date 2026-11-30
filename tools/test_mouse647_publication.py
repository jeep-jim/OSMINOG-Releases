"""Reject unsafe47 publication metadata; synthetic fixtures are not native proof."""
import ast
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
PLAN = runpy.run_path(str(TOOLS / 'mouse647-publish-plan.py'))
REUSE = runpy.run_path(str(TOOLS / 'mouse647-reuse.py'))
SOURCE = runpy.run_path(str(TOOLS / 'mouse647-source.py'))
FEATURE = runpy.run_path(str(TOOLS / 'mouse647-feature-evidence.py'))


def unready(root):
    stage = root / 'staging/mouse/6.0.47-arm64'
    stage.mkdir(parents=True)
    value = json.loads((ROOT / 'staging/mouse/6.0.47-arm64/pin.json').read_text())
    value['ready'] = False
    for key in PLAN['CLAIMS']:
        value[key] = None
    value['rtc'] = {key: None for key in value['rtc']}
    value['packages'] = {name: {'size': None, 'sha256': None} for name in value['packages']}
    (stage / 'pin.json').write_text(json.dumps(value))
    return stage, value


class Publication47(unittest.TestCase):
    def test_old46_validator_and_published_pin_bytes_remain_frozen(self):
        REUSE['verify_frozen']()
        previous = REUSE['previous']()
        self.assertEqual(previous['source'], 'ac28a51ccf8504d7788fe69679924fdd7ecd6869')
        self.assertEqual(previous['version'], '6.0.46')
        self.assertEqual(previous['packages']['Mouse-Browser-6.0.46-mac-arm64.dmg']['sha256'],
                         '3891072a05cebe2e571f669150dfb0911b039942ec80e8465372e562a56c89cb')

    def test_changed_frozen_dependency_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'mouse646-reuse.py'
            file.write_bytes((TOOLS / file.name).read_bytes() + b'\n')
            with patch.dict(REUSE['checked'].__globals__, {'TOOLS': Path(folder)}):
                with self.assertRaisesRegex(ValueError, 'Immutable46'):
                    REUSE['checked'](file.name)

    def test_only_mac_is_authorized(self):
        for platform in ('windows-x64', 'linux-x64', 'darwin', 'macos-x64'):
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                PLAN['publication_ready'](platform)
        for platform in ('win32', 'linux'):
            with self.subTest(platform=platform), self.assertRaises(ValueError):
                REUSE['previous'](platform)

    def test_unready_template_cannot_run_native_publisher(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            unready(root)
            self.assertFalse(PLAN['publication_ready']('macos-arm64', root=root,
                load=lambda *_: self.fail('unready candidate invoked publication validator')))

    def test_unready_provenance_packages_rtc_and_owner_are_rejected(self):
        mutations = [lambda value: value.update(source='a' * 40),
                     lambda value: value.update(archiveSHA256='b' * 64),
                     lambda value: value['rtc'].update(run=123),
                     lambda value: value['packages']['Mouse-Browser-6.0.47-mac-arm64.dmg'].update(size=123)]
        for mutation in mutations:
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                stage, value = unready(root)
                mutation(value)
                (stage / 'pin.json').write_text(json.dumps(value))
                with self.assertRaises(ValueError):
                    PLAN['read_plan'](root)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage, _ = unready(root)
            (stage / 'PUBLISH_OWNER').write_text(PLAN['TRIGGER'])
            with self.assertRaises(ValueError):
                PLAN['read_plan'](root)

    def test_new_non_mac_staging_is_rejected(self):
        for platform in ('windows-x64', 'linux-x64'):
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                unready(root)
                (root / ('staging/mouse/6.0.47-' + platform)).mkdir()
                with self.assertRaises(ValueError):
                    PLAN['read_plan'](root)

    def test_previous46_native_updater_route_and_exact_package_are_required(self):
        tree = REUSE['adapted_tree']('mouse637-update-button-evidence.py')
        text = ast.unparse(tree)
        self.assertIn("VERSION, PREVIOUS = ('6.0.47', '6.0.46')", text)
        self.assertIn("['#settings-button', '#settings-sidebar-update', '#update-download', '#update-install']", text)
        for retained in ("event.get('trusted') is True", 'updaterBlobSHA', "old['executable']"):
            self.assertIn(retained, text)
        baseline = REUSE['baselines']()['darwin']
        self.assertEqual(baseline['name'], 'Mouse-Browser-6.0.46-mac-arm64.dmg')
        self.assertEqual(baseline['size'], 132906840)

    def test_source_gate_binds_every_named_native_phase_and_exact_attempt(self):
        tree = REUSE['adapted_tree']('mouse632-release.py')
        nodes = [node for node in ast.walk(tree) if isinstance(node, ast.If) and any(
            isinstance(item, ast.Constant) and item.value == 'Pinned exact native source attempt has not passed all package gates'
            for item in ast.walk(node))]
        self.assertEqual(len(nodes), 1)
        predicate = compile(ast.Expression(nodes[0].test), '<synthetic-source-predicate>', 'eval')
        names = ('Prepare pinned Port runtime tools', 'Check removed Agent source boundary',
                 'Retained and new Mouse unit contracts', 'Verify owner-supplied mouse source and both app themes',
                 'Prepare pinned Chromium acceptance tools', 'Check shipped welcome, passwords, settings and actual RTC transport',
                 'Build native Mouse DMG and ZIP', 'Resolve owned CI runner network prompt',
                 'Verify installed app, screenshots, controls and saved profile',
                 'Bind release bytes to verified source')
        accepted = {'HEAD': 'a' * 40, 'RUN': 123, 'ATTEMPT': 2,
                    'run': {'status': 'completed', 'conclusion': 'success'},
                    'passed': [{'head_sha': 'a' * 40, 'run_id': 123, 'run_attempt': 2,
                                'steps': [{'name': name, 'status': 'completed', 'conclusion': 'success'} for name in names]}]}
        self.assertFalse(eval(predicate, accepted))
        for name in names:
            bad = copy.deepcopy(accepted)
            bad['passed'][0]['steps'] = [step for step in bad['passed'][0]['steps'] if step['name'] != name]
            with self.subTest(missing=name):
                self.assertTrue(eval(predicate, bad))
            for state, conclusion in (('completed', 'failure'), ('completed', 'skipped'), ('in_progress', None)):
                bad = copy.deepcopy(accepted)
                step = next(step for step in bad['passed'][0]['steps'] if step['name'] == name)
                step.update(status=state, conclusion=conclusion)
                with self.subTest(step=name, state=state, conclusion=conclusion):
                    self.assertTrue(eval(predicate, bad))
        for key, value in (('head_sha', 'b' * 40), ('run_id', 124), ('run_attempt', 1)):
            bad = copy.deepcopy(accepted)
            bad['passed'][0][key] = value
            self.assertTrue(eval(predicate, bad))
        bad = copy.deepcopy(accepted)
        bad['run']['conclusion'] = 'failure'
        self.assertTrue(eval(predicate, bad))
        self.assertIn("f'mouse-arm64-verification-{ATTEMPT}'", ast.unparse(tree))

    def test_source_graph_contains_current_readers_and_mac_only_flash_workflow(self):
        SOURCE['validate']()
        for name in ('tools/mouse-647-passwords-acceptance.cjs', 'tools/mouse-647-welcome-verify.cjs',
                     'tools/mouse-647-settings-acceptance.py', 'tools/mouse-647-macos-ci-prompts.swift',
                     '.github/workflows/mouse-flash-macos47.yml',
                     'desktop/mouse/port-data.js', 'desktop/port-companion/android/app/src/main/assets/peer.js'):
            self.assertIn(name, SOURCE['FILES'])
        flash = runpy.run_path(str(TOOLS / 'mouse647-flash-evidence.py'))
        self.assertEqual(flash['platform_contract']('darwin')[1:3], ('mouse-flash-direct-transfer-evidence', 'direct-transfer'))
        self.assertEqual(flash['contract']()['sourceWorkflowSHA256'], hashlib.sha256(SOURCE['checked']('.github/workflows/mouse-flash-macos47.yml')).hexdigest())

    def test_settings_reader_imports_its_bound_python_pixel_dependency(self):
        reader_name = 'tools/mouse-647-settings-acceptance.py'
        dependency_name = 'tools/mouse-631-acceptance.py'
        reader_path = SOURCE['SNAPSHOT'] / reader_name
        reader = runpy.run_path(str(reader_path))
        self.assertTrue(callable(reader['verify']))
        dependency_path = Path(reader['P'].__file__)
        self.assertEqual(dependency_path, SOURCE['SNAPSHOT'] / dependency_name)
        self.assertEqual(dependency_path.read_bytes(), SOURCE['checked'](dependency_name))
        with tempfile.TemporaryDirectory() as folder:
            isolated = Path(folder) / reader_path.name
            isolated.write_bytes(SOURCE['checked'](reader_name))
            with self.assertRaises(FileNotFoundError):
                runpy.run_path(str(isolated))

    def test_release_name_changes_only_the_public_post_metadata(self):
        def release_payload(tree):
            calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Name) and node.func.id == 'api'
                     and len(node.args) == 4 and isinstance(node.args[1], ast.Constant)
                     and node.args[1].value == 'releases' and isinstance(node.args[2], ast.Constant)
                     and node.args[2].value == 'POST']
            self.assertEqual(len(calls), 1)
            payload = calls[0].args[3]
            self.assertIsInstance(payload, ast.Dict)
            return {key.value: value for key, value in zip(payload.keys, payload.values)}

        previous = release_payload(REUSE['BASE']['adapted_tree']('mouse632-release.py'))
        current = release_payload(REUSE['adapted_tree']('mouse632-release.py'))
        self.assertEqual(current.keys(), previous.keys())
        self.assertEqual(ast.literal_eval(current['name']), 'Mouse Browser 6.0.47 — Порт, пароли и настройки')
        for key in previous.keys() - {'name'}:
            self.assertEqual(ast.dump(current[key]), ast.dump(previous[key]), key)
        notes = (ROOT / 'staging/mouse/6.0.47-arm64/RELEASE_NOTES.md').read_text()
        self.assertEqual(notes.splitlines()[0], '# ' + ast.literal_eval(current['name']))

    def test_new47_contract_keeps_fixture_and_auth_limits_explicit(self):
        contract = FEATURE['contract']()
        self.assertTrue(contract['sourceAndFreshInstalled'])
        self.assertFalse(contract['savedReportAcceptedAsInput'])
        for key in ('physicalPhoneVerified', 'systemAuthenticationExercised', 'physicalUserDeviceVerified'):
            self.assertIs(contract[key], False)
        self.assertEqual(len(contract['featureTokens']), 5)

    def test_failed_ready_validation_cannot_enable_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage, value = unready(root)
            value['ready'] = True
            value['rtc'] = {'run': 1, 'attempt': 1, 'job': 1, 'artifact': 1, 'archiveSHA256': 'a' * 64}
            (stage / 'pin.json').write_text(json.dumps(value))
            (stage / 'PUBLISH_OWNER').write_text(PLAN['TRIGGER'])
            def rejected():
                raise ValueError('missing accepted source/native package pins')
            with self.assertRaisesRegex(ValueError, 'missing accepted'):
                PLAN['publication_ready']('macos-arm64', root=root, load=lambda *_: {'validate': rejected})

    def test_retained_verifiers_remain_structurally_equal_except_identity(self):
        def shape(tree):
            # Assertions, branches, operations and calls cannot disappear when
            # current version and baseline strings are rebound for47.
            return [type(node).__name__ for node in ast.walk(tree) if not isinstance(node, ast.Constant)]
        for name in ('mouse637-native-evidence.py', 'mouse637-retained-owner-evidence.py',
                     'mouse637-agent-removal-evidence.py', 'mouse637-motion-trace.py'):
            with self.subTest(reader=name):
                self.assertEqual(shape(REUSE['BASE']['adapted_tree'](name)), shape(REUSE['adapted_tree'](name)))


if __name__ == '__main__':
    unittest.main()
