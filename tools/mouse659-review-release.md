# Mouse 6.0.59 and Mouse TV 1.0.1 publication handoff

The working publisher pins are inactive until the final source commit and its CI
artifacts are accepted. Earlier source and signed-preflight artifacts for the
superseded Port interface must not be reused. The last published versions are the
exact 6.0.58 Mac/phone and TV 1.0.0 baselines already recorded in the publishers.

The accepted-source branch is exactly `mouse/home-avatar-collection`; the
publisher destination remains `mouse/publish59-tv-only`. All four source runs
must belong to the final accepted source SHA after the avatar verifier supports
separate source and publisher execution identities. This review branch does not
activate any pin or authorize publication by itself.

## Required avatar proof

The Mac source artifact must contain `mouse59-avatars`. Preparation verifies it
with the pinned source `mouse659-avatar-native.py:verify` reader. The fresh Mac
publisher installs the same DMG and repeats that exercise. Source receipts bind
execution to the source run; fresh receipts bind execution to the actual
publisher run. Both retain the accepted product source identity. No `GITHUB_*`
variable is substituted to make one identity resemble the other.

The Android native artifact requires the two exact `HomeAvatarNativeTest`
methods, `avatarTests=2`, `avatarChoiceVerified=true`, the canonical catalog and
choice JSON, and both light/dark PNG/XML captures. The unsigned production APK
must contain the exact reviewed `mouse659-avatar-catalog.json` bytes and all 30
canonical PNG hashes. Signing still verifies every APK payload entry. The actual
signed APK exercise selects an avatar, enters Television through the visible Port
chooser, force-stops the app, verifies the restored choice, and refuses a locked
rare preset. All new signed evidence is sealed with the existing preparation
artifact before either later phone publication anchor is added.

Both publishers run the exact reviewed public probe with
`--require-ready --require-connections --require-avatars`. Public receipts retain
the pinned issuer, `avatarPresetsRequired=true`, `identity.avatarPresetsReady=true`,
and zero account/room/file mutations. This is a capability check; it does not
register live accounts or grant rare characters.

## Capture source evidence once

For each accepted source run, save the complete raw GitHub REST JSON objects as
`run.json`, `jobs.json`, and `artifacts.json` in a separate directory. Use the
attempt-specific run and jobs endpoints, and retain `total_count` plus all list
members if pagination is necessary:

```text
repos/jeep-jim/OSMINOG/actions/runs/{run}/attempts/{attempt}
repos/jeep-jim/OSMINOG/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100
repos/jeep-jim/OSMINOG/actions/runs/{run}/artifacts?per_page=100
```

Download the selected artifact ZIP bytes and name each local file `{id}.zip`.
The offline review helper checks the run, source SHA, branch, repository, job,
attempt, artifact timestamps, archive digest, size, every member name, and every
member digest. It reuses the production structural validators where they can run
before later publication anchors exist. It only writes an inactive draft outside
the live `tools` directory. Production publication still independently re-fetches
provenance and checks the raw native receipts.

The accepted source run may use the workflow's declared `push` or
`workflow_dispatch` event. A manual run must still use the exact reviewed source
SHA and branch, unchanged workflow bytes, complete successful jobs, and artifacts
created inside those exact job attempts. Other workflow events are refused.

```bash
python3 -B tools/mouse659-review-source-pins.py \
  --kind macos --source ACCEPTED_SOURCE_SHA \
  --checkout /path/to/OSMINOG --bundle /path/to/evidence/macos \
  --output /path/to/drafts/mouse659-macos-pin.json
```

Use `--kind android`, `--kind tv`, and `--kind cross` with their own bundle
directories. The cross result is the standalone object eventually placed in the
TV pin's `cross` field. Its source identity is checked against `--source` even
though the final cross subobject has no separate source field.

| Kind | Source workflow | Selected artifacts |
| --- | --- | --- |
| Mac | `mouse-macos-tv59.yml` | `mouse59-macos-arm64-candidate`, `mouse59-macos-arm64-verification-{attempt}` |
| Phone | `mouse-android-home59.yml` | `mouse-home59-unsigned`, `mouse-home59-native-{attempt}` |
| TV | `mouse-tv-port59.yml` | `mouse-tv101-candidate`, `mouse-tv101-native-{attempt}` |
| Two apps | `mouse-tv-cross59.yml` | `mouse659-tv101-cross-{attempt}` |

The phone debug APK digest comes from its exact successful native receipt. The TV
publisher compares that digest with the actual phone APK installed in the two-app
run, and compares both TV app and instrumentation digests with the TV candidate.
The two-app receipt must now prove an actually configured, locked secure keyguard
as well as the independently observed sleeping display. It must retain those
sleep-time observations, genuine system unlock, subsequent reconnection and real
TV pause/play. Earlier display-off-only receipts are refused even when successful.

## Activate the reviewed Mac and phone preparation pins

After reviewing their drafts, copy only the accepted content to the corresponding
live pin files. Set the Mac `template` to `false`. For the phone, set `template`
to `false`, `enabled` and `readiness` to `true`, while leaving both later anchors
`null`. Run the existing `configure` checks before committing.

The Mac publisher and phone signed preparation can run in parallel. The phone
preparation only signs and verifies the exact immutable unsigned APK, verifies
the real signed 6.0.58 to 6.0.59 update, and seals the signed candidate. It does
not advance a feed or publish a release. Once the phone is sealed, **do not change
any phone source-pin field**, including notes or readiness flags. Only the two
later anchors may be added; the final publisher rejects any other difference.

Mac publication repeats the installed-app native checks and actual 6.0.58
upgrade on a new Mac runner. Its public feed and complete same-origin website
installer must then pass the independent `website` job.

## Bind completed Mac delivery

Build `macosPublished` only from the successful Mac publisher run, its exact
`receipt.json`, current release/tag REST records, and the successful website
artifact. The existing `validate_macos_publication_pin` and
`verify_macos_website_result` functions validate the resulting closed object.

| Anchor field | Evidence source |
| --- | --- |
| `publisher` | Successful Mac run `head_sha`, equal to publication receipt `publisher` |
| `source`, `sourceRun`, `sourceAttempt` | Exact accepted source identities in the publication receipt |
| `releaseId` | `receipt.releases.macos.id`, equal to the public release REST ID |
| `feedBlob` | `receipt.registryAfter.blobs["channels/mouse/macos-arm64.json"]` |
| `package` | Exact `size` and `sha256` of the Mac DMG in `receipt.pin.files.macos` |
| `publicationReceiptSHA256` | SHA-256 of the unmodified downloaded `receipt.json` bytes |
| `releaseSnapshotSHA256` | Existing helper `json_sha(release_snapshot(tag, publisher))`; canonical snapshot includes the immutable tag object and sorted public asset identities |
| `website.run/attempt/job` | Exact successful Mac publisher run and `website` job |
| `website.artifact` | REST ID/name/size/digest and downloaded ZIP hash for `mouse59-website-{attempt}` |

The website artifact's `public-downloads.json` must bind the exact publication
receipt hash, publisher run, and complete same-domain DMG bytes. Neither a tag
alone nor a skipped website job supplies this anchor. The publisher independently
rechecks the current public release, feed, website metadata, full download, HEAD,
and Range response before allowing the phone or TV publication.

## Publish TV, then the already sealed phone

Fill the TV pin with its accepted source and cross drafts and the completed Mac
anchor, set `template=false`, and run its existing `configure` check. TV signing
uses the existing Android key. Its signed release instrumentation first seeds
real preferences, file bytes, and a persistent WebView cookie inside the actual
published TV 1.0.0 APK, then checks them after `adb install -r` of the exact signed
1.0.1 APK. The normal eight native TV cases run afterward. Only then may the
independent TV feed and website advance. The source/cross evidence remains
truthfully marked as emulator evidence.

For the phone `signedPreflight` anchor, save the successful preparation run/job
and artifact metadata and fully download `mouse-home59-signed-preflight-{attempt}`.
Pin its ZIP identity plus every member's size and SHA-256. Use the exact
preparation commit and SHA-256 of its
`.github/workflows/prepare-mouse659-android-home.yml` bytes. The existing
`mouse659-android-preflight.py:validate_anchor` checks the closed anchor schema;
`verify_receipt` checks the sealed source pin, signed APK, raw evidence, and
production upgrade. The unsigned APK is deliberately omitted from this ZIP and
remains bound to the complete original source ZIP.

After TV delivery succeeds, add the completed Mac and signed-preflight anchors
to the unchanged phone source pin. The phone publisher restores the previously
sealed signed APK and evidence; it does not rebuild or sign a replacement. Its
final job publishes those exact bytes and advances only the phone feed. The
separate website job verifies the public phone download. Do not treat skipped
publication jobs as completion.

The phone publisher also requires the separate
`tools/mouse659-android-tv-publication.json` anchor. It remains `template=true`
until the TV signing/publication job, including its website step, completes.
This anchor is outside the sealed phone source pin; it adds no exception to
`source_pin()` and cannot change the prepared APK or its evidence.

| TV anchor field | Evidence to review |
| --- | --- |
| `source` | Same final source SHA as Mac, phone, TV and cross |
| `publisher`, `run`, `attempt`, `job` | Exact successful `publish-mouse-tv101.yml` execution and `Sign, install and publish exact Mouse TV APK` job |
| `workflowSha256` | Exact workflow bytes at that TV publisher commit |
| `artifact` | ID/name/size/SHA-256 of the downloaded `mouse-tv101-publisher-{attempt}` ZIP |
| `publicationReceiptSHA256`, `websiteReceiptSHA256` | Raw `receipt.json` and `website.json` bytes inside that ZIP |
| `package` | Signed TV APK size/SHA-256 from that publication receipt |
| `feedBlob` | Current `platforms/android/mouse-tv/latest.json` Git blob |
| `releaseSnapshotSHA256` | Mac helper `json_sha(release_snapshot(TV.TAG, publisher))`, including immutable tag and sorted asset identities |

The TV order reader checks the successful website step, exact job-attempt
artifact, Mac anchor equality, signed TV1-to2 upgrade metadata, and the cross
test's actual phone APK hash with locked-screen/unlock evidence. It rechecks the
current TV feed/release and downloads the complete same-origin website APK before
phone publication. Missing, skipped, changed or different-cohort TV proof refuses
publication even when Mac and signed phone preparation have succeeded.

## Remaining runtime gates

Local parser and refusal tests are not substitutes for the new source native
runs, signed production upgrades, publisher native runs, or public website
readbacks. Keep all pins inactive until their required real run identities and
bytes exist. If a publication has already created its release or advanced its
feed before a later failure, inspect the exact receipt and public state before
resuming; the existing tools refuse blind recreation of an existing release.

## Source10 preparation record — 4 December 2026

Accepted product source: `ee6a2de3dac61a6409a2b97aea9a6e386331fb60`.
Complete source runs: Mac `47309168723/1`, Android `47309168653/1`,
TV `47309168731/1`, cross `47309168634/1`. The Android native receipt and
cross run bind the same debug APK. Initial publisher commit:
`6418a5a1e74bcb2ffeb783bc2b72529911a193bb`.

Mac publisher `47313060735/1` was rejected before publication. The installed
read process returned renderer timestamps `[20546.066, 20546.066]`, which the
existing Glass guard correctly refused before its first native capture. The
cause of those equal engine timestamps is unknown; no material/compositor
failure or cause-fixed claim follows from the missing capture. Full raw evidence
and the unchanged Mac58 feed/release state were retained. One complete unchanged
attempt2 was started from the root preflight job, which also reruns every
dependent job. Source, publisher, pins, packages, assertions and deadlines stay
identical; attempt1 remains rejected. A later success must supply its own fresh
native, upgrade and public delivery evidence.

Android preparation `47313059591/1` also remains rejected and unsealed. Its
actual signed59 install, avatar selection, process death and restored-choice
checks passed. The production58-to59 exercise then encountered the new first
avatar offer and incorrectly waited directly for `home_address`. The retained
actual PNG/XML show the restored owned page behind `avatar_picker`, enabled
`avatar_skip`, and disabled `avatar_choose`. This is a missing fixture action;
the failed preparation is not accepted as a completed upgrade or a sealed APK.
The scoped correction observes that offer, performs its real Skip action and
requires Home with no picker inside the original single60-second post-launch
budget, retaining all subsequent production58 preservation checks. Preparation
must run fully again from the same frozen unsigned APK and existing signer;
only a complete newly sealed candidate may supply a later publication anchor.

## Published Mac with an unfinished website check

Mac run `47313060735/2` completed preflight, prepare, fresh installed Mac and
publication successfully. Release `469005265`, its tag at publisher `6418a5a1`,
and the Mac59 feed were already public when the website job failed. That failure
was a socket connection timeout for the first HTML page; the saved result has
`pages: []`, `pass: false`, and no installer GET. The cause of the failed network
connection is not established. The complete original attempt remains failed.

The separate `verify-mouse659-macos-website.yml` continuation has only read
permissions. Its closed pin identifies all five original jobs and all four
attempt2 archives, including the failed website evidence. It checks the exact
original publisher checkout, repeats the source/fresh/avatar/upgrade portable
readers, and executes the original website verifier without changing its bytes,
network limits or content checks. Original publication arguments remain
`6418a5a1 / 47313060735 / 2`; actual new workflow identity is recorded separately,
without environment overrides. The published registry and release snapshot must
match before and after the complete website verification.

The legacy Mac anchor still requires its original whole workflow to succeed.
The explicit continuation variant additionally binds a distinct, wholly
successful verifier workflow and its complete artifact to the original failed
attempt with four successful publication stages. It cannot relabel that old run
as successful, replace native evidence, rebuild a package or publish anything.
TV activation still requires a completed and independently reviewed website
result. The reviewed continuation pin is not itself website acceptance.

The full Android preparation `47317010357/1` at publisher `e403d9cd` succeeded.
Its sealed archive is `15831039682`, 292102258 bytes, SHA-256
`acbe1726e438e82100601547923ad91e81fc0cf282706aea3672202db9d97400`.
The signed APK is 272303425 bytes, SHA-256
`e150fc6ea3d6b983444237f0c328f8224dd70db6f6aa8eb878f033ce19b4ad2c`.
The real production58-to59 upgrade completed, including one actual Skip action
and restored Home capture at 13.825 seconds within the original60-second budget.
All old profile-preservation checks passed. This accepted seal belongs to the
new preparation; the failed and unsealed `47313059591/1` is not reused as proof.
Phone publication remains ordered after accepted Mac and TV website evidence.

Continuation `47320333253/1` at `7186b962` completed every website check, but its
uploaded proof archive failed the independent consumer: the upload action's
default hidden-file exclusion omitted the pinned original `.github/workflows`
file. That archive is not an accepted Mac anchor. The narrow correction includes
hidden files only within this workflow's isolated proof output and reruns the
read-only continuation; the original verifier, pin, installer and all consumer
requirements remain unchanged. The earlier incomplete archive is retained.
