"""Exercise preflight shell failure handling; fake xcrun is not native AX proof."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/publish-mouse647.yml'
STEP = 'Resolve owned CI runner network prompt'
HELPER = 'mouse647-source-checkout/tools/mouse-647-macos-ci-prompts.swift'
RECEIPT = 'mouse647-release/mouse-647-ci-prompts.json'


def preflight():
    workflow = WORKFLOW.read_text()
    pattern = r'^      - name: ' + re.escape(STEP) + r'\n(.*?)(?=^      - |\Z)'
    blocks = list(re.finditer(pattern, workflow, re.MULTILINE | re.DOTALL))
    if len(blocks) != 1:
        raise AssertionError('Fresh preflight must appear once')
    block = blocks[0]
    declaration, script = block.group(1).split('        run: |\n', 1)
    if declaration != '        shell: bash\n':
        raise AssertionError('Fresh preflight must run unconditionally and fail the job on error')
    script = '\n'.join(line.removeprefix('          ') for line in script.splitlines()) + '\n'
    return workflow, block.start(), script


class FreshPromptPreflight47(unittest.TestCase):
    def test_bound_helper_runs_after_checkout_verification_before_any_installed_checks(self):
        workflow, index, _ = preflight()
        self.assertLess(workflow.index('python3 tools/mouse647-fresh-source.py mouse647-source-checkout'), index)
        self.assertLess(index, workflow.index('      - name: Verify installed DMG and actual previous-version replacement'))
        self.assertIn('            mouse647-release/*.json\n', workflow)

    def test_real_shell_stops_on_self_test_or_live_helper_failure(self):
        _, _, script = preflight()
        expected = [['swift', HELPER, '--self-test'], ['swift', HELPER, '--output', RECEIPT]]
        for failed_argument, exit_status, expected_calls in (('', 0, expected), ('--self-test', 37, expected[:1]),
                                                           ('--output', 37, expected)):
            with self.subTest(failed_argument=failed_argument), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                executable = root / 'xcrun'
                executable.write_text('#!/usr/bin/env python3\n'
                    'import json, os, sys\n'
                    'with open(os.environ["MOUSE647_PROMPT_TEST_LOG"], "a") as stream:\n'
                    '    stream.write(json.dumps(sys.argv[1:]) + "\\n")\n'
                    'sys.exit(37 if os.environ["MOUSE647_PROMPT_TEST_FAIL"] in sys.argv[1:] else 0)\n')
                executable.chmod(0o700)
                log = root / 'calls.jsonl'
                environment = dict(os.environ, PATH=str(root) + os.pathsep + os.environ.get('PATH', ''),
                    MOUSE647_PROMPT_TEST_LOG=str(log), MOUSE647_PROMPT_TEST_FAIL=failed_argument)
                result = subprocess.run(['bash', '-c', script], cwd=root, env=environment, capture_output=True,
                                        text=True, timeout=5)
                self.assertEqual(result.returncode, exit_status, result.stderr)
                self.assertEqual([json.loads(line) for line in log.read_text().splitlines()], expected_calls)


if __name__ == '__main__':
    unittest.main()
