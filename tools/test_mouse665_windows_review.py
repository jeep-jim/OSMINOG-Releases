"""Read-only review refusal controls; no source/native/public acceptance claims."""
import base64
import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load(filename, name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


H=load('mouse665-windows-source-review.py','review665')
T=load('test_mouse665_windows_publish.py','review665_fixtures')
P=T.P
wrapper_spec=importlib.util.spec_from_file_location('native_review665',Path(__file__).resolve().parents[1]/'verify-mouse665-windows-publisher-proofs.py')
W=importlib.util.module_from_spec(wrapper_spec);wrapper_spec.loader.exec_module(W)


def prerequisite():
    pin=T.ready_pin();anchor=copy.deepcopy(pin['macosPublished'])
    for item in anchor['publication']['artifacts'].values():item.pop('members')
    return {'schema':1,'version':'6.0.65','readiness':'READY','macosPublished':anchor,'protectedFeeds':pin['protectedFeeds']}


def raw_fixture(root):
    pin=T.ready_pin()
    native=('summary.json','authenticode.json','package-inspection.json','avatar/avatar-summary.json','notebook/notebook-summary.json',
            'notebook/capture-preservation65.json',
            'documents/summary.json','connections/summary.json','tools/tools-summary.json','tools/tools64-controls.json')
    upgrades=('upgrade-acceptance.json','mouse-637-update-button.json','mouse-637-update-button-native.json',
              'mouse-637-update-button-profile-write.json','mouse-637-update-button-profile-read.json',
              'mouse-637-upgrade.json','mouse-637-upgrade-write.json','mouse-637-upgrade-read.json')
    raw=b'{"syntheticExportFixture":true, "notAcceptance":"raw bytes retained"}\n'
    for purpose in ('windows','windows-modern'):
        names=set(pin['artifacts'][purpose]['members'])|{'mouse65-native/'+name for name in native}|{'mouse65-native/upgrades/windows56/'+name for name in upgrades}
        # Dynamic owner process/exit/fixture JSON must not be silently omitted.
        names.add('mouse65-native/owner/owner-write-observed.json')
        for name in names:
            file=root/'proofs'/purpose/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(raw)
            pin['artifacts'][purpose]['members'][name]=P.identity(file)
    for purpose,name in (('ui-contracts','windows-renderer.json'),('ui-contracts','capture-preservation65/summary.json'),
                         ('ui-contracts','start-page/start-ui.json'),('public-readiness','mouse65-public-readiness.json')):
        file=root/'proofs'/purpose/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(raw)
        pin['artifacts'][purpose]['members'][name]=P.identity(file)
    for name in ('prepared.json','public-services.json','macos-anchor/verified-macos.json'):
        file=root/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(raw)
    return pin,raw


class SourceReviewRefusals(unittest.TestCase):
    def test_unfilled_specs_cannot_activate_source_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            P.write(root/'source.json',{'schema':1,'source':None,'run':None,'attempt':None})
            P.write(root/'mac.json',{'schema':1,'version':'6.0.65','readiness':'NOT_READY','macosPublished':None,'protectedFeeds':{}})
            with self.assertRaises(ValueError):H.check_spec(root/'source.json')
            with self.assertRaisesRegex(ValueError,'NOT_READY'):H.check_prerequisite(root/'mac.json')

    def test_final_Mac65_exact_jobs_archives_and_feeds_are_required(self):
        value=prerequisite()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'prerequisite.json';P.write(path,value);self.assertEqual(H.check_prerequisite(path),value)
            changes=[lambda r:r.update(version='6.0.64'),lambda r:r.update(readiness='NOT_READY'),
                     lambda r:r['macosPublished']['publication']['jobs'].pop('website'),
                     lambda r:r['macosPublished']['publication']['jobs']['publish'].update(id=True),
                     lambda r:r['macosPublished']['publication']['artifacts']['publication'].update(name='mouse64-publication-1'),
                     lambda r:r['macosPublished']['publication']['artifacts']['publication'].update(members={}),
                     lambda r:r['protectedFeeds'].update({'channels/mouse/macos-arm64.json':'invalid'}),
                     lambda r:r['macosPublished'].update(sourceRun=True),lambda r:r['macosPublished']['package'].update(size=0)]
            for change in changes:
                altered=copy.deepcopy(value);change(altered);P.write(path,altered)
                with self.subTest(change=change),self.assertRaises(ValueError):H.check_prerequisite(path)

    def test_all_owner_json_is_exported_as_exact_original_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,raw=raw_fixture(root);value=H.export_readbacks(P,root,pin)
            self.assertEqual(value['source'],P.binding(pin))
            for purpose in ('windows','windows-modern'):
                for name in pin['artifacts'][purpose]['members']:
                    if name.startswith(('mouse65-native/owner/','mouse65-native/upgrades/account56/')) and name.endswith('.json'):
                        row=value['files']['proofs/'+purpose+'/'+name]
                        self.assertEqual(base64.b64decode(row['data'],validate=True),raw)
                        self.assertEqual({key:row[key] for key in ('size','sha256')},pin['artifacts'][purpose]['members'][name])

    def test_missing_owner_raw_member_and_modified_bytes_refuse_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,_=raw_fixture(root)
            missing=copy.deepcopy(pin);missing['artifacts']['windows-modern']['members'].pop('mouse65-native/owner/mouse665-gestures.json')
            with self.assertRaisesRegex(ValueError,'owner scenarios'):H.export_readbacks(P,root,missing)
            (root/'proofs/windows/mouse65-native/owner/owner-write-observed.json').write_bytes(b'{"changed":true}\n')
            with self.assertRaisesRegex(ValueError,'changed before export'):H.export_readbacks(P,root,pin)

    def test_capture_and_start_raw_exports_cannot_be_omitted_or_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,raw=raw_fixture(root);value=H.export_readbacks(P,root,pin)
            required=(('windows','mouse65-native/notebook/capture-preservation65.json'),
                      ('windows-modern','mouse65-native/notebook/capture-preservation65.json'),
                      ('ui-contracts','capture-preservation65/summary.json'),('ui-contracts','start-page/start-ui.json'))
            for purpose,name in required:
                relative='proofs/'+purpose+'/'+name
                self.assertEqual(base64.b64decode(value['files'][relative]['data'],validate=True),raw)
                missing=copy.deepcopy(pin);missing['artifacts'][purpose]['members'].pop(name)
                with self.subTest(purpose=purpose,name=name),self.assertRaisesRegex(ValueError,'export member missing'):
                    H.export_readbacks(P,root,missing)
                (root/relative).write_bytes(b'{"changed":true}\n')
                with self.assertRaisesRegex(ValueError,'changed before export'):H.export_readbacks(P,root,pin)
                (root/relative).write_bytes(raw)

    def test_signed56_raw_process_member_cannot_be_missing_or_modified_after_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,_=raw_fixture(root)
            name='mouse65-native/upgrades/account56/account-upgrade56-relaunched-termination.json'
            missing=copy.deepcopy(pin);missing['artifacts']['windows-modern']['members'].pop(name)
            with self.assertRaisesRegex(ValueError,'signed56'):H.export_readbacks(P,root,missing)
            (root/'proofs/windows'/name).write_bytes(b'{"changed":true}\n')
            with self.assertRaisesRegex(ValueError,'changed before export'):H.export_readbacks(P,root,pin)

    def test_frozen_publisher_import_refuses_every_mutation_and_foreign_repository(self):
        with patch.object(H,'clean_tracked'):
            publisher=H.import_publisher(Path(__file__).resolve().parents[1])
        with patch.object(publisher.subprocess,'run') as run:
            with self.assertRaisesRegex(ValueError,'mutation'):publisher.api('repos/jeep-jim/OSMINOG-Releases/git/refs','POST',{})
            with self.assertRaisesRegex(ValueError,'Unexpected GitHub repository'):publisher.api('repos/jeep-jim/AvtoCena/actions/runs/1')
            run.assert_not_called()

    def test_source_owner_binding_cannot_be_omitted_or_borrowed_from_another_run(self):
        pin=T.ready_pin();package={'name':P.KINDS['windows']['package'],**pin['files']['windows'][P.KINDS['windows']['package']]}
        for purpose in ('windows','windows-modern'):
            members=pin['artifacts'][purpose]['members']
            original={'execution':P.binding(pin),'package':package,'summary':members['mouse65-native/summary.json'],
                      'owner':members['mouse65-native/owner/owner-summary.json'],
                      'signedIn56Upgrade':members['mouse65-native/upgrades/account56/account-upgrade-acceptance.json']}
            W.accepted_native_owner(P,purpose,original,pin,package)
            for change in (lambda r:r.pop('owner'),lambda r:r.update(owner=T.file_pin('f')),lambda r:r['execution'].update(runId='999'),
                           lambda r:r.pop('signedIn56Upgrade'),lambda r:r.update(signedIn56Upgrade=T.file_pin('e'))):
                altered=copy.deepcopy(original);change(altered)
                with self.subTest(purpose=purpose,change=change),self.assertRaises(ValueError):W.accepted_native_owner(P,purpose,altered,pin,package)

    def test_final_fresh_report_requires_its_own_replayed_owner_bytes(self):
        native={'summary':T.file_pin('b')};upgrade={'actual56Upgrade':True};owner=T.file_pin('c');account=T.file_pin('e')
        receipt={'fresh':{'windows':{'native':native,'actual56Upgrade':upgrade,'owner':owner,'signedIn56Upgrade':account}},
                 'ownerContinuityVerified':True,'actualSignedIn56UpgradeVerified':True}
        W.fresh_native_owner(receipt,native,upgrade,owner,account)
        for change in (lambda r:r['fresh']['windows'].pop('owner'),lambda r:r['fresh']['windows'].update(owner=T.file_pin('d')),lambda r:r.update(ownerContinuityVerified=False),
                       lambda r:r['fresh']['windows'].pop('signedIn56Upgrade'),lambda r:r['fresh']['windows'].update(signedIn56Upgrade=T.file_pin('a')),lambda r:r.update(actualSignedIn56UpgradeVerified=False)):
            altered=copy.deepcopy(receipt);change(altered)
            with self.subTest(change=change),self.assertRaises(ValueError):W.fresh_native_owner(altered,native,upgrade,owner,account)


if __name__=='__main__':unittest.main()
