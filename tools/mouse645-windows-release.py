#!/usr/bin/env python3
"""Publish Windows645 only after retained, account/UI, RTC and public-service gates."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('mouse645-windows-reuse.py')))['load'](
    'mouse637-windows-release.py', namespace=globals())
_extra645 = runpy.run_path(str(Path(__file__).with_name('mouse645-windows-extra-evidence.py')))
_new645 = runpy.run_path(str(Path(__file__).with_name('mouse645-new-evidence.py')))
_source645 = runpy.run_path(str(Path(__file__).with_name('mouse645-source.py')))
_services645 = runpy.run_path(str(Path(__file__).with_name('mouse645-readiness.py')))
_rtc645 = runpy.run_path(str(Path(__file__).with_name('mouse645-flash-evidence.py')))
_windows_current = runpy.run_path(str(Path(__file__).with_name('mouse645-windows-current.py')))
FLAT_HELPERS = tuple(_windows_current['HELPERS']) + (
    'mouse-windows-verify.py', 'mouse-631-acceptance.py', 'mouse-update.cjs',
    'legacy629-update.cjs', 'legacy642-update.cjs')
_original645_import = import_candidate
_original645_publish = publish
_original645_pin = pin
_original645_template = validate_template
_original645_verify = verify_installed
_original645_channel = channel
WINDOWS_MODULES = ('mouse645-windows-release.py', 'mouse645-windows-reuse.py',
    'mouse645-windows-current.py', 'mouse645-windows-extra-evidence.py',
    'mouse645-windows-upgrade-evidence.py', 'mouse645-windows-update-button-evidence.py',
    'mouse645-windows-performance-evidence.py', 'mouse645-windows-public-channel.py',
    'mouse645-windows-display-evidence.py', 'mouse645-performance-evidence.py',
    'mouse645-source.py', 'mouse645-source-files.json', 'mouse645-reuse.py',
    'mouse645-new-evidence.py', 'mouse645-flash-evidence.py', 'mouse645-readiness.py')


def windows_contract():
    return {'runtimeVersion': VERSION, 'platform': 'win32', 'arch': 'x64',
            'sourceAndFreshInstalled': True, 'savedReportAcceptedAsInput': False,
            'nativeJobs': ['mouse-windows-x64', 'mouse-windows-x64-modern'],
            'sameInstallerBothNativeJobs': True, 'sameInstalledBinaryForCurrentGates': True,
            'native645Step': 'Verify installed Windows645 account, profile and Flash UI',
            'currentGateBindings': ['polish643', 'sync644', 'identity645', 'account645'],
            'legacy629Baseline': PREVIOUS_WINDOWS,
            'publishedPredecessor': runpy.run_path(str(Path(__file__).with_name('mouse645-windows-reuse.py')))[
                'previous']('win32'),
            'windowsParentHandlesLocked': True, 'reparsePointsRejected': True,
            'dependencies': {name: sha(Path(__file__).with_name(name).read_bytes()) for name in WINDOWS_MODULES}}


def validate_contracts():
    schema = json.loads(_source645['read_bytes'](STAGE, 'evidence.schema.json'))
    if schema.get('x-windows645ReleaseGate') != windows_contract():
        raise ValueError('Reviewed Windows645 publication dependency/binary contract differs')
    _extra645['validate_contract'](STAGE)
    _new645['validate_contract'](STAGE, 'win32', 'x64')
    _services645['validate_contract'](STAGE)
    _rtc645['validate_contract'](STAGE, 'win32')


def pin():
    value = _original645_pin()
    _extra645['validate_pin'](value, 'win32')
    _rtc645['validate_pin'](value)
    validate_contracts()
    return value


def validate_template():
    value = _original645_template()
    _extra645['validate_pin'](value, 'win32')
    _rtc645['validate_pin'](value)
    validate_contracts()
    return value


def rtc_context():
    return {**globals(), 'PIN': pin()}


def import_candidate():
    _original645_import()
    value = pin()
    _source645['fetch'](api, SOURCE, value['source'], OUT, flat_helpers=FLAT_HELPERS)
    _extra645['import_extra'](globals(), 'win32')
    _rtc645['import_source'](rtc_context(), platform='win32')


def verify_installed():
    validate_contracts()
    _source645['verify'](OUT, flat_helpers=FLAT_HELPERS)
    _original645_verify()
    environment = {key: value for key, value in os.environ.items() if key not in ('GH_TOKEN', 'GITHUB_TOKEN')}
    subprocess.run([sys.executable, str(OUT / 'tools/mouse-645-windows-verify.py'), '--output', str(OUT)],
                   cwd=OUT, env=environment, check=True, timeout=3720)
    _extra645['fresh'](globals(), 'win32')


def publish():
    validate_contracts()
    _source645['verify'](OUT, flat_helpers=FLAT_HELPERS)
    _extra645['fresh'](globals(), 'win32')
    _rtc645['before_publication'](rtc_context(), platform='win32')
    _services645['require_ready'](OUT, stage=STAGE, phase='publish')
    _original645_publish()


def channel():
    validate_contracts()
    _source645['verify'](OUT, flat_helpers=FLAT_HELPERS)
    _rtc645['before_publication'](rtc_context(), platform='win32')
    _services645['require_ready'](OUT, stage=STAGE, phase='channel')
    _original645_channel()


if __name__ == '__main__':
    actions = {'validate-template': validate_template, 'import': import_candidate,
               'verify': verify_installed, 'publish': publish, 'channel': channel}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        raise SystemExit('Expected validate-template, import, verify, publish or channel')
    if sys.argv[1] != 'validate-template':
        runpy.run_path(str(Path(__file__).with_name('mouse645-publish-plan.py')))['require_ready']('windows-x64')
    actions[sys.argv[1]]()
