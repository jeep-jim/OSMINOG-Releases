#!/usr/bin/env python3
"""Retain the immutable acceptance lineage for current Mac 6.0.47."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("mouse647-reuse.py")))["execute"]('mouse637-features-evidence.py', globals())

#The new Settings sequence runs immediately after the retained sidebar proof.
#The final two frames remain the distinct restart-process restoration frames.
_settings_insert = CAPTURES.index('mouse-637-sidebar-restored-dark.png') + 1
CAPTURES[_settings_insert:_settings_insert] = [
    'mouse-637-settings-' + scene + '-' + theme + '.png'
    for theme in ('light', 'dark') for scene in ('overview', 'appearance', 'narrow')
]

#47 elevates the existing shell, which receives the trusted outside press.
# The guest receives no native event. Every other input predicate is unchanged.
_original_input_event = input_event

def input_event(row, platform, pids):
    if row.get('action') != 'sidebar-dismiss':
        return _original_input_event(row, platform, pids)
    need(platform == 'darwin' and row.get('pid') in pids and row.get('source') == N['source'](platform)
         and row.get('selector') == '#dim-click' and row.get('consumedBySidebar') is True
         and isinstance(row.get('tabId'), str) and isinstance(row.get('webContentsId'), int)
         and finite(row.get('at')) and all(finite(row.get('point', {}).get(axis)) for axis in ('x', 'y')),
         '647 native settings dismissal owner/target absent')
    need(row.get('nativeEvents') == [], '647 elevated settings shell leaked native input to the guest')
    events = row.get('shellEvents')
    need(isinstance(events, list) and 0 < len(events) <= 4
         and all(event.get('trusted') is True and finite(event.get('at'))
                 and all(finite(event.get(axis)) for axis in ('x', 'y')) for event in events),
         '647 outside click lacks a trusted shell pointer receipt')


def overlay_input_binding(facts):
    """Bind shell client coordinates to the verified OS capture and CGEvent."""
    need(facts.get('version') == '6.0.47' and facts.get('platform') == 'darwin' and facts.get('arch') == 'arm64',
         '647 settings input belongs to another installed target')
    captures = {row.get('filename'): row for row in facts.get('captures', [])}
    report = facts.get('sidebarFocus', {})
    need(report.get('overlay') is True and report.get('opacity') == .5
         and [sample.get('theme') for sample in report.get('samples', [])] == ['light', 'dark'],
         '647 overlay input requires both native theme samples')
    for sample in report['samples']:
        event = sample.get('settings', {}).get('clickInput', {})
        input_event(event, 'darwin', {facts.get('pid')})
        capture = captures.get(sample.get('captures', {}).get('settings'), {})
        need(event in facts.get('nativeInputs', []) and capture.get('pid') == facts.get('pid'),
             '647 settings input or physical capture belongs to another process')
        origin = rect(capture.get('contentBounds'))
        need(any(abs(pointer['x'] - (event['point']['x'] - origin['x'])) <= 2
                 and abs(pointer['y'] - (event['point']['y'] - origin['y'])) <= 2 for pointer in event['shellEvents']),
             '647 shell pointer coordinates differ from the actual native press')


_retained_verify = verify


def verify(read, *, expected_platform=None, expected_arch=None):
    result = _retained_verify(read, expected_platform=expected_platform, expected_arch=expected_arch)
    _raw, facts = N['Evidence'](read).json(NAME)
    overlay_input_binding(facts)
    return result
