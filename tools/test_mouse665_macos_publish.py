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
import zipfile


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = load('mouse665-macos-publish')



def mac_pin():
    # Explicit synthetic fixture: never borrow real artifact identities or
    # readiness from the reviewed publication pin.
    value = json.loads(Path(__file__).with_name('mouse665-macos-pin.json').read_text())
    value.update(template=False, readiness='READY', source='a' * 40, run=123, attempt=2,
                 workflowSha256=hashlib.sha256(b'fixture workflow').hexdigest())
    value['jobs'] = {key: {'id': index, 'name': name,
                           'runner': 'macos-26' if key == 'mouse-arm64' else 'ubuntu-24.04'}
                     for index, (key, name) in enumerate(M.JOB_NAMES.items(), 200)}
    value['files'] = {'macos': {name: {'size': 100, 'sha256': 'c' * 64}
                     for name in (M.KINDS['macos']['package'], 'Mouse-Browser-6.0.65-mac-arm64.zip',
                                  'mouse-build.json', 'SHA256SUMS')}}
    value['artifacts'] = {}
    for index, key in enumerate(('macos-candidate', 'macos', 'ui-contracts', 'public-readiness'), 300):
        candidate = key == 'macos-candidate'
        kind = 'macos' if candidate else key
        value['artifacts'][key] = {'id': index, 'size': 100, 'sha256': 'b' * 64,
            'name': M.KINDS['macos']['candidate'] if candidate else M.PROOF_NAMES[key] + str(value['attempt']),
            'job': M.ARTIFACT_JOBS[kind],
            'members': copy.deepcopy(value['files']['macos']) if candidate else
                       {name: {'size': 1, 'sha256': 'd' * 64} for name in M.REQUIRED_PROOF_MEMBERS[key]}}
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


def workspace_restore_fixture(directory, source, execution):
    """Synthetic transport inputs; the exact source reader owns native acceptance."""
    for name in M.WORKSPACE_RESTORE_RAW:
        if name.endswith('.json'): M.write(directory / name, {'synthetic': True, 'source': source, 'execution': execution})
        else: (directory / name).write_bytes(b'Synthetic transport-only fixture; not native evidence.\n')
    return {'pid': 101, 'exitCode': 0, 'flag': '--mouse-665-owner-read', 'phases': ['b', 'return-a', 'restored-a'],
            'observedPids': {'b': 101, 'return-a': 102, 'restored-a': 103}, 'elapsedMs': 500,
            'log': 'workspace65-native.log', 'logSha256': M.sha(directory / 'workspace65-native.log')}


class Mac65Refusals(unittest.TestCase):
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
            self.assertIn('--require-persistent-device-sessions', arguments)
            self.assertIs(options['check'], True)
            raise RuntimeError('Owned connection-readiness refusal fixture')
        with ExitStack() as stack:
            for name in ('verify_checkout', 'source_provenance', 'verify_prepared',
                         'read_publisher_artifact', 'native_verify', 'avatar_verify', 'notebook_verify', 'documents_verify', 'owner_verify', 'account_upgrade_verify', 'upgrade_verify'):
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

    def test_mac65_requires_capture_preservation_and_start_raw_proofs_in_addition_to_retained_gates(self):
        required = {
            'macos': ('mouse65-notebook/tools64-capture.json', 'mouse65-notebook/tools64-controls.json',
                      'mouse65-notebook/capture-preservation65.json'),
            'ui-contracts': ('capture64/summary.json', 'room-raster/chrome-edges-raster.json',
                             'capture-preservation65/summary.json', 'start-page/start-ui.json'),
        }
        complete = mac_pin()
        self.assertEqual(self.configure(complete), complete)
        for artifact, members in required.items():
            for member in members:
                with self.subTest(artifact=artifact, missing=member):
                    incomplete = copy.deepcopy(complete)
                    del incomplete['artifacts'][artifact]['members'][member]
                    with self.assertRaisesRegex(ValueError, 'Required raw source proof members missing'):
                        self.configure(incomplete)

    def test_not_ready_template_refuses_all_external_work_even_when_template_flag_is_cleared(self):
        checked_in = M.read(Path(__file__).with_name('mouse665-macos-pin.json'))
        checked_in.update(template=True, readiness='NOT_READY')
        for value in (checked_in, {**mac_pin(), 'template': True}, {**mac_pin(), 'readiness': 'NOT_READY'}):
            path = self.root / 'template.json'
            M.write(path, value)
            with patch.object(M.subprocess, 'run', side_effect=AssertionError('No external command allowed')) as command, \
                 patch.object(M, 'api', side_effect=AssertionError('No network allowed')) as network:
                with self.assertRaisesRegex(ValueError, 'NOT_READY'):
                    M.configure(path)
                for action in (lambda:M.prepare(self.root/'prepare', self.root/'source', value),
                               lambda:M.publish(self.root/'publish', self.root/'source', value, 1, 2, None)):
                    with self.assertRaisesRegex(ValueError, 'NOT_READY'):
                        action()
                command.assert_not_called(); network.assert_not_called()
        self.assertFalse((self.root / 'prepare').exists())
        self.assertFalse((self.root / 'publish').exists())

    def test_exact_mac_only_source_jobs_artifacts_and_packages_are_required(self):
        value = mac_pin()
        self.assertEqual(self.configure(value), value)
        self.assertEqual(set(M.scoped_kinds(value)), {'macos'})
        for mutate in (lambda v:v.update(scope='windows'), lambda v:v.update(source=None),
                       lambda v:v.update(workflowSha256=None), lambda v:v.update(physicalPhoneVerified=True),
                       lambda v:v['artifacts']['macos'].update(members={}), lambda v:v.update(readiness=True),
                       lambda v:v['jobs'].pop('tv-contracts'), lambda v:v['artifacts'].pop('macos'),
                       lambda v:v['files']['macos'].pop('Mouse-Browser-6.0.65-mac-arm64.zip')):
            changed = copy.deepcopy(value)
            mutate(changed)
            with self.assertRaises(ValueError):
                self.configure(changed)

    def test_accepted_source_and_publisher_branches_are_exact(self):
        value = mac_pin()
        self.assertEqual(value['branch'], 'mouse/macos65-session-continuity')
        self.assertEqual(M.BRANCH, 'mouse/publish65-macos-session')
        for branch in ('main', 'mouse/tv59-remote-desktop-off', 'mouse/home-avatar-collection', 'mouse/publish65-macos-session'):
            with self.subTest(branch=branch), self.assertRaises(ValueError):
                self.configure({**value, 'branch': branch})

    def test_every_source_archive_and_member_is_pinned_without_reusing_an_artifact(self):
        value = mac_pin()
        self.assertEqual(set(value['artifacts']), {'macos-candidate', 'macos', 'ui-contracts', 'public-readiness'})
        for mutate in (
                lambda v:v['artifacts'].pop('ui-contracts'),
                lambda v:v['artifacts'].pop('public-readiness'),
                lambda v:v['artifacts']['ui-contracts'].update(id=v['artifacts']['macos']['id']),
                lambda v:v['artifacts']['ui-contracts'].update(job='mouse-arm64'),
                lambda v:v['artifacts']['macos']['members'].pop('mouse65-native/summary.json'),
                lambda v:v['artifacts']['macos-candidate']['members'][M.KINDS['macos']['package']].update(sha256='0' * 64)):
            changed = copy.deepcopy(value); mutate(changed)
            with self.assertRaises(ValueError):
                self.configure(changed)
        zero = {'empty.log': {'size': 0, 'sha256': hashlib.sha256(b'').hexdigest()}}
        M.validate_member_map(zero)
        for members in ({}, {'../escape': zero['empty.log']}, {'A': zero['empty.log'], 'a': zero['empty.log']},
                        {'a': {'size': True, 'sha256': '0' * 64}}, {'a': {'size': 1, 'sha256': '0' * 64, 'extra': True}},
                        {'a': {'size': 1024**3 + 1, 'sha256': '0' * 64}}):
            with self.assertRaises(ValueError):
                M.validate_member_map(members)

    def test_prepared_source_members_are_rehashed_and_closed_after_staging(self):
        directory = self.root / 'expanded'; directory.mkdir()
        raw = directory / 'raw.json'; raw.write_bytes(b'original raw proof')
        empty = directory / 'empty.log'; empty.write_bytes(b'')
        members = {'raw.json': M.identity(raw), 'empty.log': M.identity(empty)}
        M.verify_member_tree(directory, members)
        raw.write_bytes(b'changed raw proof')
        with self.assertRaisesRegex(ValueError, 'exact bytes differ'):
            M.verify_member_tree(directory, members)
        raw.write_bytes(b'original raw proof')
        extra = directory / 'extra'; extra.write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'exact bytes differ'):
            M.verify_member_tree(directory, members)
        extra.unlink(); extra.symlink_to(raw)
        with self.assertRaisesRegex(ValueError, 'symbolic link'):
            M.verify_member_tree(directory, members)

    def test_source_archive_refuses_traversal_duplicate_names_symlinks_and_wrong_member_hash(self):
        expected = {'raw.json': {'size': 3, 'sha256': hashlib.sha256(b'raw').hexdigest()}}
        cases = [('traversal', [('../outside', b'raw')]), ('duplicate-case', [('raw.json', b'raw'), ('RAW.json', b'raw')])]
        linked = zipfile.ZipInfo('raw.json'); linked.create_system = 3; linked.external_attr = 0o120777 << 16
        cases.append(('symlink', [(linked, b'raw')]))
        cases.append(('wrong-hash', [('raw.json', b'bad')]))
        for name, entries in cases:
            archive = self.root / (name + '.zip')
            with zipfile.ZipFile(archive, 'x') as bundle:
                for member, raw in entries:
                    bundle.writestr(member, raw)
            with self.subTest(case=name), self.assertRaises(ValueError):
                M.extract(archive, self.root / name, expected)
        self.assertFalse((self.root / 'outside').exists())

    def test_auxiliary_proofs_bind_all_mac65_room_sources_and_persistent_public_sessions(self):
        tree = self.root / 'source'; files = tree / 'desktop/mouse'; files.mkdir(parents=True)
        hashes = {}
        for name in ('browser.js', 'room-tabs.js', 'room-tabs.css', 'index.html', 'mouse-613-ui.js',
                     'mouse-613.css', 'mac-workspace-polish.css', 'browser.css', 'chrome-glass.css', 'layout.js', 'mac-polish.css'):
            (files / name).write_text('owned synthetic ' + name)
            hashes[name] = M.sha(files / name)
        proofs = self.root / 'proofs'; ui = proofs / 'ui-contracts'
        room = {'pass': True, 'pageErrors': [], 'sourceHashes': hashes}
        M.write(ui / 'room-tabs/summary.json', room)
        M.write(ui / 'ui/summary.json', {'version': '6.0.65', 'passed': 11})
        M.write(ui / 'avatars/avatar-ui-result.json', {'passed': True, 'errors': []})
        M.write(ui / 'room-raster/room-surface-raster.json', {'pass': True})
        ready = {'ready': True, 'connectionRequestsRequired': True, 'avatarPresetsRequired': True, 'persistentDeviceSessionsRequired': True, 'identity': {'persistentDeviceSessionsReady': True, 'persistentDeviceSessionsVersion': 1}}
        M.write(proofs / 'public-readiness/mouse65-public-readiness.json', ready)
        with patch.object(M, 'renderer_verify', return_value={'fixture': True}) as renderer:
            self.assertEqual(set(M.verify_auxiliary_proofs(proofs, tree, mac_pin())),
                             {'roomTabs', 'settingsAndFlash', 'avatars', 'roomRaster', 'publicReadiness', 'renderer'})
            renderer.assert_called_once_with(tree, ui, mac_pin())
        # The source producer and reader both bind eleven files. Preserve the
        # closed inventory and each byte digest, including its added Mac CSS.
        for label, observed, error in (
            ('stale-ten', {name: digest for name, digest in hashes.items() if name != 'mac-polish.css'}, 'source hashes are incomplete'),
            ('missing-existing', {name: digest for name, digest in hashes.items() if name != 'browser.js'}, 'source hashes are incomplete'),
            ('unknown', {**hashes, 'unreviewed.css': 'a' * 64}, 'source hashes are incomplete'),
            ('wrong-mac-css-digest', {**hashes, 'mac-polish.css': '0' * 64}, 'different source bytes'),
        ):
            M.write(ui / 'room-tabs/summary.json', {**room, 'sourceHashes': observed})
            with self.subTest(source_hashes=label), patch.object(M, 'renderer_verify', return_value={'fixture': True}) as renderer:
                with self.assertRaisesRegex(ValueError, error):
                    M.verify_auxiliary_proofs(proofs, tree, mac_pin())
                renderer.assert_not_called()
        M.write(ui / 'room-tabs/summary.json', room)
        (files / 'room-tabs.js').write_text('changed source')
        with self.assertRaisesRegex(ValueError, 'different source bytes'):
            M.verify_auxiliary_proofs(proofs, tree, mac_pin())
        (files / 'room-tabs.js').write_text('owned synthetic room-tabs.js')
        M.write(ui / 'ui/summary.json', {'version': '6.0.62', 'passed': 11})
        with self.assertRaisesRegex(ValueError, 'Settings/Flash'):
            M.verify_auxiliary_proofs(proofs, tree, mac_pin())
        M.write(ui / 'ui/summary.json', {'version': '6.0.65', 'passed': 11})
        M.write(proofs / 'public-readiness/mouse65-public-readiness.json', {**ready, 'ready': False})
        with self.assertRaisesRegex(ValueError, 'public source readiness'):
            M.verify_auxiliary_proofs(proofs, tree, mac_pin())
        for observed in (None, False, True, '1', 0, 2, 1.0):
            changed = {**ready, 'identity': {**ready['identity'], 'persistentDeviceSessionsVersion': observed}}
            M.write(proofs / 'public-readiness/mouse65-public-readiness.json', changed)
            with self.subTest(capability=observed), self.assertRaisesRegex(ValueError, 'persistent device-session'):
                M.verify_auxiliary_proofs(proofs, tree, mac_pin())
        for field in ('persistentDeviceSessionsRequired', 'persistentDeviceSessionsReady'):
            changed = copy.deepcopy(ready)
            (changed['identity'] if field.endswith('Ready') else changed)[field] = False
            M.write(proofs / 'public-readiness/mouse65-public-readiness.json', changed)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'persistent device-session'):
                M.verify_auxiliary_proofs(proofs, tree, mac_pin())

    def test_avatar_reader_binds_source_and_publisher_execution_without_environment_overrides(self):
        pin = mac_pin()
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse665-avatar-native.py').write_text(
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

    def test_notebook_reader_binds_source_and_publisher_execution_without_environment_overrides(self):
        pin = mac_pin()
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse665-notebook-native.py').write_text(
            'import json\n'
            'def verify(output, package, tree, source, execution):\n'
            '    report=json.loads((output/"notebook-summary.json").read_text())\n'
            '    if report["source"]!=source or report["execution"]!=execution or report.get("passed") is not True:\n'
            '        raise ValueError("Synthetic source notebook reader refused incomplete evidence")\n'
            '    capture=json.loads((output/"capture-preservation65.json").read_text())\n'
            '    if capture["source"]!=source or capture["execution"]!=execution:\n'
            '        raise ValueError("Synthetic source capture reader refused foreign evidence")\n'
            '    (output/"reader-called.json").write_text(json.dumps({"source":source,"execution":execution}))\n')
        proof = self.root / 'notebooks'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        execution = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        with patch.object(M, 'verify_checkout', return_value=tree) as checkout:
            for expected in (source, execution):
                M.write(proof / 'notebook-summary.json', {'source': source, 'execution': expected, 'passed': True})
                M.write(proof / 'capture-preservation65.json', {'source': source, 'execution': expected})
                result = M.notebook_verify(tree, proof, self.root / 'candidate.dmg', pin, expected)
                self.assertEqual(result, M.identity(proof / 'notebook-summary.json'))
                self.assertEqual(M.read(proof / 'reader-called.json'), {'source': source, 'execution': expected})
            with self.assertRaisesRegex(ValueError, 'another execution'):
                M.notebook_verify(tree, proof, self.root / 'candidate.dmg', pin, source)
            for field, value in (('source', execution), ('execution', source)):
                capture = {'source': source, 'execution': execution}
                capture[field] = value
                M.write(proof / 'capture-preservation65.json', capture)
                with self.assertRaisesRegex(ValueError, 'capture reader refused'):
                    M.notebook_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
            M.write(proof / 'capture-preservation65.json', {'source': source, 'execution': execution})
            M.write(proof / 'notebook-summary.json', {'source': source, 'execution': execution, 'passed': False})
            with self.assertRaisesRegex(ValueError, 'reader refused'):
                M.notebook_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
            self.assertEqual(checkout.call_count, 6)

    def test_source_and_fresh_notebook_refuse_absent_capture_receipt_before_source_reader(self):
        pin = mac_pin(); tree = self.root / 'source'; tree.mkdir()
        proof = self.root / 'notebooks'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        publisher = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        with patch.object(M, 'verify_checkout', return_value=tree):
            for execution in (source, publisher):
                M.write(proof / 'notebook-summary.json', {'source': source, 'execution': execution})
                with self.assertRaisesRegex(ValueError, 'Mandatory Mac65 raw receipt'):
                    M.notebook_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)

    def test_renderer_receipts_are_required_and_delegated_to_exact_source_reader(self):
        pin = mac_pin(); tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse665-renderer-evidence.py').write_text(
            'import json\n'
            'def verify(output, tree, source):\n'
            '    names=("capture-preservation65/summary.json","start-page/start-ui.json")\n'
            '    rows=[json.loads((output/name).read_text()) for name in names]\n'
            '    if any(row["source"]!=source for row in rows):\n'
            '        raise ValueError("Synthetic pinned renderer reader refused foreign raw receipt")\n'
            '    return {"source":source,"rawReceiptsRead":len(rows)}\n')
        proof = self.root / 'renderer'
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        names = ('capture-preservation65/summary.json', 'start-page/start-ui.json')
        for name in names:
            (proof / name).parent.mkdir(parents=True, exist_ok=True)
            M.write(proof / name, {'source': source})
        with patch.object(M, 'verify_checkout', return_value=tree):
            self.assertEqual(M.renderer_verify(tree, proof, pin), {'source': source, 'rawReceiptsRead': 2})
            for name in names:
                (proof / name).unlink()
                with self.assertRaisesRegex(ValueError, 'Mandatory Mac65 raw receipt'):
                    M.renderer_verify(tree, proof, pin)
                M.write(proof / name, {'source': {'sha': 'e' * 40, 'runId': '1', 'attempt': '1'}})
                with self.assertRaisesRegex(ValueError, 'pinned renderer reader refused'):
                    M.renderer_verify(tree, proof, pin)
                M.write(proof / name, {'source': source})

    def test_documents_reader_binds_source_and_publisher_execution_without_environment_overrides(self):
        pin = mac_pin()
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse665-documents-native.py').write_text(
            'import json\n'
            'def verify(output, package, tree, source, execution):\n'
            '    report=json.loads((output/"documents-summary.json").read_text())\n'
            '    if report["source"]!=source or report["execution"]!=execution or report.get("passed") is not True:\n'
            '        raise ValueError("Synthetic source documents reader refused incomplete evidence")\n'
            '    (output/"reader-called.json").write_text(json.dumps({"source":source,"execution":execution}))\n')
        proof = self.root / 'documentss'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        execution = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        with patch.object(M, 'verify_checkout', return_value=tree) as checkout:
            for expected in (source, execution):
                M.write(proof / 'documents-summary.json', {'source': source, 'execution': expected, 'passed': True})
                result = M.documents_verify(tree, proof, self.root / 'candidate.dmg', pin, expected)
                self.assertEqual(result, M.identity(proof / 'documents-summary.json'))
                self.assertEqual(M.read(proof / 'reader-called.json'), {'source': source, 'execution': expected})
            with self.assertRaisesRegex(ValueError, 'another execution'):
                M.documents_verify(tree, proof, self.root / 'candidate.dmg', pin, source)
            M.write(proof / 'documents-summary.json', {'source': source, 'execution': execution, 'passed': False})
            with self.assertRaisesRegex(ValueError, 'reader refused'):
                M.documents_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
            self.assertEqual(checkout.call_count, 4)

    def test_owner_reader_binds_source_and_publisher_execution_without_environment_overrides(self):
        pin = mac_pin()
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse665-owner-native.py').write_text(
            'import json\n'
            'def verify(output, package, tree, source, execution):\n'
            '    report=json.loads((output/"owner-summary.json").read_text())\n'
            '    if report["source"]!=source or report["execution"]!=execution or report.get("passed") is not True:\n'
            '        raise ValueError("Synthetic source owner reader refused incomplete evidence")\n'
            '    for phase in ("b", "return-a", "restored-a"):\n'
            '        raw=json.loads((output/("workspace65-"+phase+".json")).read_text())\n'
            '        if raw["source"]!=source or raw["execution"]!=execution:\n'
            '            raise ValueError("Synthetic source owner reader refused foreign restore evidence")\n'
            '    (output/"reader-called.json").write_text(json.dumps({"source":source,"execution":execution}))\n'
            '    return report\n')
        proof = self.root / 'owners'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        execution = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        with patch.object(M, 'verify_checkout', return_value=tree) as checkout:
            for expected in (source, execution):
                chain = workspace_restore_fixture(proof, source, expected)
                M.write(proof / 'owner-summary.json', {'source': source, 'execution': expected, 'passed': True, 'workspaceRestore': chain})
                result = M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin, expected)
                self.assertEqual(result, M.identity(proof / 'owner-summary.json'))
                self.assertEqual(M.read(proof / 'reader-called.json'), {'source': source, 'execution': expected})
            with self.assertRaisesRegex(ValueError, 'another execution'):
                M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin, source)
            M.write(proof / 'owner-summary.json', {'source': source, 'execution': execution, 'passed': False, 'workspaceRestore': chain})
            with self.assertRaisesRegex(ValueError, 'reader refused'):
                M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
            self.assertEqual(checkout.call_count, 4)
            for key in ('source', 'execution'):
                workspace_restore_fixture(proof, source, execution)
                M.write(proof / 'owner-summary.json', {'source': source, 'execution': execution, 'passed': True, 'workspaceRestore': chain})
                raw = M.read(proof / 'workspace65-return-a.json'); raw[key] = {**raw[key], 'sha': '9' * 40}
                M.write(proof / 'workspace65-return-a.json', raw)
                with self.subTest(foreign=key), self.assertRaisesRegex(ValueError, 'foreign restore evidence'):
                    M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)

    def test_explicit_workspace_restore_raw_members_cannot_be_omitted_from_source_pin(self):
        pin = mac_pin()
        self.assertEqual(len(M.WORKSPACE_RESTORE_RAW), 24)
        for name in M.WORKSPACE_RESTORE_RAW:
            altered = copy.deepcopy(pin); del altered['artifacts']['macos']['members']['mouse65-owner/' + name]
            with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'Required raw source proof members missing'):
                self.configure(altered)

    def test_source_and_fresh_owner_require_every_restore_raw_member_before_reader(self):
        pin = mac_pin(); tree = self.root / 'source'; proof = self.root / 'owner'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        for execution in (source, {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}):
            chain = workspace_restore_fixture(proof, source, execution)
            M.write(proof / 'owner-summary.json', {'source': source, 'execution': execution, 'passed': True, 'workspaceRestore': chain})
            for name in M.WORKSPACE_RESTORE_RAW:
                file = proof / name; original = file.read_bytes(); file.unlink()
                with self.subTest(execution=execution, missing=name), patch.object(M, 'verify_checkout', return_value=tree), \
                     patch.object(M.importlib.util, 'spec_from_file_location') as reader:
                    with self.assertRaisesRegex(ValueError, 'Mandatory Mac65 raw receipt missing'):
                        M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
                    reader.assert_not_called()
                file.write_bytes(original)

    def test_workspace_restore_summary_requires_complete_distinct_observed_processes_and_log(self):
        pin = mac_pin(); tree = self.root / 'source'; proof = self.root / 'owner'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        chain = workspace_restore_fixture(proof, source, source)
        changes = [lambda row: row.pop('workspaceRestore'), lambda row: row.update(workspaceRestore=None),
                   lambda row: row['workspaceRestore'].update(phases=['b', 'restored-a', 'return-a']),
                   lambda row: row['workspaceRestore']['observedPids'].update(**{'return-a': 101}),
                   lambda row: row['workspaceRestore']['observedPids'].update(b=True),
                   lambda row: row['workspaceRestore'].update(pid=101.0), lambda row: row['workspaceRestore'].update(exitCode=False),
                   lambda row: row['workspaceRestore'].update(logSha256='0' * 64)]
        for index, change in enumerate(changes):
            report = {'source': source, 'execution': source, 'passed': True, 'workspaceRestore': copy.deepcopy(chain)}; change(report)
            M.write(proof / 'owner-summary.json', report)
            with self.subTest(mutation=index), patch.object(M, 'verify_checkout', return_value=tree), \
                 patch.object(M.importlib.util, 'spec_from_file_location') as reader:
                with self.assertRaisesRegex(ValueError, 'Complete installed A/B/A workspace restore chain required'):
                    M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin)
                reader.assert_not_called()

    def test_owner_reader_cannot_replace_the_original_restore_summary_with_an_acceptance_boolean(self):
        pin = mac_pin(); tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse665-owner-native.py').write_text('def verify(*args):\n    return {"passed": True}\n')
        proof = self.root / 'owner'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        chain = workspace_restore_fixture(proof, source, source)
        M.write(proof / 'owner-summary.json', {'source': source, 'execution': source, 'passed': True, 'workspaceRestore': chain})
        with patch.object(M, 'verify_checkout', return_value=tree), self.assertRaisesRegex(ValueError, 'exact raw summary'):
            M.owner_verify(tree, proof, self.root / 'candidate.dmg', pin)

    def test_preparation_cannot_omit_avatar_proof_even_when_old_native_and_upgrade_pass(self):
        pin = mac_pin(); output = self.root / 'prepared'; output.mkdir()
        M.write(output / 'reviewed-pin.json', pin)
        with patch.object(M, 'verify_source_archives'), \
             patch.object(M, 'verify_checkout', return_value=self.root), patch.object(M, 'verify_candidate'), \
             patch.object(M, 'native_verify', return_value={'passed': True}), patch.object(M, 'upgrade_verify', return_value={'passed': True}):
            with self.assertRaises(FileNotFoundError):
                M.verify_prepared(output, self.root, pin)

    def test_owner_raw_proofs_are_mandatory_in_the_reviewed_archive(self):
        pin = mac_pin()
        required = {'mouse65-owner/' + name for name in ('owner-summary.json', 'owner-write.json', 'owner-read.json', 'owner-guest-read.json', 'mouse665-gestures.json')}
        self.assertLessEqual(required, M.REQUIRED_PROOF_MEMBERS['macos'])
        for name in required:
            altered = copy.deepcopy(pin)
            altered['artifacts']['macos']['members'].pop(name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.configure(altered)

    def test_preparation_cannot_omit_owner_even_when_retained_native_proofs_pass(self):
        pin = mac_pin(); output = self.root / 'prepared'; output.mkdir()
        M.write(output / 'reviewed-pin.json', pin)
        with ExitStack() as stack:
            for name in ('verify_source_archives', 'verify_checkout', 'verify_candidate', 'native_verify',
                         'avatar_verify', 'notebook_verify', 'documents_verify'):
                stack.enter_context(patch.object(M, name, return_value=self.root if name == 'verify_checkout' else {}))
            with self.assertRaises(FileNotFoundError):
                M.verify_prepared(output, self.root, pin)

    def test_signed_in64_upgrade_is_mandatory_separately_from_fresh_signup65(self):
        pin = mac_pin()
        required = {'upgrades/account64/' + name for name in ('account665-upgrade.json', 'account-upgrade64.json', 'account-upgrade65.json')}
        self.assertLessEqual(required, M.REQUIRED_PROOF_MEMBERS['macos'])
        for name in required:
            altered = copy.deepcopy(pin); altered['artifacts']['macos']['members'].pop(name)
            with self.subTest(name=name), self.assertRaises(ValueError): self.configure(altered)
        output = self.root / 'prepared'; output.mkdir(); M.write(output / 'reviewed-pin.json', pin)
        with ExitStack() as stack:
            for name in ('verify_source_archives', 'verify_checkout', 'verify_candidate', 'native_verify', 'avatar_verify', 'notebook_verify', 'documents_verify', 'owner_verify'):
                stack.enter_context(patch.object(M, name, return_value=self.root if name == 'verify_checkout' else {}))
            with self.assertRaises(FileNotFoundError): M.verify_prepared(output, self.root, pin)

    def test_signed_upgrade_reader_replays_raw_migration_with_distinct_publisher_execution(self):
        pin = mac_pin(); tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True); proof = self.root / 'signed64'; proof.mkdir()
        (tree / 'tools/mouse665-account-upgrade-evidence.py').write_text(
            'import json\n'
            'def verify(output, package, tree, source, execution):\n'
            '    row=json.loads((output/"account665-upgrade.json").read_text())\n'
            '    if row["source"]!=source or row["execution"]!=execution or row.get("raw64Read") is not True:\n'
            '        raise ValueError("Synthetic signed-upgrade raw reader refused")\n'
            '    (output/"reader-called.json").write_text(json.dumps({"source":source,"execution":execution}))\n')
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        execution = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        row = {'source': source, 'execution': execution, 'passed': True, 'actualSignedIn64Upgrade': True, 'fixtureOnly': True, 'physicalUserDeviceVerified': False, 'raw64Read': True}
        M.write(proof / 'account665-upgrade.json', row)
        with patch.object(M, 'verify_checkout', return_value=tree):
            self.assertEqual(M.account_upgrade_verify(tree, proof, self.root / 'candidate.dmg', pin, execution), M.identity(proof / 'account665-upgrade.json'))
            self.assertEqual(M.read(proof / 'reader-called.json'), {'source': source, 'execution': execution})
            with self.assertRaisesRegex(ValueError, 'another execution'): M.account_upgrade_verify(tree, proof, self.root / 'candidate.dmg', pin, source)
            for change in ({'actualSignedIn64Upgrade': False}, {'actualSignedIn64Upgrade': 1}, {'raw64Read': False}, {'physicalUserDeviceVerified': True}):
                M.write(proof / 'account665-upgrade.json', {**row, **change})
                with self.subTest(change=change), self.assertRaises(ValueError): M.account_upgrade_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)

    def test_actual_mac64_feed_and_release_anchor_are_preserved(self):
        self.assertEqual(M.KINDS['macos']['previousVersion'], '6.0.64')
        self.assertEqual(M.KINDS['macos']['previousBlob'], '6561e1de4df71f6475c48090257de3bfc5c429f8')
        self.assertEqual(M.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.64-arm64'], 'e7189de4f62763215ad0aa8458922505db39636a')
        self.assertEqual(M.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.63-arm64'], '0fecb8bee2aaa06a6715673b5f5d9e71efa898c1')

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
        for module in (M,):
            with patch.object(module.subprocess,'run',side_effect=AssertionError('No DELETE may reach gh')):
                with self.assertRaises(ValueError):module.api('repos/'+M.RELEASE_REPO+'/releases/1','DELETE')

    def test_reviewed_android64_test_feed_and_android_tags_are_preserved(self):
        path = 'channels/mouse/home-android.json'
        self.assertEqual(M.PROTECTED_BASELINE[path], 'b59b6260ec8c97fb973ea49e281e8b537897cdbb')
        self.assertEqual(set(M.KINDS), {'macos'})
        tags = {
            'mouse-home-android-v6.0.62': 'e1f3613c64133f9075d34e835885e8cbea4e4a8b',
            'mouse-home-android-v6.0.63': 'd0b10948253ce52c9c28c84bbf7078ddcd906bd0',
            'mouse-home-android-v6.0.64': '5aa8212f94a3ddc18042784ea47257b403e663d1',
        }
        state = {'blobs': {M.KINDS['macos']['feed']: M.KINDS['macos']['previousBlob'], **M.PROTECTED_BASELINE}}
        M.validate_previous_registry(state, mac_pin())
        for previous in ('f4cea15a0d6e319dbf5c4d39c9b9bee4a0f7d98c',
                         'e639b1682e6b080d188139c717d0bb42d8e8a7b5',
                         'ab4282d93bb7a22f4f89a56f1447e85cca5d54fa'):
            with self.subTest(rollback=previous):
                changed = copy.deepcopy(state)
                changed['blobs'][path] = previous
                with self.assertRaisesRegex(ValueError, 'Reviewed Android64 TEST updater'):
                    M.validate_previous_registry(changed, mac_pin())
        for tag, commit in tags.items():
            with self.subTest(tag=tag):
                self.assertEqual(M.PREDECESSOR_TAG_COMMITS[tag], commit)
                self.assertIn(tag, M.PREDECESSOR_TAGS)
                tag_ref = {'ref': 'refs/tags/' + tag, 'object': {'type': 'commit', 'sha': commit}}
                M.validate_release_tag(tag_ref, tag, M.PREDECESSOR_TAG_COMMITS[tag])
                tag_ref['object']['sha'] = 'ff5f30195d96ef5d008f54cc8d6de92d7786f109'
                with self.assertRaises(ValueError):
                    M.validate_release_tag(tag_ref, tag, M.PREDECESSOR_TAG_COMMITS[tag])

    def test_transient_github_get_recovers_with_at_most_three_attempts_and_one_two_second_backoff(self):
        endpoint = 'repos/' + M.RELEASE_REPO + '/releases/tags/quadro-macos-v6.0.55-arm64'
        for status in (502, 503, 504):
            failed = M.subprocess.CompletedProcess([], 1, '', 'gh: Server Error (HTTP ' + str(status) + ')')
            success = M.subprocess.CompletedProcess([], 0, '{"id":465338565}', '')
            with self.subTest(status=status), patch.object(M.subprocess, 'run', side_effect=[failed, failed, success]) as command, \
                 patch.object(M.time, 'sleep') as sleep:
                self.assertEqual(M.api(endpoint), {'id': 465338565})
                self.assertEqual(command.call_count, 3)
                self.assertEqual([call.args for call in sleep.call_args_list], [(1,), (2,)])
                for call in command.call_args_list:
                    self.assertEqual(call.args, (['gh', 'api', endpoint, '--method', 'GET'],))
                    self.assertEqual(call.kwargs, {'input': None, 'text': True, 'capture_output': True, 'timeout': 90})

    def test_transient_github_get_exhaustion_still_refuses_publication(self):
        failed = M.subprocess.CompletedProcess([], 1, '', 'gh: Server Error (HTTP 502)')
        with patch.object(M.subprocess, 'run', return_value=failed) as command, patch.object(M.time, 'sleep') as sleep:
            with self.assertRaisesRegex(ValueError, r'GitHub API request failed: owned-read: .*HTTP 502'):
                M.api('owned-read')
            self.assertEqual(command.call_count, 3)
            self.assertEqual([call.args for call in sleep.call_args_list], [(1,), (2,)])

    def test_mutations_are_never_retried_even_after_transient_http_failure(self):
        for method in ('POST', 'PATCH'):
            for status in (502, 503, 504):
                failed = M.subprocess.CompletedProcess([], 1, '', 'gh: Server Error (HTTP ' + str(status) + ')')
                with self.subTest(method=method, status=status), patch.object(M.subprocess, 'run', return_value=failed) as command, \
                     patch.object(M.time, 'sleep') as sleep:
                    with self.assertRaises(ValueError):
                        M.api('owned-mutation', method, {'force': False})
                    self.assertEqual(command.call_count, 1)
                    self.assertEqual(command.call_args.args, (['gh', 'api', 'owned-mutation', '--method', method, '--input', '-'],))
                    self.assertEqual(command.call_args.kwargs['input'], '{"force": false}')
                    sleep.assert_not_called()
        for method in ('PUT', 'DELETE'):
            with self.subTest(method=method), patch.object(M.subprocess, 'run') as command:
                with self.assertRaisesRegex(ValueError, 'deletion is forbidden'):
                    M.api('owned-mutation', method)
                command.assert_not_called()

    def test_auth_missing_and_other_get_failures_are_not_retried(self):
        for status in (401, 403, 404, 429, 500):
            failed = M.subprocess.CompletedProcess([], 1, '', 'gh: refusal (HTTP ' + str(status) + ')')
            with self.subTest(status=status), patch.object(M.subprocess, 'run', return_value=failed) as command, \
                 patch.object(M.time, 'sleep') as sleep:
                with self.assertRaises(ValueError):
                    M.api('owned-read')
                self.assertEqual(command.call_count, 1)
                sleep.assert_not_called()
        missing = M.subprocess.CompletedProcess([], 1, '', 'gh: Not Found (HTTP 404)')
        with patch.object(M.subprocess, 'run', return_value=missing) as command, patch.object(M.time, 'sleep') as sleep:
            self.assertIsNone(M.api('unused-release', missing=True))
            self.assertEqual(command.call_count, 1)
            sleep.assert_not_called()

    def upgrade_reader_fixture(self):
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        reader = tree / 'tools/mouse665-upgrade-evidence.py'
        reader.write_text('import json\n'
                          'def verify(directory, platform, previous, package):\n'
                          '    (directory/"called.json").write_text(json.dumps({"platform":platform,"previous":previous,"package":package}))\n'
                          '    return json.loads((directory/"fixture-result.json").read_text())\n')
        proof = self.root / 'proof'; proof.mkdir(); package = self.root / M.KINDS['macos']['package']; package.write_bytes(b'owned fixture')
        # The exact source verify() API returns raw proof, not the CLI envelope.
        good = {'from': '6.0.64', 'to': '6.0.65', 'platform': 'darwin', 'publicChannelDownloadVerified': False,
                'package': {'name': package.name, **M.identity(package)},
                'baseline': {'name': 'fixture-published60.dmg', 'sha256': '1' * 64},
                'nativePids': [101, 102, 103, 104, 105, 106],
                'raw': [{'file': 'fixture-raw.json', 'bytes': 1, 'sha256': '2' * 64}]}
        receipt = {'schema': 'mouse-mac64-upgrade-acceptance/v1', 'passed': True,
                   'actual64Upgrade': True, 'physicalUserDeviceVerified': False, **good}
        M.write(proof / 'fixture-result.json', good)
        M.write(proof / 'upgrade-acceptance.json', receipt)
        return tree, proof, package, good, receipt

    def test_upgrade_reader_requires_published64_and_completed_native_update_button_proof(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        self.assertNotIn('passed', good)
        self.assertNotIn('actual64Upgrade', good)
        self.assertEqual(M.upgrade_verify(tree, proof, package), receipt)
        self.assertEqual(M.read(proof / 'called.json'), {'platform': 'darwin', 'previous': '6.0.64',
                          'package': {'name': package.name, **M.identity(package)}})
        for key, value in [('from', '6.0.58'), ('to', '6.0.62'), ('platform', 'win32'),
                           ('publicChannelDownloadVerified', True), ('passed', True)]:
            with self.subTest(rawField=key):
                M.write(proof / 'fixture-result.json', {**good, key: value})
                M.write(proof / 'upgrade-acceptance.json', {**receipt, key: value})
                with self.assertRaises(ValueError):
                    M.upgrade_verify(tree, proof, package)

    def test_upgrade_receipt_must_be_a_real_present_bounded_ordinary_file(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        actual = proof / 'upgrade-acceptance.json'
        actual.unlink()
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)
        actual.symlink_to(proof / 'fixture-result.json')
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)
        actual.unlink(); actual.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)
        with actual.open('wb') as stream:
            stream.seek(8 * 1024 * 1024); stream.write(b'x')
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)

    def test_upgrade_receipt_rejects_forged_flags_stale_binding_and_extra_or_missing_fields(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        mutations = [
            lambda r:r.update(schema='mouse-mac58-upgrade-acceptance/v1'),
            lambda r:r.update(passed=False), lambda r:r.update(passed=1),
            lambda r:r.update(actual64Upgrade=False), lambda r:r.update(actual64Upgrade=1),
            lambda r:r.update(physicalUserDeviceVerified=True), lambda r:r.update(physicalUserDeviceVerified=0),
            lambda r:r.update(publicChannelDownloadVerified=True),
            lambda r:r.update({'from': '6.0.58'}), lambda r:r.update(to='6.0.62'),
            lambda r:r['package'].update(sha256='3' * 64),
            lambda r:r['baseline'].update(sha256='4' * 64),
            lambda r:r['raw'][0].update(sha256='5' * 64),
            lambda r:r['nativePids'].__setitem__(0, 999),
            lambda r:r.update(unobservedExtra=True), lambda r:r.pop('raw'),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(mutation=index):
                changed = copy.deepcopy(receipt); mutate(changed)
                M.write(proof / 'upgrade-acceptance.json', changed)
                with self.assertRaisesRegex(ValueError, 'differs from verified raw'):
                    M.upgrade_verify(tree, proof, package)

    def test_upgrade_receipt_cannot_override_failed_or_newer_raw_verification(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        changed = copy.deepcopy(good); changed['raw'][0]['sha256'] = '6' * 64
        M.write(proof / 'fixture-result.json', changed)
        with self.assertRaisesRegex(ValueError, 'differs from verified raw'):
            M.upgrade_verify(tree, proof, package)
        (tree / 'tools/mouse665-upgrade-evidence.py').write_text(
            'def verify(directory, platform, previous, package):\n'
            '    raise ValueError("actual raw upgrade evidence rejected")\n')
        with self.assertRaisesRegex(ValueError, 'actual raw upgrade evidence rejected'):
            M.upgrade_verify(tree, proof, package)

    def test_workflow_triggers_and_not_ready_pin_cannot_start_from_android_preparation_changes(self):
        workflow = (Path(__file__).parent.parent / M.WORKFLOW).read_text()
        triggers = workflow.split("'on':", 1)[1]
        self.assertIn('- mouse/publish65-macos-session', triggers)
        self.assertIn('workflow_dispatch: {}', triggers)
        self.assertEqual([line.strip()[2:] for line in triggers.split('    paths:', 1)[1].splitlines() if line.strip().startswith('- ')],
                         [M.WORKFLOW, M.PIN_PATH, 'tools/mouse665-macos-publish.py',
                          'tools/test_mouse665_macos_publish.py'])
        self.assertIn('pin = module.configure(path)', workflow)
        self.assertIn('needs: preflight', workflow)
        self.assertIn('needs.preflight.outputs.reviewed == \'true\'', workflow)
        self.assertNotIn('mouse659-', workflow)
        self.assertIn('source/tools/mouse665-macos-native.py', workflow)
        self.assertIn('--from-version 6.0.64', workflow)

    def test_passive_mac_observer_guard_is_bound_to_new_owned_branch(self):
        observer=load('mouse665-macos-observe-native')
        environment={'CI':'true','GITHUB_ACTIONS':'true','RUNNER_OS':'macOS','GITHUB_REPOSITORY':M.RELEASE_REPO,
                     'GITHUB_REF':'refs/heads/'+M.BRANCH,'RUNNER_TEMP':str(self.root)}
        output=self.root/'macos-observation'
        self.assertEqual(observer.guarded_output(output,environment,'darwin'),output)
        for old in ('refs/heads/mouse/publish56-desktop','refs/heads/main'):
            with self.assertRaises(ValueError):observer.guarded_output(output,{**environment,'GITHUB_REF':old},'darwin')
        swift=Path(__file__).with_name('mouse665-macos-observer.swift').read_text()
        self.assertIn('"refs/heads/'+M.BRANCH+'"',swift)
        self.assertNotIn('publish56-desktop',swift)


if __name__ == '__main__':
    unittest.main()
