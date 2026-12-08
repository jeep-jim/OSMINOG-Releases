"""Synthetic final-readback refusal controls; no live release is exercised."""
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
    def test_exact_frozen65_readers_are_bound_not_historical64(self):
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(R.READER_COMMIT,'5f418418f90970effa8ad5b4288d21598de321c2')
        self.assertEqual(R.REVIEWER_COMMIT,'0edd90cfb1e352d18681e041f9414cd7e5330006')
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

    def test_fresh_raw_export_requires_all_owner_cases_and_actual_process_JSON(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pin,_=T.raw_fixture(root);members=pin['artifacts']['windows']['members']
            result=R.native_exports(members)
            owner={name for name in members if name.startswith('mouse65-native/owner/')}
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


if __name__=='__main__':unittest.main()
