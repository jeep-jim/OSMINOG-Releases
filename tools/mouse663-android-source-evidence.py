#!/usr/bin/env python3
"""Read the additional Android63 source proofs from exact archived bytes.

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


def verify_owner_design(directory, read, receipt, glass):
    proof = exact_copy(directory, 'home62-owner-design.json', read, receipt, 'ownerDesignSha256')
    frames = exact_copy(directory, 'home62-owner-theme-frames.json', read, receipt, 'ownerThemeFramesSha256')
    spec = importlib.util.spec_from_file_location('home62_owner', Path(__file__).with_name('home62-owner-evidence.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    captured = []
    def read_file(name):
        need(type(name) is str and re.fullmatch(r'home62-owner-(grid-light|grid-dark|overflow-light)[.](png|xml)', name),
             'Only the exact original owner captures are permitted')
        path = directory / name; native = directory / 'screens/home54-evidence' / name
        limit = 16 * 1024**2 if name.endswith('.png') else 512 * 1024
        need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= limit
             and native.is_file() and not native.is_symlink() and 0 < native.stat().st_size <= limit,
             'Bounded original Home PNG/XML bytes are required')
        raw = path.read_bytes()
        need(raw == native.read_bytes(), 'Host/native Home capture bytes must match')
        captured.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        return raw
    review = module.verify_owner(proof, frames, read_file, glass.decode_compositor_png)
    need(review['passed'] is True and len(captured) == 6 and len(review['screenshots']) == 3
         and receipt.get('ownerDesignVerified') is True and receipt.get('ownerCaptures') == captured,
         'Every measured Home layout, state, current material frame and raw capture must remain bound to the source receipt')
    log = (directory / 'layout-instrumentation.txt').read_text()
    need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {
         'test01ReferenceGridAndBothThemes', 'test02WindowsRoomsFormsAndPrivateBoundary',
         'test03NarrowLargeTextAndKeyboard', 'testHomeAlignmentMaterialAndRoomSwipes'},
         'The retained layout methods and exact new Home62 design method must execute')


def verify_boundaries(directory, read, receipt, glass):
    proof = exact_copy(directory, 'home62-boundaries.json', read, receipt, 'pageBoundariesSha256')
    spec = importlib.util.spec_from_file_location('home62_boundaries', Path(__file__).with_name('home63-boundary-evidence.py'))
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


def verify_chrome(directory, read, receipt, glass):
    proof = exact_copy(directory, 'home62-chrome.json', read, receipt, 'chromeEvidenceSha256')
    spec = importlib.util.spec_from_file_location('home62_chrome', Path(__file__).with_name('home63-chrome-evidence.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    captured = []
    def read_image(name):
        path = directory / name; raw = path.read_bytes()
        need(path.is_file() and not path.is_symlink() and raw == (directory / 'screens/home54-evidence' / name).read_bytes(),
             'Component capture differs from its original native bytes')
        captured.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        return raw
    review = module.verify_chrome(proof, read_image, glass.decode_compositor_png)
    need(review['passed'] is True and len(review['screenshots']) == len(captured) == 46
         and receipt.get('chromeNativeVerified') is True and receipt.get('chromeScreenshots') == captured,
         'All actual62 component captures must remain bound to the source receipt')
    log = (directory / 'chrome-instrumentation.txt').read_text()
    need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {'test01_heldPressBareArtworkAndKeyboardFocus'},
         'The exact installed62 press/artwork/focus method must execute')


def verify_playback(directory, read, receipt, glass):
    for name in ('home62-media-playback.json', 'home62-shorts-viewport.json'):
        for prefix in ('', 'screens/home54-evidence/'):
            path = directory / (prefix + name)
            need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 512 * 1024,
                 'Bounded original media/vertical-video proof required: ' + name)
    media_proof = exact_copy(directory, 'home62-media-playback.json', read, receipt, 'mediaPlaybackEvidenceSha256')
    spec = importlib.util.spec_from_file_location('home62_media', Path(__file__).with_name('home62-media-evidence.py'))
    media = importlib.util.module_from_spec(spec); spec.loader.exec_module(media)
    media_names = {name + '.' + extension
                   for name in ('home62-media-player-other', 'home62-media-player-home', 'home62-media-player-paused',
                                'home62-media-player-resumed', 'home62-media-source-notification')
                   for extension in ('png', 'xml')}
    media_captures = []
    def read_media_capture(name):
        need(type(name) is str and name in media_names, 'Only the exact ten original player captures are allowed')
        path, native = directory / name, directory / 'screens/home54-evidence' / name
        limit = 16 * 1024**2 if name.endswith('.png') else 512 * 1024
        need(all(value.is_file() and not value.is_symlink() and 8 < value.stat().st_size <= limit for value in (path, native)),
             'Bounded original player PNG and hierarchy bytes are required')
        raw = path.read_bytes()
        need(raw == native.read_bytes(), 'Host/native player capture bytes differ')
        media_captures.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        return raw
    media_review = media.verify_media(media_proof, read_media_capture, glass.decode_compositor_png)
    need(media_review['passed'] is True and media_review['pageVisibilityPolicyVerified'] is True
         and media_review['transientFocusInterruptionVerified'] is True
         and media_review['longLockedPlaybackVerified'] is True
         and receipt.get('backgroundMediaFixtureVerified') is True
         and receipt.get('mediaVisibilityRetentionVerified') is True
         and receipt.get('mediaAudioFocusVerified') is True
         and receipt.get('mediaLongLockedPlaybackVerified') is True
         and type(receipt.get('mediaLockedPlaybackObservationMs')) is int
         and receipt['mediaLockedPlaybackObservationMs'] == media_review['lockedPlaybackObservationMs'] >= 360000,
         'Every actual background-media clock and control must pass the original reader')
    player_flags = {'mediaInAppPlayerVerified': 'inAppPlayerVerified', 'mediaSourceReturnVerified': 'sourceReturnVerified',
                    'mediaNotificationSourceReturnVerified': 'notificationSourceReturnVerified',
                    'mediaStaleSourceIntentRefused': 'staleSourceIntentRefused',
                    'mediaPlayerFooterClearanceVerified': 'playerFooterClearanceVerified',
                    'mediaInAppSeekVerified': 'inAppSeekVerified'}
    need(all(receipt.get(key) is True and media_review.get(review_key) is True for key, review_key in player_flags.items())
         and len(media_captures) == len({record['file'] for record in media_captures}) == 10
         and receipt.get('mediaPlayerCaptures') == media_review.get('playerCaptures') == media_captures,
         'Actual source-bound player controls, direct source returns, footer clearance and all ten original captures are required')

    shorts_proof = exact_copy(directory, 'home62-shorts-viewport.json', read, receipt, 'shortsViewportEvidenceSha256')
    spec = importlib.util.spec_from_file_location('home62_shorts', Path(__file__).with_name('home63-shorts-evidence.py'))
    shorts = importlib.util.module_from_spec(spec); spec.loader.exec_module(shorts)
    names = {'home62-shorts-viewport-' + theme + '-' + frame + '.png'
             for theme in ('light', 'dark') for frame in ('dvh', 'first', 'advanced', 'next')}
    captured = []
    def read_image(name):
        need(type(name) is str and name in names, 'Only the exact eight vertical-video captures are allowed')
        path, native = directory / name, directory / 'screens/home54-evidence' / name
        need(all(value.is_file() and not value.is_symlink() and 8 < value.stat().st_size <= 16 * 1024**2
                 for value in (path, native)), 'Bounded original vertical-video PNG bytes are required')
        raw = path.read_bytes()
        need(raw == native.read_bytes(), 'Host/native vertical-video capture bytes differ')
        captured.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        return raw
    shorts_review = shorts.verify_shorts(shorts_proof, read_image, glass.decode_compositor_png)
    need(shorts_review['passed'] is True and len(shorts_review['screenshots']) == len(captured) == 8
         and receipt.get('shortsViewportFixtureVerified') is True and receipt.get('shortsViewportScreenshots') == captured,
         'All eight advancing video captures must remain bound to the source receipt')
    for name, class_name, method in (
            ('media-playback-instrumentation.txt', 'HomeMediaPlaybackNativeTest', 'actualGeckoAudioSurvivesBackgroundTransitions'),
            ('shorts-viewport-instrumentation.txt', 'HomeShortsViewportNativeTest', 'dynamicFullHeightVideoAndNativeSnapControls')):
        log = (directory / name).read_text()
        need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', log)) == {'black.mouse.home.' + class_name}
             and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {method},
             'The exact installed media/vertical-video class and method must execute: ' + name)
    return {'backgroundMediaFixtureVerified': True, 'shortsViewportFixtureVerified': True,
            'mediaLongLockedPlaybackVerified': True,
            'mediaLockedPlaybackObservationMs': media_review['lockedPlaybackObservationMs'],
            **{key: True for key in player_flags}, 'mediaPlayerCaptures': media_captures}


def verify_prompt_presentation(directory):
    log = (directory / 'prompt-presentation-instrumentation.txt').read_text()
    need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {
        'backgroundPagesCannotPresentInteractivePromptsAndCompletionScopeSurvivesPause'}
         and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', log)) == {
             'black.mouse.home.HomePromptPresentationNativeTest'},
         'Actual foreground prompt admission and paused completion scope assertions must execute')


STAGES63 = frozenset(('welcome', 'avatars', 'chrome', 'glass-motion63', 'viewport63', 'previews63', 'pull-refresh63',
                     'shorts-viewport', 'tv-port', 'media-playback', 'prompt-presentation', 'glass', 'layout',
                     'page-boundaries', 'search', 'home', 'process-restart', 'credentials', 'web-files',
                     'icons', 'update-policy', 'flash-durability', 'flash-process-restart', 'flash', 'update-button'))
CURRENT63 = (
    ('viewport63', 'viewport63', 'HomeViewport63NativeTest', 'nativeFixedAndStickyEdgesFollowMeasuredChrome',
     'home63-viewport-proof.json', 'home63-viewport-evidence.py', 'verify_viewport', frozenset(
         'home63-viewport-' + orientation + '-' + kind + '-' + phase + '.' + ext
         for orientation in ('portrait', 'landscape') for kind in ('fixed', 'sticky')
         for phase in ('initial', 'scrolled') for ext in ('json', 'png'))),
    ('previews63', 'previews63', 'HomePreview63NativeTest', 'lastPagePreviewsSurviveAndFillBeforeSelection',
     'home63-window-previews.json', 'home63-preview-evidence.py', 'verify_previews', frozenset(
         'home63-preview-' + phase + '.' + ext
         for phase in ('loaded', 'home', 'restored', 'preloaded', 'selected', 'partition') for ext in ('png', 'xml'))
     | frozenset('home63-preview-cache-' + phase + '.png' for phase in ('original', 'restored'))),
    ('glass-motion63', 'glassMotion63', 'HomeGlassMotion63NativeTest', 'framePacedGlassTracksMotionAndStopsWhenHidden',
     'home63-glass-motion.json', 'home63-glass-motion-evidence.py', 'verify_motion', frozenset(
         'home63-motion-' + theme + '.' + ext for theme in ('light', 'dark') for ext in ('png', 'xml'))),
    ('pull-refresh63', 'pullRefresh63', 'HomePullRefresh63NativeTest', 'nativePullRefreshRespectsPageOwnership',
     'home63-pull-refresh.json', 'home63-pull-refresh-evidence.py', 'verify_pull_refresh', frozenset(
         'home63-pull-refresh-' + case + '.json'
         for case in ('top', 'short', 'midpage', 'inner-scroll', 'overscroll-none', 'prevent-default', 'horizontal'))
     | frozenset('home63-pull-refresh-' + case + '-indicator.' + ext
                 for case in ('top', 'short') for ext in ('png', 'xml'))
     | frozenset(('home63-pull-refresh-server.json',))),
)


def verify_stages63(receipt):
    rows = receipt.get('stageTimings')
    need(type(rows) is list and len(rows) == len(STAGES63) == 25
         and all(type(row) is dict and set(row) == {'stage', 'completed', 'elapsedSeconds'}
                 and type(row.get('stage')) is str and row['completed'] is True
                 and finite(row['elapsedSeconds']) and row['elapsedSeconds'] >= 0 for row in rows)
         and {row['stage'] for row in rows} == STAGES63,
         'All25 independent source63 stages must complete successfully exactly once')


def verify_current63(directory, read, receipt, glass):
    verify_stages63(receipt)
    verified = {}
    for stage, field, class_name, method, proof_name, reader_file, entrypoint, names in CURRENT63:
        path = directory / proof_name
        need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 2 * 1024**2,
             'Bounded original63 proof required: ' + proof_name)
        proof = exact_copy(directory, proof_name, read, receipt, field + 'EvidenceSha256')
        spec = importlib.util.spec_from_file_location('home63_' + field, Path(__file__).with_name(reader_file))
        reader = importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)
        captures, cached = [], {}
        def read_file(name):
            need(type(name) is str and name in names, 'Only exact current63 original captures are permitted')
            if name not in cached:
                path = directory / name; mirror = directory / 'screens/home54-evidence' / name
                limit = 16 * 1024**2 if name.endswith('.png') else 512 * 1024
                need(all(p.is_file() and not p.is_symlink() and 0 < p.stat().st_size <= limit
                         for p in (path, mirror)), 'Bounded original63 capture and native mirror required')
                data = path.read_bytes()
                need(data == mirror.read_bytes(), 'Host/native current63 capture bytes differ: ' + name)
                captures.append({'file': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
                cached[name] = data
            return cached[name]
        review = getattr(reader, entrypoint)(proof, read_file, glass.decode_compositor_png)
        observed = review.get('captures')
        need(review.get('passed') is True and type(observed) is list and len(observed) == len(names)
             and all(type(row) is dict and {'file', 'size', 'sha256'} <= set(row) for row in observed)
             and len({row['file'] for row in observed}) == len(names)
             and {row['file']: {key: row[key] for key in ('file', 'size', 'sha256')} for row in observed}
                 == {row['file']: row for row in captures}
             and {row['file'] for row in captures} == names,
             'Independent current63 reader must bind every original capture')
        need(type(receipt.get(field + 'Tests')) is int and receipt[field + 'Tests'] == 1
             and receipt.get(field + 'Verified') is True and receipt.get(field + 'Captures') == captures,
             'Current63 native receipt must bind the actual test and original capture bytes: ' + stage)
        log_path = directory / (stage + '-instrumentation.txt')
        need(log_path.is_file() and not log_path.is_symlink() and 0 < log_path.stat().st_size <= 8 * 1024**2,
             'Bounded complete current63 instrumentation log required')
        log = log_path.read_text()
        need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', log)) == {'black.mouse.home.' + class_name}
             and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {method}
             and re.findall(r'(?m)^OK \((\d+) tests?\)\s*$', log) == ['1']
             and not re.search(r'FAILURES!!!|INSTRUMENTATION_FAILED|Process crashed|INSTRUMENTATION_ABORTED', log),
             'Exact installed current63 class and method must execute successfully: ' + stage)
        verified[field + 'Verified'] = True
    return verified


def verify_native(directory, read, receipt, glass, layout):
    current = verify_current63(directory, read, receipt, glass)
    playback = verify_playback(directory, read, receipt, glass)
    verify_prompt_presentation(directory)
    verify_chrome(directory, read, receipt, glass)
    verify_mode_clear(read(directory / 'home62-glass.json'))
    verify_avatar_boundary(directory, read)
    verify_owner_design(directory, read, receipt, glass)
    verify_boundaries(directory, read, receipt, glass)
    verify_tv_contrast(directory, read, receipt, glass)
    verify_search(directory, read, receipt, glass)
    return {**current, 'ownerDesignVerified': True, 'chromeNativeVerified': True, 'pageSafeAreasVerified': True,
            'backgroundMediaFixtureVerified': True, 'shortsViewportFixtureVerified': True,
            'mediaVisibilityRetentionVerified': True, 'mediaAudioFocusVerified': True,
            'mediaLongLockedPlaybackVerified': True,
            'mediaLockedPlaybackObservationMs': playback['mediaLockedPlaybackObservationMs'],
            'promptPresentationVerified': True,
            'passwordModeClearVerified': True, 'pendingAvatarChoicePreserved': True, 'tvThemeContrastVerified': True,
            'searchProviderIconsVerified': True, 'searchSuggestionsFixtureVerified': True,
            'searchProviderCount': 12, 'searchSuggestionAdapterCount': 11,
            'searchUnavailableProviders': ['yahoo-jp'], 'searchLiveProviderAvailabilityVerified': False}
