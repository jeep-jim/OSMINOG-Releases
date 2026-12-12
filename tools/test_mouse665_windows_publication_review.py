"""Synthetic final-readback refusal controls; no live release is exercised."""
import base64
import copy
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest


def load(filename,name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


R=load('mouse665-windows-publication-review.py','public_review665')
T=load('test_mouse665_windows_review.py','source_review665_test_helpers')
P,H=T.P,T.H


class PublicationReviewRefusals(unittest.TestCase):
    def test_lossless_bounded_publication_metadata(self):
        reports = {name: {'path': name, 'proof': 'документ' * 512} for name in R.PACKED_REPORTS}
        reports['accepted-pin.json'] = {'identity': 'unchanged'}
        output = R.pack_reports(reports, H.canonical)
        self.assertEqual(set(output), set(reports))
        self.assertIs(output['accepted-pin.json'], reports['accepted-pin.json'])
        for name in R.PACKED_REPORTS:
            self.assertEqual(output[name]['encoding'], 'zlib+base64')
            raw = H.canonical(reports[name])
            self.assertEqual(R.original_record(output[name]), raw)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), output[name]['sha256'])
            encoded = output[name]['data']
            with self.assertRaises(ValueError):
                R.original_record(dict(output[name], data=encoded[:-4]))
        with self.assertRaisesRegex(ValueError, 'metadata exceeds bound'):
            R.pack_reports(reports, lambda obj: b'x' * (R.MAX_BYTES // 4 + 1))
        with self.assertRaises(KeyError):
            R.pack_reports({}, H.canonical)

    def test_exact_frozen65_readers_are_bound_not_historical64(self):
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(R.READER_COMMIT,'1da963916358e818b740129afaefd1516491d1f5')
        self.assertEqual(R.REVIEWER_COMMIT,'7fe87250594a5e3369c649c7271f736c444855e0')
        workflow=(root/'.github/workflows/review-mouse665-windows-publication.yml').read_text()
        self.assertIn('ref: '+R.READER_COMMIT,workflow)
        self.assertIn('ref: '+R.REVIEWER_COMMIT,workflow)
        for name,expected in (('tools/mouse665-windows-publish.py',R.PUBLISHER_SHA),('tools/mouse665-windows-site.py',R.SITE_SHA),
            ('.github/workflows/publish-mouse665-windows.yml',R.PUBLISHER_WORKFLOW_SHA),
            ('tools/mouse665-windows-source-review.py',R.SOURCE_REVIEW_HELPER_SHA),
            ('.github/workflows/review-mouse665-windows-source.yml',R.SOURCE_REVIEW_WORKFLOW_SHA),
            ('verify-mouse665-windows-publisher-proofs.py',R.WRAPPER_SHA)):
            self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),expected,name)
        self.assertEqual(R.INVENTORY_SHA,R.SOURCE_REVIEW_HELPER_SHA)

    def test_frozen_wrapper_loads_the_same_publisher_and_inventory_bytes(self):
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(T.W.PUBLISHER,('tools/mouse665-windows-publish.py',R.PUBLISHER_SHA))
        self.assertEqual(T.W.HELPER_SHA,R.INVENTORY_SHA)
        for name,expected in (T.W.PUBLISHER,('tools/mouse665-windows-source-review.py',T.W.HELPER_SHA)):
            _,raw=T.W.load_checked(root/name,expected,'review_chain_control')
            self.assertEqual(hashlib.sha256(raw).hexdigest(),expected)

    def test_fresh_raw_export_requires_all_owner_cases_and_actual_process_JSON(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,_=T.raw_fixture(root);members=pin['artifacts']['windows']['members']
            result=R.native_exports(members)
            owner={name for name in members if name.startswith('mouse65-native/owner/') and name.endswith('.json')}
            self.assertLessEqual(owner,result)
            self.assertIn('mouse65-native/owner/owner-write-observed.json',result)
            self.assertIn('mouse65-native/notebook/capture-preservation65.json',result)
            missing=copy.deepcopy(members);missing.pop('mouse65-native/notebook/capture-preservation65.json')
            with self.assertRaisesRegex(ValueError,'Mandatory native raw'):R.native_exports(missing)
            for name in ('owner-summary.json','account665-read.json','password65-read.json','mouse665-gestures.json'):
                altered=copy.deepcopy(members);altered.pop('mouse65-native/owner/'+name)
                with self.subTest(name=name),self.assertRaises(ValueError):R.native_exports(altered)
            self.assertEqual(R.ACCOUNT_UPGRADE_JSON,P.ACCOUNT_UPGRADE_JSON)
            for name in P.ACCOUNT_UPGRADE_JSON:
                relative='mouse65-native/upgrades/account56/'+name
                self.assertIn(relative,result)
                altered=copy.deepcopy(members);altered.pop(relative)
                with self.subTest(name=name),self.assertRaisesRegex(ValueError,'signed56'):R.native_exports(altered)

    def test_all_workspace_layout_and_system_menu_originals_are_required_for_source_and_fresh(self):
        for field,count in (('WORKSPACE_JSON',20),('WORKSPACE_MEMBERS',28),('NATIVE_MENU_JSON',8),('NATIVE_MENU_MEMBERS',28),
                            ('SYSTEM_MENU_JSON',1),('SYSTEM_MENU_MEMBERS',21)):
            self.assertEqual(getattr(R,field),getattr(P,field),field)
            self.assertEqual(len(getattr(R,field)),count,field)
        required={'mouse65-native/owner/'+name for name in P.WORKSPACE_MEMBERS}
        required|={'mouse65-native/'+name for name in P.NATIVE_MENU_MEMBERS}
        required|={'mouse65-native/owner/'+name for name in P.SYSTEM_MENU_MEMBERS}
        wanted={'mouse65-native/owner/'+name for name in P.WORKSPACE_JSON}
        wanted|={'mouse65-native/'+name for name in P.NATIVE_MENU_JSON}
        wanted|={'mouse65-native/owner/'+name for name in P.SYSTEM_MENU_JSON}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,raw=T.raw_fixture(root)
            for purpose in ('windows','windows-modern','fresh-windows'):
                source='windows' if purpose=='fresh-windows' else purpose
                members=pin['artifacts'][source]['members'];exported=R.native_exports(members)
                self.assertLessEqual(wanted,exported)
                self.assertTrue(all(name.endswith('.json') for name in exported))
                for name in sorted(required):
                    missing=copy.deepcopy(members);missing.pop(name)
                    with self.subTest(purpose=purpose,missing=name),self.assertRaisesRegex(ValueError,'All original (workspace continuation|native menu capture|system menu capture) files'):
                        R.native_exports(missing)
                # Fresh export uses the same raw_record boundary after the
                # unchanged native wrapper has accepted its whole ZIP bytes.
                for name in sorted(wanted):
                    record=R.raw_record(root/'proofs'/source/name)
                    self.assertEqual({key:record[key] for key in ('size','sha256')},members[name])
                    self.assertEqual(base64.b64decode(record['data'],validate=True),raw)

    def test_source_bundle_binds_exact_owner_bytes_and_real_persistent_service_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,_=T.raw_fixture(root);accepted={'verified':{'syntheticUnitFixture':True},'actualSignedIn56UpgradeVerified':True}
            P.write(root/'prepared.json',{'pass':True,'scope':'windows','source':P.binding(pin),'verified':accepted['verified']})
            P.write(root/'macos-anchor/verified-macos.json',{'anchor':pin['macosPublished']})
            policy={'ready':True,'connectionRequestsRequired':True,'avatarPresetsRequired':True,'persistentDeviceSessionsRequired':True,
                    'identity':{'persistentDeviceSessionsReady':True,'persistentDeviceSessionsVersion':1}}
            P.write(root/'public-services.json',policy)
            name='proofs/public-readiness/mouse65-public-readiness.json';P.write(root/name,policy)
            pin['artifacts']['public-readiness']['members']['mouse65-public-readiness.json']=P.identity(root/name)
            bundle=H.export_readbacks(P,root,pin);R.verify_source_bundle(P,bundle,pin,accepted)
            for name in ('proofs/windows/mouse65-native/notebook/capture-preservation65.json',
                         'proofs/windows-modern/mouse65-native/notebook/capture-preservation65.json',
                         'proofs/ui-contracts/capture-preservation65/summary.json',
                         'proofs/ui-contracts/start-page/start-ui.json'):
                altered=copy.deepcopy(bundle);altered['files'].pop(name)
                with self.subTest(missing=name),self.assertRaisesRegex(ValueError,'complete source raw'):
                    R.verify_source_bundle(P,altered,pin,accepted)
            altered=copy.deepcopy(bundle);altered['files'].pop('proofs/windows-modern/mouse65-native/owner/owner-write-observed.json')
            with self.assertRaisesRegex(ValueError,'complete source raw'):R.verify_source_bundle(P,altered,pin,accepted)
            altered=copy.deepcopy(bundle);altered['files'].pop('proofs/windows/mouse65-native/upgrades/account56/account-upgrade56-signed-write-observed.json')
            with self.assertRaisesRegex(ValueError,'complete source raw'):R.verify_source_bundle(P,altered,pin,accepted)
            with self.assertRaisesRegex(ValueError,'standalone signed56'):R.verify_source_bundle(P,bundle,pin,{**accepted,'actualSignedIn56UpgradeVerified':False})
            policy['identity']['persistentDeviceSessionsVersion']=True;P.write(root/'public-services.json',policy)
            # New hashes alone cannot make an invalid observed policy acceptable.
            altered=H.export_readbacks(P,root,pin)
            with self.assertRaisesRegex(ValueError,'persistent device-session'):R.verify_source_bundle(P,altered,pin,accepted)

    def test_all_new_source_json_cannot_be_omitted_or_replaced_with_rehashed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,raw=T.raw_fixture(root);accepted={'verified':{'syntheticUnitFixture':True},'actualSignedIn56UpgradeVerified':True}
            P.write(root/'prepared.json',{'pass':True,'scope':'windows','source':P.binding(pin),'verified':accepted['verified']})
            P.write(root/'macos-anchor/verified-macos.json',{'anchor':pin['macosPublished']})
            policy={'ready':True,'connectionRequestsRequired':True,'avatarPresetsRequired':True,'persistentDeviceSessionsRequired':True,
                    'identity':{'persistentDeviceSessionsReady':True,'persistentDeviceSessionsVersion':1}}
            P.write(root/'public-services.json',policy)
            path='proofs/public-readiness/mouse65-public-readiness.json';P.write(root/path,policy)
            pin['artifacts']['public-readiness']['members']['mouse65-public-readiness.json']=P.identity(root/path)
            bundle=H.export_readbacks(P,root,pin);R.verify_source_bundle(P,bundle,pin,accepted)
            wanted={'mouse65-native/owner/'+name for name in P.WORKSPACE_JSON}
            wanted|={'mouse65-native/'+name for name in P.NATIVE_MENU_JSON}
            wanted|={'mouse65-native/owner/'+name for name in P.SYSTEM_MENU_JSON}
            for purpose in ('windows','windows-modern'):
                for name in sorted(wanted):
                    relative='proofs/'+purpose+'/'+name
                    self.assertEqual(base64.b64decode(bundle['files'][relative]['data'],validate=True),raw)
                    omitted=copy.deepcopy(bundle);omitted['files'].pop(relative)
                    with self.subTest(purpose=purpose,name=name,mutation='missing'),self.assertRaisesRegex(ValueError,'complete source raw'):
                        R.verify_source_bundle(P,omitted,pin,accepted)
                    changed=copy.deepcopy(bundle);other=raw+b' '
                    changed['files'][relative]={**R.digest(other),'encoding':'base64','data':base64.b64encode(other).decode('ascii')}
                    with self.subTest(purpose=purpose,name=name,mutation='rehashed replacement'),self.assertRaisesRegex(ValueError,'Source raw export hash differs'):
                        R.verify_source_bundle(P,changed,pin,accepted)


if __name__=='__main__':unittest.main()
