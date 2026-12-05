#!/usr/bin/env python3
"""Independently validate measured installed Gecko glass, not summary pass flags."""
import hashlib
import binascii
import zlib
import math
import re
import struct
import urllib.parse
import xml.etree.ElementTree as ET

HTTPS_PAGE = 'https://www.google.com/robots.txt'
HTTPS_ICON = 'https://www.google.com/favicon.ico'
FAVICON_FILES = ('home61-favicon-network.ico', 'home61-favicon-bitmap.argb')


def need(value, message):
    if not value:
        raise ValueError(message)


def rectangle(value):
    need(type(value) is list and len(value) == 4 and all(type(n) is int for n in value), 'Integer glass bounds required')
    need(value[0] >= 0 and value[1] >= 0 and value[2] > value[0] and value[3] > value[1], 'Nonempty actual glass bounds required')
    return value


def _glass_need(value, message):
    need(value, message)



def compositor_number(value):
    return type(value) in (int, float) and math.isfinite(value)



def compositor_rectangle(value):
    _glass_need(type(value) is list and len(value) == 4 and all(type(n) is int for n in value)
                and value[0] >= 0 and value[1] >= 0 and value[2] > value[0] and value[3] > value[1],
                'Actual nonempty compositor rectangle required')
    return value



def validate_compositor_metadata(row):
    value = row.get('compositorProof')
    _glass_need(type(value) is dict and value.get('frameCommitted') is True
                and value.get('screenshot') == 'home61-page-' + row['theme'] + '.png',
                'A committed actual page compositor capture is required')
    page, address = compositor_rectangle(row['pageBounds']), compositor_rectangle(row['addressBounds'])
    width, height = page[2:]
    _glass_need(page[:2] == [0, 0] and 300 <= width <= 8192 and 600 <= height <= 8192,
                'The compositor page must own the entire bounded screenshot')
    _glass_need(type(value.get('referenceY')) is int and value['referenceY'] == height // 3,
                'The unchanged upper-page stripe reference is required')
    safe = value.get('browserInsets')
    keys = ('top', 'left', 'right', 'bottom', 'systemTop', 'systemLeft', 'systemRight', 'fade')
    _glass_need(type(safe) is dict and all(type(safe.get(key)) is int and safe[key] >= 0 for key in keys),
                'Measured native browser and system insets are required')
    _glass_need(0 < safe['top'] == safe['systemTop'] and safe['left'] == safe['systemLeft']
                and safe['right'] == safe['systemRight'] and 1 <= safe['fade'] <= 256
                and safe['bottom'] == height - address[1] + safe['fade'],
                'Document bounds must protect actual system areas and the whole address fade')
    document = compositor_rectangle(value.get('documentBounds'))
    expected_surface = [safe['left'], safe['top'], width - safe['right'], height - safe['bottom']]
    _glass_need(document == [safe['left'], safe['top'], width - safe['right'], address[1] - safe['fade']],
                'The visible document must end at the clear edge above the floating toolbar')
    expected_y = [height * 70 // 100, height * 82 // 100, document[3] - 8]
    _glass_need(all(document[1] <= y < document[3] for y in expected_y), 'Every sharp-page sample belongs to the visible document')
    bands = value.get('pageBands')
    _glass_need(type(bands) is list and len(bands) == 3 and [band.get('y') for band in bands] == expected_y,
                'Both lower-page bands and the last clear row must be measured')
    for band in bands:
        _glass_need(type(band.get('samples')) is int and band['samples'] == 10
                    and type(band.get('matched')) is int and 9 <= band['matched'] <= 10
                    and compositor_number(band.get('ratio')) and band['ratio'] == band['matched'] / 10,
                    'Exact bounded compositor page pixel counts required')
    bounds = compositor_rectangle(value.get('glassBounds'))
    _glass_need(address[0] <= bounds[0] < bounds[2] <= address[2]
                and address[1] <= bounds[1] < bounds[3] <= address[3]
                and page[0] <= address[0] < address[2] <= width
                and page[1] <= address[1] < address[3] <= height,
                'The sampled glass capsule must belong to the actual address controls and page')
    _glass_need(type(value.get('glassSampleY')) is int
                and value['glassSampleY'] == bounds[1] + (bounds[3] - bounds[1]) // 8,
                'Use the owned blank upper interior of the real capsule')
    points = value.get('glassSamples')
    expected_x = [width * 35 // 100, width * 65 // 100]
    _glass_need(type(points) is list and len(points) == 2 and [point.get('x') for point in points] == expected_x,
                'Both spatially distinct fixture colors must appear inside the real capsule')
    for point in points:
        _glass_need(type(point.get('argb')) is int and -(2**31) <= point['argb'] < 2**31
                    and bounds[0] + (bounds[2] - bounds[0]) // 5 <= point['x']
                    < bounds[2] - (bounds[2] - bounds[0]) // 5,
                    'The exact native ARGB sample must lie clear of capsule controls and edges')
    surface = value.get('surface')
    surface_width = expected_surface[2] - expected_surface[0]
    surface_height = expected_surface[3] - expected_surface[1]
    holder = [0, 0, surface_width, surface_height]
    _glass_need(type(surface) is dict and all(surface.get(key) == expected_surface for key in
                ('viewBounds', 'globalVisibleBounds')) and surface.get('rootBounds') == page
                and surface.get('holderFrame') == holder
                and 'clipBounds' in surface and surface['clipBounds'] in (None, holder),
                'Actual surface/holder must equal the clear document above the protected glass area')
    ime = value.get('ime')
    _glass_need(type(ime) is dict and ime.get('visible') is False and type(ime.get('bottom')) is int
                and ime['bottom'] == 0, 'No visible or retained IME inset may crop the accepted page')
    viewport = value.get('viewport')
    fields = ('innerWidth', 'innerHeight', 'clientWidth', 'clientHeight', 'bodyHeight',
              'scrollHeight', 'visualHeight', 'devicePixelRatio', 'scrollY')
    _glass_need(type(viewport) is dict and all(compositor_number(viewport.get(key)) for key in fields),
                'Observed live document and visual viewport numbers are required')
    ratio = viewport['devicePixelRatio']
    _glass_need(0 < ratio <= 8 and viewport['scrollY'] == 0 and viewport['bodyHeight'] > 0
                and viewport['scrollHeight'] >= viewport['innerHeight'] - 2,
                'Preserve the real short document at its original scroll position')
    tolerance = max(4, ratio)
    _glass_need(all(abs(viewport[key] * ratio - (document[2] - document[0])) <= tolerance for key in ('innerWidth', 'clientWidth'))
                and all(abs(viewport[key] * ratio - (document[3] - document[1])) <= tolerance for key in ('innerHeight', 'clientHeight', 'visualHeight')),
                'The live Gecko CSS viewport must match the measured clear document area')
    edge = value.get('edgeProof')
    _glass_need(type(edge) is dict and edge.get('passed') is True and edge.get('fixturePaletteVerified') is True
                and edge.get('fadePx') == safe['fade'] and edge.get('clearY') == document[3] - 8
                and edge.get('topY') == max(1, safe['top'] // 8)
                and edge.get('edgeY') == (height + address[3]) // 2
                and edge.get('sampleLeft') == width * 10 // 100 and edge.get('sampleRight') == width * 22 // 100,
                'Both protected edge sample rows and fixed fixture texture range must be explicit')
    _glass_need(all(compositor_number(edge.get(key)) for key in ('clearRoughness', 'edgeRoughness', 'topRoughness'))
                and edge['clearRoughness'] > 2
                and 0 <= edge['edgeRoughness'] < edge['clearRoughness'] * .55
                and 0 <= edge['topRoughness'] < edge['clearRoughness'] * .55
                and type(edge.get('edgeFrames')) is int and edge['edgeFrames'] > 0
                and type(edge.get('maxSamplePixels')) is int and 0 < edge['maxSamplePixels'] <= 384 * (192 + 96),
                'Measured blur at both system edges must remain bounded and preserve the source texture')



def validate_system_bar_observation(value, previous_frames, expected_dark=True):
    expected = (expected_dark, expected_dark) if type(expected_dark) is bool else expected_dark
    _glass_need(type(expected) is tuple and len(expected) == 2 and all(type(flag) is bool for flag in expected),
                'Each actual system edge needs an explicit measured contrast expectation')
    _glass_need(type(value) is dict and value.get('statusDarkIcons') is expected[0]
                and value.get('navigationDarkIcons') is expected[1],
                'Actual system icon contrast must follow the observed website rather than the app theme')
    _glass_need(all(compositor_number(value.get(key)) and (.6 < value[key] <= 1 if dark else 0 <= value[key] < .16)
                    for key, dark in zip(('topLuminance', 'bottomLuminance'), expected)),
                'Both actual website edges must independently prove their expected underlay')
    _glass_need(type(value.get('framesBefore')) is int and value['framesBefore'] >= previous_frames
                and type(value.get('frames')) is int and value['frames'] > value['framesBefore'],
                'Each page theme requires a fresh bounded system-bar background observation')
    _glass_need(type(value.get('samples')) is int and type(value.get('maxSamplePixels')) is int
                and 0 < value['samples'] <= value['maxSamplePixels'] <= 64 * 8 * 2,
                'System-bar contrast must use only the bounded two-edge pixel sample')
    return value['frames']



def compositor_rgb(image, x, y):
    _glass_need(type(x) is int and type(y) is int and 0 <= x < image['width'] and 0 <= y < image['height'],
                'Compositor sample must lie inside its actual PNG')
    start = (y * image['width'] + x) * 4
    rgba = image['data'][start:start + 4]
    _glass_need(rgba[3] == 255, 'The final compositor screenshot must contain opaque actual display pixels')
    return tuple(rgba[:3])



def compositor_argb(rgb):
    unsigned = (255 << 24) | (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
    return unsigned - 2**32



def measure_compositor_page_bands(image, clear_y):
    """Reject the actual Source9 black lower901px without relying on any receipt flag."""
    width, height = image['width'], image['height']
    _glass_need(300 <= width <= 8192 and 600 <= height <= 8192, 'Actual bounded native page PNG required')
    xs = [width * (5 + 10 * index) // 100 for index in range(10)]
    reference_y = height // 3
    colors = [(255, 17, 17), (17, 17, 255)]
    references = [compositor_rgb(image, x, reference_y) for x in xs]
    def difference(a, b):
        return max(abs(a[index] - b[index]) for index in range(3))
    classes = [min(range(2), key=lambda index: difference(rgb, colors[index])) for rgb in references]
    _glass_need(set(classes) == {0, 1} and all(difference(rgb, colors[kind]) <= 16
                for rgb, kind in zip(references, classes)), 'The original sharp red/blue fixture reference is absent')
    bands = []
    for y in (height * 70 // 100, height * 82 // 100, clear_y):
        matched = sum(difference(compositor_rgb(image, x, y), ref) <= 16 for x, ref in zip(xs, references))
        _glass_need(matched >= 9, 'Actual page pixels stop before the last clear document row: y=' + str(y))
        bands.append({'y': y, 'samples': 10, 'matched': matched, 'ratio': matched / 10})
    return bands



def measure_compositor_capsule(image, bounds, sample_y):
    width = image['width']
    xs = [width * 35 // 100, width * 65 // 100]
    samples = [compositor_rgb(image, x, sample_y) for x in xs]
    red, blue = samples
    _glass_need(red[0] - red[2] >= 40 and red[0] - red[1] >= 30
                and blue[2] - blue[0] >= 40 and blue[2] - blue[1] >= 30,
                'The actual capsule must show both corresponding website colors, not a solid gray/purple fill')
    left = bounds[0] + (bounds[2] - bounds[0]) // 5
    right = bounds[2] - (bounds[2] - bounds[0]) // 5
    _glass_need(right - left >= 32, 'A bounded unobstructed capsule sample line is required')
    def roughness(y):
        points = [compositor_rgb(image, x, y) for x in range(left, right)]
        total = sum(abs(a[channel] - b[channel]) for a, b in zip(points, points[1:]) for channel in range(3))
        return total / ((len(points) - 1) * 3)
    original, displayed = roughness(image['height'] // 3), roughness(sample_y)
    _glass_need(original > 1 and displayed < original * .35,
                'Final compositor glass pixels must blur the actual sharp fixture, not merely tint it')
    return {'glassSamples': [{'x': x, 'argb': compositor_argb(rgb)} for x, rgb in zip(xs, samples)],
            'referenceAdjacentRgbMean': original, 'glassAdjacentRgbMean': displayed,
            'sampleLinePixels': right - left}



def verify_compositor_image(row, raw):
    validate_compositor_metadata(row)
    image = decode_compositor_png(raw)
    _glass_need([0, 0, image['width'], image['height']] == row['pageBounds'],
                'Compositor PNG dimensions differ from the actual full page')
    value = row['compositorProof']
    bands = measure_compositor_page_bands(image, value['documentBounds'][3] - 8)
    _glass_need(value['pageBands'] == bands, 'Reported page counts differ from the actual compositor PNG')
    capsule = measure_compositor_capsule(image, value['glassBounds'], value['glassSampleY'])
    _glass_need(value['glassSamples'] == capsule['glassSamples'], 'Reported capsule pixels differ from the actual compositor PNG')
    edge = measure_compositor_edges(image, value['edgeProof'])
    for key in ('clearRoughness', 'edgeRoughness', 'topRoughness'):
        _glass_need(abs(edge[key] - value['edgeProof'][key]) <= 1e-8,
                    'Reported edge roughness differs from the actual compositor PNG: ' + key)
    return {'pageBands': bands, 'edgePixels': edge, **capsule}



def decode_compositor_png(raw):
    """Decode bounded noninterlaced RGB8/RGBA8 PNGs, checking every CRC/filter."""
    _glass_need(isinstance(raw, bytes) and 8 < len(raw) <= 16 * 1024**2
         and raw[:8] == b'\x89PNG\r\n\x1a\n', 'bounded complete PNG required')
    at, header, compressed, ended = 8, None, [], False
    while at < len(raw):
        _glass_need(at + 12 <= len(raw), 'truncated PNG chunk')
        length = struct.unpack('>I', raw[at:at + 4])[0]
        end = at + length + 12
        _glass_need(end <= len(raw), 'truncated PNG payload')
        kind, chunk = raw[at + 4:at + 8], raw[at + 8:at + 8 + length]
        _glass_need(binascii.crc32(kind + chunk) & 0xffffffff == struct.unpack('>I', raw[at + 8 + length:end])[0],
             'PNG CRC differs')
        _glass_need(header is not None or kind == b'IHDR', 'PNG must start with IHDR')
        if kind == b'IHDR':
            _glass_need(header is None and length == 13, 'ambiguous PNG header')
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', chunk)
            channels = {2: 3, 6: 4}.get(color)
            _glass_need(channels and depth == 8 and compression == filtering == interlace == 0
                 and 1 <= width <= 8192 and 1 <= height <= 8192 and width * height * 4 <= 64 * 1024**2,
                 'unsupported PNG format')
            header = width, height, channels
        elif kind == b'IDAT':
            compressed.append(chunk)
        elif kind == b'IEND':
            _glass_need(length == 0 and end == len(raw), 'invalid PNG end')
            ended = True
            break
        else:
            _glass_need(kind != b'tRNS' and (kind == b'PLTE' or kind[0] & 32), 'unsupported PNG critical chunk')
        at = end
    _glass_need(ended and header and compressed, 'incomplete PNG')
    width, height, channels = header
    stride, expected = width * channels, (width * channels + 1) * height
    inflater = zlib.decompressobj()
    try:
        inflated = inflater.decompress(b''.join(compressed), expected + 1)
    except zlib.error as error:
        raise ValueError('Mouse glass compositor: invalid PNG deflate stream') from error
    _glass_need(len(inflated) == expected and inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail,
         'invalid PNG deflate length')
    rows = bytearray(stride * height)
    for y in range(height):
        start, row = y * (stride + 1), y * stride
        filter_type = inflated[start]
        _glass_need(filter_type <= 4, 'invalid PNG row filter')
        for x in range(stride):
            a = rows[row + x - channels] if x >= channels else 0
            b = rows[row + x - stride] if y else 0
            c = rows[row + x - stride - channels] if y and x >= channels else 0
            predictor = 0
            if filter_type == 1:
                predictor = a
            elif filter_type == 2:
                predictor = b
            elif filter_type == 3:
                predictor = (a + b) // 2
            elif filter_type == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                predictor = a if pa <= pb and pa <= pc else b if pb <= pc else c
            rows[row + x] = (inflated[start + 1 + x] + predictor) & 255
    if channels == 4:
        data = bytes(rows)
    else:
        rgba = bytearray(width * height * 4)
        for index in range(width * height):
            rgba[index * 4:index * 4 + 3] = rows[index * 3:index * 3 + 3]
            rgba[index * 4 + 3] = 255
        data = bytes(rgba)
    return {'width': width, 'height': height, 'channels': channels, 'data': data}


def contrast_luminance(rgb):
    def channel(value):
        value = value / 255
        return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
    return sum(weight * channel(value) for weight, value in zip((.2126, .7152, .0722), rgb))



def contrast_argb_rgb(value):
    _glass_need(type(value) is int and -(2**31) <= value < 2**31 and (value & 0xff000000) == 0xff000000,
                'Actual opaque signed ARGB system-bar samples required')
    return (value >> 16 & 255, value >> 8 & 255, value & 255)



def contrast_median(values):
    values = sorted(values)
    return (values[3] + values[4]) / 2



def contrast_dark_icons(luminance):
    _glass_need(compositor_number(luminance) and (0 <= luminance < .16 or .6 < luminance <= 1),
                'The actual page edge must clearly establish a dark or bright background')
    return luminance > .6



def contrast_bar_bounds(row):
    page = compositor_rectangle(row.get('pageBounds'))
    width, height = page[2:]
    _glass_need(page[:2] == [0, 0] and 300 <= width <= 8192 and 600 <= height <= 8192,
                'System-bar evidence must belong to the actual full bounded page')
    value = row.get('pageBackdrop')
    _glass_need(type(value) is dict, 'Actual final-page background samples required')
    status = compositor_rectangle(value.get('statusBounds'))
    navigation = compositor_rectangle(value.get('navigationBounds'))
    _glass_need(status[0] == navigation[0] == 0 and status[2] == navigation[2] == width
                and status[1] == 0 and 8 <= status[3] <= height // 4
                and navigation[3] == height and height * 3 // 4 <= navigation[1] <= height - 8,
                'Observed status and navigation strips must own the top and bottom window edges')
    return page, status, navigation



def validate_page_backdrop(row):
    page, status, navigation = contrast_bar_bounds(row)
    value = row['pageBackdrop']
    _glass_need(type(value.get('x')) is int and value['x'] == page[2] - 4,
                'Use the fixed unobstructed actual right-edge sample column')
    expected = []
    for samples_key, luminance_key, bounds in (('topSamples', 'topLuminance', status),
                                               ('bottomSamples', 'bottomLuminance', navigation)):
        samples = value.get(samples_key)
        ys = [bounds[1] + (bounds[3] - bounds[1]) * (2 * index + 1) // 16 for index in range(8)]
        _glass_need(type(samples) is list and len(samples) == 8
                    and all(type(sample) is dict and type(sample.get('y')) is int for sample in samples)
                    and [sample['y'] for sample in samples] == ys,
                    'Exactly eight canonical samples inside each actual system strip required')
        median = contrast_median([contrast_luminance(contrast_argb_rgb(sample.get('argb'))) for sample in samples])
        _glass_need(compositor_number(value.get(luminance_key))
                    and abs(value[luminance_key] - median) <= 1e-8,
                    'Declared page-edge luminance must match its actual ARGB samples')
        expected.append(contrast_dark_icons(median))
    return tuple(expected)



def measure_page_backdrop(row, image):
    validate_page_backdrop(row)
    _glass_need(row['pageBounds'] == [0, 0, image['width'], image['height']],
                'The page backdrop must be measured in its exact full compositor PNG')
    value = row['pageBackdrop']
    measured = {'statusBounds': value['statusBounds'], 'navigationBounds': value['navigationBounds'], 'x': value['x']}
    for samples_key, luminance_key in (('topSamples', 'topLuminance'), ('bottomSamples', 'bottomLuminance')):
        samples = [{'y': sample['y'], 'argb': compositor_argb(compositor_rgb(image, value['x'], sample['y']))}
                   for sample in value[samples_key]]
        _glass_need(samples == value[samples_key], 'Reported page-edge ARGB differs from the actual final PNG')
        measured[samples_key] = samples
        measured[luminance_key] = contrast_median([contrast_luminance(contrast_argb_rgb(sample['argb'])) for sample in samples])
    return measured



def verify_page_backdrop_image(row, raw):
    return measure_page_backdrop(row, decode_compositor_png(raw))



CONTRAST_GLYPHS = (
    ('status-clock', 'com.android.systemui:id/clock', 'statusBounds'),
    ('status-icons', 'com.android.systemui:id/system_icons', 'statusBounds'),
    ('navigation-back', 'com.android.launcher3:id/back', 'navigationBounds'),
    ('navigation-home', 'com.android.launcher3:id/home', 'navigationBounds'),
    ('navigation-recents', 'com.android.launcher3:id/recent_apps', 'navigationBounds'),
)


def validate_system_glyph_metadata(row):
    page, status, navigation = contrast_bar_bounds(row)
    value = row.get('systemBarPixels')
    stem = 'home61-contrast-' + row['theme'] + '-' + row['pageTone']
    _glass_need(type(value) is dict and value.get('statusBounds') == status and value.get('navigationBounds') == navigation
                and type(value.get('backgroundArgb')) is int
                and value['backgroundArgb'] == (-1 if row['pageTone'] == 'light' else -16777216)
                and value.get('hierarchy') == stem + '.xml',
                'Actual system-glyph measurements must use the owned page tone, strips and paired hierarchy')
    glyphs = value.get('glyphs')
    _glass_need(type(glyphs) is list and all(type(glyph) is dict for glyph in glyphs) and [glyph.get('role') for glyph in glyphs] == [item[0] for item in CONTRAST_GLYPHS],
                'All actual status and three-button navigation glyphs must be measured')
    for glyph, (role, resource, group) in zip(glyphs, CONTRAST_GLYPHS):
        _glass_need(glyph.get('resourceId') == resource, 'System glyph must have its actual native resource identity')
        bounds = compositor_rectangle(glyph.get('bounds')); strip = value[group]
        _glass_need(strip[0] <= bounds[0] < bounds[2] <= strip[2]
                    and strip[1] <= bounds[1] < bounds[3] <= strip[3],
                    'The actual glyph must lie inside its observed system strip')
        area = (bounds[2] - bounds[0]) * (bounds[3] - bounds[1])
        sampled, ink, background = (glyph.get(key) for key in ('sampledPixels', 'inkPixels', 'backgroundPixels'))
        _glass_need(all(type(n) is int for n in (sampled, ink, background)) and 16 <= area <= 1024 * 1024
                    and sampled == area and 16 <= ink <= sampled and background * 2 > sampled
                    and ink + background <= sampled,
                    'Every glyph requires visible contrasting ink and majority transparent page background')



def validate_controlled_contrast(proof):
    rows = proof.get('pageContrastProof')
    expected = [('light', 'dark'), ('light', 'light'), ('dark', 'dark'), ('dark', 'light')]
    _glass_need(type(rows) is list and all(type(row) is dict for row in rows) and [(row.get('theme'), row.get('pageTone')) for row in rows] == expected,
                'Both controlled page tones must be proven in both app themes, ending on white in dark Home theme')
    reference = urllib.parse.urlsplit(proof['themes'][0]['pageUrl'])
    previous = proof['httpsFaviconProof']['observations'][-1]['systemBars']['frames']
    for row in rows:
        stem = 'home61-contrast-' + row['theme'] + '-' + row['pageTone']
        _glass_need(row.get('frameCommitted') is True and row.get('screenshot') == stem + '.png'
                    and type(row.get('pageUrl')) is str, 'Each controlled page needs its own committed native PNG')
        url = urllib.parse.urlsplit(row['pageUrl'])
        _glass_need(url.scheme == reference.scheme == 'http' and url.hostname == reference.hostname == '127.0.0.1'
                    and url.port == reference.port and url.port is not None and 0 < url.port <= 65535
                    and url.path == '/contrast/' + row['pageTone'] and not url.query and not url.fragment
                    and url.username is None and url.password is None,
                    'Contrast pages must use the same actual owned loopback fixture')
        _glass_need(row.get('pageBounds') == proof['themes'][0]['pageBounds'],
                    'Controlled contrast cannot replace the full-page viewport with a cropped capture')
        expected_icons = validate_page_backdrop(row)
        _glass_need(expected_icons == (row['pageTone'] == 'light',) * 2,
                    'The final PNG page edges must establish the exact controlled black or white page')
        color = (255, 255, 255) if row['pageTone'] == 'light' else (0, 0, 0)
        _glass_need(all(max(abs(channel - target) for channel, target in zip(contrast_argb_rgb(sample['argb']), color)) <= 16
                        for key in ('topSamples', 'bottomSamples') for sample in row['pageBackdrop'][key]),
                    'The explicit controlled page must continue through every sampled system-edge pixel')
        previous = validate_system_bar_observation(row.get('systemBars'), previous, expected_dark=expected_icons)
        validate_system_glyph_metadata(row)
    return previous



def verify_controlled_contrast_image(row, raw, hierarchy):
    validate_system_glyph_metadata(row)
    image = decode_compositor_png(raw)
    backdrop = measure_page_backdrop(row, image)
    _glass_need(type(hierarchy) is bytes and 0 < len(hierarchy) <= 256 * 1024
                and b'<!DOCTYPE' not in hierarchy.upper() and b'<!ENTITY' not in hierarchy.upper(),
                'A bounded actual native hierarchy without external/entity declarations is required')
    xml = ET.fromstring(hierarchy)
    nodes = list(xml.iter('node'))
    _glass_need(xml.tag == 'hierarchy' and 0 < len(nodes) <= 4096, 'Actual bounded UiDevice system hierarchy required')
    background = contrast_argb_rgb(row['systemBarPixels']['backgroundArgb'])
    expected_dark = row['pageTone'] == 'light'
    counts, luminances = [], {}
    for glyph, (_, resource, _) in zip(row['systemBarPixels']['glyphs'], CONTRAST_GLYPHS):
        selected = [node for node in nodes if node.get('resource-id') == resource and node.get('visible-to-user') == 'true']
        _glass_need(len(selected) == 1 and selected[0].get('package') == resource.split(':', 1)[0],
                    'Each measured glyph must identify one actual native hierarchy node')
        text = selected[0].get('bounds', '')
        match = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', text)
        _glass_need(match is not None and list(map(int, match.groups())) == glyph['bounds'],
                    'Glyph pixel rectangle must exactly match its actual native hierarchy bounds')
        left, top, right, bottom = glyph['bounds']; ink = underlay = 0
        for y in range(top, bottom):
            for x in range(left, right):
                rgb = compositor_rgb(image, x, y)
                if rgb not in luminances:
                    luminances[rgb] = contrast_luminance(rgb)
                lum = luminances[rgb]
                ink += lum < .16 if expected_dark else lum > .6
                underlay += max(abs(rgb[index] - background[index]) for index in range(3)) <= 16
        measured = {'role': glyph['role'], 'resourceId': resource, 'bounds': glyph['bounds'],
                    'sampledPixels': (right - left) * (bottom - top), 'inkPixels': ink, 'backgroundPixels': underlay}
        _glass_need(all(measured[key] == glyph[key] for key in ('sampledPixels', 'inkPixels', 'backgroundPixels')),
                    'Reported system-glyph counts differ from the actual final PNG')
        _glass_need(ink >= 16 and underlay * 2 > measured['sampledPixels'],
                    'Actual system glyph contrast or transparent page continuation is missing')
        counts.append(measured)
    return {'pageBackdrop': backdrop, 'glyphs': counts, 'hierarchySha256': hashlib.sha256(hierarchy).hexdigest()}



def validate_https_favicon(proof):
    value = proof.get('httpsFaviconProof')
    need(type(value) is dict and value.get('pageUrl') == value.get('currentUrl') == HTTPS_PAGE
         and value.get('iconUrl') == HTTPS_ICON and value.get('securePage') is True
         and value.get('redirectsFollowed') is False and value.get('bitmapMatchesNetworkIcon') is True,
         'Actual same-origin HTTPS favicon and unchanged TLS/redirect policy required')
    need(type(value.get('httpStatus')) is int and value['httpStatus'] == 200
         and type(value.get('networkBytes')) is int and 0 < value['networkBytes'] <= 262144,
         'Bounded successful real favicon response required')
    need(isinstance(value.get('mime'), str) and value['mime'].split(';', 1)[0].strip().lower()
         in ('image/x-icon', 'image/vnd.microsoft.icon', 'image/png', 'image/webp', 'image/avif', 'image/jpeg'),
         'The observed favicon response must be an image')
    for key in ('networkSha256', 'bitmapPixelsSha256'):
        need(isinstance(value.get(key), str) and re.fullmatch('[0-9a-f]{64}', value[key]),
             'Actual network and cached pixel digests required')
    need(all(type(value.get(key)) is int and 0 < value[key] <= 2048 for key in ('bitmapWidth', 'bitmapHeight')),
         'Bounded actual decoded favicon dimensions required')
    observations = value.get('observations')
    need(type(observations) is list and [row.get('theme') for row in observations] == ['light', 'dark'],
         'Real favicon pixels must be visible in both themes')
    previous_system_frames = 0
    for row in observations:
        observed_edges = validate_page_backdrop(row)
        previous_system_frames = validate_system_bar_observation(row.get('systemBars'), previous_system_frames, expected_dark=observed_edges)
        need(row.get('currentUrl') == HTTPS_PAGE and row.get('securePage') is True and row.get('frameCommitted') is True
             and row.get('screenshot') == 'home61-favicon-' + row['theme'] + '.png',
             'The native favicon observation must belong to the actual secure page')
        page, icon = rectangle(row.get('pageBounds')), rectangle(row.get('faviconBounds'))
        need(page[0] == page[1] == 0 and page[0] <= icon[0] < icon[2] <= page[2]
             and page[1] <= icon[1] < icon[3] <= page[3], 'Actual favicon must lie inside the full-height page')
        drawn, sampled, matched = (row.get(key) for key in ('drawnSizePx', 'sampledPixels', 'matchedPixels'))
        need(type(drawn) is int and 0 < drawn <= min(icon[2] - icon[0], icon[3] - icon[1])
             and type(sampled) is int and type(matched) is int and 0 < sampled <= drawn * drawn
             and 0 <= matched <= sampled, 'Actual bounded native favicon pixel counts required')
        ratio = row.get('matchRatio')
        need(type(ratio) in (int, float) and math.isfinite(ratio) and .80 <= ratio <= 1
             and abs(ratio - matched / sampled) <= 1e-9,
             'Native screenshot pixels must match the decoded cached favicon')



def verify_favicon_files(proof, read_bytes):
    value = proof['httpsFaviconProof']
    expected = ((FAVICON_FILES[0], value['networkBytes'], value['networkSha256']),
                (FAVICON_FILES[1], value['bitmapWidth'] * value['bitmapHeight'] * 4, value['bitmapPixelsSha256']))
    records = []
    for name, size, digest in expected:
        data = read_bytes(name)
        need(type(data) is bytes and len(data) == size and hashlib.sha256(data).hexdigest() == digest,
             'Archived HTTPS favicon or actual cached ARGB pixels differ')
        records.append({'file': name, 'size': size, 'sha256': digest})
    return records



def validate(proof):
    need(proof.get('schema') == 'mouse-home61-glass/v1' and proof.get('fixture') is True
         and proof.get('physicalPhoneVerified') is False and proof.get('passed') is True, 'Actual bounded native glass fixture required')
    need([row.get('theme') for row in proof.get('themes', [])] == ['light', 'dark'], 'Actual light and dark glass required')
    validate_https_favicon(proof)
    previous_page = None
    previous_frames = 0
    previous_http_system_frames = 0
    for row in proof['themes']:
        validate_compositor_metadata(row)
        previous_http_system_frames = validate_system_bar_observation(row.get('systemBars'), previous_http_system_frames, expected_dark=False)
        need(all(row.get(key) is True for key in ('pageEdgeBackdropFromSurface', 'documentSafeAreas', 'systemBarsTransparent', 'homeMenuHidden',
             'tvPageControlsAbsent', 'addressIconVisible', 'httpIconUnavailable', 'roomCountMatches', 'drawerOpensUpward', 'blurPixelsVerified')),
             'Every native page/control assertion must pass')
        need(row.get('iconKind') == 'fallback' and 'addressFaviconVisible' not in row,
             'The HTTP pixel fixture must explicitly show the fallback, not claim a fetched favicon')
        need(type(row.get('pageUrl')) is str, 'The observed HTTP fixture URL is required')
        url = urllib.parse.urlsplit(row['pageUrl'])
        need(url.scheme == 'http' and url.hostname == '127.0.0.1' and url.port is not None
             and 0 < url.port <= 65535 and url.path == '/glass' and not url.query and not url.fragment
             and url.username is None and url.password is None
             and (previous_page is None or row['pageUrl'] == previous_page), 'The strict pixel fixture must remain owned loopback HTTP')
        previous_page = row['pageUrl']
        page, bar, drawer = (rectangle(row.get(key)) for key in ('pageBounds', 'addressBounds', 'drawerBounds'))
        need(page[0] == page[1] == 0 and page[0] <= bar[0] < bar[2] <= page[2]
             and page[1] <= bar[1] < bar[3] <= page[3] and drawer[1] < bar[1] < drawer[3],
             'The full-height page must continue behind the address and the drawer must open upward')
        need(type(row.get('roomWindows')) is int and type(row.get('accountWindows')) is int
             and 0 < row['roomWindows'] < row['accountWindows'], 'Counter must distinguish the actual room from the whole account')
        need(all(type(row.get(key)) is int and row[key] > 0 for key in ('frames', 'samplePixels', 'maxSamplePixels'))
             and row['samplePixels'] <= row['maxSamplePixels'] <= 384 * 192, 'Actual bounded PixelCopy samples required')
        need(type(row.get('framesBeforeTheme')) is int and row['framesBeforeTheme'] >= previous_frames
             and row['frames'] > row['framesBeforeTheme'], 'Each theme needs a fresh native PixelCopy frame')
        previous_frames = row['frames']
        source, blurred = row.get('sourceRoughness'), row.get('blurredRoughness')
        need(type(source) in (int, float) and type(blurred) in (int, float) and math.isfinite(source)
             and math.isfinite(blurred) and source > 2 and 0 <= blurred < source * .35,
             'Measured live striped Gecko pixels must become blurred; transparency alone cannot pass')
    need(all(proof.get(key) is True for key in ('passwordEyeVerified', 'passwordMaskedOnBackground',
         'passwordWindowSecure', 'passwordDialogSecure', 'searchCatalogVerified', 'portComponentsAbsent')),
         'Retained search/eye and screen retirement assertions required')
    matrix_frames = validate_controlled_contrast(proof)
    restored = proof.get('homeSystemBarsRestored')
    _glass_need(type(restored) is dict and restored.get('theme') == 'dark'
                and restored.get('statusDarkIcons') is False and restored.get('navigationDarkIcons') is False
                and type(restored.get('samplesBefore')) is int and restored['samplesBefore'] > 0 and restored['samplesBefore'] >= matrix_frames
                and type(restored.get('samplesAfter')) is int and restored['samplesAfter'] == restored['samplesBefore'],
                'Returning from the white page to dark Home must stop page sampling and restore native icon contrast')
    flags = proof.get('passwordDialogFlags')
    need(type(flags) is int and -(2**31) <= flags < 2**31 and flags & 8192 == 8192,
         'The actual separate password dialog window must have FLAG_SECURE')
    need(type(proof.get('searchProviderCount')) is int and proof['searchProviderCount'] == 12,
         'All twelve actual search choices required')


def verify(directory, read, receipt):
    raw = directory / 'home61-glass.json'
    proof = read(raw)
    validate(proof)
    need(raw.read_bytes() == (directory / 'screens/home54-evidence/home61-glass.json').read_bytes(),
         'Host and native glass receipts must have identical bytes')
    need(receipt.get('glassEvidenceSha256') == hashlib.sha256(raw.read_bytes()).hexdigest(), 'Native glass raw receipt hash differs')
    expected = {'home61-' + surface + '-' + theme + '.png' for surface in ('page', 'drawer', 'favicon') for theme in ('light', 'dark')}
    expected.update(row['screenshot'] for row in proof['pageContrastProof'])
    records = receipt.get('glassScreenshots')
    need(type(records) is list and len(records) == 10 and {row.get('file') for row in records} == expected,
         'All six original page/drawer/favicon and four controlled contrast captures are required')
    hierarchy_files = {}
    for row in records:
        path = directory / row['file']
        need(path.is_file() and not path.is_symlink() and 2048 < path.stat().st_size <= 32 * 1024**2, 'Missing bounded native glass screenshot')
        data = path.read_bytes()
        need(data == (directory / 'screens/home54-evidence' / row['file']).read_bytes(), 'Host/native glass pixels differ')
        need(data.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR') and data.endswith(b'\x00\x00\x00\x00IEND\xaeB`\x82'), 'Actual PNG required')
        width, height = struct.unpack('>II', data[16:24])
        need(300 <= width <= 16384 and 600 <= height <= 16384 and row.get('width') == width and row.get('height') == height
             and row.get('size') == len(data) and row.get('sha256') == hashlib.sha256(data).hexdigest(), 'Native glass pixel identity differs')
        page_observation = next((item for item in proof['themes'] if item['compositorProof']['screenshot'] == row['file']), None)
        if page_observation is not None:
            need(row.get('compositor') == verify_compositor_image(page_observation, data),
                 'Host page pixel summary must match the independently decoded compositor PNG')
        observation = next((item for item in proof['httpsFaviconProof']['observations'] if item['screenshot'] == row['file']), None)
        if observation is not None:
            page = observation['pageBounds']
            need(page[2] <= width and page[3] <= height, 'The observed secure page must fit its actual screenshot')
            need(row.get('pageBackdrop') == verify_page_backdrop_image(observation, data),
                 'HTTPS page contrast must follow its actual final PNG instead of an app-theme assumption')
        contrast = next((item for item in proof['pageContrastProof'] if item['screenshot'] == row['file']), None)
        if contrast is not None:
            name = contrast['systemBarPixels']['hierarchy']; path = directory / name
            need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 256 * 1024,
                 'Actual bounded paired system hierarchy missing')
            hierarchy = path.read_bytes(); original = directory / 'screens/home54-evidence' / name
            need(original.is_file() and not original.is_symlink() and hierarchy == original.read_bytes(),
                 'Host/native system hierarchy bytes differ')
            need(row.get('contrast') == verify_controlled_contrast_image(contrast, data, hierarchy),
                 'System glyph proof must match its actual PNG and original native hierarchy')
            hierarchy_files[name] = {'file': name, 'size': len(hierarchy), 'sha256': hashlib.sha256(hierarchy).hexdigest()}
    recorded_hierarchies = receipt.get('contrastHierarchyFiles')
    need(type(recorded_hierarchies) is list and len(recorded_hierarchies) == 4
         and len({item.get('file') for item in recorded_hierarchies}) == 4
         and {item.get('file'): item for item in recorded_hierarchies} == hierarchy_files,
         'All four exact native system hierarchies must be sealed in the source receipt')
    def favicon_bytes(name):
        path = directory / name
        need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 2048 * 2048 * 4,
             'Actual bounded favicon evidence bytes missing')
        data = path.read_bytes()
        original = directory / 'screens/home54-evidence' / name
        need(original.is_file() and not original.is_symlink() and data == original.read_bytes(),
             'Host/native favicon bytes differ')
        return data
    need(receipt.get('faviconEvidenceFiles') == verify_favicon_files(proof, favicon_bytes),
         'Favicon network and cached-pixel receipt bindings differ')
    log = (directory / 'glass-instrumentation.txt').read_text()
    need(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)
         and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', log)) == {'pageGlassBothThemesAndPreservedControls'},
         'The exact installed glass/search/password test must execute')
    return {'glassPageNativeVerified': True, 'screenSharingRemoved': True, 'searchAndPasswordEyeVerified': True}


def measure_compositor_edges(image, proof):
    """Independently inspect actual top/bottom display pixels, not PixelCopy or a PASS flag."""
    left, right = proof['sampleLeft'], proof['sampleRight']
    def roughness(y):
        points = [compositor_rgb(image, x, y) for x in range(left, right)]
        _glass_need(sum(220 <= r + b <= 330 and g <= 40 for r, g, b in points) >= len(points) * .95,
                    'Protected edges must show the actual page palette without an opaque fill or icon glyphs')
        total = sum(abs(a[channel] - b[channel]) for a, b in zip(points, points[1:]) for channel in range(3))
        return total / ((len(points) - 1) * 3)
    result = {key: roughness(proof[y]) for key, y in
              (('clearRoughness', 'clearY'), ('edgeRoughness', 'edgeY'), ('topRoughness', 'topY'))}
    _glass_need(result['clearRoughness'] > 2 and all(0 <= result[key] < result['clearRoughness'] * .55
                for key in ('edgeRoughness', 'topRoughness')), 'Both actual edge strips must blur the sharp page')
    for y in (proof['edgeY'], proof['topY']):
        red, blue = [compositor_rgb(image, image['width'] * pct // 100, y) for pct in (35, 65)]
        _glass_need(red[0] - red[2] >= 40 and blue[2] - blue[0] >= 40,
                    'Each edge must retain spatially distinct page colors; a solid purple fill is not glass')
    return result

