# Android 6.0.63 test through the installed Update button

This is the owner's explicitly requested test delivery through the existing
Android updater. Its identity is `black.mouse.home`, version `6.0.63`, code `663`,
with the existing production signer. The first update note says it is a test.
The immutable release tag and APK name retain the exact format understood by
installed 6.0.62; no separate APK installation is required from the owner.

The existing Android channel has no individual beta selector. Publishing this
test changes only `channels/mouse/home-android.json` and offers this test through
that existing channel. All other repository leaves are compared before the
channel commit, and an unexpected existing feed or concurrent main change is
refused.

The test uses the exact custom RGBA engine, not a public Gecko fallback. Its
native payloads retain their real origin: source
`5b872215fd2d606ec667114785db36781dffe0b8`, run `48199628181`, attempt `1`,
BuildID `20261209005154`. Those three ABI jobs succeeded while their whole
producer failed. A separate successful diagnostic job repackages those exact
bytes with the full license; it does not turn them into a newly completed
production-engine build.

`productionQualified`, `fullAcceptance` and `physicalPhoneVerified` remain
`false`. The source test checks the seven actual pull gestures on its bound debug
APK. The independent signer checks the exact unsigned-to-signed payload, then
the actual signed APK's fresh launch and the full signed 662-to-663 upgrade
preservation. That prepublication preservation check uses the Android package
manager and does not claim the public Update button has been tested.

Preparation and publication have separate reviewed pins and workflows. Both
checked-in pin templates are disabled. Publication accepts only the complete
original preparation artifact after its workflow succeeds, restores the omitted
unsigned APK from its original source artifact, and reverifies the exact sealed
candidate. The candidate is never rebuilt or resigned during publication.

After immutable assets and the canonical feed are public, the final workflow job
starts a fresh emulator with signed 6.0.62. It uses the app's actual Update UI,
canonical public feed and Android installer, then checks the installed 6.0.63
bytes, signer, package UID and retained state. No host command installs the
candidate in this check. Its raw evidence is uploaded even if the check fails;
a failed final check must not be described as a verified Update-button delivery.

## The next update

Installed updater policy requires both the numeric version and version code to
increase. Once this test is installed, any subsequent production or test build
must therefore be at least **6.0.64 / code 664**. The final production release
cannot reuse 6.0.63/code663. A suffix such as `6.0.63-rc` is not accepted by the
installed policy. The next update keeps the same package, signer and Update
button path.
