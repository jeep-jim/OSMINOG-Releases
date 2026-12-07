# Read-only hosted review of the complete Mouse64 Windows source

## Purpose and activation boundary

This separate workflow re-reads existing successful source evidence when the
interactive executor is unavailable. It never rebuilds or installs a candidate,
publishes a release, changes a channel, updates a branch or sends an account,
room or file mutation.

The reviewed preparation branch is `mouse/prepare64-windows-review`.
It does not match the workflow's push trigger. Its parent is the unchanged
Windows publisher checkpoint `762624b93db92a63140707c9b45e4ae121a760ce`.
Only four new review files are added; existing publisher files and its
`NOT_READY` pin are unchanged.

Root reviews the complete helper commit before creating the independent trigger
branch `mouse/review64-windows-source`. Root must first observe the exact
Windows source attempt completed successfully with all four jobs and five
artifacts, then fill the three null identity fields in
`tools/mouse664-windows-source-review.json`. A null specification refuses
execution. The helper also requires the exact trigger branch, workflow,
repository and immutable review commit at runtime.

The review job grants only `contents: read` and `actions: read`.
Checkouts do not persist credentials. The helper restricts its publisher API
adapter to GET requests. It calls the frozen publisher's preparation/readers,
never its publication phase. The existing public readiness probe performs
HTTPS GET and STUN Binding requests; its account, room and file mutation counts
remain zero. The only new remote output is the Actions review evidence artifact.

## Exact acceptance chain

1. Fetch the source attempt and require completed success, the exact source SHA,
   source repository, branch and workflow. Require the complete four-job list,
   with exact successful job IDs, names, runner labels and attempt bindings.
2. Require the complete five-artifact list. Each archive must belong to the same
   source/repository and be created within its expected successful job. Verify
   GitHub's exact archive size and SHA-256 after a full download.
3. Read every ZIP member to EOF, checking CRC, complete byte size and SHA-256.
   Reject unsafe paths, duplicates, case collisions, encryption, links, special
   files and the frozen reader's size limits. Bind every member in the candidate
   pin. No partial map or inferred native success is accepted.
4. Reconstruct the final Mac64 anchor from its already accepted exact publication
   and website ZIP identities. Read all members independently. The frozen Mac
   prerequisite reader then checks all five successful Mac publisher jobs, the
   successful Mac source, immutable release/tag snapshot, exact receipts, current
   feeds and full anonymous GitHub/site DMG GET plus HEAD and Range.
5. Call the unchanged `mouse664-windows-publish.py.prepare` from the exact
   checkpoint. A transport-only adapter moves the already downloaded, rehashed
   ZIPs into its requested paths. It does not alter any validator or return
   synthetic validation results. Every ZIP is downloaded once, every extraction
   creates ordinary files with one link, and no candidate is rebuilt.
6. The frozen preparation verifies the exact source checkout and final Mac
   ancestry; complete candidate inventory; both native Windows runner proofs;
   identical installed executable/ASAR/native-addon bytes; both actual published
   Windows56 upgrade paths on each runner; primary candidate/proof binding; all
   renderer families; raw public readiness; and a fresh public readiness probe.
7. Re-read every original source member after the complete reader chain, require
   ordinary single-link identities, repeat whole source/API identity checks,
   and require canonical channels and all tracked source/reader/helper files to
   remain unchanged. The repository publisher pin must still be `NOT_READY`.

The candidate pin is internal and outside the uploaded results while these
checks run. A failure produces a bounded `review-status.json` with
`pass=false` and `readiness=NOT_READY`; no accepted candidate file is
retained in the result artifact.

## Review output and complete log transport

A successful job writes these canonical ASCII JSON files:

- `accepted-pin.json`: complete candidate publisher pin, including all five
  full source archive/member maps and both complete Mac archive/member maps.
- `accepted-source.json`: exact source/run/attempt, all frozen verification
  results, source member counts, reader commit, helper hash, review execution,
  unchanged-original and unchanged-repository-pin assertions.
- `source-provenance.json` and `api-final.json`: the final independent
  GitHub source lifecycle, successful jobs, artifact and workflow bindings.
- `macosPublished.json` and `protected-feeds.json`: the accepted fixed
  Mac prerequisite and protected canonical channel blobs.
- `contract-fields.json`: source acceptance facts for root's final
  publisher contract, explicitly retaining false Windows publication, fresh
  publisher and website completion flags.
- `review-status.json` and `result-manifest.json`: complete result status
  and every exported file's size, SHA-256 and log-part count.

The workflow artifact is `mouse64-windows-source-review-N`, where N is this
review workflow's attempt. It contains review results only; original candidate
and native evidence remain in the exact source archives.

The helper emits the same complete canonical JSON bytes in bounded log chunks:

1. `MOUSE64_REVIEW_BEGIN` followed by a JSON record containing file name,
   byte size, SHA-256, total part count and `canonical-ascii-json` encoding.
2. `MOUSE64_REVIEW_PART` records contain file name, zero-based index and a
   JSON-escaped `data` string of at most 4096 ASCII characters.
3. `MOUSE64_REVIEW_END` repeats the exact name, byte size and SHA-256.
4. `MOUSE64_REVIEW_MANIFEST` contains the complete per-file manifest.

Root first verifies the completed successful review job/run/attempt and exact
review commit. For each file, require one BEGIN and END, exactly all distinct
indices 0 through parts-1 in order, parse each record's JSON string, concatenate
the decoded data and encode ASCII. Require the complete byte length and SHA-256
to match BEGIN, END and the final manifest, then parse the reconstructed JSON.
Never accept a truncated, repeated, missing or failed-job stream. Total exported
JSON is bounded at 16 MiB, and no line approaches GitHub's 64 KiB line boundary.

The result is `READY_CANDIDATE_FOR_REVIEW`, not Windows publication.
Root must review the complete pin and commit only the final pin/contract to the
separate Windows publisher branch. Its unchanged five-job publication workflow
still performs its own preparation, a fresh Windows installation, both real56
upgrades, release/feed activation and full public website readback.

Physical user-device verification and full acceptance remain false. No public
Windows64 or final task-completion claim follows from this review alone.

## Validation of this preparation

The interactive executor is offline. This proposed helper and workflow have
been inspected against the exact frozen publisher interfaces and the immutable
source workflow. Python execution and YAML parsing are not claimed here; the
hosted job must execute the helper and all unchanged readers before any result
can be accepted. The reviewed preparation branch itself has no push-triggered
workflow and does not activate this review or any publisher.
