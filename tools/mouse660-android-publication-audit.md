# Read-only final Mouse60 Android publication audit

This integration is a disabled review draft. Its context has `template: true`, `readiness: NOT_READY`, and null future publication and Mac-audit fields. There is no activated branch or publication operation in this bundle.

## Immutable accepted inputs

- Source21: `9641b69d560d044e3833b3259818e9432f78d31a`, tree `0abe0279e48b0051ea3b5454fcdd07ce617ed28f`, Android source run `47459702327/1`.
- Original publisher readers: commit `c4430039bb223d9113181dfba611190ae1aa33cb`, tree `599a0f087caa9b81941be8fb79ce5532fa4bad76`.
- Signed preparation: commit `7b3d09a644feca80687e82ee101a46e198ab9de2`, tree `5cb092eef8848a9e258f7d6aff19c81197a3c9fb`, prepare-pin SHA256 `3e3bb8c52e83bfad5f81d3af1f09fcb8909d2f47bbb4ed6109cbcea0740d35ec`.
- Accepted preparation audit: [run 47466133460](https://github.com/jeep-jim/OSMINOG-Releases/actions/runs/47466133460), attempt 1, job 145503280187, artifact 15910086704. The complete 10,636,622-byte archive has SHA256 `c32db210dc7505858baaa5aaeb0d6a1f6b4f89f380efbae1279d0ebc773bf15a`; every one of its 249 members was independently checked. The actual archive member `sealed-audit-report.json` is 104,590 bytes, SHA256 `5ae470acd8e5523062923541ac1915173ea44d845d495b1b93a0d42987a39088`.
- Exact accepted sealed-audit binding: `tools/mouse660-reviewed-signed21-audit.json`, 683 bytes, SHA256 `eb3da4211f9afc1197c47b63896be9606a39eae402fe51355b427236bf0887dc`, Git blob `097e2badab4275d6d23f5178b9d0705ae1a59352`.
- Independently reviewed final Android auditor: Git blob `cd49bc8439c58d699c2a189fcf1a79cc81f71598`, 39,877 bytes, SHA256 `99c2d3f3345ffd37c6eef43a4eb08369fa76ad50becf947cfb17ebf537a9e822`.
- Reviewed final Android publication workflow: Git blob `d79d34c968ac4b8a709a02f8009fb05cb1e76a00`. Its preflight time budget is 15 minutes; the original 169-test command and all other bytes match the earlier reviewed draft.
- Reviewed Mac audit implementation: workflow blob `8fe68737251165423831820806e956b2794678e9`, wrapper blob `72b84977ef15320ec0967c24a3438dd85316a076`, `ubuntu-24.04` job `macos-publication-artifact`. Future actual audit IDs and report hash are not inferred from these code identities.

## Fill the context only from completed, reviewed results

Keep the source identity fixed. Populate the actual final Android `publisher`, `publisherTree`, `run`, `attempt`, `publisherArtifact`, `websiteArtifact`, `finalPinSHA256`, and `macosPinSHA256`. The final run must have all three exact jobs successful in one attempt. Publisher and website artifacts must be the unique named artifacts from their actual successful jobs.

`macosAuditProof` uses the closed `mouse60-reviewed-audit-output/v1` schema: repository, immutable audit-code publisher commit, workflow, branch, actual run/attempt/job/jobName, complete artifact id/name/size/sha256, exact report member, and its actual raw `reportSHA256`. The report must come from a successful independently reviewed Mac audit after all five Mac publication jobs succeeded. The final Android reader binds its original `macosPublished` and `androidPreparationAnchor` objects to the final Android pin and accepted sealed report.

Compute `macosAuditProofSHA256` over this exact canonical serialization:

```python
raw = (json.dumps(proof, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
digest = hashlib.sha256(raw).hexdigest()
```

Only after these actual values and hashes are reviewed may the context become `template: false`, `readiness: READY`. The workflow itself rejects the disabled context before any audit API request, artifact download, source checkout or publisher checkout. The root collaborator owns audit branch activation.

## What the single Ubuntu job verifies

The job uses only `contents: read` and `actions: read`. All checkouts disable credential persistence. Sparse checkouts retain the exact accepted source, preparation, original reader and actual publisher identities; source and preparation are identity checks only. No SDK, Java installation, signing key, emulator or native application launch is used.

The unchanged original readers validate the three reviewed pin schemas, unchanged source fields, cached original Mac ordering proof, exact prior Android59 feed bytes, publication receipt, asset ledger and public release identity. The wrapper independently verifies all downloaded audit/publication/website ZIP sizes, SHA256 values, every member CRC and complete member maps. It requires the final APK to equal the already signature-verified signed candidate by full size and hash. It downloads all other public release assets and binds every public evidence ZIP member to the accepted source or sealed candidate.

Actual before/after Git trees must differ at exactly `channels/mouse/home-android.json`; the current main tree must preserve every published leaf. The archived Android website artifact has the exact `mouse-home60-website-evidence/` directory plus its sibling log. Original page, catalog, desktop-baseline and release readers replay those saved bytes. The unchanged original live site reader then verifies RU/EN download cards, catalog/scripts, current feed/release/tag, HEAD, one complete anonymous APK GET, both byte ranges and final metadata consistency. It does not request desktop installers or optional TV installers.

The report remains explicit that no physical phone or TV acceptance, native execution, signing, release publication or pin activation was performed by this audit. A successful report is usable only with the successful whole audit run, its actual job/artifact identity, complete audit ZIP digest, and the raw report-member hash.

## Outputs

The artifact is named `mouse60-android-publication-audit-<actual attempt>`. Its root report is `android-publication-review.json`, schema `mouse60-android-publication-audit/v1`. Complete archive maps, raw API records, saved context/proofs, original signed observations, public evidence, archived website files and fresh website evidence are retained. Original APK bytes remain bound to their already archived publication artifact; the live website APK is streamed once and hashed completely.

`MOUSE60_ANDROID_PUBLIC_RECORD` and `MOUSE60_ANDROID_PUBLIC_CHUNK` log records provide bounded, hash-checkable JSON exports. Their compact serialization differs from the indented artifact files. Use the actual artifact member hash when constructing a future reviewed-output proof.
