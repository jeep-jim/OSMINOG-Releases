#!/usr/bin/env python3
"""Independent readers for the actual Android57 layout and retained browser UI."""
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET


HEADER = ('home_menu', 'home_quick_flash', 'home_burrow', 'home_quick_port', 'home_quick_theme')
CAPTURES = {'home57-reference-dark', 'home57-reference-light', 'home57-preserved-form',
            'home57-populated-grid', 'home57-narrow-large-text', 'home57-narrow-keyboard'}
PROOFS = {'home57-reference-layout', 'home57-window-preservation', 'home57-responsive-layout'}
REQUIRED = ({f'screens/home54-evidence/{name}.{ext}' for name in CAPTURES for ext in ('png', 'xml')}
            | {f'screens/home54-evidence/{name}.json' for name in PROOFS})


def need(value, message):
    if not value:
        raise ValueError(message)


def rectangle(value):
    need(type(value) is list and len(value) == 4 and all(type(v) is int and v >= 0 for v in value),
         'Four nonnegative integer screen coordinates required')
    need(value[2] > value[0] and value[3] > value[1], 'A layout control must have nonempty visible bounds')
    return value


def contains(outer, inner):
    return outer[0] <= inner[0] < inner[2] <= outer[2] and outer[1] <= inner[1] < inner[3] <= outer[3]


def tree(path):
    need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 8 * 1024 * 1024,
         'Actual native hierarchy required')
    root = ET.parse(path).getroot()
    need(root.tag == 'hierarchy' and list(root.iter('node')), 'Native hierarchy must contain real nodes')
    return root


def control(root, tag, package):
    rows = [node for node in root.iter('node') if node.get('package') == package
            and node.get('resource-id') in (tag, package + ':id/' + tag) and node.get('enabled') == 'true']
    need(len(rows) == 1, 'One exact enabled native layout control required: ' + tag)
    match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', rows[0].get('bounds', ''))
    need(match is not None, 'Exact native layout bounds required: ' + tag)
    return rows[0], rectangle(list(map(int, match.groups())))


def capture(folder, name):
    path = folder / (name + '.png')
    need(path.is_file() and not path.is_symlink() and 1000 < path.stat().st_size <= 32 * 1024 * 1024,
         'Actual layout screenshot required: ' + name)
    header = path.read_bytes()[:24]
    need(header[:8] == b'\x89PNG\r\n\x1a\n' and header[12:16] == b'IHDR', 'PNG layout capture header differs')
    size = [int.from_bytes(header[16:20], 'big'), int.from_bytes(header[20:24], 'big')]
    need(all(0 < v <= 10000 for v in size), 'Native capture dimensions missing')
    return tree(folder / (name + '.xml')), size


def reference_snapshot(root, package):
    names = {'header': 'home_toolbar', 'rooms': 'home_rooms_strip', 'grid': 'home_grid',
             'address': 'home_address_bar', 'glasses': 'home_private_toggle'}
    result = {key: control(root, tag, package)[1] for key, tag in names.items()}
    header, rooms, grid, address = (result[key] for key in ('header', 'rooms', 'grid', 'address'))
    need(header[3] <= rooms[1] < rooms[3] <= grid[1] < grid[3] <= address[1],
         'Raw UI must place header, rooms, grid and search in the requested order')
    result['headerControls'] = [{'tag': tag, 'bounds': control(root, tag, package)[1]} for tag in HEADER]
    actions = [item['bounds'] for item in result['headerControls']]
    need(all(contains(header, item) for item in actions), 'All five actions must lie in the top header')
    need(all(a[2] <= b[0] + 1 for a, b in zip(actions, actions[1:])), 'Top header actions overlap or have the wrong order')
    result['roomSlots'] = [control(root, f'home_room_{n}', package)[1] for n in range(5)]
    need(all(contains(rooms, item) for item in result['roomSlots']), 'All five rooms must be visible in their strip')
    need(all(a[2] <= b[0] + 1 for a, b in zip(result['roomSlots'], result['roomSlots'][1:])), 'Room controls overlap')
    need(contains(address, result['glasses']), 'Incognito glasses must be inside the bottom search row')
    search = control(root, 'home_address', package)[1]
    need(contains(address, search) and search[0] >= result['glasses'][2], 'Editable search must sit to the right of the glasses')
    return result


def check_common(value, root, size, package):
    need(value.get('fixture') is True and value.get('actualNativeUi') is True
         and value.get('topRoomGridBottomSearchOrder') is True and value.get('minimumTouchTargetsVerified') is True,
         'Actual reference layout assertions required')
    density = value.get('density')
    need(type(density) in (int, float) and math.isfinite(density) and .5 <= density <= 8, 'Actual density required')
    observed = reference_snapshot(root, package)
    for name, actual in observed.items():
        need(value.get(name) == actual, 'Layout JSON must match independent native bounds: ' + name)
    need([value.get('screenWidth'), value.get('screenHeight')] == size, 'Actual layout viewport must match the PNG capture')
    viewport = [0, 0, *size]
    need(all(contains(viewport, observed[name]) for name in ('header', 'rooms', 'grid', 'address')), 'Layout must stay inside the actual viewport')
    actions = [row['bounds'] for row in observed['headerControls']]
    need(all(row[2] - row[0] >= 48 * density - 2 and row[3] - row[1] >= 48 * density - 2
             for row in actions + [observed['glasses']]), 'Actual header and private controls require 48dp touch targets')
    need(all(row[3] - row[1] >= 48 * density - 2 for row in observed['roomSlots']), 'Actual room controls require 48dp touch height')
    home = actions[2]; header = observed['header']
    need(abs((home[0] + home[2] - header[0] - header[2]) / 2) <= 2 * density, 'Home must occupy the center of the header')
    return observed


def verify(directory, read):
    folder = directory / 'screens/home54-evidence'
    images = {name: capture(folder, name) for name in CAPTURES}
    package = 'black.mouse.home.debug'
    value = read(folder / 'home57-reference-layout.json')
    need(value.get('schema') == 'mouse-home57-reference-layout/v1', 'Android57 reference-layout schema required')
    dark, size = images['home57-reference-dark']
    observed = check_common(value, dark, size, package)
    light, light_size = images['home57-reference-light']
    check_common(value, light, light_size, package)
    need(value.get('gridColumns') == 3 and value.get('gridRows') == 4 and value.get('visibleGridSlots') == 12,
         'The normal reference viewport must show twelve slots in three columns and four rows')
    slots = [control(dark, f'home_grid_slot_{n}', package)[1] for n in range(12)]
    need(value.get('slots') == slots and all(contains(observed['grid'], slot) and slot[3] - slot[1] > slot[2] - slot[0] for slot in slots),
         'All twelve portrait tiles must be visible inside the grid')
    for row in range(4):
        for column in range(3):
            slot = slots[row * 3 + column]
            need(abs(slot[1] - slots[row * 3][1]) <= 2 and abs(slot[0] - slots[column][0]) <= 2, 'Actual grid rows and columns must align')
            if column: need(slots[row * 3 + column - 1][2] <= slot[0], 'Actual grid columns overlap')
            if row: need(slots[(row - 1) * 3 + column][3] <= slot[1], 'Actual grid rows overlap')
    need(contains(slots[0], control(dark, 'home_grid_add', package)[1]), 'The add action must occupy the first tile')
    need(all(value.get(flag) is True for flag in ('addWindowFirst', 'emptySlotsDoNotCreateWindows', 'lightAndDarkVerified', 'mouseIdVisibleMenuVerified')),
         'Real theme, account-menu and empty-slot behavior must pass')
    kept = read(folder / 'home57-window-preservation.json')
    need(kept.get('schema') == 'mouse-home57-window-preservation/v1' and kept.get('fixture') is True and kept.get('actualNativeUi') is True,
         'Actual native window-preservation proof required')
    need(all(kept.get(flag) is True for flag in ('addWindowCreatedOne', 'sameGeckoSession', 'unsentFormPreserved', 'homePreservedAllWindows',
             'homeRevokedBrowserGrant', 'roomSwitchPreservedWindows', 'privateGridExcludedNormalPage', 'privateNotPersisted')),
         'Overview, room and private transitions must retain live ordinary windows without exposing them')
    need(all(isinstance(kept.get(name), str) and 0 < len(kept[name]) <= 128 for name in ('originalRoom', 'explicitSecondRoom'))
         and kept['originalRoom'] != kept['explicitSecondRoom'] and type(kept.get('ordinaryWindows')) is int and kept['ordinaryWindows'] >= 2,
         'Two distinct actual rooms and retained ordinary windows required')
    form, _ = images['home57-preserved-form']
    editors = [node for node in form.iter('node') if node.get('package') == package and node.get('class') == 'android.widget.EditText'
               and re.fullmatch(r'kept-[0-9a-f-]{36}', node.get('text', ''))]
    need(len(editors) == 1, 'The actual unsent Gecko form value must remain visible after the round trip')
    populated, _ = images['home57-populated-grid']
    need(any(node.get('package') == package and node.get('resource-id', '').split('/')[-1].startswith('home_grid_window_')
             for node in populated.iter('node')), 'An actual window tile must remain in the populated grid')
    responsive = read(folder / 'home57-responsive-layout.json')
    need(responsive.get('schema') == 'mouse-home57-responsive-layout/v1', 'Android57 responsive-layout schema required')
    narrow, narrow_size = images['home57-narrow-large-text']
    compact = check_common(responsive, narrow, narrow_size, package)
    need(type(responsive.get('screenWidthDp')) is int and 280 <= responsive['screenWidthDp'] <= 360
         and type(responsive.get('fontScale')) in (int, float) and math.isfinite(responsive['fontScale']) and 1.29 <= responsive['fontScale'] <= 1.31,
         'Actual narrow viewport and enlarged native text required')
    last = control(narrow, 'home_grid_slot_11', package)[1]
    need(responsive.get('lastGridSlotBounds') == last and type(responsive.get('completeSlotHeightPx')) is int
         and responsive['completeSlotHeightPx'] > 0 and last[3] - last[1] >= responsive['completeSlotHeightPx'] - 2
         and contains(compact['grid'], last), 'The complete last slot must actually be visible after native scrolling')
    keyboard, keyboard_size = images['home57-narrow-keyboard']
    focused = control(keyboard, 'home_address_bar', package)[1]
    need(responsive.get('focusedAddressBounds') == focused and all(responsive.get(flag) is True for flag in ('lastGridSlotReachable', 'nativeImeVisible', 'searchAboveKeyboard')),
         'Actual keyboard and reachable-grid proof required')
    need(all(type(responsive.get(name)) is int and responsive[name] > 0 for name in ('keyboardInsetPx', 'keyboardTopPx'))
         and responsive['keyboardTopPx'] + responsive['keyboardInsetPx'] == keyboard_size[1]
         and focused[3] <= responsive['keyboardTopPx'] + 1, 'The search row must sit above the real keyboard inset')
    editor, _ = control(keyboard, 'home_address', package)
    need(editor.get('focused') == 'true' and editor.get('text') == 'mouse keyboard fixture', 'Actual focused editor must preserve the entire entered query')
    return {'referenceLayoutVerified': True, 'liveWindowsPreserved': True, 'narrowAndImeVerified': True}
