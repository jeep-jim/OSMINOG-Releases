# Mouse 6.0.60 publication contract

This is a new release pipeline. It does not modify existing 6.0.59 release files, tags, artifacts or verifier history. The selected current channel advances only after its complete verification gates. The checked-in pins are explicit `NOT_READY` drafts; they cannot authorize signing or publication. No receipt in this change represents a completed native run.

## Exact stage order

1. Both source workflows must complete successfully on one reviewed commit of `mouse/ui60-port-retirement`: `mouse-macos-ui60.yml` and `mouse-android-home60.yml`. Pin the full commit, run, attempt, job IDs, workflow digest, artifact ZIP digest and every member's size/digest.
2. Review only `tools/mouse660-android-prepare-pin.json`, with `macosPublished` and `signedPreflight` still null. `prepare-mouse660-android-home.yml` validates the full Android source/native evidence before using the existing signing bundle. It signs the exact unsigned APK without rebuilding its payload, verifies the production signer, installs the signed release, and runs the actual production 6.0.59 → 6.0.60 preservation test. It seals the complete signed preparation with no public release or feed update.
3. Review `tools/mouse660-macos-pin.json`, including the exact completed Android `androidPrepared` anchor. The Mac workflow downloads and independently verifies that preparation before processing the Mac candidate. It repeats native verification in the exact installed DMG, including Files transfer, glass/chrome, avatar, search/password and real published 6.0.59 upgrade evidence. Only then can it publish Mac60 and advance its selected feed.
4. The Mac website job must complete independently, reading the public installer bytes, selected channel, rendered link metadata and preserved platform metadata. Its proof also binds the Android preparation accepted before Mac publication.
5. Review `tools/mouse660-android-pin.json`. Its source fields must equal the preparation pin exactly; only `signedPreflight` and `macosPublished` may be added. The Android publisher restores the exact sealed APK, revalidates all archive members, source/native evidence, signing metadata and signed production-upgrade receipts, and checks the completed Mac website proof against that same preparation. It publishes those bytes, advances only the reviewed Android59 feed, and verifies the public website and complete APK bytes.

The three workflows have separate push paths: the Android preparation pin, Mac publication pin, and final Android publication pin. Updating one pin cannot trigger another publication stage. Explicit workflow dispatch still runs the same gates. A later source change requires a new complete source/native run and a new signed preparation; it cannot be added to an existing sealed candidate.

## Preserved production identity

- Android application: `black.mouse.home`, release code `660`, version `6.0.60`, minimum SDK 26, target SDK 35.
- Existing Android signer: `d0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf`.
- Production Android59 predecessor: 272,303,425 bytes, SHA-256 `e150fc6ea3d6b983444237f0c328f8224dd70db6f6aa8eb878f033ce19b4ad2c`.
- Production Mac59 predecessor: 134,332,534 bytes, SHA-256 `3e723c573a8811f3b4736da5b2c81e7c7e2cd35e110f2b15a0c9fa818ff1ff56`.
- The isolated Android source-updater test is 660 → 661. That fixture is not the production release or a replacement for the signed 659 → 660 installation check.

## Accepted product scope

Port and screen/Home sharing are absent from the new production packages and native interfaces. Files-only Flash, authenticated consent, transfer hashes, persisted downloads, resume boundaries, profile data, credentials and avatar choices remain covered. Android TV opens directly from Home; installed TV pairing, URL and control tests remain, with no phone-page remote toolbar.

Measured glass acceptance requires actual installed Gecko pixels, bounded sample sizes, recorded reduction in adjacent-pixel roughness, page/address/drawer geometry, four light/dark PNGs, current-room counts, transparent system bars, actual search choices, password masking and FLAG_SECURE on the focused password dialog. Each theme must produce new sampled frames; a cached frame from the other theme cannot pass. A summary pass flag alone is insufficient. Mac checks use actual installed styles, native input, native material captures, restart and package/source hashes.

There is no new TV publication or TV-first order gate. The existing TV 1.0.1 feed and download metadata must remain byte-identical. Mac explicitly verifies its pinned TV leaf and public metadata; Android's compare-and-swap feed update preserves every other repository leaf, and its website checks preserve all other platform entries.

All native receipts retain their fixture and emulator scope. No physical phone or television verification is claimed by these pipelines. Secret signing material is used only by the existing signing step and is excluded from artifacts. Preparation and publication download limits, archive traversal/duplicate/symlink refusals, exact prior-feed checks, unused release tags, immutable asset checks and non-force feed updates remain mandatory.
