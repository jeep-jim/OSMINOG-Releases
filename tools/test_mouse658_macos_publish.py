"""Synthetic refusal contracts only; no signing, CI, release or public network calls."""
import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = load('mouse658-macos-publish')
A = load('mouse658-android-publish')
F = load('test_mouse658_android_publish')


def mac_pin():
    value = json.loads(Path(__file__).with_name('mouse658-macos-pin.json').read_text())
    value.update(template=False, source='a' * 40, run=123, attempt=2, workflowSha256=hashlib.sha256(b'fixture workflow').hexdigest())
    for index, job in enumerate(value['jobs'].values(), 200):
        job['id'] = index
    for index, (key, item) in enumerate(value['artifacts'].items(), 300):
        item.update(id=index, size=100, sha256='b' * 64)
        item['name'] = M.KINDS['macos']['candidate'] if key == 'macos-candidate' else M.PROOF_NAMES[key] + str(value['attempt'])
    for record in value['files']['macos'].values():
        record.update(size=100, sha256='c' * 64)
    return value


class Mac58Refusals(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def configure(self, value):
        file = self.root / 'fixture-pin.json'
        file.write_text(json.dumps(value))
        return M.configure(file)

    def test_synthetic_templates_refuse_all_external_work(self):
        for module, name, value in ((M, 'mac-template.json', mac_pin()), (A, 'android-template.json', F.pin_value())):
            value['template'] = True
            path = self.root / name
            path.write_text(json.dumps(value))
            with patch.object(module.subprocess, 'run', side_effect=AssertionError('No external command allowed')) as command:
                with self.assertRaisesRegex(ValueError, 'template'):
                    module.configure(path)
                command.assert_not_called()

    def test_exact_mac_only_source_jobs_artifacts_and_packages_are_required(self):
        value = mac_pin()
        self.assertEqual(self.configure(value), value)
        self.assertEqual(set(M.scoped_kinds(value)), {'macos'})
        for mutate in (lambda v:v.update(scope='windows'), lambda v:v.update(source=None),
                       lambda v:v.update(workflowSha256=None), lambda v:v.update(physicalPhoneVerified=True),
                       lambda v:v['jobs'].pop('port-android-native'), lambda v:v['artifacts'].pop('android'),
                       lambda v:v['files']['macos'].pop('Mouse-Browser-6.0.58-mac-arm64.zip')):
            changed = copy.deepcopy(value)
            mutate(changed)
            with self.assertRaises(ValueError):
                self.configure(changed)

    def test_failed_or_still_running_source_workflow_cannot_publish(self):
        pin = mac_pin()
        run = {'id':pin['run'], 'run_attempt':pin['attempt'], 'head_sha':pin['source'], 'head_branch':pin['branch'],
               'path':M.SOURCE_WORKFLOW, 'event':'push', 'repository':{'full_name':M.SOURCE_REPO}, 'head_repository':{'full_name':M.SOURCE_REPO}}
        for state, conclusion in (('in_progress',None), ('completed','failure'), ('completed','cancelled')):
            with patch.object(M, 'api', return_value={**run, 'status':state, 'conclusion':conclusion}) as api:
                with self.assertRaises(ValueError):
                    M.source_provenance(pin)
                self.assertEqual(api.call_count,1)

    def test_source_workflow_is_bound_to_reviewed_exact_bytes(self):
        pin = mac_pin()
        run = {'id':pin['run'], 'run_attempt':pin['attempt'], 'head_sha':pin['source'], 'head_branch':pin['branch'],
               'path':M.SOURCE_WORKFLOW, 'event':'push', 'status':'completed', 'conclusion':'success',
               'repository':{'full_name':M.SOURCE_REPO}, 'head_repository':{'full_name':M.SOURCE_REPO}}
        workflow = {'type':'file','encoding':'base64','content':base64.b64encode(b'changed workflow').decode()}
        with patch.object(M,'api',side_effect=[run,workflow]) as api:
            with self.assertRaisesRegex(ValueError,'workflow bytes'):
                M.source_provenance(pin)
            self.assertEqual(api.call_count,2)

    def test_registry_reads_canonical_tree_identity_and_refuses_truncation(self):
        commit, tree = '1'*40, '2'*40
        leaves = [{'path':path, 'mode':'100644', 'type':'blob', 'sha':'3'*40} for path in M.PROTECTED_FEEDS]
        def result(endpoint, **kwargs):
            if endpoint.endswith('/git/ref/heads/main'):
                return {'ref':'refs/heads/main','object':{'type':'commit','sha':commit}}
            if endpoint.endswith('/git/commits/'+commit):
                return {'sha':commit,'tree':{'sha':tree}}
            self.assertTrue(endpoint.endswith('/git/trees/'+tree+'?recursive=1'))
            return {'sha':tree,'truncated':False,'tree':leaves}
        with patch.object(M,'api',side_effect=result):
            observed=M.registry_state()
        self.assertEqual(observed['tree'],tree)
        for malformed in ({'sha':commit,'truncated':False,'tree':leaves}, {'sha':tree,'truncated':True,'tree':leaves}):
            with patch.object(M,'api',side_effect=[{'ref':'refs/heads/main','object':{'type':'commit','sha':commit}},
                                                  {'sha':commit,'tree':{'sha':tree}},malformed]):
                with self.assertRaises(ValueError):M.registry_state()

    def test_only_mac_feed_can_change_including_modes_and_other_leaves(self):
        feed=M.KINDS['macos']['feed']
        before={'blobs':{feed:'1'*40,'unchanged':'2'*40},'leaves':{feed:['100644','blob','1'*40],'unchanged':['100644','blob','2'*40]}}
        after=copy.deepcopy(before)
        after['blobs'][feed]='3'*40;after['leaves'][feed]=['100644','blob','3'*40]
        M.check_registry_change(before,after,{feed:'3'*40},'macos')
        for mutate in (lambda v:v['leaves']['unchanged'].__setitem__(0,'100755'),
                       lambda v:v['blobs'].__setitem__('windows','4'*40),
                       lambda v:v['leaves'][feed].__setitem__(0,'100755')):
            changed=copy.deepcopy(after);mutate(changed)
            with self.assertRaises(ValueError):M.check_registry_change(before,changed,{feed:'3'*40},'macos')

    def test_old_feeds_and_assets_cannot_be_deleted_or_replaced(self):
        state={'blobs':{M.KINDS['macos']['feed']:M.KINDS['macos']['previousBlob'],**M.PROTECTED_BASELINE}}
        M.validate_previous_registry(state,mac_pin())
        for path in M.PROTECTED_BASELINE:
            changed=copy.deepcopy(state);changed['blobs'][path]='f'*40
            with self.assertRaises(ValueError):M.validate_previous_registry(changed,mac_pin())
        for module in (M,A):
            with patch.object(module.subprocess,'run',side_effect=AssertionError('No DELETE may reach gh')):
                with self.assertRaises(ValueError):module.api('repos/'+M.RELEASE_REPO+'/releases/1','DELETE')

    def test_android_requires_completed_mac_anchor_not_just_new_version(self):
        value=F.pin_value();path=self.root/'android-fixture-pin.json';path.write_text(json.dumps(value))
        A.configure(path)
        for mutation in (lambda v:v.update(macosPublished=None),lambda v:v['macosPublished']['website'].update(job=None),
                         lambda v:v['macosPublished'].update(source='f'*40),
                         lambda v:v['macosPublished']['website']['artifact'].update(name='mouse56-website-1')):
            changed=copy.deepcopy(value);mutation(changed);path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):A.configure(path)

    def test_port_flags_cannot_replace_all_eleven_raw_native_files(self):
        folder=self.root/'port';folder.mkdir();F.synthetic_port_setup(folder)
        observed=F.E.verify_port_setup(folder,F.E.DEBUG_PACKAGE)
        self.assertEqual(len(observed['portSetupEvidence']),11)
        raw=json.loads((folder/'port-setup-before-capture.json').read_text());raw['screenActionEnabled']=False
        (folder/'port-setup-before-capture.json').write_text(json.dumps(raw))
        with self.assertRaises(ValueError):F.E.verify_port_setup(folder,F.E.DEBUG_PACKAGE)

    def test_passive_mac_observer_guard_is_bound_to_new_owned_branch(self):
        observer=load('mouse658-macos-observe-native')
        environment={'CI':'true','GITHUB_ACTIONS':'true','RUNNER_OS':'macOS','GITHUB_REPOSITORY':M.RELEASE_REPO,
                     'GITHUB_REF':'refs/heads/'+M.BRANCH,'RUNNER_TEMP':str(self.root)}
        output=self.root/'macos-observation'
        self.assertEqual(observer.guarded_output(output,environment,'darwin'),output)
        for old in ('refs/heads/mouse/publish56-desktop','refs/heads/main'):
            with self.assertRaises(ValueError):observer.guarded_output(output,{**environment,'GITHUB_REF':old},'darwin')
        swift=Path(__file__).with_name('mouse658-macos-observer.swift').read_text()
        self.assertIn('"refs/heads/'+M.BRANCH+'"',swift)
        self.assertNotIn('publish56-desktop',swift)


if __name__ == '__main__':
    unittest.main()
