#!/usr/bin/env python3
"""Windows645 over the retained645 readers, with the actual published642 baseline.

The Mac lineage remains unchanged. Only Windows publication identities and the
platform's previous-version identities are adapted; raw receipts are never edited.
"""
import ast
import hashlib
import json
from pathlib import Path
import runpy

TOOLS = Path(__file__).resolve().parent
BASE = runpy.run_path(str(TOOLS / 'mouse645-reuse.py'))
PUBLISHED_SOURCE = 'ac51d80d4190bce54d8cc5f7017359dcb8fa838c'
PUBLISHED_UPDATER = '91ab363f926774825caf8055b2d3d81bf0d51264'
PUBLISHED_PIN_SHA256 = 'a70c0c9473f78459f16d7a6b1267a0d06eab50f5ec0d7bcc88f98bc77aaba595'
MODULES = {
    'mouse645-reuse.py': 'mouse645-windows-reuse.py',
    'mouse645-current.py': 'mouse645-windows-current.py',
    'mouse645-upgrade-evidence.py': 'mouse645-windows-upgrade-evidence.py',
    'mouse645-update-button-evidence.py': 'mouse645-windows-update-button-evidence.py',
    'mouse645-performance-evidence.py': 'mouse645-windows-performance-evidence.py',
    'mouse645-public-channel.py': 'mouse645-windows-public-channel.py',
    'mouse642-windows-display-evidence.py': 'mouse645-windows-display-evidence.py',
    'mouse642-windows-release.py': 'mouse645-windows-release.py',
}
PREDECESSOR_MODULES = set(BASE['PREDECESSOR_MODULES'])


def verify_frozen():
    BASE['verify_frozen']()
    previous('win32')


def previous(platform):
    if platform != 'win32':
        raise ValueError('The Windows645 adapter only accepts win32/x64')
    raw = (TOOLS.parent / 'staging/mouse/6.0.42-windows-x64/pin.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != PUBLISHED_PIN_SHA256:
        raise ValueError('Immutable published642 Windows pin changed')
    value = json.loads(raw)
    if value.get('version') != '6.0.42' or value.get('source') != PUBLISHED_SOURCE or value.get('ready') is not True:
        raise ValueError('Immutable published642 Windows identity changed')
    return {'version': '6.0.42', 'source': PUBLISHED_SOURCE,
            'updaterBlobSHA': PUBLISHED_UPDATER, 'package': value['package']}


def target(name):
    old = BASE['target'](name)
    return MODULES.get(old, old)


def adapted_tree(name, *, current_native=False):
    tree = BASE['adapted_tree'](name, current_native=current_native)
    added_native_steps = set()
    display_predecessor_changes = 0
    class Windows(ast.NodeTransformer):
        def visit_BinOp(self, node):
            node = self.generic_visit(node)
            if (name == 'mouse632-windows-release.py' and isinstance(node.op, ast.Div)
                    and isinstance(node.left, ast.Name) and node.left.id == 'OUT'
                    and isinstance(node.right, ast.Constant) and node.right.value == 'mouse-windows-verify.py'):
                node.right = ast.copy_location(ast.Constant(value='tools/mouse-windows-verify.py'), node.right)
            return node

        def visit_Constant(self, node):
            nonlocal display_predecessor_changes
            if not isinstance(node.value, str):
                return node
            value = node.value
            for old, new in MODULES.items():
                value = value.replace(old, new)
            value = value.replace('mouse642-windows-release', 'mouse645-windows-release')
            value = value.replace('MOUSE_642_WINDOWS_REAL_629_TO_642_', 'MOUSE_645_WINDOWS_REAL_629_TO_645_')
            if name in PREDECESSOR_MODULES:
                value = value.replace('6.0.44', '6.0.42').replace('legacy644-update', 'legacy642-update')
                value = value.replace(BASE['PUBLISHED_SOURCE'], PUBLISHED_SOURCE)
                value = value.replace('MOUSE_645_REAL_644_TO_645_', 'MOUSE_645_REAL_642_TO_645_')
                value = value.replace('MOUSE_645_ACTUAL_644_UPDATER_', 'MOUSE_645_ACTUAL_642_UPDATER_')
                value = value.replace('real-644-to-645-', 'real-642-to-645-')
                if value == '644':
                    value = '642'
            if name == 'mouse637-performance-evidence.py':
                value = value.replace('mouse644-task-evidence.py', 'mouse642-task-evidence.py')
            if name == 'mouse637-windows-display-evidence.py' and value == '6.0.41':
                # The retained Windows642 reader compared its published641
                # predecessor. Windows645 actually runs published642 here.
                display_predecessor_changes += 1
                value = '6.0.42'
            return ast.copy_location(ast.Constant(value=value), node) if value != node.value else node

        def visit_Assign(self, node):
            node = self.generic_visit(node)
            names = [item.id for item in node.targets if isinstance(item, ast.Name)]
            if name == 'mouse637-upgrade-evidence.py' and 'BASELINES' in names:
                package = previous('win32')['package']
                node.value = ast.parse(repr({'win32': {**package, 'tag': 'mouse-windows-v6.0.42-x64'}}), mode='eval').body
            if name == 'mouse632-windows-release.py':
                for key, retained in (
                    ('required_steps', {'Run retained and Windows Mouse tests', 'Build Mouse Browser NSIS installer',
                         'Verify installed app, native UI, restart and profile preservation',
                         'Bind verified installer bytes to source and test evidence', 'Require both unit and installed acceptance'}),
                    ('modern_steps', {'Verify immutable installer and source evidence',
                         'Verify same installed app on modern Windows', 'Upload modern Windows verification evidence'})):
                    if key in names:
                        if ast.literal_eval(node.value) != retained or key in added_native_steps:
                            raise ValueError('Frozen Windows native source steps changed: ' + key)
                        added_native_steps.add(key)
                        node.value = ast.parse(repr(retained | {'Verify installed Windows645 account, profile and Flash UI'}),
                                               mode='eval').body
            return node
    tree = Windows().visit(tree)
    if name == 'mouse632-windows-release.py' and added_native_steps != {'required_steps', 'modern_steps'}:
        raise ValueError('Both Windows native jobs must bind their new645 step')
    if name == 'mouse637-windows-display-evidence.py' and display_predecessor_changes != 1:
        raise ValueError('Expected one retained Windows display predecessor identity')
    return ast.fix_missing_locations(tree)


def load(name, *, namespace=None, current_native=False):
    scope = namespace if namespace is not None else {}
    original = scope.get('__name__')
    scope['__file__'] = str(TOOLS / ('mouse645-native-evidence.py' if current_native else target(name)))
    scope['__name__'] = 'retained645_windows_' + name.replace('-', '_')
    BASE['prepare_scope'](scope)
    if name == 'mouse633-owner-feedback-evidence.py':
        scope['_mouse637_zoom_color'] = runpy.run_path(str(TOOLS / 'mouse645-zoom-evidence.py'))['expected_rgb']
    try:
        exec(compile(adapted_tree(name, current_native=current_native), scope['__file__'], 'exec'), scope)
    finally:
        if original is not None:
            scope['__name__'] = original
    return scope


def execute(name, scope):
    BASE['prepare_scope'](scope)
    exec(compile(adapted_tree(name), scope['__file__'], 'exec'), scope)
