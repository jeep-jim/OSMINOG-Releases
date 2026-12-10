# Windows65 final audit assembler

This is a new report assembler for the frozen input contract. It is not the unavailable historical 32,554-byte local generator. It performs no network requests, ZIP downloads, native tests, source builds, publication, workflow activation or ref updates.

The input authorities remain the unchanged hosted source review, frozen publisher/native readers, and hosted publication review. This module binds their completed outputs and retains their original measured reports. No result in the test report represents a real accepted source or publication.

## Immutable dependencies

Load these exact files before using the factory:

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| tools/mouse665-review-transport.cjs | 23552 | 365e5d1361f932b6bead037b8162c340999b4b99f3945536b9e301116e9cbf92 |
| tools/mouse665-windows-final-report-contract.json | 37994 | 02ee67ca7b9beb4b586813015d053c83bc5da85d17e4000778262b8350c302d9 |

The factory independently checks these byte identities before compiling the decoder. The decoder and contract are ASCII. The builder itself is ordinary JavaScript and works in functions.exec V8 without Node, filesystem or network.

The review execution commits are **not** the preparation commit. Source and publication spec children receive their actual later SHA/run/attempt, taken from accepted review status and bound to actual API observations. No candidate or review run ID is compiled into this module.

This Windows65 preparation has not accepted or published a source. Its fixed implementation authorities are publisher `7797a1eefdf693ff06edc2ff018c7efc873eb3c5`, source/native reviewer `1330c9e882a566a165348a75bb90c9aab1ca7ce7`, and publication reviewer `0128e38490cedac9c48f3379f035b4a77dd0e5c0`. Their exact workflow/helper bytes are listed in the contract. The Windows65 source workflow is bound to the later accepted source pin and the original Contents API at that source SHA, because the accepted native source does not exist yet. Mac65 publication with owner continuity, actual64 upgrade and signed-in64 upgrade is a prerequisite for activating Windows65 publication.

## Actual inputs

The three top-level input keys are exactly:

- sourceTransport: the complete output of the frozen decoder for the original nine source-review files.
- publicationTransport: the complete output of the frozen decoder for the original sixteen publication-review files.
- external: an object with sourceReview and publicationReview.

Each external review observation has exactly run, jobs, artifacts, workflow, helper and terminal.

Run, jobs and artifacts remain original JSON response text strings. Workflow and helper retain the existing original Contents REST text path and additionally accept the two explicit file-observation formats below, encoded as JSON text strings. For the cloud GitHub fetch tool, use structuredContent.content as REST JSON only when it actually is that response. A decoded file or a constructed Contents REST wrapper is not an original REST observation.

| Key | Actual request for that review execution |
| --- | --- |
| run | GET repos/jeep-jim/OSMINOG-Releases/actions/runs/{run}/attempts/{attempt} |
| jobs | GET repos/jeep-jim/OSMINOG-Releases/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100 |
| artifacts | GET repos/jeep-jim/OSMINOG-Releases/actions/runs/{run}/artifacts?per_page=100 |
| workflow | GET repos/jeep-jim/OSMINOG-Releases/contents/{review-workflow-path}?ref={actual-review-sha} |
| helper | GET repos/jeep-jim/OSMINOG-Releases/contents/{review-helper-path}?ref={actual-review-sha} |

Source review paths are .github/workflows/review-mouse665-windows-source.yml and tools/mouse665-windows-source-review.py. Publication review paths are .github/workflows/review-mouse665-windows-publication.yml and tools/mouse665-windows-publication-review.py.

Original Contents API records must retain type, encoding, path, sha, size and base64 content. Their existing checks remain unchanged. Other original fields remain available in the report.

### Optional file observations with explicit provenance

For sourceReview only, the completed publication reviewer already exports genuine R workflow/helper Contents records in its original `source-review-api.json`. Reference those records directly:

```javascript
sourceReview.workflow = JSON.stringify({format:'publication-transport-record',file:'source-review-api.json',field:'workflow'});
sourceReview.helper = JSON.stringify({format:'publication-transport-record',file:'source-review-api.json',field:'helper'});
```

The assembler supplies this context only from the already verified publication transport. It rehashes and reparses the original file text, binds the observed R execution, selects the exact field and checks the existing frozen Contents predicates plus its frozen Git blob. The existing post/source-review comparison still runs. Final `fileObservations` records the original transport file identity, the actual Q execution and original nested REST record. `originalHTTPTextClaimed:false` prevents presenting a local reserialization as original HTTP text. No separate or caller-supplied parsed cache supplies that authority.

For publicationReview only, Q does not export its own Contents records. The GitHub connector can supply an authentic Base64 file observation at the actual Q execution SHA. Save the complete returned `structuredContent` as JSON text, preserving `content, encoding, sha, display_url, display_title`, then use:

```javascript
publicationReview.workflow = JSON.stringify({format:'github_fetch_file.structuredContent',response:savedWorkflowConnectorJSONText});
publicationReview.helper = JSON.stringify({format:'github_fetch_file.structuredContent',response:savedHelperConnectorJSONText});
```

Fetch each file with `github_fetch_file` at the actual review execution commit and `encoding:'base64'`. The adapter requires the exact immutable commit/path URL, strict Base64 and UTF-8, the frozen content SHA256 and frozen Git blob. The four Git blob constants are derived from the exact frozen helper/workflow bytes; controlled checks recompute the Q blobs from the actual fetched bytes. It never constructs a REST wrapper. Final provenance identifies `github_fetch_file.structuredContent`, preserves the original parsed connector result and saved response identity, and explicitly sets `originalContentsRestBody:false`. The original saved connector JSON text remains inside the external observation; its outer descriptor and inner response bytes are both rehashed in the input ledger.

These options affect four external file observations only. They do not relax the actual execution, job, artifact, terminal, native evidence, public stream or completed-reader checks. The legacy all-REST path retains its existing output shape and checks.

terminal is the explicit receipt for the actual job-log response used by the decoder:

    {
      runId: actualNumericReviewRun,
      attempt: actualNumericReviewAttempt,
      jobId: actualNumericReviewJob,
      size: actualUtf8LogByteCount,
      sha256: actualOriginalUtf8LogSHA256
    }

The downloaded log byte hash includes its timestamp prefixes and any narrowly allowed timestamp BOM. The receipt is bound to the actual single successful review job and to decoder.log. Do not derive jobId from log text or invent a terminal receipt without having obtained that job's original log.

The source review run/jobs/artifacts can use the already captured original successful observation; the post adapter independently re-reads the source review and supplies source-review-api.json. Its original workflow/helper records can be referenced as above. Publication review run/jobs/artifacts are observed after complete success; its file observations may use the explicit connector alternative. This is not a request for a recursive result-ZIP verifier.

## V8 invocation

The following variables stand for actual already fetched text/decoder outputs, not example acceptance evidence:

    const create = new Function(builderSource +
      "\nreturn createMouse65WindowsFinalAudit;")();
    const assembler = create({decoderSource, contractText});

    const result = assembler.assemble({
      sourceTransport: decodedSourceLog,
      publicationTransport: decodedPublicationLog,
      external: {
        sourceReview: originalSourceReviewObservation,
        publicationReview: originalPublicationReviewObservation
      }
    });

    if (result.state === "PENDING_EVIDENCE") {
      // Preserve issues and pending status. Do not publish a positive audit.
    } else {
      const completeJsonText = assembler.serialize(result) + "\n";
      // Persist these exact new report bytes and record their size/SHA256.
    }

Use assembler.expectedFiles.source/publication as the independent closed file lists when calling the frozen decoder. The result-manifest.json identity is computed by that decoder from the final complete manifest; it is not a tenth or seventeenth BEGIN/PART file.

Keep the two original terminal logs, decoded outputs, API response texts and any original saved connector response texts. The assembler rehashes original file texts and base64-decoded raw files before and after assembly. Mutable decoder .value and .rawBundles caches are not authority. The original text is reparsed with the frozen duplicate-free, finite JSON parser.

Use assembler.serialize, not JSON.stringify, to write the final report. Unsafe integer lexemes remain exact decimal integers; a normal JSON.stringify would turn the decoder's LosslessInteger wrapper into a different JSON object. The report's input identity ledger always refers to original input bytes, not to its newly serialized representation of a parsed object.

## Field mapping

| Report section | Original authority and binding |
| --- | --- |
| executions.source | source/api-final.json run/jobs/artifacts/workflow; exact accepted pin source/run/attempt, four job pins and five full archive maps |
| executions.sourceReview | Actual external run/jobs/artifact records, original Contents records or explicitly referenced original Q transport records, accepted-source.reviewExecution/reviewHelper and complete source terminal identity |
| executions.publisher | publication/publisher-api-final.json, exact receipt publisher/run/attempt, five successful jobs and four artifact API records |
| executions.publicationReview | Actual external post-review run/jobs/artifact records, original Contents records or labeled authentic connector file observations, publication-review-status.execution, exact immutable adapter/workflow and complete post terminal identity |
| candidate | accepted-pin.files.windows, identical candidate member map, raw installed package identity |
| nativeInstances.windows/windows-modern | Original summary.json identity equals accepted-source.verified.native[purpose].summary; parsed summary source/execution/package/installed/signature fields equal that original verdict |
| nativeInstances.fresh-windows | Original fresh summary identity equals independent-native-acceptance.native.summary; source stays candidate, execution is publisher |
| nativeInstances.*.upgrade | Original upgrade-acceptance.json equals summary.upgrades[0] and the corresponding original actual56Upgrade verdict; the two raw path envelopes bind original write/read/native/startup JSON bytes |
| nativeInstances.*.owner | Original owner-summary.json identity equals the separately replayed owner identity; its parsed report equals summary.owner, and all inventoried files and every dynamic original owner JSON bind to the source/fresh ZIP member map |
| nativeInstances.*.signedIn56Upgrade | Original account-upgrade-acceptance.json identity equals the separately replayed signedIn56Upgrade identity; its parsed report equals summary.accountUpgrade, and every inventoried file plus all four actual process-chain JSON sets bind to the source/fresh ZIP member map |
| authenticode | Original authenticode.json from all three native instances; status and signer fields are retained without inferring reputation or a physical-device result |
| sourceAuxiliary | Original renderer/public-readiness/public-services JSON with original byte identities; public capability is the exact integer persistentDeviceSessionsVersion=1 with required/ready flags |
| unchangedVerdicts | The original accepted-source, native replay and post-review status records are retained; native.independentPublicPackageStreamsCompleted remains false |
| publicBytes | Separate new anonymous GitHub EXE full-stream receipt and unchanged site-reader result with its same-origin HEAD/full GET/Range fields |
| publication | Original receipt.json, archived site result, current release/tag snapshot, activated Windows feed, complete registry maps, predecessor snapshots and accepted Mac anchor |
| inputIdentities | Every consumed original canonical output, manifest, raw exported file, terminal log, external API response text, and optional file-observation descriptor/original connector text |
| implementation | Exact dependency identities plus identity of the executed factory function text; the enclosing persisted Git file/commit remains the runbook provenance |

The assembler checks file/envelope/metadata cross-bindings. It does not recompute UI, profile, timing, pixel, trust-event or upgrade semantic verdicts. Original full reports and their reader verdicts remain available for that purpose.

## Verification levels

- Original source evidence: all five ZIPs and full member inventories were verified by the immutable successful source-review process.
- Source review transport: complete original terminal protocol and exact external successful job/artifact metadata.
- Source review result ZIP at final audit: actually downloaded and fully inventoried by the post adapter; its closed nine-file map plus result-manifest.json must match the original source terminal byte identities.
- Publisher evidence: three full ZIP/member inventories from the unchanged native wrapper; prepared artifact is explicitly metadata-only in this independent re-reader.
- Last post-review result: complete terminal and successful immutable execution plus artifact API metadata are sufficient. Its result ZIP is deliberately reported as not independently downloaded here. There is no additional recursive archive gate.

The source/native reports retain publicChannelDownloadVerified=false. The two separate new public streams establish public package bytes. HTTP headers or other measurements not explicitly emitted are not reconstructed: the report attributes those guarantees to the exact frozen reader.

## Failure behavior and test scope

assemble returns PENDING_EVIDENCE with pass:false, finalReportGenerated:false and an explicit issue for missing, malformed, mixed or unbound inputs. It sets no physical-device acceptance flag. It never fills unknown fields with guessed values. Programmer/input exceptions also prevent a positive final output.

The controlled tests exercise the actual frozen decoder and actual committed workflow/helper bytes. API IDs, jobs, transport payloads and small upgrade envelopes in these tests are visibly synthetic. Controls cover substitutions, incomplete metadata, wrong attempts/runners/repositories, timestamp/BOM and original hashes, raw base64/UTF8/JSON, envelope/member/startup identities, installed byte comparison, numeric serialization and final pending behavior.

The separate `tools/test_mouse665_windows_final_observations.cjs` adds 17 file-observation controls using authentic saved Base64 connector responses for the frozen Q workflow/helper at commit `0128e38490cedac9c48f3379f035b4a77dd0e5c0`. The two original observations are under `docs/desktop/evidence/mouse665-windows-final-observation-inputs/`. These controls invent no run, job or artifact IDs and construct no whole acceptance graph. They cover exact bytes/Git blobs/provenance and refusal of substituted commits, paths, blobs, encoding, Base64, UTF-8, duplicate JSON, fabricated REST fields and missing/wrong source-transport references. No completed Q transport existed when this compatibility preparation was made; the successful source-reference path must consume the real Q output when available, rather than a fabricated positive receipt.

The adjacent mouse665-windows-final-audit-tests.json records the actual controlled test execution, runtime, counts and exact fileInputs for this preparation. The original 92-control report from immutable checkpoint 23d5becec380d15a00099c4a23fa8e35e387187a (SHA256 8a43a75996fd95158fbff1f68e2509324417a222a10271dc29f759b9f075ca23) is preserved separately as historical evidence and does not validate these repinned bytes. Owner tests reject mismatched source, execution, package or installed binary; missing integrated owner acceptance, altered owner-summary hashes, missing inventoried files and unexported dynamic JSON; and physical-device claims. The standalone signed56 tests additionally reject an unsigned fixture, Boolean-only nested verdict, missing migration acceptance, absent or substituted process-chain JSON, changed inventory members and mismatched source/execution/candidate/installed bytes. Capability tests reject Boolean/string/non-integer substitutes for the observed integer version. The decoder has a separate **86/86** report. These are implementation-control results, not real source/native/publication evidence.

No complete fake native acceptance graph is generated. Complete successful final assembly awaits real accepted source and publication evidence. Node, Python, Windows, browser, package downloads and external API requests are not executed by the test module.

## Reproduce the controlled tests

Load the test source and call runMouse65WindowsFinalAuditTests(factory, decoderSource, contractText, actualFiles). actualFiles maps each path below to the exact Git readback object with plaintext content and its Git blob sha:

- .github/workflows/review-mouse665-windows-source.yml
- .github/workflows/review-mouse665-windows-publication.yml
- tools/mouse665-windows-source-review.py
- tools/mouse665-windows-publication-review.py
- tools/mouse665-windows-publish.py

These test-only file objects differ from the raw REST JSON texts required for real external review observations. The readiness prefix regression reads PROOF_NAMES from the exact frozen publisher bytes; the ordering regression accepts equal second-resolution timestamps, preserving the unchanged publisher adapter's <= check.

## Additional65 raw receipts

The source and fresh native inventories must retain `mouse65-native/notebook/capture-preservation65.json`. Both source native archives and the fresh publisher archive are replayed through their exact pinned source readers. The source export additionally retains `capture-preservation65/summary.json` and `start-page/start-ui.json` under `proofs/ui-contracts/`. The assembler binds their original bytes to the full ZIP inventories and includes their unmodified reports. Scenario counts, original images, input provenance and pixel assertions remain the responsibility of those pinned independent source readers; no synthetic acceptance is added.


## Workspace and native-menu original evidence

All primary, modern and fresh native inventories require28 workspace continuation originals (20JSON,7PNG,1log) and28 layout-menu originals (8JSON,20PNG). The28 JSON files are exported byte-for-byte; PNG and log identities remain in the complete verified ZIP/member inventories. The owner binding requires the original three-process continuation and exact log hash. Actual kernel lifetimes, protected profiles, native dialog input, native-menu ownership and pixels remain decisions of the independently replayed source-owned readers. No controlled fixture is accepted as installed evidence.


## Separate Windows SystemMenu evidence

The actual Alt+Space SystemMenu adds 21 required owner originals: one windows-system-menu-capture65.json and 20 PNG. Its original input transcripts remain embedded in that unchanged JSON. Together workspace28, layout-menu28 and SystemMenu21 contain 77 originals: 29 JSON, 47 PNG and one log. Source primary, modern and fresh inventories require every member, and every JSON is exported as original bytes. The source-owned reader decides actual HMENU/UI-thread ownership, acknowledged input, pixel integrity and acquisition refusal; controlled assembler tests do not replace installed acceptance.
