# Mouse 6.0.65 Windows publication contract

## Preparation status

This is a new Windows65 successor of the frozen Windows64 publisher. The
original64 files remain unchanged. The pin is deliberately `NOT_READY`, with
no source SHA, run, jobs, artifacts, final Mac publication or protected feeds.
Implementation, syntax checks and synthetic refusal tests do not establish an
installed acceptance or authorize a publication.

The starting Windows64 publisher was read from the actual GitHub Contents API
at `762624b93db92a63140707c9b45e4ae121a760ce`. Its64833bytes have SHA256
`c8e317b66b80ab3f32d0403512804099a1772d10a827101d31462926daee4795`, identical
to the retained local source. The source of the new runtime is the separate
Windows65 task, not an old Windows64 PASS with a changed version label.

The observed Windows predecessor is still6.0.56: feed blob
`073bdd823fab4dc37dcac312c6b11f9859506703`,123386906bytes, SHA256
`baa29c268f0dbe51eea00318dfb4e0529e042a2eae4e6173e0d4f88013fafb3a`.
The proposed publisher branch, release and tag each returned404 during this
preparation. Activation must repeat the current checks; these observations are
not a lease on a later repository state.

## Exact identities

| Purpose | Exact value |
| --- | --- |
| Source repository | `jeep-jim/OSMINOG` |
| Source branch | `mouse/windows65-session-continuity` |
| Source workflow | `.github/workflows/mouse-windows-ui65.yml` |
| Publisher repository | `jeep-jim/OSMINOG-Releases` |
| Publisher branch | `mouse/publish65-windows-session` |
| Publisher workflow | `.github/workflows/publish-mouse665-windows.yml` |
| Pin | `tools/mouse665-windows-pin.json` |
| Candidate | `Mouse-Browser-6.0.65-Windows-x64.exe` |
| New tag | `mouse-windows-v6.0.65-x64` |
| Only updated feed | `platforms/windows/mouse-x64/latest.json` |

All four source jobs must succeed in one exact completed attempt:
`public-readiness` and `ui-contracts` onUbuntu24.04,
`mouse-windows-x64` onWindows2022 and `mouse-windows-x64-modern` onWindowslatest.
The exact names, runner labels, IDs, workflow bytes, source/attempt, complete
artifact ZIP identities and every ordinary archive member are pinned.

Five source archives are mandatory: `mouse65-windows-x64-candidate`,
`mouse65-windows-x64-verification-N`,
`mouse65-windows-x64-modern-verification-N`,
`mouse65-windows-ui-contracts-N`, `mouse65-windows-public-readiness-N`.
`N` is the exact attempt. The candidate archive has only the exact EXE,
`mouse-windows-build.json` and `SHA256SUMS.txt`.

## Full installed and owner gates

The source retains its complete native feature suite, independent renderer
evidence, exact installed executable/ASAR/addon identities and both actual
published56 upgrade paths, including the real native Update button. Both source
Windows runners install identical candidate runtime bytes. The fresh publisher
runner installs the same EXE without rebuilding it.

Every native archive also contains `mouse65-native/owner`. Its independent
reader is `tools/mouse665-windows-owner-native.py.verify(output, package,
tree, sourceBinding, executionBinding)`. The publisher explicitly calls it for
both source installations and the fresh publisher installation in addition to
the full native reader. The manifest binds the primary `owner-summary.json`
bytes as `ownerProof`, and sets `ownerContinuityVerified` only after that reader
succeeds. Missing raw owner/account/password/fullscreen/gesture scenarios are
rejected even if the old retained gates passed.

A separate signed-in published56 account and v1 password vault migration is
mandatory in both source runs and the fresh publisher run. Its exact directory
is `mouse65-native/upgrades/account56`; the summary is
`account-upgrade-acceptance.json`. The source adapter
`tools/mouse665-windows-account-upgrade.py.verify(output, package, tree,
sourceBinding, executionBinding)` replays the independent reader and returns
that same original JSON. All four actual process lifecycles are required:
published56 registration, its real relaunch, signed56 seed, and cold65 read.
Their entry, held Windows kernel identity and normal termination receipts are
bound with the two installed versions, real account, retained pages and v1
vault ciphertext. This gate is separate from both the guest/profile Update
paths and the fresh65 owner lifecycle.

The candidate manifest binds its original summary bytes as `accountUpgradeProof`
and requires `actualSignedIn56UpgradeVerified:true`. The source acceptance,
fresh publication receipt and independent final review retain a separate
`signedIn56Upgrade` summary identity. Missing, skipped or differently bound
signed56 evidence refuses the pin and publication. A diagnostic source run
created before this gate was integrated cannot become the final accepted pin.

The actual owner sequence is WRITE, cold READ under denied identity requests,
and the real product Logout/relaunch into a fresh guest. Source and publisher
execution identities remain distinct. Native Windows captures bind the owned
PID/HWND and actual display provenance. The Windows wheel fixture reports its
actual quiet-release behavior; it does not claim macOS AppKit phases, a
physical touchpad, or a physical user's device test.

Raw historical feature filenames such as `tools64-controls.json` and
`capture64/summary.json` remain fixture identifiers. Their65 producers/readers
must verify the actual package version6.0.65. No64 receipt may be relabelled as
an installed65 result.

The current public probe runs with `--require-persistent-device-sessions`.
Source, prepare and publication receipts require
`persistentDeviceSessionsRequired:true`,
`identity.persistentDeviceSessionsReady:true`, and exact integer
`identity.persistentDeviceSessionsVersion:1` in addition to identity, avatars
and Flash readiness. Booleantrue, string1 and float1 do not satisfy the integer
capability contract.

## Mac65 must already be published

The closed `macosPublished` pin records the final Mac65 publisher/source/run,
release/tag/feed and DMG identities, complete publication and website archives,
their exact member maps and both original receipt hashes. All five Mac
publisher jobs, the whole publisher attempt and the whole Mac source attempt
must have succeeded. The current Mac65 public feed, immutable release/tag,
full public DMG stream and same-origin website GET/HEAD/Range are rechecked.

The Mac receipt must include `ownerContinuityVerified:true`,
`actual64UpgradeVerified:true` and `actualSignedIn64UpgradeVerified:true`.
Fresh signup65/restart65 cannot replace the signed-in64/v1-vault migration.
The actual final published Mac65 source must be a Git ancestor of the Windows
source. A similarly named branch, an older Mac64 publication, a successful
stage in a failed run, or the local unactivated Mac publisher is insufficient.

## Publication and independent completion review

The five publisher jobs remain `preflight`, `prepare`, `fresh-windows`,
`publish`, `website`. Every release write is a single attempt. Exact public
asset bytes must pass full anonymous downloads before the Windows feed moves.
The main commit uses the freshly observed parent and a non-forced ref update.
Every other leaf's mode/type/blob, protected channel and historical release
must remain identical. Protected feeds are read after final Mac65 publication;
concurrent unrelated updates require a fresh review, never a rollback.

The website gate rereads canonical feeds, download catalog/script, localized
visible links/version labels and the full same-origin Windows EXE with HEAD
and Range. It rechecks metadata after full downloads. A release job alone is
not completion; the whole five-job attempt must succeed.

The separate read-only source and final publication review successors must be
frozen to these new65 readers before activation. They must preserve complete
ZIP/member/CRC checks, independent raw exports, exact successful API snapshots,
fresh native/owner/upgrade replay, both public package streams and final
immutability checks. The historical64 frozen reader cannot accept65 by changing
a caller label. Their review specifications, like the publisher pin, remain
unfilled until the actual immutable inputs exist.

## Validation commands

```text
python -B -m unittest discover -s tools -p 'test_mouse665_windows_*.py' -v
python -B tools/mouse665-windows-publish.py check-pin
```

The second command must fail before any network operation while the pin is
NOT_READY. No remote branch, workflow run, release or feed is created by this
preparation.
