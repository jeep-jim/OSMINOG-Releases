#!/usr/bin/env python3
"""Exercise published signed663 -> test664 through the real installed updater.

Only the immutable663 baseline is installed with adb. The candidate must be
obtained by Mouse from its unchanged public channel and installed by Android's
visible confirmation. This postpublication gate never changes a feed, trust
setting, APK, app-private file, or publication record.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time

sys.dont_write_bytecode = True
PACKAGE = 'black.mouse.home'
VERSION, CODE = '6.0.64', 664
APK = 'Mouse-Home-6.0.64-Android.apk'
FEED_URL = 'https://raw.githubusercontent.com/jeep-jim/OSMINOG-Releases/main/channels/mouse/home-android.json'
APK_URL = 'https://github.com/jeep-jim/OSMINOG-Releases/releases/download/mouse-home-android-v6.0.64/' + APK
INSTALLERS = {'com.android.packageinstaller', 'com.google.android.packageinstaller',
              'com.android.permissioncontroller', 'com.google.android.permissioncontroller'}
SIGNER = 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def load_publisher():
    path = Path(__file__).with_name('mouse664-android-test-publish.py')
    spec = importlib.util.spec_from_file_location('mouse64_public_button_publisher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bounds(node):
    match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
    if not match:
        return None
    left, top, right, bottom = map(int, match.groups())
    return (left, top, right, bottom) if right > left and bottom > top else None


def tag(node):
    value = node.get('resource-id', '')
    prefix = PACKAGE + ':id/'
    return value[len(prefix):] if value.startswith(prefix) else value


def app_action(tree, name):
    matches = [node for node in tree.iter('node') if node.get('package') == PACKAGE
               and tag(node) == name and node.get('enabled') == 'true' and bounds(node)]
    need(len(matches) <= 1, 'Ambiguous installed Mouse action: ' + name)
    if not matches:
        return None
    node = matches[0]
    left, top, right, bottom = bounds(node)
    x, y = (left + right) // 2, (top + bottom) // 2
    parents = {child: parent for parent in tree.iter() for child in parent}
    ancestor = parents.get(node)
    while ancestor is not None:
        if ancestor.get('scrollable') == 'true':
            box = bounds(ancestor)
            need(box is not None, 'Settings viewport must have actual bounds')
            if not (box[0] <= x < box[2] and box[1] <= y < box[3]):
                return None
        ancestor = parents.get(ancestor)
    return node


def update_scroll(tree, name):
    """Reveal only an observed Settings/update state, never scroll another app."""
    need(name in ('update_check', 'update_download', 'update_install'), 'Reviewed updater action required')
    owned = [item for item in tree.iter('node') if item.get('package') == PACKAGE]
    status = '\n'.join(item.get('text', '') for item in owned if tag(item) == 'update_status')
    if name == 'update_download' and 'Version 6.0.64 is available' not in status:
        return None
    if name == 'update_install' and not any(text in status for text in (
            'Version 6.0.64 is ready to install', 'Allow updates from Mouse in Android settings')):
        return None
    if not any(tag(item) in ('update_section', 'theme_dark') for item in owned):
        return None
    viewports = [item for item in owned if item.get('scrollable') == 'true' and bounds(item)]
    if not viewports:
        return None
    area = lambda item: (bounds(item)[2] - bounds(item)[0]) * (bounds(item)[3] - bounds(item)[1])
    largest = max(map(area, viewports))
    boxes = {bounds(item) for item in viewports if area(item) == largest}
    need(len(boxes) == 1, 'Ambiguous Settings scroll viewport')
    left, top, right, bottom = next(iter(boxes))
    need(right - left > 40 and bottom - top > 80, 'Settings viewport too small for an observed swipe')
    targets = [item for item in owned if tag(item) == name and bounds(item)]
    need(len(targets) <= 1, 'Ambiguous updater target before scrolling')
    above = bool(targets and (bounds(targets[0])[1] + bounds(targets[0])[3]) // 2 < top)
    x, high, low = (left + right) // 2, top + (bottom - top) // 5, top + (bottom - top) * 4 // 5
    return (x, high, x, low) if above else (x, low, x, high)


def verified_ready(tree):
    """Both signed663 Ready messages follow APK verification in HomeUpdater."""
    status = app_action(tree, 'update_status')
    install = app_action(tree, 'update_install')
    need(status is not None and install is not None,
         'Verified Ready requires the visible installed Mouse status and enabled install action')
    message = status.get('text', '')
    need(message in ('Version 6.0.64 is ready to install',
                     'Allow updates from Mouse in Android settings, then tap Install.'),
         'Actual updater must finish APK verification before installation')
    return install, message


def permission_switch(tree, label):
    candidates = [node for node in tree.iter('node') if node.get('package') == 'com.android.settings'
                  and all(node.get(key) == 'true' for key in ('enabled', 'checkable', 'clickable'))
                  and node.get('class') in ('android.view.View', 'android.widget.Switch',
                                            'android.widget.CompoundButton', 'android.widget.CheckBox')]
    need(len(candidates) <= 1, 'Ambiguous Android installation-source switch')
    if not candidates:
        return None
    switch = candidates[0]
    texts = [node.get('text', '') for node in tree.iter('node')
             if node.get('package') == 'com.android.settings' and node.get('enabled') == 'true']
    need(texts.count('Install unknown apps') == 1 and texts.count(label) == 1
         and texts.count('Allow from this source') == 1, 'Wrong installation-source page or application')
    disclosure = [node for node in switch.iter('node') if node.get('package') == 'com.android.settings'
                  and node.get('enabled') == 'true' and node.get('text') == 'Allow from this source']
    need(len(disclosure) == 1 and switch.get('checked') in ('true', 'false'), 'Owned switch disclosure/state missing')
    outer, inner = bounds(switch), bounds(disclosure[0])
    need(outer is not None and inner is not None
         and outer[0] <= inner[0] < inner[2] <= outer[2]
         and outer[1] <= inner[1] < inner[3] <= outer[3], 'Disclosure lies outside the source switch')
    return switch


def installer_confirmation(tree, label):
    rows = [node for node in tree.iter('node') if node.get('package') in INSTALLERS
            and node.get('enabled') == 'true' and node.get('class') == 'android.widget.Button'
            and node.get('resource-id') in ('android:id/button1', 'com.android.packageinstaller:id/ok_button',
                                            'com.google.android.packageinstaller:id/ok_button')
            and re.fullmatch(r'Install|Update|Установить|Обновить', node.get('text', ''), re.I)]
    need(len(rows) <= 1, 'Ambiguous Android update confirmation')
    if not rows:
        return None
    node = rows[0]
    texts = [row.get('text', '') for row in tree.iter('node') if row.get('package') == node.get('package')]
    need(label in texts and re.search(r'update|обнов', '\n'.join(texts), re.I),
         'System installer must confirm an update of the exact Mouse application')
    need(bounds(node) is not None, 'System update action has no visible bounds')
    return node


def candidate_record(pin):
    files = pin['signedPreflight']['artifact']['files']
    value = files['release/' + APK]
    need(type(value) is dict and set(value) == {'size', 'sha256'}
         and type(value['size']) is int and 0 < value['size'] <= 512 * 1024**2
         and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['sha256']),
         'Exact sealed signed candidate bytes required')
    return dict(value)


def validate_feed(feed, pin, candidate):
    expected = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': PACKAGE,
                'versionCode': CODE, 'version': VERSION, 'url': APK_URL, 'size': candidate['size'],
                'digest': 'sha256:' + candidate['sha256'], 'signerSha256': SIGNER,
                'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
                'prerelease': True, 'releaseMode': 'test', 'customEngine': True,
                'productionQualified': False, 'physicalPhoneVerified': False, 'fullAcceptance': False,
                'notes': '\n'.join(pin['changes'])}
    need(type(feed) is dict and all(feed.get(key) == value and type(feed.get(key)) is type(value)
                                  for key, value in expected.items()), 'Canonical public test feed differs from the sealed candidate or test notes')
    need(feed['notes'].startswith('Тестовая версия'), 'The public updater must disclose the test status')
    need(type(feed.get('minSdk')) is int and 26 <= feed['minSdk'] <= 36
         and type(feed.get('targetSdk')) is int and feed['minSdk'] <= feed['targetSdk'] <= 1000,
         'Published test Android requirements differ')
    return expected


class AdbGuard:
    """The only host installation permitted is one immutable baseline install."""
    def __init__(self, baseline):
        need(Path(baseline).name == 'Mouse-Home-6.0.63-Android.apk', 'Only the immutable baseline path is accepted')
        self.baseline = str(baseline)
        self.baseline_install_used = False

    def check(self, args):
        args = tuple(str(item) for item in args)
        if args[:1] == ('install',):
            need(args == ('install', '--no-streaming', self.baseline) and not self.baseline_install_used,
                 'Only one baseline adb installation is allowed; candidate must use the public updater')
            self.baseline_install_used = True
            return
        fixed = {
            ('shell', 'am', 'get-current-user'), ('shell', 'pm', 'list', 'packages', '--user', '0', PACKAGE),
            ('shell', 'dumpsys', 'package', PACKAGE), ('shell', 'pidof', PACKAGE), ('shell', 'pm', 'path', PACKAGE),
            ('shell', 'input', 'keyevent', 'KEYCODE_BACK'), ('exec-out', 'screencap', '-p'),
            ('logcat', '-c'), ('logcat', '-d', '-s', 'AndroidRuntime:E'), ('reverse', '--list'),
            ('shell', 'settings', 'get', 'global', 'http_proxy'),
        }
        launch = ('shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity')
        if args in fixed or args in (launch, launch + ('--ez', 'openUpdates', 'true')):
            return
        if args[:3] == ('shell', 'input', 'tap') and len(args) == 5 and all(x.isdigit() for x in args[3:]):
            return
        if args[:3] == ('shell', 'input', 'swipe') and len(args) == 8 and all(x.isdigit() for x in args[3:]):
            return
        remote = r'/sdcard/mouse-home60-upgrade-[1-9][0-9]*-[1-3]\.xml'
        if ((args[:3] in (('shell', 'rm', '-f'), ('shell', 'uiautomator', 'dump')) and len(args) == 4)
                or (args[:2] == ('shell', 'cat') and len(args) == 3)) and re.fullmatch(remote, args[-1]):
            return
        if len(args) == 3 and args[0] == 'pull' and re.fullmatch(r'/data/app/[A-Za-z0-9_~+=/.-]+/base\.apk', args[1]):
            need(Path(args[2]).name == 'base.apk', 'Installed APK readback destination differs')
            return
        raise ValueError('Unreviewed adb command in the public-button gate: ' + ' '.join(args[:4]))


def run_public_update(pin, out, sdk, publisher):
    need(not out.exists() or (out.is_dir() and not out.is_symlink() and not any(out.iterdir())), 'Fresh owned public-button evidence directory required')
    out.mkdir(parents=True, exist_ok=True)
    helper = publisher.upgrade_helper()
    need(pin['upgradeBaseline'] == helper.BASELINE and publisher.SIGNER == SIGNER, 'Immutable signed baseline/signer required')
    candidate = candidate_record(pin)
    proof = {'schema': 'mouse-home63-to64-public-test-update/v1', 'applicationId': PACKAGE,
             'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
             'releaseMode': 'test', 'productionQualified': False, 'physicalPhoneVerified': False,
             'fullAcceptance': False, 'baseline': helper.BASELINE, 'candidate': candidate,
             'canonicalFeed': FEED_URL, 'candidateUrl': APK_URL, 'fromCode': 663, 'toCode': CODE,
             'method': 'Installed signed663 public updater and visible Android system confirmation',
             'passed': False, 'inAppUpdaterUsed': False, 'candidateAdbInstalled': False,
             'fixtureFeedUsed': False, 'trustOverrideUsed': False, 'actions': [], 'updaterStatuses': []}

    def save():
        helper.write(out / 'public-update-button.json', proof)

    save()
    publisher.prepare_signed_emulator(out)
    publisher.platform_helper().capture_platform(out, 'mouse-home60-upgrade')
    publisher.platform_helper().prepare_software_keyboard(out, 'mouse-home60-upgrade')
    helper.prepare_baseline(out, sdk, publisher)
    baseline = out / 'upgrade-input/Mouse-Home-6.0.63-Android.apk'
    label_report = (out / 'upgrade-input/badging.txt').read_text()
    labels = re.findall(r"^application-label:'([^'\r\n]+)'\s*$", label_report, re.M)
    need(len(labels) == 1 and 0 < len(labels[0]) <= 100, 'One actual baseline application label required')
    label = labels[0]
    guard = AdbGuard(baseline)
    deadline = time.monotonic() + 20 * 60
    sequence = 0

    def command(*args, timeout=45, allow_failure=False):
        guard.check(args)
        remaining = deadline - time.monotonic()
        need(remaining > 0, 'Public Update-button gate exceeded its20-minute UI budget')
        result = publisher.run(['adb', *args], timeout=min(timeout, remaining), allow_failure=allow_failure)
        return result

    def text(*args, **kwargs):
        return command(*args, **kwargs).stdout.decode('utf-8', 'replace')

    def capture_png(name, end):
        need(end > time.monotonic(), 'Public update capture deadline exceeded')
        raw = command('exec-out', 'screencap', '-p', timeout=min(30, end - time.monotonic())).stdout
        need(raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) > 1000, 'Actual public update screenshot missing')
        (out / (name + '.png')).write_bytes(raw)

    def hierarchy(name, image=False, end=None, attempts=3):
        nonlocal sequence
        need(re.fullmatch('[a-z0-9][a-z0-9-]{0,80}', name), 'Safe evidence name required')
        end = min(deadline, time.monotonic() + 60 if end is None else end)
        sequence += 1
        raw, tree = helper.fresh_hierarchy(command, out, sequence, end, attempts)
        (out / (name + '.xml')).write_text(raw)
        if image:
            capture_png(name, end)
        statuses = [node.get('text', '') for node in tree.iter('node')
                    if node.get('package') == PACKAGE and tag(node) == 'update_status']
        for status in statuses:
            if status not in proof['updaterStatuses']:
                proof['updaterStatuses'].append(status); save()
            need(not any(token in status for token in ('failed verification', 'could not be prepared', 'could not be saved',
                                                       'requires a newer Android', 'не прошло проверку', 'Не удалось')),
                 'Installed updater reported an error: ' + status)
        return tree

    def wait_for(name, choose, timeout=60, reveal=None):
        end = min(deadline, time.monotonic() + timeout)
        scrolls = 0
        while time.monotonic() < end:
            tree = hierarchy(name, end=end)
            value = choose(tree)
            if value is not None:
                capture_png(name, end)
                return value
            swipe = update_scroll(tree, reveal) if reveal is not None else None
            if swipe is not None:
                need(scrolls < 14, 'Updater control remained clipped after bounded Settings scrolling')
                scrolls += 1
                proof['actions'].append({'action': 'reveal-' + reveal, 'swipe': list(swipe), 'durationMs': 350})
                save()
                text('shell', 'input', 'swipe', *(str(value) for value in swipe), '350')
            time.sleep(min(.3, max(0, end - time.monotonic())))
        raise ValueError('Actual public updater stage did not appear: ' + name)

    def wait_tag(name, timeout=60):
        reveal = name if name in ('update_check', 'update_download', 'update_install') else None
        return wait_for(name.replace('_', '-'), lambda tree: app_action(tree, name), timeout, reveal)

    def tap(node, action):
        box = bounds(node)
        need(box is not None and node.get('enabled') == 'true'
             and node.get('package') in ({PACKAGE, 'com.android.settings'} | INSTALLERS), 'Actual enabled owned action required')
        proof['actions'].append({'action': action, 'package': node.get('package'), 'resourceId': node.get('resource-id'),
                                 'text': node.get('text'), 'bounds': list(box)})
        save()
        text('shell', 'input', 'tap', str((box[0] + box[2]) // 2), str((box[1] + box[3]) // 2))

    def click(name):
        tap(wait_tag(name), name)

    def launch(name, updates=False):
        args = ['shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity']
        if updates:
            args += ['--ez', 'openUpdates', 'true']
        raw = text(*args, timeout=60)
        (out / (name + '.txt')).write_text(raw)
        need('Status: ok' in raw and 'Error:' not in raw, 'Actual installed Mouse activity did not launch')

    def open_menu():
        if helper.menu_entry(hierarchy('menu-source')) == 'home_windows':
            click('home_windows')
        click('home_menu')

    def installed_bytes(name, expected):
        raw = text('shell', 'pm', 'path', PACKAGE).strip()
        need(re.fullmatch(r'package:/data/app/[A-Za-z0-9_~+=/.-]+/base\.apk', raw), 'One installed base APK required')
        with tempfile.TemporaryDirectory(prefix='mouse64-public-button-apk-') as temporary:
            apk = Path(temporary) / 'base.apk'
            text('pull', raw[len('package:'):], str(apk), timeout=180)
            record = {'size': apk.stat().st_size, 'sha256': helper.sha(apk)}
            need(record == {key: expected[key] for key in ('size', 'sha256')}, 'Installed APK differs from exact reviewed bytes')
            signature = publisher.signature_report(publisher.tools(sdk)['apksigner'], apk)
        (out / (name + '-signature.txt')).write_text(signature)
        helper.write(out / (name + '.json'), {**record, 'signerSha256': SIGNER})
        return record

    def observe_feed(name):
        end = min(deadline, time.monotonic() + 180)
        for attempt in range(1, 19):
            need(time.monotonic() < end, 'Canonical public feed propagation deadline exceeded')
            metadata, raw = publisher.public_get(FEED_URL, 65536)
            (out / (name + f'-attempt-{attempt}.json')).write_bytes(raw)
            helper.write(out / (name + f'-attempt-{attempt}-download.json'), metadata)
            previous = pin['existingFeed']
            old_bytes = metadata['size'] == previous['size'] and metadata['sha256'] == previous['sha256']
            if old_bytes:
                # Only the exact reviewed previous public feed may be stale.
                # Unknown, malformed or conflicting publications fail immediately.
                need(attempt < 18 and time.monotonic() < end, 'Canonical URL still serves the previous feed')
                time.sleep(min(10, max(0, end - time.monotonic())))
                continue
            feed = json.loads(raw, object_pairs_hook=publisher.BASE.unique_json)
            validate_feed(feed, pin, candidate)
            (out / (name + '.json')).write_bytes(raw)
            helper.write(out / (name + '-download.json'), metadata)
            return metadata
        raise ValueError('Canonical public feed did not advance')

    try:
        need(text('shell', 'am', 'get-current-user').strip() == '0', 'Fresh emulator owner profile required')
        packages = text('shell', 'pm', 'list', 'packages', '--user', '0', PACKAGE)
        (out / 'initial-packages.txt').write_text(packages)
        need(not packages.strip(), 'The owned public-button AVD must start without Mouse or a debug fixture')
        reverse = text('reverse', '--list')
        proxy = text('shell', 'settings', 'get', 'global', 'http_proxy').strip()
        helper.write(out / 'network-routing.json', {'adbReverse': reverse, 'globalHttpProxy': proxy})
        need(not reverse.strip() and proxy in ('null', ':0', ''), 'No local feed routing or Android proxy is permitted')
        proof['publicFeedBefore'] = observe_feed('canonical-feed-before')
        text('logcat', '-c')
        result = text('install', '--no-streaming', str(baseline), timeout=240)
        (out / 'install-baseline663.txt').write_text(result)
        need(len(re.findall(r'^Success\s*$', result, re.M)) == 1 and 'Failure' not in result, 'Actual signed663 baseline install failed')
        before_raw = text('shell', 'dumpsys', 'package', PACKAGE)
        (out / 'before-package.txt').write_text(before_raw)
        before = helper.installed(before_raw, 663)
        installed_bytes('installed663', helper.BASELINE)
        proof['emptyOwnedEmulator'] = True
        proof['actualSigned63Installed'] = True
        launch('launch-baseline')
        wait_tag('welcome_screen'); wait_tag('welcome_continue')
        hierarchy('old-welcome', image=True)
        click('welcome_language_en')
        choice = hierarchy('old-welcome-choice', image=True)
        need(helper.selected(helper.control(choice, 'welcome_language_en')), 'Baseline welcome must explicitly choose English')
        click('welcome_continue')
        helper.skip_baseline_avatar_offer(hierarchy, command, out, deadline)
        open_menu(); click('home_settings'); click('theme_dark')
        english = helper.text_control(hierarchy('old-language-choice'), 'English')
        need(english is not None, 'Actual English language choice missing')
        tap(english, 'language-English')
        proof['appearanceBefore'] = helper.appearance(hierarchy('old-appearance', image=True))
        click('panel_close')
        launch('open-public-updater663', updates=True)
        click('update_check')
        proof['actualSettingsCheck'] = True; save()
        download = wait_tag('update_download', timeout=90)
        available = hierarchy('update-available', image=True)
        texts = '\n'.join(node.get('text', '') for node in available.iter('node') if node.get('package') == PACKAGE)
        need('Version 6.0.64 is available' in texts and pin['changes'][0] in texts,
             'Installed public updater must show the exact test version and first release note')
        tap(download, 'update_download')
        proof['actualSettingsDownload'] = True; save()
        wait_tag('update_install', timeout=600)
        ready = hierarchy('update-ready', image=True)
        install, proof['verifiedReadyStatus'] = verified_ready(ready)
        proof['verifiedReady'] = True; save()
        tap(install, 'update_install')
        switch = wait_for('update-unknown-sources-before', lambda tree: permission_switch(tree, label))
        need(switch.get('checked') == 'false', 'Fresh Mouse must not already have unknown-source install permission')
        tap(switch, 'allow-Mouse-install-source')

        def granted(tree):
            value = permission_switch(tree, label)
            return value if value is not None and value.get('checked') == 'true' else None

        wait_for('update-unknown-sources-after', granted)
        proof['unknownSourcesGrantedThroughUI'] = True; save()
        text('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        tap(wait_for('update-install-return-ready', lambda tree: app_action(tree, 'update_install'),
                     reveal='update_install'), 'update_install-return')
        confirmation = wait_for('update-system-confirmation', lambda tree: installer_confirmation(tree, label), timeout=90)
        proof['installerPackage'] = confirmation.get('package')
        tap(confirmation, 'system-confirm-update')
        proof['actualSystemConfirmation'] = True; save()
        end = min(deadline, time.monotonic() + 180)
        after_raw = ''
        while time.monotonic() < end:
            after_raw = text('shell', 'dumpsys', 'package', PACKAGE)
            if re.findall(r'^\s*versionCode=(\d+)(?:\s|$)', after_raw, re.M) == [str(CODE)]:
                break
            time.sleep(.5)
        (out / 'after-package.txt').write_text(after_raw)
        after = helper.installed(after_raw, CODE)
        need(before['uid'] == after['uid'], 'The system update must retain the installed Mouse UID')
        proof['installedCandidate'] = installed_bytes('installed664', candidate)
        proof['uidBefore'], proof['uidAfter'] = before['uid'], after['uid']
        launch('launch-updated')
        wait_tag('home_address')
        need(helper.upgrade_home_visible(hierarchy('new-restored-home', image=True)), 'Completed welcome/avatar introduction must remain completed')
        # Candidate64 has one Settings entry in the retained Home header.
        current = hierarchy('candidate-settings-entry')
        if app_action(current, 'home_settings') is None:
            click('home_windows')
        click('home_settings'); click('home_customize')
        proof['appearanceAfter'] = helper.appearance(hierarchy('new-appearance', image=True))
        need(proof['appearanceAfter'] == proof['appearanceBefore'], 'Language/theme must survive the public update')
        click('panel_close')
        launch('open-public-updater664', updates=True)
        click('update_check')

        def latest(tree):
            texts = [node.get('text', '') for node in tree.iter('node') if node.get('package') == PACKAGE]
            return tree if 'Installed 6.0.64' in texts and 'You have the latest version' in texts and app_action(tree, 'update_check') is not None else None

        wait_for('update-restored-settings', latest, timeout=90)
        proof['publicFeedAfter'] = observe_feed('canonical-feed-after')
        errors = text('logcat', '-d', '-s', 'AndroidRuntime:E')
        (out / 'android-runtime-errors.txt').write_text(errors)
        need('FATAL EXCEPTION' not in errors, 'An Android runtime crash occurred during the public update')
        proof.update(passed=True, inAppUpdaterUsed=True, exactInstalledCandidateVerified=True, sameSigner=True,
                     uidPreserved=True, languagePreserved=True, themePreserved=True, completedWelcomePreserved=True,
                     completedAvatarIntroductionPreserved=True, installedUpdaterReadback664=True,
                     packageReplacedBySystemInstaller=True)
        save()
        print('MOUSE_HOME64_PUBLIC_UPDATE_BUTTON_663_TO664_VERIFIED')
        return proof
    except BaseException as error:
        proof.update(passed=False, inAppUpdaterUsed=False, failure={'type': type(error).__name__, 'message': str(error)})
        save()
        helper.failure_diagnostics(command, hierarchy, out, min(deadline, time.monotonic() + 10), error)
        raise
    finally:
        if not (out / 'android-runtime-errors.txt').exists():
            try:
                result = publisher.run(['adb', 'logcat', '-d', '-s', 'AndroidRuntime:E'], timeout=10, allow_failure=True)
                (out / 'android-runtime-errors.txt').write_bytes(result.stdout)
            except Exception as error:
                helper.write(out / 'runtime-log-unavailable.json', {'type': type(error).__name__, 'message': str(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pin', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--sdk', type=Path, default=Path(os.environ.get('ANDROID_HOME', '/missing-android-sdk')))
    args = parser.parse_args()
    publisher = load_publisher()
    pin = publisher.configure(args.pin, publication=True)
    run_public_update(pin, args.evidence, args.sdk, publisher)


if __name__ == '__main__':
    main()
