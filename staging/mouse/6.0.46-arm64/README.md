# Mac 6.0.46 — verified publication

The Mac pin now binds source H, `ac28a51ccf8504d7788fe69679924fdd7ecd6869`, merged by [source PR233](https://github.com/jeep-jim/OSMINOG/pull/233) as `42dabec6a2e70e394d478179a09b90f49f261751`. [Publisher PR119](https://github.com/jeep-jim/OSMINOG-Releases/pull/119), merged as `5cf50384718efd3bf78131c84c02dd51a1fd097f`, activated only this Mac candidate. `harness-derivation.json` has `ready: true`; its `actualMac` binds the exact source, merge, tree, PR and complete `pin.json` SHA256. The accepted product base remains `3b6971d74985c83369549c075ff7d1d8f0c7d432`.

The complete H source/native workflow and same-H RTC workflow succeeded. Candidate and verification archives, both package byte identities, and the complete production-payload comparison are bound by the existing contract. The package and artifact values are recorded in [pin.json](pin.json); the explicit derivation boundary and all six earlier failed publisher attempts remain in [harness-derivation.json](harness-derivation.json). Four macOS15 and two macOS26 failures retain their original failure status.

## Current publication status

| Evidence | Exact run | State |
| --- | --- | --- |
| H source Mac native acceptance | [46285912007, attempt 1](https://github.com/jeep-jim/OSMINOG/actions/runs/46285912007/attempts/1) | Success; source job `141418379407` |
| H RTC and related checks | [46285902606, attempt 1](https://github.com/jeep-jim/OSMINOG/actions/runs/46285902606/attempts/1) | Success; Mac direct-transfer job `141418348036` |
| Fresh installed Mac acceptance and public delivery | [46291156730, attempt 1](https://github.com/jeep-jim/OSMINOG-Releases/actions/runs/46291156730/attempts/1) | Success; fresh Mac job `141435655086`, completed 2026-11-29 18:26:02 UTC |

The fresh macOS26 pipeline completed successfully on the exact activated H packages. The recorded environment was macOS 26.7.2, build `25G332`, image `macos26 / 20261123.0526.1`. The terminal verification artifact is `15323284356`, 121,622,371 bytes, SHA256 `24ed7aa81ae64b9fa9836993ad8d92247dd97ddcf8c9d10ea6f15945477b8693`.

Independent replay of the downloaded raw artifact passed the account/UI readers, the actual 6.0.45-to-6.0.46 profile replacement and four-process native update, full Keychain restoration, and the unchanged performance comparison. The complete installed bundle matched all 659 pinned ZIP entries. Archived anonymous updater receipts prove discovery and complete verified downloads through both the shipped 6.0.45 and 6.0.29 updater modules. These are native CI and public-delivery results; all earlier failed attempts remain recorded as failures.

## Public delivery

The [Mac GitHub release](https://github.com/jeep-jim/OSMINOG-Releases/releases/tag/quadro-macos-v6.0.46-arm64) was published at 2026-11-29 18:24:39 UTC with five hash-verified assets. [Channel commit `1fbc5e1`](https://github.com/jeep-jim/OSMINOG-Releases/commit/1fbc5e1d63e8f51f54e1f4355e9126c452713136) changed only `channels/mouse/macos-arm64.json` from 6.0.45 to the exact H package. The published Windows 6.0.46 release and feed retain their original asset identities and bytes.

A separate anonymous website check on 2026-11-29 confirmed HTTP 200 for HEAD, HTTP 206 for a byte range, and complete HTTP 200 downloads with these exact byte counts and SHA256 values:

| Direct download | Bytes | SHA256 |
| --- | ---: | --- |
| [Mac arm64 DMG](https://mouse.black/downloads/Mouse-Browser-6.0.46-mac-arm64.dmg) | 132,906,840 | `3891072a05cebe2e571f669150dfb0911b039942ec80e8465372e562a56c89cb` |
| [Windows x64 EXE](https://mouse.black/downloads/Mouse-Browser-6.0.46-Windows-x64.exe) | 114,883,735 | `28cd623f6d848f906940da88081ec26ced1d67a25520fb83fcc50158a42e4808` |

The root, Russian and English website pages link to these 6.0.46 downloads. The catalog retains Linux 6.0.42. The Mac app ZIP is also available from the GitHub release and remains pinned at 132,951,504 bytes / SHA256 `199395bc69b7c826fdb548e6cb3a0ca0f9d46e888135dbf21886bc87a4dea0de`.


Windows646 is already published from3b. Its pin, owner, evidence schema, package, four public assets and feed are sealed. A ready derivative can only activate Mac; it always returns `publish=false` for Windows. Without a derivation manifest the original strict same-source pair rule remains in force.

## Exact derivation boundary

H differs from3b at exactly five source paths: the features/account CI fixtures, their two new regression tests, and one added push branch in `mouse-flash.yml`. The complete Git trees, every before/after Git blob and SHA256, merged PR and main ancestry are checked. `mouse-macos.yml` stays byte-identical on macOS15. Fresh publisher acceptance remains on macOS26 and makes no claim to repair the prior macOS15 failures.

The shared curated68 snapshot remains unchanged for Windows. Mac uses two separately hash-bound copies under `tools/mouse646-mac-harness-source/`: the corrected account fixture and the exact RTC workflow with its added branch. The importer reads all68 paths at H, accepting only those two explicit replacements. The original independent account verifier, manifest and wrapper execute unchanged with that Mac graph. The source-only account reader may inspect the exact reviewed H build before merge; it cannot import, publish, or claim fresh acceptance.

The complete base and H app ZIP inventories must match in path, type and mode. All production ASAR payload and external resources/frameworks/native modules remain byte-identical. Only the two named CI fixture payloads may change. Derived metadata is restricted to the actual ASAR header hash in the root Info.plist, the actual ASAR SHA1/SHA256 entries in root CodeResources, and their two verified CodeDirectory special-slot hashes. Every executable code byte, load command, code-page hash, other signature slot, entitlement and signing-model byte must remain identical. An unexpected native binary difference blocks this mode.

Both the accepted base DMG and current copied DMG bundles are compared against their complete pinned ZIP inventories, including every file hash, mode and symlink target. The current comparison runs before native launch. These inventory checks are additional proof; they do not substitute for codesign or native acceptance.

## Activation requirements

1. Pin the exact merged source commit, successful Mac workflow attempt and job, candidate/verification artifact IDs and ZIP SHA256 values, and both package byte sizes and SHA256 values. The current predecessor stays the immutable accepted 6.0.45 Mac package; 6.0.29 coverage is retained independently.
2. Preserve all retained raw-evidence validators. Source and fresh installed runs must independently pass both current account/Flash gates: native account/Flash sidebar and OS pixels; real HTTP/SQLite identity, two logical device profiles, fourteen installed processes, metadata-only sync, fresh guest isolation and missing-credential startup protection. Separately pin `rtc.run`, `rtc.attempt`, `rtc.job`, `rtc.artifact` and `rtc.archiveSHA256` for the successful `direct-transfer` job in `mouse-flash.yml` on that same source commit. Its immutable raw JSON, log and screenshots must prove real non-relayed RTC, consent before data, interruption/resume and continued payload after broker/STUN shutdown. This is source acceptance on one CI Mac, not a physical two-Mac or terabyte test.
3. Keep both source graphs within the exact derivation boundary above. Account fixture imports require `tools/`, `desktop/` and `services/` in their original relationship. The importer retains descriptor-based path/link protections, checks Git blob IDs and SHA256 values before executing any helper, and requires structured/flat helper equality. Old flat helper copies remain for retained validators; the native driver runs as `mouse646-release/tools/mouse-verify.py`.
4. Own-server public HTTPS and UDP STUN must be operational. Publication and channel advancement each invoke the pinned read-only `infra/mouse-services/public-probe.py` afresh. The HTTPS identity issuer must match the key in the shipped client, the broker must answer its own route and UDP3478 must return a valid binding. A saved success receipt is insufficient. The probe creates no accounts, rooms or uploaded files.
5. After real H source/native and same-H RTC proof, retain the exact source PR/head/merge/ancestry and activate only the Mac pin with its new artifacts and package hashes. Bind its complete pin SHA256 in `actualMac`, whose source/tree/PR must equal `reviewedSource`, then set the derivation ready flag. No original3b RTC or native receipt is relabelled as H. The already published Windows pin stays byte-identical. Import, publication and channel advancement freshly verify its sealed public assets and feed, including anonymous full streams. A conflicting existing Mac46 public package is rejected.
6. All original sixteen raw reader groups, trusted input predicates,1500ms surface deadline, fixed performance budgets, exact same-run45 baseline, native phase limits, account/profile/Flash gates,29 compatibility,45-to46 update, four-process Keychain cleanup, public readiness and anonymous updater checks remain mandatory. The Mac schema is checked against the original contract after removing only the additional derivation gate and restoring the separately recorded RTC workflow hash.

## Preparation checks

```sh
python3 -m unittest discover -s tools -p 'test_mouse646_*.py' -v
python3 -m py_compile tools/mouse646-*.py
python3 tools/mouse646-release.py validate-template
python3 tools/mouse646-publish-plan.py macos-arm64
```

The Mac plan now prints `publish=true`; `python3 tools/mouse646-publish-plan.py windows-x64` prints `publish=false`. Windows publication is disabled in this derivative mode, and its published 6.0.46 pin, owner and feed remain unchanged. Linux remains at 6.0.42 with no 6.0.46 stage or workflow. Frozen 6.0.42/6.0.44/6.0.45 publishers and all earlier release files remain unchanged. The exact H Mac release has completed the fresh pipeline and public-byte checks described above; these checks do not alter the sealed Windows release or any historical failure record.
