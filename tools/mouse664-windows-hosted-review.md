# Read-only Windows64 hosted review

This checkpoint proposes transport and orchestration for the existing release
acceptance readers. It does not activate either review branch or the publisher.
Both review specifications remain incomplete until root supplies exact
successful run identities. No source or publisher is accepted by this document.

## Source acceptance

The existing workflow and publisher readers stay unchanged. The source helper
adds only the final source-readback-files.json output after all existing gates.

The bundle has schema 1, kind source-readback-files, the exact source execution
binding and a files map. Each prepared-relative name maps to size, sha256,
encoding=base64 and data. Decoding restores original raw bytes; the JSON reports
inside that encoding are not reserialized. Native entries must match complete
source archive member pins. The fixed files are:

- prepared.json, public-services.json and macos-anchor/verified-macos.json;
- each source runner's summary, package inspection, Authenticode, avatar,
  notebook, documents, connections and tools summaries, plus tools64-controls;
- every already-inventoried JSON strictly under upgrades/windows56, with the
  exact eight main upgrade/update-button/read/write files mandatory;
- the renderer and public-readiness summaries.

The original canonical result/log bound remains 16 MiB across all output files.
An oversized or missing raw export refuses the result without truncation.
Complete source acceptance still needs all four source jobs and five archives,
every CRC/member hash, both native installations, real56 upgrade paths, exact
package binding, renderer and public/Mac prerequisite checks. The repository
publisher pin remains NOT_READY during this independent source review.

## After the complete five-job Windows publisher succeeds

The separate workflow review-mouse664-windows-publication.yml runs only on
mouse/review64-windows-publication, with contents:read and actions:read.
Root fills tools/mouse664-windows-publication-review.json with:

- exact completed publisher commit, run and attempt and exact source SHA;
- exact previously completed hosted source-review commit, run and attempt;
- that review result ZIP's ID, exact name, size and SHA256.

It checks out the immutable original reviewer66f20d316ed8c66c1ca418823a45af25b7f2eda3
and publisher762624b93db92a63140707c9b45e4ae121a760ce separately. The original
inventory23da17 and native wrapper6ed96 stay byte-identical there even though
the source helper in the new review checkpoint exports more data. The activated
publisher and source are also checked out at exact SHAs. Reader dependencies
come from the source lockfile and Node22.23.5; npm scripts do not run.

The adapter performs these read-only operations:

1. Require whole completed successful source-review and publisher attempts,
   exact workflows, all jobs/runners, and complete artifact metadata.
2. Download the source review ZIP once, verify its full identity/CRC/member map,
   complete canonical result manifest, exact source-helper bytes/execution and
   all exported raw source identities. The active publisher pin must equal the
   accepted source pin. Re-read the original source4/5 API identities.
3. Download only the exact source candidate ZIP, once, and the three publisher
   fresh/publication/website ZIPs, once each. It does not download either source
   native ZIP again, or the larger prepared-publisher ZIP. That fourth publisher
   artifact is still verified as an exact consumed metadata/provenance record.
4. Invoke unchanged verify-publisher-proofs.py. It rereads every member of the
   three proof archives, runs the exact fresh native and both56 upgrade readers,
   and compares source/fresh installed executable, ASAR and native-addon bytes.
5. Verify the current exact release/tag/asset metadata, canonical registry,
   protected feeds and immutable predecessor snapshots. Stream the real GitHub
   EXE through unchanged anonymous_asset, then run unchanged site.py for
   anonymous same-origin full EXE GET/SHA, HEAD/Range, cards/localized pages,
   catalog/script and before/after public feeds. Public EXE streams do not save
   another package file.
6. Re-read complete API/registry/release identities, rehash all canonical input
   files and source/publication archives, and preserve the complete results.

The original independent-native-acceptance.json retains its truthful
independentPublicPackageStreamsCompleted=false flag because that frozen wrapper
does not perform public requests. A separate final publication-review-status
can set that flag true only after both real public requests and all final
immutability checks succeed. Physical user-device verification and
fullAcceptance remain false. Neither review starts a publication.

## Durable and log transport

Each successful job uploads one result artifact with fourteen-day retention.
The final public review exports the accepted source records, source review
run/job/artifact provenance, whole publisher API/ZIP pins, original receipt and
website result, the independent fresh/native result, new GitHub/site readbacks,
registry/release snapshots and byte-preserving selected raw proof files.

The source-readback-files bundle is forwarded unchanged. A corresponding
publication-readback-files bundle contains fresh native/feature/upgrade raw
JSON, publication receipt/public-services, every archived website member and
every new independent website output, plus original wrapper/API/readback bytes.

All output is emitted as bounded canonical ASCII JSON through the existing
MOUSE64_REVIEW_BEGIN, PART, END and MANIFEST protocol (4096 characters per
part). Root must first confirm the exact review commit/run/attempt and whole
review job/run success; then refuse missing, repeated, out-of-order, extra or
truncated parts and verify every size/SHA against both markers and manifest.
An artifact or partial log from a failed job never constitutes acceptance.
The unchanged 16 MiB combined output bound fails closed; it never silently
omits a proof. The durable artifact is the alternative if a client log retrieval
limit truncates an otherwise complete job log.

## Validation status

This proposal is statically reviewed code and immutable Git object transport.
The local executor is offline, so no Python runtime, network stream, native
acceptance or newly added hosted workflow execution is claimed. The existing
source21 portable/native CI is separate. Root reviews this proposal before
persisting a preparation reference and supplies successful final specifications
before activating either read-only review branch.
