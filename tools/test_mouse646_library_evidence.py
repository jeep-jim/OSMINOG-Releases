"""Synthetic rejection checks for646's unshaded library; never native proof."""
import ast
import copy
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).parent
OLD = runpy.run_path(str(ROOT / 'test_mouse637_sidebar_library_evidence.py'))
L = runpy.run_path(str(ROOT / 'mouse646-library-actions-evidence.py'))
F = runpy.run_path(str(ROOT / 'mouse646-features-evidence.py'))
REUSE = runpy.run_path(str(ROOT / 'mouse646-reuse.py'))


def library_verify(fixture):
    report, owners, inputs, evidence, captures = fixture
    return L['verify'](report, owners, evidence=evidence, pid=11, platform='linux', inputs=inputs,
                       input_check=F['input_event'], origin=OLD['ORIGIN'], captures=captures)


def native_capture_check():
    # Exercise the actual retained final pixel predicate without inventing a
    # complete successful native/restart ledger for this isolated unit test.
    tree = REUSE['adapted_tree']('mouse637-features-evidence.py')
    verify = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'verify')
    loops = [node for node in verify.body if isinstance(node, ast.For)
             and ast.unparse(node.iter) == 'enumerate(captures)']
    assert len(loops) == 1
    wrapper = ast.parse('def check(captures, write_capture_count, pid, restart_pid, evidence, additional_witnesses, witness_specs):\n    pass\n')
    wrapper.body[0].body = [copy.deepcopy(loops[0])]
    namespace = {'need': F['need']}
    exec(compile(ast.fix_missing_locations(wrapper), '<actual646-native-capture-predicate>', 'exec'), namespace)
    return namespace['check']


CHECK_CAPTURE = native_capture_check()


def capture_fixture(rgb=(37, 143, 191)):
    owner = OLD['owner'](0)
    native = OLD['native'](owner, x=0, y=0)
    expected = L['guest_probe'](native)
    bounds = {'x': 0, 'y': 0, 'width': 160, 'height': 320}
    data = OLD['png'](list(rgb), width=160, height=320)
    name = 'mouse-637-library-captures-list-light.png'
    mapping = {'scaleX': 1, 'scaleY': 1, 'originX': 0, 'originY': 0}
    row = {'filename': name, 'displayFilename': name[:-4] + '-display.png', 'source': 'globalCapture.acquire(display)',
           'backend': 'synthetic rejection fixture', 'kind': 'screen', 'pid': 11, 'bytes': len(data),
           'sha256': L['sha'](data), 'displaySha256': L['sha'](data), 'pixelSize': {'width': 160, 'height': 320},
           'screenPixelSize': {'width': 160, 'height': 320}, 'display': {'bounds': bounds}, 'contentBounds': bounds,
           'cropPixels': bounds, 'mapping': mapping, 'probes': [], 'attempts': [{'attempt': 1, 'accepted': True}]}
    evidence = L['N']['Evidence']({name: data, row['displayFilename']: data}.__getitem__)
    image = evidence.screen(row)
    x, y, rgba = evidence.pixel(image, mapping, expected['point'])
    row['probes'] = [{**copy.deepcopy(expected), 'x': x, 'y': y, 'actualRGBA': rgba, 'tolerance': 3, 'accepted': True}]
    return row, evidence, expected


def verify_capture(fixture):
    row, evidence, expected = fixture
    CHECK_CAPTURE([row], 1, 11, 22, evidence, {row['filename']: [expected]}, {})


class Library646(unittest.TestCase):
    def test_all_library_views_and_context_menu_use_unshaded_owned_guest(self):
        result = library_verify(OLD['library_fixture']())
        self.assertEqual(len(result['witnesses']), 5)
        for probes in result['witnesses'].values():
            self.assertEqual(probes[-1]['expectedRGB'], [37, 143, 191])
        self.assertTrue(result['summary']['nativeFilesToBothPanes'])

    def test_real_pixel_predicate_rejects_old_dim_palette_and_forged_receipts(self):
        verify_capture(capture_fixture())
        with self.assertRaises(ValueError):
            verify_capture(capture_fixture((32, 123, 164)))
        for mutate in [lambda row: row['probes'][0].update(expectedRGB=[32, 123, 164]),
                       lambda row: row['probes'][0].update(webContentsId=999),
                       lambda row: row['probes'][0].update(tolerance=4),
                       lambda row: row['probes'][0].update(actualRGBA=[37, 143, 191, 0]),
                       lambda row: row['probes'][0]['point'].update(x=99),
                       lambda row: row['attempts'][-1].update(accepted=False)]:
            fixture = capture_fixture(); mutate(fixture[0])
            with self.assertRaises(ValueError): verify_capture(fixture)

    def test_foreign_hidden_and_incomplete_library_proof_still_fails(self):
        for mutate in [lambda report: report.update(ok=False),
                       lambda report: report['samples'][0]['native'][0].update(webContentsId=999),
                       lambda report: report['samples'][0]['native'][0].update(visible=False),
                       lambda report: report['transfers'][0]['received']['files'][0].update(size=1)]:
            fixture = OLD['library_fixture'](); mutate(fixture[0])
            with self.assertRaises(ValueError): library_verify(fixture)


if __name__ == '__main__': unittest.main()
