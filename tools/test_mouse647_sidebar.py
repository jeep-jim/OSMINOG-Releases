"""Synthetic mutations of the47 reader; never installed-app evidence."""
import copy
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).parent
OLD = runpy.run_path(str(ROOT / 'test_mouse646_sidebar_evidence.py'))
S = runpy.run_path(str(ROOT / 'mouse647-sidebar-focus-evidence.py'))
F = runpy.run_path(str(ROOT / 'mouse647-features-evidence.py'))


def fixture():
    report, owners, inputs = OLD['fixture']()
    report.update(overlay=True, opacity=.5)
    for event in inputs:
        event['source'] = 'CGEvent'
    for sample in report['samples']:
        for block, enabled in ((sample['before'], False), (sample['settings'], True),
                               (sample['settings']['outsideDismissed'], False),
                               (sample['library'], False), (sample['after'], False)):
            shell = block['readback']
            shell['overlay'] = enabled
            block['guest']['mask'] = None
            for page in block['native']:
                page['dim'] = {'requested': False, 'applied': False, 'pending': False, 'error': ''}
            if enabled:
                shell['mask'].update(backdropFilter='none', backgroundColor='rgba(255, 255, 255, 0.5)' if sample['theme'] == 'light' else 'rgba(0, 0, 0, 0.5)')
                shell['settings']['backdropFilter'] = 'none'
        sample['settings']['identities'] = copy.deepcopy(sample['before']['identities'])
        sample['settings']['clickInput'].update(nativeEvents=[], shellEvents=[{'trusted': True, 'x': 100, 'y': 230, 'at': 90}], point={'x': 110, 'y': 250})
    return report, owners, inputs


def verify(values, platform='darwin'):
    report, owners, inputs = values
    return S['verify'](report, owners, pid=11, platform=platform, inputs=inputs,
                       input_check=F['input_event'], origin=OLD['OLD']['ORIGIN'])


def input_facts(values):
    report, _owners, inputs = values
    return {'version': '6.0.47', 'platform': 'darwin', 'arch': 'arm64', 'pid': 11,
            'sidebarFocus': report, 'nativeInputs': inputs,
            'captures': [{'filename': sample['captures']['settings'], 'pid': 11,
                          'contentBounds': {'x': 10, 'y': 20, 'width': 1200, 'height': 800}}
                         for sample in report['samples']]}


class Sidebar647(unittest.TestCase):
    def test_half_opacity_witnesses_and_retained_library_contract(self):
        result = verify(fixture())
        self.assertEqual(len(result['witnesses']), 8)
        for theme, color in [('light', [146, 199, 223]), ('dark', [19, 72, 96])]:
            settings = result['witnesses']['mouse-637-sidebar-settings-' + theme + '.png']
            self.assertEqual(len(settings), 4)
            self.assertTrue(all(witness['expectedRGB'] == color for witness in settings))
            self.assertTrue(all(witness['expectedRGB'] == [37, 143, 191]
                                for witness in result['witnesses']['mouse-637-sidebar-library-' + theme + '.png']))
        self.assertTrue(result['summary']['nativePageGeometryPreserved'])
        self.assertFalse(result['summary']['settingsBlur'])
        F['overlay_input_binding'](input_facts(fixture()))

    def test_old47_material_or_other_platform_cannot_pass(self):
        mutations = [lambda r: r.update(overlay=False), lambda r: r.update(opacity=.14),
                     lambda r: r['samples'][0]['settings']['readback']['mask'].update(backgroundColor='rgba(0, 0, 0, 0.5)'),
                     lambda r: r['samples'][1]['settings']['readback']['mask'].update(backdropFilter='blur(6px)'),
                     lambda r: r['samples'][0]['settings']['readback']['settings'].update(backdropFilter='blur(28px)'),
                     lambda r: r['samples'][0]['settings']['readback']['mask']['bounds'].update(height=700),
                     lambda r: r['samples'][0]['settings']['readback'].update(overlay=False)]
        for index, mutate in enumerate(mutations):
            values = fixture(); mutate(values[0])
            with self.subTest(index=index), self.assertRaises(ValueError): verify(values)
        with self.assertRaises(ValueError): verify(fixture(), platform='linux')
        with self.assertRaises(ValueError): verify(OLD['fixture']())

    def test_native_geometry_documents_and_page_styles_are_preserved(self):
        mutations = [lambda r: r['samples'][0]['settings']['native'][0]['bounds'].update(x=21),
                     lambda r: r['samples'][0]['settings']['native'][0]['viewBounds'].update(width=399),
                     lambda r: r['samples'][0]['after']['native'][1].update(attached=False),
                     lambda r: r['samples'][0]['settings']['guest']['viewport'].update(width=399),
                     lambda r: r['samples'][0]['settings']['readback']['start']['slotBounds'].update(x=501),
                     lambda r: r['samples'][0]['settings']['identities'].pop(),
                     lambda r: r['samples'][0]['settings']['identities'][0].update(timeOrigin=9999),
                     lambda r: r['samples'][0]['settings']['native'][0]['dim'].update(applied=True),
                     lambda r: r['samples'][0]['settings']['guest'].update(mask={'count': 1}),
                     lambda r: r['samples'][0]['settings']['guest']['author'].update(filter='brightness(.5)')]
        for index, mutate in enumerate(mutations):
            values = fixture(); mutate(values[0])
            with self.subTest(index=index), self.assertRaises(ValueError): verify(values)

    def test_ordinary_library_material_and_trusted_clicks_remain_required(self):
        mutations = [lambda r: r['samples'][0]['library']['readback'].update(dimmed=True),
                     lambda r: r['samples'][0]['library']['readback']['library'].update(backdropFilter='none'),
                     lambda r: r['samples'][0]['library']['readback']['library'].update(color='rgb(245, 245, 245)'),
                     lambda r: r['samples'][0]['library']['clickInput']['events'][0].update(trusted=False),
                     lambda r: r['samples'][0]['library']['readback']['chromeWitnesses'][1]['point'].update(y=700),
                     lambda r: r['samples'][0]['library']['closeInput'].update(selector='#unrelated')]
        for index, mutate in enumerate(mutations):
            values = fixture(); mutate(values[0])
            with self.subTest(index=index), self.assertRaises(ValueError): verify(values)

    def test_native_outside_click_reaches_shell_without_activating_guest(self):
        mutations = [lambda r: r['samples'][0]['settings']['clickInput']['nativeEvents'].append({'type': 'mouseDown', 'prevented': True, 'at': 100}),
                     lambda r: r['samples'][0]['settings']['clickInput'].update(shellEvents=[]),
                     lambda r: r['samples'][0]['settings']['clickInput']['shellEvents'][0].update(trusted=False),
                     lambda r: r['samples'][0]['settings']['clickInput']['shellEvents'][0].update(x=float('nan')),
                     lambda r: r['samples'][0]['settings']['clickInput'].update(webContentsId=999),
                     lambda r: r['samples'][0]['settings']['clickInput'].update(consumedBySidebar=False),
                     lambda r: r['samples'][0]['settings']['outsideDismissed']['guest']['clicks'].append({'trusted': True, 'at': 101}),
                     lambda r: r['samples'][0]['settings']['outsideDismissed']['readback'].update(settingsOpen=True)]
        for index, mutate in enumerate(mutations):
            values = fixture(); mutate(values[0])
            with self.subTest(index=index), self.assertRaises(ValueError): verify(values)

    def test_shell_pointer_must_match_native_screen_point_and_captured_process(self):
        mutations = [lambda f: f.update(version='6.0.46'), lambda f: f.update(platform='win32'),
                     lambda f: f['captures'][0].update(pid=12),
                     lambda f: f['captures'][0]['contentBounds'].update(x=99),
                     lambda f: f['sidebarFocus']['samples'][0]['settings']['clickInput']['shellEvents'][0].update(x=0),
                     lambda f: f['captures'].clear(), lambda f: f.update(nativeInputs=[])]
        for index, mutate in enumerate(mutations):
            facts = input_facts(fixture()); mutate(facts)
            with self.subTest(index=index), self.assertRaises(ValueError): F['overlay_input_binding'](facts)


if __name__ == '__main__':
    unittest.main()
