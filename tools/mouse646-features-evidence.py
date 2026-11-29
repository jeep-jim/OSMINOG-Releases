#!/usr/bin/env python3
"""Retain the immutable acceptance lineage for current Mac 6.0.46."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("mouse646-reuse.py")))["execute"]('mouse637-features-evidence.py', globals())

#The new Settings sequence runs immediately after the retained sidebar proof.
#The final two frames remain the distinct restart-process restoration frames.
_settings_insert = CAPTURES.index('mouse-637-sidebar-restored-dark.png') + 1
CAPTURES[_settings_insert:_settings_insert] = [
    'mouse-637-settings-' + scene + '-' + theme + '.png'
    for theme in ('light', 'dark') for scene in ('overview', 'appearance', 'narrow')
]

#646 consumes a native outside press before it can become a DOM click.
# Keep every other frozen input predicate unchanged.
_original_input_event = input_event

def input_event(row, platform, pids):
    if row.get('action') != 'sidebar-dismiss':
        return _original_input_event(row, platform, pids)
    need(row.get('pid') in pids and row.get('source') == N['source'](platform)
         and row.get('selector') == '#dim-click' and row.get('consumedBySidebar') is True
         and isinstance(row.get('tabId'), str) and isinstance(row.get('webContentsId'), int)
         and finite(row.get('at')) and all(finite(row.get('point', {}).get(axis)) for axis in ('x', 'y')),
         '646 native settings dismissal owner/target absent')
    events = row.get('nativeEvents', [])
    need(isinstance(events, list) and 0 < len(events) <= 4
         and all(event.get('type') in ('mouseDown', 'mouseUp') and event.get('prevented') is True and finite(event.get('at')) for event in events)
         and any(event.get('type') == 'mouseDown' for event in events),
         '646 outside click lacks a consumed native before-mouse-event receipt')
