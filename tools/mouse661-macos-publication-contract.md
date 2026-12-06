# Mouse 6.0.61 macOS publication contract

This release contains only the owner's macOS room-tab and interface changes. Its source branch is `jeep-jim/OSMINOG:mouse/macos-room-overflow`; its publisher branch is `jeep-jim/OSMINOG-Releases:mouse/publish61-macos-ui`. The publisher branch starts at current Releases main `666b3dd43fb14687b51d0bc63e4d8e7501b39f71`, preserving the separately published Android 6.0.61 and pending Android work.

The new publisher and site readers retain the independent Mac gates from the immutable Mac60 publisher `db5dc49ae4cc7cca84c8109702fac2ac6ef564e8`. The old source, release, publisher files, tags, assets and evidence are not changed. The joint60 pipeline's Android preparation and later Android publication are outside this Mac-only release; no Android build, signing, feed activation or website mutation is authorized here.

## Exact source and artifacts

`tools/mouse661-macos-pin.json` starts as `template: true` and `readiness: NOT_READY`. It may become READY only after the complete source workflow succeeds and its bytes have been independently checked. Clearing only one flag cannot authorize external work. A reviewed pin requires:

- One full source SHA on `mouse/macos-room-overflow`, the exact SHA-256 of `.github/workflows/mouse-macos-ui61.yml`, and the run/attempt of its completed successful execution.
- Exact successful job IDs, names and runner labels for `public-readiness`, `tv-contracts` and `mouse-arm64`; skipped or failed jobs are rejected.
- Exact IDs, names, originating jobs, ZIP byte sizes and SHA-256 digests for `mouse61-macos-arm64-candidate`, `mouse61-macos-arm64-verification-<attempt>`, `mouse61-tv-contracts-<attempt>` and `mouse61-public-readiness-<attempt>`.
- Complete maps of ordinary archive members, including every screenshot and raw receipt. Empty log files are permitted; unsafe paths, duplicate names, case collisions, symbolic links, special/encrypted entries and unbounded sizes are rejected. The candidate member map must equal the four reviewed package files.
- The exact DMG, ZIP, source checksum file and build manifest. Changing a source or package requires a new complete source run and new reviewed pins.

All four source artifact archives are downloaded in full. Every extracted member is rehashed both before and after the source readers run, and again when the staged artifacts reach the publication job. Source checkout identity and tracked verifier files must remain exact. The auxiliary UI evidence binds the room source hashes, Settings/Flash version, avatar and raster pass records, and complete public-readiness flags; it supplements the successful exact source job and original installed-native readers.

## Five-stage publisher

The sole workflow is `.github/workflows/publish-mouse661-macos.yml`. Push triggers are restricted to that workflow and the reviewed pin on the exact publisher branch. Manual dispatch has the same gates.

1. **Preflight:** run refusal/site tests and validate the complete READY pin. A draft pin fails explicitly.
2. **Prepare:** revalidate the successful source run, exact workflow, jobs and artifacts; download all four ZIPs; verify their complete member maps. Run the pinned source native and avatar readers and `mouse661-upgrade-evidence.py`, plus a fresh owned HTTPS/STUN/connection/avatar readiness probe. Nothing is released or signed.
3. **Fresh macOS:** install the exact source DMG on `macos-26`, prepare the retained file RTC fixture, and rerun avatar, pristine installed UI/native input, room tabs, updater, restart and retained profile checks. The passive observer cannot authorize acceptance. Rerun the actual published60-to61 profile replacement and native Update-button flows. All output belongs to this exact publisher run/attempt while retaining the accepted source binding.
4. **Publish:** independently download the exact successful preparation and fresh-native artifacts from this publisher execution, recheck raw source/native/avatar/upgrade evidence, and repeat public readiness. Require an unused61 tag and release. Snapshot current main and immutable predecessor releases. Upload only the exact reviewed package bytes and complete source/native/UI/readiness evidence to a new draft prerelease, validate every asset, then expose it and anonymously download every asset in full. Advance only `channels/mouse/macos-arm64.json` with a non-force compare-and-swap commit on the observed current main. Recheck every other repository leaf/mode and all predecessor snapshots.
5. **Website:** independently re-read selected and preserved feeds, the catalog, all three desktop download cards on `/`, `/ru/` and `/en/`, and `downloads-current.js`. Verify the Mac installer through same-origin, no-redirect HEAD, complete anonymous GET with exact size/SHA-256, and range requests. Recheck metadata after the complete download. Android, Windows, Linux and TV catalog records must remain unchanged.

The publisher does not rebuild, re-sign, rewrite an existing tag, replace an asset, delete a release, force main, modify other feed leaves or deploy website code. The existing website feed synchronizer exposes the newly activated Mac feed. A successful publish job alone does not close acceptance: the whole five-job run and independent final public-byte review must succeed.

## Immutable predecessor and protected channels

The production predecessor is `Mouse-Browser-6.0.60-mac-arm64.dmg`, 134,298,170 bytes, SHA-256 `b423a583633f0bfbe93c358e45e2410f02acbe3fc07f4cc191b4fd46fc722c64`, source `9641b69d560d044e3833b3259818e9432f78d31a`, tag `quadro-macos-v6.0.60-arm64` at publisher `db5dc49ae4cc7cca84c8109702fac2ac6ef564e8`. Its selected feed blob is `9b5218ec78634c0d9c2f546a33f08b8fefb50696`.

The source and publisher both use `tools/mouse661-upgrade.py`, `tools/mouse661-update-button.py` and `tools/mouse661-upgrade-evidence.py`. The acceptance envelope is `mouse-mac60-upgrade-acceptance/v1`, with `actual60Upgrade: true`, `from: 6.0.60`, `to: 6.0.61` and `physicalUserDeviceVerified: false`. The reader revalidates raw evidence and requires the actual archived acceptance envelope to match it exactly. The in-app updater test serves the same candidate bytes through an isolated test feed; it does not claim to have downloaded a package from the future public61 channel.

The reviewed protected baseline is Android 6.0.61 (feed blob `e639b1682e6b080d188139c717d0bb42d8e8a7b5`), Windows 6.0.56, Linux 6.0.42 and Mouse TV 1.0.1. The predecessor tag snapshot retains the historical set from60 and adds Mac60, Android60 and Android61. Every non-Mac leaf is compared before and after activation, including unrelated concurrent work.

If another authorized publisher changes a protected channel before activation, this workflow refuses the stale baseline. Review the fresh current feeds and predecessor identity, update only the new61 baseline facts if appropriate, and perform the required new complete publisher run. Do not restore an old main/feed or weaken the compare-and-swap checks. If a new release/tag was already created before a failure, inspect the recorded receipt and live state before any recovery; automatic overwrite or blind rerun is forbidden.

## Local checks and final review

```sh
python3 -B -m unittest discover -s tools -p 'test_mouse661_macos_*.py' -v
python3 -B tools/mouse661-macos-publish.py check-pin
```

`check-pin` must fail while the pin is a draft and pass only for a complete reviewed pin. When that concrete pin is filled, root may commit/push the exact new publisher branch to start its five-stage workflow. No source61 identity, successful run or candidate artifact is implied by this contract or by passing synthetic refusal tests; the final pin records the actual source/run/artifact identities.

The final acceptance record must include the exact source and publisher commits, all run/attempt/job/artifact identities, complete ZIP/member receipts, native and upgrade proofs, immutable release/tag/assets, the single-leaf feed transition, complete public installer bytes and website evidence. Preserve failed attempts accurately. The release remains an ad-hoc macOS arm64 preview without Developer ID/notarization or physical-user-device acceptance; Android/Windows/Linux/TV versions and production identities are preserved.

## Preserved first attempt and source readiness correction

Source `c937336a7089e794265f41b619d5a7d3ee13e677`, source run `47640468774/1`, completed successfully. Publisher `84510ad8fdc702c53c3e1a0dc3c4ff01eb05927e`, run `47641903385/1`, failed in fresh macOS job `146058300503` before the updater opened: the installed UI scenario asserted at least two native pages immediately after the renderer left classic mode, without awaiting the queued native grid layout. Preflight and prepare passed; publish and website were skipped. No Mac61 release or feed was created. Complete failed-attempt archive/member bindings are retained in source document `docs/desktop/evidence/mouse661-macos-publisher-attempt1.json` (63,926 bytes, SHA-256 `bd9760076226ecf5561d9813dbc5d16d07b2f77aedd79d3508ef85d128627df4`). This failure remains part of the release history.

The replacement source `6b2ef131a0a2b21885f0d585c060c4d3e94de36e` keeps product UI unchanged and fixes only the installed test's readiness barrier. It captures the intended room layout before entering classic mode, then waits within the original15-second bound for matching DOM/native IDs, geometry, visibility, attachment and guest viewport, followed by two equal qualified snapshots. The original at-least-two-pages assertion and full before/after restoration comparison remain. Four focused regression cases are part of the existing UI suite (160 source UI contracts passed). Its complete source run `47643135792/1` finished SUCCESS. All four replacement artifact ZIPs, their177 members, the installed/native/avatar/actual60-to61 evidence and the packaged barrier were independently verified. The reviewed pin contains these replacement source/package identities; prior candidate bytes are not reused.

## Preserved second attempt: transient historical-release GET failure

Publisher `1b7e8083067607ad97862d4461ec32d89379cc50`, run `47644145252/1`, completed preflight, prepare and fresh macOS successfully. The exact source6b2 package passed installed UI/grid/restart and actual published60-to61 checks again, and the publish job independently reread both evidence sets. The publish job then received GitHub HTTP502 while reading the historical `quadro-macos-v6.0.55-arm64` release at `release_snapshot`, before any new release/tag/feed mutation. Website was skipped. The receipt has no `registryBefore`, `predecessorsBefore`, `releases`, `feedIntent` or `channelsActivated`; independent live reads confirmed missing Mac61 release/tag, unchanged main666b3dd and the original Mac60 feed. The same Mac55 GET succeeded on a subsequent read. The complete [independent failure audit](mouse661-macos-attempt2.json) retains the three fully downloaded archive maps, successful native evidence and verified no-mutation state; its publication result is explicitly false.

The next publisher retains source `6b2ef131a0a2b21885f0d585c060c4d3e94de36e` and the exact reviewed DMG/ZIP. Its only runtime change is a bounded retry for read-only GitHub API GET responses502/503/504: at most three calls, with1/2-second backoff. Writes are never automatically repeated; authorization/not-found/other failures preserve the existing refusal behavior. The complete five-stage workflow must run again with fresh artifact/job/execution bindings; successful artifacts from an earlier attempt cannot be relabeled or reused as the new attempt.
