# Mouse47 Mac publication candidate

This stage pins the accepted Mac arm64 source `3e16f32c015f708a34885743c5d5161826dfd76a`, merged through source PR236 as `fd08eefbdbeb0e2dd351756d50e38507b307ef3b`. The source candidate comes from successful run46400475947, attempt1/job141786029703; the same-source retained RTC/profile run is46400467514. `pin.json` records the exact original artifact and inner-package SHA256 values, and `PUBLISH_OWNER` activates the previously authorized Mac publication. Fresh installed macOS26 acceptance and public release/channel/download verification remain mandatory; activation alone does not establish a published release. Only Mac arm64 is authorized; no47 Windows/Linux stage or publisher is created.

## Preparation before activation

Refresh the reviewable helper graph from the final source checkout while the pin is inactive:

```sh
python3 tools/mouse647-prepare.py --source /absolute/path/to/OSMINOG
python3 -m unittest discover -s tools -p 'test_mouse647_*.py' -v
python3 tools/mouse647-release.py validate-template
python3 tools/mouse647-publish-plan.py macos-arm64
```

Before activation, the last command must print `publish=false`. With the accepted pin and exact owner trigger it must print `publish=true` and the pinned source. The preparation command neither uploads nor publishes anything and refuses an activated candidate.

## Required accepted provenance

Use the same exact source head for the successful `mouse-macos.yml` and Mac-only `mouse-flash-macos47.yml` runs. Preserve the run attempt, actual job ID, artifact ID, digest and package bytes. The source PR must be merged with that same head and its actual merge commit recorded. A successful push-triggered source run is valid; opening a PR does not invalidate its exact-head evidence or require a duplicate native run.

The source Mac job must include the actual Android companion build and official signing oracle; all retained native gates, the actual46→47 replacement/update-button flows, and the new welcome/vault/settings/Port checks remain required. A source commit or a local unit result is not native acceptance.

The publisher imports exact DMG/ZIP bytes, compares the whole installed DMG bundle with the accepted ZIP, verifies helpers against an exact source checkout, and reruns the complete native suite on macOS26. It independently re-reads47 native pixels/processes/trusted actions and repeats the real direct Port RTC fixture. Public account/broker/STUN probes run before package publication and again before advancing the static Mac channel. Anonymous legacy29 and actual46 updaters must discover/download47 afterward.

Both source acceptance and fresh installation require the `Resolve owned CI runner network prompt` step. The source-bound Swift helper runs its self-tests and then a one-shot CI preflight before installed checks. It can press only the verified system Local Network dialog's `Don't Allow` button for the observed `hosted-compute-` runner and requires that same window to disappear. Missing or unrelated prompts receive no action. The JSON receipt is retained; product permissions and the native input/pixel acceptance predicates are unchanged.

ADB has separate upstream and packaged byte identities. The source preparation receipt retains the pinned upstream archive SHA256 and the extracted executable SHA256. The accepted source build records `features647.port.packagedAdbSha256` after the copied Mach-O is signed during packaging. Fresh acceptance requires that exact packaged hash, verifies the installed executable with `codesign --verify --strict`, and checks its hash again. The full DMG/ZIP bundle comparison remains mandatory; the packaged hash does not replace the original download or extraction bindings.

The Port reader also checks both raw RTC ledgers, reconstructs their successful direct UDP routes, compares the connected route summary, and recomputes the deterministic byte counts and SHA256 values for both transferred fixture payloads. It retains the pinned source fixture's nominated-pair condition and cross-checks the transport-selected reference when Chromium records one. The owned loopback STUN adapter, its closure before payload transfer, exact three production-source digests and explicit nonphysical scope remain required; success-group labels alone cannot substitute for these records. No source runtime, timeout or native permission boundary is changed by this independent reader.

Every46 publisher dependency is frozen in `tools/mouse647-frozen.json`; the published46 Mac pin remains the actual predecessor. Existing release packages,46 metadata, and Windows/Linux feeds are untouched. The47 adapters update identities and explicitly replace the user-superseded14% blur/per-page mask contract with a50% theme-correct shell overlay, unchanged page geometry, and no guest dim layer. All other retained pixel, input, profile, timing, source and publication predicates remain required.

## Scope recorded in release evidence

Mac remains ad-hoc without Developer ID/notarization. System authentication/Touch ID, the owner's physical Mac, a physical phone, Android WebView/SAF/permission prompts and iOS cross-app control are not claimed by the owned RTC fixtures. Runtime toggles remain gated by actual platform capabilities.

This publisher handles GitHub release assets and the static update channel. The separately authorized mouse.black download activation follows only after accepted release bytes and public download verification.

## Updater identity binding

The47 keychain reader requires the exact `oldWrite -> native46 -> native47 -> newRead` scope emitted by the exact source coordinator. The initial independent replay of source run46400475947 found that this wrapper still named45→46; the correction changes only those version labels. The raw keychain receipt must still match the embedded receipt, all four distinct native processes must exit before restoration, and activation, restoration, removal and cleanup must all succeed. Focused negative tests reject the old boundary, missing process/scope proof, altered receipts and failed cleanup. The46 reader and all frozen dependencies remain unchanged.

## Exact source task checker

The first activated publisher run46410662121 stopped during import because the independent task reader still used a single version47 constant, while the exact source reader selects Mac47 and retains Windows46. The imported source and its existing snapshot already agreed. The current independent reader now copies those exact source bytes, and preparation preserves that equality. All Mac task, stress, PNG and native-input predicates are unchanged; the Mac wrapper still requires darwin/arm64. The byte-equality guard and frozen46 files remain in place. This failure occurred before installed verification or publication; the next publisher run must complete every fresh native and public gate.

## Structured helper import and phase verification

The same-source structured helper import and pre-publication/pre-channel graph verification are restored at their original phase boundaries. This preserves the accepted87-file tree and flat-helper byte checks used by the installed native coordinator. The contract job also compares the standalone task reader with its bound snapshot before any Mac import is scheduled. Regression tests run the actual graph fetch/verify and reject wrong Git blob SHA, changed snapshot bytes, and mutation before publication or channel advancement. Source and package pins, native acceptance predicates and frozen46 dependencies remain unchanged.
