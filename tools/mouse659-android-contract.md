# Mouse Android 6.0.59 publication contract

This versioned publisher is a preparation draft. Its checked-in initial pin has
`template: true`, `enabled: false`, `readiness: false`, and no source or run IDs.
Those values do not authorize signing or publication. Accepted artifact hashes
must come from the exact successful source run, not from local test fixtures.

## Independent stages

1. Review the exact source commit, workflow bytes, run, attempt, two jobs, two
   artifact ZIPs and every ZIP member. Set the reviewed source pin; keep
   `macosPublished` and `signedPreflight` null during signing preparation.
2. `prepare-mouse659-android-home.yml` retrieves those immutable artifacts,
   independently checks raw native evidence, signs the existing APK without a
   rebuild, installs the actual signed APK, and verifies its TV entry. It also
   installs the real signed Android 6.0.58 baseline, creates browser data, then
   installs 6.0.59 over it and checks retained data and layout.
3. Pin the complete successful signed-preflight archive and the successful
   **Mac 6.0.59 publication plus verified website delivery**. The original
   source pin must remain byte-for-byte equivalent except for these two anchors.
   After successful TV publication and website delivery, separately review
   `mouse659-android-tv-publication.json`; this final-stage anchor does not enter
   the sealed phone source pin.
4. `publish-mouse659-android-home.yml` restores those exact signed bytes. It
   rechecks source provenance, signature, manifest, native evidence, upgrade
   evidence, canonical avatar bytes/selection and Mac/TV delivery before creating the Android release. It performs
   compare-and-swap of only the Android feed, then verifies public APK download
   and website delivery. It cannot silently replace a release or feed.

The Mac dependency is `tools/mouse659-macos-publish.py`, supplied separately by
the Mac publisher owner. Its strict publication and website verifiers are not
mocked or bypassed in production code.

## Source run to pin

- Repository: `jeep-jim/OSMINOG`.
- Branch: `mouse/home-avatar-collection`.
- Workflow: `.github/workflows/mouse-android-home59.yml`.
- Build job: `Android Mouse source, filters, vault and APK`, `ubuntu-24.04`.
- Native job: `Actual Android TV controller and retained Home`, `ubuntu-22.04`.
- Unsigned artifact: `mouse-home59-unsigned`.
- Native artifact: `mouse-home59-native-{attempt}`.

Unsigned ZIP must contain exactly:

```
Mouse-Home-6.0.59-Android-unsigned.apk
build.json
badging.txt
manifest.txt
SHA256SUMS.txt
```

The complete aapt2 XML-tree manifest report is independently re-created from
the unsigned and signed APK. The TV controller must be explicitly non-exported.
Retired phone-control components, deep link, media-projection/connected-device/
phone-state permissions and accessibility/notification listener bindings are
rejected.

## TV sender evidence

The native root receipt must include `tvPortTests: 3`,
`oldPhonePortRetired: true`, `tvSenderNativeFixtureVerified: true`,
`physicalTvVerified: false`. The raw `tv-port-instrumentation.txt` must pass the
following exact methods with no failure or duplicate success summary:

```
phoneControlServicesAndPermissionsAreRemoved
realPhoneUiPairsSendsLinkAndDpadThenReconnectsAfterScreenOff
savedPairOpensRequestedLinkOnceAndInvalidQrNeverConnects
```

Each of these capture stems must have JSON, PNG and XML under
`screens/home54-evidence/`:

```
home59-tv-retired-phone
home59-tv-phone-control
home59-tv-one-click
```

The JSON and raw native hierarchy prove the installed sender fixture, one URL
command, real encrypted socket and D-pad delivery, screen-off disconnection,
reconnection without a second approval, and no automatic playback-stop command.
They explicitly identify fixture testing and do not claim a physical TV or
phone was tested. Raw pairing keys/URIs cannot appear in accepted captures.

Retained Home layout, onboarding, Flash, Home sharing, credentials, file
interaction and updater gates remain required. The debug updater test is
**659 → 660** and is separate from the real signed production upgrade below.

## Immutable upgrade baseline and feed

The production upgrade is **658 → 659**. Both use `black.mouse.home` and signer
SHA-256 `d0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf`.

- Baseline APK: `https://github.com/jeep-jim/OSMINOG-Releases/releases/download/mouse-home-android-v6.0.58/Mouse-Home-6.0.58-Android.apk`.
- Baseline APK size: `269978154` bytes.
- Baseline APK SHA-256: `5e83ad176c2691957e305e25129efed28ee2a8d538c5f1284fa03f65964c3400`.
- Previous feed: `channels/mouse/home-android.json`.
- Previous feed Git blob: `7384a1f4b69d3b0f6fa78e165777a95264ee7752`.
- Previous feed size: `1684` bytes.
- Previous feed SHA-256: `6a267e708cbfb2432b91ffacd7ea7d979b491731323a2557dc0998abbb069d03`.

The baseline values were read from the 6.0.58 public-download evidence and the
feed object at commit `9feefe78d47caa80990d18c03aa1a613fbd3a617`. The publisher
re-downloads and verifies the full baseline APK before running the upgrade.

## Scope of the result

Native sender tests use an actual encrypted local receiver fixture. They do
not prove physical VIDAA compatibility, TV-site autoplay or DRM playback.
DLNA is exposed only for an actually discovered AVTransport renderer and direct
media URLs; this publisher makes no universal website-casting claim. Physical
phone/TV verification and full acceptance remain false in the release evidence.

The Android publisher test suite is:

```
python3 -B -m unittest discover -s tools -p 'test_mouse659_android_*.py' -v
```

Its synthetic fixtures are format/refusal tests, not release evidence.
