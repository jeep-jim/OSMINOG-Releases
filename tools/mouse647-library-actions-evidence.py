#!/usr/bin/env python3
"""Retain the immutable acceptance lineage for current Mac 6.0.47."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("mouse647-reuse.py")))["execute"]('mouse637-library-actions-evidence.py', globals())

#646 blurs only Settings. Preserve the frozen library owner, coordinates,
# native file/menu/drag predicates and tolerance; its live guest stays unshaded.
_frozen_guest_probe = guest_probe


def guest_probe(native):
    value = _frozen_guest_probe(native)
    value['expectedRGB'] = [37, 143, 191]
    return value
