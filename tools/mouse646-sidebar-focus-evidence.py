#!/usr/bin/env python3
"""Current glass material with all retained dim and trusted-click predicates."""
import runpy
from pathlib import Path
import re


def _rgba(value):
    found = re.fullmatch(r'rgba?\(\s*(\d+),\s*(\d+),\s*(\d+)(?:,\s*([01](?:\.\d+)?))?\s*\)', value or '')
    if found is None:
        raise ValueError('Settings computed color is missing')
    channels = tuple(int(part) for part in found.groups()[:3])
    alpha = float(found.group(4)) if found.group(4) is not None else 1.0
    if any(not 0 <= part <= 255 for part in channels) or not 0 <= alpha <= 1:
        raise ValueError('Settings computed color is outside its range')
    return channels, alpha


def _luminance(channels):
    scaled = [part / 255 for part in channels]
    linear = [part / 12.92 if part <= .04045 else ((part + .055) / 1.055) ** 2.4 for part in scaled]
    return sum(part * weight for part, weight in zip(linear, (.2126, .7152, .0722)))


def _mouse640_settings_surface(surface, toolbar, theme):
    need(theme in ('dark', 'light'), 'settings glass theme missing')
    blur = re.search(r'\bblur\((\d+(?:\.\d+)?)px\)', surface.get('backdropFilter', ''))
    need(blur is not None and 20 <= float(blur.group(1)) <= 40, 'settings glass blur is outside the current material contract')
    background, alpha = _rgba(surface.get('backgroundColor'))
    foreground, text_alpha = _rgba(surface.get('color'))
    _, border_alpha = _rgba(surface.get('borderColor'))
    need(.6 <= alpha < 1 and text_alpha == 1 and border_alpha > 0, 'settings glass, readable text or visible separating border absent')
    need(max(background) < 100 if theme == 'dark' else min(background) > 220, 'settings material does not match its dark/light theme')
    values = [_luminance(background), _luminance(foreground)]
    need((max(values) + .05) / (min(values) + .05) >= 4.5, 'settings text contrast is below 4.5:1')
    need(any(surface.get(key) != toolbar.get(key) for key in ('backgroundColor', 'backgroundImage')),
         'settings glass still uses the old toolbar surface')


N = runpy.run_path(str(Path(__file__).with_name('mouse646-native-evidence.py')))
need, rect, finite = (N[k] for k in ('need', 'rect', 'finite'))
ORIGINAL = [37, 143, 191]
DIMMED = [round(value * .86) for value in ORIGINAL]
SOURCE = 'Owned native and browser-owned panes, real OS capture and trusted native clicks'


def state(value, *, enabled, kind, theme, owners, start, author):
    shell, guest, native = (value.get(key, {}) for key in ('readback', 'guest', 'native'))
    need(shell.get('theme') == theme and shell.get('dimmed') is enabled and shell.get('settingsOpen') is (kind == 'settings')
         and shell.get('libraryOpen') is (kind == 'library'), '646 sidebar shell state differs')
    shell_mask = shell.get('mask', {})
    whole = shell.get('viewport', {})
    need(all(finite(whole.get(key)) and whole[key] > 0 for key in ('width', 'height')), 'whole shell viewport absent')
    if enabled:
        need(shell_mask.get('pointerEvents') == 'none' and shell_mask.get('backgroundColor') == 'rgba(0, 0, 0, 0.14)'
             and shell_mask.get('content') not in (None, 'none') and shell_mask.get('position') == 'fixed'
             and shell_mask.get('backdropFilter') == 'blur(6px)', 'settings whole-window blur absent')
        bounds = rect(shell_mask.get('bounds'))
        for key, expected in {'x': 0, 'y': 0, 'width': whole['width'], 'height': whole['height']}.items():
            N['near'](bounds[key], expected, 'settings backdrop must include top and tray ' + key, 1.1)
    else:
        need(shell_mask.get('content') == 'none', 'non-settings window keeps a stale backdrop')
    if kind:
        _mouse640_settings_surface(shell.get(kind, {}), shell.get('toolbar', {}), theme)
        if kind == 'library':
            for key in ('backgroundColor', 'backgroundImage', 'backdropFilter', 'borderColor'):
                need(shell[kind].get(key) == shell.get('settings', {}).get(key), 'library glass material differs')
    owned_start = shell.get('start', {})
    need(owned_start.get('id') == start and owned_start.get('internal') is True and owned_start.get('visible') is True, 'real browser-owned start absent')
    slot = rect(owned_start.get('slotBounds'))
    shell_point = {'x': slot['x'] + 72, 'y': slot['y'] + 198}
    need(slot['width'] > 120 and slot['height'] > 222 and shell.get('witness') == {'point': shell_point, 'color': 'rgb(37, 143, 191)'}, 'browser-owned witness changed')
    need(guest.get('buttonReceivesPoint') is True and guest.get('author') == author
         and guest.get('witness') == {'point': {'x': 72, 'y': 198}, 'color': 'rgb(37, 143, 191)'}, 'native backdrop changed author CSS or DOM target')
    need(isinstance(native, list) and len(native) == 2, 'live native pair absent')
    for row, owner in zip(native, owners):
        N['native'](row, owner)
        need(row.get('dim') == {'requested': enabled, 'applied': enabled, 'pending': False, 'error': ''}, 'native backdrop has not settled')
    viewport = guest.get('viewport', {})
    need(viewport.get('width') == native[0]['bounds']['width'] and viewport.get('height') == native[0]['bounds']['height'], 'native backdrop viewport differs')
    if enabled:
        mask = guest.get('mask', {})
        need(mask.get('count') == 1 and mask.get('ariaHidden') == 'true' and mask.get('inert') is True
             and mask.get('closedShadow') is True and mask.get('pointerEvents') == mask.get('backdropPointerEvents') == 'none'
             and mask.get('popoverOpen') is True, 'native backdrop is not one owned closed-shadow layer')
        bounds = rect(mask.get('bounds'))
        for key, expected in {'x': 0, 'y': 0, 'width': viewport['width'], 'height': viewport['height']}.items():
            N['near'](bounds[key], expected, 'native backdrop must cover exact viewport ' + key, 1.1)
    else:
        need(guest.get('mask') is None, 'native page retains a stale backdrop')
    clicks = guest.get('clicks', [])
    need(isinstance(clicks, list) and all(row.get('trusted') is True and finite(row.get('at')) for row in clicks), 'native click log is untrusted')
    chrome = shell.get('chromeWitnesses')
    expected_chrome = [{'id': 'mouse-646-top-witness', 'point': {'x': 60, 'y': 24}, 'color': 'rgb(37, 143, 191)'},
                       {'id': 'mouse-646-bottom-witness', 'point': {'x': 60, 'y': whole['height'] - 24}, 'color': 'rgb(37, 143, 191)'}]
    need(chrome == expected_chrome, 'top/tray owned physical witnesses moved or recolored')
    color = DIMMED if enabled else ORIGINAL
    return [
        {'name': 'owned native sidebar witness', 'tabId': owners[0]['id'], 'webContentsId': owners[0]['webContentsId'],
         'point': {'x': native[0]['bounds']['x'] + 72, 'y': native[0]['bounds']['y'] + 198}, 'expectedRGB': color},
        {'name': 'owned browser start witness', 'tabId': start, 'point': shell_point, 'expectedRGB': color},
        *[{'name': row['id'], 'point': row['point'], 'expectedRGB': color} for row in chrome],
    ]


def verify(value, owners, *, pid, platform, inputs, input_check, origin):
    need(value.get('schema') == 1 and value.get('ok') is True and value.get('opacity') == .14 and value.get('source') == SOURCE
         and value.get('csp') == "style-src 'self'", 'strict-CSP settings proof absent')
    owned_origin = value.get('origin')
    need(isinstance(owned_origin, str) and re.fullmatch(r'http://127\.0\.0\.1:\d+', owned_origin), 'sidebar fixture is not loopback')
    samples = value.get('samples', [])
    need([sample.get('theme') for sample in samples] == ['light', 'dark'], 'both sidebar themes required')
    first = samples[0].get('before', {}).get('identities', [])
    need(len(first) == 2 and first[0].get('index') == 5 and first[1].get('index') == 1, 'strict-CSP native identities missing')
    ownership = value.get('owners', {})
    need(ownership.get('primary') == first[0]['id'] and ownership.get('adjacent') == first[1]['id'] == owners[1]['id']
         and isinstance(ownership.get('start'), str) and ownership['start'] not in {row['id'] for row in owners + first}, 'native/start ownership differs')
    N['identity'](first[0], first[0], owned_origin); N['identity'](first[1], owners[1], origin)
    author = samples[0].get('before', {}).get('guest', {}).get('author')
    need(isinstance(author, dict) and author.get('filter') == 'contrast(1)' and author.get('before') == '"owned decoration"'
         and author.get('transform') in ('matrix(1, 0, 0, 1, 0, 0)', 'matrix3d(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)'), 'author CSS control missing')
    witnesses, click_count, previous = {}, 0, first
    for sample in samples:
        before = sample.get('before', {}).get('identities', [])
        after = sample.get('after', {}).get('identities', [])
        need(len(before) == len(after) == 2, 'before/after document identities absent')
        for old, new, final, source in zip(previous, before, after, (owned_origin, origin)):
            N['identity'](old, new, source); N['identity'](new, final, source)
        previous = after
        need(len(sample['before'].get('guest', {}).get('clicks', [])) == click_count, 'native click counter reset')
        for phase, kind, enabled in [('before', None, False), ('settings', 'settings', True), ('library', 'library', False), ('restored', None, False)]:
            block = sample['after' if phase == 'restored' else phase]
            name = 'mouse-637-sidebar-' + phase + '-' + sample['theme'] + '.png'
            need(sample.get('captures', {}).get(phase) == name, 'exact native capture missing')
            witnesses[name] = state(block, enabled=enabled, kind=kind, theme=sample['theme'], owners=before, start=ownership['start'], author=author)
            if not kind:
                continue
            event = block.get('openInput', {})
            need(event in inputs and event.get('selector') == ('#settings-button' if kind == 'settings' else '#history-button') and event.get('tabId') is None, 'sidebar open input target differs')
            input_check(event, platform, {pid})
            clicked = block.get('clickInput', {})
            need(clicked in inputs and clicked.get('selector') == '#dim-click' and clicked.get('tabId') == first[0]['id'], 'outside click belongs to another native target')
            input_check(clicked, platform, {pid})
            if kind == 'settings':
                need(clicked.get('action') == 'sidebar-dismiss' and clicked.get('webContentsId') == first[0]['webContentsId'] and clicked.get('consumedBySidebar') is True, 'settings outside click was not consumed')
                closed = block.get('outsideDismissed', {})
                state(closed, enabled=False, kind=None, theme=sample['theme'], owners=before, start=ownership['start'], author=author)
                need(block.get('clicks') == closed.get('guest', {}).get('clicks') == block.get('guest', {}).get('clicks')
                     and len(block['clicks']) == click_count, 'settings outside click activated the underlying page')
            else:
                click_count += 1
                need(block.get('clicks', [])[:-1] == block.get('guest', {}).get('clicks') and len(block['clicks']) == click_count
                     and block['clicks'][-1].get('trusted') is True, 'library native page click failed')
                closed = block.get('closeInput', {})
                need(closed in inputs and closed.get('selector') == '#library-close' and closed.get('tabId') is None, 'library close target differs')
                input_check(closed, platform, {pid})
        need(len(sample['after']['guest']['clicks']) == click_count, 'restoration changed native click count')
    need(click_count == 2, 'both consumed settings and normal library cases required')
    return {'witnesses': witnesses, 'summary': {'bothThemes': True, 'wholeWindowSettingsBlur': True, 'topAndTrayPhysicalWitnesses': True,
            'nativeOutsideDismissal': True, 'libraryUndimmed': True, 'authorStylesPreserved': True}}
