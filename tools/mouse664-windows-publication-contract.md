# Mouse 6.0.64 Windows publication contract

This publisher completes the owner's 7 December 2026 instruction: publish final Mac64, then publish the Windows port with the same desktop features. It writes only the Windows64 release and `platforms/windows/mouse-x64/latest.json`. The source contract is `OSMINOG/docs/desktop/2026-12-07-windows64-parity.md`.

## Status of this preparation

**NOT_READY.** The checked-in pin is deliberately empty and cannot prepare or publish. Historical source `5aea9adc9329b2c5f38124815d3b0fe92c8d183a`, run `47779970273/1`, had only the two early source archive/member maps supplied by root:

- Public readiness artifact `16041724607`, 469 bytes, SHA-256 `11199f1cf1b297bdfd63c1d4e76a1f2c2548a3e73f0eb1f800361138600014c7`, one member.
- Renderer artifact `16041359413`, 27061673 bytes, SHA-256 `5f5d62dca9cd657d114a0ee7724fe73f08e0e57ee974420e86b31ce09743f03e`, 223 members.

Source2 subsequently failed before its native build/contracts finished; it is not a release anchor. Root is preparing source3 with native build ordering and fixture newline corrections. No source2 bindings remain in the active pin. The final successful candidate, both complete Windows native archives, every successful job ID, final Mac64 publication and current channel pins remain required; never mix artifacts across runs.

Local validation on this preparation: 18 synthetic refusal tests passed, Python and workflow YAML parse passed, and job-level environment does not use unavailable runner contexts. These checks verify the publisher's refusal behavior and interfaces; they do not constitute installation, publication, public-download, or physical-device acceptance. No remote mutation has been performed by this preparation.

## Frozen publisher

- Repository: `jeep-jim/OSMINOG-Releases`.
- Branch: `mouse/publish64-windows-parity`.
- Workflow: `.github/workflows/publish-mouse664-windows.yml`.
- Five required jobs: `preflight`, `prepare`, `fresh-windows`, `publish`, `website`.
- Pin: `tools/mouse664-windows-pin.json`; only root freezes `template=false` and `readiness=READY` after independently reviewing complete evidence.

Preflight refuses an incomplete pin before any API call or release mutation. Preparation revalidates the successful exact source workflow/run/attempt and all four source jobs. There is no Windows56-era exception permitting a failed whole source run.

## Source artifact and candidate requirements

The source workflow is `.github/workflows/mouse-windows-ui64.yml`, branch `mouse/windows-parity64`. Job keys/names/runners are checked exactly against the source task. The five archives are:

1. `windows-candidate`: `mouse64-windows-x64-candidate`, produced by `mouse-windows-x64`.
2. `windows`: `mouse64-windows-x64-verification-N`, produced by `mouse-windows-x64`.
3. `windows-modern`: `mouse64-windows-x64-modern-verification-N`, produced by `mouse-windows-x64-modern`.
4. `ui-contracts`: `mouse64-windows-ui-contracts-N`, produced by `ui-contracts`.
5. `public-readiness`: `mouse64-windows-public-readiness-N`, produced by `public-readiness`.

`N` is the exact source attempt. Each pin has exactly `id`, `name`, `job`, `size`, `sha256`, and `members`. Each member maps a safe relative path to its byte size and SHA-256. The complete ZIP digest and every extracted ordinary member are checked; no unlisted, duplicated, case-colliding, linked, encrypted, or traversal member is accepted.

The candidate has exactly three files: `Mouse-Browser-6.0.64-Windows-x64.exe`, `mouse-windows-build.json`, and `SHA256SUMS.txt`. The independently reviewed candidate file map must equal the candidate archive's complete member map.

The exact source readers are used directly:

- `mouse664-windows-verify.py.verify_candidate(directory, tree, source, run, attempt)` checks the candidate and source inventory.
- `mouse664-windows-native.py.verify(directory, package, tree, source, run, attempt, execution=...)` re-reads the complete installed envelope, features, retained behavior and upgrades.
- `mouse664-windows-upgrade-evidence.py.verify(directory, package)` separately re-reads both production56 upgrade paths and the saved acceptance envelope.
- `mouse664-windows-renderer-evidence.py.verify(directory, tree, binding)` re-reads all nine renderer families; it remains explicitly non-native evidence.

Both source Windows runners must install identical executable, ASAR and native-addon bytes. The candidate's `nativeProof` and `upgradeProof` must name and hash the original primary-runner receipts. The publisher's fresh Windows runner installs that same EXE without rebuilding. Its product source binding stays the source SHA/run/attempt; its independently verified execution binding is the publisher SHA/run/attempt. Those two identities are never inferred from a self-reported receipt.

## Required final Mac64 prerequisite

`macosPublished` is a closed pin with these fields:

- `publisher`, `source`, `sourceRun`, `sourceAttempt`, `releaseId`, `feedBlob`.
- `package`: exact Mac64 DMG size and SHA-256.
- `releaseSnapshotSHA256`: canonical `release_snapshot()` digest, including tag object and complete asset metadata.
- `publicationReceiptSHA256` and `websiteResultSHA256`: exact raw receipt file hashes.
- `publication`: exact `run`, `attempt`, all five `jobs`, and both `artifacts`.

Mac publication must use `.github/workflows/publish-mouse664-macos.yml` on `mouse/publish64-macos-tools`. All five jobs (`preflight`, `prepare`, `fresh-macos`, `publish`, `website`) and the whole run must have completed successfully. The exact Mac source workflow/run/attempt must also be successful. A green stage inside a failed attempt does not qualify.

The two Mac artifacts are `mouse64-publication-N` from `publish` and `mouse64-website-N` from `website`, with complete archive/member pins. Their receipt and `public-downloads.json` are independently re-read, including the real Mac63→64 upgrade flag, every full public release-asset download and same-origin website full GET/HEAD/Range. The current Mac64 feed, immutable release/tag snapshot, public DMG and website are rechecked immediately before Windows publication.

A real `git merge-base --is-ancestor` check requires the final published Mac64 source in the Windows source history. Source checkout uses full history and rejects modified tracked runtime, verifier, shared, website, service, or workflow files. Both Windows source jobs must set core.autocrlf=false before checkout, as the fresh publisher already does: source fingerprints bind actual bytes and must agree with the portable Linux verifier.

## Channel preservation and activation

`protectedFeeds` pins the current blob for each of: Mac, Android, Linux, Android TV, and `registry.json`. It is read fresh after Mac64 publication; the Mac blob must equal the Mac prerequisite. Windows predecessor remains the published Windows56 feed blob `073bdd823fab4dc37dcac312c6b11f9859506703`.

The publisher snapshots the complete canonical main tree and every leaf's mode/type/SHA plus existing predecessor releases and final Mac64. It creates a new draft only after all source/fresh/Mac gates succeed. Each exact release asset is uploaded, checked by REST digest, published as a prerelease, then anonymously downloaded in full. An existing Windows64 release/tag is a stop requiring inspection; this workflow does not delete or overwrite previous bytes.

Only after public byte verification does the publisher construct a main commit changing the single Windows feed. It uses the observed main parent, checks the lease immediately before the non-forced ref update, and reads back the exact commit and full tree. Every other leaf, mode and predecessor release must remain identical. A concurrent Android or other channel update causes refusal and a fresh review, never a rollback of that channel.

The website job independently checks canonical feeds, `downloads.json`, `downloads-current.js`, the visible links/version labels on `/`, `/ru/`, `/en/`, and the complete same-origin Windows EXE with HEAD and Range. It rechecks metadata after the full download and preserves current Mac/Android/Linux/TV records. A release job success alone is not a completed publication; the whole five-job publisher attempt must succeed.

## Local verification commands

```text
python -B -m unittest discover -s tools -p 'test_mouse664_windows_*.py' -v
python -B tools/mouse664-windows-publish.py check-pin
```

The second command must fail explicitly while this pin is `NOT_READY`.
