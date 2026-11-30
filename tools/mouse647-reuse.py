#!/usr/bin/env python3
"""Mac47 overlay and exact new vault capture over frozen46 acceptance.

The current owner report adds one named vault screen to all16 retained frames
and binds the requested Settings overlay to unchanged recorded native pages.
Full-display crop checks and the separate new47 settings/vault readers remain
mandatory. Other native and publication gates stay bound.
"""
import ast
import hashlib
import json
from pathlib import Path
import runpy

TOOLS = Path(__file__).resolve().parent
FROZEN = json.loads((TOOLS / 'mouse647-frozen.json').read_text())
BASE = runpy.run_path(str(TOOLS / 'mouse646-reuse.py'))
MODULES = {name: name.replace('mouse646-', 'mouse647-') for name in FROZEN}
PUBLISHED_SOURCE = 'ac28a51ccf8504d7788fe69679924fdd7ecd6869'
PUBLISHED_UPDATER = '91ab363f926774825caf8055b2d3d81bf0d51264'
PUBLISHED_PIN_SHA256 = '0af65044e0a8147bb83764b0c45db7619befca5003c4b27d2771fefe82e210aa'
RELEASE_NAME = 'Mouse Browser 6.0.47 — Порт, пароли и настройки'
PREDECESSOR_MODULES = set(BASE['PREDECESSOR_MODULES'])
RETAINED_PLATFORM_MODULES = BASE['RETAINED_PLATFORM_MODULES']
SETTINGS_SECTIONS = BASE['SETTINGS_SECTIONS']
SETTINGS_TOGGLES = BASE['SETTINGS_TOGGLES']
SETTINGS_PAGES = BASE['SETTINGS_PAGES']


def checked(name):
    if name not in FROZEN:
        raise ValueError('Unreviewed47 predecessor dependency: ' + name)
    raw = (TOOLS / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != FROZEN[name]:
        raise ValueError('Immutable46 predecessor dependency changed: ' + name)
    return raw


def legacy():
    checked('mouse646-reuse.py')
    checked('mouse646-frozen.json')
    return BASE


def verify_frozen():
    for name in FROZEN:
        checked(name)
    BASE['verify_frozen']()
    previous('darwin')


def previous(platform='darwin'):
    if platform != 'darwin':
        raise ValueError('Mouse47 authorizes only macOS arm64')
    raw = (TOOLS.parent / 'staging/mouse/6.0.46-arm64/pin.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != PUBLISHED_PIN_SHA256:
        raise ValueError('Immutable published46 Mac pin bytes changed')
    value = json.loads(raw)
    if (value.get('version'), value.get('source'), value.get('ready')) != ('6.0.46', PUBLISHED_SOURCE, True):
        raise ValueError('Immutable published46 platform identity changed')
    return {'version': '6.0.46', 'source': PUBLISHED_SOURCE,
            'updaterBlobSHA': PUBLISHED_UPDATER, 'packages': value['packages']}


def baselines(platform='darwin'):
    name = 'Mouse-Browser-6.0.46-mac-arm64.dmg'
    return {'darwin': {'name': name, 'tag': 'quadro-macos-v6.0.46-arm64',
                       **previous(platform)['packages'][name]}}


def target(name, platform='darwin'):
    if platform != 'darwin':
        raise ValueError('Mouse47 authorizes only Mac publication')
    old = name if name in FROZEN else BASE['target'](name)
    return MODULES.get(old, old)


def contracts():
    return runpy.run_path(str(TOOLS / 'mouse647-owner-contracts.py'))


def adapted_tree(name, *, current_native=False, platform='darwin'):
    if platform != 'darwin':
        raise ValueError('Mouse47 authorizes only Mac publication')
    tree = (ast.parse(checked(name), filename=str(TOOLS / name)) if name in FROZEN else
            BASE['adapted_tree'](name, current_native=current_native, platform=platform))
    source_steps = 0
    verification_names = 0
    release_names = 0
    owner_capture_bindings = {'count': 0, 'names': 0, 'pattern': 0}
    owner_settings_binding = 0
    class Identity(ast.NodeTransformer):
        def visit_Constant(self, node):
            nonlocal verification_names, release_names
            if not isinstance(node.value, str):
                return node
            if name == 'mouse632-release.py' and node.value == 'mouse-arm64-verification':
                verification_names += 1
                return ast.copy_location(ast.parse("f'mouse-arm64-verification-{ATTEMPT}'", mode='eval').body, node)
            if name == 'mouse633-owner-feedback-evidence.py' and node.value == r'mouse-633-[a-z0-9-]+\.png':
                owner_capture_bindings['pattern'] += 1
                return ast.copy_location(ast.Constant(value=r'(?:mouse-633-[a-z0-9-]+|mouse-647-password-vault)\.png'), node)
            value = node.value.replace('6.0.46', '6.0.47')
            if name == 'mouse632-release.py' and value == 'Mouse Browser 6.0.47 — стабильные страницы и просмотр документов':
                # Only the public release name changes; package, input and
                # publication predicates remain in their frozen lineage.
                release_names += 1
                value = RELEASE_NAME
            value = value.replace('mouse646-', 'mouse647-').replace('publish-mouse646', 'publish-mouse647').replace('MOUSE646_', 'MOUSE647_')
            for old, new in (
                ('MOUSE_646_REAL_645_TO_646_', 'MOUSE_647_REAL_646_TO_647_'),
                ('MOUSE_646_REAL_629_TO_646_', 'MOUSE_647_REAL_629_TO_647_'),
                ('real-645-to-646-', 'real-646-to-647-'),
                ('real-629-to-646-', 'real-629-to-647-'),
                ('real-published-predecessor-to-646-', 'real-published-predecessor-to-647-'),
            ):
                value = value.replace(old, new)
            if name in PREDECESSOR_MODULES:
                value = value.replace('6.0.45', '6.0.46').replace('legacy645-update', 'legacy646-update')
                value = value.replace(BASE['PUBLISHED_SOURCE'], PUBLISHED_SOURCE)
                value = value.replace('MOUSE_646_ACTUAL_645_UPDATER_', 'MOUSE_647_ACTUAL_646_UPDATER_')
                if value == '645':
                    value = '646'
            if name == 'mouse637-performance-evidence.py' and node.value == 'mouse645-task-evidence.py':
                # The old package really is46; use its unchanged46 reader.
                value = 'mouse646-task-evidence.py'
            if name == 'mouse637-current.py':
                value = value.replace('MOUSE_646_REAL_', 'MOUSE_647_REAL_').replace('_TO_646_PROFILE_PASS', '_TO_647_PROFILE_PASS')
            return ast.copy_location(ast.Constant(value=value), node) if value != node.value else node

        def visit_Assign(self, node):
            node = self.generic_visit(node)
            if (name == 'mouse633-owner-feedback-evidence.py' and
                    any(isinstance(item, ast.Name) and item.id == 'shell_names' for item in node.targets)):
                expected = ast.parse("{'mouse-633-settings-' + theme + '.png' for theme in ('light', 'dark')} | "
                                     "{'mouse-633-download-active.png', 'mouse-633-download-completed.png'}", mode='eval').body
                if ast.dump(node.value) != ast.dump(expected):
                    raise ValueError('Frozen owner shell capture inventory changed')
                node.value = ast.BinOp(left=node.value, op=ast.BitOr(),
                                      right=ast.Set(elts=[ast.Constant(value='mouse-647-password-vault.png')]))
                owner_capture_bindings['names'] += 1
            if (name == 'mouse637-upgrade-evidence.py' and
                    any(isinstance(item, ast.Name) and item.id == 'BASELINES' for item in node.targets)):
                node.value = ast.parse(repr(baselines()), mode='eval').body
            return node

        def visit_Call(self, node):
            nonlocal owner_settings_binding
            node = self.generic_visit(node)
            if (name == 'mouse633-owner-feedback-evidence.py' and isinstance(node.func, ast.Name)
                    and node.func.id == 'need' and len(node.args) == 2 and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == 'all current native captures are required'):
                expected = ast.parse("isinstance(rows, list) and len(rows) == 16 and "
                                     "len({row.get('filename') for row in rows}) == 16", mode='eval').body
                if ast.dump(node.args[0]) != ast.dump(expected):
                    raise ValueError('Frozen owner capture count changed')
                node.args[0] = ast.parse("isinstance(rows, list) and len(rows) == 17 and "
                                         "len({row.get('filename') for row in rows}) == 17", mode='eval').body
                owner_capture_bindings['count'] += 1
            if (name == 'mouse633-owner-feedback-evidence.py' and isinstance(node.func, ast.Name)
                    and node.func.id == 'need' and len(node.args) == 2 and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == 'Settings covers native pages'):
                expected = ast.parse("all(row['bounds']['x'] + row['bounds']['width'] <= panel['x'] + 2 "
                                     "for row in native)", mode='eval').body
                if ast.dump(node.args[0]) != ast.dump(expected):
                    raise ValueError('Frozen Settings width reservation changed')
                owner_settings_binding += 1
                return ast.copy_location(ast.parse("_mouse647_contracts()['settings_overlay'](facts, native, panel)", mode='eval').body, node)
            return node

        def visit_If(self, node):
            nonlocal source_steps
            node = self.generic_visit(node)
            if name == 'mouse632-release.py' and any(
                    isinstance(item, ast.Constant) and item.value == 'Pinned exact native source attempt has not passed all package gates'
                    for item in ast.walk(node)):
                # Source47 inserts Android/tools/RTC steps; cache-save is now
                # optional. Bind the actual required phases by stable names,
                # not the old46 numeric positions17–20.
                expected = ast.parse("len(passed) != 1 or not all(any(step['number'] == number and step['conclusion'] == 'success' for step in passed[0].get('steps', [])) for number in (17, 18, 19, 20))", mode='eval').body
                if ast.dump(node.test) != ast.dump(expected):
                    raise ValueError('Frozen source job predicate changed')
                source_steps += 1
                required = ('Prepare pinned Port runtime tools', 'Check removed Agent source boundary',
                            'Retained and new Mouse unit contracts', 'Verify owner-supplied mouse source and both app themes',
                            'Prepare pinned Chromium acceptance tools',
                            'Check shipped welcome, passwords, settings and actual RTC transport',
                            'Build native Mouse DMG and ZIP', 'Resolve owned CI runner network prompt',
                            'Verify installed app, screenshots, controls and saved profile',
                            'Bind release bytes to verified source')
                expression = ("len(passed) != 1 or (passed[0].get('head_sha'), passed[0].get('run_id'), passed[0].get('run_attempt')) != (HEAD, RUN, ATTEMPT) "
                              "or not set(" + repr(required) + ").issubset({step.get('name') for step in passed[0].get('steps', []) if step.get('status') == 'completed' and step.get('conclusion') == 'success'}) "
                              "or run.get('status') != 'completed' or run.get('conclusion') != 'success'")
                node.test = ast.parse(expression, mode='eval').body
            return node

    tree = Identity().visit(tree)
    if name == 'mouse632-release.py' and (source_steps, verification_names, release_names) != (1, 1, 1):
        raise ValueError('Exactly one source gate, attempt-bound artifact name and release name are required')
    if name == 'mouse633-owner-feedback-evidence.py' and owner_capture_bindings != {'count': 1, 'names': 1, 'pattern': 1}:
        raise ValueError('Exactly one added vault capture, full inventory and exact filename are required')
    if name == 'mouse633-owner-feedback-evidence.py' and owner_settings_binding != 1:
        raise ValueError('Exactly one Settings reservation must bind the requested Mac47 overlay')
    return ast.fix_missing_locations(tree)


def prepare_scope(scope):
    for version in ('641', '642', '643', '644', '645', '646', '647'):
        scope['_mouse' + version + '_contracts'] = contracts


def load(name, *, namespace=None, current_native=False, platform='darwin'):
    scope = namespace if namespace is not None else {}
    original = scope.get('__name__')
    scope['__file__'] = str(TOOLS / ('mouse647-native-evidence.py' if current_native else target(name, platform)))
    scope['__name__'] = 'retained647_' + name.replace('-', '_')
    prepare_scope(scope)
    if name == 'mouse632-release.py':
        scope['_mouse637_verify_mode_requests'] = lambda facts, output: runpy.run_path(str(TOOLS / 'mouse647-presets-evidence.py'))['verify_legacy_facts'](facts, output)
    if name == 'mouse633-owner-feedback-evidence.py':
        scope['_mouse637_zoom_color'] = runpy.run_path(str(TOOLS / 'mouse647-zoom-evidence.py'))['expected_rgb']
    try:
        exec(compile(adapted_tree(name, current_native=current_native, platform=platform), scope['__file__'], 'exec'), scope)
    finally:
        if original is not None:
            scope['__name__'] = original
    return scope


def execute(name, scope, *, platform='darwin'):
    prepare_scope(scope)
    exec(compile(adapted_tree(name, platform=platform), scope['__file__'], 'exec'), scope)
