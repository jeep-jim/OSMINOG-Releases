# Mouse 6.0.65 — Mac first

This is a new Mac65 publication pipeline based on the published Mac64 publisher
`e7189de4f62763215ad0aa8458922505db39636a`. It does not reuse the deferred
Windows64 publisher or treat a partial run as accepted. Source branch:
`jeep-jim/OSMINOG:mouse/macos65-session-continuity`. Publication branch:
`jeep-jim/OSMINOG-Releases:mouse/publish65-macos-session`.

## Closed initial state

`tools/mouse665-macos-pin.json` is a NOT_READY template. Its source SHA, workflow
SHA-256, source run/attempt, exact job metadata, artifact IDs, archive identities,
ordinary-member inventories and package identities are intentionally empty.
`configure()` rejects this state before prepare or any publication mutation.
No successful native run, reviewed package or public65 channel is claimed by
this implementation commit. The accepted pin must be filled only from the
complete final successful source run and independently re-read archive bytes.

Required source workflow: `.github/workflows/mouse-macos-ui65.yml`. Its exact
jobs are public readiness, retained UI contracts, and installed macOS arm64
session continuity. The four required archives are
`mouse65-public-readiness-ATTEMPT`, `mouse65-tv-contracts-ATTEMPT`,
`mouse65-macos-arm64-verification-ATTEMPT`, and `mouse65-macos-arm64-candidate`.

The candidate archive contains the DMG, app ZIP, `mouse-build.json` and
`SHA256SUMS`. Every archive and every ordinary member must be checked by exact
size and SHA-256; unsafe names, duplicate names, links, extra/missing members,
another run attempt or a partially successful source workflow are refusals.

## Required evidence

The source and the fresh installed candidate retain all Mac64 platform gates:
actual installed UI/profile restart, avatar, notebook, captures, native controls,
documents, Flash, raw renderer proofs and the complete 48-case chrome raster.
The65 derivatives report actual version6.0.65. Historical64 receipts and bytes
are not rewritten. The active-tab raster separately recomputes the same base
paint and the fade from50% to transparent from raw PNGs and under-tab PNGs.

The new owner proof uses one private loopback identity fixture across actual
WRITE, READ and product-logout guest processes. An external runner observes the
exact installed executable with raw `ps` output before allowing each helper to
continue. It rechecks the following raw evidence:

- Signup and same-account authentication retain the same four WebContents,
  time origins, unsent drafts, profile/session paths, cookies and rooms.
- Restart while the identity fixture denies requests retains the selected
  account, persisted room/tab identities, cookie and localStorage. An ordinary
  restart does not claim restoration of unsaved in-memory document state.
- A real website submit and explicit native Yes save an encrypted pending entry
  while viewing remains locked. The cold process rereads the exact primary and
  pending ciphertext before an explicit view key; reveal and close retain their
  native input and secret-free screenshot evidence.
- Actual Fullscreen API entry/exit, playing video, native Escape and existing
  window/pane fullscreen restore exact native ownership and layout. Raw OS
  pixels show the page at every edge while Mouse chrome is hidden.
- The single-window header contains13,100 and a new101st actual tab, with
  favicon compression, horizontal overflow access, selected-tab reveal and the
  placed/outside group gap. Grid capacity remains12. Native drag and sidebar
  End/close preserve every other WebContents. A cached preview preserves all
  four image corners, aspect and centered contain geometry.
- Actual Quartz scroll events and passive AppKit phase observations keep the
  room label visible through a stationary2400ms hold. The adjacent room uses
  four already cached frames; no page capture is allowed on that input path.
  Physical end starts the1000ms fade clock, and momentum cannot extend the
  label or select a second room. This is an automated native fixture, not a
  test of a physical user trackpad.
- The complete trusted-click RAF trace places the first moving Nora frame
  within150ms. Eight live documents preserve identities, form/scroll/cookie
  state and viewports; close restores exact native order and geometry. Guest
  preview captures can start only after the opening animation completes.
  Three independent OS crop/full-display/shell PNG sets show held feedback,
  Nora and its ordinary-wheel room switch. Lock clearing is an explicitly
  recorded Electron notification dispatch, not a claim that CI locked macOS.
- Explicit Logout uses the real product relaunch into a different empty guest
  partition; the previous owner workspace and Chromium cookie bytes remain
  unchanged. The server fixture records the actual session revocation.

The whole source run also requires the public identity service's pinned issuer
and exact integer `persistentDeviceSessions:1`. The public readiness receipt
must set `persistentDeviceSessionsRequired:true` and
`identity.persistentDeviceSessionsReady:true`, with the observed version1.
An older successful service receipt cannot replace this policy gate.

## Published predecessor

The immutable actual64 predecessor is
`Mouse-Browser-6.0.64-mac-arm64.dmg`:134499671bytes,
SHA-256`a6e4d55b554d78198421c3a6d5d17cd2c9574cdae2ee45bc927e10a6378dba3c`.
Its product source is `e5c7d8a927fc320db8ff89d9599f438f136f3d23` and tag
`quadro-macos-v6.0.64-arm64` points to publisher
`e7189de4f62763215ad0aa8458922505db39636a`. The expected previous Mac feed blob
is `6561e1de4df71f6475c48090257de3bfc5c429f8`.

The retained published64→65 profile replacement and stock native Update-button
proof remain mandatory. Their raw acceptance envelope is
`mouse-mac64-upgrade-acceptance/v1`, with actual64Upgrade:true. A separate
actual signed-in64→65/v1-vault migration proof is mandatory in the integrated
source and must pass before READY; a signup65→restart65 test is insufficient.
Its separate raw directory is `upgrades/account64`, with
`account665-upgrade.json`, `account-upgrade64.json`, `account-upgrade65.json`
and the sanitized identity-service ledger. The source and fresh publisher
both run `mouse665-account-upgrade.py` and independently replay
`mouse665-account-upgrade-evidence.py`; the manifest binds the exact summary
bytes as `accountUpgradeProof` and requires `actualSignedIn64Upgrade:true`.
The integrated source owner reader also requires `mouse665-gestures.json` and
its raw native input, page lifetime, animation and OS pixel witnesses described
above. These checks run before the account state is sealed for the cold restart.
Implementation and unit refusal tests do not imply installed acceptance. The
pin remains NOT_READY until the exact final source run and all raw gates pass.

## Publication sequence

1. Preflight runs the independent refusal contracts and validates a closed,
   exact READY pin from a fully successful final source run.
2. Prepare checks the exact whole run/jobs/attempt and downloads all four raw
   archives. It replays the frozen source readers, package/manifest/checksum
   bindings, retained renderer/native/upgrade proofs and current public policy.
3. Fresh macOS installs those exact DMG bytes without rebuilding or re-signing.
   It repeats retained native gates, owner continuity, the actual signed-in64
   account/v1-vault transition, guest upgrade and native Update-button gates,
   bound to the distinct publisher execution.
4. Publish independently rereads prepared and fresh evidence and all registry
   guards. It creates only the new65 prerelease/tag. Every public asset is
   downloaded anonymously and completely checked before the sole Mac channel
   advances using a fresh parent and no force update.
5. Website checks the public channel and same installer through download cards,
   catalogs, HEAD, complete GET with SHA-256 and Range. All five jobs must
   succeed. The final public byte/feed/site results still require independent
   review before completion is reported.

Every publication write remains single-attempt. The inherited three-attempt
retry applies only to read-only GitHub502/503/504 responses, with1/2second
delays. An unexpected concurrent feed/tree change requires fresh inspection;
the publisher must never restore a stale repository tree.

The protected channels are the current Android63 TEST updater
`ab4282d93bb7a22f4f89a56f1447e85cca5d54fa`, Windows56
`073bdd823fab4dc37dcac312c6b11f9859506703`, Linux42
`a2785eb072ab4e564d063e5618c2f5fb8c516da6`, and TV1.0.1
`c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea`. Historical tags/releases and all
unrelated tree leaves remain protected. Android63 tag
`mouse-home-android-v6.0.63` is pinned to
`d0b10948253ce52c9c28c84bbf7078ddcd906bd0`; Android62 remains separately pinned.
The reviewed Android activation is release475356954 and feed commit
`3a3b684fd462b1e2f2690e455dc3aa08805c738b`, whose only changed leaf is the Android
feed. The complete Android publisher run48329598055/1 remains FAILURE because
the later installed Update-button job failed after the publication job succeeded.
Protecting these current bytes does not qualify that test release or accept its
failed whole run. The separate published-update verifier run48332300783/1
(source `dd518b3be6ad9970139cf5083d2b08e63f550d64`) subsequently completed
SUCCESS; the original run remains FAILURE. Mac publication must not change
the current TEST/qualification flags.

## Limits

Live Nora intentionally uses the renderer's `opaque-fallback` surface together
with the matching footer and zero native Glass cutout masks. Its real native
pages remain visible at unchanged bounds, and close restores their exact order.
Actual native Glass on the top and bottom bars remains a separate mandatory
installed check. The current65 reader also compares the original first native
frame and later shell PNG across the complete central80% Nora/footer join.
This contract does not claim native blur over live WebContents.

Mac65 remains an ad-hoc arm64 preview without Developer ID or notarization.
Owned CI/native fixtures are not physical acceptance on the owner's Mac and
the design fixture is not a live authenticated Figma session. Public download,
fresh publisher install and owner-device acceptance are distinct observations.
Windows65 has its own later source, fresh install, previous-public-version
upgrade and public-byte requirements; this pipeline advances only Mac.
