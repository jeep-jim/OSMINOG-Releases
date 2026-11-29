#!/usr/bin/env python3
"""Bind native zoom rulers after a witnessed Settings close, preserving raw pixel geometry."""
import re

ORIGINAL = (235, 40, 155)

def expected_rgb(row):
    name = row.get('filename') if isinstance(row, dict) else None
    match = re.fullmatch(r'mouse-633-zoom-(popover|settings)-(before|after)-guest-[01]\.png', name or '')
    if match is None:
        raise ValueError('Mouse646 zoom presentation lacks an exact bound guest frame')
    kind = match.group(1)
    expected = {'kind': kind, 'dimmed': False, 'expectedRGB': list(ORIGINAL)}
    if kind == 'settings':
        expected['settingsDismissedForRuler'] = True
    presentation = row.get('presentation')
    if (not isinstance(presentation, dict) or type(presentation.get('dimmed')) is not bool
            or type(presentation.get('expectedRGB')) is not list
            or any(type(channel) is not int for channel in presentation['expectedRGB'])
            or presentation != expected
            or (kind == 'settings' and presentation.get('settingsDismissedForRuler') is not True)):
        raise ValueError('Mouse646 zoom requires the exact restored native ruler presentation')
    return ORIGINAL
