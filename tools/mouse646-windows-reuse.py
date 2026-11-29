#!/usr/bin/env python3
"""Windows646 preserves all645 gates and advances the actual published45 installer."""
from pathlib import Path
import runpy
BASE = runpy.run_path(str(Path(__file__).with_name('mouse646-reuse.py')))
PUBLISHED_SOURCE = BASE['PUBLISHED_SOURCE']
PUBLISHED_UPDATER = BASE['PUBLISHED_UPDATER']
PUBLISHED_PIN_SHA256 = BASE['PUBLISHED_PINS']['win32'][1]
PREDECESSOR_MODULES = BASE['PREDECESSOR_MODULES']
verify_frozen = BASE['verify_frozen']
prepare_scope = BASE['prepare_scope']
def previous(platform):
    if platform != 'win32':
        raise ValueError('Windows646 requires win32/x64')
    return BASE['previous'](platform)
def target(name):
    return BASE['target'](name, platform='win32')
def adapted_tree(name, *, current_native=False):
    return BASE['adapted_tree'](name, current_native=current_native, platform='win32')
def load(name, *, namespace=None, current_native=False):
    return BASE['load'](name, namespace=namespace, current_native=current_native, platform='win32')
def execute(name, scope):
    return BASE['execute'](name, scope, platform='win32')
