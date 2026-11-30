"""Current47 capture/overlay boundaries; these tiny fixtures are not CI proof."""
import ast
import copy
import json
from pathlib import Path
import runpy
import unittest

TOOLS = Path(__file__).resolve().parent
REUSE = runpy.run_path(str(TOOLS / 'mouse647-reuse.py'))
OWNER = runpy.run_path(str(TOOLS / 'mouse647-633-owner-evidence.py'))
OLD_FIXTURE = runpy.run_path(str(TOOLS / 'test_mouse633_owner_feedback_evidence.py'))
SETTINGS_FIXTURE = runpy.run_path(str(TOOLS / 'test_mouse641_settings_retained.py'))
SETTINGS_FIXTURE['settings_fixture'].__globals__['OWNER'] = OWNER
VAULT = 'mouse-647-password-vault.png'
SHELL = ['mouse-633-settings-light.png', 'mouse-633-settings-dark.png',
         'mouse-633-download-active.png', 'mouse-633-download-completed.png',
         *['mouse-633-zoom-' + kind + '-' + phase + '.png'
           for kind in ('popover', 'settings') for phase in ('before', 'after')], VAULT]
GUEST = ['mouse-633-zoom-' + kind + '-' + phase + '-guest-' + str(index) + '.png'
         for kind in ('popover', 'settings') for phase in ('before', 'after') for index in (0, 1)]


def capture_reader():
    # Execute the actual inventory and complete OS-pixel block. No predicate,
    # decoder or pixel comparison is replaced by a synthetic implementation.
    tree = REUSE['adapted_tree']('mouse633-owner-feedback-evidence.py')
    verify = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'verify')
    def assignment(node, name):
        return isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)
    first = next(index for index, node in enumerate(verify.body) if assignment(node, 'rows'))
    last = next(index for index, node in enumerate(verify.body) if assignment(node, 'checked'))
    function = ast.parse('def verify_captures(read, facts):\n    pass\n').body[0]
    function.body = copy.deepcopy(verify.body[first:last + 1]) + ast.parse('return checked, captures').body
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    scope = dict(OWNER)
    exec(compile(module, '<actual47-capture-block>', 'exec'), scope)
    return scope['verify_captures']


CAPTURES = capture_reader()


def fixture():
    png = OLD_FIXTURE['png']
    cropped, full = png(2, 3), png(6, 5)
    files, rows = {}, []
    for name in SHELL:
        display = name[:-4] + '-display.png'
        files[name], files[display] = cropped, full
        rows.append({'filename': name, 'source': 'globalCapture.acquire(display)', 'backend': 'synthetic test only',
                     'bytes': len(cropped), 'sha256': OWNER['digest'](cropped),
                     'displayFilename': display, 'displaySha256': OWNER['digest'](full),
                     'pixelSize': {'width': 2, 'height': 3}, 'screenPixelSize': {'width': 6, 'height': 5},
                     'contentBounds': {'x': 2, 'y': 1, 'width': 2, 'height': 3},
                     'display': {'bounds': {'x': 0, 'y': 0, 'width': 6, 'height': 5}},
                     'cropPixels': {'x': 2, 'y': 1, 'width': 2, 'height': 3},
                     'mapping': {'scaleX': 1, 'scaleY': 1, 'originX': 0, 'originY': 0}})
    # Guest pixel semantics remain in the separate unchanged zoom block.
    rows.extend({'filename': name} for name in GUEST)
    return files, {'captures': rows}


def settings_fixture():
    facts = SETTINGS_FIXTURE['settings_fixture']()
    facts.update(version='6.0.47', platform='darwin', arch='arm64')
    value = facts['settings']
    for phase in ('initial', 'afterReload'):
        value[phase]['branding']['versionLabel'] = 'v6.0.47'
    value['overlay'] = True
    value['nativeBefore'] = copy.deepcopy(value['livePages']['native'])
    value['initial']['panel'].update(x=100, width=700, right=800)
    return facts


class OwnerCaptures47(unittest.TestCase):
    def test_all_retained_frames_plus_one_vault_screen_use_the_real_crop_checker(self):
        files, facts = fixture()
        checked, captures = CAPTURES(files.__getitem__, facts)
        self.assertEqual({row['filename'] for row in checked}, set(SHELL))
        self.assertEqual(len(checked), 9)
        self.assertEqual(set(captures), set(SHELL + GUEST))

    def test_every_old_and_new_frame_remains_required(self):
        for name in SHELL + GUEST:
            files, facts = fixture()
            facts['captures'] = [row for row in facts['captures'] if row['filename'] != name]
            with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'native captures'):
                CAPTURES(files.__getitem__, facts)

    def test_duplicate_extra_and_unrecognized_capture_names_are_rejected(self):
        for defect in ('duplicate', 'extra', 'unknown'):
            files, facts = fixture()
            if defect == 'duplicate':
                facts['captures'][0] = copy.deepcopy(next(row for row in facts['captures'] if row['filename'] == VAULT))
            elif defect == 'extra':
                facts['captures'].append({'filename': 'mouse-647-other.png'})
            else:
                next(row for row in facts['captures'] if row['filename'] == VAULT)['filename'] = 'mouse-647-password-vault-other.png'
            with self.subTest(defect=defect), self.assertRaisesRegex(ValueError, 'native capture'):
                CAPTURES(files.__getitem__, facts)

    def test_raw_png_allows_only_the_exact_new_vault_name(self):
        files, facts = fixture()
        original = next(row for row in facts['captures'] if row['filename'] == VAULT)
        for name in ('mouse-647-other.png', 'mouse-647-password-vault-display.png',
                     'mouse-648-password-vault.png', '../mouse-647-password-vault.png'):
            row = {**original, 'filename': name}
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'unsafe capture'):
                OWNER['raw_png'](files.__getitem__, row)

    def test_old_and_new_capture_bytes_and_declared_crop_geometry_are_bound(self):
        for name in (SHELL[0], VAULT):
            for defect in ('corrupt-bytes', 'declared-crop', 'dpi-mapping', 'display-hash'):
                files, facts = fixture()
                row = next(row for row in facts['captures'] if row['filename'] == name)
                if defect == 'corrupt-bytes':
                    files[name] += b'changed'
                elif defect == 'declared-crop':
                    row['cropPixels']['x'] += 1
                elif defect == 'dpi-mapping':
                    row['mapping']['scaleX'] = 2
                else:
                    row['displaySha256'] = '0' * 64
                with self.subTest(name=name, defect=defect), self.assertRaises(ValueError):
                    CAPTURES(files.__getitem__, facts)

    def test_valid_png_with_rebound_hash_cannot_replace_actual_display_pixels(self):
        for name in (SHELL[0], VAULT):
            files, facts = fixture()
            row = next(row for row in facts['captures'] if row['filename'] == name)
            files[name] = OLD_FIXTURE['png'](2, 3, color=(3, 27, 81, 255))
            row.update(bytes=len(files[name]), sha256=OWNER['digest'](files[name]))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'crop pixels differ'):
                CAPTURES(files.__getitem__, facts)


class OwnerSettings47(unittest.TestCase):
    def verify(self, facts):
        return OWNER['settings_contract'](facts, facts['settings']['livePages']['before'], facts['fixtureOrigin'])

    def test_overlay_uses_the_recorded_unchanged_native_pages(self):
        self.assertTrue(self.verify(settings_fixture())['nonmodal'])

    def test_missing_false_overlay_or_foreign_identity_cannot_use_the_new_geometry(self):
        for defect in ('missing', 'false', 'version', 'platform'):
            facts = settings_fixture()
            if defect == 'missing':
                facts['settings'].pop('overlay')
            elif defect == 'false':
                facts['settings']['overlay'] = False
            elif defect == 'version':
                facts['version'] = '6.0.46'
            else:
                facts['platform'] = 'win32'
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                self.verify(facts)

    def test_native_identity_order_geometry_or_visibility_cannot_change(self):
        mutations = [
            lambda rows: rows[0]['bounds'].update(width=199),
            lambda rows: rows[0]['viewBounds'].update(x=1),
            lambda rows: rows[0]['actualBounds'].update(height=299),
            lambda rows: rows[0].update(webContentsId=999),
            lambda rows: rows[0].update(tabId='foreign'),
            lambda rows: rows[0].update(visible=1),
            lambda rows: rows.reverse(),
            lambda rows: rows.pop(),
        ]
        for side in ('nativeBefore', 'livePages'):
            for index, mutate in enumerate(mutations):
                facts = settings_fixture()
                rows = facts['settings']['nativeBefore'] if side == 'nativeBefore' else facts['settings']['livePages']['native']
                mutate(rows)
                with self.subTest(side=side, mutation=index), self.assertRaises(ValueError):
                    self.verify(facts)

    def test_other_runtime_keeps_the_old_width_reservation(self):
        facts = settings_fixture()
        facts.update(version='6.0.46', platform='darwin')
        facts['settings']['initial']['panel'].update(x=500, width=300, right=800)
        self.assertTrue(self.verify(facts)['nonmodal'])

    def test_right_edge_live_scroll_reload_search_and_toggle_checks_still_reject(self):
        mutations = [
            lambda value: value['initial']['panel'].update(x=104, right=804),
            lambda value: value['livePages']['after'][0].update(field='changed'),
            lambda value: value['livePages']['after'][0].update(scrollY=0),
            lambda value: value['reload']['after'].update(timeOrigin=value['reload']['before']['timeOrigin']),
            lambda value: value['search']['input']['events'][0].update(trusted=False),
            lambda value: value['toggles'][0].update(afterReload=False),
        ]
        for index, mutate in enumerate(mutations):
            facts = settings_fixture()
            mutate(facts['settings'])
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                self.verify(facts)

    def test_schema_records_the_exact_current_inventory_and_separate_overlay_proof(self):
        schema = json.loads((TOOLS.parent / 'staging/mouse/6.0.47-arm64/evidence.schema.json').read_text())
        owner = schema['x-currentOwnerGate']
        self.assertEqual((owner['nativeShellCaptures'], owner['guestZoomCaptures']), (9, 8))
        self.assertEqual(owner['additionalVaultCapture'], VAULT)
        self.assertEqual(owner['settingsOverlay']['viewportAndPixelsVerifiedBy'], 'x-current647Gate')
        self.assertIn('mouse-647-settings-acceptance.json', schema['x-current647Gate']['required'])
        self.assertIn('mouse-647-passwords-acceptance.json', schema['x-current647Gate']['required'])


class OwnerZoom47(unittest.TestCase):
    def verify(self, row):
        return runpy.run_path(str(TOOLS / 'mouse647-zoom-evidence.py'))['expected_rgb'](row)

    def fixture(self, theme='light'):
        return {'filename': 'mouse-633-zoom-settings-after-guest-0.png',
                'presentation': {'kind': 'settings', 'dimmed': False, 'expectedRGB': [235, 40, 155],
                                 'settingsDismissedForRuler': True, 'overlay': True, 'opacity': .5, 'theme': theme}}

    def test_exact_both_theme_metadata_uses_only_the_original_closed_ruler_pixels(self):
        for theme in ('light', 'dark'):
            with self.subTest(theme=theme):
                self.assertEqual(self.verify(self.fixture(theme)), (235, 40, 155))
        self.assertEqual(self.verify({'filename': 'mouse-633-zoom-popover-before-guest-1.png',
            'presentation': {'kind': 'popover', 'dimmed': False, 'expectedRGB': [235, 40, 155]}}), (235, 40, 155))

    def test_missing_unknown_or_incorrect_metadata_cannot_change_ruler_semantics(self):
        mutations = [lambda value: value.pop('overlay'), lambda value: value.pop('opacity'),
                     lambda value: value.pop('theme'), lambda value: value.pop('settingsDismissedForRuler'),
                     lambda value: value.update(overlay=False), lambda value: value.update(overlay=1),
                     lambda value: value.update(opacity=.14), lambda value: value.update(theme='system'),
                     lambda value: value.update(settingsDismissedForRuler=False),
                     lambda value: value.update(dimmed=True), lambda value: value.update(expectedRGB=[245, 148, 205]),
                     lambda value: value.update(extra=True)]
        for index, mutate in enumerate(mutations):
            row = self.fixture()
            mutate(row['presentation'])
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                self.verify(row)

    def test_unbound_or_wrong_control_frame_is_rejected(self):
        for filename in ('mouse-633-zoom-settings-after-guest-2.png',
                         'mouse-633-zoom-settings.png', 'mouse-633-zoom-popover-after-guest-0.png'):
            row = self.fixture()
            row['filename'] = filename
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                self.verify(row)


if __name__ == '__main__':
    unittest.main()
