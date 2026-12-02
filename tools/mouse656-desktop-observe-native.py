#!/usr/bin/env python3
"""Run unchanged native acceptance with a separate, non-authoritative observer."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def write(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def guarded_output(output, environment=os.environ, platform=sys.platform):
    required = {'CI': 'true', 'GITHUB_ACTIONS': 'true', 'RUNNER_OS': 'macOS',
                'GITHUB_REPOSITORY': 'jeep-jim/OSMINOG-Releases',
                'GITHUB_REF': 'refs/heads/mouse/publish56-desktop'}
    if platform != 'darwin' or any(environment.get(key) != value for key, value in required.items()):
        raise ValueError('Passive observer is restricted to the owned Mac publisher CI')
    temporary = Path(environment.get('RUNNER_TEMP', '/invalid')).resolve()
    output = output.resolve()
    if output.name != 'macos-observation' or not output.is_relative_to(temporary) or output.exists():
        raise ValueError('Fresh macos-observation directory under RUNNER_TEMP required')
    return output


def observe_native(command, output, observer_command, *, startup_seconds=45, stop_seconds=5, poll_seconds=0.1):
    """All observer failures are diagnostic; the native return code is retained."""
    try:
        output.mkdir(parents=True, exist_ok=False)
        log = (output / 'observer.log').open('w', encoding='utf-8')
    except OSError as error:
        failure = {'diagnosticsFailure': [{'phase': 'observerSetup', 'message': str(error)}]}
        print(json.dumps(failure), file=sys.stderr, flush=True)
        try:
            write(output / 'wrapper.json', failure)
        except OSError:
            pass
        code = subprocess.call(command)
        return code if code >= 0 else 128 - code
    report = {'schema': 1, 'startedAt': timestamp(), 'wrapperPID': os.getpid(), 'nativeCommand': command,
              'nativeExitCode': None, 'diagnosticsFailure': [], 'observerReady': False,
              'inputPosted': False, 'permissionRequested': False,
              'execution': {key: os.environ.get(key) for key in ('GITHUB_REPOSITORY', 'GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT')}}
    observer = native = None
    cancellation = {'signal': None}
    original_handlers = {}

    def note(phase, error):
        report['diagnosticsFailure'].append({'phase': phase, 'at': timestamp(), 'message': str(error)[:1000]})

    def save():
        try:
            write(output / 'wrapper.json', report)
        except OSError as error:
            print('Passive observer report write failed: ' + str(error), file=sys.stderr, flush=True)

    def cancel(number, _frame):
        cancellation['signal'] = number
        if native is not None and native.poll() is None:
            try:
                native.send_signal(number)
            except OSError:
                pass

    def stop_observer():
        if observer is None:
            return
        try:
            write(output / 'stop-requested.json', {'at': timestamp(), 'nativeExitCode': report['nativeExitCode']})
            deadline = time.monotonic() + stop_seconds
            while observer.returncode is None and time.monotonic() < deadline:
                try:
                    status = json.loads((output / 'status.json').read_text(encoding='utf-8'))
                    if isinstance(status, dict) and status.get('finished') is True:
                        time.sleep(0.1)
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(poll_seconds)
            else:
                if observer.returncode is None:
                    note('observerStop', 'Observer did not report a completed bounded stop')
        except OSError as error:
            note('observerStop', error)
        finally:
            # We never poll/wait the launcher before group cleanup. Even if it
            # exits during startup, its unreaped PID reserves the group identity
            # until all owned children have been stopped, preventing PID reuse.
            if observer.returncode is None:
                try:
                    os.killpg(observer.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                except OSError as error:
                    note('observerGroupStop', error)
                time.sleep(0.2)
                try:
                    os.killpg(observer.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError as error:
                    note('observerGroupKill', error)
                try:
                    observer.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired) as error:
                    note('observerForcedStop', error)
            report['observerExitCode'] = observer.returncode
            if observer.returncode != 0:
                note('observerExit', 'Observer returned ' + str(observer.returncode))
        try:
            status = json.loads((output / 'status.json').read_text(encoding='utf-8'))
            if not isinstance(status, dict):
                raise ValueError('Malformed observer status')
            report['observerDiagnosticsFailure'] = status.get('diagnosticsFailure', [])
            report['observerStatusAvailable'] = True
        except (OSError, ValueError) as error:
            report['observerStatusAvailable'] = False
            note('observerStatus', error)

    result = 127
    try:
        for number in (signal.SIGTERM, signal.SIGINT):
            original_handlers[number] = signal.signal(number, cancel)
        save()
        try:
            observer = subprocess.Popen(observer_command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            report['observerLauncherPID'] = observer.pid
            deadline = time.monotonic() + startup_seconds
            while time.monotonic() < deadline and not cancellation['signal']:
                ready_file = output / 'ready.json'
                if ready_file.is_file():
                    ready = json.loads(ready_file.read_text(encoding='utf-8'))
                    if not isinstance(ready, dict) or ready.get('schema') != 1 or ready.get('observerStarted') is not True or type(ready.get('pid')) is not int:
                        raise ValueError('Malformed observer readiness')
                    report.update(observerReady=True, observerPID=ready['pid'], observerReadyRecord=ready)
                    break
                time.sleep(poll_seconds)
            if not report['observerReady'] and not cancellation['signal']:
                raise TimeoutError('Observer did not start within its bounded readiness period')
        except (OSError, ValueError, RuntimeError, TimeoutError) as error:
            note('observerStart', error)
        save()
        if cancellation['signal']:
            result = 128 + cancellation['signal']
            report['cancelledBeforeNative'] = cancellation['signal']
        else:
            try:
                # The original native argv, environment, stdout/stderr and cwd
                # remain unchanged. No input retry or acceptance substitution.
                native = subprocess.Popen(command)
                report['nativePID'] = native.pid
                try:
                    write(output / 'native-process.json', {'pid': native.pid, 'parentPID': os.getpid(),
                          'startedAt': timestamp(), 'command': command})
                except OSError as error:
                    note('nativeObservation', error)
                save()
                report['nativeExitCode'] = native.wait()
                result = report['nativeExitCode'] if report['nativeExitCode'] >= 0 else 128 - report['nativeExitCode']
            except OSError as error:
                report['nativeStartError'] = str(error)
                result = 127
    finally:
        stop_observer()
        report.update(finishedAt=timestamp(), returnedExitCode=result, cancellationSignal=cancellation['signal'])
        save()
        log.close()
        for number, handler in original_handlers.items():
            signal.signal(number, handler)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation-output', type=Path, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('The unchanged native command is required after --')
    output = guarded_output(args.observation_output)
    observer = ['xcrun', 'swift', str(Path(__file__).with_name('mouse656-desktop-macos-observer.swift')),
                '--output', str(output), '--max-seconds', '7200']
    return observe_native(command, output, observer)


if __name__ == '__main__':
    sys.exit(main())
