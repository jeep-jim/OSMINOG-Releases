import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('passive_native', Path(__file__).with_name('mouse656-desktop-observe-native.py'))
wrapper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wrapper)

# Real, short-lived subprocesses exercise exit propagation and owned cleanup.
# These fixtures do not claim to execute macOS APIs or capture an OS display.
OBSERVER = '''
import json, os, pathlib, subprocess, sys, time
output, mode = pathlib.Path(sys.argv[1]), sys.argv[2]
if mode == 'start-failure':
    sys.exit(9)
ready = [] if mode == 'malformed' else {'schema': 1, 'observerStarted': True, 'pid': os.getpid()}
(output/'ready.tmp').write_text(json.dumps(ready))
(output/'ready.tmp').replace(output/'ready.json')
if mode == 'orphan':
    program = 'import os,signal,pathlib,sys,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);pathlib.Path(sys.argv[1]).write_text(str(os.getpid()));time.sleep(30)'
    subprocess.Popen([sys.executable, '-c', program, str(output/'child.pid')])
    while not (output/'child.pid').exists():
        time.sleep(.01)
    sys.exit(6)
if mode == 'unexpected-exit':
    time.sleep(.08)
    sys.exit(6)
while mode == 'hang' or not (output/'stop-requested.json').exists():
    time.sleep(.01)
(output/'status.json').write_text(json.dumps({'finished': True, 'diagnosticsFailure': []}))
'''


class ObserverTests(unittest.TestCase):
    def run_case(self, mode, native_code):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'macos-observation'
            native = [sys.executable, '-B', '-c', 'import time,sys;time.sleep(.15);sys.exit(' + str(native_code) + ')']
            observer = [sys.executable, '-B', '-c', OBSERVER, str(output), mode]
            code = wrapper.observe_native(native, output, observer, startup_seconds=1,
                                          stop_seconds=.3, poll_seconds=.01)
            report = json.loads((output / 'wrapper.json').read_text())
            child_file = output / 'child.pid'
            if child_file.exists():
                pid = int(child_file.read_text())
                deadline = time.monotonic() + 1
                while True:
                    state = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
                    if not state or state.startswith('Z') or time.monotonic() >= deadline:
                        break
                    time.sleep(.01)
                report['fixtureChildStillRunning'] = bool(state and not state.startswith('Z'))
            return code, report

    def test_native_failure_is_preserved_with_successful_observer(self):
        code, report = self.run_case('normal', 7)
        self.assertEqual((code, report['nativeExitCode'], report['observerExitCode']), (7, 7, 0))
        self.assertTrue(report['observerReady'])
        self.assertEqual(report['diagnosticsFailure'], [])

    def test_compile_or_start_failure_does_not_override_native_success(self):
        code, report = self.run_case('start-failure', 0)
        self.assertEqual((code, report['nativeExitCode']), (0, 0))
        self.assertFalse(report['observerReady'])
        self.assertTrue(any(row['phase'] == 'observerStart' for row in report['diagnosticsFailure']))

    def test_malformed_readiness_does_not_override_native_failure(self):
        code, report = self.run_case('malformed', 8)
        self.assertEqual((code, report['nativeExitCode']), (8, 8))
        self.assertTrue(any(row['phase'] == 'observerStart' for row in report['diagnosticsFailure']))

    def test_unexpected_observer_exit_does_not_override_native_failure(self):
        code, report = self.run_case('unexpected-exit', 4)
        self.assertEqual((code, report['nativeExitCode'], report['observerExitCode']), (4, 4, 6))
        self.assertTrue(any(row['phase'] == 'observerExit' for row in report['diagnosticsFailure']))

    def test_unresponsive_observer_is_stopped_without_overriding_native(self):
        code, report = self.run_case('hang', 3)
        self.assertEqual((code, report['nativeExitCode']), (3, 3))
        self.assertIn(report['observerExitCode'], (-15, -9))
        self.assertTrue(any(row['phase'] == 'observerStop' for row in report['diagnosticsFailure']))

    def test_exited_observer_cannot_leave_its_capture_child_running(self):
        code, report = self.run_case('orphan', 12)
        self.assertEqual((code, report['nativeExitCode'], report['observerExitCode']), (12, 12, 6))
        self.assertFalse(report['fixtureChildStillRunning'])

    def test_diagnostic_setup_failure_still_executes_native(self):
        with tempfile.TemporaryDirectory() as temporary:
            native = [sys.executable, '-B', '-c', 'import sys;sys.exit(11)']
            with patch.object(Path, 'mkdir', side_effect=PermissionError('owned diagnostic fixture unavailable')):
                code = wrapper.observe_native(native, Path(temporary) / 'macos-observation', ['unused-observer'])
            self.assertEqual(code, 11)

    def test_ci_guard_refuses_non_macos_execution(self):
        with self.assertRaisesRegex(ValueError, 'owned Mac publisher CI'):
            wrapper.guarded_output(Path('/tmp/macos-observation'), environment={}, platform='linux')


if __name__ == '__main__':
    unittest.main()
