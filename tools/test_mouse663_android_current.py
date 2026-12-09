"""Synthetic63 archive refusal cases; never device or publication evidence."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from test_mouse663_android_contract import P, E, pin_value
import test_mouse663_android_viewport as viewport
import test_mouse663_android_previews as previews
import test_mouse663_android_motion as motion
import test_mouse663_android_pull_refresh as pull_refresh


def stages():
    return [{'stage': name, 'completed': True, 'elapsedSeconds': 1.25} for name in sorted(E.STAGES63)]


class CompleteSourceSchedule(unittest.TestCase):
    def test_all25_in_any_observed_order_are_required(self):
        rows = stages()
        E.verify_stages63({'stageTimings': rows})
        E.verify_stages63({'stageTimings': rows[::-1]})
        for changed in (rows[:-1], rows + [rows[0]], rows[:-1] + [rows[0]],
                        [{**row, 'completed': False} if index == 0 else row for index, row in enumerate(rows)],
                        [{**row, 'elapsedSeconds': True} if index == 0 else row for index, row in enumerate(rows)],
                        [{**row, 'stage': 'foreign-stage'} if index == 0 else row for index, row in enumerate(rows)]):
            with self.subTest(changed=changed[0]), self.assertRaises(ValueError):
                E.verify_stages63({'stageTimings': changed})

    def test_old24_stage_success_cannot_omit_pull_refresh(self):
        rows = [row for row in stages() if row['stage'] != 'pull-refresh63']
        self.assertEqual(len(rows), 24)
        with self.assertRaises(ValueError):
            E.verify_stages63({'stageTimings': rows})

    def test_pin_requires_every_current63_original_and_raw_instrumentation(self):
        pin = pin_value()
        files = pin['artifacts']['native']['files']
        expected = set()
        for stage, field, _, _, proof, _, _, captures in E.CURRENT63:
            self.assertEqual(P.NATIVE_GROUPS[field + 'Tests'], (stage + '-instrumentation.txt', 1, False))
            expected |= {proof} | set(captures)
        self.assertEqual(P.CURRENT63_FILES, expected)
        self.assertEqual(len(expected), 50)
        self.assertTrue({prefix + name for prefix in ('', 'screens/home54-evidence/') for name in expected} <= files.keys())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pin.json'
            for name in sorted(expected | {'pull-refresh63-instrumentation.txt'}):
                value = copy.deepcopy(pin)
                value['artifacts']['native']['files'].pop(name)
                P.write_json(path, value)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    P.configure(path, publication=False)


class Current63ArchiveBindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        motion_proof, motion_files, image = motion.fixture()
        raw_png = previews.png(image['data'], image['width'], image['height'])
        for case in motion_proof['cases']:
            row = case['capture']['png']
            motion_files[row['file']] = raw_png
            row.update(size=len(raw_png), sha256=hashlib.sha256(raw_png).hexdigest())
        values = (viewport.fixture(), previews.fixture(), (motion_proof, motion_files), pull_refresh.fixture())
        assert len(values) == len(E.CURRENT63) == 4
        cls.files, cls.receipt = {}, {'stageTimings': stages()}
        for config, (proof, files) in zip(E.CURRENT63, values):
            stage, field, class_name, method, proof_name, reader_file, entrypoint, _ = config
            reader = viewport.load('archive63_' + field, reader_file)
            captured, cached = [], {}
            def read_file(name):
                if name not in cached:
                    cached[name] = files[name]
                    captured.append({'file': name, 'size': len(files[name]), 'sha256': hashlib.sha256(files[name]).hexdigest()})
                return cached[name]
            review = getattr(reader, entrypoint)(proof, read_file, P.glass_helper().decode_compositor_png)
            assert review['passed'] is True
            proof_raw = (json.dumps(proof, ensure_ascii=False) + '\n').encode()
            for name, raw in {proof_name: proof_raw, **files}.items():
                cls.files[name] = raw
                cls.files['screens/home54-evidence/' + name] = raw
            cls.files[stage + '-instrumentation.txt'] = (
                'INSTRUMENTATION_STATUS: class=black.mouse.home.' + class_name + '\n'
                'INSTRUMENTATION_STATUS: test=' + method + '\nOK (1 test)\n').encode()
            cls.receipt.update({field + 'Tests': 1, field + 'Verified': True,
                               field + 'EvidenceSha256': hashlib.sha256(proof_raw).hexdigest(), field + 'Captures': captured})

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name, raw in self.files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        self.value = copy.deepcopy(self.receipt)

    def verify(self):
        return E.verify_current63(self.root, P.read_json, self.value, P.glass_helper())

    def test_current63_success_is_read_from_all_raw_originals(self):
        self.assertEqual(self.verify(), {'viewport63Verified': True, 'previews63Verified': True,
                                        'glassMotion63Verified': True, 'pullRefresh63Verified': True})

    def test_pull_refresh_missing_proof_capture_log_or_verified_flag_is_rejected(self):
        stage, field, _, _, proof_name, _, _, captures = next(config for config in E.CURRENT63
                                                             if config[0] == 'pull-refresh63')
        for name in (proof_name, stage + '-instrumentation.txt', *sorted(captures)):
            path = self.root / name
            original = path.read_bytes()
            path.unlink()
            with self.subTest(missing=name), self.assertRaises(ValueError):
                self.verify()
            path.write_bytes(original)
        for value in (None, False, 1):
            self.value[field + 'Verified'] = value
            with self.subTest(verified=value), self.assertRaises(ValueError):
                self.verify()
        self.value.pop(field + 'Verified')
        with self.assertRaises(ValueError):
            self.verify()

    def test_pull_refresh_requires_exact_installed_class_and_method(self):
        stage, _, class_name, method, *_ = next(config for config in E.CURRENT63
                                               if config[0] == 'pull-refresh63')
        path = self.root / (stage + '-instrumentation.txt')
        original = path.read_bytes()
        for changed in (original.replace(class_name.encode(), b'HomeViewport63NativeTest'),
                        original.replace(method.encode(), b'foreignMethod'),
                        original + b'FAILURES!!!\n'):
            path.write_bytes(changed)
            with self.subTest(log=changed), self.assertRaises(ValueError):
                self.verify()

    def test_each_proof_requires_identical_native_mirror(self):
        for _, _, _, _, proof, _, _, _ in E.CURRENT63:
            path = self.root / 'screens/home54-evidence' / proof
            original = path.read_bytes(); path.write_bytes(original + b' ')
            with self.subTest(proof=proof), self.assertRaises(ValueError):
                self.verify()
            path.write_bytes(original)

    def test_each_group_original_capture_cannot_be_substituted(self):
        for _, field, _, _, _, _, _, names in E.CURRENT63:
            name = sorted(names)[0]
            path = self.root / 'screens/home54-evidence' / name
            original = path.read_bytes(); path.write_bytes(original + b'changed')
            with self.subTest(group=field), self.assertRaises(ValueError):
                self.verify()
            path.write_bytes(original)

    def test_receipt_capture_digest_and_proof_digest_are_rechecked(self):
        for _, field, _, _, _, _, _, _ in E.CURRENT63:
            original = self.value[field + 'EvidenceSha256']
            self.value[field + 'EvidenceSha256'] = '0' * 64
            with self.subTest(group=field, kind='proof'), self.assertRaises(ValueError):
                self.verify()
            self.value[field + 'EvidenceSha256'] = original
            original = self.value[field + 'Captures'][0]['sha256']
            self.value[field + 'Captures'][0]['sha256'] = '0' * 64
            with self.subTest(group=field, kind='capture'), self.assertRaises(ValueError):
                self.verify()
            self.value[field + 'Captures'][0]['sha256'] = original

    def test_pass_count_cannot_replace_exact_native_method_or_failure_free_log(self):
        stage, _, _, method, *_ = E.CURRENT63[0]
        path = self.root / (stage + '-instrumentation.txt')
        original = path.read_bytes()
        for changed in (original.replace(method.encode(), b'foreignMethod'), original + b'FAILURES!!!\n'):
            path.write_bytes(changed)
            with self.assertRaises(ValueError):
                self.verify()
        path.write_bytes(original)


if __name__ == '__main__':
    unittest.main()
