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

spec = importlib.util.spec_from_file_location('windows64_publisher_tests', Path(__file__).with_name('mouse664-windows-publish.py'))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def file_pin(value='a', size=10):
    return {'size': size, 'sha256': value * 64}


def archive_pin(identity, name, job, members):
    return {'id': identity, 'name': name, 'job': job, **file_pin(), 'members': members}


def ready_pin():
    workflow = b'exact synthetic Windows workflow\n'
    anchor = {'publisher': 'd'*40, 'source': 'c'*40, 'sourceRun': 42, 'sourceAttempt': 1,
              'releaseId': 71, 'feedBlob': 'e'*40, 'package': file_pin('f'),
              'releaseSnapshotSHA256': '1'*64, 'publicationReceiptSHA256': '2'*64, 'websiteResultSHA256': '3'*64,
              'publication': {'run': 51, 'attempt': 1,
                  'jobs': {key: {'id': 200+i, 'name': key, 'runner': runner} for i, (key, runner) in enumerate(P.MAC_JOB_RUNNERS.items())},
                  'artifacts': {'publication': archive_pin(301, 'mouse64-publication-1', 'publish', {'receipt.json': file_pin('2')}),
                                'website': archive_pin(302, 'mouse64-website-1', 'website', {'public-downloads.json': file_pin('3')})}}}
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
               'actual63UpgradeVerified': True, 'macosOnlyPublication': True, 'mouseTvPreserved': True,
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
                   lambda p:p['artifacts']['windows']['members'].pop('mouse64-native/tools/tools64-controls.json'),
                   lambda p:p['macosPublished']['publication']['jobs'].pop('website'), lambda p:p.update(macosPublished=None),
                   lambda p:p['macosPublished']['publication']['artifacts']['website'].update(job='publish'),
                   lambda p:p['protectedFeeds'].update({P.MAC['feed']:'a'*40}), lambda p:p.update(unreviewed=True),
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
                with self.assertRaisesRegex(ValueError,'Whole Mac64 publication'):P.verify_published_macos(pin,{'blobs':{P.MAC['feed']:anchor['feedBlob']}},root/'out',root)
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
            receipt['actual63UpgradeVerified']=False;save()
            with self.assertRaisesRegex(ValueError,'complete native'):P.validate_mac_receipts(anchor,root,snapshot,feed)

    def test_final_mac_must_be_real_source_ancestor_and_source_must_be_clean(self):
        pin=ready_pin()
        with patch.object(P.subprocess,'check_output',return_value=pin['source']+'\n'),patch.object(P.subprocess,'run',side_effect=[subprocess.CompletedProcess([],0),subprocess.CompletedProcess([],1)]) as run:
            with self.assertRaisesRegex(ValueError,'final published Mac64'):P.verify_checkout(Path('.'),pin)
            self.assertEqual(run.call_args_list[-1].args[0][-2:], [pin['macosPublished']['source'],pin['source']])
        with patch.object(P.subprocess,'check_output',return_value=pin['source']+'\n'),patch.object(P.subprocess,'run',return_value=subprocess.CompletedProcess([],1)):
            with self.assertRaisesRegex(ValueError,'modified'):P.verify_checkout(Path('.'),pin)

    def test_exact_native_reader_receives_separate_publisher_execution(self):
        pin=ready_pin();execution={'sha':'d'*40,'runId':'99','attempt':'2'}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);P.write(root/'summary.json',{'fixture':True})
            result={'source':P.binding(pin),'execution':execution,'status':'PASS','physicalUserDeviceVerified':False,
                    'package':{'fixture':True},'installed':{'fixture':True},'authenticode':{'fixture':True}}
            module=Mock();module.verify.return_value=result
            with patch.object(P,'source_reader',return_value=module):
                P.native_verify(root,root,root/'candidate.exe',pin,execution)
                self.assertEqual(module.verify.call_args.kwargs,{'execution':execution})
                module.verify.return_value={**result,'execution':P.binding(pin)}
                with self.assertRaisesRegex(ValueError,'source/execution'):P.native_verify(root,root,root/'candidate.exe',pin,execution)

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
