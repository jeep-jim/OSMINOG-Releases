# Source23 diagnostic transport adapter

This is a separate profile for the exact read-only diagnostic helper 10753ee84ac5f21b1cc8ac89c4cd91678ae23cab and failed Source23 540923b359a3c0aebfb967709559583be3229e1d. It preserves the historical Source22 dd8 adapter and does not change any source/publisher acceptance reader.

Use the byte-verified REVIEW decoder e156ddb5016a308a2385506c1fd0134c80d61540978728ab5674e6f76063545d (23,552 bytes), from immutable commit d390a48b7b30bfb8b25f472794371d7a00f5b806.

```js
const d = new Function(frozenDecoderSource + "\nreturn createMouse64ReviewDecoder();")();
const decode = new Function(adapterSource + "\nreturn decodeMouse64DiagnosticLog;")();
const result = decode(completeOriginalJobLog, d, {
  runId: actualDiagnosticRunId,
  attempt: actualDiagnosticAttempt
});
```

The run ID and attempt above belong to the actual diagnostic execution, not the failed source run. Root must separately verify the whole successful diagnostic run, inspect-native job, immutable head, workflow, helper and result-artifact API metadata. The adapter does not fetch API or download a ZIP. Its output keeps wholeDiagnosticJobVerifiedByThisAdapter, externalDiagnosticArtifactInventoryVerified, sourceAccepted and acceptanceVerified false.

The fixed source binding is run 47898608175, attempt 1, primary job 146911342782. The failed native artifact is 16097555395, mouse64-windows-x64-verification-1, 115,506,026 bytes, SHA-256 87122b1608522de396a12a7953376c4b2c1498d8940393e41a51258ca94dca35. The helper is 9,795 bytes, SHA-256 337b8bdda5cebb5cb62ef197c454f6c99d573b16bc1b1dca05381fe96f06a27a. The closed selected paths are:

- mouse64-native/retained/mouse-637-features.json
- mouse64-native/retained/mouse-632-footer-failure.json
- mouse64-native/retained/mouse-windows-smoke-write.json

Original DIAGNOSTIC BEGIN, END and final MANIFEST must each contain exactly the same five fields: name, size, sha256, parts and encoding. Parts are contiguous from zero with the exact 4096-character split. The sole file is diagnostic.json. Refusal, duplicate/missing END, missing/mismatched MANIFEST, mixed protocol, interleaving or incomplete lines fail.

Only framing is adapted after those original records pass: PART text is copied exactly, END drops framing-only parts/encoding, and MANIFEST wraps the original identity under diagnostic.json. Original job-log identity and original canonical diagnostic-manifest identity remain separate from the labeled normalized-framing hash. No source evidence is backfilled or rewritten.

The adapter binds failed source API identities, fixed diagnostic head/helper, NOT_READY and false acceptance flags, all three raw JSON paths, original ZIP member identities, canonical base64, UTF-8, duplicated text equality and strict duplicate-free finite JSON. Whole original ZIP verification is attributed to the bound immutable helper; the last diagnostic result archive remains metadata-only unless separately inventoried.

A single U+FEFF is allowed only immediately before the exact GitHub UTC timestamp prefix at the start of a line, and remains included in the original log hash. Missing timestamp, double BOM and post-timestamp BOM forms refuse. PART data and raw bytes remain unchanged.

All fifteen preserved controlled cases passed in functions.exec V8 against the byte-verified current REVIEW decoder. The report binds the exact adapter, driver, decoder and unchanged historical Source22 adapter. These are synthetic transport tests: no Node, Python, native app, actual diagnostic payload, result archive, installer or source acceptance was executed by this test run.
