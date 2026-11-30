"""Task-reader import/preparation regressions; unit metadata is not native proof."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
SOURCE_NAME = 'tools/mouse-631-acceptance.py'
CHECKER = 'mouse647-task-evidence.py'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_bytes():
    raw = (TOOLS / 'mouse647-source' / SOURCE_NAME).read_bytes()
    manifest = json.loads((TOOLS / 'mouse647-source-files.json').read_text())
    if sha(raw) != manifest[SOURCE_NAME]:
        raise ValueError('Committed task-reader snapshot differs from its source manifest')
    return raw


def identity_fixture(platform, version, arch):
    # Only exercise the real reader's report-identity/cleanup envelope here.
    # The pixel/task/stress workers are replaced below, so this cannot assert
    # that a native fixture or package passed acceptance.
    report = {'version': version, 'platform': platform, 'arch': arch,
              'ok': True, 'restored': True, 'elapsedMs': 1,
              'cleanup': {'restored': True, 'desktopStateRestored': True}}
    raw = json.dumps(report, sort_keys=True).encode()
    return {'mouse-631-task.json': raw, 'mouse-631-stress.json': raw}


def verify_identity(reader, platform, version, arch):
    raw = identity_fixture(platform, version, arch)
    scope = reader['verify'].__globals__
    with patch.dict(scope, {'verify_task': lambda *_: {'unitOnly': True},
                            'verify_stress': lambda *_: {'unitOnly': True}}):
        return reader['verify'](raw.__getitem__, expected_platform=platform, expected_arch=arch)


def prepare_fixture(directory):
    root = Path(directory) / 'publisher'
    shutil.copytree(TOOLS, root / 'tools', ignore=shutil.ignore_patterns('__pycache__'))
    # The real frozen-lineage reader needs the original published pin bytes.
    for pin in (ROOT / 'staging/mouse').glob('*/pin.json'):
        target = root / pin.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pin, target)
    stage = root / 'staging/mouse/6.0.47-arm64'
    shutil.copyfile(ROOT / 'staging/mouse/6.0.47-arm64/evidence.schema.json',
                    stage / 'evidence.schema.json')
    plan = runpy.run_path(str(root / 'tools/mouse647-publish-plan.py'))
    pin = json.loads((stage / 'pin.json').read_text())
    pin['ready'] = False
    for key in plan['CLAIMS']:
        pin[key] = None
    pin['rtc'] = {key: None for key in pin['rtc']}
    pin['packages'] = {name: {'size': None, 'sha256': None} for name in pin['packages']}
    (stage / 'pin.json').write_text(json.dumps(pin))
    source = Path(directory) / 'source'
    shutil.copytree(TOOLS / 'mouse647-source', source,
                    ignore=shutil.ignore_patterns('__pycache__'))
    # Build identity is fixture-only; the committed graph and task reader are
    # copied unchanged. Older prepare inputs outside that graph are restored
    # from their existing standalone readers by reversing filename binding.
    (source / 'desktop/mouse-build.cjs').write_text("module.exports={version:'6.0.47'};\n")
    for input_name, output_name in (
        ('mouse-638-acceptance.py', 'mouse647-rendering-evidence.py'),
        ('mouse-639-acceptance.py', 'mouse647-adblock-evidence.py'),
        ('mouse-640-settings-acceptance.py', 'mouse647-settings-evidence.py'),
        ('mouse-641-workspace-acceptance.py', 'mouse647-flexible-workspace-evidence.py'),
        ('mouse-642-controls-acceptance.py', 'mouse647-controls-evidence.py'),
        ('mouse-643-polish-acceptance.py', 'mouse647-polish-evidence.py'),
        ('mouse-644-sync-acceptance.py', 'mouse647-sync-evidence.py'),
        ('mouse-644-branding.swift', 'mouse647-branding.swift'),
    ):
        target = source / 'tools' / input_name
        if not target.exists():
            raw = (TOOLS / output_name).read_bytes()
            raw = raw.replace(b'mouse647-task-evidence.py', b'mouse-631-acceptance.py')
            raw = raw.replace(b'mouse647-polish-evidence.py', b'mouse-643-polish-acceptance.py')
            target.write_bytes(raw)
    return root, source, stage


class Mac47TaskChecker(unittest.TestCase):
    def test_import_reader_is_exactly_the_manifest_bound_source_checker(self):
        self.assertEqual((TOOLS / CHECKER).read_bytes(), source_bytes(),
                         'Source and independent task checkers differ')

    def test_real_prepare_refreshes_checker_hashes_and_keeps_frozen46_inactive(self):
        with tempfile.TemporaryDirectory(prefix='mouse647-task-prepare-unit-') as folder:
            root, source, stage = prepare_fixture(folder)
            tools = root / 'tools'
            expected = source_bytes()
            frozen = json.loads((tools / 'mouse647-frozen.json').read_text())
            before = {name: (tools / name).read_bytes() for name in frozen}
            old_pin = (root / 'staging/mouse/6.0.46-arm64/pin.json').read_bytes()
            # A stale non-source output makes omission observable even after
            # the committed standalone reader has already been corrected.
            (tools / CHECKER).write_bytes(b'# owned stale unit output; never native evidence\n')
            result = subprocess.run([sys.executable, str(tools / 'mouse647-prepare.py'),
                                     '--source', str(source)], cwd=root,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((tools / CHECKER).read_bytes(), expected,
                             'prepare omitted the standalone task reader')
            self.assertEqual((tools / 'mouse647-source' / SOURCE_NAME).read_bytes(), expected)
            manifest = json.loads((tools / 'mouse647-source-files.json').read_text())
            self.assertEqual(manifest[SOURCE_NAME], sha(expected))
            schema = json.loads((stage / 'evidence.schema.json').read_text())
            self.assertEqual(schema['x-taskStressGate']['sha256'], sha(expected))
            dependents = [gate for gate in schema.values() if isinstance(gate, dict)
                          and CHECKER in gate.get('dependencies', {})]
            self.assertTrue(dependents, 'task-reader dependent contracts are missing')
            for gate in dependents:
                self.assertEqual(gate['dependencies'][CHECKER], sha(expected))
            for name, raw in before.items():
                self.assertEqual((tools / name).read_bytes(), raw, name)
                self.assertEqual(sha(raw), frozen[name], name)
            self.assertEqual((root / 'staging/mouse/6.0.46-arm64/pin.json').read_bytes(), old_pin)
            with redirect_stdout(io.StringIO()):
                runpy.run_path(str(tools / 'mouse647-reuse.py'))['verify_frozen']()
            self.assertIs(json.loads((stage / 'pin.json').read_text())['ready'], False)
            self.assertFalse((stage / 'PUBLISH_OWNER').exists())

    def test_current_reader_routes_identity_by_evidence_platform(self):
        reader = runpy.run_path(str(TOOLS / CHECKER))
        for platform, version, arch in (('darwin', '6.0.47', 'arm64'),
                                       ('win32', '6.0.46', 'x64'),
                                       ('linux', '6.0.46', 'x64')):
            with self.subTest(platform=platform):
                value = verify_identity(reader, platform, version, arch)
                self.assertEqual((value['version'], value['platform'], value['arch']),
                                 (version, platform, arch))
                self.assertFalse(value['physicalUserDeviceVerified'])

    def test_current_reader_rejects_cross_version_and_wrong_architecture(self):
        reader = runpy.run_path(str(TOOLS / CHECKER))
        for platform, version, arch in (('darwin', '6.0.46', 'arm64'),
                                       ('win32', '6.0.47', 'x64'),
                                       ('linux', '6.0.47', 'x64'),
                                       ('darwin', '6.0.47', 'x64')):
            with self.subTest(platform=platform, version=version, arch=arch):
                with self.assertRaisesRegex(ValueError, 'wrong installed version or native architecture'):
                    verify_identity(reader, platform, version, arch)

    def test_frozen46_reader_keeps_its_original_version_boundary(self):
        frozen = json.loads((TOOLS / 'mouse647-frozen.json').read_text())
        name = 'mouse646-task-evidence.py'
        self.assertEqual(sha((TOOLS / name).read_bytes()), frozen[name])
        reader = runpy.run_path(str(TOOLS / name))
        self.assertEqual(verify_identity(reader, 'darwin', '6.0.46', 'arm64')['version'], '6.0.46')
        with self.assertRaisesRegex(ValueError, 'wrong installed version or native architecture'):
            verify_identity(reader, 'darwin', '6.0.47', 'arm64')


if __name__ == '__main__':
    unittest.main()
