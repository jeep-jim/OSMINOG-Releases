"""Original-byte export/refusal fixtures; these do not claim native acceptance."""
import base64
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


def load(filename):
    spec = importlib.util.spec_from_file_location(filename.replace('-', '_'), Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


R = load('mouse665-windows-source-review.py')
P = load('mouse665-windows-publish.py')
PURPOSES = ('windows', 'windows-modern')
WORKSPACE_JSON = {
    'workspace65-b.json', 'workspace65-b-entry.json', 'workspace65-b-observed.json',
    'workspace65-b-exit.json', 'workspace65-b-termination.json',
    'workspace65-return-a.json', 'workspace65-return-a-entry.json', 'workspace65-return-a-observed.json',
    'workspace65-return-a-exit.json', 'workspace65-return-a-termination.json',
    'workspace65-restored-a.json', 'workspace65-restored-a-entry.json', 'workspace65-restored-a-observed.json',
    'workspace65-restored-a-exit.json', 'workspace65-restored-a-termination.json',
    'workspace65-a-vault-before.json', 'workspace65-b-closed-files.json',
    'workspace65-return-a-closed-files.json', 'workspace65-native-cancel-input.json',
    'workspace65-native-restore-input.json',
}
MENU_JSON = {'notebook/native-menu-capture65.json',
             'notebook/capture65-native-menu-button-input.json',
             'notebook/capture65-native-menu-shortcut-input.json',
             'notebook/capture65-native-menu-alt-ctrl-s-input.json',
             'notebook/capture65-native-menu-alt-repeat-ctrl-s-input.json',
             'notebook/capture65-native-menu-alt-only-input.json',
             'notebook/capture65-native-menu-ctrl-alt-no-s-input.json',
             'notebook/capture65-native-menu-disabled-ctrl-alt-s-input.json'}
SYSTEM_MENU_JSON = {'windows-system-menu-capture65.json'}
SYSTEM_MENU_MEMBERS = SYSTEM_MENU_JSON | {
    'capture65-windows-system-menu-' + trigger + '-' + image + '.png'
    for trigger in ('button', 'ctrl-alt-s', 'alt-ctrl-s', 'alt-repeat-ctrl-s')
    for image in ('closed', 'menu-first', 'menu-second', 'screen', 'frozen')}
EXTRA_JSON = {'mouse65-native/owner/owner-controlled-extra.json',
              'mouse65-native/upgrades/windows56/upgrade-controlled-extra.json'}


def fixture(root):
    pin = {'source': 'b' * 40, 'run': 81, 'attempt': 1, 'artifacts': {}}
    native = {
        'summary.json', 'authenticode.json', 'package-inspection.json', 'avatar/avatar-summary.json',
        'notebook/notebook-summary.json', 'notebook/capture-preservation65.json', 'documents/summary.json',
        'connections/summary.json', 'tools/tools-summary.json', 'tools/tools64-controls.json',
    }
    upgrades = {
        'upgrade-acceptance.json', 'mouse-637-update-button.json', 'mouse-637-update-button-native.json',
        'mouse-637-update-button-profile-write.json', 'mouse-637-update-button-profile-read.json',
        'mouse-637-upgrade.json', 'mouse-637-upgrade-write.json', 'mouse-637-upgrade-read.json',
    }
    def original(path):
        # Whitespace, CRLF, UTF-8 and 7.00 deliberately differ from canonical JSON.
        raw = ('{ "fixtureOnly" : true, "label" : ' + json.dumps(path.as_posix())
               + ', "text" : "Мышь", "number" : 7.00 }\r\n').encode('utf-8')
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        return R.digest(raw)
    for relative in ('prepared.json', 'public-services.json', 'macos-anchor/verified-macos.json'):
        original(root / relative)
    for purpose in PURPOSES:
        names = set(P.REQUIRED_PROOF_MEMBERS[purpose]) | {'mouse65-native/' + name for name in native}
        names |= {'mouse65-native/upgrades/windows56/' + name for name in upgrades} | EXTRA_JSON
        pin['artifacts'][purpose] = {'members': {
            name: original(root / 'proofs' / purpose / name) for name in names}}
    for purpose, names in (
        ('ui-contracts', ('windows-renderer.json', 'capture-preservation65/summary.json', 'start-page/start-ui.json')),
        ('public-readiness', ('mouse65-public-readiness.json',)),
    ):
        pin['artifacts'][purpose] = {'members': {
            name: original(root / 'proofs' / purpose / name) for name in names}}
    return pin


class SourceReadbackOriginals(unittest.TestCase):
    def test_frozen_publisher_and_exact_new_schema(self):
        self.assertEqual(R.READER_COMMIT, '44010e1b141cb13995d8aab24eac197b552ba495')
        self.assertEqual(P.WORKSPACE_JSON, WORKSPACE_JSON)
        self.assertEqual(P.NATIVE_MENU_JSON, MENU_JSON)
        self.assertEqual(P.SYSTEM_MENU_JSON, SYSTEM_MENU_JSON)
        self.assertEqual(P.SYSTEM_MENU_MEMBERS, SYSTEM_MENU_MEMBERS)
        self.assertEqual(len(P.WORKSPACE_MEMBERS), 28)
        self.assertEqual(len(P.NATIVE_MENU_MEMBERS), 28)
        self.assertEqual(len(P.SYSTEM_MENU_MEMBERS), 21)
        self.assertEqual(sum(name.endswith('.png') for name in P.WORKSPACE_MEMBERS), 7)
        self.assertEqual(sum(name.endswith('.png') for name in P.NATIVE_MENU_MEMBERS), 20)

    def test_every_workspace_layout_and_system_menu_member_is_required_in_both_native_roots(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); pin = fixture(root)
            members = {'mouse65-native/owner/' + name for name in P.WORKSPACE_MEMBERS}
            members |= {'mouse65-native/' + name for name in P.NATIVE_MENU_MEMBERS}
            members |= {'mouse65-native/owner/' + name for name in SYSTEM_MENU_MEMBERS}
            for purpose in PURPOSES:
                for name in sorted(members):
                    broken = copy.deepcopy(pin); del broken['artifacts'][purpose]['members'][name]
                    with self.subTest(purpose=purpose, name=name), self.assertRaisesRegex(ValueError, 'All original (workspace continuation|native menu capture|system menu capture) files'):
                        R.export_readbacks(P, root, broken)

    def test_all_twenty_plus_eight_plus_one_original_json_export_exact_bytes_and_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); pin = fixture(root)
            exported = R.export_readbacks(P, root, pin)
            self.assertEqual(exported['source'], P.binding(pin))
            wanted = {'mouse65-native/owner/' + name for name in WORKSPACE_JSON}
            wanted |= {'mouse65-native/' + name for name in MENU_JSON}
            wanted |= {'mouse65-native/owner/' + name for name in SYSTEM_MENU_JSON}
            self.assertEqual(len(wanted), 29)
            for purpose in PURPOSES:
                for name in sorted(wanted | EXTRA_JSON | {
                    'mouse65-native/summary.json', 'mouse65-native/owner/owner-write.json',
                    'mouse65-native/upgrades/windows56/mouse-637-upgrade-read.json',
                    'mouse65-native/upgrades/account56/account-upgrade-acceptance.json',
                }):
                    relative = 'proofs/' + purpose + '/' + name
                    raw = (root / relative).read_bytes(); row = exported['files'][relative]
                    with self.subTest(purpose=purpose, name=name):
                        self.assertEqual(row, {**pin['artifacts'][purpose]['members'][name],
                                              'encoding': 'base64', 'data': base64.b64encode(raw).decode('ascii')})
                        self.assertEqual(base64.b64decode(row['data'], validate=True), raw)
                        self.assertNotEqual(raw, R.canonical(json.loads(raw)))
            self.assertTrue(all(name.endswith('.json') for name in exported['files']))
            for relative in ('proofs/ui-contracts/capture-preservation65/summary.json',
                             'proofs/ui-contracts/start-page/start-ui.json'):
                self.assertIn(relative, exported['files'])

    def test_missing_or_changed_original_new_json_is_not_exported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); pin = fixture(root)
            wanted = {'mouse65-native/owner/' + name for name in WORKSPACE_JSON}
            wanted |= {'mouse65-native/' + name for name in MENU_JSON}
            wanted |= {'mouse65-native/owner/' + name for name in SYSTEM_MENU_JSON}
            for purpose in PURPOSES:
                for name in sorted(wanted):
                    path = root / 'proofs' / purpose / name; raw = path.read_bytes()
                    path.unlink()
                    with self.subTest(purpose=purpose, name=name, mutation='missing'), self.assertRaises((ValueError, FileNotFoundError)):
                        R.export_readbacks(P, root, pin)
                    path.write_bytes(raw + b' ')
                    with self.subTest(purpose=purpose, name=name, mutation='changed'), self.assertRaisesRegex(ValueError, 'Accepted raw JSON changed'):
                        R.export_readbacks(P, root, pin)
                    path.write_bytes(raw)


if __name__ == '__main__':
    unittest.main()
