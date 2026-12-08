# Windows65 remote helper equivalence — inactive handoff plan

Status: NOT_READY. Read-only plan; no code/ref/workflow execution or credentials changed.

The current clean local head is753e8e21b1745f328fdcc6e77560a59f9349bbf3, not the older24dee/159a preparation. The publisher5f418, source reviewer0edd, publication reviewer e28 and current local HEAD all returned404 from the accessible Releases Git API. The complete168-head inventory advertises no65 branch. Exact original publisher tree can be reconstructed from remote416639e4/tree1ca88f7c plus27 UTF-8 additions. It must return tree d0fbd52cc7f0efa7483214498cd6ea2b474e3bc9. New commit identities must be the actual create_commit return values; its official interface cannot supply old author/timestamps.

## Ordered handoff

1. **P_new:** preserve exact original5f418 publisher tree, no repins. Original NULL/NOT_READY specifications remain byte-identical.
2. **R_new:** source helper READER_COMMIT and source workflow checkout use P_new. Then recalculate source helper SHA and update wrapper HELPER_SHA. Freeze those actual bytes. An exact original0edd tree may also be preserved as R0, but its old READER_COMMIT is not runnable with P_new.
3. **Q_new:** update post helper/workflow P/R commit pins, source helper/workflow hashes, INVENTORY_SHA and WRAPPER_SHA, plus existing exact P/R test expectations. Preserve publish.py/site.py/publisher-workflow bytes and every evidence gate.
4. **T_new:** after Q_new is known, update final contract authorities/hashes, then assembler CONTRACT/HASHES and actual test/doc identity records. Preserve older validation reports as history; new hashes do not retroactively make old PASS evidence apply.

The full exact11-file repin map, existing line references,27-path stage pins and actual API observations are in report.json and its adjacent evidence files. The current98 workflow trigger declarations all have explicit literal push branches and do not match mouse/prepare65-windows-review. All on declarations are identical at exact P and current HEAD. Review/publisher trigger branches remain separate; no workflow_dispatch or PR belongs to this plan.

## Required future evidence

Mac65 final public release is mandatory, including both original publication/site archives, all5 jobs, owner continuity and actual64/signed64 upgrades. Windows source review then needs actual full4/5 success, exact source ancestry from that Mac65 source, and all unchanged raw/native/signed56 gates. Only its independently accepted pin can activate the publisher. Post-review requires the actual completed publisher and source-review executions and the existing full public streams. No pin can be filled from planned values.

All work here is metadata/static reading. No test, source/native job log, ZIP download, Git object creation, ref update, CI activation or publication was performed. Owner head remained753e8e21 and clean.
