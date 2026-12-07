# Local independent Windows64 source acceptance

This tool independently re-reads a complete successful Windows64 source attempt
using the unchanged Windows publisher readers from
`762624b93db92a63140707c9b45e4ae121a760ce`. It shares the single canonical
download/extraction owned by the source reviewer. It does not download or
extract another Windows candidate, run a native application, rebuild a package,
change repository pins or perform remote mutations.

## Frozen executable boundary

Before importing either helper, the tool requires the exact SHA-256 of the
sibling `mouse664-windows-source-review.py`:
`23da17a567777b51a87cadba307f56d6745867b668337bfa841080cfa079bcfd`.
This is the separately reviewed hosted helper with the strict ZIP
`orig_filename == filename` guard.

The exact frozen publisher file set is defined directly in the script:

| File | SHA-256 |
| --- | --- |
| `tools/mouse664-windows-publish.py` | `c8e317b66b80ab3f32d0403512804099a1772d10a827101d31462926daee4795` |
| `tools/mouse664-windows-site.py` | `5e5e7947eb87aae0e668b436407da241e643b841b54f4a2da064709376b34ddc` |
| `tools/mouse664-windows-pin.json` | `229e70c5e3829bf7814202d34285de786119834d3ef3884e5181f5f2ba77e677` |
| `tools/mouse664-windows-publication-contract.md` | `794672d8a90977261cae971194d341a2e47a6337bc90ac963b48466225ac0e59` |

The verified byte buffers are compiled and executed directly; a subsequent
unchecked file read cannot substitute the imported code. The source reviewer
also independently checks the tool's own published commit/hash before invoking
it. The same helper, publisher/template and tool bytes must remain unchanged
after the reader chain.

## Inputs

The source reviewer independently captures the exact successful source attempt
and complete API lists. The API capsule has exactly these top-level fields:

- `schema` equal to 1; `source` as a complete commit SHA; positive integer
  `run` and `attempt`; `readAtUTC` recording the API collection time.
- `runRecord`: the source run-attempt response.
- `jobsRecord`: the complete attempt-specific jobs response, including
  `total_count` and all four raw jobs.
- `artifactsRecord`: the complete source run-artifacts response, including
  `total_count` and all five raw artifacts.
- `workflowText`: decoded immutable Contents bytes for
  `.github/workflows/mouse-windows-ui64.yml` at the same exact source SHA.
- `mac`: current immutable prerequisite responses named
  `source-run`, `source-jobs`, `publisher-run`, `publisher-jobs`,
  `publisher-artifacts`, `release`, `tag`, `main-ref`, `main-commit`,
  `main-tree` and `current-feed`. The last is decoded Mac feed text.
- `registry`: `commit`, `tree`, `blobs` and `leaves` derived from that
  complete recursive main tree. The tool requires `truncated=false`, unique
  paths and exact equality of both derived maps with the raw tree response.

The authenticated API collector is outside this local program. The program
takes an initial immutable byte snapshot and reads that snapshot with the
frozen strict JSON reader. The transport adapter restores the Contents API's
base64 wire encoding from the connector's decoded text and returns the captured
raw records. It refuses all unknown endpoints and non-GET operations; validation
functions and their results are unchanged. The original API input and copied
snapshot must retain the exact initial bytes through completion.

The single canonical download directory contains all five `purpose.zip`
and `purpose-pin.json` files, plus this already extracted tree:

- `prepared/proofs/public-readiness`
- `prepared/proofs/ui-contracts`
- `prepared/proofs/windows`
- `prepared/proofs/windows-modern`
- `prepared/candidates/windows`

The Mac prerequisite directory contains the exact small publication and website
ZIPs, their ordinary extracted directories, and `macosPublished.json`.
Their entire hashes, CRCs, member maps, raw receipts, final source/publisher
lifecycle, release/tag snapshot and current canonical feed are rechecked.
No Mac package or source archive is downloaded by this local review.

## Reader environment and invocation

Use the same Node 22.23.5 version as the source/publisher workflows. Portable
dependencies can be installed outside the source checkout by copying its exact
desktop package.json and lockfile into a separate directory and running
`npm ci --ignore-scripts --no-audit --no-fund` there. No Electron runtime download,
native build or candidate build is required. Set `NODE_PATH` to that exact
installation's node_modules.

The restored local environment used for this task is:

- Node: `/tmp/mouse64-reader-deps/node-v22.23.5-linux-x64/bin/node`.
  The official archive SHA-256 is
  `cdeb8670a0c81f51b4dc4ac61919f9b1ad917b304bf8221eb939570663d240f8`.
- Modules: `/tmp/mouse64-reader-deps/locked-desktop/node_modules`.
  Desktop lock SHA-256:
  `dd4779eb2f443d5fc3af2da093bdbdbf263ec142fa4c15ec77107fba82404c64`.
- Runtime receipt: `/tmp/mouse64-reader-deps/reader-runtime.json`.

For the eventual successful source directory, run:

```bash
NODE_PATH=/tmp/mouse64-reader-deps/locked-desktop/node_modules \
PATH=/tmp/mouse64-reader-deps/node-v22.23.5-linux-x64/bin:$PATH \
python3 -B tools/mouse664-windows-local-source-review.py \
  --publisher /workspace/scratch/45f4a6378df3/windows64-publisher \
  --source-tree /workspace/scratch/45f4a6378df3/windows64-review \
  --downloads /tmp/mouse64-win-sourceN \
  --macos /tmp/mouse64-publisher \
  --api /tmp/mouse64-win-sourceN/independent-api-final.json \
  --output /tmp/mouse64-win-sourceN-review
```

Replace N with the one complete successful attempt's candidate directory.
Never substitute artifacts from failed or different attempts. The output
directory must be new and disjoint from the source, publisher, canonical
downloads, Mac evidence and API input paths, including their ancestors.

## Acceptance and output

Whole-run success, all four exact successful jobs and all five exact archives
are required before an internal review pin is created. Every ZIP is independently
read completely, CRC/hash checked and compared with the canonical downloader's
complete pin. Every extracted source file is rehashed and must remain ordinary
with one link; roots and intermediate directories cannot be links.

The internal pin is outside the original proof/candidate directories. Only the
small already accepted Mac receipt directories are copied into a preparation
envelope. The frozen `configure`, `source_provenance` and
`verify_prepared` functions then verify the exact source checkout and Mac
ancestry, full candidate inventory, both native installations, identical
installed runtime bytes, both real Windows56 upgrade paths on each source
runner, candidate/original-primary-proof binding, all renderer families and
public readiness. Final full member checks, single-link checks, checkout checks,
API-buffer checks and frozen code/template checks must still pass.

On success:

- `accepted-pin.json` is the complete READY candidate for root review.
- `accepted-source.json` binds all raw reader results and original evidence,
  the exact local implementation and the initial independent API snapshot.
- `source-provenance.json` contains the frozen source lifecycle verdict.
- `api-final.json` retains the established `{run,jobs,artifacts,workflow}`
  shape returned by the unchanged source collection function.
- `api-capsule.json` preserves the exact initially captured input bytes.
- `review-status.json` identifies a candidate for review.

A failed review retains `NOT_READY` status and no accepted-pin/source result.
The repository publisher pin remains its exact original NOT_READY template.
Only root may review and commit the final pin/contract and activate the unchanged
five-job publisher.

This local source review explicitly records
`currentMacPublicPackageBytesRechecked=false`. The Mac publication was
already accepted; this review restores and rechecks its immutable proofs and
current metadata. The real publisher's preparation still performs its required
fresh anonymous package/site checks, followed by its independent Windows native
installation and all publication/website gates. Physical user-device
verification and full acceptance remain false.

## Focused validation

Python parsing passed. Actual failed Source8 is refused before an internal READY
pin or Mac proof copy is created. Output within a canonical raw evidence
directory is refused before mkdir. A modified executable publisher file is
refused before importing it; a sentinel from that file never executes. These
checks validate refusal boundaries and do not claim successful native source
acceptance.
