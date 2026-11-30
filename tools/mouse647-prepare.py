#!/usr/bin/env python3
"""Refresh the reviewable Mac47 source graph and unready contract; never activate."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
STAGE = ROOT / 'staging/mouse/6.0.47-arm64'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh_contract(value):
    if isinstance(value, list):
        return [refresh_contract(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: refresh_contract(item) for key, item in value.items()}
    if isinstance(result.get('validator'), str):
        result['sha256'] = digest(ROOT / result['validator'])
    for key in ('dependencies', 'x-publicationDependencies'):
        if key in result:
            result[key] = {name: digest(TOOLS / name) for name in result[key]}
    return result


def prepare(source):
    source = source.resolve(strict=True)
    if "version:'6.0.47'" not in (source / 'desktop/mouse-build.cjs').read_text():
        raise ValueError('Expected the47 source checkout')
    pin = json.loads((STAGE / 'pin.json').read_text())
    if pin.get('ready') is not False or (STAGE / 'PUBLISH_OWNER').exists():
        raise ValueError('Cannot regenerate an activated or owner-triggered candidate')
    names = set(json.loads((TOOLS / 'mouse646-source-files.json').read_text()))
    names |= {str(path.relative_to(source)) for path in (source / 'desktop').glob('mouse-647-*.cjs') if not path.name.endswith('.test.cjs')}
    names |= {str(path.relative_to(source)) for path in (source / 'tools').glob('mouse-647-*') if path.suffix in ('.cjs', '.py', '.swift')}
    # The Settings reader imports this sibling through Python importlib.
    names.add('tools/mouse-631-acceptance.py')
    names |= {'.github/workflows/mouse-flash-macos47.yml',
              'tools/mouse-port-companion-rtc-check.cjs', 'tools/mouse-port-prepare.py',
              'desktop/port-companion/android/package-artifact.py',
              'desktop/port-companion/android/app/src/main/assets/peer.js',
              'desktop/port-companion/android/app/src/main/assets/peer.html',
              'desktop/port-vendor/toolchain.json', 'desktop/mouse/port-data.js', 'desktop/mouse/flash/transfer.js'}
    pending = list(names)
    while pending:
        name = pending.pop()
        path = source / name
        if not path.is_file():
            raise ValueError('Missing required source: ' + name)
        if path.suffix not in ('.cjs', '.js'):
            continue
        for relative in re.findall(r"(?:require\(|from\s+)[\"'](\.[^\"']+)[\"']", path.read_text()):
            dependency = (path.parent / relative).resolve()
            if dependency.suffix == '.node':
                continue
            if not dependency.suffix:
                dependency = dependency.with_suffix('.js') if dependency.with_suffix('.js').is_file() else dependency.with_suffix('.cjs')
            if not dependency.is_relative_to(source) or not dependency.is_file():
                raise ValueError('Unresolved source graph dependency: ' + name + ': ' + relative)
            key = str(dependency.relative_to(source))
            if key not in names:
                names.add(key)
                pending.append(key)
    snapshot = TOOLS / 'mouse647-source'
    for name in sorted(names):
        target = snapshot / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((source / name).read_bytes())
    (TOOLS / 'mouse647-source-files.json').write_text(json.dumps({name: digest(source / name) for name in sorted(names)}, indent=2) + '\n')
    for input_name, output_name, old, new in (
        ('mouse-631-acceptance.py', 'mouse647-task-evidence.py', '', ''),
        ('mouse-638-acceptance.py', 'mouse647-rendering-evidence.py', 'mouse-631-acceptance.py', 'mouse647-task-evidence.py'),
        ('mouse-639-acceptance.py', 'mouse647-adblock-evidence.py', 'mouse-631-acceptance.py', 'mouse647-task-evidence.py'),
        ('mouse-640-settings-acceptance.py', 'mouse647-settings-evidence.py', 'mouse-631-acceptance.py', 'mouse647-task-evidence.py'),
        ('mouse-641-workspace-acceptance.py', 'mouse647-flexible-workspace-evidence.py', 'mouse-631-acceptance.py', 'mouse647-task-evidence.py'),
        ('mouse-642-controls-acceptance.py', 'mouse647-controls-evidence.py', 'mouse-631-acceptance.py', 'mouse647-task-evidence.py'),
        ('mouse-643-polish-acceptance.py', 'mouse647-polish-evidence.py', 'mouse-631-acceptance.py', 'mouse647-task-evidence.py'),
        ('mouse-644-sync-acceptance.py', 'mouse647-sync-evidence.py', 'mouse-643-polish-acceptance.py', 'mouse647-polish-evidence.py'),
        ('mouse-645-verify.py', 'mouse647-identity-evidence.py', 'mouse-643-polish-acceptance.py', 'mouse647-polish-evidence.py'),
        ('mouse-644-branding.swift', 'mouse647-branding.swift', '', ''),
    ):
        raw = (source / 'tools' / input_name).read_bytes()
        (TOOLS / output_name).write_bytes(raw.replace(old.encode(), new.encode()) if old else raw)
    reuse = runpy.run_path(str(TOOLS / 'mouse647-reuse.py'))
    reuse['verify_frozen']()
    current = runpy.run_path(str(TOOLS / 'mouse647-new-evidence.py'))
    readiness = runpy.run_path(str(TOOLS / 'mouse647-readiness.py'))
    rtc = runpy.run_path(str(TOOLS / 'mouse647-flash-evidence.py'))
    schema = refresh_contract(json.loads((STAGE / 'evidence.schema.json').read_text()))
    schema['x-currentOwnerGate'].update(nativeShellCaptures=9, guestZoomCaptures=8,
        additionalVaultCapture='mouse-647-password-vault.png',
        settingsOverlay={'platform': 'darwin', 'runtimeVersion': '6.0.47',
                         'recordedNativePagesUnchanged': True,
                         'viewportAndPixelsVerifiedBy': 'x-current647Gate'})
    schema['x-currentOwnerGate']['zoomPresentation'].update(settingsOpacity=.5, settingsRGB=[235, 40, 155],
        settingsDismissedForRuler=True, settingsThemes=['light', 'dark'],
        measurement='original native ruler after a witnessed Settings close; open overlay OS capture retained')
    previous = reuse['previous']()
    baseline = reuse['baselines']()['darwin']
    schema['x-currentUpgradeGate'].update(fromVersion='6.0.46', toVersion='6.0.47',
        oldPackage={key: baseline[key] for key in ('name', 'size', 'sha256')},
        method='verified package replacement; actual46 native updater-button flow separately mandatory')
    schema['x-currentUpdateButtonGate'].update(fromVersion='6.0.46', toVersion='6.0.47',
        nativeReportFromVersion='6.0.46', actualNativeButtons=['settings', 'check', 'download', 'install'])
    schema['x-runtimeVersions']['mouse-637-update-button-profile-write.json'] = '6.0.46'
    schema['x-performanceGate']['publishedPredecessors'] = {'darwin': '6.0.46'}
    schema['x-public637Updater'].update(shippedSource=previous['source'], publishedPredecessor='6.0.46', runtimeVersion='6.0.47')
    schema.update(current['gate_contracts']('darwin', 'arm64'))
    schema['x-public645ServicesGate'] = readiness['contract']()
    schema['x-direct645RTCGate'] = rtc['contract']('darwin')
    if (TOOLS / 'mouse647-feature-evidence.py').is_file():
        schema['x-current647Gate'] = runpy.run_path(str(TOOLS / 'mouse647-feature-evidence.py'))['contract']()
    (STAGE / 'evidence.schema.json').write_text(json.dumps(schema, ensure_ascii=False, indent=2) + '\n')
    pin['currentPrevious'] = previous
    (STAGE / 'pin.json').write_text(json.dumps(pin, indent=2) + '\n')
    print('Prepared47 review snapshot and inactive Mac-only contract; no native acceptance/publication claimed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    prepare(parser.parse_args().source)
