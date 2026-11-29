#!/usr/bin/env python3
"""Activate the exact646 pair or its explicitly sealed Mac CI-harness derivative."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = '6.0.46'
PLATFORMS = {
    'macos-arm64': ('6.0.46-arm64', 'mouse646-release.py', 'validate',
                    'Mouse Browser 6.0.46: publish pinned source and verified Mac packages'),
    'windows-x64': ('6.0.46-windows-x64', 'mouse646-windows-release.py', 'pin',
                    'Publish verified Mouse Browser 6.0.46 Windows x64'),
}
CLAIMS = ('source', 'sourceMerge', 'sourcePR', 'run', 'artifact', 'verificationArtifact',
          'sourceAttempt', 'sourceJob', 'archiveSHA256', 'verificationSHA256',
          'attempt', 'job', 'artifactSHA256', 'modernJob', 'modernArtifact', 'modernSHA256')
PACKAGES = {'Mouse-Browser-6.0.46-mac-arm64.dmg', 'Mouse-Browser-6.0.46-mac-arm64.zip'}


def derivative(root):
    module = runpy.run_path(str(ROOT / 'tools/mouse646-harness-derivative.py'))
    return module if module['configured'](root) else None


def need(value, message):
    if not value:
        raise ValueError('Mouse645 publication: ' + message)


def read_plan(root=ROOT):
    need(not (root / 'staging/mouse/6.0.46-linux-x64').exists(), 'Linux645 is not authorized')
    pins = {}
    for platform, (folder, _, _, trigger) in PLATFORMS.items():
        stage = root / 'staging/mouse' / folder
        need((stage / 'pin.json').is_file() and not (stage / 'pin.json').is_symlink(),
             'missing or linked platform pin: ' + platform)
        value = json.loads((stage / 'pin.json').read_text(encoding='utf-8'))
        owner = stage / 'PUBLISH_OWNER'
        need(value.get('version') == VERSION and type(value.get('ready')) is bool, 'invalid version/readiness')
        runpy.run_path(str(ROOT / 'tools/mouse646-flash-evidence.py'))['validate_pin'](value)
        packages = (value.get('packages', {}) if platform == 'macos-arm64'
                    else {value.get('package', {}).get('name'): value.get('package', {})})
        names = PACKAGES if platform == 'macos-arm64' else {'Mouse-Browser-6.0.46-Windows-x64.exe'}
        need(set(packages) == names, 'unexpected packages for ' + platform)
        if not value['ready']:
            need(not owner.exists() and all(value.get(key) is None for key in CLAIMS),
                 'unready pin claims publication/provenance')
            need(all(isinstance(item, dict) and item.get('size') is None and item.get('sha256') is None
                     for item in packages.values()), 'unready pin claims package bytes')
        else:
            need(owner.is_file() and not owner.is_symlink() and owner.read_text(encoding='utf-8').strip() == trigger,
                 'ready pin lacks its exact owner trigger')
        pins[platform] = value
    mode = derivative(root)
    if mode is not None:
        mode['validate_plan'](root, pins)
    if all(pin['ready'] for pin in pins.values()) and mode is None:
        for key in ('source', 'sourceMerge', 'sourcePR'):
            need(pins['macos-arm64'].get(key) == pins['windows-x64'].get(key),
                 'Mac and Windows must share the exact merged accepted source: ' + key)
    return pins


def publication_ready(platform, *, root=ROOT, load=runpy.run_path):
    need(platform in PLATFORMS, 'only macos-arm64 and windows-x64 are authorized')
    pins = read_plan(root)
    mode = derivative(root)
    if mode is not None:
        # Windows646 is already published and sealed to3b. This mode can never
        # schedule its publisher, including when a Mac pin/OWNER triggers it.
        if not mode['validate_plan'](root, pins) or platform == 'windows-x64':
            return False
        with redirect_stdout(sys.stderr):
            load(str(root / 'tools/mouse646-release.py'))['validate']()
        return True
    if not all(pin['ready'] for pin in pins.values()):
        return False
    with redirect_stdout(sys.stderr):
        for item, (_folder, module, entry, _trigger) in PLATFORMS.items():
            load(str(root / 'tools' / module))[entry]()
    return True


def require_ready(platform):
    need(publication_ready(platform), 'both exact native-tested platform candidates must be ready')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected macos-arm64 or windows-x64')
    print('publish=' + str(publication_ready(sys.argv[1])).lower())
