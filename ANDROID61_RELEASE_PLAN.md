# Android-only Mouse 6.0.61 release preparation

Status: **disabled preparation scaffold**. No release ref, workflow dispatch, signing,
tag, asset, feed, Mac package or website has been changed by this preparation.
Unknown source/run/artifact identities are JSON `null` in both pin templates.

## Immutable starting points

| Object | Exact identity |
| --- | --- |
| Public Releases main used by this checkout | `ebcfb80f0705cb03d8c39f350c3cdde8ad923a22` |
| Complete base Git tree | `c70202fcd18ecef9e88266b379a5cd0d05a280eb` |
| Reviewed Android60 publisher used as source for the new versioned readers | `3af094d1eb6e6a0fa9ac95f3a0e77f05c0da7f31` |
| Production Android channel | `channels/mouse/home-android.json` |
| Original channel Git blob | `c03444ff7b75ed7a9b0a87ab64681476e5d55c3f` |
| Original channel bytes | 1,671 bytes; SHA-256 `8bd39a2a366e2070107119bfd7a708a3aceaaab6c2c157a984248402af4bd56a` |
| Required installed upgrade baseline | `black.mouse.home`, version `6.0.60`, code `660` |
| Required candidate | `black.mouse.home`, version `6.0.61`, code `661` |
| Existing production signer | `d0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf` |
| Original signed660 APK | 272,282,490 bytes; SHA-256 `42a08d783efc79c2a112636ef6b139391b21aa82dde0034faa16c39944c2394a` |

The baseline APK is the already verified public asset:
`https://github.com/jeep-jim/OSMINOG-Releases/releases/download/mouse-home-android-v6.0.60/Mouse-Home-6.0.60-Android.apk`.
These facts were read from the exact public-main channel; the new release has
not been assigned an invented APK digest or CI identity.

## Scope and preserved gates

The latest owner instruction requests Android changes. The new pin has closed
schema `mouse-home-android61-pin/v1` and `scope: android-only`. It has one later
publication anchor, `signedPreflight`. It neither imports the Mac publisher nor
requires a new Mac build, a new Mac publication or equality with Mac60's source
commit. The historical60 source, workflows, anchors and reports are unchanged.

The publisher still validates every complete successful source workflow and its
exact attempts, runner labels, workflow bytes, artifact timestamps, archive
digests, complete member maps and CRCs. The new source branch/workflow are
`mouse/android61-figma-home` and `.github/workflows/mouse-android-home61.yml`.
The three source artifacts are:

| Pin key | Artifact name | Owning job | Additional evidence |
| --- | --- | --- | --- |
| `unsigned` | `mouse-home61-unsigned` | `Android Mouse source, filters, vault and APK` on Ubuntu24.04 | Exactly five package/manifest/checksum files |
| `native` | `mouse-home61-native-{attempt}` | `Actual Android TV controller and retained Home` on Ubuntu22.04 | Every native log/raw proof/capture, including new owner layout, page boundaries and phone-remote text contrast |
| `flashLayout` | `mouse-home61-flash-layout-{attempt}` | The same successful build job as `unsigned` | Complete real-Chromium JSON and log; eight viewport/theme/text cases; original60 regression; rendered CSS hash must equal the unsigned APK's packaged CSS |

Retained credentials, file-only Flash, durable transfers, force-stop restoration,
avatar choice and privacy, retired phone-control exclusion, SDK image and IME,
HTTPS favicon, actual screenshot pixels, system icons, password visibility and
mode-clear, language selection, profile preservation, TV sender fixture and
Settings updater gates remain required. Historical fixture basenames such as
`home57-*`, `home59-tv-*` and `home60-surface-files.json` are retained because the
actual source tests still write them. They are not release-version claims.

Android61 additionally requires the original Figma owner proof, twelve measured
portrait/landscape page-boundary cases including two real IME reductions and
restorations, and twelve independently decoded light/dark phone-remote text
captures. The search gate replays the original source reader against the actual
native JSON and both independently decoded screenshots: twelve provider logos,
eleven deterministic suggestion adapters, original query/provider/focus/privacy
boundaries and real native dispatch. Yahoo! JAPAN explicitly has no remote
suggestion adapter; manual search remains tested. The report retains
`searchLiveProviderAvailabilityVerified: false`, since fixture transport does not
establish live service availability. The exact reader and native contract have
completed independent static peer review. Both pins remain disabled pending
actual complete source acceptance.

The platform helper's exact AVD allowlist names `mouse-home60-source`,
`mouse-home60-signed` and `mouse-home60-upgrade` remain unchanged. The app version,
installed package dump, artifact names and upgrade receipts independently bind
the actual661 candidate; an AVD name is not used as a version assertion.

## Source11 software-renderer configuration: actual validation pending

Source11 and both signed-preparation emulators use `-gpu software`, the current
[documented software-backend selector](https://developer.android.com/studio/run/emulator-acceleration).
The [36.4.9 release notes](https://developer.android.com/studio/releases/emulator)
introduced this selector; `swiftshader_indirect` is deprecated. This configuration
change is not a demonstrated repair of the Source9/10 VM availability failures.
API36, default/x86_64, Pixel6, KVM, wipe/no-snapshot and all native gates remain
unchanged. The final publication workflow runs no emulator and stays byte-identical.
Source11 must still pass its actual complete source/native run and independent raw
review before either pin can be enabled; no Source11 identities or acceptance are
inferred here. Both pin templates remain disabled, and the current suite remains
105 tests. The actual selected rendering backends must be read from the new run.

## Stages and activation conditions

1. **Source acceptance.** Obtain the actual completed661 source run and every job
   from the same attempt. Download all three complete ZIPs, verify their API
   size/digest and every member, replay the original/versioned raw readers and
   inspect the owned screenshots. A failed, skipped, mixed-attempt or incomplete
   source run must leave both release pins disabled.
2. **Reviewed preparation pin.** Fill only observed identities and full maps in
   `tools/mouse661-android-prepare-pin.json`; the signed anchor remains `null`.
   Re-read fresh public main and the exact660 channel. Review the concrete new
   tree and tests, then enable only preparation. The final publication pin stays
   disabled. Planned isolated release branch: `mouse/publish61-android`.
3. **Signed preparation.** `prepare-mouse661-android-home.yml` replays source gates,
   verifies unsigned package/manifest/payload and alignment, signs once using the
   existing CI credential, checks the actual production certificate, installs
   the signed661 APK on the owned emulator, and verifies signed welcome/avatar/
   Home/TV behavior. A separate fresh owned emulator installs the exact public660
   APK, creates real browser state, then performs `adb install -r` of this same661
   APK. The raw660→661 gate verifies unchanged application UID, replacement
   process, two window IDs and URLs, bookmark, theme, language, cookie,
   localStorage and completed onboarding. It does not write private production
   app files to manufacture preservation.
4. **Complete sealed-candidate review.** Require whole preparation success.
   Download the actual complete signed-preflight artifact, verify its complete
   map and original receipt, restore the one intentionally omitted unsigned APK
   from its exact original source ZIP, and re-run signature/alignment/manifest/
   payload and raw signed/upgrade readers. Derive `signedPreflight` only from
   those actual reviewed bytes and API identities. No second signing or rebuild
   is allowed. `source_pin(final)` must exactly equal `source_pin(preparation)`.
5. **Final Android publication.** Enable the separate final pin only after the
   complete sealed review. `publish-mouse661-android-home.yml` restores that exact
   candidate and original unsigned reference, re-verifies all source/native and
   signing/upgrade evidence, requires the immutable61 tag/release to be unused,
   uploads an exact draft asset set, reads it back, publishes, and performs full
   anonymous GET of every asset. Feed advancement uses a fresh-main parent and
   non-force compare-and-swap. The complete tree before/after must have exactly
   one changed leaf, `channels/mouse/home-android.json`; all Mac, Windows, Linux,
   TV, site, source and historical asset leaves must remain byte-identical.
6. **Independent website/public-byte review.** Require all three final jobs and
   the whole publication workflow to succeed. The website job consumes the
   actual publication artifact ID, waits for the exact catalog, verifies current
   feed/tag/release/checksum identity, downloads the entire661 APK once from the
   same-domain public download URL, and checks HEAD plus first/last ranges with
   no redirect. It preserves desktop/optional-TV records and downloads no desktop
   installer. Review the complete final publisher/website artifacts and raw
   public responses before declaring delivery complete.

## New files and immutable dependencies

New workflow files are `prepare-mouse661-android-home.yml` and
`publish-mouse661-android-home.yml`. New Android readers use the
`mouse661-android-*` prefix. The independent boundary and phone-remote contrast
and search readers are byte copies of their actual61 source helpers. The only historical
shared helpers copied into this public-main checkout are the exact reviewed
`home60-android-platform.py`, `mouse660-avatar-evidence.py` and
`mouse660-avatar-catalog.json`; their bytes remain unchanged.

The final publisher contains no signing step or secret reference. Signing
credentials are only available to the reviewed preparation signing step, after
the disabled-template gate and source verification. This local preparation has
not read or printed signing credentials.

## Exact preparation-pin inputs after source acceptance

Only `tools/mouse661-android-prepare-pin.json` becomes active at that stage.
The final publication pin remains disabled and no signed anchor exists yet.

| Pin field | Required observed value |
| --- | --- |
| `source` | Exact 40-character product commit from the fully accepted Android61 source run |
| `run`, `attempt` | Actual positive integer run ID and one completed successful attempt shared by build and native jobs |
| `workflowSha256` | SHA-256 of the exact `.github/workflows/mouse-android-home61.yml` bytes at that product commit |
| `debugApkSha256` | Actual source-bound native receipt's `apkSha256`; this identifies the exercised debug APK, separately from the unsigned release APK |
| `artifacts.unsigned` | Exact actual `mouse-home61-unsigned` artifact identity and complete five-member map |
| `artifacts.native` | Exact actual `mouse-home61-native-{attempt}` identity and complete member map, with all raw readers and owned captures accepted |
| `artifacts.flashLayout` | Exact actual `mouse-home61-flash-layout-{attempt}` identity and complete two-member map; its CSS hash must match the packaged unsigned APK |

Each artifact object has exactly `job`, `id`, `size`, `sha256`, `files`.
`size` and `sha256` bind the entire downloaded ZIP and must equal the API size
and digest. `files` maps every safe archive member name to exactly
`{"size": <actual uncompressed bytes>, "sha256": <actual full member digest>}`;
every member CRC is checked. The unsigned and Flash artifacts share the actual
build job; all three artifact IDs are distinct and the native job is separate.

After those values pass review, set only `template: false`, `enabled: true`,
`readiness: true` in the preparation pin. Keep `signedPreflight: null`,
`physicalPhoneVerified: false` and `fullAcceptance: false`. Preserve the reviewed
schema, Android-only scope, version, release notes, production660 upgrade
baseline and exact660 predecessor-feed pin. Re-read fresh Releases main and the
original feed before creating the preparation branch; a changed predecessor
requires review rather than silently replacing the pinned bytes.

## Verification limits

The exact workflow test command initially completed **95 focused tests** successfully in
33.537 seconds. It covers the versioned glass/boundary/TV/search readers,
source/job/artifact refusal, package manifest and signing-certificate identity,
preparation/publication phase separation, three-source-artifact sealing,
original660 feed preservation and non-force compare-and-swap, and the website's
single full download/range/hash/no-redirect boundaries. All mutation and
transport tests use explicit local fixtures or fake API objects.

Peer review then found two Flash-reader refusal gaps: a false non-overlap flag
could contradict the measured coordinates, and a boolean scale could compare
equal to numeric 1. Both are corrected with numeric geometry and strict types.
Only the affected `RendererProof` class was re-run: **6 tests passed** in
0.025 seconds, including two new refusal cases. The full suite was not repeated.
The independently reviewed suite contained 97 tests after those corrections.

A later activation review found that one refusal test read both actual pin files
and required them to remain disabled forever. That would reject the intended
reviewed preparation and final publication stages before their phase checks.
The new regression first reproduced both failures using explicit in-memory
`prepare-active` and `final-active` snapshots. The test now builds a separate
copied disabled refusal fixture; actual committed pins are never reset or edited
by the suite. All production helpers, workflows, source readers and phase gates
remain byte-identical. The affected `AndroidOnlyPins` class passed **10 tests**
in 0.224 seconds with external API/download/command calls refused. Other original
test functions are AST-identical. The complete suite then contained **98 tests**; the real workflow run remains
required before the signed job starts.

Source7 physically bounds the Gecko Surface to the document before permanent
chrome. Only the new61 boundary/glass readers and their fixtures were updated:
Surface must equal the document, the outer host remains full-sized, and the
real surface edge supplies the backdrop. All twelve boundary cases, two IME
cycles, taps, blur/contrast thresholds and privacy guards remain required.
The four changed reader/test files passed **43 focused cases** (19 boundary,
24 glass) in 11.254 seconds; eight source/release parity cases passed. The
complete suite then contained **102 tests**. The full suite was not re-run
locally; the actual preparation workflow must pass before signing.

Source8 requires an explicit integer `ime.swipes` in 0..10 for the real bounded
scroll after keyboard restoration. The unchanged strict geometry, same-session,
full-control, click-counter and final document-end conditions remain required.
The source boundary reader and its tests were copied byte-for-byte after their
22-case focused PASS and independent static review. Release collection finds
**105 tests**, including the three added boundary cases; no full local rerun
was performed. Source7 failed its full native run, so both pins remain disabled.

Both workflow YAML files parsed successfully. All 19 shell/script blocks passed
`bash -n`, all 3 embedded Python blocks parsed, and declared job dependencies and
output references resolved. Executing only the two actual disabled-pin blocks
produced `reviewed=false`; no signing, publication, artifact GET or other
workflow block was executed by that check.

Local tests use explicit synthetic reader/refusal fixtures and bounded PNG
inputs; they are not Android execution, signing, a public download or physical
phone/TV acceptance. The Kotlin/native changes and all future661 run/artifact
identities remain subject to actual source CI. Both pins retain
`physicalPhoneVerified: false` and `fullAcceptance: false`.

No mutation or activation should be inferred from a local test pass or this
document. The concrete successful source and sealed-candidate evidence are
required at their respective stages above.


## Source13 follow-up: fresh signed-smoke observations

Source12 run47516278450 completed with layout and source-update observer failures;
it was not accepted for signing. Its update observer recorded a null UI root
after opening Menu. Source13 contains the product text-layout and source observer
corrections and still requires a complete successful source run.

A narrow review of the inactive signed-smoke code found a separate concrete
observation defect: it reused one remote XML filename without removing it or
checking the dump result. Its35-second waits also allowed individual default
120-second commands. The smoke now reuses the existing, unchanged production
upgrade fresh_hierarchy helper through a small adapter. Each read has a new
sequence/attempt path, removes that path before dumping, accepts only a fresh
valid hierarchy, and can retry only the helper's recognized unavailable-root
responses. The three waits pass their original absolute35-second deadlines;
commands and sleeps use the remaining time. No UI action is retried. Unknown
reader errors and stale XML fail rather than becoming a successful observation.

All signed UI actions, acceptance assertions, package/signature/payload checks,
production660-to661 preservation checks and publication/feed predicates remain
unchanged. New signed/ui-hierarchy-N.json readbacks are included in the existing
complete signed-stage member map. The upgrade helper and both pin templates
remain byte-identical.

Three focused synthetic tests passed: actual Source12 null-root response followed
by fresh XML, stale/unknown dump refusal, and a shared35-second deadline with a
second dump restricted to its remaining1.75seconds. The full workflow now
collects108 tests; it was not rerun locally. These observer fixtures are not
native APK acceptance. Both release pins remain disabled pending source and
signed-preparation acceptance.
