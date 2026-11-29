#!/usr/bin/env python3
"""Retain the immutable acceptance lineage for current Mac 6.0.46."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("mouse646-reuse.py")))["execute"]('mouse637-library-actions-evidence.py', globals())
