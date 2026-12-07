# Mouse64 Windows final report: offline input and export contract

Status: **draft contract only**. This document does not accept a source run, a publisher run or public package bytes. The accompanying JSON is a specification, not a successful report.

## Purpose and authority

The final report must connect three installed Windows instances to one exact candidate: source on windows-2022, source on windows-latest, and the fresh publisher installation on windows-latest. It must retain both actual published 6.0.56 → 6.0.64 paths for each instance: native Update-button installation and independent package replacement. The six upgrade paths are evaluated by the existing readers.

The report consumes those reader verdicts and their original evidence. It does not replace the native, upgrade, renderer, site or publication readers. The frozen Windows publisher is commit 762624b93db92a63140707c9b45e4ae121a760ce in jeep-jim/OSMINOG-Releases. The original independent publisher wrapper is verify-publisher-proofs.py from reviewer commit 66f20d316ed8c66c1ca418823a45af25b7f2eda3, SHA-256 6ed96a407d83ddf8e29cc9397a8bb6c11f6b5198b4b22eeb0c12caf087fb3651. Its helper must remain the original 23da17a5… bytes in that separate checkout.

A separate source-helper proposal, commit 9364624518456910628cab013a39a4612e72e5b9, adds only a byte export after the unchanged source acceptance gates. It must not replace the original helper imported by the frozen publisher wrapper.

## Original assembler availability

The previously frozen local generator was 32,554 bytes, SHA-256 eb73c80c152aa7d1513e4894599b94eff5e97484bb8b2a53ecfa4b2ace3ddc96. Its filesystem is unavailable.

A bounded search read four complete, untruncated Git trees:

| Repository and snapshot | Entries |
|---|---:|
| OSMINOG main at 35faf07d6f626ba9834613cd3ec5d047837bfe6e | 2,291 |
| OSMINOG Source20 tree a0fa059b2881a6991012c3d8f3d1a857adcb7d10 | 3,315 |
| OSMINOG-Releases main at 13ed6dddd0122a6454903eec72fc7d15dc5dc27a | 5,626 |
| OSMINOG-Releases reviewer at 66f20d316ed8c66c1ca418823a45af25b7f2eda3 | 5,640 |

No final Windows assembler path or blob of exactly that size was found in these trees. Unknown unreferenced objects cannot be enumerated from a SHA-256. This is a bounded negative result, not proof that no Git object anywhere contains the file. This contract is not a reconstruction of those frozen bytes.

## 1. Accept one exact source execution

Require the complete source attempt to finish successfully, with its four unique jobs and five exact archives. Read identity from the accepted pin; do not substitute the most recent run or another attempt.

| Source job key | Actual job name | Runner |
|---|---|---|
| public-readiness | Mouse64 public identity and file rendezvous readiness | ubuntu-24.04 |
| ui-contracts | Mouse64 Windows renderer and retained profile contracts | ubuntu-24.04 |
| mouse-windows-x64 | Mouse64 installed Windows x64 editing tools | windows-2022 |
| mouse-windows-x64-modern | Mouse64 installed Windows x64 modern runner | windows-latest |

The source workflow is .github/workflows/mouse-windows-ui64.yml on mouse/windows-parity64. The archive purposes are windows, windows-modern, ui-contracts, public-readiness and windows-candidate. Require exact IDs, names, job bindings, sizes, full ZIP SHA-256, every member identity, CRC, and ordinary-file/no-link rules already enforced by the accepted readers.

The normalized api-final.json has exactly the four transport keys run, jobs, artifacts and workflow. Verify the workflow content API's decoded base64 bytes against the pinned workflow hash and immutable source checkout. The source run, every job, every artifact and source-provenance.json must agree.

### Hosted versus local review

The hosted route has an additional real review execution in OSMINOG-Releases: branch mouse/review64-windows-source, workflow .github/workflows/review-mouse664-windows-source.yml, job review-source on ubuntu-24.04. Its whole attempt must succeed. Initially bind the result artifact mouse64-windows-source-review-{attempt} through exact API metadata to the actual review run/job/head/helper and independently verify the complete terminal chunk bytes and manifest. This permits review of a READY candidate without claiming that root downloaded the review-result ZIP. The later postpublication adapter actually downloads and inventories that exact pinned source-review ZIP and provides its full member map.

Hosted accepted-source.json records reviewExecution as repository, workflow, branch, sha, runId and attempt, with reviewHelper recorded separately. It does **not** create the local review's api-capsule.json or local-independent-read-only execution shape.

If the local route is actually used, retain the real a2d4cecc… helper output, its original api-capsule.json bytes and identity, and its local execution fields. Never create a synthetic capsule from hosted output or silently coerce one route into the other.

## 2. Export source bytes once while the five ZIPs are already verified

The hosted source helper exports source-readback-files.json only after every frozen acceptance, provenance and immutability gate succeeds. It contains schema 1, kind source-readback-files, the exact source binding and a files mapping.

Each mapping value contains exactly size, sha256, encoding and data. Encoding is base64. Decode to the **original file bytes**, verify size and SHA-256, then parse strict duplicate-free finite JSON when applicable. Do not serialize an already-parsed report and call its hash the original member hash.

A source binding uses {sha, runId, attempt}, with runId and attempt canonical positive decimal strings as returned by the frozen publisher's binding(pin). API IDs remain positive integers; a boolean is not an integer.

### Prepared and auxiliary files

Require these exact prepared-relative paths:

- prepared.json
- public-services.json
- macos-anchor/verified-macos.json
- proofs/ui-contracts/windows-renderer.json
- proofs/public-readiness/mouse64-public-readiness.json

prepared.json must contain pass:true, scope:windows, the exact source binding, and verified equal to accepted-source.json.verified. The Mac verified record must bind the exact accepted Mac anchor and its release snapshot. These are generated reader outputs; keep their original identities separately from source ZIP member identities.

### Both native roots

Apply the following list to both proofs/windows/mouse64-native and proofs/windows-modern/mouse64-native:

- summary.json
- authenticode.json
- package-inspection.json
- avatar/avatar-summary.json
- notebook/notebook-summary.json
- documents/summary.json
- connections/summary.json
- tools/tools-summary.json
- tools/tools64-controls.json

Each exported native file must equal the size/SHA-256 of its exact member in accepted-pin.json.artifacts[purpose].members. The member name starts with mouse64-native/; the prepared prefix proofs/{purpose}/ is not part of the ZIP member name.

### Both actual upgrade paths

Under upgrades/windows56 in each native root, require all eight original files:

1. upgrade-acceptance.json
2. mouse-637-update-button.json
3. mouse-637-update-button-native.json
4. mouse-637-update-button-profile-write.json
5. mouse-637-update-button-profile-read.json
6. mouse-637-upgrade.json
7. mouse-637-upgrade-write.json
8. mouse-637-upgrade-read.json

Also export every already-pinned ordinary JSON member strictly below that same upgrade directory. This includes dynamically named avatar-startup receipts referenced by the actual read processes. The pin supplies the allowed paths and identities; the exporter must not discover arbitrary external paths.

The aggregate acceptance is an original reader result: PASS, passed:true, actual56Upgrade:true, from 6.0.56, to 6.0.64 and platform win32. Its physicalUserDeviceVerified and publicChannelDownloadVerified remain false. Native raw reports are retained to expose the process lifecycle and profile evidence, not to manufacture a new verdict.

The source summary's upgrades field equals a one-element array containing that original acceptance result. The raw update-button/replacement envelopes must bind their write/read reports by original reportSha256 and result. Native update and referenced startup receipts must retain their original member identities.

No retained screenshots, logs or complete native ZIPs need to be downloaded again for final report assembly. Their complete member maps and the original successful reader execution remain authoritative. If a future task requires another complete native replay, this compact export is not a substitute for the full ZIP.

## 3. Bind the three native summaries correctly

The publisher's native_verify returns a compact verdict. Its summary field is the original summary.json **identity**, not the entire decoded summary object.

For each of the three instances:

- Hash the original summary bytes and require equality with verdict.summary.
- Require decoded execution, package, installed and authenticode to equal the corresponding compact verdict.
- Require schema 1, version 6.0.64, platform win32, arch x64 and status PASS.
- Bind source to the accepted source SHA/run/attempt.
- For the two source instances, execution equals source. For the fresh instance, execution equals the separate publisher SHA/run/attempt.
- Compare the exact installer, installed executable SHA-256, ASAR identity and native addon identity through the unchanged compare_installed rules.
- Bind the original aggregate upgrade acceptance to the corresponding actual56Upgrade verdict.

Source verdicts are accepted-source.verified.native.windows and windows-modern. The fresh verdict and upgrade result come from the original independent publisher wrapper and must equal publication receipt fresh.windows.native and fresh.windows.actual56Upgrade.

Use raw feature summaries only with their original member and source bindings. Do not convert an isolated feature PASS into whole-source acceptance.

## 4. Require the whole publisher and original receipts

The publisher workflow is .github/workflows/publish-mouse664-windows.yml on mouse/publish64-windows-parity. It must have exactly five successful jobs: preflight, prepare, fresh-windows, publish and website. The fresh job uses windows-latest; the other four use ubuntu-24.04.

Require all four API artifact records, with the actual publisher attempt in each name:

| Purpose | Name stem after mouse64-windows- | Job |
|---|---|---|
| prepared | publisher-prepared | prepare |
| fresh-windows | publisher-windows | fresh-windows |
| publication | publication | publish |
| website | website | website |

The independent wrapper checks metadata for all four and consumes the three canonical proof ZIPs. A second prepared ZIP download is unnecessary. Preserve its original report and exact input identities.

Publication raw export must contain the fresh native top three files, all original fresh upgrade JSON, publication/receipt.json, publication/public-services.json and website/public-downloads.json. Retain every ordinary HTML/JS/JSON member of the website artifact required by the unchanged site reader. Bind every raw record to its artifact member pin.

The publication receipt's source/sourceRun/sourceAttempt and pin must equal the accepted source. publisher/publisherRun/publisherAttempt must equal the complete publisher execution. Prepared and fresh provenance must match the actual consumed jobs and artifacts, including original digest, size, timestamps and workflow_run identity.

Require the unchanged publication booleans for fresh installation, actual56 upgrades, Windows-only activation, protected feeds/predecessors, accepted Mac64 and Mouse TV. Physical-device and fullAcceptance fields remain false.

The website result's publishedPlatforms is the exact **list** ['windows']. Its receiptSHA256 hashes the original receipt bytes. Check its actual public-feed, catalog, visible-link, script, selected-installer, final metadata and other-platform verdicts through the unchanged site reader.

## 5. Perform new public byte streams

Two independent new observations are still required after the whole publisher succeeds:

1. Anonymous full GET of the actual GitHub Windows64 release EXE browser_download_url.
2. Anonymous same-origin website HEAD, complete GET and Range verification for https://mouse.black/downloads/Mouse-Browser-6.0.64-Windows-x64.exe.

Both full streams must reach EOF and produce exactly the candidate EXE size and SHA-256. API metadata, HEAD, a source archive or a cached candidate cannot replace a full public GET. Record original request URL, measured bytes, digest, status and execution provenance; public requests carry neither Authorization nor Cookie headers.

For the website, preserve the frozen rules: no redirect, exact Content-Length and attachment disposition, HEAD/GET 200, Range 206, exact bytes 0-1023 Content-Range, and range body equal to the first 1024 bytes of the full GET. Recheck catalog, script and feeds after the download. Stream hashing does not require storing another EXE.

A fresh reader may independently fetch the one pinned candidate ZIP if it needs complete candidate bytes. It must not re-download either source native archive merely to recover the compact raw records already exported.

## 6. Preserve Mac and every other channel

Use the exact accepted Mac64 anchor: source/publisher identities, final Mac publication/site receipt hashes, release snapshot and feed blob. Do not rebuild Mac, rewrite its release or activate its feed again.

Require complete untruncated registry before/after maps and exact original protected blob identities:

- channels/mouse/macos-arm64.json
- channels/mouse/home-android.json
- platforms/linux/mouse-x64/latest.json
- platforms/android/mouse-tv/latest.json
- registry.json

The only expected activated leaf is platforms/windows/mouse-x64/latest.json. Check its recorded feed intent, main commit, tag, release and asset identities against fresh API/public reads. Preserve all pinned predecessor release/tag snapshots and unrelated catalog metadata. Do not request optional installers to claim their preservation.

## 7. Transport and final output

The existing helper's total canonical output bound is 16 MiB, including all result JSON and base64 raw exports. Refuse overflow before writing or emitting accepted outputs. Never truncate a file, omit a required record, enlarge a limit silently or return partial PASS.

For log transport, reconstruct complete MOUSE64_REVIEW BEGIN/PART/END/MANIFEST records. Require one BEGIN and END per manifest file, unique contiguous indices from zero, declared part count, full original size and SHA-256, and no extra/missing/duplicate chunks. Verify complete bytes independently before parsing. Truncated tool output is not acceptance; the original artifact remains the source of complete data.

Before final assembly, require all four source jobs, all five publisher jobs, the successful review execution, both source native instances, the fresh instance, every upgrade path, the unchanged reader results, new public streams and protected-platform checks. Recheck every input identity after assembly.

If anything is missing or mismatched, keep the result PENDING_EVIDENCE with an explicit missing-input list. Do not write a final successful report, substitute null/zero IDs, infer a missing hash, or turn a diagnostic prefix into acceptance.

The final JSON and prose appendix should identify all exact executions and artifacts, installer and installed-byte equality, the six actual upgrade paths, GitHub/site full-stream identities, published release/tag/feed state, unchanged platforms and every consumed input's size/SHA-256.

Record actual Authenticode status and signer fields from the original receipts. Do not infer signing, reputation or physical-device validation. physicalUserDeviceVerified, physicalPhoneVerified, physicalTVVerified and fullAcceptance remain false. A complete CI/publication report describes that verified scope accurately.

## Reviewed publication export paths

The original raw native verdict is `publication-readback-files.json.files["review/independent-native-acceptance.json"]`. The corresponding top-level `independent-native-acceptance.json` transport file is a canonical parsed copy. The other generated raw originals use `review/independent-github-readback.json`, `review/publisher-api.json`, and `independent-public-readback/public-downloads.json`; every raw record preserves its exact original bytes through base64, size and SHA256.

The independent postpublication review runs in `jeep-jim/OSMINOG-Releases` on `mouse/review64-windows-publication`, workflow `.github/workflows/review-mouse664-windows-publication.yml`, job `review-publication`, runner `ubuntu-24.04`, with a 180-minute job limit and read-only permissions. Its actual completed run, attempt, head, job and result-artifact identities remain required final inputs. It emits the same reviewed `MOUSE64_REVIEW_*` transport once per job. None of those execution identities is supplied by this design document.

## Transport and proof archive verification are separate

The immutable source-review helper actually verifies all five original source ZIPs. The immutable publication-review wrapper actually verifies the three consumed publisher proof ZIPs; the prepared publisher artifact has the explicitly retained metadata-only treatment. Those original proof checks remain required.

Root can recover a complete source-review payload from the actual successful bound terminal job, recompute every chunk/file/manifest byte identity and record the review-result artifact API metadata while the decoder still returns `externalArtifactMembersVerified:false`. That flag describes the last transport archive, not the already executed original source-proof ZIP verification. The postpublication adapter subsequently inventories the exact source-review ZIP once and supplies its actual member map.

The final postpublication review-result ZIP may remain API-metadata-only. A complete, strictly verified terminal payload tied to the actual whole successful immutable review execution and underlying proof maps does not require another recursive verifier or another ZIP download. The final report must state separately which original proof ZIPs were actually read, which terminal bytes were independently reconstructed and hashed, and which review-result archive inventories were or were not observed. It must never label a metadata-only result ZIP as downloaded, CRC-checked or independently inventoried.
