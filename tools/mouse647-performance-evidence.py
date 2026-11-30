#!/usr/bin/env python3
"""Retain the immutable acceptance lineage for current Mac 6.0.47."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("mouse647-reuse.py")))["execute"]('mouse637-performance-evidence.py', globals())

# The shared owner reader calls this entry for both current platforms. Windows
# skipped43/44 releases, so its real public baseline is642; Mac retains644.
_mac645_verify = verify


def verify(read, *, owner):
    if owner.get('platform') == 'win32':
        return runpy.run_path(str(Path(__file__).with_name('mouse647-windows-performance-evidence.py')))[
            'verify'](read, owner=owner)
    return _mac645_verify(read, owner=owner)
