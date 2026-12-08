# Windows65 inactive 77-original preparation evidence

This add-only checkpoint preserves original preparation records. It does not activate a source review, publisher, release, feed or READY pin.

## Exact preserved chain

| Stage | Actual remote commit | Scope |
| --- | --- | --- |
| P4 | `44010e1b141cb13995d8aab24eac197b552ba495` | Exact two publisher files from immutable 9d4; no baseline rerun. |
| R4 | `633f0aa3b973f93dfaab18b3c4bd08647eab8622` | Complete source/native reviewer; four affected controls passed once. |
| Q4 | `e4bac27dbfb68765d3cef1c4112edb1b75dafe03` | Publication reviewer; six affected controls passed once. |
| T4 | `5e9422b5b881df305fc18bddb6b82eb6a3d9d862` | Final audit; root executed 92 controlled tests once in functions.exec V8. |

The contract retains 77 original members: 29 JSON, 47 PNG and one log. The actual runtime summaries and full input hashes are in the unchanged execution JSON and logs. The complete T4 execution packet and original V8 return are preserved.

## Historical boundaries

The earlier 56-member preparation at e53ef08474ce65bd0898355e8c4abb0efa59b119 is historical and ineligible for the final 77-member contract. Its E and receipt history remain untouched. The immutable 23d5 author report is also historical: it describes its own nine input files and is not reused as the repinned T4 result. The original publisher receipt records author tests and references stdout by size/hash; those referenced stdout files were not present in the committed author evidence prefix. This archive does not invent them.

## Preservation rules

All indexed originals are copied byte-for-byte. Identity-only patches and immutable blob manifests retain original R/Q/T preimages without redundant full code payloads. The original T packet is retained because it was the exact input to the root V8 invocation. This evidence assembler executes no tests. Every pre-existing repository path remains unchanged; all new paths are under this evidence prefix. Source/publication specs remain NULL/NOT_READY and real acceptance is pending.
