#!/usr/bin/env python3
"""Refresh reviewable646 source copies/contracts; never activate or publish a pin."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def refresh_contract(value):
    if isinstance(value, list):
        return [refresh_contract(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: refresh_contract(item) for key, item in value.items()}
    if isinstance(result.get('validator'), str):
        validator = ROOT / result['validator']
        if not validator.is_file():
            raise ValueError('Missing independently reviewed validator: ' + str(validator))
        result['sha256'] = digest(validator)
    for key in ('dependencies', 'x-publicationDependencies'):
        if key in result:
            result[key] = {name: digest(TOOLS / name) for name in result[key]}
    return result

def prepare(source):
    source = source.resolve(strict=True)
    if not (source / 'desktop/mouse-build.cjs').is_file() or "version:'6.0.46'" not in (source / 'desktop/mouse-build.cjs').read_text():
        raise ValueError('Expected the646 source checkout')
    stages = [(platform, ROOT / 'staging/mouse' / folder, arch) for platform, folder, arch in (
        ('darwin', '6.0.46-arm64', 'arm64'), ('win32', '6.0.46-windows-x64', 'x64'))]
    for _, stage, _ in stages:
        if json.loads((stage / 'pin.json').read_text()).get('ready') is not False or (stage / 'PUBLISH_OWNER').exists():
            raise ValueError('Cannot regenerate an activated or owner-triggered candidate')
    names = set(json.loads((TOOLS / 'mouse645-source-files.json').read_text()))
    names |= {str(p.relative_to(source)) for p in (source / 'desktop').glob('mouse-646-*.cjs') if not p.name.endswith('.test.cjs')}
    names |= {'desktop/mouse-account-export.cjs', 'desktop/mouse-flash-contacts.cjs'}
    pending = list(names)
    while pending:
        name = pending.pop()
        path = source / name
        if path.suffix not in ('.cjs', '.js'):
            continue
        for relative in re.findall(r"(?:require\(|from\s+)[\"'](\.[^\"']+)[\"']", path.read_text()):
            dependency = (path.parent / relative).resolve()
            if dependency.suffix == '.node':
                continue  # Compiled native addon belongs to the installed package, never a source fixture.
            if not dependency.suffix:
                dependency = dependency.with_suffix('.js') if dependency.with_suffix('.js').is_file() else dependency.with_suffix('.cjs')
            if not dependency.is_relative_to(source) or not dependency.is_file():
                raise ValueError('Unresolved source graph dependency: ' + name + ': ' + relative)
            key = str(dependency.relative_to(source))
            if key not in names:
                names.add(key); pending.append(key)
    snapshot = TOOLS / 'mouse646-source'
    for name in sorted(names):
        target = snapshot / name; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((source / name).read_bytes())
    (TOOLS / 'mouse646-source-files.json').write_text(json.dumps({name: digest(source / name) for name in sorted(names)}, indent=2) + '\n')
    for input_name, output_name, old, new in (
        ('mouse-638-acceptance.py', 'mouse646-rendering-evidence.py', 'mouse-631-acceptance.py', 'mouse646-task-evidence.py'),
        ('mouse-639-acceptance.py', 'mouse646-adblock-evidence.py', 'mouse-631-acceptance.py', 'mouse646-task-evidence.py'),
        ('mouse-640-settings-acceptance.py', 'mouse646-settings-evidence.py', 'mouse-631-acceptance.py', 'mouse646-task-evidence.py'),
        ('mouse-641-workspace-acceptance.py', 'mouse646-flexible-workspace-evidence.py', 'mouse-631-acceptance.py', 'mouse646-task-evidence.py'),
        ('mouse-642-controls-acceptance.py', 'mouse646-controls-evidence.py', 'mouse-631-acceptance.py', 'mouse646-task-evidence.py'),
        ('mouse-643-polish-acceptance.py', 'mouse646-polish-evidence.py', 'mouse-631-acceptance.py', 'mouse646-task-evidence.py'),
        ('mouse-644-sync-acceptance.py', 'mouse646-sync-evidence.py', 'mouse-643-polish-acceptance.py', 'mouse646-polish-evidence.py'),
        ('mouse-645-verify.py', 'mouse646-identity-evidence.py', 'mouse-643-polish-acceptance.py', 'mouse646-polish-evidence.py'),
        ('mouse-644-branding.swift', 'mouse646-branding.swift', '', ''),
    ):
        raw = (source / 'tools' / input_name).read_bytes()
        (TOOLS / output_name).write_bytes(raw.replace(old.encode(), new.encode()) if old else raw)
    fixture = (source / 'desktop/testfixtures/mouse-645-account-evidence.cjs').read_text()
    (TOOLS / 'fixtures/mouse646-account-evidence.cjs').write_text(
        fixture.replace("require('../", "require('../mouse646-source/desktop/"))
    reuse = runpy.run_path(str(TOOLS / 'mouse646-reuse.py'))
    reuse['verify_frozen']()
    current = runpy.run_path(str(TOOLS / 'mouse646-new-evidence.py'))
    readiness = runpy.run_path(str(TOOLS / 'mouse646-readiness.py'))
    rtc = runpy.run_path(str(TOOLS / 'mouse646-flash-evidence.py'))
    windows = runpy.run_path(str(TOOLS / 'mouse646-windows-release.py'))
    for platform, stage, arch in stages:
        schema = refresh_contract(json.loads((stage / 'evidence.schema.json').read_text()))
        previous = reuse['previous'](platform)
        baseline = reuse['baselines'](platform)[platform]
        schema['x-currentUpgradeGate'].update(fromVersion='6.0.45', toVersion='6.0.46',
            oldPackage={key: baseline[key] for key in ('name', 'size', 'sha256')},
            method='verified package replacement; actual645 native updater-button flow separately mandatory')
        schema['x-currentUpdateButtonGate'].update(fromVersion='6.0.45', toVersion='6.0.46', nativeReportFromVersion='6.0.45',
            actualNativeButtons=['settings', 'check', 'download', 'install'])
        schema['x-runtimeVersions']['mouse-637-update-button-profile-write.json'] = '6.0.45'
        schema['x-performanceGate']['publishedPredecessors'] = {platform: '6.0.45'}
        schema['x-public637Updater'].update(shippedSource=previous['source'], publishedPredecessor='6.0.45', runtimeVersion='6.0.46')
        schema.update(current['gate_contracts'](platform, arch))
        schema['x-public645ServicesGate'] = readiness['contract']()
        schema['x-direct645RTCGate'] = rtc['contract'](platform)
        if platform == 'win32':
            schema['x-windows645ReleaseGate'] = windows['windows_contract']()
        (stage / 'evidence.schema.json').write_text(json.dumps(schema, ensure_ascii=False, indent=2) + '\n')
    print('Prepared646 review snapshot and both unready contracts; no acceptance or publication claimed')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    prepare(parser.parse_args().source)
