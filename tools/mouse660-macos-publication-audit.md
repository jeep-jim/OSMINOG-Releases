# Integrating the read-only Mouse60 Mac publication audit

This integration is prepared without a branch or activation. The checked-in context is deliberately NOT_READY. It contains the accepted Source21 identity and no future Mac publisher identity, run, attempt or sealed-audit proof.

The independent audit runs only after the actual Mac publication has completed all five jobs successfully. It reuses the accepted source reports and the actual independently reviewed signed-preparation audit, and produces a local Mac publication anchor for review before Android publication.

## Files to place in the audit commit

All entries are regular files with Git mode 100644. The four frozen inputs below are already stored as unattached blobs in jeep-jim/OSMINOG-Releases, from their exact bytes:

| Repository path | Git blob | Bytes | SHA256 |
|---|---|---:|---|
| tools/mouse660-publication-audit-macos.py | 72b84977ef15320ec0967c24a3438dd85316a076 | 52244 | 4fbad82590ec970018a492a3e86557ac45a61889015ff1d01ff36b5ea4ddc2e4 |
| tools/mouse660-source-audit-macos.py | 8520d5f5fef4fa3e1d3daa7db43927cdfe7ccf5c | 28238 | e2853cf52e7564bb7ec66ddaba9ce09ff49636527b1a347e683ae3e048d79431 |
| tools/mouse660-accepted-source21-macos/mac-review.json | 534734dcf5a40db8e08d66a27b28b4ed106e8e1a | 5184 | 67adf4fe589a7555909229f34d0e080d9900822d7d7a335f9fb87a6b3caaca11 |
| tools/mouse660-accepted-source21-macos/archive-review.json | 913ee1d68a4b81008141b7da30b6e3a3a4279bd7 | 29305 | 18da9e820bc3ff5a16d56211ebee21052887209bad8e4160cfa9beea54b339f4 |

Add the supplied workflow at .github/workflows/audit-mouse660-macos-publication.yml, the context at tools/mouse660-macos-publication-audit-context.json, and this document at tools/mouse660-macos-publication-audit.md. The accompanying integration manifest records every blob, size and SHA256.

The accepted source files must remain byte-identical. Do not recreate them from formatted, compacted or truncated logs.

## Runtime and workflow identity

- Repository: jeep-jim/OSMINOG-Releases.
- Independent branch: mouse/audit60-macos-publication.
- Workflow: .github/workflows/audit-mouse660-macos-publication.yml.
- Single job: macos-publication-artifact.
- Runner: ubuntu-24.04.
- Permissions: contents:read and actions:read.
- Required tools: Python 3.11 or newer, Git and GitHub CLI. No Android SDK, explicit Node installation or macOS runtime is required.
- Artifact name: mouse60-macos-publication-audit-{actual audit attempt}.

The workflow sparsely checks out the audit files and publisher tools/workflows. The exact Source21 checkout is separate. Source and publisher commit/tree identities and clean states are checked. Runtime files are written under RUNNER_TEMP, outside those checkouts.

## Filling the future context

Leave the context NOT_READY until all real input records are available. Before activation, the owner supplies:

1. The reviewed Mac publisher commit and tree.
2. The exact completed Mac publication run and attempt with all five jobs successful: preflight, prepare, fresh-macos, publish and website.
3. The independently reviewed sealed-audit report's actual origin, artifact and raw report hash.

The signed-audit proof is the closed mouse60-reviewed-audit-output/v1 object with:

- repository, publisher (the audit commit), workflow and branch;
- actual run, attempt, job and jobName;
- artifact with exact id, name, size and sha256;
- member and reportSHA256.

For the staged signed-audit workflow, the expected repository is jeep-jim/OSMINOG-Releases; workflow .github/workflows/audit-mouse660-signed-source21.yml; branch mouse/audit60-signed-source21; job sealed-artifact on ubuntu-22.04; member sealed-audit-report.json; and artifact name mouse60-source21-sealed-audit-{actual attempt}. Its staged commit is b5984518caf1afb654bc6d3bbbc1b62d10b05313. Use the actual reviewed audit commit if it is legitimately revised before execution.

Actual run IDs alone do not establish acceptance. The complete audit must pass, the report bytes must be retrieved and independently hashed, and its original signed-package/native/upgrade checks must be accepted. The Mac wrapper binds the exact report bytes and checks its whole-run/job/artifact provenance.

When the owner has supplied and reviewed those real values, set template=false and readiness=READY in a new concrete context. Keep the fixed Source21 identity unchanged. No source job, signing job or native acceptance is rerun by this workflow.

## What the workflow does

Before downloading publication evidence, the workflow verifies the frozen helper/report hashes, refuses a template or incomplete context, and fetches the actual Mac run and all five same-attempt jobs. It checks out the exact reviewed source and publisher commits and invokes the frozen wrapper.

The wrapper performs complete four-ZIP size/hash/CRC/member verification, exact prepared-source mapping, original source/fresh native and avatar readers, all 20 published59-to60 raw upgrade records, ten complete public release asset reads, both public proof ZIP maps, registry/predecessor preservation, archived website metadata/pages and an independent live website-reader replay.

The signed Android package is accepted through the previously reviewed exact sealed audit, with the identical closed preparation anchor required in the Mac pin, prepared receipt, publication receipt and website proof. This wrapper does not sign, install or run Android.

The native observer remains diagnostic. It cannot replace native acceptance.

## Outputs and downstream binding

On success, mac-publication-review.json has schema mouse60-macos-publication-audit/v1 and passed=true. Its source/sourceTree/sourceRun/sourceAttempt are the fixed accepted Source21 values. Its publisher/publisherTree/run/attempt describe the original completed Mac publication. Its macosPublished field and the separate macos-published-anchor.json contain the original closed anchor accepted by the Android publisher.

The independent audit execution is bound separately by its real workflow run, job, commit, artifact and raw report SHA256. The final Android audit may use the same mouse60-reviewed-audit-output/v1 proof format to bind this Mac review. It must require the exact Mac anchor and signed-preparation anchor already reviewed for Android.

Core JSON reports and four original fresh PNGs are exported in bounded log chunks for independent reconstruction and hashing. The helper does not claim visual inspection. An explicit deferred-image manifest is emitted if the 3 MiB raw export budget is exceeded.

The upload retains complete root JSON reports, raw publication receipt, fresh native evidence, prepared source proofs, archived website files, live website replay and public proof ZIPs. Candidate DMG/ZIP bytes are verified but not redundantly uploaded in this audit artifact. Original source acceptance and sealed-Android audit artifacts remain separately bound.

A failed audit writes passed=false and removes only an anchor created by that new audit execution. Existing output directories are rejected without overwriting prior evidence.

## Validation completed before integration

- Wrapper syntax/import, exact 35 unchanged publisher inputs and accepted source report/map hashes passed.
- Wrapper refusal cases passed for different job attempt, failed required step, boolean/number conflation and protection of existing accepted outputs.
- Independent peer review approved the complete wrapper and exact sealed-audit runner binding.
- Workflow YAML parsed; all 3 shell blocks passed bash syntax checks and both embedded Python blocks parsed.
- A local execution of the actual binding block with the unchanged NOT_READY template refused it before any GitHub API call or output.
- Independent peer review approved sparse-checkout coverage, expressions, paths, same-attempt ordering and read-only permissions.

These checks validate the integration. They do not assert that the future Mac publication audit has executed.
