"""Synthetic library material mutations; these are not native acceptance."""
import hashlib
import copy
import json
from pathlib import Path
import runpy
import unittest


TOOLS = Path(__file__).resolve().parent
READER = runpy.run_path(str(TOOLS / 'mouse647-flexible-workspace-evidence.py'))


class LibraryMaterial647(unittest.TestCase):
    def setUp(self):
        # Exact dark material shape recorded by installed d45; this small
        # mutation fixture remains synthetic and cannot establish native PASS.
        accent = 'linear-gradient(155deg, rgba(163, 187, 225, 0.043), rgba(0, 0, 0, 0) 52%)'
        self.library = {'backgroundColor': 'rgba(21, 29, 42, 0.95)',
                        'backgroundImage': accent + ', none', 'borderColor': 'rgba(187, 207, 235, 0.11)',
                        'color': 'rgb(212, 212, 212)',
                        'backdropFilter': 'blur(28px) saturate(135%)'}
        self.settings = {**self.library, 'backdropFilter': 'none', 'opacity': 1,
                         'backgroundImage': accent + ', linear-gradient(rgba(21, 29, 42, 0.95), rgba(21, 29, 42, 0.95)), linear-gradient(rgb(77, 68, 55), rgb(77, 68, 55))'}
        self.appearance = {'surfaces': {'dark': {'workspace': {'mode': 'gradient', 'color': '#594B30',
                           'endColor': '#403C3D', 'angle': 135, 'opacity': 100}}}}

    def test_publisher_reader_is_hash_bound_and_predecessor_reader_is_unchanged(self):
        schema = json.loads((TOOLS.parent / 'staging/mouse/6.0.47-arm64/evidence.schema.json').read_text())
        gate = schema['x-current641WorkspaceGate']
        self.assertEqual(gate['validator'], 'tools/mouse647-flexible-workspace-evidence.py')
        self.assertEqual(gate['sha256'], hashlib.sha256((TOOLS / 'mouse647-flexible-workspace-evidence.py').read_bytes()).hexdigest())
        frozen = json.loads((TOOLS / 'mouse647-frozen.json').read_text())
        self.assertEqual(hashlib.sha256((TOOLS / 'mouse646-flexible-workspace-evidence.py').read_bytes()).hexdigest(),
                         frozen['mouse646-flexible-workspace-evidence.py'])

    def test_mac47_requires_unblurred_settings_and_retained_library_glass(self):
        def verify(library, settings, platform, version):
            return READER['library_material'](library, settings, platform, version, theme='dark', appearance=self.appearance)
        verify(self.library, self.settings, 'darwin', '6.0.47')
        verify({**self.library, 'backdropFilter': 'blur(28px) saturate(1.35)'}, self.settings, 'darwin', '6.0.47')
        for blur in ('none', 'blur(2px)', 'blur(48px)', '', 'blur(28px)',
                     'blur(28px) saturate(1)', 'blur(28px) saturate(120%)', 'blur(20px) saturate(135%)'):
            with self.subTest(libraryBlur=blur), self.assertRaises(ValueError):
                verify({**self.library, 'backdropFilter': blur}, self.settings, 'darwin', '6.0.47')
        with self.assertRaises(ValueError):
            verify(self.library, self.library, 'darwin', '6.0.47')
        for field in ('backgroundColor', 'backgroundImage', 'borderColor'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify({**self.library, field: 'changed'}, self.settings, 'darwin', '6.0.47')

    def test_mac47_rejects_missing_or_unbound_opaque_backing(self):
        verify = READER['library_material']
        with self.assertRaises(ValueError):
            verify(self.library, self.settings, 'darwin', '6.0.47')
        for image in (self.library['backgroundImage'],
                      self.settings['backgroundImage'].replace('rgb(77, 68, 55)', 'rgba(77, 68, 55, 0.5)'),
                      self.settings['backgroundImage'].replace('rgb(77, 68, 55)', 'rgb(78, 68, 55)'),
                      self.settings['backgroundImage'].replace('52%', '51%')):
            with self.subTest(image=image), self.assertRaises(ValueError):
                verify(self.library, {**self.settings, 'backgroundImage': image}, 'darwin', '6.0.47',
                       theme='dark', appearance=self.appearance)
        changed = copy.deepcopy(self.appearance)
        changed['surfaces']['dark']['workspace']['color'] = '#000000'
        with self.assertRaises(ValueError):
            verify(self.library, self.settings, 'darwin', '6.0.47', theme='dark', appearance=changed)
        with self.assertRaises(ValueError):
            verify(self.settings, self.library, 'darwin', '6.0.47', theme='dark', appearance=self.appearance)

    def test_other_versions_and_platforms_still_require_exact_material_equality(self):
        for platform, version in (('darwin', '6.0.46'), ('win32', '6.0.47'), ('linux', '6.0.47')):
            with self.subTest(platform=platform, version=version):
                READER['library_material'](self.library, self.library, platform, version)
                with self.assertRaises(ValueError):
                    READER['library_material'](self.library, self.settings, platform, version)


if __name__ == '__main__':
    unittest.main()
