"""Refuse lost profile IDs, mixed UI generations and incomplete66 evidence."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET
import zlib


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PUBLISH = load('profile66_publisher', 'mouse666-android-test-publish.py')
UPGRADE = PUBLISH.upgrade_helper()


def tree(candidate=False):
    result = ET.Element('hierarchy')
    def node(tag, **extra):
        return ET.SubElement(result, 'node', {'package': UPGRADE.PACKAGE, 'resource-id': tag,
            'enabled': 'true', 'bounds': '[10,100][400,300]', **extra})
    if candidate:
        node('home_grid')
        node('home_rooms_strip')
        node('home_private_toggle', selected='false')
    else:
        node('normal_windows', selected='true')
    for ident, title in (('retained-a', 'Fixture A'), ('retained-b', 'Fixture B')):
        node(('home_grid_' if candidate else '') + 'window_' + ident, text=title)
    return result


class SignedWelcomeAndControls(unittest.TestCase):
    @staticmethod
    def screen(tags):
        root = ET.Element('hierarchy')
        for i, tag in enumerate(tags):
            ET.SubElement(root, 'node', {'package': UPGRADE.PACKAGE, 'resource-id': tag,
                'enabled': 'true', 'clickable': 'true', 'focused': 'false',
                'checked': str(tag == 'welcome_language_en').lower(),
                'bounds': f'[5,{100*i}][300,{100*i+90}]'})
        return root

    def test_two_signed_welcome_actions_and_language_selection(self):
        welcome = self.screen(['welcome_screen', 'welcome_language_en', 'welcome_language_ru',
                               'welcome_sign_in', 'welcome_continue'])
        PUBLISH.UI.verify_welcome(welcome, PUBLISH, english=True)
        for tag, attribute, value in [('welcome_sign_in', 'enabled', 'false'),
                                      ('welcome_continue', 'clickable', 'false'),
                                      ('welcome_continue', 'bounds', '[5,301][300,370]'),
                                      ('welcome_language_en', 'checked', 'false')]:
            with self.subTest(tag=tag, attribute=attribute):
                bad = copy.deepcopy(welcome)
                UPGRADE.control(bad, tag).set(attribute, value)
                with self.assertRaises(ValueError):
                    PUBLISH.UI.verify_welcome(bad, PUBLISH, english=True)

    def test_guest_must_reach_home_without_intermediate_avatar_or_other_overlay(self):
        tags = ['home_account', 'home_address', 'home_grid']
        PUBLISH.UI.verify_guest(self.screen(tags), PUBLISH)
        for tag in ('welcome_screen', 'home_sheet', 'account_id', 'avatar_picker'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                PUBLISH.UI.verify_guest(self.screen(tags + [tag]), PUBLISH)

    def test_page_actions_swapped_in_signed_candidate_only(self):
        tags = ['home_page_menu', 'home_address', 'home_windows']
        for candidate in (False, True):
            root = self.screen(tags if candidate else tags[::-1])
            for i, item in enumerate(root.iter('node')):
                item.set('bounds', f'[{100*i},120][{100*i+90},210]')
            UPGRADE.page_controls(root, candidate=candidate)
            with self.assertRaises(ValueError):
                UPGRADE.page_controls(root, candidate=not candidate)
            UPGRADE.control(root, 'home_address').set('bounds', '[3,120][287,210]')
            with self.assertRaises(ValueError):
                UPGRADE.page_controls(root, candidate=candidate)


class ProfileNavigation(unittest.TestCase):
    titles = {'a': 'Fixture A', 'b': 'Fixture B'}

    def test_actual_published665_is_the_only_baseline(self):
        self.assertEqual(UPGRADE.BASELINE['versionCode'], 665)
        self.assertEqual(UPGRADE.BASELINE['size'], 261249930)
        self.assertEqual(UPGRADE.BASELINE['sha256'],
                         '7b668f1d5d809dd28fd6d64a444e737be9e5a7713944e029259d9e3e0ff87d8b')
        self.assertEqual(UPGRADE.BASELINE['signerSha256'], PUBLISH.SIGNER)

    def test_public_and_candidate_home_grid_preserve_the_same_ids(self):
        before = UPGRADE.overview_rows(tree(candidate=True), self.titles)
        result = tree(candidate=True)
        self.assertEqual(before, UPGRADE.overview_rows(result, self.titles))
        self.assertEqual(before['a']['tag'], 'window_retained-a')
        UPGRADE.control(result, 'home_grid_window_retained-a').set('resource-id', 'home_grid_window_replaced-a')
        self.assertNotEqual(before, UPGRADE.overview_rows(result, self.titles))
        with self.assertRaises(ValueError):
            UPGRADE.overview_rows(tree(), self.titles)

    def test_candidate_cannot_hide_private_missing_or_duplicate_windows(self):
        for mutation in ('private', 'missing', 'duplicate', 'wrong-title'):
            value = tree(candidate=True)
            if mutation == 'private': UPGRADE.control(value, 'home_private_toggle').set('selected', 'true')
            if mutation == 'missing': value.remove(UPGRADE.control(value, 'home_grid_window_retained-b'))
            if mutation == 'duplicate': value.append(copy.deepcopy(UPGRADE.control(value, 'home_grid_window_retained-a')))
            if mutation == 'wrong-title': UPGRADE.control(value, 'home_grid_window_retained-b').set('text', 'Fixture A')
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                UPGRADE.overview_rows(value, self.titles)

    def test_focused_address_requires_the_exact_document_not_its_host(self):
        url = 'http://127.0.0.1:4567/a/fixture-token'
        def address_tree(text=url, focused='true', cancel=True):
            value = ET.Element('hierarchy')
            ET.SubElement(value, 'node', {'package': UPGRADE.PACKAGE, 'resource-id': 'home_address',
                'enabled': 'true', 'bounds': '[10,100][400,150]', 'text': text, 'focused': focused})
            if cancel:
                ET.SubElement(value, 'node', {'package': UPGRADE.PACKAGE, 'resource-id': 'home_close_search',
                    'enabled': 'true', 'bounds': '[400,100][450,150]'})
            return value

        UPGRADE.address(address_tree(), url)
        for wrong in ('127.0.0.1', 'http://127.0.0.1:4567', url.replace('/a/', '/b/'),
                      url.replace(':4567', ':4568'), url + '/extra'):
            with self.subTest(text=wrong), self.assertRaises(ValueError):
                UPGRADE.address(address_tree(text=wrong), url)
        for wrong in (address_tree(focused='false'), address_tree(cancel=False)):
            with self.assertRaises(ValueError):
                UPGRADE.address(wrong, url)

    def test_candidate_badging_does_not_accept_baseline_or_debug_package(self):
        report = """package: name='black.mouse.home' versionCode='666' versionName='6.0.66'
sdkVersion:'26'
targetSdkVersion:'35'
application-label:'Mouse'
launchable-activity: name='black.mouse.home.MainActivity'
"""
        PUBLISH.badging(report)
        for changed in (report.replace("versionCode='666'", "versionCode='665'"),
                        report.replace("versionName='6.0.66'", "versionName='6.0.65'"),
                        report + 'application-debuggable\n',
                        report.replace("name='black.mouse.home'", "name='black.mouse.home.debug'")):
            with self.assertRaises(ValueError): PUBLISH.badging(changed)


def png_bytes(overrides=None, uniform=None):
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data) & 0xffffffff)
    pixels = overrides or {}
    rows = b''.join(b'\0' + b''.join(bytes(pixels.get((x, y), uniform or
        ((128, 144, 160, 255) if y < 32 else (96, 112, 128, 255)))) for x in range(24)) for y in range(64))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 24, 64, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def page_frames():
    return [{'file': 'home64-page-' + name + '.png', 'viewBounds': [2, 4, 22, 60], 'matched': True,
             'samples': [{'x': x, 'y': y, 'actual': color, 'expected': color}
                         for y, color in ((10, '#8090a0'), (53, '#607080')) for x in (7, 17)]}
            for name in ('dark', 'reading', 'light')]


class InterfaceEvidence(unittest.TestCase):
    def setUp(self):
        self.reader = PUBLISH.INTERFACE
        self.raw = png_bytes()
        self.proof = {'schema': 'mouse-home64-simplify-v1', 'fixture': True, 'passed': True,
            'physicalPhoneVerified': False,
            'cases': [{'id': name, 'passed': True} for name in sorted(self.reader.UI_CASES)],
            'screenshots': [{'file': name, 'size': len(self.raw), 'sha256': hashlib.sha256(self.raw).hexdigest()}
                for name in sorted(self.reader.UI_SCREENSHOTS)], 'pageFrames': page_frames()}

    def check(self, proof):
        return self.reader.verify_interface_evidence(proof, lambda _: self.raw,
                                                     PUBLISH.BASE.glass_helper().decode_compositor_png)

    def test_missing_privacy_case_and_missing_capture_are_refused(self):
        result = self.check(self.proof)
        self.assertTrue(result['passed'])
        self.assertEqual(len(result['cases']), 11)
        self.assertEqual(len(result['captures']), 9)
        self.assertEqual(result['pageFrames'], self.proof['pageFrames'])
        for mutation in ('private-case', 'capture', 'hash', 'physical'):
            value = copy.deepcopy(self.proof)
            if mutation == 'private-case': value['cases'] = [case for case in value['cases'] if case['id'] != 'private-visit-not-persisted']
            if mutation == 'capture': value['screenshots'].pop()
            if mutation == 'hash': value['screenshots'][0]['sha256'] = '0' * 64
            if mutation == 'physical': value['physicalPhoneVerified'] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): self.check(value)

    def test_missing_duplicate_partial_or_falsely_matched_page_frames_are_refused(self):
        for mutation in ('absent', 'missing', 'duplicate', 'foreign', 'failed', 'claimed-string',
                         'extra-field', 'missing-sample', 'extra-sample', 'reported-color', 'invalid-color'):
            proof = copy.deepcopy(self.proof)
            frames = proof['pageFrames']
            if mutation == 'absent': del proof['pageFrames']
            if mutation == 'missing': frames.pop()
            if mutation == 'duplicate': frames[2] = copy.deepcopy(frames[0])
            if mutation == 'foreign': frames[0]['file'] = 'home64-settings.png'
            if mutation == 'failed': frames[0]['matched'] = False
            if mutation == 'claimed-string': frames[0]['matched'] = 'true'
            if mutation == 'extra-field': frames[0]['assumedPainted'] = True
            if mutation == 'missing-sample': frames[0]['samples'].pop()
            if mutation == 'extra-sample': frames[0]['samples'].append(copy.deepcopy(frames[0]['samples'][0]))
            if mutation == 'reported-color': frames[0]['samples'][0]['actual'] = '#8190a0'
            if mutation == 'invalid-color': frames[0]['samples'][0]['expected'] = '#8090a0ff'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): self.check(proof)

    def test_viewport_bounds_and_all_four_sample_coordinates_are_independent(self):
        for mutation in ('negative-left', 'past-right', 'past-bottom', 'empty', 'too-short',
                         'boolean-bound', 'wrong-quarter', 'wrong-row', 'duplicate-point',
                         'out-of-bounds-point', 'reordered', 'boolean-point'):
            proof = copy.deepcopy(self.proof)
            frame = proof['pageFrames'][0]
            if mutation == 'negative-left': frame['viewBounds'][0] = -1
            if mutation == 'past-right': frame['viewBounds'][2] = 25
            if mutation == 'past-bottom': frame['viewBounds'][3] = 65
            if mutation == 'empty': frame['viewBounds'][2] = 2
            if mutation == 'too-short': frame['viewBounds'][3] = 28
            if mutation == 'boolean-bound': frame['viewBounds'][0] = True
            if mutation == 'wrong-quarter': frame['samples'][0]['x'] += 1
            if mutation == 'wrong-row': frame['samples'][0]['y'] += 1
            if mutation == 'duplicate-point': frame['samples'][1] = copy.deepcopy(frame['samples'][0])
            if mutation == 'out-of-bounds-point': frame['samples'][0]['x'] = 24
            if mutation == 'reordered': frame['samples'].reverse()
            if mutation == 'boolean-point': frame['samples'][0]['x'] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): self.check(proof)

    def test_original_opaque_pixels_override_success_claims_even_after_rebinding_hash(self):
        for mutation in ('black-frame', 'black-with-forged-colors', 'transparent-sample', 'wrong-pixel'):
            proof = copy.deepcopy(self.proof)
            name = 'home64-page-dark.png'
            if mutation.startswith('black'):
                changed = png_bytes(uniform=(0, 0, 0, 255))
            elif mutation == 'transparent-sample':
                changed = png_bytes(overrides={(7, 10): (128, 144, 160, 254)})
            else:
                changed = png_bytes(overrides={(7, 10): (132, 144, 160, 255)})
            if mutation == 'black-with-forged-colors':
                for sample in proof['pageFrames'][0]['samples']:
                    sample.update(actual='#000000', expected='#000000')
            for capture in proof['screenshots']:
                if capture['file'] == name:
                    capture.update(size=len(changed), sha256=hashlib.sha256(changed).hexdigest())
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.reader.verify_interface_evidence(proof, lambda file: changed if file == name else self.raw,
                                                      PUBLISH.BASE.glass_helper().decode_compositor_png)

    def test_rgb_tolerance_accepts_three_but_not_four_and_requires_one_color_per_edge(self):
        for delta in (3, 4):
            proof = copy.deepcopy(self.proof)
            for frame in proof['pageFrames']:
                for sample in frame['samples']:
                    channels = [int(sample['actual'][at:at + 2], 16) + delta for at in (1, 3, 5)]
                    sample['expected'] = '#' + bytes(channels).hex()
            if delta == 3:
                self.assertTrue(self.check(proof)['passed'])
            else:
                with self.assertRaises(ValueError): self.check(proof)
        proof = copy.deepcopy(self.proof)
        proof['pageFrames'][0]['samples'][0]['expected'] = '#8190a0'
        with self.assertRaises(ValueError): self.check(proof)


if __name__ == '__main__':
    unittest.main()
