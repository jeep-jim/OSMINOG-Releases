#!/usr/bin/env python3
"""Independent exact Android64 original interface capture reader."""
import hashlib
import re


def need(value, message):
    if not value:
        raise ValueError(message)


UI_CASES = frozenset({
    'home-primary-actions', 'horizontal-room-swipe', 'vertical-overflow-in-main-grid',
    'settings-one-root-and-back', 'direct-account-entry', 'site-theme-and-viewport',
    'page-controls-follow-real-scroll', 'page-menu-current-site-only',
    'existing-site-follows-global-light', 'private-visit-not-persisted',
    'last-private-close-isolates-next-session',
})
UI_SCREENSHOTS = frozenset('home64-' + name + '.png' for name in (
    'home-light', 'home-more-windows', 'settings', 'appearance-dark', 'home-dark',
    'page-dark', 'page-reading', 'page-menu', 'page-light',
))
UI_PAGE_SCREENSHOTS = frozenset('home64-page-' + name + '.png' for name in ('dark', 'reading', 'light'))


def verify_page_frames(frames, images):
    need(type(frames) is list and len(frames) == 3,
         'Exactly three original painted page observations are required')
    seen = set()
    for frame in frames:
        need(type(frame) is dict and set(frame) == {'file', 'viewBounds', 'samples', 'matched'}
             and frame.get('matched') is True, 'Closed successful painted page observation required')
        name = frame['file']
        need(type(name) is str and name in UI_PAGE_SCREENSHOTS and name not in seen,
             'Each exact dark, reading and light page frame is required once')
        seen.add(name)
        png = images[name]
        bounds = frame['viewBounds']
        need(type(bounds) is list and len(bounds) == 4 and all(type(value) is int for value in bounds),
             'Actual integer Gecko viewport bounds required')
        left, top, right, bottom = bounds
        need(0 <= left < right <= png['width'] and 0 <= top < bottom <= png['height'] and bottom - top > 24,
             'The actual Gecko viewport must lie inside the original PNG')
        coordinates = [(x, y) for y in (top + 6, bottom - 7)
                       for x in (left + (right - left) // 4, left + (right - left) * 3 // 4)]
        need(len(set(coordinates)) == 4, 'Four distinct deterministic page sample points required')
        samples = frame['samples']
        need(type(samples) is list and len(samples) == 4, 'Exactly four original page edge samples required')
        pixels = png.get('data')
        need(type(pixels) is bytes and len(pixels) == png['width'] * png['height'] * 4,
             'The original PNG must decode to complete RGBA display bytes')
        observed = []
        expected_colors = []
        for sample, (x, y) in zip(samples, coordinates):
            need(type(sample) is dict and set(sample) == {'x', 'y', 'actual', 'expected'}
                 and type(sample['x']) is int and type(sample['y']) is int
                 and (sample['x'], sample['y']) == (x, y),
                 'Page sample coordinates must equal the deterministic viewport points')
            need(all(type(sample[key]) is str and re.fullmatch(r'#[a-f0-9]{6}', sample[key])
                     for key in ('actual', 'expected')), 'Exact opaque RGB page color observations required')
            offset = (y * png['width'] + x) * 4
            rgba = pixels[offset:offset + 4]
            need(rgba[3] == 255, 'The sampled original page pixels must be opaque display bytes')
            rgb = tuple(rgba[:3])
            need(sample['actual'] == '#' + rgba[:3].hex(),
                 'Reported page pixels differ from the original hash-bound PNG')
            expected = tuple(int(sample['expected'][at:at + 2], 16) for at in (1, 3, 5))
            need(all(abs(actual - wanted) <= 3 for actual, wanted in zip(rgb, expected)),
                 'The actual painted page edge differs from the native site color')
            observed.append(rgb)
            expected_colors.append(expected)
        need(expected_colors[0] == expected_colors[1] and expected_colors[2] == expected_colors[3],
             'Both samples on one page edge must use the same native site color')
        need(any(any(rgb) for rgb in observed), 'The owned site viewport cannot be a black compositor frame')
    need(seen == UI_PAGE_SCREENSHOTS, 'Every exact painted page frame is required')
    return frames


def verify_interface_evidence(proof, read_file, decode_png):
    need(type(proof) is dict and proof.get('schema') == 'mouse-home64-simplify-v1'
         and proof.get('fixture') is True and proof.get('passed') is True
         and proof.get('physicalPhoneVerified') is False,
         'Successful explicit Android64 fixture evidence required')
    cases = proof.get('cases')
    need(type(cases) is list and 0 < len(cases) <= 64, 'Bounded actual interface observations required')
    ids = []
    for case in cases:
        need(type(case) is dict and type(case.get('id')) is str
             and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', case['id']) and case.get('passed') is True,
             'Each actual interface case must have a successful unique identity')
        ids.append(case['id'])
    need(len(ids) == len(set(ids)), 'Duplicate interface case identity')
    need(set(ids) == UI_CASES, 'Every exact Android64 interface and private-state case is required')
    screenshots = proof.get('screenshots')
    need(type(screenshots) is list and 0 < len(screenshots) <= 32, 'Bounded original interface captures required')
    captured = {}
    page_images = {}
    for expected in screenshots:
        need(type(expected) is dict and set(expected) == {'file', 'size', 'sha256'}, 'Closed capture binding required')
        name = expected['file']
        need(type(name) is str and re.fullmatch(r'home64-[a-z0-9-]+\.png', name)
             and name not in captured, 'Only unique Android64 PNG capture names may be read')
        need(type(expected['size']) is int and 0 < expected['size'] <= 16 * 1024**2
             and type(expected['sha256']) is str and re.fullmatch(r'[a-f0-9]{64}', expected['sha256']),
             'Bounded exact capture byte identity required')
        raw = read_file(name)
        need(type(raw) is bytes and len(raw) == expected['size']
             and hashlib.sha256(raw).hexdigest() == expected['sha256'], 'Original interface capture bytes differ')
        png = decode_png(raw)
        need(type(png['width']) is int and type(png['height']) is int
             and 0 < png['width'] <= 8192 and 0 < png['height'] <= 8192, 'Original capture dimensions are invalid')
        captured[name] = {**expected, 'width': png['width'], 'height': png['height']}
        if name in UI_PAGE_SCREENSHOTS:
            page_images[name] = png
    need(set(captured) == UI_SCREENSHOTS, 'Every exact Android64 interface capture is required')
    frames = verify_page_frames(proof.get('pageFrames'), page_images)
    return {'passed': True, 'cases': ids, 'captures': captured, 'pageFrames': frames, 'physicalPhoneVerified': False}
