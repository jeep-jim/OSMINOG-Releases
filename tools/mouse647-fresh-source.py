#!/usr/bin/env python3
"""Verify the fresh coordinator checkout against the accepted source and graph."""
import json
from pathlib import Path
import runpy
import subprocess
import sys

TOOLS = Path(__file__).resolve().parent


def verify(checkout):
    source = runpy.run_path(str(TOOLS / 'mouse647-source.py'))
    pin = json.loads((TOOLS.parent / 'staging/mouse/6.0.47-arm64/pin.json').read_text())
    root = source['managed_root'](checkout)
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True, timeout=10).strip()
    if actual != pin['source']:
        raise ValueError('Fresh coordinator checkout is not the accepted source')
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=root, text=True, timeout=10)
    if dirty:
        raise ValueError('Fresh coordinator checkout contains tracked changes')
    for name in source['FILES']:
        if source['read_bytes'](root, name) != source['checked'](name):
            raise ValueError('Fresh coordinator differs from reviewed source graph: ' + name)
    return {'source': actual, 'reviewedFiles': len(source['FILES']), 'trackedChanges': False}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected the exact accepted source checkout')
    print(json.dumps(verify(sys.argv[1])))
