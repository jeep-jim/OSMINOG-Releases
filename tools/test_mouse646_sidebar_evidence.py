import copy
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).parent
OLD = runpy.run_path(str(ROOT / 'test_mouse637_sidebar_library_evidence.py'))
S = runpy.run_path(str(ROOT / 'mouse646-sidebar-focus-evidence.py'))
F = runpy.run_path(str(ROOT / 'mouse646-features-evidence.py'))


def fixture():
    report, owners, inputs = OLD['sidebar_fixture']()
    seen = []
    for sample in report['samples']:
        def adjust(block, kind=None):
            enabled = kind == 'settings'
            shell = block['readback']
            shell.update(dimmed=enabled, settingsOpen=enabled, libraryOpen=kind == 'library', viewport={'width': 1200, 'height': 800})
            shell['mask'].update(content='""' if enabled else 'none', position='fixed', backdropFilter='blur(6px)', bounds={'x': 0, 'y': 0, 'width': 1200, 'height': 800})
            shell['witness']['point'] = {'x': 572, 'y': 598}
            shell['chromeWitnesses'] = [{'id': 'mouse-646-top-witness', 'point': {'x': 60, 'y': 24}, 'color': 'rgb(37, 143, 191)'},
                                        {'id': 'mouse-646-bottom-witness', 'point': {'x': 60, 'y': 776}, 'color': 'rgb(37, 143, 191)'}]
            dark = sample['theme'] == 'dark'
            surface = {'backgroundColor': 'rgba(21, 29, 42, 0.95)' if dark else 'rgba(247, 249, 253, 0.94)',
                       'color': 'rgb(230, 234, 241)' if dark else 'rgb(27, 38, 56)', 'backgroundImage': 'linear-gradient(fixture)',
                       'backdropFilter': 'blur(28px)', 'borderColor': 'rgba(123, 142, 170, 0.2)'}
            shell['settings'] = copy.deepcopy(surface); shell['library'] = copy.deepcopy(surface)
            block['guest']['witness']['point'] = {'x': 72, 'y': 198}
            block['guest']['clicks'] = copy.deepcopy(seen)
            if not enabled:
                block['guest']['mask'] = None
            for page in block['native']:
                page['dim'] = {'requested': enabled, 'applied': enabled, 'pending': False, 'error': ''}
        adjust(sample['before'])
        adjust(sample['settings'], 'settings')
        settings = sample['settings']
        dismissed = copy.deepcopy(sample['before']); adjust(dismissed)
        settings['outsideDismissed'] = dismissed
        settings['clicks'] = copy.deepcopy(seen)
        clicked = settings['clickInput']
        clicked.update(action='sidebar-dismiss', webContentsId=sample['before']['identities'][0]['webContentsId'], consumedBySidebar=True,
                       nativeEvents=[{'type': 'mouseDown', 'prevented': True, 'at': 100}])
        clicked.pop('events', None)
        settings.pop('closeInput')
        adjust(sample['library'], 'library')
        seen.append({'trusted': True, 'at': len(seen) + 1})
        sample['library']['clicks'] = copy.deepcopy(seen)
        adjust(sample['after'])
    return report, owners, inputs


def verify(f):
    report, owners, inputs = f
    return S['verify'](report, owners, pid=11, platform='linux', inputs=inputs, input_check=F['input_event'], origin=OLD['ORIGIN'])


class Sidebar646(unittest.TestCase):
    def test_full_window_settings_and_undimmed_library_have_independent_physical_witnesses(self):
        result = verify(fixture())
        self.assertEqual(len(result['witnesses']), 8)
        self.assertEqual(len(result['witnesses']['mouse-637-sidebar-settings-light.png']), 4)
        self.assertEqual(result['witnesses']['mouse-637-sidebar-library-dark.png'][0]['expectedRGB'], [37, 143, 191])
        self.assertTrue(result['summary']['nativeOutsideDismissal'])

    def test_partial_backdrop_missing_blur_and_hidden_tray_are_rejected(self):
        for mutate in [lambda r: r['samples'][0]['settings']['readback']['mask']['bounds'].update(height=700),
                       lambda r: r['samples'][0]['settings']['readback']['mask'].update(backdropFilter='none'),
                       lambda r: r['samples'][0]['settings']['readback']['chromeWitnesses'][1]['point'].update(y=700),
                       lambda r: r['samples'][1]['library']['readback'].update(dimmed=True)]:
            f = fixture(); mutate(f[0])
            with self.assertRaises(ValueError): verify(f)

    def test_unconsumed_wrong_owner_and_underlying_page_activation_fail(self):
        for mutate in [lambda r: r['samples'][0]['settings']['clickInput']['nativeEvents'][0].update(prevented=False),
                       lambda r: r['samples'][0]['settings']['clickInput'].update(webContentsId=999),
                       lambda r: r['samples'][0]['settings']['outsideDismissed']['guest']['clicks'].append({'trusted': True, 'at': 101}),
                       lambda r: r['samples'][1]['settings']['outsideDismissed']['readback'].update(settingsOpen=True)]:
            f = fixture(); mutate(f[0])
            with self.assertRaises(ValueError): verify(f)

    def test_every_other_native_input_still_requires_a_trusted_dom_receipt(self):
        f = fixture(); event = f[0]['samples'][0]['library']['clickInput']; event['events'][0]['trusted'] = False
        with self.assertRaises(ValueError): verify(f)

if __name__ == '__main__': unittest.main()
