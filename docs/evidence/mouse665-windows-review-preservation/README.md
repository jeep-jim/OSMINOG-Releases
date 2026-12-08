# Windows65 review preparation preservation

This add-only evidence snapshot is based on T `e53ef08474ce65bd0898355e8c4abb0efa59b119` (tree `8b8c99f318b242c2653024f023e85f4103ff4529`). Captured at **2026-12-08T07:05:24.320740+00:00**. All 5,184 existing paths are preserved; new files use this documentation prefix only.

## Superseded contract: historical preservation only

**The P3/R/Q/T chain preserved here covers the earlier56-member contract and is ineligible for the final Task65 review or publication.** The final contract adds21 SystemMenu owner originals (1JSON and20PNG): workspace28 + layout-menu28 + SystemMenu21 =77 selected originals, comprising29JSON,47PNG and1log.

`supersession-final77.json` binds this change to the exact committed77 contract and its first publisher/reviewer checkpoints. Those checkpoints are a dated semantic boundary; later owner changes still require fresh selection and review. This evidence commit preserves history and does not authorize either the old56 chain or any unreviewed77 chain for activation.

## Preserved remote chain

| Stage | Saved commit | Sole parent |
| --- | --- | --- |
| P1 | `bb192c2b57904c30d5e4e74bdd86c01fa48c1ca5` | `416639e4db0058fed2fbe42416db5c2051b6bc54` |
| P2 | `46b17fe07e63d5edf69a5bccd14fb75b6c3dcea9` | `bb192c2b57904c30d5e4e74bdd86c01fa48c1ca5` |
| P3 | `5dd107e92bf09232636bacbd52551a2d6967c988` | `46b17fe07e63d5edf69a5bccd14fb75b6c3dcea9` |
| R | `0af3998ee01c2d7ebeff51a5fd94657ba8e18d79` | `5dd107e92bf09232636bacbd52551a2d6967c988` |
| Q | `f2ce6282869e40ce75994b3d63974637768ce167` | `0af3998ee01c2d7ebeff51a5fd94657ba8e18d79` |
| T | `e53ef08474ce65bd0898355e8c4abb0efa59b119` | `f2ce6282869e40ce75994b3d63974637768ce167` |

The six original root readback receipts are under `remote-readbacks/`. `prepare-state-at-t.json` is an unchanged dated observation before this evidence commit, so its head remains T. It is historical state rather than a self-reference to the later evidence commit.

P1 preserved the original `5f418418f90970effa8ad5b4288d21598de321c2` tree. P2 preserved the `75c75fd3c64a170d779de7f812a221059e3c87ba` tree. P3 replaced only the two publisher files from `e83344956f71d3173503ae153720335e69728e73`. The subsequent R, Q and T layers preserve their selected immutable implementation bodies and bind the actual saved authority commits. The preserved56-contract P3/R/Q/T commits are listed above and are superseded for final77 activation.

## Actual controlled executions

| Layer | Original runtime result | Where the original bytes are retained |
| --- | --- | --- |
| R | Python 3.12.16, 4 tests, exit 0, reported 0.698 s | `stages/r/source-review-tests-execution.json`, separate stdout/stderr and combined log |
| Q | Python 3.12.16, 6 tests, exit 0, reported 0.244 s | `stages/q/publication-review-tests-execution.json`, separate stdout/stderr and combined log |
| T | One functions.exec V8 invocation, 91/91 passed, 3,754 ms; all nine inputs stable | `stages/t/actual-v8-return.json`, `actual-v8-report.json`, `actual-v8-execution.json` and start receipt |

These results apply to the exact inputs named in the original execution records. This preservation step executes no tests. R/Q stdout is empty in the originals and is retained as a zero-byte file. Their combined logs are the exact original stdout followed by stderr. T returns an object rather than writing stdout/stderr; the exact returned object and the report with its timestamp/file inputs are separate.

## Historical plans and reports

The original equivalence/DAG plan and trigger checks are retained under `historical/original-equivalence-plan/`. Their old authority identities remain part of the historical record. They are superseded by the saved chain above. The earlier P2-bound R draft is under `historical/p2-bound-r-draft/`; its own record confirms it stopped before tests, API-payload creation and remote writes when the publisher expanded its menu evidence requirement.

The 7beff and 8ddd final-audit reports are distinct historical originals, with SHA256 `e39ba02b71e18b601e36b0cd82c22d46383545bfbeb907d8511fcf2d5b84513b` and `7bbeaa270547f22d56e3c34a768861b80832df113705ecd8ddae33c064e17ff7`. The 7beff report uses the existing `historical/owner-checkpoint-inventory.json` provenance; no new standalone historical execution is invented. The 8ddd report and its existing provenance are in `stages/t/historical/`. Neither historical result validates the repinned T inputs. The new actual T report has SHA256 `138705f4d06e1e39d0fabf7758fd1b4c48994542a084077fc28e246118841a20`.

Scoped peer reports retain their original dates and limitations, including the earlier WIP workspace-only review, immutable75c/source linkage, P3 inspection attempt, immutableT review, pre-execution T review and final result linkage review. Inspector errors remain in their original reports. No missing stdout/stderr or runtime execution has been reconstructed.

## Byte preservation and reconstruction

`evidence-index.json` maps each unchanged original source path to its archive path, byte count, SHA256 and Git blob ID. Original internal local paths are provenance and have not been rewritten. Not every file referenced by an old manifest is duplicated here: current code remains available in the saved immutable commits. The exact R/Q identity-only inverse patches and manifest pin substitutions were checked against the current saved bytes and recover all seven original file identities; details are in `chronology-and-reconstruction.json`.

The explicitly requested T execution packet is retained with all nine exact inputs. No other whole code packet or repository copy is added. P1/P2 delta metadata and remote full-readback receipts bind their already saved code; P3 has its narrow original two-file patch. Historical plans do not authorize activation.

## Remaining gates

Publisher/source/publication specifications retain their NULL evidence pins and NOT_READY state. Source acceptance, publication acceptance and publication permission remain false. The selected final77 P4/R4/Q4/T4 authority chain must first be preserved and repinned. Whole current Windows65 source acceptance and verified public Mac65 prerequisites remain required before the review/publication activation boundary. This documentation package activates no workflow, feed, release or publication.
