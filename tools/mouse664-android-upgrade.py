#!/usr/bin/env python3
"""Actual production Home63 -> Home64 preservation on an empty, owned API36 AVD.

This gate explicitly installs the exact signed APK over the published Home63
package. A separate source-native gate exercises Settings and Android system
installation. No production app private files are read or seeded.
"""
import hashlib
import importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET


PACKAGE = 'black.mouse.home'
SIGNER = 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'
BASELINE = {'applicationId': 'black.mouse.home', 'version': '6.0.63', 'versionCode': 663, 'url': 'https://github.com/jeep-jim/OSMINOG-Releases/releases/download/mouse-home-android-v6.0.63/Mouse-Home-6.0.63-Android.apk', 'size': 261241382, 'sha256': '83907b1d2feb780a249c254e9b7416f2717ee00f42cbfac4352e1dbba3ef95aa', 'signerSha256': 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'}

CAPTURES = {'old-appearance', 'seed-a', 'seed-b', 'old-windows', 'old-bookmarks',
            'old-welcome', 'old-welcome-choice', 'old-avatar-offer', 'old-onboarded-home',
            'new-restored-home', 'new-home', 'new-windows',
            'restored-a', 'restored-b', 'new-appearance', 'new-bookmarks', 'bookmark-opened'}
FLAGS = {'passed', 'emptyOwnedEmulator', 'actualSigned63Installed', 'sameSigner', 'actualApkOverInstall',
         'uidPreserved', 'processReplaced', 'twoWindowIdsPreserved', 'twoWindowUrlsPreserved',
         'bookmarkPreserved', 'themePreserved', 'languagePreserved', 'cookiePreserved',
         'localStoragePreserved', 'readOnlyAfterBoundary', 'baselineWelcomeVisible', 'explicitBaselineWelcomeChoice', 'completedWelcomePreserved',
         'baselineAvatarOfferVisible', 'baselineAvatarSkipped', 'completedAvatarIntroductionPreserved',
         'actualSigned63To64UpgradeVerified'}


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def output_text(value):
    return value.decode('utf-8', 'replace') if isinstance(value, bytes) else value or ''


def fresh_hierarchy(command, folder, sequence, deadline, attempts=3):
    """Observe fresh UI within one absolute budget; never retry an owner action."""
    need(type(sequence) is int and sequence > 0 and attempts in (1, 2, 3), 'Bounded UI observation required')
    records = []
    evidence = folder / f'ui-hierarchy-{sequence}.json'
    for attempt in range(1, attempts + 1):
        # A late remote writer from an earlier adb call cannot satisfy this read.
        remote = f'/sdcard/mouse-home60-upgrade-{sequence}-{attempt}.xml'
        row = {'attempt': attempt, 'remote': remote, 'commands': [], 'retried': False}
        records.append(row)

        def observe(phase, args, maximum):
            remaining = deadline - time.monotonic()
            record = {'phase': phase, 'stderrMergedIntoStdout': True}
            row['commands'].append(record)
            if remaining <= 0:
                record['deadlineExceeded'] = True
                write(evidence, records)
                raise ValueError('Production UI hierarchy deadline exceeded')
            record['timeoutSeconds'] = min(maximum, remaining)
            try:
                result = command(*args, timeout=record['timeoutSeconds'], allow_failure=True)
            except subprocess.TimeoutExpired as error:
                record.update(returnCode=None, timedOut=True, combinedOutput=output_text(error.output))
                if error.stderr is not None:
                    record['exceptionStderr'] = output_text(error.stderr)
                write(evidence, records)
                raise
            except Exception as error:
                record.update(error=type(error).__name__, message=str(error))
                write(evidence, records)
                raise
            record.update(returnCode=result.returncode, combinedOutput=output_text(result.stdout))
            write(evidence, records)
            need(time.monotonic() < deadline, 'Production UI hierarchy deadline exceeded')
            return result

        removed = observe('remove', ('shell', 'rm', '-f', remote), 10)
        need(removed.returncode == 0, 'Fresh UI file removal failed; see ' + evidence.name)
        dumped = observe('dump', ('shell', 'uiautomator', 'dump', remote), 35)
        dump_text = output_text(dumped.stdout).strip()
        generated = dumped.returncode == 0 and (not dump_text or re.fullmatch(
            r'UI hier(?:archy|chary) dumped to:\s*' + re.escape(remote), dump_text) is not None)
        unavailable = dumped.returncode in (0, 1) and re.fullmatch(
            r'ERROR:\s*(?:null root node(?: returned by UiTestAutomationBridge)?|could not get idle state|no active window)\.?',
            dump_text, re.I) is not None
        need(generated or unavailable, 'Unknown UI dump failure; see ' + evidence.name)
        read = observe('read', ('shell', 'cat', remote), 10)
        raw = output_text(read.stdout)
        if generated and read.returncode == 0:
            try:
                need(len(raw.encode('utf-8')) <= 8 * 1024 * 1024, 'Production UI hierarchy exceeds its XML limit')
                tree = ET.fromstring(raw)
                need(tree.tag == 'hierarchy' and list(tree.iter('node')), 'Actual UI hierarchy missing')
            except (ET.ParseError, ValueError) as error:
                row.update(error=type(error).__name__, message=str(error))
                write(evidence, records)
                raise
            row['accepted'] = True
            write(evidence, records)
            return raw, tree
        missing = read.returncode != 0 and re.fullmatch(
            r'cat:\s*' + re.escape(remote) + r': No such file or directory', raw.strip()) is not None
        retry = missing and attempt < attempts and deadline - time.monotonic() > .25
        row['retried'] = retry
        write(evidence, records)
        need(retry, 'Fresh production UI hierarchy unavailable; see ' + evidence.name)
        time.sleep(.25)
    raise ValueError('Fresh production UI hierarchy did not become available')


def failure_diagnostics(command, hierarchy, folder, deadline, error):
    """Bounded observations of a failed gate; diagnostics cannot replace its error."""
    result = {'error': type(error).__name__, 'message': str(error)}
    end = min(deadline, time.monotonic() + 10)
    for phase in ('screenshot', 'hierarchy'):
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        try:
            if phase == 'screenshot':
                captured = command('exec-out', 'screencap', '-p', timeout=min(5, remaining), allow_failure=True)
                image = captured.stdout
                result['screenshot'] = {'returnCode': captured.returncode, 'stderrMergedIntoStdout': True}
                if captured.returncode == 0 and image.startswith(b'\x89PNG\r\n\x1a\n') and len(image) > 1000:
                    (folder / 'failure-window.png').write_bytes(image)
                    result['screenshot']['saved'] = True
                else:
                    result['screenshot']['combinedOutput'] = output_text(image)
            else:
                hierarchy('failure-window', end=end, attempts=1)
                result['freshXmlSaved'] = True
        except Exception as diagnostic_error:
            result.setdefault('diagnosticErrors', []).append(
                {'phase': phase, 'error': type(diagnostic_error).__name__, 'message': str(diagnostic_error)})
    try:
        write(folder / 'failure.json', result)
    except Exception:
        pass


def rect(node):
    match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
    if not match or node.get('enabled') != 'true':
        return None
    left, top, right, bottom = map(int, match.groups())
    return (left, top, right, bottom) if right > left and bottom > top else None


def tag_name(node):
    value = node.get('resource-id', '')
    return value[len(PACKAGE + ':id/'):] if value.startswith(PACKAGE + ':id/') else value


def control(tree, tag):
    rows = [node for node in tree.iter('node') if node.get('package') == PACKAGE and tag_name(node) == tag and rect(node)]
    need(len(rows) <= 1, 'Ambiguous production Home control: ' + tag)
    return rows[0] if rows else None


def wait_control(hierarchy, tag, deadline):
    while time.monotonic() < deadline:
        snapshot = hierarchy('current-window', end=deadline)
        need(time.monotonic() < deadline, 'Production UI control deadline exceeded')
        node = control(snapshot, tag)
        if node is not None:
            return node
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(.3, remaining))
    raise ValueError('Production upgrade native control unavailable: ' + tag)


def submit_fixture_url(hierarchy, command, folder, global_deadline, url, page):
    """Acknowledge each planned input chunk before one native Go, within 60 seconds."""
    need(page in ('a', 'b') and isinstance(url, str) and url.isascii() and 0 < len(url) <= 128,
         'A bounded ASCII fixture URL and page are required')
    started = time.monotonic()
    end = min(global_deadline, started + 60)
    prefix = 'seed-input-' + page
    path = folder / (prefix + '.json')
    need(not path.exists(), 'URL input observations must be fresh')
    ledger = {'schema': 'mouse-home60-fixture-url-input/v1', 'package': PACKAGE, 'page': page,
              'expectedUrl': url, 'chunkSize': 4, 'budgetSeconds': min(60.0, end - started),
              'actions': [], 'observations': [], 'goAttempted': False, 'submitted': False}

    def save():
        write(path, ledger)

    def remaining(cap):
        seconds = end - time.monotonic()
        need(seconds > 0, 'Production fixture URL input deadline exceeded')
        return min(cap, seconds)

    def act(kind, *args):
        remaining(45)
        row = {'kind': kind, 'command': list(args)}
        ledger['actions'].append(row)
        save()
        timeout = remaining(45)
        row.update(timeoutSeconds=timeout, startedSeconds=time.monotonic() - started)
        if kind == 'go':
            ledger['goAttempted'] = True
        try:
            result = command(*args, timeout=timeout, allow_failure=True)
        except Exception as error:
            row.update(error=type(error).__name__, message=str(error)[:2048])
            save()
            raise
        row.update(returnCode=result.returncode, completedSeconds=time.monotonic() - started,
                   combinedOutput=output_text(result.stdout)[:2048])
        save()
        need(result.returncode == 0, 'Production fixture URL input action failed: ' + kind)
        remaining(45)

    def node(tree, tag):
        rows = [item for item in tree.iter('node') if item.get('resource-id', '').split('/')[-1] == tag]
        need(len(rows) <= 1, 'Ambiguous production URL input control: ' + tag)
        need(not rows or rows[0].get('package') == PACKAGE, 'Foreign production URL input control: ' + tag)
        return rows[0] if rows else None

    def observe(phase, expected=None):
        remaining(60)
        name = prefix + '-' + str(len(ledger['observations']) + 1)
        tree = hierarchy(name, end=end)
        remaining(60)
        row = {'phase': phase, 'xml': name + '.xml', 'xmlSha256': sha(folder / (name + '.xml')),
               'observedSeconds': time.monotonic() - started,
               'expectedPrefixLength': None if expected is None else len(expected)}
        ledger['observations'].append(row)
        save()
        editor, bar, go = (node(tree, tag) for tag in ('home_address', 'home_address_bar', 'home_reload'))
        row.update(editorText=None if editor is None else editor.get('text', ''),
                   editorFocused=editor is not None and editor.get('focused') == 'true',
                   editorBounds=None if editor is None else rect(editor),
                   barBounds=None if bar is None else rect(bar), goBounds=None if go is None else rect(go))
        save()
        return editor, bar, go, row

    def editable(editor, focused):
        return (editor is not None and editor.get('class') == 'android.widget.EditText'
                and rect(editor) is not None and editor.get('clickable') == 'true'
                and (not focused or editor.get('focused') == 'true'))

    def pause():
        time.sleep(remaining(.1))

    def wait_editor(phase, expected=None, focused=True):
        while True:
            editor, _, _, row = observe(phase, expected)
            if editable(editor, focused) and (expected is None or editor.get('text', '') == expected):
                return editor, row
            pause()  # Read-only polling; an input chunk is never sent again.

    try:
        save()
        editor, _ = wait_editor('address', focused=False)
        left, top, right, bottom = rect(editor)
        act('focus', 'shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))
        wait_editor('focused-before-select')
        act('select-all', 'shell', 'input', 'keycombination', '113', '29')
        wait_editor('focused-before-input')
        for offset in range(0, len(url), 4):
            chunk = url[offset:offset + 4]
            act('chunk', 'shell', 'input', 'text', chunk)
            wait_editor('prefix', url[:offset + len(chunk)])
        previous = None
        while True:
            editor, bar, go, row = observe('go-ready', url)
            bar_bounds = rect(bar) if bar is not None else None
            go_bounds = rect(go) if go is not None else None
            contained = (bar_bounds is not None and go_bounds is not None
                         and bar_bounds[0] <= go_bounds[0] < go_bounds[2] <= bar_bounds[2]
                         and bar_bounds[1] <= go_bounds[1] < go_bounds[3] <= bar_bounds[3])
            ready = (editable(editor, True) and editor.get('text', '') == url and contained
                     and go.get('clickable') == 'true')
            measured = (rect(editor), bar_bounds, go_bounds) if ready else None
            stable = ready and previous == measured
            row['consecutiveStableSamples'] = 2 if stable else 1 if ready else 0
            save()
            if stable:
                left, top, right, bottom = go_bounds
                act('go', 'shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))
                ledger.update(submitted=True, completedSeconds=time.monotonic() - started)
                save()
                return
            previous = measured
            pause()
    except Exception as error:
        ledger.update(error=type(error).__name__, message=str(error)[:2048])
        save()
        raise


def avatar_offer_skip_control(tree):
    """Require the actual unselected first-avatar offer on the fresh Home63 guest."""
    controls = {}
    for tag, enabled in (('avatar_picker', 'true'), ('avatar_skip', 'true'), ('avatar_choose', 'false')):
        rows = [node for node in tree.iter('node') if node.get('package') == PACKAGE and tag_name(node) == tag]
        need(len(rows) == 1 and rows[0].get('enabled') == enabled, 'Actual unselected baseline avatar offer required: ' + tag)
        bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', rows[0].get('bounds', ''))
        need(bounds is not None, 'Baseline avatar control bounds missing: ' + tag)
        left, top, right, bottom = map(int, bounds.groups())
        need(right > left and bottom > top, 'Baseline avatar control is not visible: ' + tag)
        controls[tag] = rows[0]
    presets = [node for node in tree.iter('node') if node.get('package') == PACKAGE
               and tag_name(node).startswith('avatar_mouse-')]
    need(presets and all(node.get('checkable') == 'true' and node.get('checked') == 'false' for node in presets),
         'Baseline offer must not contain a preselected or locked selected avatar')
    return controls['avatar_skip']


def upgrade_home_visible(tree):
    return (control(tree, 'home_address') is not None
            and not any(node.get('package') == PACKAGE and tag_name(node) in ('avatar_picker', 'welcome_screen')
                        for node in tree.iter('node')))


def skip_baseline_avatar_offer(hierarchy, command, folder, global_deadline):
    """One native Skip before state creation; offer, action and Home share 60 seconds."""
    started = time.monotonic()
    end = min(global_deadline, started + 60)
    wait_control(hierarchy, 'avatar_picker', end)  # An early Home cannot hide a later asynchronous offer.
    offered = hierarchy('old-avatar-offer', image=True, end=end)
    skip = avatar_offer_skip_control(offered)
    left, top, right, bottom = rect(skip)
    args = ('shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))
    action = {'schema': 'mouse-home60-baseline-avatar-skip/v1', 'package': PACKAGE, 'control': 'avatar_skip',
              'bounds': [left, top, right, bottom], 'command': list(args),
              'beforeXmlSha256': sha(folder / 'old-avatar-offer.xml'),
              'beforePngSha256': sha(folder / 'old-avatar-offer.png'), 'budgetSeconds': min(60.0, end - started)}
    tap_started = time.monotonic()
    remaining = end - tap_started
    need(remaining > 0, 'Production baseline avatar deadline exceeded before Skip')
    action['tapStartedSeconds'] = tap_started - started
    result = command(*args, timeout=min(45, remaining), allow_failure=True)
    action.update(returnCode=result.returncode, tapCompletedSeconds=time.monotonic() - started)
    write(folder / 'baseline-avatar-skip.json', action)
    need(result.returncode == 0, 'Actual production avatar Skip action failed')
    need(time.monotonic() < end, 'Production baseline avatar deadline exceeded after Skip')
    while time.monotonic() < end:
        snapshot = hierarchy('current-window', end=end)
        need(time.monotonic() < end, 'Production baseline avatar deadline exceeded after Skip')
        if upgrade_home_visible(snapshot):
            restored = hierarchy('old-onboarded-home', image=True, end=end)
            visible_at = time.monotonic()
            need(visible_at < end, 'Production baseline avatar capture deadline exceeded')
            need(upgrade_home_visible(restored), 'Actual Home must remain visible after avatar Skip')
            action['homeVisibleSeconds'] = visible_at - started
            write(folder / 'baseline-avatar-skip.json', action)
            return restored
        remaining = end - time.monotonic()
        if remaining > 0:
            time.sleep(min(.3, remaining))
    raise ValueError('Production baseline Home unavailable after avatar Skip')


def verify_baseline_avatar_transition(folder, read):
    """Read the actual Home63 offer, one bounded native tap and the resulting Home."""
    skip = avatar_offer_skip_control(read_tree(folder, 'old-avatar-offer'))
    bounds = list(rect(skip))
    left, top, right, bottom = bounds
    action = read(folder / 'baseline-avatar-skip.json')
    need(type(action) is dict and set(action) == {'schema', 'package', 'control', 'bounds', 'command',
         'beforeXmlSha256', 'beforePngSha256', 'budgetSeconds', 'tapStartedSeconds', 'tapCompletedSeconds',
         'returnCode', 'homeVisibleSeconds'}, 'Complete actual baseline avatar Skip observation required')
    need(action['schema'] == 'mouse-home60-baseline-avatar-skip/v1' and action['package'] == PACKAGE
         and action['control'] == 'avatar_skip' and action['bounds'] == bounds
         and action['command'] == ['shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2)]
         and type(action['returnCode']) is int and action['returnCode'] == 0
         and action['beforeXmlSha256'] == sha(folder / 'old-avatar-offer.xml')
         and action['beforePngSha256'] == sha(folder / 'old-avatar-offer.png'),
         'Actual native Skip must match the captured enabled control')
    fields = ('budgetSeconds', 'tapStartedSeconds', 'tapCompletedSeconds', 'homeVisibleSeconds')
    need(all(type(action[name]) in (int, float) for name in fields)
         and 0 < action['budgetSeconds'] <= 60
         and 0 <= action['tapStartedSeconds'] <= action['tapCompletedSeconds'] <= action['homeVisibleSeconds'] < action['budgetSeconds'],
         'Avatar offer, Skip and baseline Home must share the original 60-second deadline')
    need(upgrade_home_visible(read_tree(folder, 'old-onboarded-home')), 'Raw baseline Home must be visible without avatar or welcome overlays')
    return action


def menu_entry(tree):
    """Choose only an observed native route; page60 reveals management via its count."""
    need(not any(node.get('package') == PACKAGE and tag_name(node) in ('avatar_picker', 'welcome_screen')
                 for node in tree.iter('node')), 'Completed onboarding must remain completed before opening the menu')
    if control(tree, 'home_menu') is not None:
        return 'home_menu'
    need(control(tree, 'home_address') is not None and control(tree, 'home_windows') is not None,
         'The actual page window count must reveal Home management')
    return 'home_windows'


def contains_text(node, value):
    return any(value in child.get('text', '').split('\n') for child in node.iter('node') if child.get('package') == PACKAGE)


def text_control(tree, value):
    rows = [node for node in tree.iter('node') if node.get('package') == PACKAGE and rect(node)
            and value in node.get('text', '').split('\n')]
    if not rows:
        return None
    area = lambda node: (rect(node)[2] - rect(node)[0]) * (rect(node)[3] - rect(node)[1])
    smallest = min(map(area, rows))
    rows = [node for node in rows if area(node) == smallest]
    need(len({rect(node) for node in rows}) == 1, 'Ambiguous production Home text: ' + value)
    return rows[0]


def selected(node):
    return node is not None and (node.get('selected') == 'true' or node.get('checked') == 'true')


def appearance(tree):
    need(selected(control(tree, 'theme_dark')), 'Actual dark theme must remain selected')
    choices = [node for node in tree.iter('node') if node.get('package') == PACKAGE and rect(node)
               and selected(node) and contains_text(node, 'English')]
    need(len(choices) == 1, 'Actual English language must remain selected')
    return {'theme': 'dark', 'language': 'en'}


def window_rows(tree, titles):
    rows = [node for node in tree.iter('node') if node.get('package') == PACKAGE and rect(node)
            and re.fullmatch(r'window_[A-Za-z0-9_-]{1,100}', tag_name(node))]
    need(len(rows) == 2 and len({tag_name(node) for node in rows}) == 2, 'Exactly two distinct normal windows required')
    need(selected(control(tree, 'normal_windows')), 'Fixture windows must be normal browser windows')
    result = {}
    for page, title in titles.items():
        matches = [node for node in rows if contains_text(node, title)]
        need(len(matches) == 1, 'Saved window title missing or ambiguous: ' + page)
        result[page] = {'tag': tag_name(matches[0]), 'title': title}
    need(len({row['tag'] for row in result.values()}) == 2, 'Both URLs must retain independent windows')
    return result



def overview_rows(tree, titles):
    """Read candidate64's one Home grid while preserving persistent window IDs."""
    need(control(tree, 'home_grid') is not None and control(tree, 'home_rooms_strip') is not None,
         'Candidate windows must appear in the actual central Home grid')
    private = control(tree, 'home_private_toggle')
    need(private is not None and private.get('selected') == 'false', 'Candidate fixture must stay in normal browsing')
    rows = [node for node in tree.iter('node') if node.get('package') == PACKAGE and rect(node)
            and re.fullmatch(r'home_grid_window_[A-Za-z0-9_-]{1,100}', tag_name(node))]
    need(len(rows) == 2 and len({tag_name(node) for node in rows}) == 2, 'Exactly two distinct restored normal windows required')
    result = {}
    for page, title in titles.items():
        matches = [node for node in rows if contains_text(node, title)]
        need(len(matches) == 1, 'Restored Home window title missing or ambiguous: ' + page)
        result[page] = {'tag': tag_name(matches[0])[len('home_grid_'):], 'title': title}
    need(len({row['tag'] for row in result.values()}) == 2, 'Both URLs must retain independent persistent window IDs')
    return result


def address(tree, url, require_focused=False):
    node = control(tree, 'home_address')
    need(node is not None and contains_text(node, url), 'Actual address field did not restore the exact fixture URL')
    need(upgrade_home_visible(tree), 'Browser interaction requires completed welcome and avatar introduction')
    if require_focused:
        need(node.get('focused') == 'true' and control(tree, 'home_close_search') is not None,
             'Full URL readback requires the actual focused address editor and its cancel action')
    else:
        need(node.get('focused') == 'false' and control(tree, 'home_close_search') is None,
             'Baseline63 full URL must be read at rest without opening search')
        need(all(control(tree, tag) is not None for tag in ('home_content', 'home_site', 'home_windows'))
             and all(control(tree, tag) is None for tag in ('home_sheet', 'home_grid')),
             'Baseline63 address observation requires the visible page, not Home or an open panel')


def bookmark(tree, title):
    need(text_control(tree, 'Bookmarks') is not None, 'Actual bookmark panel required')
    node = text_control(tree, title)
    need(node is not None and not any(re.fullmatch(r'window_[A-Za-z0-9_-]{1,100}', tag_name(row)) for row in tree.iter('node')),
         'Saved bookmark must be visible independently of the window selector')
    return node


def installed(raw, code):
    need(re.search(r'Package \[' + re.escape(PACKAGE) + r'\]', raw), 'Production package dump required')
    codes = re.findall(r'^\s*versionCode=(\d+)(?:\s|$)', raw, re.M)
    versions = re.findall(r'^\s*versionName=(\S+)\s*$', raw, re.M)
    uids = re.findall(r'^\s*(?:userId|appId)=(\d+)\s*$', raw, re.M)
    need(codes == [str(code)] and versions == [f'6.0.{code - 600}'] and len(uids) == 1 and int(uids[0]) > 0,
         'One exact production version and UID required')
    need(not re.search(r'flags=\[[^\]]*\bDEBUGGABLE\b', raw), 'Upgrade must use production, non-debuggable packages')
    return {'versionCode': code, 'version': versions[0], 'uid': int(uids[0])}


def baseline_badging(raw):
    packages = [line for line in raw.splitlines() if line.startswith('package:')]
    need(len(packages) == 1 and re.match(r"package:\s+name='black\.mouse\.home'\s+versionCode='663'\s+versionName='6\.0\.63'(?:\s|$)", packages[0]),
         'The immutable production Home63 package identity differs')
    for key in ('name', 'versionCode', 'versionName'):
        need(len(re.findall(r"(?:^|\s)" + key + r"='[^']*'", packages[0])) == 1, 'Ambiguous baseline manifest identity')
    need('application-debuggable' not in raw, 'Baseline must be the production release')
    launchers = [line for line in raw.splitlines() if line.startswith('launchable-activity:')]
    need(len(launchers) == 1 and re.match(r"launchable-activity:\s+name='black\.mouse\.home\.MainActivity'(?:\s|$)", launchers[0]),
         'Home63 launcher must be its actual MainActivity')


def prepare_baseline(out, sdk, publisher):
    folder = out / 'upgrade-input'
    need(not folder.exists(), 'A fresh immutable upgrade baseline stage is required')
    folder.mkdir()
    apk = folder / 'Mouse-Home-6.0.63-Android.apk'
    with apk.open('xb') as target:
        observed, _ = publisher.public_get(BASELINE['url'], BASELINE['size'], target)
    need(observed == {'size': BASELINE['size'], 'sha256': BASELINE['sha256'], 'anonymousFullGet': True},
         'Public Home63 bytes differ from the immutable reviewed APK')
    t = publisher.tools(sdk)
    signature = publisher.signature_report(t['apksigner'], apk)
    badging = publisher.run([t['aapt2'], 'dump', 'badging', apk]).stdout.decode('utf-8', 'strict')
    baseline_badging(badging)
    (folder / 'signature.txt').write_text(signature)
    (folder / 'badging.txt').write_text(badging)
    write(folder / 'public.json', {**BASELINE, 'anonymousFullGet': True})


class BrowserFixture:
    """Owned loopback pages. Sealing is irreversible and removes every seed path."""
    def __init__(self, folder):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.token = secrets.token_hex(16)
        self.titles = {page: 'Upgrade55-' + page.upper() + '-' + self.token[:8] for page in ('a', 'b')}
        self.events = []
        self.issued = {}
        self.phase = 'seed'
        self.sealed_at = None
        self.lock = threading.RLock()
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(10)

            def log_message(self, *_args):
                pass

            def send(self, status, payload, mime, cookie=False):
                self.send_response(status)
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(len(payload)))
                self.send_header('Cache-Control', 'no-store, max-age=0')
                if cookie:
                    self.send_header('Set-Cookie', 'mouse55_session=' + fixture.token + '; Path=/; Max-Age=86400; HttpOnly; SameSite=Strict')
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                with fixture.lock:
                    paths = {path: page for page, path in fixture.paths.items()}
                    if self.headers.get('Host') != fixture.host or self.path not in paths:
                        self.send(404, b'No fixture resource', 'text/plain')
                        return
                    page = paths[self.path]
                    challenge = secrets.token_hex(16)
                    phase = fixture.phase
                    html = fixture.html(page, phase, challenge).encode()
                    sequence = len(fixture.events) + 1
                    filename = f'served/{sequence}.html'
                    path = fixture.folder / filename
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes(html)
                    event = {'sequence': sequence, 'event': 'page', 'page': page, 'phase': phase, 'challenge': challenge,
                             'path': self.path, 'setCookie': phase == 'seed', 'file': filename,
                             'size': len(html), 'sha256': hashlib.sha256(html).hexdigest()}
                    fixture.issued[challenge] = event
                    fixture.events.append(event)
                    need(len(fixture.events) <= 256, 'Bounded upgrade fixture request limit exceeded')
                    self.send(200, html, 'text/html; charset=utf-8', phase == 'seed')

            def do_POST(self):
                length = self.headers.get('Content-Length', '')
                if self.path != '/report' or self.headers.get('Host') != fixture.host or self.headers.get('Origin') != fixture.origin \
                        or not length.isdecimal() or not 0 < int(length) <= 2048:
                    self.send(400, b'Invalid owned fixture request', 'text/plain')
                    return
                try:
                    body = json.loads(self.rfile.read(int(length)))
                except (ValueError, UnicodeDecodeError):
                    self.send(400, b'Invalid owned fixture JSON', 'text/plain')
                    return
                with fixture.lock:
                    issued = fixture.issued.get(body.get('challenge')) if type(body) is dict else None
                    accepted = type(body) is dict and set(body) == {'page', 'phase', 'challenge', 'stored', 'dark'} \
                        and issued is not None and body['page'] == issued['page'] and body['phase'] == issued['phase'] == fixture.phase \
                        and body['stored'] == fixture.token and body['dark'] is True \
                        and self.headers.get('Cookie', '') == 'mouse55_session=' + fixture.token
                    fixture.events.append({'sequence': len(fixture.events) + 1, 'event': 'report', 'phase': fixture.phase,
                                           'body': body, 'rawCookie': self.headers.get('Cookie', ''),
                                           'origin': self.headers.get('Origin', ''), 'accepted': accepted})
                    need(len(fixture.events) <= 256, 'Bounded upgrade fixture request limit exceeded')
                    self.send(200 if accepted else 409, b'OK' if accepted else b'Preserved browser state differs', 'text/plain')

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.host = f'127.0.0.1:{self.port}'
        self.origin = 'http://' + self.host
        self.paths = {page: '/' + page + '/' + self.token for page in ('a', 'b')}
        self.urls = {page: self.origin + path for page, path in self.paths.items()}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def html(self, page, phase, challenge):
        key = 'mouse54_upgrade_' + page
        seed = 'localStorage.setItem(' + json.dumps(key) + ',' + json.dumps(self.token) + ');' if phase == 'seed' else ''
        return ('<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">'
                '<meta name="color-scheme" content="light dark"><title>' + self.titles[page] + '</title>'
                '<style>body{font:24px system-ui;margin:24px;color:#172c48;background:#fff}'
                '@media(prefers-color-scheme:dark){body{color:#fff;background:#172c48}}</style></head><body>'
                '<h1>' + self.titles[page] + '</h1><p id="result">Checking preserved browser state</p><script>'
                '(async()=>{' + seed
                + 'if(document.readyState!=="complete")await new Promise(resolve=>addEventListener("load",resolve,{once:true}));'
                + 'const body={page:' + json.dumps(page) + ',phase:' + json.dumps(phase)
                + ',challenge:' + json.dumps(challenge) + ',stored:localStorage.getItem(' + json.dumps(key) + '),'
                'dark:matchMedia("(prefers-color-scheme:dark)").matches};'
                'const response=await fetch("/report",{method:"POST",headers:{"Content-Type":"application/json"},'
                'credentials:"same-origin",body:JSON.stringify(body)});document.querySelector("#result").textContent='
                + json.dumps(('Seeded ' if phase == 'seed' else 'Restored ') + self.titles[page])
                + '+(response.ok?" OK":" FAILED");})().catch(()=>{document.querySelector("#result").textContent="FAILED"});'
                '</script></body></html>')

    def start(self):
        self.thread.start()

    def seal(self):
        with self.lock:
            need(self.phase == 'seed' and self.sealed_at is None, 'Fixture boundary cannot be reset')
            need(all(self.has_report(page, 'seed') for page in ('a', 'b')), 'Both real Home63 pages must seed before sealing')
            self.phase = 'restored'
            self.sealed_at = len(self.events) + 1
            self.events.append({'sequence': self.sealed_at, 'event': 'sealed', 'readOnly': True})

    def has_report(self, page, phase, after=0):
        with self.lock:
            return any(event['event'] == 'report' and event['sequence'] > after and event['phase'] == phase
                       and event['accepted'] is True and event['body']['page'] == page for event in self.events)

    def evidence(self):
        with self.lock:
            return {'schema': 'mouse-home60-upgrade-browser/v1', 'loopbackOnly': True, 'token': self.token,
                    'origin': self.origin, 'urls': self.urls, 'titles': self.titles, 'sealedAt': self.sealed_at,
                    'readOnlyAfterBoundary': self.phase == 'restored', 'events': list(self.events)}

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def run_upgrade(pin, out, sdk, publisher, meta):
    need(pin['upgradeBaseline'] == BASELINE, 'Reviewed immutable baseline pin required')
    folder = out / 'signed/upgrade63'
    need(not folder.exists(), 'A fresh upgrade evidence directory is required')
    folder.mkdir()
    baseline = out / 'upgrade-input/Mouse-Home-6.0.63-Android.apk'
    need(baseline.is_file() and baseline.stat().st_size == BASELINE['size'] and sha(baseline) == BASELINE['sha256'], 'Baseline bytes changed')
    t = publisher.tools(sdk)
    (folder / 'baseline-signature.txt').write_text(publisher.signature_report(t['apksigner'], baseline))
    old_badging = publisher.run([t['aapt2'], 'dump', 'badging', baseline]).stdout.decode('utf-8', 'strict')
    baseline_badging(old_badging)
    (folder / 'baseline-badging.txt').write_text(old_badging)
    public = publisher.read_json(out / 'upgrade-input/public.json')
    need(public == {**BASELINE, 'anonymousFullGet': True}, 'Baseline anonymous readback changed')
    write(folder / 'baseline-public.json', public)
    proof = {'schema': 'mouse-home63-to64-production-upgrade/v1', 'source': pin['source'], 'applicationId': PACKAGE,
             'baseline': BASELINE, 'candidate': meta, 'fromCode': 663, 'toCode': 664, 'physicalPhoneVerified': False,
             'physicalTvVerified': False, 'inAppUpdaterUsed': False,
             'method': 'adb install -r exact signed APK on isolated owned AVD', 'passed': False}
    write(folder / 'receipt.json', proof)
    deadline = time.monotonic() + 18 * 60
    fixture = BrowserFixture(folder)
    fixture.start()

    def command(*args, timeout=45, allow_failure=False):
        remaining = deadline - time.monotonic()
        need(remaining > 0, 'Production upgrade exceeded its explicit18-minute deadline')
        return publisher.run(['adb', *args], timeout=min(timeout, remaining), allow_failure=allow_failure)

    def text(*args, **kwargs):
        return command(*args, **kwargs).stdout.decode('utf-8', 'replace')

    read_sequence = 0

    def hierarchy(name, image=False, end=None, attempts=3):
        nonlocal read_sequence
        end = min(deadline, time.monotonic() + 60 if end is None else end)
        # A failed observation must not leave an earlier local XML under its name.
        (folder / (name + '.xml')).unlink(missing_ok=True)
        if image:
            (folder / (name + '.png')).unlink(missing_ok=True)
        read_sequence += 1
        raw, tree = fresh_hierarchy(command, folder, read_sequence, end, attempts)
        (folder / (name + '.xml')).write_text(raw)
        if image:
            remaining = end - time.monotonic()
            need(remaining > 0, 'Production UI capture deadline exceeded')
            value = command('exec-out', 'screencap', '-p', timeout=min(30, remaining)).stdout
            need(time.monotonic() < end, 'Production UI capture deadline exceeded')
            need(value.startswith(b'\x89PNG\r\n\x1a\n') and len(value) > 1000, 'Actual upgrade screenshot missing')
            (folder / (name + '.png')).write_bytes(value)
        return tree

    def wait_tag(tag, timeout=60):
        end = min(deadline, time.monotonic() + timeout)
        return wait_control(hierarchy, tag, end)

    def tap(node):
        bounds = rect(node)
        need(bounds is not None, 'Visible production action bounds required')
        left, top, right, bottom = bounds
        text('shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))

    def click(tag):
        tap(wait_tag(tag))

    def open_menu():
        # The signed663 baseline exposes management through its original window control.
        # Do not send blind taps or interpret the address-bar cross as Reload.
        if menu_entry(hierarchy('menu-source')) == 'home_windows':
            click('home_windows')
        click('home_menu')

    def launch(name):
        raw = text('shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity', timeout=60)
        (folder / (name + '.txt')).write_text(raw)
        need('Status: ok' in raw and 'Error:' not in raw, 'Actual production activity launch failed')

    def pid():
        value = text('shell', 'pidof', PACKAGE).strip()
        need(re.fullmatch(r'[1-9][0-9]*', value), 'One actual production main process required')
        return int(value)

    def observe_address(name, url, image=True):
        # Home64 shows just the hostname at rest. Reveal the complete URL with
        # a real address tap; never substitute the hostname for the distinct
        # /a/ and /b/ document URLs in the preservation proof.
        click('home_address')
        end = min(deadline, time.monotonic() + 60)
        while time.monotonic() < end:
            snapshot = hierarchy(name + '-address-focus', end=end)
            editor = control(snapshot, 'home_address')
            if (editor is not None and editor.get('focused') == 'true'
                    and contains_text(editor, url) and control(snapshot, 'home_close_search') is not None):
                break
            time.sleep(min(.2, max(0, end - time.monotonic())))
        need(time.monotonic() < end, 'The focused address did not reveal the exact restored URL')
        snapshot = hierarchy(name, image=image, end=end)
        address(snapshot, url, require_focused=True)
        # This dedicated cancel button clears focus and hides the keyboard.
        # Never press Go, edit the URL, reload, or close the document to observe it.
        click('home_close_search')
        end = min(deadline, time.monotonic() + 60)
        while time.monotonic() < end:
            closed = hierarchy(name + '-address-closed', end=end)
            editor = control(closed, 'home_address')
            if (editor is not None and editor.get('focused') == 'false'
                    and control(closed, 'home_close_search') is None):
                need(upgrade_home_visible(closed), 'Closing address inspection must leave the current page open')
                return snapshot
            time.sleep(min(.2, max(0, end - time.monotonic())))
        raise ValueError('The address inspection did not close without navigation')

    def check_page(page, phase, capture, after=0):
        end = min(deadline, time.monotonic() + 60)
        while time.monotonic() < end and not fixture.has_report(page, phase, after):
            with fixture.lock:
                rejected = [event for event in fixture.events if event['event'] == 'report' and event['sequence'] > after
                            and event['phase'] == phase and event['accepted'] is False]
            need(not rejected, 'Actual browser lost its cookie, localStorage or selected theme')
            time.sleep(.2)
        need(fixture.has_report(page, phase, after), 'Actual browser did not report preserved origin state: ' + page)
        wait_tag('home_address')
        if phase == 'seed':
            # Published63 already exposes the complete URL without focus.
            # Read fresh XML/PNG directly; there is no owner action to retry.
            address(hierarchy(capture, image=True), fixture.urls[page], require_focused=False)
        else:
            observe_address(capture, fixture.urls[page])

    def open_url(page):
        submit_fixture_url(hierarchy, command, folder, deadline, fixture.urls[page], page)
        check_page(page, 'seed', 'seed-' + page)

    def installed_bytes(name, expected):
        raw = text('shell', 'pm', 'path', PACKAGE).strip()
        need(re.fullmatch(r'package:/data/app/[A-Za-z0-9_~+=/.-]+/base\.apk', raw), 'One actual installed base APK required')
        with tempfile.TemporaryDirectory(prefix='mouse-home64-upgrade-apk-') as temp:
            destination = Path(temp) / 'base.apk'
            text('pull', raw[len('package:'):], str(destination), timeout=180)
            observed = {'size': destination.stat().st_size, 'sha256': sha(destination)}
        need(observed == {key: expected[key] for key in ('size', 'sha256')}, 'Installed APK bytes differ from the signed package')
        write(folder / (name + '.json'), observed)

    try:
        publisher.prepare_signed_emulator(folder)
        publisher.platform_helper().capture_platform(folder, 'mouse-home60-upgrade')
        publisher.platform_helper().prepare_software_keyboard(folder, 'mouse-home60-upgrade')
        need(text('shell', 'am', 'get-current-user').strip() == '0', 'Fresh owner profile required')
        packages = text('shell', 'pm', 'list', 'packages', '--user', '0', PACKAGE)
        (folder / 'initial-packages.txt').write_text(packages)
        need(not packages.strip(), 'The dedicated upgrade AVD must begin without Home or a debug fixture')
        text('logcat', '-c')
        text('reverse', f'tcp:{fixture.port}', f'tcp:{fixture.port}')
        result = text('install', '--no-streaming', str(baseline), timeout=240)
        (folder / 'install63.txt').write_text(result)
        need(len(re.findall(r'^Success\s*$', result, re.M)) == 1 and 'Failure' not in result, 'Exact production63 installation failed')
        old_raw = text('shell', 'dumpsys', 'package', PACKAGE)
        (folder / 'before-package.txt').write_text(old_raw)
        before = installed(old_raw, 663)
        installed_bytes('installed63-apk', BASELINE)
        launch('launch60')
        wait_tag('welcome_screen'); wait_tag('welcome_continue')
        hierarchy('old-welcome', image=True)
        click('welcome_language_en')
        welcome = hierarchy('old-welcome-choice', image=True)
        need(selected(control(welcome, 'welcome_language_en')), 'The baseline welcome must explicitly select English')
        click('welcome_continue')
        skip_baseline_avatar_offer(hierarchy, command, folder, deadline)
        open_menu(); click('home_settings'); click('theme_dark')
        english = text_control(hierarchy('old-language-choice'), 'English')
        need(english is not None, 'Actual Home63 language choice missing')
        tap(english)
        appearance(hierarchy('old-appearance', image=True))
        click('panel_close')
        open_url('a')
        click('home_site'); click('add_bookmark'); wait_tag('home_address')
        open_menu(); click('home_windows'); click('new_window'); open_url('b')
        open_menu(); click('home_windows'); wait_tag('normal_windows')
        windows = window_rows(hierarchy('old-windows', image=True), fixture.titles)
        click('panel_close')
        open_menu(); click('home_bookmarks')
        bookmark(hierarchy('old-bookmarks', image=True), fixture.titles['a'])
        click('panel_close')
        process_before = pid()
        # onStop persists app state; force-stop then removes every old process.
        text('shell', 'input', 'keyevent', 'KEYCODE_HOME')
        text('shell', 'am', 'force-stop', PACKAGE)
        stopped = command('shell', 'pidof', PACKAGE, allow_failure=True)
        need(stopped.returncode in (0, 1) and not stopped.stdout.strip(), 'Old production process survived force-stop')
        write(folder / 'process-stop.json', {'processBefore': process_before, 'pidofExitCode': stopped.returncode,
                                           'pidofOutput': stopped.stdout.decode().strip(), 'forceStopSucceeded': True})
        fixture.seal()
        expectation = {'windows': windows, 'urls': fixture.urls, 'titles': fixture.titles, 'theme': 'dark', 'language': 'en',
                       'bookmarkTitle': fixture.titles['a'], 'bookmarkUrl': fixture.urls['a'], 'activePage': 'b',
                       'processBefore': process_before, 'uid': before['uid']}
        write(folder / 'expectation.json', expectation)
        result = text('install', '--no-streaming', '-r', str(out / 'release' / publisher.APK), timeout=240)
        (folder / 'install64-over63.txt').write_text(result)
        need(len(re.findall(r'^Success\s*$', result, re.M)) == 1 and 'Failure' not in result, 'Signed64 APK-over63 update failed')
        new_raw = text('shell', 'dumpsys', 'package', PACKAGE)
        (folder / 'after-package.txt').write_text(new_raw)
        after = installed(new_raw, 664)
        need(after['uid'] == before['uid'], 'Production update replaced the existing application identity')
        installed_bytes('installed64-apk', meta)
        launch('launch64')
        # Home63 already completed its optional avatar offer before seeding.
        # A repeated offer or welcome is a preservation failure, never dismissed.
        check_page('b', 'restored', 'new-home', fixture.sealed_at)
        observe_address('new-restored-home', fixture.urls['b'])
        process_after = pid()
        need(process_after != process_before, 'The new production binary must run in a replacement process')
        click('home_windows'); wait_tag('home_grid'); wait_tag('home_private_toggle')
        need(overview_rows(hierarchy('new-windows', image=True), fixture.titles) == windows, 'Existing window IDs or titles changed')
        with fixture.lock:
            before_a = len(fixture.events)
        click('home_grid_' + windows['a']['tag'])
        check_page('a', 'restored', 'restored-a', before_a)
        click('home_windows'); click('home_grid_' + windows['b']['tag'])
        observe_address('selected-b', fixture.urls['b'], image=False)
        with fixture.lock:
            before_b = len(fixture.events)
        click('home_page_menu'); click('menu_reload')
        check_page('b', 'restored', 'restored-b', before_b)
        click('home_windows'); click('home_settings'); click('home_customize')
        appearance(hierarchy('new-appearance', image=True)); click('panel_close')
        click('home_settings'); click('settings_saved'); click('home_bookmarks')
        saved = bookmark(hierarchy('new-bookmarks', image=True), fixture.titles['a'])
        with fixture.lock:
            previous_event = len(fixture.events)
        tap(saved)
        check_page('a', 'restored', 'bookmark-opened', previous_event)
        errors = text('logcat', '-d', '-s', 'AndroidRuntime:E')
        need('FATAL EXCEPTION' not in errors and 'Process: ' + PACKAGE not in errors, 'Production upgrade crashed')
        proof.update({name: True for name in FLAGS})
        proof.update(processBefore=process_before, processAfter=process_after, uid=before['uid'], emulatorApi=36)
    except Exception as error:
        failure_diagnostics(command, hierarchy, folder, deadline, error)
        raise
    finally:
        write(folder / 'http.json', fixture.evidence())
        write(folder / 'receipt.json', proof)
        fixture.close()
        publisher.run(['adb', 'reverse', '--remove', f'tcp:{fixture.port}'], allow_failure=True)
        result = publisher.run(['adb', 'logcat', '-d', '-s', 'AndroidRuntime:E'], allow_failure=True)
        (folder / 'runtime-errors.txt').write_bytes(result.stdout)
    verify_upgrade_evidence(pin, folder, meta, publisher.read_json)


def read_tree(folder, name):
    path = folder / (name + '.xml')
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8 * 1024 * 1024, 'Missing bounded upgrade XML: ' + name)
    return ET.fromstring(path.read_bytes())


def verify_http(folder, value):
    need(value.get('schema') == 'mouse-home60-upgrade-browser/v1' and value.get('loopbackOnly') is True
         and value.get('readOnlyAfterBoundary') is True and re.fullmatch(r'[a-f0-9]{32}', value.get('token', '')),
         'Owned browser fixture and irreversible read-only boundary required')
    token = value['token']
    need(re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}', value.get('origin', ''))
         and 1 <= int(value['origin'].rsplit(':', 1)[1]) <= 65535, 'Browser fixture must stay on loopback')
    need(value.get('urls') == {page: value['origin'] + '/' + page + '/' + token for page in ('a', 'b')}
         and value.get('titles') == {page: 'Upgrade55-' + page.upper() + '-' + token[:8] for page in ('a', 'b')}, 'Exact owned fixture origin and page identity required')
    events = value.get('events')
    need(type(events) is list and 9 <= len(events) <= 256 and type(value.get('sealedAt')) is int, 'Bounded raw browser exchanges required')
    sealed = False
    issued = {}
    passed = set()
    for sequence, event in enumerate(events, 1):
        need(type(event) is dict and type(event.get('sequence')) is int and event['sequence'] == sequence, 'Raw browser events must preserve their actual order')
        if event.get('event') == 'sealed':
            need(not sealed and value['sealedAt'] == sequence and event.get('readOnly') is True
                 and {('seed', 'a'), ('seed', 'b')} <= passed, 'A single boundary must follow real Home63 state creation')
            sealed = True
            continue
        phase = 'restored' if sealed else 'seed'
        need(event.get('phase') == phase, 'Baseline cannot be seeded again after package replacement')
        if event.get('event') == 'page':
            page = event.get('page')
            challenge = event.get('challenge')
            need(page in ('a', 'b') and re.fullmatch(r'[a-f0-9]{32}', challenge or '') and challenge not in issued
                 and event.get('path') == '/' + page + '/' + token and event.get('setCookie') is (not sealed)
                 and event.get('file') == f'served/{sequence}.html', 'Actual served page/cookie boundary differs')
            path = folder / event['file']
            need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 16384
                 and type(event.get('size')) is int and event['size'] == path.stat().st_size and event.get('sha256') == sha(path), 'Exact served fixture page bytes required')
            html = path.read_text()
            need('localStorage.getItem(' in html and json.dumps(challenge) in html
                 and ('localStorage.setItem(' in html) is (not sealed), 'Restored fixture pages must not recreate browser storage')
            issued[challenge] = (phase, page)
        elif event.get('event') == 'report':
            body = event.get('body', {})
            need(type(body) is dict and set(body) == {'page', 'phase', 'challenge', 'stored', 'dark'}
                 and issued.get(body.get('challenge')) == (phase, body.get('page'))
                 and body.get('phase') == phase and body.get('stored') == token and body.get('dark') is True
                 and event.get('rawCookie') == 'mouse55_session=' + token and event.get('origin') == value['origin']
                 and event.get('accepted') is True, 'Actual same-origin JavaScript, HttpOnly cookie and dark theme must survive')
            passed.add((phase, body['page']))
        else:
            raise ValueError('Unknown browser fixture event')
    need(sealed and {('seed', 'a'), ('seed', 'b'), ('restored', 'a'), ('restored', 'b')} <= passed,
         'Both real pages must retain cookie and localStorage after the signed upgrade')


def verify_upgrade_evidence(pin, folder, meta, read):
    need(pin.get('upgradeBaseline') == BASELINE, 'Reviewed immutable production baseline missing')
    platform_spec = importlib.util.spec_from_file_location('home60_upgrade_platform', Path(__file__).with_name('home60-android-platform.py'))
    platform = importlib.util.module_from_spec(platform_spec)
    platform_spec.loader.exec_module(platform)
    platform.validate_platform(folder, 'mouse-home60-upgrade')
    platform.validate_software_keyboard(folder, 'mouse-home60-upgrade')
    proof = read(folder / 'receipt.json')
    need(proof.get('schema') == 'mouse-home63-to64-production-upgrade/v1' and proof.get('source') == pin['source']
         and proof.get('applicationId') == PACKAGE and proof.get('baseline') == BASELINE and proof.get('candidate') == meta
         and type(proof.get('fromCode')) is int and proof['fromCode'] == 663 and type(proof.get('toCode')) is int and proof['toCode'] == 664
         and proof.get('physicalPhoneVerified') is False and proof.get('physicalTvVerified') is False
         and proof.get('inAppUpdaterUsed') is False
         and proof.get('method') == 'adb install -r exact signed APK on isolated owned AVD'
         and type(proof.get('emulatorApi')) is int and proof['emulatorApi'] == 36
         and all(proof.get(name) is True for name in FLAGS), 'Complete signed663 ->664 upgrade evidence required')
    need(read(folder / 'baseline-public.json') == {**BASELINE, 'anonymousFullGet': True}, 'Actual immutable60 public byte readback required')
    baseline_badging((folder / 'baseline-badging.txt').read_text())
    signature = (folder / 'baseline-signature.txt').read_text()
    need(re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-f0-9]{64})\s*$', signature, re.M) == [SIGNER]
         and 'Verified using v2 scheme (APK Signature Scheme v2): true' in signature, 'Production baseline signature differs')
    need((folder / 'initial-packages.txt').read_text().strip() == '', 'Upgrade AVD must start empty')
    for name in ('install63.txt', 'install64-over63.txt'):
        raw = (folder / name).read_text()
        need(len(re.findall(r'^Success\s*$', raw, re.M)) == 1 and 'Failure' not in raw, 'Actual successful APK installation records required')
    before = installed((folder / 'before-package.txt').read_text(), 663)
    after = installed((folder / 'after-package.txt').read_text(), 664)
    need(before['uid'] == after['uid'] == proof.get('uid') and type(proof.get('uid')) is int, 'Upgrade must preserve the actual production application UID')
    for name, expected in (('installed63-apk', BASELINE), ('installed64-apk', meta)):
        need(read(folder / (name + '.json')) == {key: expected[key] for key in ('size', 'sha256')}, 'Actual installed base APK readback differs')
    stopped = read(folder / 'process-stop.json')
    need(type(proof.get('processBefore')) is int and proof['processBefore'] > 0
         and type(proof.get('processAfter')) is int and proof['processAfter'] > 0 and proof['processBefore'] != proof['processAfter']
         and stopped.get('processBefore') == proof['processBefore'] and stopped.get('forceStopSucceeded') is True
         and type(stopped.get('pidofExitCode')) is int and stopped['pidofExitCode'] in (0, 1) and stopped.get('pidofOutput') == '',
         'A real process death must separate signed663 and664')
    http = read(folder / 'http.json')
    verify_http(folder, http)
    expected = read(folder / 'expectation.json')
    need(expected.get('urls') == http['urls'] and expected.get('titles') == http['titles']
         and expected.get('theme') == 'dark' and expected.get('language') == 'en'
         and expected.get('bookmarkTitle') == http['titles']['a'] and expected.get('bookmarkUrl') == http['urls']['a']
         and expected.get('activePage') == 'b' and expected.get('uid') == before['uid']
         and expected.get('processBefore') == proof['processBefore'], 'The pre-update workspace expectation differs')
    for name in CAPTURES:
        path = folder / (name + '.png')
        need(path.is_file() and not path.is_symlink() and 1000 < path.stat().st_size <= 32 * 1024 * 1024
             and path.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n', 'Actual upgrade capture missing: ' + name)
        read_tree(folder, name)
    old_windows = window_rows(read_tree(folder, 'old-windows'), http['titles'])
    need(old_windows == expected.get('windows') == overview_rows(read_tree(folder, 'new-windows'), http['titles']), 'Raw UI must preserve both window IDs and titles')
    for name in ('old-appearance', 'new-appearance'):
        appearance(read_tree(folder, name))
    for name in ('old-bookmarks', 'new-bookmarks'):
        bookmark(read_tree(folder, name), http['titles']['a'])
    for name, page in (('seed-a', 'a'), ('seed-b', 'b'), ('new-restored-home', 'b'), ('new-home', 'b'),
                       ('restored-a', 'a'), ('restored-b', 'b'), ('bookmark-opened', 'a')):
        address(read_tree(folder, name), http['urls'][page], require_focused=name not in ('seed-a', 'seed-b'))
    for name in ('old-welcome', 'old-welcome-choice'):
        tree = read_tree(folder, name)
        need(control(tree, 'welcome_screen') is not None and control(tree, 'welcome_continue') is not None,
             'Actual Home63 baseline welcome must be visible before data creation')
    need(selected(control(read_tree(folder, 'old-welcome-choice'), 'welcome_language_en')),
         'Baseline language must be explicitly selected before the update')
    restored = read_tree(folder, 'new-restored-home')
    need(upgrade_home_visible(restored), 'Completed welcome and avatar introduction must remain completed after the update')
    for name in ('new-restored-home', 'new-home', 'new-windows', 'restored-a', 'restored-b',
                 'new-appearance', 'new-bookmarks', 'bookmark-opened'):
        snapshot = read_tree(folder, name)
        need(not any(node.get('package') == PACKAGE and tag_name(node) in ('avatar_picker', 'welcome_screen')
                     for node in snapshot.iter('node')), 'Onboarding repeated in updated production UI: ' + name)
    verify_baseline_avatar_transition(folder, read)
    errors = (folder / 'runtime-errors.txt').read_text()
    need('FATAL EXCEPTION' not in errors and 'Process: ' + PACKAGE not in errors, 'Production upgrade runtime crash evidence found')
    return proof
