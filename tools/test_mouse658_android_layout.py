"""Unit-only structural fixtures for independent native layout evidence readers."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET


SPEC = importlib.util.spec_from_file_location('home57_layout_reader', Path(__file__).with_name('mouse658-android-layout.py'))
L = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(L)
PACKAGE = 'black.mouse.home.debug'


def write_layout_fixture(directory):
    """Synthetic reader inputs, never an app test, artifact pin, or publishable result."""
    folder = directory / 'screens/home54-evidence'
    folder.mkdir(parents=True, exist_ok=True)

    def native_node(tag, bounds, **extra):
        l, t, r, b = bounds
        return ET.Element('node', {'package': PACKAGE, 'enabled': 'true', 'resource-id': tag,
                                  'bounds': f'[{l},{t}][{r},{b}]', **extra})

    def native_layout(width, height, narrow=False):
        header = [0, 40 if narrow else 50, width, 184 if narrow else 194]
        rooms = [0, header[3], width, header[3] + 96]
        grid = [10 if narrow else 20, rooms[3] + 20, width - (10 if narrow else 20), 1100 if narrow else 1600]
        address = [0, 1104 if narrow else 1610, width, 1248 if narrow else 1754]
        glasses = [10, address[1] + 24, 106, address[1] + 120]
        root = ET.Element('hierarchy')
        for tag, row in (('home_toolbar', header), ('home_rooms_strip', rooms), ('home_grid', grid),
                         ('home_address_bar', address), ('home_private_toggle', glasses),
                         ('home_address', [120, glasses[1], width - 20, glasses[3]])):
            root.append(native_node(tag, row))
        actions = []
        room_slots = []
        for n, tag in enumerate(L.HEADER):
            row = [n * width // 5, header[1], (n + 1) * width // 5, header[3]]
            root.append(native_node(tag, row)); actions.append({'tag': tag, 'bounds': row})
            room = [n * width // 5, rooms[1], (n + 1) * width // 5, rooms[3]]
            root.append(native_node(f'home_room_{n}', room)); room_slots.append(room)
        value = {'header': header, 'rooms': rooms, 'grid': grid, 'address': address, 'glasses': glasses,
                 'headerControls': actions, 'roomSlots': room_slots, 'screenWidth': width, 'screenHeight': height,
                 'density': 2.0, 'fixture': True, 'actualNativeUi': True,
                 'topRoomGridBottomSearchOrder': True, 'minimumTouchTargetsVerified': True}
        return root, value

    def save(name, root, width=800, height=1800):
        (folder / (name + '.xml')).write_bytes(ET.tostring(root))
        # Deliberately structural fake PNG header for reader tests only.
        (folder / (name + '.png')).write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00\x00\x00\x0dIHDR'
                                               + width.to_bytes(4, 'big') + height.to_bytes(4, 'big') + bytes(1100))

    def write(name, value):
        (folder / (name + '.json')).write_text(json.dumps(value))

    normal, reference = native_layout(800, 1800)
    slots = []
    for n in range(12):
        row = [20 + (n % 3) * 260, 310 + (n // 3) * 320, 260 + (n % 3) * 260, 610 + (n // 3) * 320]
        normal.append(native_node(f'home_grid_slot_{n}', row)); slots.append(row)
    normal.append(native_node('home_grid_add', slots[0]))
    reference.update(schema='mouse-home57-reference-layout/v1', gridColumns=3, gridRows=4, visibleGridSlots=12,
                     slots=slots, addWindowFirst=True, emptySlotsDoNotCreateWindows=True, lightAndDarkVerified=True, mouseIdVisibleMenuVerified=True)
    save('home57-reference-dark', normal); save('home57-reference-light', normal)
    write('home57-reference-layout', reference)
    preserved = ET.Element('hierarchy')
    preserved.append(native_node('form', [20, 500, 700, 700], **{'class': 'android.widget.EditText', 'text': 'kept-12345678-1234-1234-1234-123456789abc'}))
    save('home57-preserved-form', preserved)
    populated = copy.deepcopy(normal)
    populated.append(native_node('home_grid_window_real-fixture', slots[1]))
    save('home57-populated-grid', populated)
    kept = {'schema': 'mouse-home57-window-preservation/v1', 'fixture': True, 'actualNativeUi': True,
            'originalRoom': 'original-room', 'explicitSecondRoom': 'explicit-room', 'ordinaryWindows': 2}
    kept.update(dict.fromkeys(('addWindowCreatedOne', 'sameGeckoSession', 'unsentFormPreserved', 'homePreservedAllWindows',
                              'homeRevokedBrowserGrant', 'roomSwitchPreservedWindows', 'privateGridExcludedNormalPage', 'privateNotPersisted'), True))
    write('home57-window-preservation', kept)
    narrow, responsive = native_layout(720, 1280, True)
    last = [490, 800, 710, 1090]
    narrow.append(native_node('home_grid_slot_11', last))
    save('home57-narrow-large-text', narrow, 720, 1280)
    keyboard = ET.Element('hierarchy')
    focused = [0, 650, 720, 794]
    keyboard.append(native_node('home_address_bar', focused))
    keyboard.append(native_node('home_address', [120, 674, 700, 770], focused='true', text='mouse keyboard fixture'))
    save('home57-narrow-keyboard', keyboard, 720, 1280)
    responsive.update(schema='mouse-home57-responsive-layout/v1', screenWidthDp=360, fontScale=1.3,
                      lastGridSlotReachable=True, nativeImeVisible=True, searchAboveKeyboard=True,
                      lastGridSlotBounds=last, completeSlotHeightPx=290,
                      keyboardInsetPx=480, keyboardTopPx=800, focusedAddressBounds=focused)
    write('home57-responsive-layout', responsive)
    return folder


class LayoutReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.folder = write_layout_fixture(self.directory)

    def verify(self):
        return L.verify(self.directory, lambda path: json.loads(path.read_text()))

    def test_json_claims_require_the_matching_native_geometry_and_preservation(self):
        self.assertTrue(self.verify()['referenceLayoutVerified'])
        mutations = {
            'home57-reference-layout': [lambda v: v.update(visibleGridSlots=11), lambda v: v.update(mouseIdVisibleMenuVerified=False),
                                        lambda v: v['headerControls'].reverse(), lambda v: v.update(screenHeight=1900),
                                        lambda v: v['slots'][11].__setitem__(3, 1700)],
            'home57-window-preservation': [lambda v: v.update(sameGeckoSession=False), lambda v: v.update(privateNotPersisted=False),
                                          lambda v: v.update(explicitSecondRoom=v['originalRoom'])],
            'home57-responsive-layout': [lambda v: v.update(fontScale=1.0), lambda v: v.update(screenWidthDp=500),
                                        lambda v: v.update(keyboardInsetPx=479), lambda v: v.update(searchAboveKeyboard=False)],
        }
        for name, operations in mutations.items():
            path = self.folder / (name + '.json'); original = path.read_text()
            for operation in operations:
                value = json.loads(original); operation(value); path.write_text(json.dumps(value))
                with self.subTest(name=name), self.assertRaises(ValueError): self.verify()
            path.write_text(original)

    def test_actual_raw_ui_must_show_ordered_controls_last_slot_and_retained_form(self):
        mutations = {
            'home57-reference-dark.xml': lambda raw: raw.replace('home_grid_slot_11', 'missing_slot_11'),
            'home57-reference-light.xml': lambda raw: raw.replace('[0,50][160,194]', '[0,180][160,324]'),
            'home57-preserved-form.xml': lambda raw: raw.replace('kept-', 'lost-'),
            'home57-populated-grid.xml': lambda raw: raw.replace('home_grid_window_real-fixture', 'placeholder'),
            'home57-narrow-large-text.xml': lambda raw: raw.replace('[490,800][710,1090]', '[490,1200][710,1490]'),
            'home57-narrow-keyboard.xml': lambda raw: raw.replace('focused="true"', 'focused="false"'),
        }
        for name, operation in mutations.items():
            path = self.folder / name; original = path.read_text(); path.write_text(operation(original))
            with self.subTest(name=name), self.assertRaises(ValueError): self.verify()
            path.write_text(original)

    def test_missing_captures_or_foreign_app_nodes_do_not_count(self):
        path = self.folder / 'home57-reference-dark.xml'; original = path.read_text()
        path.write_text(original.replace(PACKAGE, 'unrelated.application'))
        with self.assertRaises(ValueError): self.verify()
        path.write_text(original)
        (self.folder / 'home57-narrow-keyboard.png').unlink()
        with self.assertRaises(ValueError): self.verify()


if __name__ == '__main__':
    unittest.main()
