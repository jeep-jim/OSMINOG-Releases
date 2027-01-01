#!/usr/bin/env python3
"""Actual signed Android203 Home, nested Settings and avatar preservation smoke.

Package/signature validation stays in the retained publisher implementation.
Only the changed candidate navigation and its independent raw-UI observations
are versioned here. No debug fixture or production private account is used.
"""
import re
import time
import xml.etree.ElementTree as ET


def reference_snapshot(tree, publisher):
    reader = publisher.BASE.layout_helper()
    reader.HEADER = ('home_account', 'home_quick_flash', 'home_burrow', 'home_settings', 'home_quick_theme')
    return reader.reference_snapshot(tree, publisher.PACKAGE)


def verify_welcome(tree, publisher, english=False):
    """Only real, separately reachable account and guest actions are valid."""
    reader = publisher.BASE.avatar_helper()
    package = publisher.PACKAGE
    reader.node(tree, 'welcome_screen', package)
    controls = [reader.node(tree, tag, package, enabled=True) for tag in
                ('welcome_language_en', 'welcome_language_ru', 'welcome_sign_in', 'welcome_continue')]
    reader.need(all(control.get('clickable') == 'true' for control in controls),
                'Both welcome actions and language choices must be tappable')
    if english:
        reader.need(publisher.upgrade_helper().selected(controls[0]), 'Explicit English choice missing')
    sign_in, guest = [tuple(map(int, re.findall(r'\d+', item.get('bounds')))) for item in controls[-2:]]
    reader.need(sign_in[3] <= guest[1], 'Mouse ID sign-in must be above the guest choice')


def verify_guest(tree, publisher):
    """Reject any intervening welcome, sign-in sheet or automatic avatar prompt."""
    reader = publisher.BASE.avatar_helper()
    for tag in ('home_account', 'home_address', 'home_grid'):
        reader.node(tree, tag, publisher.PACKAGE)
    reader.need(not any(item.get('package') == publisher.PACKAGE and
                        item.get('resource-id', '').split('/')[-1] in
                        ('home_sheet', 'welcome_screen', 'account_id', 'avatar_picker')
                        for item in tree.iter('node')), 'Guest choice must immediately enter an unobstructed Home')


def verify_avatar(directory, receipt, publisher):
    reader = publisher.BASE.avatar_helper()
    need, node, capture = reader.need, reader.node, reader.capture
    COLLECTION, COMMON, RARE = reader.COLLECTION, reader.COMMON, reader.RARE
    catalog, SIGNED_CAPTURES = reader.catalog, reader.SIGNED_CAPTURES
    expected = {'avatarCollection': COLLECTION, 'avatarPresetId': COMMON,
                'avatarSha256': next(item['sha256'] for item in catalog()[1]['items'] if item['presetId'] == COMMON)}
    need(all(receipt.get(key) == value for key, value in expected.items())
         and receipt.get('firstLaunchAvatarVisible') is False
         and all(receipt.get(key) is True for key in ('directGuestHome', 'accountAvatarEntryVisible', 'nativeAvatarSelected',
                    'avatarPreservedAfterProcessDeath', 'avatarRareDisabled', 'avatarCancelPreservesChoice', 'nativeSettingsTvEntryVisible')),
         'Signed production avatar selection, process death, rare refusal and TV entry in Settings required')
    captures = {name: capture(directory, name)[0] for name in SIGNED_CAPTURES}
    package = 'black.mouse.home'
    verify_welcome(capture(directory, '00-signed-welcome')[0], publisher)
    verify_welcome(capture(directory, '00b-signed-language-choice')[0], publisher, english=True)
    guest, _ = capture(directory, '00b1-signed-guest-home')
    verify_guest(guest, publisher)
    reference_snapshot(guest, publisher)
    account, _ = capture(directory, '00b2-signed-avatar-entry')
    node(account, 'profile_choose_mouse', package, enabled=True)
    first = captures['00c-signed-avatar-first']
    node(first, 'avatar_picker', package)
    node(first, 'avatar_choose', package, enabled=False)
    for name in ('00d-signed-avatar-selected', '04a-signed-avatar-restored', '04c-signed-avatar-unchanged'):
        node(captures[name], 'avatar_' + COMMON, package, checked=True)
        node(captures[name], 'avatar_choose', package, enabled=True)
    locked = captures['04b-signed-avatar-rare-locked']
    node(locked, 'avatar_' + RARE, package, checked=True)
    node(locked, 'avatar_choose', package, enabled=False)
    need(any(item.get('text') == 'Sign in to one Mouse ID on two devices' for item in locked.iter('node')),
         'Signed rare achievement explanation missing')
    entry, _ = capture(directory, '01a-signed-tv-entry')
    node(entry, 'tv_port', package, enabled=True)
    node(entry, 'tv_scan', package, enabled=True)
    need(not any(item.get('resource-id', '').split('/')[-1] in ('port_television', 'port_home_share') for item in entry.iter('node')), 'Removed Port choices must not be visible')
    return expected


def signed_smoke(pin, out, sdk, publisher):
    require, run, write_json = publisher.require, publisher.run, publisher.write_json
    verify_signed, prepare_signed_emulator = publisher.verify_signed, publisher.prepare_signed_emulator
    platform_helper, avatar_helper = publisher.platform_helper, publisher.BASE.avatar_helper
    signed_hierarchy_reader = publisher.BASE.signed_hierarchy_reader
    PACKAGE, APK = publisher.PACKAGE, publisher.APK
    meta = verify_signed(pin, out, sdk); evidence = out / 'signed'; receipt = {**meta, 'schema': 'mouse-home203-signed-native/v1', 'passed': False, 'physicalPhoneVerified': False}
    def adb(*args, **kwargs):
        return run(['adb', *args], **kwargs).stdout.decode('utf-8', 'replace')
    hierarchy = signed_hierarchy_reader(evidence)
    def wait_for(tag):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            xml = hierarchy(end)
            root = ET.fromstring(xml)
            matches = [e for e in root.iter('node') if (e.get('resource-id', '').split('/')[-1].startswith(tag[:-1]) if tag.endswith('*') else e.get('resource-id', '').split('/')[-1] == tag)]
            if matches:
                return xml, matches[0]
            time.sleep(min(1, max(0, end - time.monotonic())))
        raise ValueError('Signed APK native control missing: ' + tag)
    def capture(name):
        image = run(['adb', 'exec-out', 'screencap', '-p']).stdout
        require(image.startswith(b'\x89PNG\r\n\x1a\n') and len(image) > 1000, 'Native screenshot missing')
        (evidence / (name + '.png')).write_bytes(image); (evidence / (name + '.xml')).write_text(hierarchy())
    def click(tag):
        if tag in ('home_account', 'home_settings', 'home_burrow', 'home_quick_flash', 'home_quick_theme'):
            current = ET.fromstring(hierarchy())
            if not any(n.get('resource-id', '').split('/')[-1] == tag for n in current.iter('node')):
                click('home_windows')
        _, node = wait_for(tag); bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
        require(bounds is not None, 'Native control bounds unavailable')
        x1, y1, x2, y2 = map(int, bounds.groups()); require(x2 > x1 and y2 > y1, 'Invalid native target')
        adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2))
    def wait_gone(tag):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            if not any(node.get('resource-id', '').split('/')[-1] == tag for node in ET.fromstring(hierarchy(end)).iter('node')):
                return
            time.sleep(min(1, max(0, end - time.monotonic())))
        raise ValueError('Signed APK native control did not close: ' + tag)
    def avatar_state(tag, **expected):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            tree = ET.fromstring(hierarchy(end))
            try:
                return avatar_helper().node(tree, tag, PACKAGE, **expected)
            except ValueError:
                time.sleep(min(.3, max(0, end - time.monotonic())))
        raise ValueError('Signed avatar control did not reach the required state: ' + tag)
    def scroll_to_avatar(tag):
        for _ in range(8):
            if any(node.get('resource-id', '').split('/')[-1] == tag for node in ET.fromstring(hierarchy()).iter('node')):
                return
            grid = avatar_state('avatar_grid')
            x1, y1, x2, y2 = map(int, re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', grid.get('bounds')).groups())
            require(x2 > x1 and y2 - y1 > 40, 'Actual avatar scroll region unavailable')
            adb('shell', 'input', 'swipe', str((x1 + x2) // 2), str(y2 - 12), str((x1 + x2) // 2), str(y1 + 12), '400')
            time.sleep(.3)
        raise ValueError('Reviewed rare avatar not visible after bounded native scrolling')
    try:
        prepare_signed_emulator(evidence)
        platform_helper().capture_platform(evidence, 'mouse-home60-signed')
        platform_helper().prepare_software_keyboard(evidence, 'mouse-home60-signed')
        adb('logcat', '-c')
        adb('install', '--no-streaming', str(out / 'release' / APK), timeout=240)
        installed = adb('shell', 'dumpsys', 'package', PACKAGE); (evidence / 'installed-package.txt').write_text(installed)
        require(re.search(r'\bversionCode=803\b', installed) and re.search(r'\bversionName=6\.0\.203\b', installed)
                and not re.search(r'flags=\[[^\]]*\bDEBUGGABLE\b', installed), 'Installed release package differs')
        started = adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity')
        (evidence / 'launch.txt').write_text(started)
        require('Status: ok' in started and 'Error:' not in started, 'Signed APK launch failed')
        wait_for('welcome_screen'); wait_for('welcome_sign_in'); wait_for('welcome_continue')
        capture('00-signed-welcome')
        click('welcome_language_en'); capture('00b-signed-language-choice'); click('welcome_continue')
        wait_for('home_address'); wait_for('home_account'); wait_for('home_grid')
        verify_guest(ET.fromstring(hierarchy()), publisher)
        capture('00b1-signed-guest-home')
        click('home_account'); wait_for('profile_choose_mouse'); capture('00b2-signed-avatar-entry')
        click('profile_choose_mouse')
        wait_for('avatar_picker'); avatar_state('avatar_choose', enabled=False); capture('00c-signed-avatar-first')
        click('avatar_mouse-m01-erik'); avatar_state('avatar_mouse-m01-erik', checked=True)
        avatar_state('avatar_choose', enabled=True); capture('00d-signed-avatar-selected')
        click('avatar_choose'); wait_gone('avatar_picker')
        wait_for('profile_choose_mouse'); click('panel_close'); wait_gone('home_sheet')
        wait_for('home_address'); wait_for('home_burrow'); capture('01-signed-home')
        wait_for('home_grid'); wait_for('home_rooms_strip'); wait_for('home_private_toggle')
        reference_snapshot(ET.fromstring(hierarchy()), publisher)
        click('home_settings'); wait_for('settings_destinations'); capture('01-settings')
        click('home_tv'); wait_for('tv_port'); wait_for('tv_scan')
        capture('01a-signed-tv-entry'); capture('01b-signed-tv-port')
        require(not any('mouse-port' in node.get('text', '') or 'PortAccessibility' in node.get('text', '')
                        for node in ET.fromstring(hierarchy()).iter('node')), 'Retired phone-control UI reappeared')
        adb('shell', 'input', 'keyevent', '4')
        wait_for('settings_destinations'); click('panel_close'); wait_gone('home_sheet')
        wait_for('home_rooms_strip'); capture('02-signed-rooms')
        reference_snapshot(ET.fromstring(hierarchy()), publisher)
        wait_for('home_grid_add'); capture('03-signed-windows'); click('home_grid_add')
        wait_for('home_address'); wait_for('home_close_search'); capture('03a-signed-new-window')
        click('home_close_search')
        before_pid = adb('shell', 'pidof', PACKAGE).strip()
        require(re.fullmatch('[1-9][0-9]*', before_pid), 'One production main process required before restart')
        adb('shell', 'am', 'force-stop', PACKAGE)
        stopped = run(['adb', 'shell', 'pidof', PACKAGE], allow_failure=True)
        require(stopped.returncode in (0, 1) and not stopped.stdout.strip(), 'Signed production process survived force-stop')
        write_json(evidence / 'process-stop.json', {'processBefore': int(before_pid), 'pidofExitCode': stopped.returncode,
                                                 'pidofOutput': stopped.stdout.decode().strip(), 'forceStopSucceeded': True})
        adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity')
        wait_for('home_address'); capture('04-signed-restart')
        after_pid = adb('shell', 'pidof', PACKAGE).strip()
        require(re.fullmatch('[1-9][0-9]*', after_pid) and after_pid != before_pid, 'A new production process must restore Home')
        require(not any(node.get('resource-id', '').split('/')[-1] == 'welcome_screen' for node in ET.fromstring(hierarchy()).iter('node')),
                'Completed welcome must not return after process death')
        require(not any(node.get('resource-id', '').split('/')[-1] == 'avatar_picker' for node in ET.fromstring(hierarchy()).iter('node')),
                'Completed avatar introduction must not return after process death')
        click('home_account'); click('profile_choose_mouse'); wait_for('avatar_picker')
        avatar_state('avatar_mouse-m01-erik', checked=True); avatar_state('avatar_choose', enabled=True)
        capture('04a-signed-avatar-restored')
        scroll_to_avatar('avatar_mouse-m10-lev'); click('avatar_mouse-m10-lev')
        avatar_state('avatar_mouse-m10-lev', checked=True); avatar_state('avatar_choose', enabled=False)
        capture('04b-signed-avatar-rare-locked'); click('avatar_skip'); wait_gone('avatar_picker')
        wait_for('profile_choose_mouse'); click('panel_close'); wait_gone('home_sheet')
        click('home_account'); click('profile_choose_mouse'); wait_for('avatar_picker')
        avatar_state('avatar_mouse-m01-erik', checked=True); avatar_state('avatar_choose', enabled=True)
        capture('04c-signed-avatar-unchanged'); click('avatar_skip'); wait_gone('avatar_picker')
        wait_for('profile_choose_mouse'); click('panel_close'); wait_gone('home_sheet')
        errors = adb('logcat', '-d', '-s', 'AndroidRuntime:E')
        require('FATAL EXCEPTION' not in errors and 'Process: ' + PACKAGE not in errors, 'Signed release crashed')
        receipt.update(actualSignedApkInstalled=True, firstLaunchWelcomeVisible=True, explicitLanguageChoice=True,
                       nativeTvPortVisible=True, retiredPhoneControlAbsent=True, physicalTvVerified=False,
                       welcomeNotRepeatedAfterRestart=True, nativeHomeVisible=True, topHomeVisible=True, newWindowVisible=True,
                       processRestartVisible=True, processIdBefore=int(before_pid), processIdAfter=int(after_pid), emulatorApi=36)
        selected = next(item for item in avatar_helper().catalog()[1]['items'] if item['presetId'] == 'mouse-m01-erik')
        receipt.update(firstLaunchAvatarVisible=False, directGuestHome=True, accountAvatarEntryVisible=True,
                       nativeAvatarSelected=True, avatarPreservedAfterProcessDeath=True,
                       avatarRareDisabled=True, avatarCancelPreservesChoice=True, nativeSettingsTvEntryVisible=True,
                       avatarCollection=avatar_helper().COLLECTION, avatarPresetId=selected['presetId'], avatarSha256=selected['sha256'])
        verify_avatar(evidence, receipt, publisher)
        receipt['passed'] = True
    finally:
        (evidence / 'runtime-errors.txt').write_text(adb('logcat', '-d', '-s', 'AndroidRuntime:E', allow_failure=True))
        write_json(evidence / 'receipt.json', receipt)
    print('MOUSE_HOME203_PRODUCTION_SIGNED_APK_NATIVE_LAUNCH_PASSED')



def verify_signed_observations(pin, out, meta, publisher):
    require, read_json, positive = publisher.require, publisher.read_json, publisher.positive
    platform_helper, upgrade_helper = publisher.platform_helper, publisher.upgrade_helper
    SIGNER = publisher.SIGNER
    platform_helper().validate_platform(out / 'signed', 'mouse-home60-signed')
    platform_helper().validate_software_keyboard(out / 'signed', 'mouse-home60-signed')
    native = read_json(out / 'signed/receipt.json')
    require(native.get('schema') == 'mouse-home203-signed-native/v1' and native.get('passed') is True and native.get('sha256') == meta['sha256'] and native.get('size') == meta['size']
            and native.get('signerSha256') == SIGNER and native.get('physicalPhoneVerified') is False
            and type(native.get('emulatorApi')) is int and native['emulatorApi'] == 36
            and all(native.get(k) is True for k in ('actualSignedApkInstalled', 'firstLaunchWelcomeVisible', 'explicitLanguageChoice',
                                                   'welcomeNotRepeatedAfterRestart', 'nativeHomeVisible', 'topHomeVisible',
                                                   'newWindowVisible', 'processRestartVisible', 'nativeTvPortVisible', 'retiredPhoneControlAbsent'))
            and native.get('physicalTvVerified') is False
            and positive(native.get('processIdBefore')) and positive(native.get('processIdAfter'))
            and native['processIdBefore'] != native['processIdAfter'], 'Actual signed production APK welcome and process-restart acceptance required')
    upgrade_helper().verify_upgrade_evidence(pin, out / 'signed/upgrade74', meta, read_json)
    verify_avatar(out / 'signed', native, publisher)
    for name in ('01-signed-home', '02-signed-rooms', '04-signed-restart'):
        tree = ET.parse(out / 'signed' / (name + '.xml')).getroot()
        reference_snapshot(tree, publisher)
    return meta
