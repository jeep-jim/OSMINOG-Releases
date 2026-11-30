"""Keep the imported Mac47 task checker identical to its exact source copy."""
import ast
import hashlib
import json
from pathlib import Path
import pathlib
import runpy
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parent
SOURCE = TOOLS / 'mouse647-source' / 'tools' / 'mouse-631-acceptance.py'


class ExactTaskSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reuse = runpy.run_path(str(TOOLS / 'mouse647-reuse.py'))
        tree = reuse['adapted_tree']('mouse632-release.py')
        guards = [node for node in ast.walk(tree)
                  if isinstance(node, ast.If)
                  and any(isinstance(child, ast.Raise)
                          and isinstance(child.exc, ast.Call)
                          and isinstance(child.exc.func, ast.Name)
                          and child.exc.func.id == 'ValueError'
                          and len(child.exc.args) == 1
                          and isinstance(child.exc.args[0], ast.Constant)
                          and child.exc.args[0].value == 'Source and independent task checkers differ'
                          for child in node.body)]
        if len(guards) != 1:
            raise AssertionError('The actual source byte-equality guard must remain unique')
        cls.guard = compile(ast.fix_missing_locations(ast.Module(body=guards, type_ignores=[])),
                            '<actual-publisher-task-byte-guard>', 'exec')

    def test_current_reader_matches_pinned_source_bytes(self):
        raw = SOURCE.read_bytes()
        inventory = json.loads((TOOLS / 'mouse647-source-files.json').read_text())
        self.assertEqual(hashlib.sha256(raw).hexdigest(), inventory['tools/mouse-631-acceptance.py'])
        self.assertEqual((TOOLS / 'mouse647-task-evidence.py').read_bytes(), raw)

    def test_preparation_refreshes_the_task_reader_without_rewriting_its_identity(self):
        tree = ast.parse((TOOLS / 'mouse647-prepare.py').read_text())
        loops = [node for node in ast.walk(tree) if isinstance(node, ast.For)
                 and isinstance(node.target, ast.Tuple)
                 and [item.id if isinstance(item, ast.Name) else None for item in node.target.elts]
                 == ['input_name', 'output_name', 'old', 'new']]
        self.assertEqual(len(loops), 1)
        mapping = ast.literal_eval(loops[0].iter)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            (source / 'tools').mkdir(parents=True)
            target = root / 'publisher-tools'
            target.mkdir()
            for name in {row[0] for row in mapping} | {'mouse-631-acceptance.py'}:
                # Only the task reader is under test here. The other entries
                # need explicit copy-loop fixtures, not native acceptance data.
                raw = (SOURCE.read_bytes() if name == 'mouse-631-acceptance.py'
                       else ('synthetic preparation-copy fixture: ' + name + '\n').encode())
                (source / 'tools' / name).write_bytes(raw)
            output = target / 'mouse647-task-evidence.py'
            output.write_bytes(b'stale previous task checker\n')
            code = compile(ast.fix_missing_locations(ast.Module(body=loops, type_ignores=[])),
                           '<actual-preparation-copy-loop>', 'exec')
            exec(code, {'source': source, 'TOOLS': target})
            self.assertEqual(output.read_bytes(), SOURCE.read_bytes())

    def run_actual_guard(self, *, source_suffix=b'', independent_suffix=b''):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'imported'
            tools = root / 'tools'
            output.mkdir()
            tools.mkdir()
            (output / 'mouse-631-acceptance.py').write_bytes(SOURCE.read_bytes() + source_suffix)
            (tools / 'mouse647-task-evidence.py').write_bytes(
                (TOOLS / 'mouse647-task-evidence.py').read_bytes() + independent_suffix)
            exec(self.guard, {'OUT': output, 'pathlib': pathlib,
                              '__file__': str(tools / 'mouse647-release.py')})

    def test_actual_import_guard_accepts_the_exact_source_copy(self):
        self.run_actual_guard()

    def test_actual_import_guard_rejects_changed_imported_source(self):
        with self.assertRaisesRegex(ValueError, 'Source and independent task checkers differ'):
            self.run_actual_guard(source_suffix=b'\n')

    def test_actual_import_guard_rejects_changed_independent_copy(self):
        with self.assertRaisesRegex(ValueError, 'Source and independent task checkers differ'):
            self.run_actual_guard(independent_suffix=b'\n')


if __name__ == '__main__':
    unittest.main()
