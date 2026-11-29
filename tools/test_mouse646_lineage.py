"""646 adapter rejection tests. Synthetic trees and facts are not native acceptance."""
import ast
import copy
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parent
REUSE = runpy.run_path(str(TOOLS / 'mouse646-reuse.py'))
ZOOM = runpy.run_path(str(TOOLS / 'mouse646-zoom-evidence.py'))

class Release646Lineage(unittest.TestCase):
    def test_actual645_update_route_requires_all_four_native_controls(self):
        for platform in ('darwin', 'win32'):
            tree = REUSE['adapted_tree']('mouse637-update-button-evidence.py', platform=platform)
            code = ast.unparse(tree)
            self.assertIn("['#settings-button', '#settings-sidebar-update', '#update-download', '#update-install']", code)
            for check in ("event.get('trusted') is True", "event in events", "old['executable']", 'updaterBlobSHA'):
                self.assertIn(check, code)
            assignments = [node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                           and any(isinstance(target, ast.Tuple) and
                                   [item.id for item in target.elts] == ['VERSION', 'PREVIOUS']
                                   for target in node.targets)]
            self.assertEqual(len(assignments), 1)
            self.assertEqual(ast.literal_eval(assignments[0].value), ('6.0.46', '6.0.45'))

    def test_new_route_adapter_rejects_a_missing_changed_or_duplicate_frozen_predicate(self):
        scope = REUSE['adapted_tree'].__globals__
        base = scope['BASE']
        original = ast.parse("['#version-button', '#update-download', '#update-install']", mode='eval').body
        for corruption in ('missing', 'changed', 'duplicate'):
            tree = base['adapted_tree']('mouse637-update-button-evidence.py')
            matched = []
            class Corrupt(ast.NodeTransformer):
                def visit_List(self, node):
                    node = self.generic_visit(node)
                    if ast.dump(node) == ast.dump(original):
                        matched.append(node)
                        if corruption == 'missing': return ast.List(elts=[], ctx=ast.Load())
                        if corruption == 'duplicate': return ast.Tuple(elts=[node, copy.deepcopy(node)], ctx=ast.Load())
                        node.elts[0].value = '#unapproved-target'
                    return node
            tree = Corrupt().visit(tree)
            self.assertEqual(len(matched), 1)
            with self.subTest(corruption=corruption), patch.dict(scope, {
                    'BASE': {**base, 'adapted_tree': lambda *_args, **_kwargs: copy.deepcopy(tree)}}):
                with self.assertRaisesRegex(ValueError, 'exactly one frozen three-button predicate'):
                    REUSE['adapted_tree']('mouse637-update-button-evidence.py')

    def test_zoom_ruler_requires_exact_restored_settings_state_and_original_palette(self):
        for kind in ('popover', 'settings'):
            presentation = {'kind': kind, 'dimmed': False, 'expectedRGB': [235, 40, 155]}
            if kind == 'settings': presentation['settingsDismissedForRuler'] = True
            row = {'filename': 'mouse-633-zoom-' + kind + '-before-guest-0.png', 'presentation': presentation}
            self.assertEqual(ZOOM['expected_rgb'](row), (235, 40, 155))
            mutations = [lambda p: p.update(dimmed=True), lambda p: p.update(dimmed=0),
                         lambda p: p.update(expectedRGB=[202, 34, 133]), lambda p: p.update(unknown=True)]
            if kind == 'settings':
                mutations += [lambda p: p.pop('settingsDismissedForRuler'),
                              lambda p: p.update(settingsDismissedForRuler=False),
                              lambda p: p.update(settingsDismissedForRuler=1)]
            for mutation in mutations:
                bad = copy.deepcopy(row); mutation(bad['presentation'])
                with self.assertRaises(ValueError): ZOOM['expected_rgb'](bad)
        code = ast.unparse(REUSE['adapted_tree']('mouse633-owner-feedback-evidence.py'))
        self.assertIn("data.get('settingsDismissedForRuler') is (kind == 'settings')", code)
        self.assertIn("abs(actual['width'] - expected['width']) <= 3", code)
        self.assertIn("actual['count'] >= (actual['width'] - 2) * (actual['height'] - 2)", code)

if __name__ == '__main__':
    unittest.main()
