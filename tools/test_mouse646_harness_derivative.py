"""Strict derivative rejection tests. All synthetic runs remain non-acceptance."""
import base64
import copy
from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
D = runpy.run_path(str(TOOLS / 'mouse646-harness-derivative.py'))
PLAN = runpy.run_path(str(TOOLS / 'mouse646-publish-plan.py'))
RTC = runpy.run_path(str(TOOLS / 'mouse646-flash-evidence.py'))


def copy_contract(directory):
    root = Path(directory)
    names = set(D['RUNTIME_FILES']) | set(D['WINDOWS_FILES']) | {
        'tools/mouse646-source-files.json', 'staging/mouse/6.0.46-arm64/pin.json',
        'tools/mouse646-account-evidence.cjs',
        'staging/mouse/6.0.46-arm64/PUBLISH_OWNER', 'staging/mouse/6.0.46-arm64/evidence.schema.json'}
    for name in names:
        target = root / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    return root


def pending_contract(directory):
    """Create the accepted-base pending state even after the repository activates H."""
    root = copy_contract(directory)
    path = root / D['MANIFEST']
    value = json.loads(path.read_text())
    value.update(ready=False, actualMac=None)
    path.write_text(json.dumps(value, indent=2) + '\n')
    base, candidate = value['productBase'], D['BASE_CANDIDATE']
    path = root / 'staging/mouse/6.0.46-arm64/pin.json'
    pin = json.loads(path.read_text())
    pin.update(source=base['source'], sourcePR=base['sourcePR'], sourceMerge=base['sourceMerge'],
               run=candidate['run'], sourceAttempt=candidate['attempt'], sourceJob=candidate['job'],
               artifact=candidate['artifact'], archiveSHA256=candidate['sha256'],
               verificationArtifact=15311684510,
               verificationSHA256='40098d584555aab3111fc2785fe0311043de4c18d1eb50359d89166b0cc1785b',
               packages=copy.deepcopy(base['packages']),
               rtc={'run': 46265455768, 'attempt': 1, 'job': 141354298183, 'artifact': 15311503881,
                    'archiveSHA256': '127acfe5f31060d5f6605e4d66f157fb75aa7ef372de1eb275b72d48b63df5c0'})
    path.write_text(json.dumps(pin, indent=2) + '\n')
    path = root / 'staging/mouse/6.0.46-arm64/evidence.schema.json'
    schema = json.loads(path.read_text())
    schema['x-mac646HarnessDerivative'] = D['contract'](root)
    path.write_text(json.dumps(schema, indent=2) + '\n')
    return root


def source_fixture():
    value = copy.deepcopy(D['definition']())
    value['ready'] = True
    value['actualMac'] = {'source': D['REVIEWED_SOURCE']['source'], 'sourcePR': 233,
                         'sourceMerge': 'b' * 40, 'sourceTree': D['REVIEWED_SOURCE']['tree'],
                         'pinSHA256': 'd' * 64}
    contents = {}
    for name in D['PATHS']:
        change = {}
        for key, source in [('before', D['BASE']), ('after', value['actualMac']['source'])]:
            if key == 'before' and name in D['ADDED']:
                change[key] = None; continue
            raw = ('synthetic unit-only ' + key + ':' + name).encode()
            contents[(source, name)] = raw
            change[key] = {'bytes': len(raw), 'sha256': D['sha'](raw), 'gitBlobSHA': D['blob'](raw), 'mode': '100644'}
        value['changedFiles'][name] = change
    trees = {}
    for source, key, tree in [(D['BASE'], 'before', 'a' * 40),
                              (value['actualMac']['source'], 'after', value['actualMac']['sourceTree'])]:
        rows = [{'path': 'desktop/production.cjs', 'mode': '100644', 'type': 'blob', 'sha': 'f' * 40}]
        rows += [{'path': name, 'mode': '100644', 'type': 'blob', 'sha': change[key]['gitBlobSHA']}
                 for name, change in value['changedFiles'].items() if change[key] is not None]
        trees[source] = {'sha': tree, 'truncated': False, 'tree': rows}
    options = {'merged': True, 'ancestor': True}

    def api(repo, endpoint):
        assert repo == D['SOURCE_REPO']
        if endpoint.startswith('git/commits/'):
            source = endpoint.split('/')[-1]
            return {'sha': source, 'tree': {'sha': trees[source]['sha']}}
        if endpoint.startswith('git/trees/'):
            digest = endpoint.split('/')[-1].split('?')[0]
            return copy.deepcopy(next(v for v in trees.values() if v['sha'] == digest))
        if endpoint.startswith('contents/'):
            name, source = endpoint.removeprefix('contents/').rsplit('?ref=', 1)
            raw = contents[(source, name)]
            return {'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(raw).decode(), 'sha': D['blob'](raw)}
        if endpoint.startswith('pulls/'):
            return {'merged': options['merged'], 'head': {'sha': value['actualMac']['source']},
                    'base': {'ref': 'main'}, 'merge_commit_sha': value['actualMac']['sourceMerge']}
        if endpoint == 'compare/' + D['BASE'] + '...' + value['actualMac']['source']:
            return {'status': 'ahead', 'behind_by': 0, 'merge_base_commit': {'sha': D['BASE']}}
        if endpoint.endswith('...main'):
            return {'status': 'ahead', 'behind_by': 0 if options['ancestor'] else 1}
        raise AssertionError('unexpected API ' + endpoint)
    return value, trees, contents, options, api


class ActivationBoundaries(unittest.TestCase):
    def test_pending_protocol_disables_both_publishers_without_loading_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pending_contract(directory)
            D['validate_contract'](root / 'staging/mouse/6.0.46-arm64')
            self.assertFalse(D['definition'](root)['ready'])
            for platform in PLAN['PLATFORMS']:
                self.assertFalse(PLAN['publication_ready'](platform, root=root,
                    load=lambda _: self.fail('pending definition executed a publisher')))
            self.assertIsNone(D['definition'](root)['actualMac'])
            with self.assertRaisesRegex(ValueError, 'pending'):
                D['ready_definition'](root)

    def test_default_mode_still_requires_the_same_source_for_both_platforms(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pending_contract(directory); (root / D['MANIFEST']).unlink()
            PLAN['read_plan'](root)
            path = root / 'staging/mouse/6.0.46-arm64/pin.json'
            pin = json.loads(path.read_text()); pin['source'] = D['REVIEWED_SOURCE']['source']
            path.write_text(json.dumps(pin))
            with self.assertRaisesRegex(ValueError, 'share the exact merged'):
                PLAN['read_plan'](root)

    def test_sealed_windows_pin_owner_schema_and_feed_cannot_change(self):
        for name in D['WINDOWS_FILES']:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = copy_contract(directory); (root / name).write_bytes((root / name).read_bytes() + b' ')
                with self.assertRaisesRegex(ValueError, 'sealed Windows'):
                    D['definition'](root)

    def test_candidate_source_and_snapshot_cannot_cross_the_reviewed_boundary(self):
        mutations = [lambda d: d.update(mode='generic-different-source'),
                     lambda d: d['reviewedSource'].update(source=D['BASE']),
                     lambda d: d['productBase'].update(source='f' * 40),
                     lambda d: d['changedFiles'].pop('desktop/mouse-645-account-input.test.cjs'),
                     lambda d: d['macSnapshots'].pop('desktop/mouse-645-account-smoke.cjs'),
                     lambda d: d.update(actualMac={'source': D['REVIEWED_SOURCE']['source']}),
                     lambda d: d['priorFailures'].pop()]
        for mutate in mutations:
            with tempfile.TemporaryDirectory() as directory:
                root = copy_contract(directory); value = json.loads((root / D['MANIFEST']).read_text())
                mutate(value); (root / D['MANIFEST']).write_text(json.dumps(value))
                with self.assertRaises(ValueError): D['definition'](root)
        with tempfile.TemporaryDirectory() as directory:
            root = copy_contract(directory)
            name = D['MAC_SNAPSHOT'] + 'desktop/mouse-645-account-smoke.cjs'
            (root / name).write_text('// removed trusted predicate; injected PASS')
            with self.assertRaisesRegex(ValueError, 'reviewed source bytes'):
                D['definition'](root)

    def test_linked_manifest_or_mac_snapshot_is_rejected(self):
        for name in [D['MANIFEST'], D['MAC_SNAPSHOT'] + 'desktop/mouse-645-account-smoke.cjs']:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = copy_contract(directory); target = root / name
                victim = root / 'outside'; victim.write_bytes(target.read_bytes())
                target.unlink(); target.symlink_to(victim)
                with self.assertRaisesRegex(ValueError, 'linked'):
                    D['definition'](root)

    def test_ready_derivative_can_never_enable_windows_job(self):
        # Test only dispatch after the independently tested exact definition.
        fake = {'validate_plan': lambda _root, _pins: True}
        for platform in PLAN['PLATFORMS']:
            calls = []
            fn = PLAN['publication_ready']
            with patch.dict(fn.__globals__, {'read_plan': lambda _: {'macos-arm64': {'ready': True}, 'windows-x64': {'ready': True}},
                                            'derivative': lambda _: fake}):
                ready = fn(platform, load=lambda name: {'validate': lambda: calls.append(name)})
            self.assertEqual(ready, platform == 'macos-arm64')
            self.assertEqual(len(calls), 1 if platform == 'macos-arm64' else 0)
            if calls: self.assertTrue(calls[0].endswith('mouse646-release.py'))

    def test_mac_rtc_changes_only_the_exact_branch_workflow_hash(self):
        stage = ROOT / 'staging/mouse/6.0.46-arm64'
        D['validate_rtc_contract'](stage, RTC)
        original = RTC['contract']()
        expected = json.loads((stage / 'evidence.schema.json').read_text())['x-direct645RTCGate']
        old_hash = original.pop('sourceWorkflowSHA256')
        new_hash = expected.pop('sourceWorkflowSHA256')
        self.assertNotEqual(old_hash, new_hash); self.assertEqual(original, expected)


class CompleteSourceTree(unittest.TestCase):
    def verify(self, value, api):
        function = D['verify_source_tree']
        with patch.dict(function.__globals__, {'ready_definition': lambda _root: value}):
            return function(api)

    def test_only_exact_five_reviewed_files_on_merged_H_pass(self):
        value, trees, contents, options, api = source_fixture()
        proof = self.verify(value, api)
        self.assertTrue(proof['completeTreeCompared'])
        self.assertFalse(proof['nativeAcceptanceInherited'])
        self.assertEqual(set(proof['changedFiles']), set(D['PATHS']))

    def test_extra_production_dependency_native_or_workflow_change_rejected(self):
        for name in ['desktop/production.cjs', 'package-lock.json', 'desktop/mouse-native/new.cc',
                     '.github/workflows/mouse-macos.yml']:
            with self.subTest(name=name):
                value, trees, contents, options, api = source_fixture()
                rows = trees[value['actualMac']['source']]['tree']
                rows[:] = [row for row in rows if row['path'] != name]
                rows.append({'path': name, 'mode': '100644', 'type': 'blob', 'sha': '0' * 40})
                with self.assertRaisesRegex(ValueError, 'outside the five'):
                    self.verify(value, api)

    def test_truncated_tree_linked_file_and_changed_blob_rejected(self):
        for kind in ['truncated', 'symlink', 'content']:
            with self.subTest(kind=kind):
                value, trees, contents, options, api = source_fixture()
                head = value['actualMac']['source']; name = D['PATHS'][0]
                if kind == 'truncated': trees[head]['truncated'] = True
                elif kind == 'symlink': next(row for row in trees[head]['tree'] if row['path'] == name)['mode'] = '120000'
                else: contents[(head, name)] += b'// fake PASS'
                with self.assertRaises(ValueError): self.verify(value, api)

    def test_unmerged_or_not_ancestor_source_rejected(self):
        for key in ['merged', 'ancestor']:
            value, trees, contents, options, api = source_fixture(); options[key] = False
            with self.assertRaises(ValueError): self.verify(value, api)


class PublicIdentitySeal(unittest.TestCase):
    def fixture(self):
        release = {'id': 462433838, 'tag_name': D['WINDOWS_TAG'], 'draft': False, 'prerelease': True,
                   'assets': [{'id': ident, 'name': name, 'size': size, 'digest': 'sha256:' + digest,
                               'browser_download_url': f'https://github.com/{D["RELEASE_REPO"]}/releases/download/{D["WINDOWS_TAG"]}/{name}'}
                              for name, (ident, size, digest) in D['WINDOWS_ASSETS'].items()]}
        feed_name = 'platforms/windows/mouse-x64/latest.json'
        feed = (ROOT / feed_name).read_bytes()
        def api(repo, endpoint):
            self.assertEqual(repo, D['RELEASE_REPO'])
            if endpoint.startswith('releases/'):
                return release
            self.assertEqual(endpoint, 'contents/' + feed_name + '?ref=main')
            return {'type': 'file', 'encoding': 'base64', 'sha': D['blob'](feed),
                    'content': base64.b64encode(feed).decode()}
        def download(url, size):
            digest = (D['sha'](feed) if url.endswith('/latest.json')
                      else D['WINDOWS_ASSETS'][url.rsplit('/', 1)[1]][2])
            return {'bytes': size, 'sha256': digest, 'anonymous': True, 'fullStream': True}
        return release, api, download

    def test_public_identity_and_complete_anonymous_bytes_required(self):
        release, api, download = self.fixture()
        self.assertFalse(D['verify_windows_public'](api, download=download)['publish'])
        for mutation in [lambda r: r['assets'][0].update(id=1),
                         lambda r: r['assets'][0].update(digest='sha256:' + '0' * 64),
                         lambda r: r['assets'].pop(), lambda r: r.update(draft=True)]:
            release, api, download = self.fixture(); mutation(release)
            with self.assertRaises(ValueError): D['verify_windows_public'](api, download=download)
        release, api, download = self.fixture()
        with self.assertRaises(ValueError):
            D['verify_windows_public'](api, download=lambda url, size: {**download(url, size), 'sha256': '0' * 64})
        with self.assertRaises(ValueError):
            D['verify_windows_public'](api, download=lambda url, size: {**download(url, size), 'fullStream': False})

    def test_preexisting_different_mac_bytes_and_original_source_rtc_cannot_be_reused(self):
        pin = {'packages': D['BASE_PACKAGES']}
        name = 'Mouse-Browser-6.0.46-mac-arm64.dmg'
        value = {'assets': [{'name': name, 'size': D['BASE_PACKAGES'][name]['size'], 'digest': 'sha256:' + '0' * 64}]}
        with self.assertRaisesRegex(ValueError, 'different Mac46'):
            D['verify_no_foreign_mac_release'](lambda *_a, **_k: value, pin)
        rtc_pin = json.loads((ROOT / 'staging/mouse/6.0.46-arm64/pin.json').read_text())
        rtc_pin['source'] = D['REVIEWED_SOURCE']['source']
        def old_run(*_args):
            return {'head_sha': D['BASE'], 'id': rtc_pin['rtc']['run'], 'run_attempt': rtc_pin['rtc']['attempt'],
                    'status': 'completed', 'conclusion': 'success', 'path': '.github/workflows/mouse-flash.yml'}
        with patch.object(RTC['subprocess'], 'run', side_effect=AssertionError('unbound RTC must not download')):
            with self.assertRaisesRegex(ValueError, 'exact package source'):
                RTC['import_source']({'PIN': rtc_pin, 'api': old_run, 'OUT': Path('unused')})


class NativeReaderContinuity(unittest.TestCase):
    def test_source_account_recomputes_with_original_verifier_and_exact_mac_graph(self):
        original = runpy.run_path(str(TOOLS / 'mouse646-new-evidence.py'))
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as contract_directory:
            output = Path(directory)
            root = pending_contract(contract_directory)
            script = "const fs=require('node:fs'),path=require('node:path');const f=require(process.argv[1]).envelope();for(const [n,b]of f.files)fs.writeFileSync(path.join(process.argv[3],n),b);require(process.argv[2]).finalize(process.argv[3]);"
            subprocess.run(['node', '-e', script, str(TOOLS / 'fixtures/mouse646-account-evidence.cjs'),
                            str(TOOLS / 'mouse646-source/tools/mouse-645-account-verify.cjs'), directory],
                           check=True, capture_output=True, timeout=30)
            reader = lambda name: (output / name).read_bytes()
            accepted = original['account'](reader)
            manifest_script = "process.stdout.write(JSON.stringify(require(process.argv[1]).bind(process.argv[2],'darwin','arm64')))"
            binding = json.loads(subprocess.check_output(['node', '-e', manifest_script,
                str(TOOLS / 'mouse646-source/tools/mouse-645-account-manifest.cjs'), directory], timeout=30))
            build = {'version': '6.0.46', 'platform': 'darwin', 'arch': 'arm64',
                     'source': D['REVIEWED_SOURCE']['source'], 'tests': list(original['ACCOUNT_TOKENS']), 'account645': binding}
            self.assertEqual(D['source_account'](reader, build, root=root), accepted)
            for change in [{'source': D['BASE']}, {'platform': 'win32', 'arch': 'x64'}, {'account645': {}}]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    D['source_account'](reader, {**build, **change}, root=root)
            with self.assertRaisesRegex(ValueError, 'pending'):
                D['account'](reader, root=root)
            # Rehashing an untrusted event cannot turn it into native proof.
            name = 'mouse-645-account-00.json'; facts = json.loads(reader(name))
            facts['desktopSelection']['nativeInputs'][1]['events'][0]['trusted'] = False
            (output / name).write_text(json.dumps(facts))
            receipt = json.loads(reader('mouse-645-account-acceptance.json'))
            row = next(row for row in receipt['artifacts'] if row['file'] == name)
            row.update(bytes=len(reader(name)), sha256=D['sha'](reader(name)))
            (output / 'mouse-645-account-acceptance.json').write_text(json.dumps(receipt))
            with self.assertRaises(subprocess.CalledProcessError): D['source_account'](reader, build, root=root)

    def test_all_source_and_fresh_supplemental_callbacks_and_build_bindings_are_preserved(self):
        legacy = runpy.run_path(str(TOOLS / 'mouse646-extra-evidence.py'))
        labels = [('638-feedback', 'feedback'), ('639-adblock', 'adblock'), ('640-settings', 'settings'),
                  ('641-workspace', 'workspace'), ('642-controls', 'controls'), ('643-polish', 'polish'),
                  ('644-sync', 'sync644'), ('644-branding', 'branding644')]
        for fresh in (False, True):
            with self.subTest(fresh=fresh), tempfile.TemporaryDirectory() as directory:
                output = Path(directory); build = {'source': D['REVIEWED_SOURCE']['source']}
                (output / 'mouse-build.json').write_text(json.dumps(build))
                calls = []
                def callback(label):
                    def check(_read, build=None, *, platform='darwin', arch='arm64'):
                        calls.append((label, platform, arch, build)); return {'gate': label}
                    return check
                functions = {entry: callback(label) for label, entry in labels}
                identity, account = callback('645-identity'), callback('645-account')
                support = {'validate_pin': lambda *_: None, 'verify_helper_bytes': lambda *_: None,
                           'source_manifest': lambda *_: None,
                           'artifact': lambda *_a, **_k: nullcontext(type('Archive', (), {'read': lambda _s, _n: b'{}'})()),
                           'NEW645': {'both': lambda reader, build=None: (identity(reader, build), account(reader, build))}}
                module = {'PIN': {}, 'OUT': output, 'api': None}
                old = legacy['fresh' if fresh else 'import_extra']
                with patch.dict(old.__globals__, {**functions, **support}), redirect_stdout(io.StringIO()):
                    old(module, 'darwin')
                expected = sorted(calls); calls.clear()
                extra = {**functions, **support}
                def load(name):
                    return extra if name.endswith('mouse646-extra-evidence.py') else {'identity': identity}
                current = D['supplemental']
                with patch.dict(current.__globals__, {'ready_definition': lambda _: {},
                    'account': lambda reader, build=None, **_k: account(reader, build)}), \
                     patch.object(current.__globals__['runpy'], 'run_path', side_effect=load), redirect_stdout(io.StringIO()):
                    current(module, fresh=fresh)
                self.assertEqual(sorted(calls), expected)
                self.assertEqual(len(calls), 10)
                self.assertTrue(all(row[3] == (None if fresh else build) for row in calls))


if __name__ == '__main__':
    unittest.main()
