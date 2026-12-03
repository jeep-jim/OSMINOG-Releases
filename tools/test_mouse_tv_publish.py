import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location('publisher', Path(__file__).with_name('mouse-tv-publish.py'))
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class ArtifactRefusalTests(unittest.TestCase):
    def test_rejects_traversal_absolute_and_ambiguous_names(self):
        for value in ('../escape', '/absolute', 'a/../b', 'a//b', 'a\\b', 'a\0b', './a'):
            self.assertFalse(publisher.safe_name(value), value)
        self.assertTrue(publisher.safe_name('screenshots/dark.png'))

    def test_rejects_inactive_pin(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'pin.json'
            path.write_text(json.dumps({'schema': 'mouse-tv-pin/v1', 'template': True, 'source': None, 'run': None, 'attempt': None, 'workflowSha256': None, 'artifacts': {}}))
            with self.assertRaises(ValueError):
                publisher.configure(path)

    def archive(self, folder, content=b'exact source bytes', filename='app.apk'):
        path = folder / 'artifact.zip'
        with zipfile.ZipFile(path, 'w') as bundle:
            bundle.writestr(filename, content)
        pin = {'size': path.stat().st_size, 'sha256': publisher.digest(path), 'files': {filename: {'size': len(content), 'sha256': hashlib.sha256(content).hexdigest()}}}
        return path, pin

    def test_extracts_only_exact_pinned_member(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            publisher.extract(path, pin, root / 'out')
            self.assertEqual((root / 'out/app.apk').read_bytes(), b'exact source bytes')

    def test_rejects_changed_zip_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            pin['sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')

    def test_rejects_changed_member_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            pin['files']['app.apk']['sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')

    def test_rejects_extra_members_even_with_new_archive_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            with zipfile.ZipFile(path, 'a') as bundle:
                bundle.writestr('extra', b'x')
            pin.update(size=path.stat().st_size, sha256=publisher.digest(path))
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')

    def test_rejects_traversal_even_if_pinned(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root, filename='../escape')
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')
            self.assertFalse((root / 'escape').exists())

    def test_public_downloads_reject_unrelated_origins(self):
        with self.assertRaises(ValueError):
            publisher.public_bytes('https://example.com/foreign.apk', 1000)


if __name__ == '__main__':
    unittest.main()
