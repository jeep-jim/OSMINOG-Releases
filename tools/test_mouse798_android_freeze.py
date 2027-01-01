"""Original Actions snapshots and ZIPs cannot silently change their identity."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile


spec = importlib.util.spec_from_file_location('freeze198', Path(__file__).with_name('mouse798-android-freeze-pin.py'))
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)


class OriginalMetadata(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.run = {'repository': {'full_name': F.P.SOURCE_REPO, 'id': 1},
            'head_repository': {'full_name': F.P.SOURCE_REPO, 'id': 1},
            'head_branch': F.P.SOURCE_BRANCH, 'path': F.P.SOURCE_WORKFLOW, 'event': 'push',
            'status': 'completed', 'conclusion': 'success', 'head_sha': 'a' * 40, 'id': 20, 'run_attempt': 1}
        self.jobs = [{'name': name, 'run_id': 20, 'run_attempt': 1, 'head_sha': 'a' * 40,
            'id': 30 + index, 'labels': [runner], 'status': 'completed', 'conclusion': 'success',
            'started_at': '2026-12-10T00:00:00Z', 'completed_at': '2026-12-10T00:10:00Z'}
            for index, (name, runner) in enumerate(F.P.JOBS.values())]
        (self.directory / 'workflow.yml').write_text('name: synthetic refusal fixture\n')
        (self.directory / 'artifacts.json').write_text('{"artifacts": []}')

    def validate(self, run, jobs):
        (self.directory / 'run.json').write_text(json.dumps(run))
        (self.directory / 'jobs.json').write_text(json.dumps({'jobs': jobs}))
        return F.metadata(self.directory, F.P.SOURCE_REPO, F.P.SOURCE_BRANCH, F.P.SOURCE_WORKFLOW,
            {name: runner for name, runner in F.P.JOBS.values()})

    def test_whole_run_and_every_exact_job_required(self):
        self.assertEqual(self.validate(self.run, self.jobs)[0]['id'], 20)
        for key, value in (('head_branch', 'mouse/android63-test-update'), ('conclusion', 'failure'),
                           ('head_sha', 'b' * 39), ('run_attempt', True), ('event', 'pull_request')):
            changed = copy.deepcopy(self.run); changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError): self.validate(changed, self.jobs)
        for jobs in (self.jobs[:1], self.jobs * 2):
            with self.assertRaises(ValueError): self.validate(self.run, jobs)
        changed = copy.deepcopy(self.jobs); changed[1]['run_attempt'] = 2
        with self.assertRaises(ValueError): self.validate(self.run, changed)

    def artifact(self, entries):
        path = self.directory / 'original.zip'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(path, 'w') as archive:
                for name, raw in entries: archive.writestr(name, raw)
        metadata = {'id': 40, 'name': 'synthetic', 'expired': False,
            'workflow_run': {'id': 20, 'head_sha': 'a' * 40, 'repository_id': 1, 'head_repository_id': 1},
            'created_at': '2026-12-10T00:05:00Z', 'updated_at': '2026-12-10T00:06:00Z',
            'size_in_bytes': path.stat().st_size, 'digest': 'sha256:' + hashlib.sha256(path.read_bytes()).hexdigest()}
        return path, metadata

    def test_exact_archive_length_hash_and_member_inventory(self):
        path, metadata = self.artifact([('actual.txt', b'synthetic bytes')])
        record = F.archive_record(path, metadata, self.run, self.jobs[0])
        self.assertEqual(record['files'], {'actual.txt': {'size': 15,
            'sha256': hashlib.sha256(b'synthetic bytes').hexdigest()}})
        for key, value in (('digest', 'sha256:' + '0' * 64), ('size_in_bytes', 1), ('expired', True),
                           ('created_at', '2026-12-09T00:00:00Z')):
            changed = copy.deepcopy(metadata); changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                F.archive_record(path, changed, self.run, self.jobs[0])

    def test_duplicate_unsafe_and_private_members_are_refused(self):
        for entries in ([('a.txt', b'a'), ('a.txt', b'b')], [('../outside', b'a')], [('private.key', b'a')]):
            path, metadata = self.artifact(entries)
            with self.assertRaises(ValueError): F.archive_record(path, metadata, self.run, self.jobs[0])


if __name__ == '__main__':
    unittest.main()
