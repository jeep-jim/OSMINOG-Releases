"""Reject wrong Windows645 provenance and filesystem escape; fixtures are not native release proof."""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
REUSE = runpy.run_path(str(TOOLS / 'mouse645-windows-reuse.py'))
SOURCE = runpy.run_path(str(TOOLS / 'mouse645-source.py'))
NEW = runpy.run_path(str(TOOLS / 'mouse645-new-evidence.py'))
PLAN = runpy.run_path(str(TOOLS / 'mouse645-publish-plan.py'))
RTC = runpy.run_path(str(TOOLS / 'mouse645-flash-evidence.py'))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Windows645Publication(unittest.TestCase):
    def test_exact_published642_and_legacy629_remain_distinct(self):
        REUSE['verify_frozen']()
        old = REUSE['previous']('win32')
        self.assertEqual(old['source'], 'ac51d80d4190bce54d8cc5f7017359dcb8fa838c')
        self.assertEqual(old['version'], '6.0.42')
        self.assertEqual(old['package']['sha256'], '405309cf649fc46ed690726afc857ed391288408192923e555c70f8994e93b57')
        checker = REUSE['load']('mouse632-windows-release.py')
        self.assertEqual(checker['VERSION'], '6.0.45')
        self.assertEqual(checker['PREVIOUS_WINDOWS']['version'], '6.0.29')
        self.assertEqual(checker['PREVIOUS_WINDOWS']['package']['size'], 125623123)
        upgrade = REUSE['load']('mouse637-upgrade-evidence.py')
        self.assertEqual(upgrade['MARKER'], 'MOUSE_645_REAL_642_TO_645_PROFILE_PASS')
        self.assertEqual(upgrade['BASELINES']['win32']['sha256'], old['package']['sha256'])
        button = REUSE['load']('mouse637-update-button-evidence.py')
        self.assertEqual((button['VERSION'], button['PREVIOUS']), ('6.0.45', '6.0.42'))
        self.assertEqual(button['MARKER'], 'MOUSE_645_REAL_642_TO_645_UPDATE_BUTTON_PASS')
        for platform in ('linux', 'darwin'):
            with self.assertRaises(ValueError): REUSE['previous'](platform)

    def test_modern_windows_and_native_markers_are_retained(self):
        tree = ast.unparse(REUSE['adapted_tree']('mouse632-windows-release.py'))
        for required in ('mouse-windows-x64-modern', 'Verify same installed app on modern Windows',
                         'profileRetestedAfterward', 'closedProfileUnchanged', 'MOUSE_633_OWNER_FEEDBACK_PASS'):
            # The owner gate is injected by a retained wrapper, not necessarily
            # the original632 module; check its retained current reader too.
            current = ast.unparse(REUSE['adapted_tree']('mouse637-current.py'))
            self.assertIn(required, tree + current)
        self.assertIn('tools/mouse-windows-verify.py', tree)
        self.assertIn('mouse645-windows-release', tree)

    def test_display_binds_actual_published642_without_relaxing_geometry(self):
        from test_mouse637_windows_display_evidence import fixture
        files, report, receipt, encode = fixture()
        checks = report['checks']
        checks['versionUpgrade']['toVersion'] = '6.0.45'
        name = 'mouse-631-upgrade/mouse-windows-smoke-read.json'
        value = json.loads(files[name]); value['version'] = '6.0.45'
        checks['versionUpgrade']['newReportSha256'] = encode(name, value)
        receipt['version'] = '6.0.45'
        checks['displayPreparation']['reportSha256'] = encode('mouse-637-display.json', receipt)
        checks['updateFrom638'] = checks.pop('updateFrom636')
        baseline = 'mouse-637-baseline-performance/mouse-631-stress-geometry.json'
        current = 'mouse-631-stress-geometry.json'
        for name, version in ((baseline, '6.0.42'), (current, '6.0.45')):
            value = json.loads(files[name]); value['version'] = version; encode(name, value)
        gate = runpy.run_path(str(TOOLS / 'mouse645-windows-display-evidence.py'))
        result = gate['verify'](files.__getitem__, report)
        self.assertTrue(result['ok'])
        self.assertTrue(result['independentProcesses'])
        for name, mutate in (
                (baseline, lambda value: value.update(version='6.0.41')),
                (current, lambda value: value.update(version='6.0.42')),
                (baseline, lambda value: value['display']['bounds'].update(width=1024)),
                (current, lambda value: value['display']['workArea'].update(height=859)),
                (baseline, lambda value: value['display'].update(scaleFactor=1.25))):
            changed = dict(files); value = json.loads(changed[name]); mutate(value)
            changed[name] = json.dumps(value).encode()
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                gate['verify'](changed.__getitem__, report)

    def test_publication_requires_both_platform_pins_and_same_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            from test_mouse645_publication import unready_plan
            unready_plan(root)
            for platform in ('macos-arm64', 'windows-x64'):
                self.assertFalse(PLAN['publication_ready'](platform, root=root, load=lambda _: self.fail('unready loader invoked')))
            for platform, (folder, _module, _entry, trigger) in PLAN['PLATFORMS'].items():
                stage = root / 'staging/mouse' / folder
                pin = json.loads((ROOT / 'staging/mouse' / folder / 'pin.json').read_text())
                pin.update(ready=True, source='a' * 40, sourceMerge='b' * 40, sourcePR=230)
                pin['rtc'] = {'run': 1, 'attempt': 1, 'job': 1, 'artifact': 1, 'archiveSHA256': 'c' * 64}
                (stage / 'pin.json').write_text(json.dumps(pin)); (stage / 'PUBLISH_OWNER').write_text(trigger)
            calls = []
            def loader(file):
                calls.append(Path(file).name)
                return {'validate': lambda: None, 'pin': lambda: None}
            self.assertTrue(PLAN['publication_ready']('windows-x64', root=root, load=loader))
            self.assertEqual(calls, ['mouse645-release.py', 'mouse645-windows-release.py'])
            win = root / 'staging/mouse/6.0.45-windows-x64/pin.json'
            value = json.loads(win.read_text()); value['source'] = 'd' * 40; win.write_text(json.dumps(value))
            with self.assertRaises(ValueError): PLAN['publication_ready']('macos-arm64', root=root, load=loader)
            (root / 'staging/mouse/6.0.45-linux-x64').mkdir()
            with self.assertRaises(ValueError): PLAN['read_plan'](root)

    def test_performance_dispatch_retains_published642_and_fixed_budgets(self):
        windows = runpy.run_path(str(TOOLS / 'mouse645-windows-performance-evidence.py'))
        old = runpy.run_path(str(TOOLS / 'mouse642-performance-evidence.py'))
        self.assertEqual(windows['CRITERIA'], old['CRITERIA'])
        self.assertEqual(windows['SOURCES']['win32'], REUSE['PUBLISHED_SOURCE'])
        current = runpy.run_path(str(TOOLS / 'mouse645-performance-evidence.py'))
        calls = []
        loader = lambda file: {'verify': lambda read, owner: calls.append(Path(file).name) or 'windows'}
        with patch.object(current['runpy'], 'run_path', loader):
            self.assertEqual(current['verify'](lambda _name: b'', owner={'platform': 'win32'}), 'windows')
        self.assertEqual(calls, ['mouse645-windows-performance-evidence.py'])

    def test_windows_receipts_are_bound_to_exact_installed_binary(self):
        exe = r'C:\Owned Native Test\Mouse Browser.exe'; digest = 'a' * 64
        installation = {'ok': True, 'version': '6.0.45', 'platform': 'win32', 'arch': 'x64',
                        'checks': {'installation': {'exitCode': 0, 'executable': exe, 'executableSha256': digest}}}
        files = {'mouse-windows-verification.json': json.dumps(installation).encode(),
                 'mouse-645-acceptance.json': b'UI fixture', 'mouse-645-account-acceptance.json': b'Account fixture'}
        files.update({'mouse-643-polish-acceptance.json': b'Chrome fixture',
                      'mouse-644-sync-acceptance.json': b'Website theme fixture'})
        for name in ('mouse-645-processes.json', 'mouse-645-account-processes.json',
                     'mouse-643-polish-processes.json', 'mouse-644-sync-processes.json'):
            files[name] = json.dumps({'executable': exe, 'executableSha256': digest}).encode()
        wrapper = {'schema': 1, 'version': '6.0.45', 'status': 'PASS', 'platform': 'win32', 'arch': 'x64',
                   'physicalUserDeviceVerified': False, 'executable': exe, 'executableSha256': digest,
                   'installedVerificationSha256': sha(files['mouse-windows-verification.json']),
                   'identity645': {'file': 'mouse-645-acceptance.json', 'sha256': sha(files['mouse-645-acceptance.json'])},
                   'account645': {'file': 'mouse-645-account-acceptance.json', 'sha256': sha(files['mouse-645-account-acceptance.json'])}}
        for field, stem in [('polish643', 'mouse-643-polish'), ('sync644', 'mouse-644-sync')]:
            wrapper[field] = {**json.loads(files[stem + '-processes.json']),
                              'acceptanceSha256': sha(files[stem + '-acceptance.json'])}
        files['mouse-645-windows.json'] = json.dumps(wrapper).encode()
        NEW['windows_installation_binding'](files.__getitem__)
        for mutate in (lambda w: w.update(platform='darwin'), lambda w: w.update(executableSha256='b'*64),
                       lambda w: w.update(installedVerificationSha256='c'*64),
                       lambda w: w['account645'].update(sha256='d'*64)):
            bad=copy.deepcopy(wrapper); mutate(bad); files['mouse-645-windows.json']=json.dumps(bad).encode()
            with self.assertRaises(ValueError): NEW['windows_installation_binding'](files.__getitem__)
        files['mouse-645-windows.json']=json.dumps(wrapper).encode()
        files['mouse-645-account-processes.json']=json.dumps({'executable':exe,'executableSha256':'f'*64}).encode()
        with self.assertRaises(ValueError): NEW['windows_installation_binding'](files.__getitem__)

    def test_windows_rtc_requires_its_own_job_artifact_and_target(self):
        contract=RTC['contract']('win32')
        self.assertEqual(contract['jobName'], 'direct-transfer-windows')
        self.assertEqual(contract['artifactName'], 'mouse-flash-direct-transfer-windows-evidence')
        self.assertEqual((contract['platform'],contract['arch']), ('win32','x64'))
        from test_mouse645_publication import synthetic_rtc
        files=synthetic_rtc()
        with self.assertRaises(ValueError): RTC['verify'](files.__getitem__,'win32','x64')
        facts=json.loads(files['mouse-flash-rtc.json']);facts.update(platform='win32',architecture='x64')
        files['mouse-flash-rtc.json']=json.dumps(facts).encode()
        self.assertEqual(RTC['verify'](files.__getitem__,'win32','x64')['platform'],'win32')
        with self.assertRaises(ValueError): RTC['verify'](files.__getitem__,'darwin','arm64')

    @unittest.skipUnless(os.name == 'nt', 'native Windows handle and junction test')
    def test_windows_handles_roundtrip_and_reject_junction_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)/'owned';outside=Path(temporary)/'outside';root.mkdir();outside.mkdir()
            SOURCE['write_bytes'](root,'nested/proof.txt',b'first')
            SOURCE['write_bytes'](root,'nested/proof.txt',b'new')
            self.assertEqual(SOURCE['read_bytes'](root,'nested/proof.txt'),b'new')
            with self.assertRaises(ValueError): SOURCE['read_bytes'](root,'nested/proof.txt',limit=2)
            SOURCE['remove_file'](root,'nested/proof.txt');self.assertFalse((root/'nested/proof.txt').exists())
            subprocess.run(['cmd','/c','mklink','/J',str(root/'linked'),str(outside)],check=True,capture_output=True)
            try:
                with self.assertRaises(ValueError): SOURCE['write_bytes'](root,'linked/escape.txt',b'no')
                self.assertFalse((outside/'escape.txt').exists())
            finally:
                os.rmdir(root/'linked')


if __name__=='__main__':unittest.main()
