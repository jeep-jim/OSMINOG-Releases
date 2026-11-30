#!/usr/bin/env python3
"""Compare the whole installed Mac47 DMG bundle with its exact accepted ZIP."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

TOOLS = Path(__file__).resolve().parent


def verify(app, output):
    output = Path(output)
    reuse = runpy.run_path(str(TOOLS / 'mouse647-reuse.py'))
    reuse['verify_frozen']()
    # This inventory checker is byte-frozen with46. It validates every regular
    # file, directory and internal symlink; it has no version-specific bypass.
    payload = runpy.run_path(str(TOOLS / 'mouse646-harness-payload.py'))
    package = (output / 'Mouse-Browser-6.0.47-mac-arm64.zip').read_bytes()
    result = payload['verify_installed'](Path(app), package)
    result.update(version='6.0.47', scope='complete-installed-DMG-bundle-versus-accepted-ZIP',
                  zipSHA256=hashlib.sha256(package).hexdigest())
    (output / 'mouse647-installed-bundle.json').write_text(json.dumps(result, indent=2) + '\n')
    (output / 'mouse647-installed-app.json').write_text(json.dumps({'application': str(Path(app).resolve())}) + '\n')
    return result


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Expected installed application and imported package directory')
    verify(sys.argv[1], sys.argv[2])
    print('MOUSE_647_COMPLETE_DMG_ZIP_BUNDLE_PASS')
