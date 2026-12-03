# Mouse 6.0.58 publication contract

## Current status

This is an inactive publication scaffold. Both checked-in pins have `template: true`; new source, job, artifact and package identities are deliberately empty. They are not release evidence. No signing, publication, feed update or workflow dispatch was performed while preparing these files.

Use only the final accepted **successful** Android and Mac source workflows on the **same exact OSMINOG source commit**. Earlier failed attempts are not an acceptable substitute, even if selected jobs passed. The source branches are `mouse/port58-android-mac`; the publisher branch is `mouse/publish58-android-mac` in `jeep-jim/OSMINOG-Releases`.

The source workflows are `.github/workflows/mouse-android-home58.yml` and `.github/workflows/mouse-macos-port58.yml`. Publisher workflows have narrow push triggers only for their own workflow and pin on the publisher branch, plus manual dispatch. Templates prevent the signing and publication jobs from running. The push path supports a new branch without first installing workflow definitions on main: [GitHub documents that manual dispatch requires the workflow on the default branch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

## Execution order

1. Review both final source packages, their raw evidence, source workflow SHA256, successful run/attempt, exact jobs and artifact ZIP bytes. Activate the Android source pin first; keep Android `macosPublished` and `signedPreflight` null and keep the Mac pin inactive until step 4. With no publication anchors, the Android publication workflow explicitly skips its writing job.
2. Run **prepare-mouse658-android-home.yml**. This job has `contents: read` and `actions: read`. Only its signing step receives `OSMINOG_ANDROID_SIGNING_BUNDLE_B64`. It verifies exact source artifacts, signs without rebuilding, runs the signed release on API35, installs actual public production57 in a separate clean AVD, updates with the exact signed58, and seals the raw evidence. It performs no release/feed mutation.
3. Download and review the completed successful `mouse-home58-signed-preflight-{attempt}` artifact. Record its exact preparer commit, workflow bytes, run, attempt, signing job, artifact ID/name/size/SHA256, and **every member's size and SHA256**. A failed run or an artifact uploaded by an `always()` failure step is not accepted.
4. Activate the reviewed Mac pin in a separate commit to run **publish-mouse658-macos.yml**. It independently revalidates the exact source package and raw native receipts, repeats installation/native gates on a separate Mac runner, publishes the Mac release, reads every public release asset in full, advances only the Mac feed, and verifies the public website's exact DMG bytes, HEAD and ranges.
5. After that entire Mac workflow and its `website` job succeed, fill Android `macosPublished` and `signedPreflight`. These are the **only two fields** that may change from the pin used for signing. Source identities, artifacts, predecessor, signer, notes and acceptance scope remain byte-equivalent JSON values.
6. The final Android pin commit runs **publish-mouse658-android-home.yml**; its signing preparation workflow explicitly skips because publication anchors are present. Publication restores the exact completed signed preflight ZIP, checks every member, revalidates actual signed bytes with apksigner/aapt2 and compares APK entries with the pinned unsigned payload, rereads the raw upgrade proof, then verifies the pinned successful Mac website artifact and a current full anonymous website DMG GET. It does not re-sign, rebuild or repeat emulator setup.
7. It publishes the four immutable Android assets, reads all four publicly in full, advances only the reviewed Android57 feed, then independently verifies the website APK stream, HEAD and prefix/suffix ranges. Both website jobs preserve separate raw evidence and receipts.

This sequence prepares the slow Android signature/emulator work before Mac becomes public. The public order remains **Mac first, Android second**. Windows56 and Linux42 receive neither builds nor release/feed changes in these workflows.

## Pins required from actual accepted evidence

### Mac source pin: `mouse658-macos-pin.json`

| Field | Required evidence |
| --- | --- |
| `source`, `run`, `attempt`, `workflowSha256` | Exact successful Mac source run and source workflow bytes |
| `jobs` | Exact IDs for public-readiness, Port UI, retained Android companion53, actual Android53 native/52 upgrade, Mac arm64 |
| `artifacts` | Exact API ID/name/job, archive byte count and SHA256 for Mac candidate, Mac proof and retained Android proof |
| `files.macos` | Exact DMG, ZIP, mouse-build.json and SHA256SUMS.txt byte identities |
| `changes` | Reviewed visible release notes frozen before publication |

Mac evidence is reread using `tools/mouse658-native.py` and `tools/mouse658-bind.py` from the exact source checkout. This binds current source fingerprints, including the native input bridge, installed Flash acceptance, Port58's seven source UI cases, retained native groups and actual Mac52/55/56→58 update/profile scenarios. A source pass boolean alone does not authorize publication.

### Android source pin: `mouse658-android-pin.json`

| Field | Required evidence |
| --- | --- |
| `source`, `run`, `attempt`, `workflowSha256` | Exact successful Android source workflow on the same commit as Mac |
| `debugApkSha256` | Debug APK actually exercised by the pinned source native job |
| `artifacts.unsigned` | Exact job/API artifact/ZIP bytes and all four unsigned members |
| `artifacts.native` | Exact job/API artifact/ZIP bytes and every raw member |
| `existingFeed` | Already fixed to the actual signed Android57 feed; do not replace merely to bypass an advanced feed |
| `upgradeBaseline` | Already fixed to actual public signed Android57 bytes and signer |
| `changes` | Reviewed visible release notes, frozen before signing |
| `macosPublished`, `signedPreflight` | Null for signing preparation; exact completed publication/preparation anchors for publication |

The Android native reader retains navigation/private sessions, reference layout, Flash transfer/durability/process death/background, native Home sharing, credentials, web files and actual Settings updater gates. It adds the exact five Port integration tests and independently checks all eleven Port setup/cancellation/diagnostics/Mouse launcher raw JSON/XML/PNG members. The isolated source updater is **658→659**; the separate production signature gate is **657→658**. These are different tests.

### Signed preparation anchor: `signedPreflight`

Required keys: `schema`, `publisher`, `workflowSha256`, `run`, `attempt`, `job`, `artifact`. The schema is `mouse-home58-signed-preflight-anchor/v2`; the earlier redundant-binary archive format is not accepted.

`artifact` has `id`, `name`, `size`, `sha256`, `files`; `files` maps **every** safe ZIP member to `{size, sha256}`. Expected workflow: `.github/workflows/prepare-mouse658-android-home.yml`; expected job: `Sign and verify production57 to Mouse58` on `ubuntu-22.04`; expected artifact: `mouse-home58-signed-preflight-{attempt}`. The complete archive must be **smaller than 536870912 bytes**. A final read-only artifact API check runs **after upload** and fails the preparation job if the actual archive exceeds that review bound. Publication requires the complete successful preparation run, including this final step.

The signing pin remains unchanged as `reviewed-pin.json`. The final publication pin is a separate `publication-pin.json`. `signed-preflight.json` uses `mouse-home58-signed-preflight/v2` and records preparation only (`published: false`, `feedAdvanced: false`), source-pin digest, exact candidate, baseline, preparer identity and raw member map. Publication does not rewrite that receipt.

The **only omitted archive member** is `input/unsigned/Mouse-Home-6.0.58-Android-unsigned.apk`, whose bytes already belong to the separately pinned successful source unsigned artifact. All three unsigned metadata files, all native/raw upgrade evidence and the complete signed APK remain in the preflight archive. The receipt's `omittedSourceBinary` records its exact path, source repository/commit/run/attempt, source artifact job/ID/ZIP size/SHA256 and original APK member size/SHA256. That reference must equal the unchanged source pin; a different omitted path, any other missing source member, or an added source member is rejected.

Restore first checks the entire preflight ZIP/member map and receipt, with the omitted APK required to be absent. It revalidates source provenance, downloads the **full** pinned unsigned source ZIP separately (also below the review bound), and checks its archive SHA256 and every member through the existing exact extractor. The three source metadata files must match the sealed copies byte-for-byte. Only then is the original APK copied to a new exclusive path; the complete source member map and the unchanged unsigned-to-signed APK payload/signature/actual57→58 acceptance gates run again. `preflight-origin.json` preserves both the preparation artifact binding and the independently restored unsigned-source provenance. No existing source evidence is overwritten or regenerated.

### Completed Mac anchor: `macosPublished`

Required keys: `publisher`, `source`, `sourceRun`, `sourceAttempt`, `releaseId`, `feedBlob`, `package`, `releaseSnapshotSHA256`, `publicationReceiptSHA256`, `website`.

`package` has exact DMG `size` and `sha256`. `website` contains its successful run/attempt/job and artifact `{id, name, size, sha256}`; expected artifact name is `mouse58-website-{attempt}`. The reader checks actual successful job provenance, exact website result/receipt, unchanged release assets, current feed and a fresh full website DMG read. A tag name or version string alone is insufficient.

## Fixed production Android identity and data boundary

- Application ID: `black.mouse.home`.
- Production signer SHA256: `d0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf`.
- Baseline: `Mouse-Home-6.0.57-Android.apk`, 269949425 bytes, SHA256 `dafd6ed5dda51a98b0077dd6bce82903e715ca5daf1df870ae2ae2756603e3d2`.
- Baseline feed blob: `729f61055fd91ab5e47604d0693bf56cd8f54cf2`; 1284 bytes; SHA256 `f7409e3d81bd784ff881a3d5fd05046dff0fd70ab55aceeec40c63ceee3eabc2`.

The signer is enforced in the publisher, immutable baseline, reviewed feed and signature reports. Both baseline and candidate must independently pass apksigner certificate verification; signed and unsigned candidate payload entries must be identical.

The real overinstall uses `adb install --no-streaming -r` in an isolated owned AVD. It does not uninstall, clear app data, export/modify encrypted storage or use `run-as`. It retains the sandbox and UID, then checks the real two window IDs/URLs, bookmark, language, dark theme, completed welcome, cookie, localStorage and replacement process via UI/HTTP observations. The fixture stops writing state before installation; readback cannot recreate missing browser data. This is evidence for those named state fields, not a claim that every vault entry or physical device has been exercised.

## Branding and protected publication state

New Android display labels and release/website title are **Mouse** / **Mouse · Android**. aapt2 must report `Mouse` for every application-label record; ru/en website cards reject the old `Дом Мауса` / `Mouse Home` aliases. Compatibility package IDs, historical tags and filenames such as `Mouse-Home-6.0.58-Android.apk` remain unchanged. Functional Home/Дом names are not the application display brand.

Mac publication protects the current Android57, Windows56 and Linux42 feed blobs and historical release asset snapshots. Android publication preserves every other tree leaf, including the newly published Mac58 and existing Windows56/Linux42. Feed writes use an exact predecessor, canonical Git tree identities and a non-force main update. DELETE is not supported by either publisher API wrapper.

Existing reference-layout schemas/captures keep their **home57** names because that Android layout remains the acceptance baseline. The API35 unknown-sources XML is a historical read-only reference; test label substitutions are explicitly synthetic and are never promoted as production evidence.

## Failure handling

Immutable new tags must be absent before publication. A partial publish is not an instruction to rerun the complete publisher. Preserve its failed receipt, feed intent and raw observations, inspect actual release/feed state, and prepare a separate read-only reconciliation if necessary. Do not delete an existing draft/release, replace old assets, force-reset main or relabel the original failed run as successful.

Every receipt keeps `physicalPhoneVerified: false` and `fullAcceptance: false`. These CI gates do not prove the user's TECNO KL4 permissions, remote NAT reachability or real network throughput.

## Local contract checks

From the publisher repository:

```sh
python3 -B -m unittest discover -s tools -p 'test_mouse658_*.py' -v
```

The tests use synthetic local data and refusal cases. They do not sign, download production packages, dispatch CI or publish. Live signatures, OS UI and public bytes remain authoritative workflow gates after actual pins are reviewed.

Historical implementation references: Mac56 publisher `142f7818529d37ce06d75cb6d41cf2ffbee9ea82`, Mac website verifier `bb9f58fbff294f34a6c3aa4baac8784af6a99308`, Android57 publisher `6b0fd3f8c773a4bd39579fd2de7438795cd55125`, Android57 reconciliation `507183adde5fefcacb0274762d3d46fc063c0080`. These new files do not modify those implementations or their evidence.
