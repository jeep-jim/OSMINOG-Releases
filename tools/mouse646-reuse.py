#!/usr/bin/env python3
"""Version646 over the byte-frozen645 lineage and actual published645 baselines."""
import ast
import hashlib
import json
from pathlib import Path
import runpy

TOOLS = Path(__file__).resolve().parent
FROZEN = json.loads((TOOLS / 'mouse646-frozen.json').read_text())
BASE = runpy.run_path(str(TOOLS / 'mouse645-reuse.py'))
WINDOWS_BASE = runpy.run_path(str(TOOLS / 'mouse645-windows-reuse.py'))
MODULES = {name: name.replace('mouse645-', 'mouse646-') for name in FROZEN}
PUBLISHED_SOURCE = '457566a0c8776f9f8d745d6321fc8add4004a5a5'
PUBLISHED_UPDATER = '91ab363f926774825caf8055b2d3d81bf0d51264'
PUBLISHED_PINS = {'darwin': ('6.0.45-arm64', '5281bc6776e66a700dcebea7db4a535826a552e46dc299d4bc81830bc5f71661'), 'win32': ('6.0.45-windows-x64', '6a1a038c2f209c04f090524455b1862810653bfbd42b147ef0387d663d70848f')}
PREDECESSOR_MODULES = set(BASE['PREDECESSOR_MODULES'])
RETAINED_PLATFORM_MODULES = BASE['RETAINED_PLATFORM_MODULES']
SETTINGS_SECTIONS = BASE['SETTINGS_SECTIONS']
SETTINGS_TOGGLES = BASE['SETTINGS_TOGGLES']
SETTINGS_PAGES = BASE['SETTINGS_PAGES']


def checked(name):
    if name not in FROZEN:
        raise ValueError('Unreviewed646 predecessor dependency: ' + name)
    raw = (TOOLS / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != FROZEN[name]:
        raise ValueError('Immutable645 predecessor dependency changed: ' + name)
    return raw


def legacy():
    checked('mouse645-reuse.py')
    checked('mouse645-frozen.json')
    return BASE


def verify_frozen():
    for name in FROZEN:
        checked(name)
    BASE['verify_frozen']()
    previous('darwin')
    previous('win32')


def previous(platform):
    if platform not in ('darwin', 'win32'):
        raise ValueError('Mouse646 authorizes only macOS arm64 and Windows x64')
    folder, digest = PUBLISHED_PINS[platform]
    raw = (TOOLS.parent / 'staging/mouse' / folder / 'pin.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Immutable published645 platform pin bytes changed')
    value = json.loads(raw)
    if value.get('version') != '6.0.45' or value.get('source') != PUBLISHED_SOURCE or value.get('ready') is not True:
        raise ValueError('Immutable published645 platform identity changed')
    return {'version': '6.0.45', 'source': PUBLISHED_SOURCE, 'updaterBlobSHA': PUBLISHED_UPDATER,
            **({'packages': value['packages']} if platform == 'darwin' else {'package': value['package']})}


def baselines(platform='darwin'):
    if platform == 'darwin':
        name = 'Mouse-Browser-6.0.45-mac-arm64.dmg'
        return {'darwin': {'name': name, 'tag': 'quadro-macos-v6.0.45-arm64', **previous(platform)['packages'][name]}}
    return {'win32': {**previous(platform)['package'], 'tag': 'mouse-windows-v6.0.45-x64'}}


def target(name, platform='darwin'):
    old = name if name in FROZEN else (WINDOWS_BASE if platform == 'win32' else BASE)['target'](name)
    return MODULES.get(old, old)


def contracts():
    return runpy.run_path(str(TOOLS / 'mouse646-owner-contracts.py'))


def adapted_tree(name, *, current_native=False, platform='darwin'):
    base = WINDOWS_BASE if platform == 'win32' else BASE
    tree = ast.parse(checked(name), filename=str(TOOLS / name)) if name in FROZEN else base['adapted_tree'](name, current_native=current_native)
    update_routes = 0
    zoom_phase_bindings = 0
    keychain_required_bindings = 0
    class Identity(ast.NodeTransformer):
        in_zoom = False
        in_mac_template = False
        def visit_FunctionDef(self, node):
            before, before_template = self.in_zoom, self.in_mac_template
            self.in_zoom = name == 'mouse633-owner-feedback-evidence.py' and node.name == 'zoom_contract'
            self.in_mac_template = (name == 'mouse637-release.py' and platform == 'darwin'
                                    and node.name == 'validate_template')
            node = self.generic_visit(node)
            self.in_zoom, self.in_mac_template = before, before_template
            return node
        def visit_Constant(self, node):
            if not isinstance(node.value, str):
                return node
            value = node.value.replace('6.0.45', '6.0.46')
            value = value.replace('mouse645-', 'mouse646-').replace('publish-mouse645', 'publish-mouse646').replace('MOUSE645_', 'MOUSE646_')
            for old, new in (
                ('MOUSE_645_REAL_644_TO_645_', 'MOUSE_646_REAL_645_TO_646_'),
                ('MOUSE_645_REAL_642_TO_645_', 'MOUSE_646_REAL_645_TO_646_'),
                ('MOUSE_645_REAL_629_TO_645_', 'MOUSE_646_REAL_629_TO_646_'),
                ('MOUSE_645_WINDOWS_REAL_629_TO_645_', 'MOUSE_646_WINDOWS_REAL_629_TO_646_'),
                ('real-644-to-645-', 'real-645-to-646-'),
                ('real-642-to-645-', 'real-645-to-646-'),
                ('real-629-to-645-', 'real-629-to-646-'),
                ('real-published-predecessor-to-645-', 'real-published-predecessor-to-646-'),
            ):
                value = value.replace(old, new)
            if name in PREDECESSOR_MODULES:
                value = value.replace('6.0.44', '6.0.45').replace('6.0.42', '6.0.45')
                value = value.replace('legacy644-update', 'legacy645-update').replace('legacy642-update', 'legacy645-update')
                value = value.replace(BASE['PUBLISHED_SOURCE'], PUBLISHED_SOURCE).replace(WINDOWS_BASE['PUBLISHED_SOURCE'], PUBLISHED_SOURCE)
                value = value.replace('MOUSE_645_ACTUAL_644_UPDATER_', 'MOUSE_646_ACTUAL_645_UPDATER_').replace('MOUSE_645_ACTUAL_642_UPDATER_', 'MOUSE_646_ACTUAL_645_UPDATER_')
                if value in ('644', '642'):
                    value = '645'
            if name == 'mouse637-performance-evidence.py' and node.value in ('mouse644-task-evidence.py', 'mouse642-task-evidence.py'):
                # Baseline reports are genuinely from45 and retain their45 reader.
                value = 'mouse645-task-evidence.py'
            if name == 'mouse637-current.py':
                value = value.replace('MOUSE_645_REAL_', 'MOUSE_646_REAL_').replace('_TO_645_PROFILE_PASS', '_TO_646_PROFILE_PASS')
            if name == 'mouse637-windows-display-evidence.py' and node.value == '6.0.42':
                value = '6.0.45'
            return ast.copy_location(ast.Constant(value=value), node) if value != node.value else node

        def visit_List(self, node):
            nonlocal update_routes
            node = self.generic_visit(node)
            if name == 'mouse637-update-button-evidence.py':
                original = ast.parse("['#version-button', '#update-download', '#update-install']", mode='eval').body
                if ast.dump(node) == ast.dump(original):
                    update_routes += 1
                    return ast.copy_location(ast.parse("['#settings-button', '#settings-sidebar-update', '#update-download', '#update-install']", mode='eval').body, node)
            return node

        def visit_Assign(self, node):
            nonlocal zoom_phase_bindings, keychain_required_bindings
            node = self.generic_visit(node)
            names = [item.id for item in node.targets if isinstance(item, ast.Name)]
            if self.in_mac_template and names == ['required']:
                # Keep the entire frozen inventory, then add the one raw Mac
                # CI-isolation receipt. No645 file or Windows inventory changes.
                if not (isinstance(node.value, ast.BinOp) and isinstance(node.value.op, ast.BitOr)
                        and isinstance(node.value.right, ast.Set)
                        and any(isinstance(item, ast.Constant)
                                and item.value == 'mouse-637-update-button-native.json'
                                for item in node.value.right.elts)):
                    raise ValueError('Frozen Mac update evidence inventory changed')
                keychain_required_bindings += 1
                node.value = ast.BinOp(left=node.value, op=ast.BitOr(),
                                      right=ast.Set(elts=[ast.Constant(value='mouse-637-keychain.json')]))
            if self.in_zoom and names == ['data']:
                original = ast.parse("value.get(phase, {})", mode='eval').body
                if ast.dump(node.value) != ast.dump(original):
                    raise ValueError('Frozen zoom phase assignment changed')
                zoom_phase_bindings += 1
                check = ast.parse("need(data.get('settingsDismissedForRuler') is (kind == 'settings'), 'Zoom ruler close/reopen phase is not explicitly bound')").body[0]
                return [node, ast.copy_location(check, node)]
            if name == 'mouse637-upgrade-evidence.py' and 'BASELINES' in names:
                node.value = ast.parse(repr(baselines(platform)), mode='eval').body
            return node

    tree = Identity().visit(tree)
    if name == 'mouse637-update-button-evidence.py' and update_routes != 1:
        raise ValueError('Published645 update route must bind exactly one frozen three-button predicate')
    if name == 'mouse633-owner-feedback-evidence.py' and zoom_phase_bindings != 1:
        raise ValueError('Exactly one frozen zoom phase must bind the restored ruler')
    if name == 'mouse637-release.py' and platform == 'darwin' and keychain_required_bindings != 1:
        raise ValueError('Exactly one Mac template inventory must require the raw keychain receipt')
    return ast.fix_missing_locations(tree)


def prepare_scope(scope):
    for version in ('641', '642', '643', '644', '645', '646'):
        scope['_mouse' + version + '_contracts'] = contracts


def load(name, *, namespace=None, current_native=False, platform='darwin'):
    scope = namespace if namespace is not None else {}
    original = scope.get('__name__')
    scope['__file__'] = str(TOOLS / ('mouse646-native-evidence.py' if current_native else target(name, platform)))
    scope['__name__'] = 'retained646_' + platform + '_' + name.replace('-', '_')
    prepare_scope(scope)
    if name == 'mouse632-release.py':
        scope['_mouse637_verify_mode_requests'] = lambda facts, output: runpy.run_path(str(TOOLS / 'mouse646-presets-evidence.py'))['verify_legacy_facts'](facts, output)
    if name == 'mouse633-owner-feedback-evidence.py':
        scope['_mouse637_zoom_color'] = runpy.run_path(str(TOOLS / 'mouse646-zoom-evidence.py'))['expected_rgb']
    try:
        exec(compile(adapted_tree(name, current_native=current_native, platform=platform), scope['__file__'], 'exec'), scope)
    finally:
        if original is not None:
            scope['__name__'] = original
    return scope


def execute(name, scope, *, platform='darwin'):
    prepare_scope(scope)
    exec(compile(adapted_tree(name, platform=platform), scope['__file__'], 'exec'), scope)
