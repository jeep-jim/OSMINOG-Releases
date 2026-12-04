"""Synthetic refusal contracts only; no signing, CI, release or public network calls."""
import base64
import copy
from contextlib import ExitStack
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


M = load('mouse659-macos-publish')
A = load('mouse659-android-publish')
F = load('test_mouse659_android_publish')


def mac_pin():
    value = json.loads(Path(__file__).with_name('mouse659-macos-pin.json').read_text())
    value.update(template=False, source='a' * 40, run=123, attempt=2, workflowSha256=hashlib.sha256(b'fixture workflow').hexdigest())
    for index, job in enumerate(value['jobs'].values(), 200):
        job['id'] = index
    for index, (key, item) in enumerate(value['artifacts'].items(), 300):
        item.update(id=index, size=100, sha256='b' * 64)
        item['name'] = M.KINDS['macos']['candidate'] if key == 'macos-candidate' else M.PROOF_NAMES[key] + str(value['attempt'])
    for record in value['files']['macos'].values():
        record.update(size=100, sha256='c' * 64)
    return value


def source_fixture(pin, event):
    base = 'repos/' + M.SOURCE_REPO + '/actions'
    repository = {'full_name': M.SOURCE_REPO, 'id': 11}
    records = {f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}': {
        'id': pin['run'], 'run_attempt': pin['attempt'], 'head_sha': pin['source'],
        'head_branch': pin['branch'], 'path': M.SOURCE_WORKFLOW, 'event': event,
        'repository': repository, 'head_repository': repository, 'status': 'completed', 'conclusion': 'success'},
        f'repos/{M.SOURCE_REPO}/contents/{M.SOURCE_WORKFLOW}?ref={pin["source"]}': {
            'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(b'fixture workflow').decode()}}
    for job in pin['jobs'].values():
        records[f'{base}/jobs/{job["id"]}'] = {
            'id': job['id'], 'name': job['name'], 'labels': [job['runner']],
            'run_id': pin['run'], 'run_attempt': pin['attempt'], 'head_sha': pin['source'],
            'status': 'completed', 'conclusion': 'success',
            'started_at': '2026-12-04T00:00:00Z', 'completed_at': '2026-12-04T00:02:00Z'}
    for item in pin['artifacts'].values():
        records[f'{base}/artifacts/{item["id"]}'] = {
            'id': item['id'], 'name': item['name'], 'expired': False,
            'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'],
            'workflow_run': {'id': pin['run'], 'head_sha': pin['source'], 'repository_id': 11, 'head_repository_id': 11},
            'created_at': '2026-12-04T00:00:30Z', 'updated_at': '2026-12-04T00:01:00Z'}
    return records


class Mac59Refusals(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def configure(self, value):
        file = self.root / 'fixture-pin.json'
        file.write_text(json.dumps(value))
        return M.configure(file)

    def test_connection_readiness_is_required_before_preparation_and_publication(self):
        pin = mac_pin()
        pin['artifacts'] = {}
        def unavailable(arguments, **options):
            self.assertIn('--require-ready', arguments)
            self.assertIn('--require-connections', arguments)
            self.assertIn('--require-avatars', arguments)
            self.assertIs(options['check'], True)
            raise RuntimeError('Owned connection-readiness refusal fixture')
        with ExitStack() as stack:
            for name in ('verify_checkout', 'source_provenance', 'verify_prepared',
                         'read_publisher_artifact', 'native_verify', 'avatar_verify', 'upgrade_verify'):
                stack.enter_context(patch.object(M, name, return_value={}))
            stack.enter_context(patch.object(M, 'publisher_identity', return_value='f' * 40))
            stack.enter_context(patch.dict(M.os.environ, {'GITHUB_RUN_ID': '10', 'GITHUB_RUN_ATTEMPT': '1'}))
            launch = stack.enter_context(patch.object(M.subprocess, 'run', side_effect=unavailable))
            registry = stack.enter_context(patch.object(M, 'registry_state', side_effect=AssertionError('No registry work allowed')))
            network = stack.enter_context(patch.object(M, 'api', side_effect=AssertionError('No release work allowed')))
            with self.assertRaisesRegex(RuntimeError, 'readiness refusal'):
                M.prepare(self.root / 'prepare', self.root / 'source', pin)
            with self.assertRaisesRegex(RuntimeError, 'readiness refusal'):
                M.publish(self.root / 'publish', self.root / 'source', pin, 1, 2, None)
            self.assertEqual(launch.call_count, 2)
            registry.assert_not_called()
            network.assert_not_called()
            self.assertFalse(M.read(self.root / 'publish' / 'receipt.json')['pass'])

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
                       lambda v:v['jobs'].pop('tv-contracts'), lambda v:v['artifacts'].pop('macos'),
                       lambda v:v['files']['macos'].pop('Mouse-Browser-6.0.59-mac-arm64.zip')):
            changed = copy.deepcopy(value)
            mutate(changed)
            with self.assertRaises(ValueError):
                self.configure(changed)

    def test_avatar_source_branch_is_exact_and_publisher_branch_is_unchanged(self):
        value = mac_pin()
        self.assertEqual(value['branch'], 'mouse/home-avatar-collection')
        self.assertEqual(M.BRANCH, 'mouse/publish59-tv-only')
        for branch in ('main', 'mouse/tv59-remote-desktop-off', 'mouse/publish59-tv-only'):
            with self.subTest(branch=branch), self.assertRaises(ValueError):
                self.configure({**value, 'branch': branch})

    def test_avatar_reader_binds_source_and_publisher_execution_without_environment_overrides(self):
        pin = mac_pin()
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse659-avatar-native.py').write_text(
            'import json\n'
            'def verify(output, package, tree, source, execution):\n'
            '    report=json.loads((output/"avatar-summary.json").read_text())\n'
            '    if report["source"]!=source or report["execution"]!=execution or report.get("passed") is not True:\n'
            '        raise ValueError("Synthetic source avatar reader refused incomplete evidence")\n'
            '    (output/"reader-called.json").write_text(json.dumps({"source":source,"execution":execution}))\n')
        proof = self.root / 'avatars'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        execution = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        with patch.object(M, 'verify_checkout', return_value=tree) as checkout:
            for expected in (source, execution):
                M.write(proof / 'avatar-summary.json', {'source': source, 'execution': expected, 'passed': True})
                result = M.avatar_verify(tree, proof, self.root / 'candidate.dmg', pin, expected)
                self.assertEqual(result, M.identity(proof / 'avatar-summary.json'))
                self.assertEqual(M.read(proof / 'reader-called.json'), {'source': source, 'execution': expected})
            with self.assertRaisesRegex(ValueError, 'another execution'):
                M.avatar_verify(tree, proof, self.root / 'candidate.dmg', pin, source)
            M.write(proof / 'avatar-summary.json', {'source': source, 'execution': execution, 'passed': False})
            with self.assertRaisesRegex(ValueError, 'reader refused'):
                M.avatar_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
            self.assertEqual(checkout.call_count, 4)

    def test_preparation_cannot_omit_avatar_proof_even_when_old_native_and_upgrade_pass(self):
        pin = mac_pin(); output = self.root / 'prepared'; output.mkdir()
        M.write(output / 'reviewed-pin.json', pin)
        with patch.object(M, 'verify_checkout', return_value=self.root), patch.object(M, 'verify_candidate'), \
             patch.object(M, 'native_verify', return_value={'passed': True}), patch.object(M, 'upgrade_verify', return_value={'passed': True}):
            with self.assertRaises(FileNotFoundError):
                M.verify_prepared(output, self.root, pin)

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

    def test_only_push_or_manual_dispatch_may_supply_complete_exact_source_evidence(self):
        pin = mac_pin()
        for event in ('push', 'workflow_dispatch'):
            records = source_fixture(pin, event)
            with self.subTest(event=event), patch.object(M, 'api', side_effect=records.__getitem__) as api:
                proof = M.source_provenance(pin)
                self.assertEqual(proof['run']['event'], event)
                self.assertEqual(set(proof['jobs']), set(pin['jobs']))
                self.assertEqual(set(proof['artifacts']), set(pin['artifacts']))
                self.assertEqual(api.call_count, len(records))
        for event in ('pull_request', 'pull_request_target', 'workflow_run', 'schedule', 'repository_dispatch'):
            records = source_fixture(pin, event)
            with self.subTest(event=event), patch.object(M, 'api', side_effect=records.__getitem__) as api:
                with self.assertRaisesRegex(ValueError, 'Source run identity'):
                    M.source_provenance(pin)
                self.assertEqual(api.call_count, 1)

    def test_manual_dispatch_preserves_exact_commit_branch_job_and_artifact_attempt_checks(self):
        pin = mac_pin()
        base = 'repos/' + M.SOURCE_REPO + '/actions'
        run_key = f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}'
        job_key = f'{base}/jobs/{pin["jobs"]["mouse-arm64"]["id"]}'
        artifact_key = f'{base}/artifacts/{pin["artifacts"]["macos"]["id"]}'
        for key, field, value in (
                (run_key, 'head_sha', 'f' * 40), (run_key, 'head_branch', 'main'),
                (run_key, 'path', '.github/workflows/unreviewed.yml'),
                (job_key, 'head_sha', 'f' * 40), (job_key, 'run_attempt', pin['attempt'] + 1),
                (job_key, 'conclusion', 'skipped'), (artifact_key, 'created_at', '2026-12-03T23:59:00Z')):
            records = source_fixture(pin, 'workflow_dispatch')
            records[key][field] = value
            with self.subTest(field=field, value=value), patch.object(M, 'api', side_effect=records.__getitem__):
                with self.assertRaises(ValueError):
                    M.source_provenance(pin)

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

    def test_passive_mac_observer_guard_is_bound_to_new_owned_branch(self):
        observer=load('mouse659-macos-observe-native')
        environment={'CI':'true','GITHUB_ACTIONS':'true','RUNNER_OS':'macOS','GITHUB_REPOSITORY':M.RELEASE_REPO,
                     'GITHUB_REF':'refs/heads/'+M.BRANCH,'RUNNER_TEMP':str(self.root)}
        output=self.root/'macos-observation'
        self.assertEqual(observer.guarded_output(output,environment,'darwin'),output)
        for old in ('refs/heads/mouse/publish56-desktop','refs/heads/main'):
            with self.assertRaises(ValueError):observer.guarded_output(output,{**environment,'GITHUB_REF':old},'darwin')
        swift=Path(__file__).with_name('mouse659-macos-observer.swift').read_text()
        self.assertIn('"refs/heads/'+M.BRANCH+'"',swift)
        self.assertNotIn('publish56-desktop',swift)


if __name__ == '__main__':
    unittest.main()
