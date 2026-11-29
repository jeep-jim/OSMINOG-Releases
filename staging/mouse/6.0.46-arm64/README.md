# Mac 6.0.46 — pending CI-harness derivative

The existing Mac pin retains the accepted source3b candidate and its byte identity. It does not represent successful fresh publication: four macOS15 and two macOS26 publisher attempts failed. `harness-derivation.json` preserves all six artifact identities and has `ready: false`, `actualMac: null`. Its `reviewedSource` is the exact proposed H commit, tree and PR; that is candidate identity, not accepted native evidence. The pending protocol makes the publication plan return `publish=false` for both platforms without changing either pin or owner trigger.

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

The final command must currently print `publish=false`; the Windows plan must also print false. Linux remains at642 with no646 stage or workflow. Frozen642/644/645 publishers and all earlier release files remain unchanged. This pending protocol neither activates H nor claims a completed Mac release.
