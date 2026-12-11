"""Synthetic refusal tests: none of these fixtures claim installed acceptance."""
import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

spec = importlib.util.spec_from_file_location('windows65_publisher_tests', Path(__file__).with_name('mouse665-windows-publish.py'))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def file_pin(value='a', size=10):
    return {'size': size, 'sha256': value * 64}


def archive_pin(identity, name, job, members):
    return {'id': identity, 'name': name, 'job': job, **file_pin(), 'members': members}


def workspace_files(root):
    # Original-byte fixtures exercise publisher refusal, not native acceptance.
    for name in P.WORKSPACE_MEMBERS: (root/name).write_bytes(b'original controlled workspace fixture\n')
    return {'phases': list(P.WORKSPACE_PHASES), 'pid': 21, 'observedPids': {'b': 21, 'return-a': 22, 'restored-a': 23},
            'exitCode': 0, 'flag': '--mouse-665-owner-read', 'elapsedMs': 1234,
            'log': 'workspace65-native.log', 'logSha256': P.identity(root/'workspace65-native.log')['sha256']}


def system_menu_files(root):
    # Membership controls only; the exact source reader owns native semantics.
    for name in P.SYSTEM_MENU_MEMBERS: (root/name).write_bytes(b'original controlled system-menu fixture\n')


def ready_pin():
    workflow = b'exact synthetic Windows workflow\n'
    anchor = {'publisher': 'd'*40, 'source': 'c'*40, 'sourceRun': 42, 'sourceAttempt': 1,
              'releaseId': 71, 'feedBlob': 'e'*40, 'package': file_pin('f'),
              'releaseSnapshotSHA256': '1'*64, 'publicationReceiptSHA256': '2'*64, 'websiteResultSHA256': '3'*64,
              'publication': {'run': 51, 'attempt': 1,
                  'jobs': {key: {'id': 200+i, 'name': key, 'runner': runner} for i, (key, runner) in enumerate(P.MAC_JOB_RUNNERS.items())},
                  'artifacts': {'publication': archive_pin(301, 'mouse65-publication-1', 'publish', {'receipt.json': file_pin('2')}),
                                'website': archive_pin(302, 'mouse65-website-1', 'website', {'public-downloads.json': file_pin('3')})}}}
    files = {P.KINDS['windows']['package']: file_pin('4'), 'mouse-windows-build.json': file_pin('5'), 'SHA256SUMS.txt': file_pin('6')}
    artifacts = {'windows-candidate': archive_pin(101, P.KINDS['windows']['candidate'], 'mouse-windows-x64', files)}
    for i, purpose in enumerate(P.PLATFORM_PROOFS['windows']):
        artifacts[purpose] = archive_pin(102+i, P.PROOF_NAMES[purpose]+'1', P.ARTIFACT_JOBS[purpose],
                                         {name: file_pin() for name in P.REQUIRED_PROOF_MEMBERS[purpose]})
    return {'schema': 1, 'version': P.VERSION, 'scope': 'windows', 'template': False, 'readiness': 'READY',
            'publicationMode': 'desktop-channels-and-website', 'physicalPhoneVerified': False, 'fullAcceptance': False,
            'source': 'b'*40, 'workflow': P.SOURCE_WORKFLOW, 'workflowSha256': hashlib.sha256(workflow).hexdigest(),
            'branch': P.SOURCE_BRANCH, 'run': 81, 'attempt': 1,
            'jobs': {key: {'id': 401+i, 'name': name, 'runner': P.JOB_RUNNERS[key]} for i,(key,name) in enumerate(P.JOB_NAMES.items())},
            'artifacts': artifacts, 'files': {'windows': files}, 'changes': ['Synthetic fixture only.'],
            'macosPublished': anchor, 'protectedFeeds': {key: 'e'*40 for key in P.PROTECTED_FEEDS}}


def configure(pin):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'pin.json'
        P.write(path, pin)
        return P.configure(path)


def run_record(repo, sha, run, attempt, branch, workflow, conclusion='success'):
    return {'id': run, 'run_attempt': attempt, 'head_sha': sha, 'head_branch': branch, 'path': workflow,
            'repository': {'full_name': repo, 'id': 1}, 'head_repository': {'full_name': repo, 'id': 1},
            'event': 'push', 'status': 'completed', 'conclusion': conclusion}


def mac_fixture(directory, pin):
    anchor = pin['macosPublished']
    url = f'https://github.com/{P.RELEASE_REPO}/releases/download/{P.MAC["tag"]}/{P.MAC["package"]}'
    feed = {'schema': 1, 'version': P.VERSION, 'platform': 'darwin', 'arch': 'arm64', 'source': anchor['source'],
            'sourceRun': 42, 'sourceAttempt': 1, 'publisher': anchor['publisher'], 'size': anchor['package']['size'],
            'digest': 'sha256:' + anchor['package']['sha256'], 'freshPublisherInstallVerified': True,
            'physicalPhoneVerified': False, 'fullAcceptance': False, 'prerelease': True, 'url': url, 'publishedAt': '2026-12-07T08:00:00Z'}
    snapshot = {'id': 71, 'target_commitish': anchor['publisher'], 'prerelease': True, 'published_at': feed['publishedAt'],
                'assets': [{'name': P.MAC['package'], 'state': 'uploaded', 'size': anchor['package']['size'],
                            'digest': 'sha256:' + anchor['package']['sha256'], 'browser_download_url': url}]}
    anchor['releaseSnapshotSHA256'] = P.json_sha(snapshot)
    receipt = {'schema': 1, 'version': P.VERSION, 'scope': 'macos', 'source': anchor['source'], 'sourceRun': 42, 'sourceAttempt': 1,
               'publisher': anchor['publisher'], 'publisherRun': 51, 'publisherAttempt': 1, 'pass': True,
               'channelsActivated': True, 'protectedFeedsAndPredecessorsPreserved': True, 'freshPublisherInstallVerified': True,
               'actual64UpgradeVerified': True, 'actualSignedIn64UpgradeVerified': True, 'ownerContinuityVerified': True,
               'macosOnlyPublication': True, 'mouseTvPreserved': True,
               'physicalPhoneVerified': False, 'fullAcceptance': False,
               'pin': {'source': anchor['source'], 'scope': 'macos', 'template': False, 'readiness': 'READY'},
               'registryAfter': {'blobs': {P.MAC['feed']: anchor['feedBlob']}}, 'feedIntent': {'feeds': {'macos': feed}},
               'releases': {'macos': {'published': True, 'id': 71, 'payload': {P.MAC['package']: anchor['package']},
                    'publicAssets': {P.MAC['package']: {'url': url, **anchor['package'], 'anonymousFullGet': True}}}}}
    website = {'schema': 1, 'version': P.VERSION, 'scope': 'macos', 'publishedPlatforms': ['macos'], 'publisher': anchor['publisher'],
               'publisherRun': 51, 'publisherAttempt': 1,
               'websiteInstallers': {'macos': {'url': 'https://mouse.black/downloads/' + P.MAC['package'], **anchor['package'],
                    'anonymousFullGet': True, 'sameOriginNoRedirect': True, 'headVerified': True, 'rangeVerified': True}}}
    for field in ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified', 'downloadScriptVerified',
                  'selectedInstallersVerified', 'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved', 'androidTvPreserved'):
        website[field] = True
    def save():
        P.write(directory/'publication/receipt.json', receipt)
        anchor['publicationReceiptSHA256'] = P.sha(directory/'publication/receipt.json')
        website['receiptSHA256'] = anchor['publicationReceiptSHA256']
        P.write(directory/'website/public-downloads.json', website)
        anchor['websiteResultSHA256'] = P.sha(directory/'website/public-downloads.json')
        for purpose, name in [('publication','receipt.json'), ('website','public-downloads.json')]:
            anchor['publication']['artifacts'][purpose]['members'] = {name: P.identity(directory/purpose/name)}
    save()
    return anchor, feed, snapshot, receipt, website, save


class PublisherRefusals(unittest.TestCase):
    def test_closed_pin_requires_both_native_runners_every_archive_and_final_mac(self):
        pin = ready_pin()
        self.assertEqual(configure(pin), pin)
        changes = [lambda p:p.update(template=True), lambda p:p.update(readiness='NOT_READY'), lambda p:p.update(scope='macos'),
                   lambda p:p.update(source=None), lambda p:p.update(workflowSha256=None), lambda p:p.update(run=True),
                   lambda p:p['jobs'].pop('mouse-windows-x64-modern'), lambda p:p['artifacts'].pop('windows-modern'),
                   lambda p:p['artifacts']['windows']['members'].pop('mouse65-native/tools/tools64-controls.json'),
                   lambda p:p['macosPublished']['publication']['jobs'].pop('website'), lambda p:p.update(macosPublished=None),
                   lambda p:p['macosPublished']['publication']['artifacts']['website'].update(job='publish'),
                   lambda p:p['protectedFeeds'].update({P.MAC['feed']:'invalid'}), lambda p:p.update(unreviewed=True),
                   lambda p:p['files']['windows'].update({'unexpected.exe':file_pin()})]
        for change in changes:
            invalid=copy.deepcopy(pin);change(invalid)
            with self.subTest(change=changes.index(change)), self.assertRaises((ValueError,TypeError,KeyError)):
                configure(invalid)

    def test_not_ready_cannot_reach_any_network_or_mutation(self):
        pin=ready_pin();pin['readiness']='NOT_READY'
        with tempfile.TemporaryDirectory() as temp, patch.object(P,'api') as api, patch.object(P,'publisher_identity') as who:
            with self.assertRaisesRegex(ValueError,'NOT_READY'):P.prepare(Path(temp)/'out',Path(temp),pin)
            with self.assertRaisesRegex(ValueError,'NOT_READY'):P.publish(Path(temp)/'out',Path(temp),pin,1,2)
            api.assert_not_called();who.assert_not_called()

    def test_source_failure_cannot_pass_even_if_pinned_windows_subset_looks_successful(self):
        pin=ready_pin()
        run=run_record(P.SOURCE_REPO,pin['source'],pin['run'],1,pin['branch'],P.SOURCE_WORKFLOW,'failure')
        with patch.object(P,'api',return_value=run) as api:
            with self.assertRaisesRegex(ValueError,'Source run'):P.source_provenance(pin)
            self.assertEqual(api.call_count,1)
        run['conclusion']='success'
        workflow={'type':'file','encoding':'base64','content':base64.b64encode(b'changed').decode()}
        with patch.object(P,'api',side_effect=[run,workflow]):
            with self.assertRaisesRegex(ValueError,'workflow bytes'):P.source_provenance(pin)

    def test_archive_identity_cannot_mix_source_attempt_repository_or_time(self):
        expected={'id':7,'name':'proof','size':10,'sha256':'a'*64}
        run={'id':8,'head_sha':'b'*40,'repository':{'id':9},'head_repository':{'id':9}}
        job={'started_at':'2026-12-07T08:00:00Z','completed_at':'2026-12-07T08:10:00Z'}
        record={'id':7,'name':'proof','expired':False,'size_in_bytes':10,'digest':'sha256:'+'a'*64,
                'workflow_run':{'id':8,'head_sha':'b'*40,'repository_id':9,'head_repository_id':9},
                'created_at':'2026-12-07T08:01:00Z','updated_at':'2026-12-07T08:02:00Z'}
        P.verify_artifact_record(record,expected,run,job)
        for change in [lambda r:r.update(expired=True),lambda r:r['workflow_run'].update(id=10),
                       lambda r:r['workflow_run'].update(head_repository_id=10),lambda r:r.update(updated_at='2026-12-07T09:00:00Z')]:
            bad=copy.deepcopy(record);change(bad)
            with self.assertRaises(ValueError):P.verify_artifact_record(bad,expected,run,job)

    def test_published_mac_requires_whole_success_including_website(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            anchor,feed,snapshot,_,_,_=mac_fixture(root/'fixtures',pin)
            source=run_record(P.SOURCE_REPO,anchor['source'],42,1,P.MAC['sourceBranch'],P.MAC['sourceWorkflow'])
            publisher=run_record(P.RELEASE_REPO,anchor['publisher'],51,1,P.MAC['branch'],P.MAC['workflow'],'failure')
            with patch.object(P,'verify_checkout'),patch.object(P,'read_feed',return_value=feed),patch.object(P,'release_snapshot',return_value=snapshot),patch.object(P,'api',side_effect=[source,publisher]):
                with self.assertRaisesRegex(ValueError,'Whole Mac65 publication'):P.verify_published_macos(pin,{'blobs':{P.MAC['feed']:anchor['feedBlob']}},root/'out',root)
            self.assertFalse((root/'out').exists())

    def test_rehashed_mac_receipt_cannot_omit_full_public_download_or_website_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);pin=ready_pin()
            anchor,feed,snapshot,receipt,website,save=mac_fixture(root,pin)
            P.validate_mac_receipts(anchor,root,snapshot,feed)
            receipt['releases']['macos']['publicAssets'][P.MAC['package']]['anonymousFullGet']=False;save()
            with self.assertRaisesRegex(ValueError,'public asset proof'):P.validate_mac_receipts(anchor,root,snapshot,feed)
            receipt['releases']['macos']['publicAssets'][P.MAC['package']]['anonymousFullGet']=True
            website['websiteInstallers']['macos']['rangeVerified']=False;save()
            with self.assertRaisesRegex(ValueError,'HEAD and Range'):P.validate_mac_receipts(anchor,root,snapshot,feed)
            website['websiteInstallers']['macos']['rangeVerified']=True
            for field in ('actual64UpgradeVerified', 'actualSignedIn64UpgradeVerified', 'ownerContinuityVerified'):
                receipt[field]=False;save()
                with self.subTest(field=field), self.assertRaisesRegex(ValueError,'complete native'):
                    P.validate_mac_receipts(anchor,root,snapshot,feed)
                receipt[field]=True

    def test_both_source_native_archives_require_every_raw_owner_scenario(self):
        pin=ready_pin()
        required={'mouse65-native/owner/'+name for name in ('owner-summary.json','owner-write.json','owner-read.json','owner-guest-read.json',
            'account665-write.json','account665-read.json','account665-guest-read.json','password65-write.json','password65-read.json',
            'mouse665-fullscreen.json','mouse665-gestures.json')}
        for purpose in ('windows','windows-modern'):
            self.assertLessEqual(required,P.REQUIRED_PROOF_MEMBERS[purpose])
            for name in required:
                altered=copy.deepcopy(pin);altered['artifacts'][purpose]['members'].pop(name)
                with self.subTest(purpose=purpose,name=name),self.assertRaises(ValueError):configure(altered)

    def test_both_source_pins_require_signed56_summary_and_all_four_real_kernel_process_chains(self):
        pin=ready_pin()
        self.assertEqual(len(P.ACCOUNT_UPGRADE_JSON),17)
        for purpose in ('windows','windows-modern'):
            for name in P.ACCOUNT_UPGRADE_JSON:
                altered=copy.deepcopy(pin);altered['artifacts'][purpose]['members'].pop('mouse65-native/upgrades/account56/'+name)
                with self.subTest(purpose=purpose,name=name),self.assertRaises(ValueError):configure(altered)

    def test_capture_preservation_and_start_receipts_are_mandatory_source_members(self):
        pin=ready_pin()
        required={'windows':('mouse65-native/notebook/capture-preservation65.json',),
                  'windows-modern':('mouse65-native/notebook/capture-preservation65.json',),
                  'ui-contracts':('capture-preservation65/summary.json','start-page/start-ui.json')}
        for purpose,names in required.items():
            for name in names:
                altered=copy.deepcopy(pin);altered['artifacts'][purpose]['members'].pop(name)
                with self.subTest(purpose=purpose,name=name),self.assertRaisesRegex(ValueError,'Required raw proof'):
                    configure(altered)

    def test_source_and_fresh_require_original_capture_before_native_reader(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.object(P,'source_reader') as loader:
                for execution in (P.binding(pin),{'sha':'d'*40,'runId':'99','attempt':'2'}):
                    with self.subTest(execution=execution),self.assertRaisesRegex(ValueError,'Mandatory Windows65 raw receipt'):
                        P.native_verify(root,root,root/'candidate.exe',pin,execution)
                loader.assert_not_called()

    def test_both_native_pins_and_fresh_reader_require_all_original_menu_receipts(self):
        pin=ready_pin();self.assertEqual(len(P.NATIVE_MENU_JSON),8);self.assertEqual(len(P.NATIVE_MENU_MEMBERS),28)
        inputs={'notebook/native-menu-capture65.json'}|{'notebook/capture65-native-menu-'+name+'-input.json'
            for name in ('button','shortcut','alt-ctrl-s','alt-repeat-ctrl-s','alt-only','ctrl-alt-no-s','disabled-ctrl-alt-s')}
        images={'notebook/capture65-native-menu-'+name+'-'+phase+'.png'
            for name in ('button','shortcut','alt-ctrl-s','alt-repeat-ctrl-s')
            for phase in ('closed','menu-first','menu-second','screen','frozen')}
        self.assertEqual(P.NATIVE_MENU_JSON,inputs);self.assertEqual(P.NATIVE_MENU_MEMBERS,inputs|images)
        self.assertEqual(len(images),20)
        for purpose in ('windows','windows-modern'):
            for name in P.NATIVE_MENU_MEMBERS:
                bad=copy.deepcopy(pin);bad['artifacts'][purpose]['members'].pop('mouse65-native/'+name)
                with self.subTest(purpose=purpose,name=name),self.assertRaises(ValueError):configure(bad)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);P.write(root/'notebook/capture-preservation65.json',{})
            for name in P.NATIVE_MENU_MEMBERS:(root/name).write_bytes(b'original controlled menu fixture\n')
            for execution in (None,{'sha':'d'*40,'runId':'99','attempt':'2'}):
                for name in P.NATIVE_MENU_MEMBERS:
                    file=root/name;raw=file.read_bytes();file.unlink()
                    with patch.object(P,'source_reader') as reader,self.subTest(name=name,execution=execution),self.assertRaisesRegex(ValueError,'Mandatory Windows65 raw receipt'):
                        P.native_verify(root,root,root/'candidate.exe',pin,execution)
                    reader.assert_not_called();file.write_bytes(raw)

    def test_renderer_cannot_skip_original_capture_or_start_receipt(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);names=('capture-preservation65/summary.json','start-page/start-ui.json')
            for name in names:P.write(root/'ui-contracts'/name,{'syntheticInput':True})
            with patch.object(P,'source_reader') as loader:
                for name in names:
                    (root/'ui-contracts'/name).unlink()
                    with self.subTest(name=name),self.assertRaisesRegex(ValueError,'Mandatory Windows65 raw receipt'):
                        P.verify_auxiliary_proofs(root,root,pin)
                    P.write(root/'ui-contracts'/name,{'syntheticInput':True})
                loader.assert_not_called()

    def test_both_native_pins_and_fresh_owner_require_every_original_system_menu_file(self):
        pin=ready_pin()
        names={'windows-system-menu-capture65.json'}|{
            'capture65-windows-system-menu-'+trigger+'-'+image+'.png'
            for trigger in ('button','ctrl-alt-s','alt-ctrl-s','alt-repeat-ctrl-s')
            for image in ('closed','menu-first','menu-second','screen','frozen')}
        self.assertEqual(P.SYSTEM_MENU_MEMBERS,names)
        self.assertEqual(P.SYSTEM_MENU_JSON,{'windows-system-menu-capture65.json'})
        self.assertEqual(len(names),21)
        for purpose in ('windows','windows-modern'):
            for name in sorted(names):
                bad=copy.deepcopy(pin);bad['artifacts'][purpose]['members'].pop('mouse65-native/owner/'+name)
                with self.subTest(purpose=purpose,name=name),self.assertRaisesRegex(ValueError,'Required raw proof'):
                    configure(bad)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);workspace_files(root);system_menu_files(root);P.write(root/'owner-summary.json',{})
            for execution in (None,{'sha':'d'*40,'runId':'99','attempt':'2'}):
                for name in sorted(names):
                    file=root/name;raw=file.read_bytes();file.unlink()
                    with patch.object(P,'source_reader') as reader,self.subTest(name=name,execution=execution),self.assertRaisesRegex(ValueError,'Mandatory Windows65 raw receipt'):
                        P.owner_verify(root,root,root/'candidate.exe',pin,execution)
                    reader.assert_not_called();file.write_bytes(raw)

    def test_owner_reader_requires_exact_source_and_separate_publisher_execution(self):
        pin=ready_pin();execution={'sha':'d'*40,'runId':'99','attempt':'2'}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);system_menu_files(root)
            result={'source':P.binding(pin),'execution':execution,'version':'6.0.65','passed':True,
                    'actualInstalled':True,'fixtureOnly':True,'physicalUserDeviceVerified':False,
                    'workspaceRestore':workspace_files(root)}
            P.write(root/'owner-summary.json',result)
            module=Mock();module.verify.return_value=result
            with patch.object(P,'source_reader',return_value=module):
                self.assertEqual(P.owner_verify(root,root,root/'candidate.exe',pin,execution),P.identity(root/'owner-summary.json'))
                self.assertEqual(module.verify.call_args.args,(root,root/'candidate.exe',root,P.binding(pin),execution))
                for field,value in (('source',execution),('execution',P.binding(pin)),('passed',False),('actualInstalled',False),('fixtureOnly',False),('physicalUserDeviceVerified',True)):
                    module.verify.return_value={**result,field:value}
                    with self.subTest(field=field),self.assertRaises(ValueError):P.owner_verify(root,root,root/'candidate.exe',pin,execution)

    def test_both_native_pins_and_source_or_fresh_replay_require_all_original_workspace_files(self):
        pin=ready_pin();self.assertEqual(len(P.WORKSPACE_JSON),20);self.assertEqual(len(P.WORKSPACE_MEMBERS),28)
        for purpose in ('windows','windows-modern'):
            for name in P.WORKSPACE_MEMBERS:
                bad=copy.deepcopy(pin);bad['artifacts'][purpose]['members'].pop('mouse65-native/owner/'+name)
                with self.subTest(purpose=purpose,name=name),self.assertRaises(ValueError):configure(bad)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);workspace_files(root);system_menu_files(root);P.write(root/'owner-summary.json',{})
            for execution in (None,{'sha':'d'*40,'runId':'99','attempt':'2'}):
                for name in P.WORKSPACE_MEMBERS:
                    file=root/name;raw=file.read_bytes();file.unlink()
                    with patch.object(P,'source_reader') as reader,self.subTest(name=name,execution=execution),self.assertRaises(ValueError):
                        P.owner_verify(root,root,root/'candidate.exe',pin,execution)
                    reader.assert_not_called();file.write_bytes(raw)

    def test_owner_cannot_substitute_a_boolean_verdict_or_an_unobserved_restore_chain(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);chain=workspace_files(root);system_menu_files(root)
            original={'source':P.binding(pin),'execution':P.binding(pin),'version':'6.0.65','passed':True,
                      'actualInstalled':True,'fixtureOnly':True,'physicalUserDeviceVerified':False,'workspaceRestore':chain}
            P.write(root/'owner-summary.json',original);module=Mock();module.verify.return_value=original
            with patch.object(P,'source_reader',return_value=module):
                P.owner_verify(root,root,root/'candidate.exe',pin)
                for value in ({**original,'workspaceRestore':True},{**original,'unrelatedClaim':True},True):
                    module.verify.return_value=value
                    with self.subTest(value=value),self.assertRaises((ValueError,AttributeError)):P.owner_verify(root,root,root/'candidate.exe',pin)
                for mutate in (lambda c:c.update(pid=True),lambda c:c.update(exitCode=False),lambda c:c.update(elapsedMs=True),
                               lambda c:c['observedPids'].update(b=True),lambda c:c['observedPids'].update(**{'return-a':21}),
                               lambda c:c.update(logSha256='0'*64),lambda c:c['phases'].pop()):
                    bad=copy.deepcopy(original);mutate(bad['workspaceRestore']);P.write(root/'owner-summary.json',bad);module.verify.return_value=bad
                    with self.assertRaises(ValueError):P.owner_verify(root,root,root/'candidate.exe',pin)

    def test_signed56_reader_binds_actual_original_summary_source_execution_and_candidate_bytes(self):
        pin=ready_pin();execution={'sha':'d'*40,'runId':'99','attempt':'2'}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);package=root/P.KINDS['windows']['package'];package.write_bytes(b'synthetic candidate bytes')
            result={'source':P.binding(pin),'execution':execution,'version':'6.0.65','platform':'win32','arch':'x64','passed':True,
                    'actualSignedIn56Upgrade':True,'actualInstalled':True,'fixtureOnly':True,'physicalUserDeviceVerified':False,
                    'package':{'name':package.name,**P.identity(package)}}
            file=root/'account-upgrade-acceptance.json';P.write(file,result)
            module=Mock();module.verify.return_value=result
            with patch.object(P,'source_reader',return_value=module) as loader:
                self.assertEqual(P.account_upgrade_verify(root,root,package,pin,execution),P.identity(file))
                self.assertEqual(module.verify.call_args.args,(root,package,root,P.binding(pin),execution))
                self.assertEqual(loader.call_args.args,(root,'mouse665-windows-account-upgrade.py'))
                for field,value in (('source',execution),('execution',P.binding(pin)),('passed',False),('actualInstalled',False),
                                    ('actualSignedIn56Upgrade',False),('fixtureOnly',False),('physicalUserDeviceVerified',True),('version','6.0.56')):
                    changed={**result,field:value};P.write(file,changed);module.verify.return_value=changed
                    with self.subTest(field=field),self.assertRaises(ValueError):P.account_upgrade_verify(root,root,package,pin,execution)
                P.write(file,result);module.verify.return_value={**result,'unrecorded':True}
                with self.assertRaises(ValueError):P.account_upgrade_verify(root,root,package,pin,execution)
                module.verify.return_value=result;package.write_bytes(b'foreign candidate')
                with self.assertRaises(ValueError):P.account_upgrade_verify(root,root,package,pin,execution)

    def test_preparation_cannot_skip_owner_after_all_retained_gates_pass(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);P.write(root/'reviewed-pin.json',pin)
            with patch.object(P,'verify_checkout',return_value=root),patch.object(P,'verify_source_archives'),patch.object(P,'verify_candidate',return_value={}),\
                 patch.object(P,'native_verify',return_value={}),patch.object(P,'upgrade_verify'),patch.object(P,'owner_verify',side_effect=ValueError('required owner fixture')) as owner:
                with self.assertRaisesRegex(ValueError,'required owner fixture'):P.verify_prepared(root,root,pin)
                owner.assert_called_once()

    def test_fresh_owner_failure_blocks_all_publication_requests(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.dict(P.os.environ,{'GITHUB_RUN_ID':'99','GITHUB_RUN_ATTEMPT':'1'}),patch.object(P,'publisher_identity',return_value='d'*40),\
                 patch.object(P,'read_publisher_artifact',return_value={}),patch.object(P,'verify_prepared',return_value={'native':{'windows':{}}}),\
                 patch.object(P,'source_provenance',return_value={}),patch.object(P,'native_verify',return_value={}),patch.object(P,'compare_installed'),\
                 patch.object(P,'upgrade_verify'),patch.object(P,'owner_verify',side_effect=ValueError('required fresh owner')) as owner,patch.object(P,'api') as api:
                with self.assertRaisesRegex(ValueError,'required fresh owner'):P.publish(root/'out',root,pin,10,11)
                owner.assert_called_once();api.assert_not_called()
                self.assertIs(P.read(root/'out/receipt.json')['pass'],False)

    def test_signed56_failure_blocks_prepare_and_fresh_publication_after_other_native_gates_pass(self):
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);P.write(root/'reviewed-pin.json',pin)
            with patch.object(P,'verify_checkout',return_value=root),patch.object(P,'verify_source_archives'),patch.object(P,'verify_candidate',return_value={}),\
                 patch.object(P,'native_verify',return_value={}),patch.object(P,'upgrade_verify'),patch.object(P,'owner_verify'),\
                 patch.object(P,'account_upgrade_verify',side_effect=ValueError('required signed56')) as signed:
                with self.assertRaisesRegex(ValueError,'required signed56'):P.verify_prepared(root,root,pin)
                signed.assert_called_once()
            with patch.dict(P.os.environ,{'GITHUB_RUN_ID':'99','GITHUB_RUN_ATTEMPT':'1'}),patch.object(P,'publisher_identity',return_value='d'*40),\
                 patch.object(P,'read_publisher_artifact',return_value={}),patch.object(P,'verify_prepared',return_value={'native':{'windows':{}}}),\
                 patch.object(P,'source_provenance',return_value={}),patch.object(P,'native_verify',return_value={}),patch.object(P,'compare_installed'),\
                 patch.object(P,'upgrade_verify'),patch.object(P,'owner_verify'),\
                 patch.object(P,'account_upgrade_verify',side_effect=ValueError('required fresh signed56')) as signed,patch.object(P,'api') as api:
                with self.assertRaisesRegex(ValueError,'required fresh signed56'):P.publish(root/'out',root,pin,10,11)
                signed.assert_called_once();api.assert_not_called();self.assertIs(P.read(root/'out/receipt.json')['pass'],False)

    def exercise_public_probe_boundary(self, stage, outcome):
        # Execute the real prepare/publish control flow. Only native/archive,
        # network and subprocess boundaries are fixtures; no release is made.
        pin=ready_pin()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);output=root/'out';calls=[]
            ready={'ready':True,'connectionRequestsRequired':True,'avatarPresetsRequired':True,'persistentDeviceSessionsRequired':True,
                   'identity':{'persistentDeviceSessionsReady':True,'persistentDeviceSessionsVersion':1}}
            failed={**ready,'ready':False}
            result={**ready,'maxAttempts':3,'retryDelaySeconds':10,
                    'probeAttempts':[{'attempt':1,'result':failed},{'attempt':2,'result':ready}]}
            def run(command, **options):
                self.assertEqual(command,[P.sys.executable,'-B',str(root/'infra/mouse-services/public-probe.py'),
                    '--output',str(output/'public-services.json'),'--require-ready','--require-connections',
                    '--require-avatars','--require-persistent-device-sessions','--attempts','3'])
                self.assertEqual(options,{'check':True,'timeout':300})
                calls.append(command)
                P.write(output/'public-services.json',result if outcome=='ready' else failed)
                if outcome=='rejected':raise subprocess.CalledProcessError(1,command)
                if outcome=='deadline':raise subprocess.TimeoutExpired(command,options['timeout'])
                return subprocess.CompletedProcess(command,0)
            registry=Mock(return_value={})
            if stage=='publish':registry.side_effect=RuntimeError('stop after accepted public observation')
            api=Mock()
            boundaries={
                'verify_checkout':Mock(),'registry_state':registry,'validate_previous_registry':Mock(),
                'verify_published_macos':Mock(return_value={}),'source_provenance':Mock(return_value={}),
                'download_artifact':Mock(side_effect=lambda repo,item,path:path.write_bytes(b'controlled archive boundary')),
                'extract':Mock(),'verify_prepared':Mock(return_value={'native':{'windows':{}}}),
                'publisher_identity':Mock(return_value='d'*40),'read_publisher_artifact':Mock(return_value={}),
                'native_verify':Mock(return_value={}),'compare_installed':Mock(),'upgrade_verify':Mock(return_value={}),
                'owner_verify':Mock(return_value={}),'account_upgrade_verify':Mock(return_value={}),'api':api,
            }
            with patch.dict(P.os.environ,{'GITHUB_RUN_ID':'99','GITHUB_RUN_ATTEMPT':'1'}),\
                 patch.multiple(P,**boundaries),patch.object(P.subprocess,'run',side_effect=run):
                invoke=lambda:P.prepare(output,root,pin) if stage=='prepare' else P.publish(output,root,pin,10,11)
                if stage=='prepare' and outcome=='ready':invoke()
                else:
                    error={'ready':RuntimeError,'rejected':subprocess.CalledProcessError,
                           'deadline':subprocess.TimeoutExpired,'not-ready':ValueError}[outcome]
                    with self.assertRaises(error):invoke()
            self.assertEqual(len(calls),1,'The publisher invokes the bounded probe once, without an outer retry')
            api.assert_not_called()
            self.assertEqual(registry.call_count,1 if stage=='prepare' or outcome=='ready' else 0)
            if stage=='prepare':
                self.assertEqual((output/'prepared.json').exists(),outcome=='ready')
            else:self.assertIs(P.read(output/'receipt.json')['pass'],False)
            self.assertEqual(P.read(output/'public-services.json'),result if outcome=='ready' else failed)

    def test_prepare_and_publish_request_at_most_three_bounded_fresh_public_observations(self):
        for stage in ('prepare','publish'):
            with self.subTest(stage=stage):self.exercise_public_probe_boundary(stage,'ready')

    def test_public_probe_failure_or_deadline_cannot_reach_publication_mutation(self):
        for stage in ('prepare','publish'):
            for outcome in ('rejected','deadline','not-ready'):
                with self.subTest(stage=stage,outcome=outcome):self.exercise_public_probe_boundary(stage,outcome)

    def test_public_device_session_capability_is_mandatory_exact_integer_one(self):
        row={'ready':True,'connectionRequestsRequired':True,'avatarPresetsRequired':True,'persistentDeviceSessionsRequired':True,
             'identity':{'persistentDeviceSessionsReady':True,'persistentDeviceSessionsVersion':1}}
        P.persistent_public_policy(row)
        for field in ('ready','connectionRequestsRequired','avatarPresetsRequired','persistentDeviceSessionsRequired'):
            altered=copy.deepcopy(row);altered[field]=False
            with self.subTest(field=field),self.assertRaises(ValueError):P.persistent_public_policy(altered)
        for value in (None,True,False,0,2,'1',1.0):
            altered=copy.deepcopy(row);altered['identity']['persistentDeviceSessionsVersion']=value
            with self.subTest(version=value),self.assertRaises(ValueError):P.persistent_public_policy(altered)
        altered=copy.deepcopy(row);altered['identity']['persistentDeviceSessionsReady']=False
        with self.assertRaises(ValueError):P.persistent_public_policy(altered)

    def test_final_mac_must_be_real_source_ancestor_and_source_must_be_clean(self):
        pin=ready_pin()
        with patch.object(P.subprocess,'check_output',return_value=pin['source']+'\n'),patch.object(P.subprocess,'run',side_effect=[subprocess.CompletedProcess([],0),subprocess.CompletedProcess([],1)]) as run:
            with self.assertRaisesRegex(ValueError,'final published Mac65'):P.verify_checkout(Path('.'),pin)
            self.assertEqual(run.call_args_list[-1].args[0][-2:], [pin['macosPublished']['source'],pin['source']])
        with patch.object(P.subprocess,'check_output',return_value=pin['source']+'\n'),patch.object(P.subprocess,'run',return_value=subprocess.CompletedProcess([],1)):
            with self.assertRaisesRegex(ValueError,'modified'):P.verify_checkout(Path('.'),pin)

    def test_exact_native_reader_receives_separate_publisher_execution(self):
        pin=ready_pin();execution={'sha':'d'*40,'runId':'99','attempt':'2'}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);P.write(root/'summary.json',{'fixture':True})
            P.write(root/'notebook/capture-preservation65.json',{'syntheticInput':True})
            for name in P.NATIVE_MENU_MEMBERS:(root/name).write_bytes(b'original controlled menu fixture\n')
            result={'source':P.binding(pin),'execution':execution,'status':'PASS','physicalUserDeviceVerified':False,
                    'actualSignedIn56UpgradeVerified':True,
                    'package':{'fixture':True},'installed':{'fixture':True},'authenticode':{'fixture':True}}
            module=Mock();module.verify.return_value=result
            with patch.object(P,'source_reader',return_value=module):
                P.native_verify(root,root,root/'candidate.exe',pin,execution)
                self.assertEqual(module.verify.call_args.kwargs,{'execution':execution})
                module.verify.return_value={**result,'execution':P.binding(pin)}
                with self.assertRaisesRegex(ValueError,'source/execution'):P.native_verify(root,root,root/'candidate.exe',pin,execution)
                module.verify.return_value={**result,'actualSignedIn56UpgradeVerified':False}
                with self.assertRaisesRegex(ValueError,'signed-in56'):P.native_verify(root,root,root/'candidate.exe',pin,execution)

    def test_two_installs_cannot_differ_in_native_or_asar_bytes(self):
        first={'package':file_pin(),'installed':{'sha256':'a'*64,'asar':file_pin('b'),'nativeAddon':file_pin('c')}}
        P.compare_installed(first,copy.deepcopy(first))
        for key in ('sha256','asar','nativeAddon'):
            second=copy.deepcopy(first);second['installed'][key]='d'*64 if key=='sha256' else file_pin('d')
            with self.assertRaisesRegex(ValueError,'identical'):P.compare_installed(first,second)

    def test_feed_cas_cannot_touch_any_other_blob_mode_or_add_file(self):
        before={'blobs':{P.KINDS['windows']['feed']:'a'*40,P.MAC['feed']:'b'*40,'owned.txt':'c'*40}}
        before['leaves']={key:['100644','blob',value] for key,value in before['blobs'].items()}
        after=copy.deepcopy(before);feed=P.KINDS['windows']['feed'];after['blobs'][feed]='d'*40;after['leaves'][feed]=['100644','blob','d'*40]
        P.check_registry_change(before,after,{feed:'d'*40},'windows')
        for change in [lambda s:s['blobs'].update({P.MAC['feed']:'e'*40}),lambda s:s['leaves']['owned.txt'].__setitem__(0,'100755'),
                       lambda s:s['blobs'].update({'new.txt':'e'*40})]:
            bad=copy.deepcopy(after);change(bad)
            with self.assertRaises(ValueError):P.check_registry_change(before,bad,{feed:'d'*40},'windows')

    def test_archive_reader_rejects_traversal_symlink_case_collisions_and_extra_member(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for index,entries in enumerate([['../escape'],['A','a'],['ok','extra']]):
                archive=root/f'{index}.zip'
                with zipfile.ZipFile(archive,'w') as bundle:
                    for name in entries:bundle.writestr(name,b'owned')
                with self.assertRaises(ValueError):P.extract(archive,root/f'out{index}',{'ok':{'size':5,'sha256':hashlib.sha256(b'owned').hexdigest()}})
            archive=root/'linked.zip'
            with zipfile.ZipFile(archive,'w') as bundle:
                info=zipfile.ZipInfo('link');info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16;bundle.writestr(info,'target')
            with self.assertRaises(ValueError):P.extract(archive,root/'linked')

    def test_json_reader_rejects_duplicate_and_nonfinite_values(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'proof.json'
            for data in ['{"pass":false,"pass":true}','{"size":NaN}','{"size":Infinity}','{"size":1e999}']:
                path.write_text(data)
                with self.assertRaises(ValueError):P.read(path)


if __name__=='__main__':unittest.main()
