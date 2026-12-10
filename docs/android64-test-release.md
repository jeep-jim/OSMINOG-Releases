# Android 6.0.64 TEST release

This branch is the Android-only TEST publisher for source branch
`jeep-jim/OSMINOG:mouse/android64-simplify`. It reuses the exact Android63
diagnostic Gecko producer. It does not build Gecko or claim production engine,
physical-phone or full product acceptance.

The inactive64 pins deliberately contain no source-run or artifact identities.
They become usable only after actual successful source and signed-preparation
runs have been read and frozen. Historical63 scripts and pins are unchanged.

## Source evidence

The source workflow is `.github/workflows/mouse-android64-test-update.yml`.
Both jobs must finish successfully: `Build Mouse64 test update` and
`Verify Mouse64 test gestures`.

The native artifact must contain the actual original outputs of all four
installed instrumentation selectors:

1. `HomeFilter64NativeTest#nativeNetworkFilterPreservesLocalPolicy` with two
   owned HTTP hosts, six policy transitions, original server request records,
   actual settings switch actions and matching packaged filter asset hashes.
   The test must not republish the policy after a switch action.
2. `HomePullRefresh63NativeTest#nativePullRefreshRespectsPageOwnership` with the
   same seven measured gesture cases and raw capture reader.
3. `HomeSimplify64NativeTest#simplifiedInterfaceAndPrivateState` with the exact
   eleven64 cases, nine original PNGs and matching byte identities.
4. `HomePrivateState64NativeTest#privateVisitsNeverEnterDiskAndClosingTheLastWindowReturnsToNormal`
   with one successful exact instrumentation method and bound transcript.

Keep the actual GitHub API outputs in an owned temporary directory:

- `run.json`: the selected whole run object.
- `jobs.json`: an object with its complete `jobs` array.
- `artifacts.json`: an object with its actual `artifacts` array.
- `workflow.yml`: exact workflow bytes from `run.head_sha`.
- `unsigned.zip`: `mouse-home64-test-unsigned` original artifact.
- `native.zip`: `mouse-home64-test-native-<attempt>` original artifact.

Freeze the exact source after reviewing the successful run:

```bash
python3 -B tools/mouse664-android-freeze-pin.py --phase source \
  --pin tools/mouse664-android-test-prepare-pin.json \
  --originals /owned/source64-originals \
  --output tools/mouse664-android-test-prepare-pin.json
```

The reader verifies the complete ZIP digests and inventories, actual APK
metadata and exact source/native evidence. The signing workflow independently
re-fetches GitHub provenance. Local freezing never signs or publishes.

## Signing and profile preservation

The prepare workflow is `.github/workflows/prepare-mouse664-android-test.yml`
on `mouse/publish64-test-android`. A frozen source pin enables preparation.

It signs the exact unsigned APK using the existing certificate and verifies
that signing changed no APK payload entry. It then runs actual signed64 native
UI checks and a separate installed signed663-to664 preservation test.

The published663 baseline is fixed at:

- APK size: `261241382`.
- SHA256: `83907b1d2feb780a249c254e9b7416f2717ee00f42cbfac4352e1dbba3ef95aa`.
- Signer: `d0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf`.

Baseline663 setup uses its original UI. Candidate64 observations use the
central Home grid and nested Settings. Raw evidence must preserve both window
IDs and URLs, bookmark, selected theme and language, origin cookie,
localStorage, application UID, completed onboarding and process replacement.
Published663 already displays the full URL at rest: its seed captures require
fresh XML/PNG, an unfocused address, no search-cancel control and the visible
page controls. Every updated664 address capture still focuses the existing
editor, reads the exact full URL and closes search without navigation. The
hostname displayed at rest in664 cannot distinguish the preserved documents.

The signed smoke checks the new account/settings header, nested TV entry,
native new-window entry, avatar selection, rare-avatar refusal and persistence
through process death. It records the nested TV route explicitly.

After the whole preparation succeeds, collect `run.json`, `jobs.json`,
`artifacts.json`, exact `workflow.yml` and the original
`mouse-home64-signed-preflight-<attempt>` ZIP as `signed-preflight.zip`.

```bash
python3 -B tools/mouse664-android-freeze-pin.py --phase preparation \
  --pin tools/mouse664-android-test-prepare-pin.json \
  --originals /owned/signed64-originals \
  --output tools/mouse664-android-test-pin.json
```

This binds the completed run, immutable signed candidate, all source and
profile evidence. The redundant unsigned APK is the sole omitted archive
member; publication restores its exact original source ZIP before reverifying.

### Preparation1 observation failure

[Run48486916914/1](https://github.com/jeep-jim/OSMINOG-Releases/actions/runs/48486916914),
release commit `d24171b21512eefbabcb66c496c94c2eaebde656`, failed before the
signed664-over663 installation. Baseline page B had loaded, and its seed
cookie/localStorage/dark-theme report was accepted. Fresh hierarchy72/73
already showed the exact `/b/token` URL with an unfocused editor and no cancel
control. A redundant address tap was followed by three null-root observations
from UiTestAutomationBridge in hierarchy74; failure diagnostic75 then read
the exact focused URL successfully without another owner action. Runtime
errors were empty. This was not accepted as a completed upgrade.

Original signed-preflight ZIP: `272597019` bytes, SHA256
`d29809a44559cb9d9ed11c98b2d1014bf9bfd4b018b92a20951bd275068b90eb`.
`ui-hierarchy-74.json`: `2272` bytes, SHA256
`f9fc8e4b08c15093f47a96afb73f688c07cc14d4c9e7ebb96e959fe86a4c7cca`.
`http.json`: `2045` bytes, SHA256
`bd5cca93ec6586933b1220deb65062056dfb1ff7dbaa9d50caf10937d46318e1`.

The correction removes only that redundant focus action for baseline seed
observations and requires their actual unfocused page state. Updated664 keeps
the focused full-URL/cancel/closed-search observations. Exact URL checks,
fresh-hierarchy refusal, retry counts and deadlines are unchanged; the source
APK and frozen source pin are unchanged. A new complete preparation is needed.

## Publication and the actual Update button

The publish workflow is `.github/workflows/publish-mouse664-android-test.yml`.
It requires the completed signed-preparation anchor. It restores and rechecks
the sealed candidate; it does not rebuild or sign again. Publication advances
only `channels/mouse/home-android.json`, with an exact predecessor CAS and
complete other-channel preservation check.

The workflow then installs the immutable signed663 baseline in a fresh owned
emulator. Mouse reads the unchanged canonical public feed, downloads64,
verifies it, and displays the actual Android update confirmation. Candidate64
installation through `adb`, a fixture feed, proxy or trust override is refused.
The gate reads back the actual installed APK bytes, retained UID, language,
theme and onboarding, then checks64's own public update screen.

`.github/workflows/verify-published-mouse664-android-test.yml` provides a manual
repeat of this public Update-button check without publishing again.

## Focused refusal tests

```bash
python3 -B -m unittest discover -s tools -p 'test_mouse664_android_*.py' -v
```

These synthetic refusal tests do not substitute for successful installed,
signed, public-download or Update-button evidence.
