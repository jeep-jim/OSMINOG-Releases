# Mac49 publisher preparation

The publisher is prepared for the owner-authorized Mac49 preview. This document
and the template are not a release receipt. No source run, artifact ID, package
hash or evidence hash is selected until the complete source workflow succeeds.
The template keeps those values `null` and cannot publish.

## Required inputs from one completed source run

The approved source workflow is `.github/workflows/mouse-macos-port49.yml` in
`jeep-jim/OSMINOG`. Record the exact commit, run ID and run attempt. All three
artifacts must belong to that commit and attempt; artifact creation times must
fall inside the corresponding successful job.

| Input | Required identity |
| --- | --- |
| Mac candidate | `mouse-arm64-candidate`; exact `mouse-arm64` job on `macos-26`; artifact ID, archive bytes and SHA-256 |
| Candidate files | Exactly the49 DMG,49 ZIP, `SHA256SUMS.txt` and `mouse-build.json`; size and SHA-256 of every member |
| Android evidence | `mouse49-native-android-<attempt>`; exact `Real Android49 native input and48 upgrade` job on `ubuntu-24.04`; job ID, artifact ID, archive bytes and SHA-256 |
| Mac evidence | `mouse49-arm64-verification-<attempt>`; the same Mac job as the candidate; job ID, artifact ID, archive bytes and SHA-256 |
| Release notes | Reviewed concise changes supported by the actual source and passed gates |

Fill `tools/mouse649-owner-update-pin.json` from the template only after checking
the real API metadata and downloaded bytes. Set the four review fields to true
only after native companion, native scrcpy, main-process WebRTC and direct UI
evidence have passed. Keep `fullAcceptance` and `physicalPhoneVerified` false.

## Independent evidence verification

`tools/mouse649-evidence.py` reads the reviewed ZIP archives without executing
their contents. It rejects traversal, duplicate members, links, encrypted ZIP
entries and unbounded archives. Every report named by the packaged
`mouse-build.json` is rehashed from the Mac archive. Every Android report is
also rehashed from the separately pinned Android archive, so the Mac job cannot
silently substitute another native result.

Source fingerprints are compared with immutable Git blobs at the selected
source commit. The native and RTC receipts must match the same run and attempt.
The reader requires the exact source sets and named gates, then independently
checks the new raw evidence:

- The reviewed scrcpy5.0.1 server pin matches the source toolchain and packaged
  preparation receipt.
- SurfaceFlinger records identify one physical display and establish its
  initial On state, Off state during tap/drag/Unicode/backspace, explicit On/Off
  toggles and restored On state after stop. Virtual display state and
  PowerManager wakefulness cannot substitute for this observation.
- Native UI XML contains the changed tap count, pressed pointer and movement
  before release, the exact Cyrillic/emoji string and its backspace result.
  Stale and stopped input must leave the target unchanged.
- The preserved stream bytes contain Annex-B SPS/PPS and an IDR NAL. The native
  transport gate remains explicitly separate from the renderer decoding gate.
- The ADB command log cannot contain input substitution or broad forward/server
  cleanup. Other forwards must remain intact.
- The actual Node-to-Chromium RTC proof requires the main-process peer,
  sandboxed browser, no H264 reencoding and zero legacy video IPC. Its encoded
  fixture hash is re-derived from the source UI harness.
- Direct, repair and control UI receipts bind the shipped source files. All
  seven named direct UI checks remain mandatory.
- The retained companion proof requires its self-target readback oracle,
  preserved APK bytes, installed APK hash, five oracle source hashes and
  `dontSuppressAccessibilityServices: true`. The previous companion native
  behaviors remain required.
- Native package dumps before and after upgrade, and the immutable
  `emulator-running.log` snapshot, are mandatory raw evidence. The live
  `emulator.log` may receive shutdown lines later; it stays diagnostic and is
  bound to final artifact bytes separately, never to a stale native hash.
- The retained actual Mac48-to49 updater and profile receipts keep the exact
  DMG binding, native process exits, profile fields and owned keychain cleanup.

## Offline review before publication

Use the real downloaded archives and a source repository containing the exact
pinned commit:

```sh
python3 -B tools/mouse649-owner-update.py \
  --pin tools/mouse649-owner-update-pin.json \
  --check-archive /path/to/candidate.zip \
  --android-evidence /path/to/android-evidence.zip \
  --mac-evidence /path/to/mac-evidence.zip \
  --source-tree /path/to/OSMINOG
```

This mode verifies source bytes with `git show <pinned-commit>:<path>` and makes
no network requests or publication changes. In CI publication mode the script
downloads the pinned artifacts itself and reads source blobs by exact commit.
Local overrides are rejected in publication mode.

## Publication and preservation

Before the publisher can make a release write, the workflow requires the
existing read-only Mouse ID/Flash public probe to pass. It retrieves
`infra/mouse-services/public-probe.py` from the exact pinned source and checks
its reviewed4083bytes/SHA256
`e0da3e9260204003e1787818a82f4491e15c8038675cd3917c1e6001c893331f`.
The unchanged `--require-ready` probe requires the website, pinned-issuer
Mouse ID endpoint, expected Flash broker response and a matching STUN binding
response. It creates no accounts, transfer rooms or uploads and has no GitHub
token in its environment. Its result and exact source/run/attempt binding are
preserved by the existing always-upload step. A failure prevents publication;
successful HTTPS alone cannot substitute for STUN readiness. This introduces
no server configuration, permission or deployment change.

The publication workflow remains restricted to the releases repository's main
branch. Before any release write, it requires successful source jobs, exact
artifact provenance, package bytes and all raw evidence checks. Unit refusal
tests run before the publisher.

The49 release uses a new immutable tag. Existing49 releases or tags cause a
refusal instead of replacement. The48 release/tag/assets are snapshotted, along
with all other feeds and the complete platform registry trees, including
Windows and Linux. These identities are checked again before publication,
before feed activation and after activation. Download counters are excluded
because users may legitimately download48 during verification.

Only `channels/mouse/macos-arm64.json` advances, using its exact48 blob as a
compare-and-swap lease. The script first verifies the uploaded49 assets and
then downloads every public DMG byte anonymously. Failed verification does not
advance the feed. There is no deletion or replacement of48 assets and no
Windows/Linux publication path.

The workflow retains the publication receipt, original checksum ledger,
evidence verification report and downloaded evidence ZIPs even on failure.
`mouse-build.json` remains unchanged from the source candidate. The Quadro DMG
alias is byte-identical to Mouse; its checksum is added without discarding the
original checksum ledger.

## Public website verification after activation

The same workflow runs `tools/mouse649-public-downloads.py` only after a
successful publisher step. It binds its inputs to the exact committed pin and
that step's receipt; it does not require the still-running workflow to have
already completed. A separate receipt begins as `in_progress` and becomes
successful only after every required check finishes.

The verifier waits up to900 seconds for the existing site sync to expose49,
then checks `downloads.json`, `downloads-current.js`, the root/RU/EN pages,
authoritative feeds and preserved registry identities. It downloads only the
new Mac DMG from `mouse.black`: exact HEAD metadata, the first16 bytes through
Range206, and a full anonymous GET with exact byte count and SHA-256. It rejects
redirects and rechecks metadata after the full transfer. Windows/Linux
installers and the already-verified upstream GitHub DMG are not downloaded.

All website requests are read-only GET/HEAD. This step does not deploy the
site, alter SSH access or change server configuration. A site failure makes the
workflow fail while preserving the truthful receipt of any already completed
release/feed activation. `websiteVerified: true` is never substituted by a
package check or an optional fallback. Both receipts are uploaded on failure.

## Verified scope

The source workflow exercises an owned API35 emulator and actual native Mac
updater/profile processes. The publisher independently verifies those records
and package/public-download bytes. It does not perform another native Mac
installation and does not exercise the owner's physical Android or iPhone.
The release remains an ad-hoc-signed, non-notarized prerelease with
`fullAcceptance: false` and `physicalPhoneVerified: false`.

The publisher unit suite uses clearly labeled synthetic fixtures to exercise
acceptance and refusal paths. A passing unit suite is not a successful source
CI run, device test or published release.

## Native pause and resumed frames

The native proof now also requires an observed `screen.state=locked` with
disabled input before wake, followed by a complete streaming/control state and
a strictly increased integer frame count. Both snapshots must occur in order
in the separately package-bound `native-peer-states.json`, whose contents must
match the native summary. A transient input-lock boolean or cumulative video
count from before pause is insufficient. Cleanup events cannot rewrite this
pre-cleanup history snapshot.

The21 publisher/public-download tests passed locally with seven additional
self-consistent refusal cases for missing media pause, old/boolean frame
counts, remaining screen permission, reversed/missing history and an unreadable
terminal state. This strengthens evidence acceptance; all source/job/artifact,
physical-device scope, release identity and channel preservation guards remain
required. A final successful source pin has not yet been written.
