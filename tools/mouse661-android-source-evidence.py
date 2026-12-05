#!/usr/bin/env python3
"""Read the additional Android61 source proofs from exact archived bytes.

This module never launches a browser or device. The publisher separately binds
the complete successful source workflow, job attempts and all ZIP/member bytes.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import zipfile


def need(value, message):
    if not value:
        raise ValueError(message)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def exact_copy(directory, name, read, receipt, digest_field):
    raw = directory / name
    proof = read(raw)
    native = directory / 'screens/home54-evidence' / name
    need(native.is_file() and not native.is_symlink() and raw.read_bytes() == native.read_bytes(),
         'Host and actual native proof bytes must match: ' + name)
    need(receipt.get(digest_field) == hashlib.sha256(raw.read_bytes()).hexdigest(),
         'The source-native receipt must bind the original proof bytes: ' + name)
    return proof


def verify_mode_clear(proof):
    value = proof.get('passwordModeClear')
    need(type(value) is dict and value.get('passed') is True, 'Actual populated-password mode transition required')
    before, after = value.get('beforeSwitch'), value.get('afterSwitch')
    need(type(before) is dict and all(before.get(key) is True for key in (
        'complete', 'layoutAvailable', 'inputMatches', 'masked', 'focused', 'signInMode'))
        and before.get('revealed') is False, 'The actual sign-in field must contain the masked fixture before switching')
    need(type(after) is dict and all(after.get(key) is True for key in (
        'ownershipVerified', 'complete', 'editorVisible', 'editorEnabled', 'editorIsPassword',
        'toggleVisible', 'toggleEnabled', 'showLabel', 'hiddenState'))
        and after.get('hideLabel', False) is False and after.get('visibleState', False) is False,
        'Registration must expose one owned hidden-password field and its correct native toggle')
    need(all(type(after.get(key)) is int and after[key] == 1 for key in (
        'focusedApplicationWindows', 'fieldCount', 'editorCount', 'toggleCount')),
        'One actual app window, field, editor and toggle are required')
    rendered = after.get('renderedField')
    need(type(rendered) is dict and all(rendered.get(key) is True for key in (
        'complete', 'layoutAvailable', 'registrationMode', 'inputEmpty', 'layoutEmpty', 'caretAtStart')),
        'The rendered registration editor must be empty with its caret at the start')


def verify_avatar_boundary(directory, read):
    proof = read(directory / 'screens/home54-evidence/avatar-pending-choice-boundary.json')
    flags = {'fixture', 'controllerDriven', 'privatePickerRemoved', 'pendingChoicePreserved',
             'sameProfileRestored', 'pickerReturned'}
    need(type(proof) is dict and set(proof) == flags | {'schema', 'physicalDeviceVerified'}
         and proof['schema'] == 'mouse-avatar-pending-choice-boundary/v1'
         and all(proof[key] is True for key in flags) and proof['physicalDeviceVerified'] is False,
         'Actual private transition must retain the pending avatar choice without exposing its picker')


def verify_owner_design(directory, read, receipt, layout):
    value = exact_copy(directory, 'home61-owner-design.json', read, receipt, 'ownerDesignSha256')
    need(value.get('schema') == 'mouse-home61-owner-design/v1' and value.get('fixture') is True
         and value.get('actualNativeUi') is True and value.get('originalFigmaNode') == '833:1153'
         and value.get('remoteCaption') == 'Пульт', 'The original owner design and actual native caption are required')
    flags = ('homeTitleAboveIcon', 'selectedRoomOnlyCaption', 'roomArrowRoundTrip',
             'allWindowsPreserved', 'bottomSettingsOpened', 'lightAndDarkCaptured')
    need(all(value.get(key) is True for key in flags), 'Every native owner-design assertion must pass')
    ids, overflow = value.get('gridWindowIds'), value.get('overflowWindowIds')
    need(type(ids) is list and len(ids) == 12 and type(overflow) is list and len(overflow) == 3
         and all(type(ident) is str and re.fullmatch('[a-f0-9-]{36}', ident) for ident in ids + overflow)
         and len(set(ids + overflow)) == 15 and value.get('selectedOverflowWindowId') == overflow[0],
         'Twelve grid windows and three distinct preserved overflow windows are required')
    rows = value.get('overflowRows')
    need(type(rows) is list and len(rows) == 3, 'Three observed native overflow rows required')
    rows = [layout.rectangle(row) for row in rows]
    need(all(row[2] - row[0] > 2 * (row[3] - row[1]) for row in rows)
         and all(first[3] <= second[1] for first, second in zip(rows, rows[1:])),
         'Compact actual overflow rows must stack without overlap')
    title, icon = value.get('homeTitleBounds'), value.get('homeIconBounds')
    need(all(type(box) is list and len(box) == 4 and all(finite(v) for v in box)
             and 0 <= box[0] < box[2] and 0 <= box[1] < box[3] for box in (title, icon))
         and title[3] <= icon[1] and abs((icon[2] - icon[0]) / (icon[3] - icon[1]) - 90 / 65) < .02,
         'Measured title must be above the original 90:65 Home asset')
    folder = directory / 'screens/home54-evidence'
    package = 'black.mouse.home.debug'
    for theme in ('light', 'dark'):
        tree, _ = layout.capture(folder, 'home61-owner-grid-' + theme)
        actual = {node.get('resource-id', '').split('/')[-1].removeprefix('home_grid_window_')
                  for node in tree.iter('node') if node.get('package') == package
                  and node.get('resource-id', '').split('/')[-1].startswith('home_grid_window_')}
        need(actual == set(ids), 'The raw native grid must show exactly the original twelve window IDs')
        need(not any(node.get('package') == package and node.get('resource-id', '').split('/')[-1] == 'home_grid_add'
                     for node in tree.iter('node')), 'The full grid cannot replace a retained window with Add')
    tree, _ = layout.capture(folder, 'home61-owner-overflow-light')
    actual = {node.get('resource-id', '').split('/')[-1].removeprefix('home_overflow_window_')
              for node in tree.iter('node') if node.get('package') == package
              and node.get('resource-id', '').split('/')[-1].startswith('home_overflow_window_')}
    need(actual == set(overflow), 'Raw overflow hierarchy must contain only the three windows beyond twelve')
    need([layout.control(tree, 'home_overflow_window_' + ident, package)[1] for ident in overflow] == rows,
         'Original overflow row bounds must equal their native hierarchy')
    log = (directory / 'layout-instrumentation.txt').read_text()
    need('test04OwnerFigmaLabelsArrowsAndTwelveWindowOverflow' in re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log),
         'The actual new owner-design instrumentation method must execute')
    need(receipt.get('ownerDesignVerified') is True, 'Source receipt must retain the owner-design gate')


def verify_boundaries(directory, read, receipt, glass):
    proof = exact_copy(directory, 'home61-boundaries.json', read, receipt, 'pageBoundariesSha256')
    spec = importlib.util.spec_from_file_location('home61_boundaries', Path(__file__).with_name('home61-boundary-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    review = module.verify_boundaries(proof)
    need(receipt.get('pageSafeAreasVerified') is True and type(receipt.get('pageBoundaryCases')) is int
         and receipt['pageBoundaryCases'] == review['caseCount'] == 12,
         'All twelve measured native page-boundary cases must be retained')
    records = receipt.get('pageBoundaryScreenshots')
    need(type(records) is list and len(records) == 12 and all(type(record) is dict for record in records)
         and {record.get('file') for record in records} == {row['name'] for row in review['screenshots']},
         'Every actual boundary screenshot must be uniquely bound to the receipt')
    for row in review['screenshots']:
        path = directory / row['name']
        raw = path.read_bytes()
        need(path.is_file() and not path.is_symlink() and 1000 < len(raw) <= 32 * 1024**2
             and raw == (directory / 'screens/home54-evidence' / row['name']).read_bytes(),
             'Native and host page-boundary captures differ')
        image = glass.decode_compositor_png(raw)
        need([image['width'], image['height']] == [row['width'], row['height']],
             'Actual PNG dimensions must equal the measured rotated root')
        record = next(record for record in records if record['file'] == row['name'])
        need(record == {'file': row['name'], 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
             'Original boundary screenshot bytes differ from the source receipt')
    log = (directory / 'boundaries-instrumentation.txt').read_text()
    need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {'nativeSafeAreasKeepPageControlsReachable'},
         'The exact installed safe-area and real tap instrumentation method must execute')


def verify_flash_layout(directory, unsigned_apk, read):
    value = read(directory / 'mouse61-flash-layout.json')
    need(value.get('schema') == 'mouse61-flash-layout/v1' and type(value.get('browser')) is str
         and 1 <= len(value['browser']) <= 256 and value.get('androidWebViewExecuted') is False
         and value.get('physicalPhoneVerified') is False, 'Actual Chromium renderer proof must state its exact scope')
    with zipfile.ZipFile(unsigned_apk) as apk:
        members = [entry for entry in apk.infolist() if entry.filename == 'assets/flash/mobile.css']
        need(len(members) == 1 and members[0].file_size <= 512 * 1024, 'One bounded packaged Flash stylesheet required')
        css = apk.read(members[0])
    need(value.get('mobileSHA256') == hashlib.sha256(css).hexdigest(),
         'Rendered Flash stylesheet must be byte-identical to the packaged unsigned source APK')
    baseline = value.get('baselineReproduced')
    need(type(baseline) is dict and baseline.get('passed') is False
         and all(type(baseline.get(key)) is int for key in ('width', 'height'))
         and finite(baseline.get('fontScale')) and type(baseline.get('theme')) is str
         and [baseline.get(key) for key in ('width', 'height', 'fontScale', 'theme')] == [320, 640, 1, 'light']
         and type(baseline.get('issues')) is list
         and any(type(issue) is str and issue.startswith('mode-overlaps-id:') for issue in baseline['issues'])
         and any(type(issue) is str and issue.startswith('transfer-word-split:') for issue in baseline['issues']),
         'The exact accepted60 stylesheet must reproduce both reported regressions')
    expected = {(theme, width, height, scale) for theme in ('light', 'dark')
                for width, height, scale in ((320,640,1), (360,640,1.5), (412,640,2), (360,360,2))}
    cases = value.get('cases')
    need(type(cases) is list and len(cases) == 8 and all(type(row) is dict for row in cases),
         'All eight actual renderer viewport/theme/font cases are required')
    seen = set()
    for row in cases:
        need(all(type(row.get(field)) is int for field in ('width', 'height', 'viewport'))
             and finite(row.get('fontScale')) and row.get('theme') in ('light', 'dark'),
             'Renderer viewport dimensions and scale must be actual finite numeric measurements')
        key = tuple(row.get(field) for field in ('theme', 'width', 'height', 'fontScale'))
        need(key in expected and key not in seen and type(row.get('viewport')) is int and row['viewport'] == key[1]
             and row.get('passed') is True and row.get('issues') == [], 'Renderer case incomplete, duplicated or failing')
        seen.add(key)
        history = row.get('rows')
        need(type(history) is list and len(history) == 3, 'Three real rendered history entries required')
        for entry in history:
            need(type(entry) is dict and all(finite(entry.get(field)) for field in ('entryWidth', 'rowWidth'))
                 and entry['rowWidth'] > 0 and entry['entryWidth'] >= entry['rowWidth'] * .75
                 and type(entry.get('wordLines')) is int and entry['wordLines'] == 1
                 and type(entry.get('actions')) is int and 1 <= entry['actions'] <= 3,
                 'Measured history text must retain its usable width and one-line first word')
        modes = row.get('modes')
        need(type(modes) is list and len(modes) == 2 and [item.get('mode') for item in modes] == ['send','receive'],
             'Both real send and receive modes must be measured')
        for mode in modes:
            need(all(finite(mode.get(field)) for field in ('inputTop','inputWidth','navBottom'))
                 and mode['inputWidth'] > 0 and mode.get('overlap') is False
                 and mode['navBottom'] <= mode['inputTop'] + .5,
                 'Actual mode navigation cannot cover the peer input')
    log_path = directory / 'mouse61-flash-layout.log'
    need(log_path.is_file() and not log_path.is_symlink() and 0 < log_path.stat().st_size <= 8 * 1024**2,
         'Bounded complete renderer test log required')
    log = log_path.read_text()
    need(re.findall(r'(?m)^# tests (\d+)\s*$', log) == ['9']
         and re.findall(r'(?m)^# pass (\d+)\s*$', log) == ['9']
         and re.findall(r'(?m)^# fail (\d+)\s*$', log) == ['0']
         and not re.search(r'(?m)^\s*not ok\b', log), 'Parent and eight renderer subtests must all pass')
    return {'flashLayoutVerified': True, 'cases': len(seen), 'packagedStylesheetSHA256': value['mobileSHA256']}


def verify_tv_contrast(directory, read, receipt, glass):
    proof = exact_copy(directory, 'home61-tv-contrast.json', read, receipt, 'tvThemeContrastSha256')
    spec = importlib.util.spec_from_file_location('home61_tv_contrast', Path(__file__).with_name('home61-tv-contrast-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    def read_image(name):
        path = directory / name
        need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 16 * 1024**2,
             'Bounded original phone-remote capture required')
        data = path.read_bytes()
        native = directory / 'screens/home54-evidence' / name
        need(native.is_file() and not native.is_symlink() and data == native.read_bytes(),
             'Host/native phone-remote screenshot pixels must be byte-identical')
        return data
    review = module.verify_contrast(proof, read_image, glass.decode_compositor_png)
    need(receipt.get('tvThemeContrastVerified') is True and receipt.get('tvThemeContrastScreenshots') == review['screenshots'],
         'Source receipt must bind every independently verified light/dark remote screenshot')


def verify_search(directory, read, receipt, glass):
    need(0 < (directory / 'home61-search.json').stat().st_size <= 512 * 1024,
         'Bounded actual native search evidence required')
    proof = exact_copy(directory, 'home61-search.json', read, receipt, 'searchEvidenceSha256')
    spec = importlib.util.spec_from_file_location('home61_search_evidence', Path(__file__).with_name('home61-search-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The original reader checks the measured provider/logo/IME geometry,
    # request ledger, native dispatch, suppression and three stale responses.
    # Its scope is the deterministic adapter fixture, not live availability.
    review = module.verify_search(proof)
    expected = {'searchTests': 1, 'searchProviderIconsVerified': True,
                'searchSuggestionsFixtureVerified': True, 'searchProviderCount': review['providerCount'],
                'searchSuggestionAdapterCount': review['adapterCount'], 'searchUnavailableProviders': ['yahoo-jp'],
                'searchLiveProviderAvailabilityVerified': False}
    need(all(receipt.get(key) == value and type(receipt.get(key)) is type(value) for key, value in expected.items()),
         'Exactly twelve logos, eleven adapter fixtures and one explicitly unavailable provider are required')
    records = []
    for row in review['screenshots']:
        name = row['name']
        path = directory / name
        native = directory / 'screens/home54-evidence' / name
        need(path.is_file() and not path.is_symlink() and 1000 < path.stat().st_size <= 32 * 1024**2
             and native.is_file() and not native.is_symlink(), 'Bounded original search screenshot required')
        raw = path.read_bytes()
        need(raw == native.read_bytes(), 'Host and native search captures must be byte-identical')
        image = glass.decode_compositor_png(raw)
        need([image['width'], image['height']] == [row['width'], row['height']],
             'Actual search PNG dimensions must equal the measured owned root')
        records.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
    need(receipt.get('searchScreenshots') == records,
         'Source receipt must bind both independently decoded light/dark search captures')
    log = (directory / 'search-instrumentation.txt').read_text()
    need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) ==
         {'originalLogosOwnedSuggestionsAndPrivacyBoundaries'},
         'The exact installed logo, adapter, geometry and privacy instrumentation method must execute')


def verify_native(directory, read, receipt, glass, layout):
    verify_mode_clear(read(directory / 'home61-glass.json'))
    verify_avatar_boundary(directory, read)
    verify_owner_design(directory, read, receipt, layout)
    verify_boundaries(directory, read, receipt, glass)
    verify_tv_contrast(directory, read, receipt, glass)
    verify_search(directory, read, receipt, glass)
    return {'ownerDesignVerified': True, 'pageSafeAreasVerified': True,
            'passwordModeClearVerified': True, 'pendingAvatarChoicePreserved': True, 'tvThemeContrastVerified': True,
            'searchProviderIconsVerified': True, 'searchSuggestionsFixtureVerified': True,
            'searchProviderCount': 12, 'searchSuggestionAdapterCount': 11,
            'searchUnavailableProviders': ['yahoo-jp'], 'searchLiveProviderAvailabilityVerified': False}
