#!/usr/bin/env python3
"""Bind Mac47 rulers after closing the exact half-opacity theme overlay.

The actual guest ruler remains ORIGINAL; overlay metadata never supplies its
expected pixels. Phase dismissal, meter density and geometry stay mandatory.
"""
import re

ORIGINAL = (235, 40, 155)

def expected_rgb(row):
    name = row.get('filename') if isinstance(row, dict) else None
    match = re.fullmatch(r'mouse-633-zoom-(popover|settings)-(before|after)-guest-[01]\.png', name or '')
    if match is None:
        raise ValueError('Mouse647 zoom presentation lacks an exact bound guest frame')
    kind = match.group(1)
    presentation = row.get('presentation')
    expected = {'kind': kind, 'dimmed': False, 'expectedRGB': list(ORIGINAL)}
    if kind == 'settings':
        theme = presentation.get('theme') if isinstance(presentation, dict) else None
        if theme not in ('light', 'dark'):
            raise ValueError('Mouse647 zoom requires the recorded Settings theme')
        expected.update(settingsDismissedForRuler=True, overlay=True, opacity=.5, theme=theme)
    if (not isinstance(presentation, dict) or type(presentation.get('dimmed')) is not bool
            or type(presentation.get('expectedRGB')) is not list
            or any(type(channel) is not int for channel in presentation['expectedRGB'])
            or presentation != expected
            or (kind == 'settings' and (presentation.get('settingsDismissedForRuler') is not True
                                       or presentation.get('overlay') is not True))):
        raise ValueError('Mouse647 zoom requires the exact restored native ruler presentation')
    return ORIGINAL
