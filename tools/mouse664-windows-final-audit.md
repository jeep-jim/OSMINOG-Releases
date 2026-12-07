# Windows64 final audit assembler

This is a new report assembler for the frozen input contract. It is not the unavailable historical 32,554-byte local generator. It performs no network requests, ZIP downloads, native tests, source builds, publication, workflow activation or ref updates.

The input authorities remain the unchanged hosted source review, frozen publisher/native readers, and hosted publication review. This module binds their completed outputs and retains their original measured reports. No result in the test report represents a real accepted source or publication.

## Immutable dependencies

Load these exact files before using the factory:

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| tools/mouse664-review-transport.cjs | 23552 | e156ddb5016a308a2385506c1fd0134c80d61540978728ab5674e6f76063545d |
| tools/mouse664-windows-final-report-contract.json | 19049 | c8383da1e197f58c36f7dd5aa4c89ee81ab4325e9cbbb212726eb954b2fc8b89 |

The factory independently checks these byte identities before compiling the decoder. The decoder and contract are ASCII. The builder itself is ordinary JavaScript and works in functions.exec V8 without Node, filesystem or network.

The review execution commits are **not** the preparation commit. Source and publication spec children receive their actual later SHA/run/attempt, taken from accepted review status and bound to actual API observations. No candidate or review run ID is compiled into this module.

## Actual inputs

The three top-level input keys are exactly:

- sourceTransport: the complete output of the frozen decoder for the original nine source-review files.
- publicationTransport: the complete output of the frozen decoder for the original sixteen publication-review files.
- external: an object with sourceReview and publicationReview.

Each external review observation has exactly run, jobs, artifacts, workflow, helper and terminal.

The first five values are **original JSON text strings from the GitHub REST response**. For the cloud GitHub fetch tool, use the response structuredContent.content only when it is that raw JSON response. Do not pass the decoded fetch_file wrapper or a hand-assembled file object.

| Key | Actual request for that review execution |
| --- | --- |
| run | GET repos/jeep-jim/OSMINOG-Releases/actions/runs/{run}/attempts/{attempt} |
| jobs | GET repos/jeep-jim/OSMINOG-Releases/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100 |
| artifacts | GET repos/jeep-jim/OSMINOG-Releases/actions/runs/{run}/artifacts?per_page=100 |
| workflow | GET repos/jeep-jim/OSMINOG-Releases/contents/{review-workflow-path}?ref={actual-review-sha} |
| helper | GET repos/jeep-jim/OSMINOG-Releases/contents/{review-helper-path}?ref={actual-review-sha} |

Source review paths are .github/workflows/review-mouse664-windows-source.yml and tools/mouse664-windows-source-review.py. Publication review paths are .github/workflows/review-mouse664-windows-publication.yml and tools/mouse664-windows-publication-review.py.

The Contents API records must retain type, encoding, path, sha, size and base64 content. These are checked against the frozen helper/workflow byte digests. Other fields remain available in the report as original parsed API observations.

terminal is the explicit receipt for the actual job-log response used by the decoder:

    {
      runId: actualNumericReviewRun,
      attempt: actualNumericReviewAttempt,
      jobId: actualNumericReviewJob,
      size: actualUtf8LogByteCount,
      sha256: actualOriginalUtf8LogSHA256
    }

The downloaded log byte hash includes its timestamp prefixes and any narrowly allowed timestamp BOM. The receipt is bound to the actual single successful review job and to decoder.log. Do not derive jobId from log text or invent a terminal receipt without having obtained that job's original log.

The source review API can be the already captured original successful observation; the post adapter independently re-reads the source review and supplies source-review-api.json. Publication review API is observed after its complete success. This is not a request for a recursive result-ZIP verifier.

## V8 invocation

The following variables stand for actual already fetched text/decoder outputs, not example acceptance evidence:

    const create = new Function(builderSource +
      "\nreturn createMouse64WindowsFinalAudit;")();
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

Keep the two original terminal logs, decoded outputs and original API response texts. The assembler rehashes original file texts and base64-decoded raw files before and after assembly. Mutable decoder .value and .rawBundles caches are not authority. The original text is reparsed with the frozen duplicate-free, finite JSON parser.

Use assembler.serialize, not JSON.stringify, to write the final report. Unsafe integer lexemes remain exact decimal integers; a normal JSON.stringify would turn the decoder's LosslessInteger wrapper into a different JSON object. The report's input identity ledger always refers to original input bytes, not to its newly serialized representation of a parsed object.

## Field mapping

| Report section | Original authority and binding |
| --- | --- |
| executions.source | source/api-final.json run/jobs/artifacts/workflow; exact accepted pin source/run/attempt, four job pins and five full archive maps |
| executions.sourceReview | Actual external source-review REST records, accepted-source.reviewExecution/reviewHelper, complete source terminal identity |
| executions.publisher | publication/publisher-api-final.json, exact receipt publisher/run/attempt, five successful jobs and four artifact API records |
| executions.publicationReview | Actual external post-review REST records, publication-review-status.execution, exact immutable adapter/workflow and complete post terminal identity |
| candidate | accepted-pin.files.windows, identical candidate member map, raw installed package identity |
| nativeInstances.windows/windows-modern | Original summary.json identity equals accepted-source.verified.native[purpose].summary; parsed summary source/execution/package/installed/signature fields equal that original verdict |
| nativeInstances.fresh-windows | Original fresh summary identity equals independent-native-acceptance.native.summary; source stays candidate, execution is publisher |
| nativeInstances.*.upgrade | Original upgrade-acceptance.json equals summary.upgrades[0] and the corresponding original actual56Upgrade verdict; the two raw path envelopes bind original write/read/native/startup JSON bytes |
| authenticode | Original authenticode.json from all three native instances; status and signer fields are retained without inferring reputation or a physical-device result |
| sourceAuxiliary | Original renderer/public-readiness/public-services JSON with original byte identities |
| unchangedVerdicts | The original accepted-source, native replay and post-review status records are retained; native.independentPublicPackageStreamsCompleted remains false |
| publicBytes | Separate new anonymous GitHub EXE full-stream receipt and unchanged site-reader result with its same-origin HEAD/full GET/Range fields |
| publication | Original receipt.json, archived site result, current release/tag snapshot, activated Windows feed, complete registry maps, predecessor snapshots and accepted Mac anchor |
| inputIdentities | Every consumed original canonical output, manifest, raw exported file, terminal log and original external API response text |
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

No complete fake native acceptance graph is generated. Complete successful final assembly awaits real accepted source and publication evidence. Node, Python, Windows, browser, package downloads and external API requests are not executed by the test module.

## Reproduce the controlled tests

Load the test source and call runMouse64WindowsFinalAuditTests(factory, decoderSource, contractText, actualFiles). actualFiles maps each path below to the exact Git readback object with plaintext content and its Git blob sha:

- .github/workflows/review-mouse664-windows-source.yml
- .github/workflows/review-mouse664-windows-publication.yml
- tools/mouse664-windows-source-review.py
- tools/mouse664-windows-publication-review.py
- tools/mouse664-windows-publish.py

These test-only file objects differ from the raw REST JSON texts required for real external review observations. The readiness prefix regression reads PROOF_NAMES from the exact frozen publisher bytes; the ordering regression accepts equal second-resolution timestamps, preserving the unchanged publisher adapter's <= check.
