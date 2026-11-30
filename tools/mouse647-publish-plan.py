#!/usr/bin/env python3
"""Allow only an exact ready Mac47 candidate; never schedule Windows or Linux."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = '6.0.47'
TRIGGER = 'Mouse Browser 6.0.47: publish pinned source and verified Mac packages'
CLAIMS = ('source', 'sourceMerge', 'sourcePR', 'run', 'artifact', 'verificationArtifact',
          'sourceAttempt', 'sourceJob', 'archiveSHA256', 'verificationSHA256')
PACKAGES = {'Mouse-Browser-6.0.47-mac-arm64.dmg', 'Mouse-Browser-6.0.47-mac-arm64.zip'}


def need(value, message):
    if not value:
        raise ValueError('Mouse47 publication: ' + message)


def read_plan(root=ROOT):
    for forbidden in ('6.0.47-windows-x64', '6.0.47-linux-x64'):
        need(not (root / 'staging/mouse' / forbidden).exists(), 'Only Mac47 is authorized')
    stage = root / 'staging/mouse/6.0.47-arm64'
    file = stage / 'pin.json'
    need(file.is_file() and not file.is_symlink(), 'missing or linked platform pin')
    value = json.loads(file.read_text())
    need(value.get('version') == VERSION and type(value.get('ready')) is bool, 'invalid version/readiness')
    need(set(value.get('packages', {})) == PACKAGES, 'unexpected package names')
    runpy.run_path(str(ROOT / 'tools/mouse647-flash-evidence.py'))['validate_pin'](value)
    owner = stage / 'PUBLISH_OWNER'
    if not value['ready']:
        need(not owner.exists() and all(value.get(key) is None for key in CLAIMS), 'unready pin claims acceptance/provenance')
        need(all(item == {'size': None, 'sha256': None} for item in value['packages'].values()), 'unready pin claims package bytes')
    else:
        need(owner.is_file() and not owner.is_symlink() and owner.read_text().strip() == TRIGGER, 'ready pin lacks its exact owner trigger')
    return value


def publication_ready(platform, *, root=ROOT, load=runpy.run_path):
    need(platform == 'macos-arm64', 'only Mac arm64 is authorized')
    value = read_plan(root)
    if not value['ready']:
        return False
    with redirect_stdout(sys.stderr):
        load(str(root / 'tools/mouse647-release.py'))['validate']()
    return True


def require_ready(platform):
    need(publication_ready(platform), 'exact native-tested Mac47 candidate must be ready')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected macos-arm64')
    ready = publication_ready(sys.argv[1])
    print('publish=' + str(ready).lower())
    if ready:
        print('source=' + read_plan()['source'])
