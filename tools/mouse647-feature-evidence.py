#!/usr/bin/env python3
"""Bind native47 welcome/vault/overlay and the explicitly scoped Port proofs."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import runpy
import subprocess

TOOLS = Path(__file__).resolve().parent
SOURCE = runpy.run_path(str(TOOLS / 'mouse647-source.py'))
EXTRA = runpy.run_path(str(TOOLS / 'mouse647-extra-evidence.py'))
TOKENS = ('native647-language-and-account-first-launch', 'native647-encrypted-local-passwords-save-fill-recovery',
          'native647-settings-overlay-no-viewport-changes-both-themes', 'port647-shipped-android-companion-apk-signing-oracle',
          'port647-real-rtc-clipboard-and-bidirectional-files-owned-native-adapters')
DEPENDENCIES = ('mouse647-feature-evidence.py', 'mouse647-feature-evidence.cjs', 'mouse647-source.py', 'mouse647-source-files.json')


def need(value, message):
    if not value:
        raise ValueError('Mouse47 acceptance: ' + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def contract():
    return {'validator': 'tools/mouse647-feature-evidence.py', 'sha256': sha(Path(__file__).read_bytes()),
            'runtimeVersion': '6.0.47', 'platform': 'darwin', 'arch': 'arm64',
            'sourceAndFreshInstalled': True, 'savedReportAcceptedAsInput': False,
            'dependencies': {name: sha((TOOLS / name).read_bytes()) for name in DEPENDENCIES},
            'featureTokens': list(TOKENS), 'physicalPhoneVerified': False,
            'systemAuthenticationExercised': False, 'physicalUserDeviceVerified': False,
            'adbProvenance': {'upstreamArchivePinned': True, 'extractedHashPreserved': True,
                              'packagedHashFromAcceptedSourceBuild': True,
                              'freshInstalledHashEqualsPackagedHash': True,
                              'freshInstalledCodesignStrict': True},
            'required': ['mouse-647-settings-acceptance.json', 'mouse-647-passwords-acceptance.json',
                         'mouse-647-welcome-evidence/mouse-647-welcome-acceptance.json',
                         'mouse-647-port-rtc/summary.json', 'port-vendor/runtime/companion-build.json',
                         'port-vendor/runtime/build-receipt.json']}


def validate_contract(stage):
    need(json.loads((Path(stage) / 'evidence.schema.json').read_text()).get('x-current647Gate') == contract(),
         'new47 acceptance contract changed')
    SOURCE['validate']()


def read(directory, name):
    return SOURCE['read_bytes'](directory, name, limit=128 * 1024**2)


def verify(directory, source, build, *, phase, installed_app=None):
    need(phase in ('source', 'fresh'), 'unknown acceptance phase')
    SOURCE['validate']()
    expected = set(TOKENS)
    need(build.get('source') == source and build.get('version') == '6.0.47' and expected <= set(build.get('tests', [])),
         'build lacks exact-source47 feature declarations')
    # Recompute geometry, trust receipts and the physical screen pixels.
    settings = runpy.run_path(str(TOOLS / 'mouse647-source/tools/mouse-647-settings-acceptance.py'))['verify'](
        lambda name: read(directory, name))
    need(settings == json.loads(read(directory, 'mouse-647-settings-acceptance.json')), 'saved settings proof differs from native bytes')
    build_file = Path(directory) / 'mouse647-publisher-build.json'
    build_file.write_text(json.dumps(build) + '\n')
    command = ['node', str(TOOLS / 'mouse647-feature-evidence.cjs'), str(Path(directory).resolve()), source,
               str(build_file.resolve()), phase]
    if installed_app is not None:
        command.append(str(Path(installed_app).resolve()))
    env = {key: value for key, value in os.environ.items() if key not in ('GH_TOKEN', 'GITHUB_TOKEN')}
    result = subprocess.run(command, check=True, capture_output=True, timeout=90, env=env)
    need(len(result.stdout) <= 8 * 1024**2, 'oversized independent reader result')
    return {'schema': 1, 'version': '6.0.47', 'phase': phase, 'source': source, 'status': 'PASS',
            'settings': settings, 'features647': json.loads(result.stdout),
            'physicalPhoneVerified': False, 'systemAuthenticationExercised': False, 'physicalUserDeviceVerified': False}


def extract_features(archive, output):
    output.mkdir(mode=0o700, exist_ok=False)
    names = {'mouse-633-owner-feedback.json', 'mouse-633-owner-feedback.log',
             'mouse-637-features.json', 'mouse-637-features-write.json', *contract()['required']}
    for receipt in ('mouse-647-settings-acceptance.json', 'mouse-647-passwords-acceptance.json'):
        value = json.loads(archive.read(receipt))
        for row in value.get('artifacts', []):
            names.add(row['file'])
    welcome = json.loads(archive.read('mouse-647-welcome-evidence/mouse-647-welcome-acceptance.json'))
    for row in welcome.get('files', []):
        names.add('mouse-647-welcome-evidence/' + row['file'])
    need(len(names) <= 512, 'oversized47 evidence inventory')
    total = 0
    for name in sorted(names):
        relative = PurePosixPath(name)
        need(not relative.is_absolute() and '..' not in relative.parts and '\\' not in name, 'unsafe47 evidence path')
        raw = archive.read(name)
        total += len(raw)
        need(0 < len(raw) <= 128 * 1024**2 and total <= 512 * 1024**2, 'oversized47 evidence bytes')
        SOURCE['write_bytes'](output, name, raw)


def import_source(module):
    pin, output = module['PIN'], module['OUT']
    jobs = module['api']('jeep-jim/OSMINOG', f'actions/runs/{pin["run"]}/attempts/{pin["sourceAttempt"]}/jobs?per_page=100')['jobs']
    android = [job for job in jobs if job.get('name') == 'Android companion for the Mac Port']
    need(len(android) == 1 and
         (android[0].get('head_sha'), android[0].get('run_id'), android[0].get('run_attempt'),
          android[0].get('status'), android[0].get('conclusion')) ==
         (pin['source'], pin['run'], pin['sourceAttempt'], 'completed', 'success'),
         'actual Android companion was not built in the exact accepted source attempt')
    required = {'Prepare the pinned Android SDK', 'Build the actual unsigned phone application',
                'Verify phone transport and the local APK signer', 'Bind the phone package to its exact source'}
    actual = {step.get('name') for step in android[0].get('steps', [])
              if step.get('status') == 'completed' and step.get('conclusion') == 'success'}
    need(required <= actual, 'actual Android build/official signing oracle/binding did not pass')
    build = json.loads((output / 'mouse-build.json').read_text())
    target = output / 'source47'
    with EXTRA['artifact'](module['api'], pin, id_key='verificationArtifact', hash_key='verificationSHA256',
                           name=f'mouse-arm64-verification-{pin["sourceAttempt"]}', output=output) as archive:
        extract_features(archive, target)
    result = verify(target, pin['source'], build, phase='source')
    result['androidSourceJob'] = {key: android[0][key] for key in ('id', 'run_id', 'run_attempt', 'head_sha', 'started_at', 'completed_at')}
    (output / 'source647-independent.json').write_text(json.dumps(result, indent=2) + '\n')
    print('MOUSE_647_SOURCE_NATIVE_ACCEPTANCE_PASS', flush=True)


def fresh(module):
    output, pin = module['OUT'], module['PIN']
    build = json.loads((output / 'mouse-build.json').read_text())
    app = json.loads((output / 'mouse647-installed-app.json').read_text())['application']
    need(Path(app).is_absolute() and Path(app).name == 'Mouse Browser.app', 'missing actual installed bundle')
    result = verify(output, pin['source'], build, phase='fresh', installed_app=app)
    (output / 'installed647-independent.json').write_text(json.dumps(result, indent=2) + '\n')
    return result
