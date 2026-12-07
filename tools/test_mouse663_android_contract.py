"""Focused Android63 refusal fixtures. No signing, publication or device runs."""
import base64
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


P = load('android61_publisher_contract', 'mouse663-android-publish.py')
F = P.preflight_helper()
U = P.upgrade_helper()
E = P.source63_helper()
S = load('android61_site_contract', 'mouse663-android-site.py')


def record(raw=b'explicit synthetic fixture'):
    return {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def disabled_pin_value(snapshot):
    """Synthetic refusal input; committed pins may already be legitimately active."""
    value = copy.deepcopy(snapshot)
    value.update(template=True, enabled=False, readiness=False, source=None, run=None, attempt=None,
                 workflowSha256=None, debugApkSha256=None, signedPreflight=None,
                 artifacts={kind: None for kind in P.JOBS})
    return value


def pin_value():
    value = P.read_json(Path(__file__).with_name('mouse663-android-prepare-pin.json'))
    value.update(template=False, enabled=True, readiness=True, source='a'*40, run=123, attempt=2,
                 workflowSha256='b'*64, debugApkSha256='c'*64)
    for index, kind in enumerate(P.JOBS):
        files = P.UNSIGNED_FILES if kind == 'unsigned' else (P.NATIVE_REQUIRED_FILES | P.layout_helper().REQUIRED
            | {'desktop-flash/fixture.png'} if kind == 'native' else {'mouse61-flash-layout.json', 'mouse61-flash-layout.log'})
        value['artifacts'][kind] = {'id': 101 + index, 'job': 501 if kind != 'native' else 502,
            'size': 5000, 'sha256': str(index+1)*64, 'files': {name: record() for name in files}}
    return value


def anchor_value(pin):
    files = {'input/' + kind + '/' + name: value for kind, artifact in pin['artifacts'].items()
             for name, value in artifact['files'].items() if 'input/' + kind + '/' + name != F.OMITTED_UNSIGNED}
    files.update({name: record() for name in F.ROOT_FILES | {'signed-preflight.json', 'signed/apk.json',
        'signed/receipt.json', 'signed/upgrade62/receipt.json', 'release/' + P.APK}})
    return {'schema': F.ANCHOR_SCHEMA, 'publisher':'d'*40, 'workflowSha256':'e'*64, 'run':201,
            'attempt':1, 'job':601, 'artifact':{'id':301, 'name':'mouse-home63-signed-preflight-1',
            'size':10000, 'sha256':'f'*64, 'files':files}}


class AndroidOnlyPins(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def configure(self, value, publication=False):
        file = self.root/'pin.json'; P.write_json(file,value)
        return P.configure(file, publication=publication)

    def test_both_disabled_templates_refuse_before_any_external_io(self):
        with patch.object(P, 'api', side_effect=AssertionError('Unexpected network')):
            for file in ('mouse663-android-prepare-pin.json','mouse663-android-pin.json'):
                value=disabled_pin_value(P.read_json(Path(__file__).with_name(file)))
                self.assertEqual((value['template'],value['enabled'],value['readiness']), (True,False,False))
                self.assertTrue(all(value[key] is None for key in ('source','run','attempt','workflowSha256','debugApkSha256','signedPreflight')))
                self.assertEqual(value['artifacts'], {kind: None for kind in P.JOBS})
                with self.subTest(file=file), self.assertRaises(ValueError): self.configure(value)

    def test_disabled_fixture_is_independent_of_committed_activation(self):
        names = ('mouse663-android-prepare-pin.json', 'mouse663-android-pin.json')
        committed = {name: P.read_json(Path(__file__).with_name(name)) for name in names}
        disabled = copy.deepcopy(committed[names[0]])
        disabled.update(template=True, enabled=False, readiness=False, source=None, run=None, attempt=None,
                        workflowSha256=None, debugApkSha256=None, signedPreflight=None,
                        artifacts={kind: None for kind in P.JOBS})
        prepared = pin_value()
        final = copy.deepcopy(prepared); final['signedPreflight'] = anchor_value(prepared)
        read_json = P.read_json
        for phase, snapshots in (
                ('disabled', dict.fromkeys(names, disabled)),
                ('prepare-active', {names[0]: prepared, names[1]: disabled}),
                ('final-active', {names[0]: prepared, names[1]: final})):
            before = copy.deepcopy(snapshots)
            def read_snapshot(path):
                name = Path(path).name
                return copy.deepcopy(snapshots[name]) if name in snapshots else read_json(path)
            with self.subTest(phase=phase), patch.object(P, 'read_json', side_effect=read_snapshot), \
                    patch.object(P, 'api', side_effect=AssertionError('Unexpected network')), \
                    patch.object(P, 'public_get', side_effect=AssertionError('Unexpected download')), \
                    patch.object(P, 'run', side_effect=AssertionError('Unexpected external command')):
                self.assertEqual(pin_value(), prepared)
                self.test_both_disabled_templates_refuse_before_any_external_io()
            self.assertEqual(snapshots, before)
        self.assertEqual({name: P.read_json(Path(__file__).with_name(name)) for name in names}, committed)

    def test_exact_android_only_source_accepts_without_a_mac_anchor(self):
        value=pin_value()
        self.assertEqual(self.configure(value),value)
        final=copy.deepcopy(value);final['signedPreflight']=anchor_value(value)
        self.assertEqual(self.configure(final,True),final)
        self.assertEqual(P.source_pin(value),P.source_pin(final))

    def test_foreign_scope_and_old_mac_dependency_are_closed_out(self):
        for change in ({'scope':'desktop'},{'scope':'android'},{'schema':'mouse-home-android-pin/v1'}, {'macosPublished':None}):
            value=pin_value();value.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):self.configure(value)

    def test_signed_anchor_cannot_be_reused_for_signing_or_omitted_for_publication(self):
        value=pin_value()
        with self.assertRaises(ValueError):self.configure(value,True)
        value['signedPreflight']=anchor_value(value)
        with self.assertRaises(ValueError):self.configure(value)

    def test_unknown_source_partial_maps_and_forged_success_are_rejected(self):
        edits=(lambda v:v.update(source=None),lambda v:v.update(attempt=True),lambda v:v.update(physicalPhoneVerified=True),
               lambda v:v['artifacts'].pop('flashLayout'),lambda v:v['artifacts']['native']['files'].pop('home62-boundaries.json'),
               lambda v:v['artifacts']['flashLayout'].update(job=999),lambda v:v['artifacts']['flashLayout'].update(id=101))
        for edit in edits:
            value=pin_value();edit(value)
            with self.subTest(edit=edit),self.assertRaises(ValueError):self.configure(value)

    def test_real_previous662_apk_feed_and_existing_signer_are_immutable(self):
        value=pin_value()
        self.assertEqual(U.BASELINE['versionCode'],662)
        self.assertEqual(U.BASELINE['version'],'6.0.62')
        self.assertEqual(U.BASELINE['size'],272947606)
        self.assertEqual(U.BASELINE['sha256'],'2e068bbe0835602e5c795eab071195880c708a0c46932edd374cba1f52b8669c')
        self.assertEqual(value['existingFeed']['gitBlobSha'],'f4cea15a0d6e319dbf5c4d39c9b9bee4a0f7d98c')
        for edit in (lambda v:v['upgradeBaseline'].update(versionCode=659),lambda v:v['upgradeBaseline'].update(sha256='0'*64),
                     lambda v:v['existingFeed'].update(versionCode=659),lambda v:v['existingFeed'].update(signerSha256='0'*64)):
            changed=copy.deepcopy(value);edit(changed)
            with self.subTest(edit=edit),self.assertRaises(ValueError):self.configure(changed)

    def test_all_three_source_artifact_transports_are_sealed_except_exact_unsigned_apk(self):
        value=pin_value();anchor=anchor_value(value)
        F.validate_anchor(anchor)
        F.validate_source_transport(value,anchor['artifact']['files'])
        self.assertNotIn(F.OMITTED_UNSIGNED,anchor['artifact']['files'])
        for path in ('input/flashLayout/mouse61-flash-layout.json','input/native/home62-boundaries.json'):
            altered=copy.deepcopy(anchor['artifact']['files']);altered.pop(path)
            with self.subTest(path=path),self.assertRaises(ValueError):F.validate_source_transport(value,altered)
        changed=copy.deepcopy(anchor);changed['artifact']['files'][F.OMITTED_UNSIGNED]=record()
        with self.assertRaises(ValueError):F.validate_anchor(changed)

    def test_preflight_anchor_requires663_candidate_and662_upgrade_evidence(self):
        value=pin_value();anchor=anchor_value(value)
        for change in (lambda a:a.update(schema='mouse-home60-signed-preflight-anchor/v2'),
                       lambda a:a['artifact'].update(name='mouse-home60-signed-preflight-1'),
                       lambda a:a['artifact']['files'].pop('signed/upgrade62/receipt.json'),
                       lambda a:a['artifact']['files'].pop('release/'+P.APK)):
            altered=copy.deepcopy(anchor);change(altered)
            with self.subTest(change=change),self.assertRaises(ValueError):F.validate_anchor(altered)

    def test_previous_feed_bytes_are_verified_not_only_version_labels(self):
        pin=pin_value();previous=pin['existingFeed']
        raw=(Path(__file__).parent/'testfixtures/home63/previous-feed.json').read_bytes()
        metadata={'path':P.FEED,'sha':previous['gitBlobSha'],'size':len(raw),'type':'file','encoding':'base64','content':base64.b64encode(raw).decode()}
        leaves={P.FEED:('100644','blob',previous['gitBlobSha'])}
        with patch.object(P,'api',return_value=metadata):self.assertEqual(P.require_existing_feed(pin,'a'*40,leaves)['versionCode'],662)
        metadata['content']=base64.b64encode(raw.replace(b'6.0.62',b'6.0.59')).decode()
        with patch.object(P,'api',return_value=metadata),self.assertRaises(ValueError):P.require_existing_feed(pin,'a'*40,leaves)


class SourceProvenance(unittest.TestCase):
    def records(self,pin):
        repository={'full_name':P.SOURCE_REPO,'id':71}
        run={'id':pin['run'],'run_attempt':pin['attempt'],'head_sha':pin['source'],'repository':repository,
             'head_repository':repository,'path':P.SOURCE_WORKFLOW,'head_branch':P.SOURCE_BRANCH,
             'event':'push','status':'completed','conclusion':'success'}
        jobs={};artifacts={}
        for kind,item in pin['artifacts'].items():
            name,runner=P.JOBS[kind]
            jobs[item['job']]={'id':item['job'],'run_id':pin['run'],'run_attempt':pin['attempt'],'head_sha':pin['source'],
                'name':name,'labels':[runner],'status':'completed','conclusion':'success','started_at':'2026-12-05T01:00:00Z','completed_at':'2026-12-05T02:00:00Z'}
            name={'unsigned':'mouse-home63-unsigned','native':'mouse-home63-native-2','flashLayout':'mouse-home63-flash-layout-2'}[kind]
            artifacts[item['id']]={'id':item['id'],'name':name,'expired':False,'size_in_bytes':item['size'],'digest':'sha256:'+item['sha256'],
                'workflow_run':{'id':pin['run'],'head_sha':pin['source'],'repository_id':71,'head_repository_id':71},
                'created_at':'2026-12-05T01:10:00Z','updated_at':'2026-12-05T01:11:00Z'}
        def api(endpoint,*args,**kwargs):
            if '/runs/' in endpoint:return run
            if '/jobs/' in endpoint:return jobs[int(endpoint.rsplit('/',1)[1])]
            if '/artifacts/' in endpoint:return artifacts[int(endpoint.rsplit('/',1)[1])]
            raise AssertionError('Unexpected API '+endpoint)
        return run,jobs,artifacts,api

    def test_same_attempt_whole_source_and_renderer_owner_required(self):
        pin=pin_value();run,jobs,artifacts,api=self.records(pin)
        with patch.object(P,'api',side_effect=api),patch.object(P,'public_get',return_value=({'sha256':pin['workflowSha256']},b'')):
            self.assertEqual(set(P.provenance(pin)['artifacts']),set(P.JOBS))
            jobs[502]['run_attempt']=1
            with self.assertRaises(ValueError):P.provenance(pin)
            jobs[502]['run_attempt']=2;run['conclusion']='failure'
            with self.assertRaises(ValueError):P.provenance(pin)

    def test_renderer_artifact_from_another_source_or_early_attempt_is_rejected(self):
        pin=pin_value();run,jobs,artifacts,api=self.records(pin)
        with patch.object(P,'api',side_effect=api),patch.object(P,'public_get',return_value=({'sha256':pin['workflowSha256']},b'')):
            artifacts[103]['workflow_run']['head_sha']='f'*40
            with self.assertRaises(ValueError):P.provenance(pin)
            artifacts[103]['workflow_run']['head_sha']=pin['source'];artifacts[103]['created_at']='2026-12-05T00:59:00Z'
            with self.assertRaises(ValueError):P.provenance(pin)


class ArchiveAndCertificate(unittest.TestCase):
    def test_complete_zip_bytes_member_map_and_crc_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);archive=folder/'artifact.zip';payload=b'explicit synthetic archive member'
            with zipfile.ZipFile(archive,'w',zipfile.ZIP_STORED) as bundle:bundle.writestr('proof.json',payload)
            item={**record(archive.read_bytes()),'files':{'proof.json':record(payload)}}
            P.extract_artifact(archive,item,folder/'correct')
            self.assertEqual((folder/'correct/proof.json').read_bytes(),payload)
            changed=copy.deepcopy(item);changed['files']['proof.json']['sha256']='0'*64
            with self.assertRaises(ValueError):P.extract_artifact(archive,changed,folder/'changed')
            raw=bytearray(archive.read_bytes());offset=raw.index(payload);raw[offset]^=1;archive.write_bytes(raw)
            item.update(record(raw))
            with self.assertRaises(zipfile.BadZipFile):P.extract_artifact(archive,item,folder/'corrupt')

    def test_original_production_certificate_and_v2_are_mandatory(self):
        good='Verified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate SHA-256 digest: '+P.SIGNER+'\n'
        with patch.object(P,'run',return_value=SimpleNamespace(stdout=good.encode())):P.signature_report('unused-signer','synthetic.apk')
        for bad in (good.replace(P.SIGNER,'0'*64),good.replace('): true','): false'),good+'Signer #2 certificate SHA-256 digest: '+P.SIGNER+'\n'):
            with self.subTest(bad=bad),patch.object(P,'run',return_value=SimpleNamespace(stdout=bad.encode())),self.assertRaises(ValueError):
                P.signature_report('unused-signer','synthetic.apk')

    def test663_release_manifest_cannot_be_a_downgrade_or_debug_package(self):
        good="package: name='black.mouse.home' versionCode='663' versionName='6.0.63'\nsdkVersion:'26'\ntargetSdkVersion:'35'\nlaunchable-activity: name='black.mouse.home.MainActivity'\napplication-label:'Mouse'\n"
        P.badging(good)
        for bad in (good.replace("'663'","'662'"),good.replace("'6.0.63'","'6.0.62'"),good.replace("name='black.mouse.home'","name='black.mouse.home.debug'"),good+'application-debuggable\n'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):P.badging(bad)


class SignedHierarchy(unittest.TestCase):
    """Synthetic adb readbacks; these do not establish native APK acceptance."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = 100.0
        for change in (patch.object(P, 'upgrade_helper', return_value=U),
                       patch.object(P.time, 'monotonic', side_effect=lambda: self.now),
                       patch.object(P.time, 'sleep', side_effect=self.advance)):
            change.start(); self.addCleanup(change.stop)

    def advance(self, seconds):
        self.now += seconds

    def test_source12_null_root_retries_only_fresh_reads_then_accepts_actual_xml(self):
        xml = '<hierarchy><node resource-id="home_settings" package="black.mouse.home" /></hierarchy>'
        files = {'/sdcard/mouse-home61.xml': '<hierarchy><node resource-id="stale" /></hierarchy>'}
        removed, dumped = [], []

        def command(args, timeout, allow_failure):
            self.assertTrue(allow_failure)
            self.assertLessEqual(timeout, 135 - self.now)
            remote = args[-1]
            if args[:4] == ['adb', 'shell', 'rm', '-f']:
                removed.append(remote); files.pop(remote, None)
                return SimpleNamespace(returncode=0, stdout=b'')
            if args[:4] == ['adb', 'shell', 'uiautomator', 'dump']:
                self.assertIn(remote, removed); dumped.append(remote)
                if len(dumped) == 1:
                    return SimpleNamespace(returncode=0, stdout=b'ERROR: null root node returned by UiTestAutomationBridge.\n')
                files[remote] = xml
                return SimpleNamespace(returncode=0, stdout=('UI hierchary dumped to: ' + remote).encode())
            self.assertEqual(args[:3], ['adb', 'shell', 'cat'])
            if remote not in files:
                return SimpleNamespace(returncode=1, stdout=('cat: ' + remote + ': No such file or directory\n').encode())
            return SimpleNamespace(returncode=0, stdout=files[remote].encode())

        with patch.object(P, 'run', side_effect=command):
            hierarchy = P.signed_hierarchy_reader(self.root)
            self.assertEqual(hierarchy(135), xml)
            self.assertEqual(hierarchy(135), xml)
        self.assertEqual(len(dumped), 3)
        self.assertEqual(len(set(dumped)), 3)
        self.assertEqual(removed, dumped)
        first = P.read_json(self.root / 'ui-hierarchy-1.json')
        self.assertTrue(first[0]['retried']); self.assertTrue(first[1]['accepted'])
        self.assertTrue(P.read_json(self.root / 'ui-hierarchy-2.json')[0]['accepted'])

    def test_stale_xml_after_failed_dump_and_unknown_dump_errors_are_refused(self):
        for output in ('ERROR: null root node returned by UiTestAutomationBridge.', 'ERROR: unrecognized observer failure'):
            calls = []

            def command(args, **kwargs):
                calls.append(args)
                if args[:4] == ['adb', 'shell', 'rm', '-f']:
                    return SimpleNamespace(returncode=0, stdout=b'')
                if args[:4] == ['adb', 'shell', 'uiautomator', 'dump']:
                    return SimpleNamespace(returncode=0, stdout=output.encode())
                self.assertEqual(args[:3], ['adb', 'shell', 'cat'])
                return SimpleNamespace(returncode=0, stdout=b'<hierarchy><node resource-id="stale" /></hierarchy>')

            with self.subTest(output=output), patch.object(P, 'run', side_effect=command), self.assertRaises(ValueError):
                P.signed_hierarchy_reader(self.root)(135)
            records = P.read_json(self.root / 'ui-hierarchy-1.json')
            self.assertFalse(any(row.get('accepted') for row in records))
            self.assertEqual(sum(args[2:4] == ['uiautomator', 'dump'] for args in calls), 1)

    def test_all_retries_share_original_deadline_and_cap_each_command_to_remaining_time(self):
        calls, dump_count = [], 0

        def command(args, timeout, allow_failure):
            nonlocal dump_count
            self.assertTrue(allow_failure)
            self.assertLessEqual(timeout, 135 - self.now)
            calls.append((args, timeout))
            if args[:4] == ['adb', 'shell', 'rm', '-f']:
                self.advance(1)
                return SimpleNamespace(returncode=0, stdout=b'')
            if args[:4] == ['adb', 'shell', 'uiautomator', 'dump']:
                dump_count += 1
                self.advance(30 if dump_count == 1 else timeout)
                return SimpleNamespace(returncode=0, stdout=b'ERROR: null root node returned by UiTestAutomationBridge.\n')
            self.assertEqual(args[:3], ['adb', 'shell', 'cat'])
            self.advance(1)
            return SimpleNamespace(returncode=1, stdout=('cat: ' + args[-1] + ': No such file or directory').encode())

        with patch.object(P, 'run', side_effect=command), self.assertRaisesRegex(ValueError, 'deadline exceeded'):
            P.signed_hierarchy_reader(self.root)(135)
        self.assertEqual(self.now, 135)
        self.assertEqual(dump_count, 2)
        self.assertEqual(calls[-1][1], 1.75)
        self.assertEqual(sum(args[2] == 'cat' for args, _ in calls), 1)


class BaselineAvatarBudget(unittest.TestCase):
    """Synthetic monotonic clock and UI records; no device or native acceptance."""
    OFFER = ('<hierarchy>'
             '<node package="black.mouse.home" resource-id="avatar_picker" enabled="true" bounds="[42,434][1038,2242]" />'
             '<node package="black.mouse.home" resource-id="avatar_skip" enabled="true" bounds="[42,2095][457,2221]" />'
             '<node package="black.mouse.home" resource-id="avatar_choose" enabled="false" bounds="[478,2095][1038,2221]" />'
             '<node package="black.mouse.home" resource-id="avatar_mouse-fixture" checkable="true" checked="false" />'
             '</hierarchy>')
    HOME = ('<hierarchy><node package="black.mouse.home" resource-id="home_address" '
            'enabled="true" bounds="[305,2127][1006,2253]" /></hierarchy>')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def transition(self, start=100.0, global_budget=180.0, home_at=9.0, capture_at=11.0):
        self.now = start
        self.actions, self.deadlines = [], []
        end = min(start + global_budget, start + 60)

        def hierarchy(name, image=False, end=None):
            self.deadlines.append(end)
            if name == 'current-window':
                self.now = start + (home_at if self.actions else 1.0)
                raw = self.HOME if self.actions else self.OFFER
            elif name == 'old-avatar-offer':
                self.now = start + 6.25
                raw = self.OFFER
            else:
                self.assertEqual(name, 'old-onboarded-home')
                self.now = start + capture_at
                raw = self.HOME
            (self.root / (name + '.xml')).write_text(raw)
            if image:
                (self.root / (name + '.png')).write_bytes(b'explicit synthetic screenshot bytes')
            return U.ET.fromstring(raw)

        def command(*args, timeout, allow_failure):
            self.assertEqual(args, ('shell', 'input', 'tap', '249', '2158'))
            self.assertTrue(allow_failure)
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, min(45, end - self.now))
            self.actions.append(args)
            self.assertEqual(len(self.actions), 1, 'Skip must never be replayed')
            self.now += .025
            return SimpleNamespace(returncode=0, stdout=b'')

        with patch.object(U.time, 'monotonic', side_effect=lambda: self.now), \
                patch.object(U.time, 'sleep', side_effect=AssertionError('Unexpected extra polling')):
            result = U.skip_baseline_avatar_offer(hierarchy, command, self.root, start + global_budget)
        self.assertTrue(U.upgrade_home_visible(result))
        self.assertTrue(self.deadlines and all(value == end for value in self.deadlines))
        self.assertEqual(len(self.actions), 1)
        return U.verify_baseline_avatar_transition(self.root, P.read_json)

    def test_float_round_trip_over_sixty_does_not_reject_timely_native_transition(self):
        # Crossing a binary precision boundary reproduces Preparation1's recorded excess.
        start = 1000.0000000000003
        self.assertGreater((start + 60) - start, 60)
        action = self.transition(start=start)
        self.assertEqual(action['budgetSeconds'], 60.0)
        self.assertLess(action['homeVisibleSeconds'], 60)
        self.assertEqual(self.deadlines, [start + 60] * 4)

    def test_shorter_global_deadline_keeps_its_actual_budget(self):
        action = self.transition(global_budget=20.0)
        self.assertEqual(action['budgetSeconds'], 20.0)
        self.assertEqual(action['homeVisibleSeconds'], 11.0)
        self.assertEqual(self.deadlines, [120.0] * 4)

    def test_home_observed_after_deadline_is_still_rejected_without_another_skip(self):
        with self.assertRaisesRegex(ValueError, 'deadline exceeded after Skip'):
            self.transition(home_at=60.25)
        self.assertEqual(len(self.actions), 1)
        self.assertNotIn('homeVisibleSeconds', P.read_json(self.root / 'baseline-avatar-skip.json'))

    def test_home_capture_at_deadline_is_still_rejected(self):
        with self.assertRaisesRegex(ValueError, 'capture deadline exceeded'):
            self.transition(capture_at=60.0)
        self.assertEqual(len(self.actions), 1)
        self.assertNotIn('homeVisibleSeconds', P.read_json(self.root / 'baseline-avatar-skip.json'))

    def test_original_reader_still_rejects_a_recorded_budget_above_sixty(self):
        action = self.transition()
        action['budgetSeconds'] = 60.000000000000114
        P.write_json(self.root / 'baseline-avatar-skip.json', action)
        with self.assertRaisesRegex(ValueError, 'original 60-second deadline'):
            U.verify_baseline_avatar_transition(self.root, P.read_json)


class FixtureUrlInput(unittest.TestCase):
    """Synthetic native input/readbacks, never a substitute for the signed AVD run."""
    URL = 'http://127.0.0.1:36875/a/0123456789abcdef0123456789abcdef'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = 0

    def run_case(self, fault=None, global_budget=180.0):
        self.case += 1
        self.folder = self.root / str(self.case); self.folder.mkdir()
        state = self.state = SimpleNamespace(now=100.0, end=min(160.0, 100.0 + global_budget),
            value='previous address', focused=False, selected=False, actions=[], chunks=[],
            names=[], deadlines=[], full_samples=0, focus_taps=0, go_taps=0)

        def hierarchy(name, image=False, end=None):
            self.assertFalse(image)
            self.assertEqual(end, state.end)
            self.assertNotIn(name, state.names)
            state.names.append(name); state.deadlines.append(end)
            state.now += 2.0
            if state.value == self.URL:
                state.full_samples += 1
                if fault == 'full-text-drifts' and state.full_samples == 2:
                    state.value = self.URL[:-1]
            tree = U.ET.Element('hierarchy')
            editor = U.ET.SubElement(tree, 'node', {'resource-id': 'home_address', 'package': U.PACKAGE,
                'class': 'android.widget.EditText', 'enabled': 'true', 'clickable': 'true',
                'focused': str(state.focused).lower(), 'bounds': '[74,1352][775,1478]', 'text': state.value})
            bar = U.ET.SubElement(tree, 'node', {'resource-id': 'home_address_bar', 'package': U.PACKAGE,
                'enabled': 'true', 'bounds': '[0,1331][1080,1499]'})
            go = U.ET.SubElement(tree, 'node', {'resource-id': 'home_reload', 'package': U.PACKAGE,
                'enabled': 'true', 'clickable': 'true', 'bounds': '[775,1352][901,1478]'})
            if fault == 'foreign-editor':
                editor.set('package', 'foreign.app'); editor.set('resource-id', 'foreign.app:id/home_address')
            if fault == 'ambiguous-editor':
                tree.append(copy.deepcopy(editor))
            if state.value == self.URL:
                if fault == 'foreign-go':
                    go.set('package', 'foreign.app')
                if fault == 'ambiguous-go':
                    tree.append(copy.deepcopy(go))
                if fault == 'go-outside-bar':
                    go.set('bounds', '[775,1500][901,1626]')
                if fault == 'moving-go' and state.full_samples == 2:
                    bar.set('bounds', '[0,1379][1080,1547]')
                    go.set('bounds', '[775,1400][901,1526]')
            (self.folder / (name + '.xml')).write_bytes(U.ET.tostring(tree))
            return tree

        def command(*args, timeout, allow_failure):
            self.assertTrue(allow_failure)
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, min(45, state.end - state.now))
            self.assertEqual(args[:2], ('shell', 'input'))
            state.actions.append(args)
            state.now += .02
            if args[2] == 'tap':
                if state.focus_taps == 0:
                    state.focus_taps += 1
                    state.focused = fault != 'no-focus'
                else:
                    state.go_taps += 1
                    self.assertEqual(state.value, self.URL)
                    self.assertTrue(state.focused)
                    self.assertEqual(args[3:], ('838', '1415'))
                    if fault == 'late-go':
                        state.now = state.end
                    if fault == 'failed-go':
                        return SimpleNamespace(returncode=1, stdout=b'explicit synthetic tap failure')
            elif args[2] == 'keycombination':
                self.assertEqual(args[3:], ('113', '29'))
                self.assertTrue(state.focused)
                state.selected = True
            else:
                self.assertEqual(args[2], 'text')
                self.assertTrue(state.focused)
                chunk = args[3]
                self.assertTrue(chunk.isascii() and 0 < len(chunk) <= 4)
                state.chunks.append(chunk)
                state.value = chunk if state.selected else state.value + chunk
                state.selected = False
                if len(state.chunks) == 2 and fault in ('truncated-prefix', 'mismatching-prefix'):
                    state.value = state.value[:-1] + ('!' if fault == 'mismatching-prefix' else '')
                if len(state.chunks) == 11 and fault == 'actual-41-of44':
                    state.value = state.value[:41]
                if fault == 'lost-focus':
                    state.focused = False
                if fault == 'late-input':
                    state.now = state.end
            return SimpleNamespace(returncode=0, stdout=b'')

        def sleep(seconds):
            self.assertGreater(seconds, 0)
            self.assertLessEqual(seconds, state.end - state.now)
            state.now += seconds

        with patch.object(U.time, 'monotonic', side_effect=lambda: state.now), \
                patch.object(U.time, 'sleep', side_effect=sleep):
            U.submit_fixture_url(hierarchy, command, self.folder, 100.0 + global_budget, self.URL, 'a')
        return self.ledger()

    def ledger(self):
        return P.read_json(self.folder / 'seed-input-a.json')

    def test_exact_chunks_acknowledged_before_one_go_with_two_stable_readbacks(self):
        proof = self.run_case()
        self.assertEqual(self.state.chunks, [self.URL[i:i + 4] for i in range(0, len(self.URL), 4)])
        self.assertEqual((self.state.focus_taps, self.state.go_taps), (1, 1))
        self.assertEqual(sum(a[2] == 'keycombination' for a in self.state.actions), 1)
        prefixes = [row for row in proof['observations'] if row['phase'] == 'prefix']
        self.assertEqual([row['editorText'] for row in prefixes],
                         [self.URL[:i] for i in range(4, len(self.URL), 4)] + [self.URL])
        stable = [row for row in proof['observations'] if row['phase'] == 'go-ready']
        self.assertEqual([row['consecutiveStableSamples'] for row in stable], [1, 2])
        self.assertNotEqual(stable[0]['xml'], stable[1]['xml'])
        self.assertTrue(proof['submitted'] and proof['goAttempted'])
        for row in proof['observations']:
            self.assertEqual(P.digest(self.folder / row['xml']), row['xmlSha256'])

    def test_truncated_or_mismatching_prefix_blocks_remaining_chunks_and_go(self):
        for fault, count in (('truncated-prefix', 2), ('mismatching-prefix', 2), ('actual-41-of44', 11)):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'input deadline exceeded'):
                self.run_case(fault)
            self.assertEqual(self.state.chunks, [self.URL[i:i + 4] for i in range(0, count * 4, 4)])
            self.assertEqual(self.state.go_taps, 0)
            self.assertFalse(self.ledger()['goAttempted'])
            if fault == 'actual-41-of44':
                self.assertEqual(len(self.URL), 57)
                pending = [row for row in self.ledger()['observations'] if row['expectedPrefixLength'] == 44]
                self.assertTrue(pending)
                self.assertTrue(all(row['editorText'] == self.URL[:41] for row in pending))

    def test_focus_is_required_before_input_and_after_each_chunk(self):
        for fault, expected_chunks in (('no-focus', 0), ('lost-focus', 1)):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'input deadline exceeded'):
                self.run_case(fault)
            self.assertEqual(len(self.state.chunks), expected_chunks)
            self.assertEqual(self.state.go_taps, 0)
            self.assertFalse(self.ledger()['submitted'])

    def test_foreign_or_ambiguous_controls_cannot_own_the_actions(self):
        for fault in ('foreign-editor', 'ambiguous-editor', 'foreign-go', 'ambiguous-go'):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'Foreign|Ambiguous'):
                self.run_case(fault)
            self.assertEqual(self.state.go_taps, 0)
            if fault.endswith('editor'):
                self.assertEqual(self.state.actions, [])

    def test_full_url_and_contained_stable_go_are_required(self):
        for fault in ('full-text-drifts', 'go-outside-bar'):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'input deadline exceeded'):
                self.run_case(fault)
            self.assertEqual(self.state.go_taps, 0)
        proof = self.run_case('moving-go')
        stable = [row for row in proof['observations'] if row['phase'] == 'go-ready']
        self.assertEqual([row['consecutiveStableSamples'] for row in stable], [1, 1, 2])
        self.assertEqual(self.state.go_taps, 1)

    def test_one_shared_deadline_refuses_late_input_without_replaying_a_chunk(self):
        for fault, budget in (('late-input', 180.0), (None, 12.0)):
            with self.subTest(fault=fault, budget=budget), self.assertRaisesRegex(ValueError, 'input deadline exceeded'):
                self.run_case(fault, global_budget=budget)
            self.assertEqual(self.state.go_taps, 0)
            self.assertEqual(self.state.chunks, [self.URL[i:i + 4] for i in range(0, len(self.state.chunks) * 4, 4)])
            self.assertTrue(all(value == min(160.0, 100.0 + budget) for value in self.state.deadlines))
            self.assertEqual(self.ledger()['budgetSeconds'], min(60.0, budget))

    def test_failed_or_late_go_is_never_repeated(self):
        for fault, message in (('failed-go', 'input action failed: go'), ('late-go', 'input deadline exceeded')):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, message):
                self.run_case(fault)
            self.assertEqual(self.state.go_taps, 1)
            proof = self.ledger()
            self.assertTrue(proof['goAttempted'])
            self.assertFalse(proof['submitted'])
            self.assertEqual(sum(row['kind'] == 'go' for row in proof['actions']), 1)


class RendererProof(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.apk=self.root/'synthetic.apk';css=b'/* synthetic unit stylesheet; not a product APK */'
        with zipfile.ZipFile(self.apk,'w') as bundle:bundle.writestr('assets/flash/mobile.css',css)
        self.value={'schema':'mouse61-flash-layout/v1','browser':'Chromium synthetic test identity','mobileSHA256':hashlib.sha256(css).hexdigest(),
            'androidWebViewExecuted':False,'physicalPhoneVerified':False,
            'baselineReproduced':{'width':320,'height':640,'fontScale':1,'theme':'light','passed':False,'issues':['mode-overlaps-id:send','transfer-word-split:0']},'cases':[]}
        for theme in ('light','dark'):
            for width,height,scale in ((320,640,1),(360,640,1.5),(412,640,2),(360,360,2)):
                self.value['cases'].append({'theme':theme,'width':width,'height':height,'fontScale':scale,'viewport':width,'passed':True,'issues':[],
                    'rows':[{'entryWidth':280,'rowWidth':300,'wordLines':1,'actions':2}for _ in range(3)],
                    'modes':[{'mode':mode,'inputTop':100,'inputWidth':250,'navBottom':60,'overlap':False}for mode in ('send','receive')]})
        (self.root/'mouse61-flash-layout.log').write_text('# tests 9\n# pass 9\n# fail 0\n')

    def verify(self,value):
        P.write_json(self.root/'mouse61-flash-layout.json',value)
        return E.verify_flash_layout(self.root,self.apk,P.read_json)

    def test_full_eight_case_scope_and_exact_packaged_stylesheet(self):
        self.assertEqual(self.verify(self.value)['cases'],8)

    def test_failing_renderer_geometry_cannot_be_replaced_with_pass_flags(self):
        edits=(lambda v:v['cases'].pop(),lambda v:v['cases'][0]['rows'][0].update(wordLines=3),
               lambda v:v['cases'][0]['rows'][0].update(entryWidth=40),lambda v:v['cases'][0]['modes'][1].update(overlap=True),
               lambda v:v['cases'][0].update(issues=['mode-overlaps-id:send']),lambda v:v.update(androidWebViewExecuted=True))
        for edit in edits:
            value=copy.deepcopy(self.value);edit(value)
            with self.subTest(edit=edit),self.assertRaises(ValueError):self.verify(value)

    def test_wrong_packaged_css_or_absent_original_regression_is_rejected(self):
        for edit in (lambda v:v.update(mobileSHA256='0'*64),lambda v:v['baselineReproduced'].update(passed=True),
                     lambda v:v['baselineReproduced'].update(issues=['transfer-word-split:0'])):
            value=copy.deepcopy(self.value);edit(value)
            with self.subTest(edit=edit),self.assertRaises(ValueError):self.verify(value)

    def test_nonzero_or_incomplete_actual_test_result_is_rejected(self):
        for log in ('# tests 9\n# pass 8\n# fail 1\n','# tests 8\n# pass 8\n# fail 0\n', '# tests 9\n# pass 9\n# fail 0\nnot ok 4 - regression\n'):
            (self.root/'mouse61-flash-layout.log').write_text(log)
            with self.subTest(log=log),self.assertRaises(ValueError):self.verify(self.value)

    def test_pass_flags_cannot_contradict_measured_navigation_and_input_geometry(self):
        value=copy.deepcopy(self.value)
        value['cases'][0]['modes'][0].update(inputTop=100,navBottom=200,overlap=False)
        with self.assertRaisesRegex(ValueError,'navigation cannot cover'):self.verify(value)
        value['cases'][0]['modes'][0].update(navBottom=100.5)
        self.assertEqual(self.verify(value)['cases'],8)
        value['cases'][0]['modes'][0].update(navBottom=100.5001)
        with self.assertRaisesRegex(ValueError,'navigation cannot cover'):self.verify(value)

    def test_boolean_and_nonfinite_scale_or_dimension_values_cannot_match_expected_cases(self):
        for container in ('case','baseline'):
            for key,bad in (('fontScale',True),('fontScale',float('nan')),('fontScale',float('inf')),
                            ('width',True),('height',True),('width',320.0),('height',640.0)):
                value=copy.deepcopy(self.value)
                target=value['cases'][0] if container=='case' else value['baselineReproduced']
                target[key]=bad
                with self.subTest(container=container,key=key,bad=bad),self.assertRaises(ValueError):self.verify(value)
        value=copy.deepcopy(self.value);value['cases'][0]['viewport']=True
        with self.assertRaises(ValueError):self.verify(value)


if __name__ == '__main__':
    unittest.main()
