# Mouse64 hosted review transport decoder

This proposal decodes the complete terminal log emitted by the reviewed source and postpublication helpers. It verifies transport integrity and original raw bytes. It does not accept a source, a publisher, a release, or a final user-device result.

## Execution and API

The module is dependency-free JavaScript. Its factory can run in functions.exec V8 without Node, filesystem, TextEncoder, TextDecoder, atob, btoa or Web Crypto:

```js
const transport = new Function(decoderSource + "\nreturn createMouse64ReviewDecoder();")();
const result = transport.decodeMouse64ReviewLog(completeTerminalLog, {
  expectedNames: independentlyReviewedNames,
  expectedFileIdentities: exactReviewArtifactMemberMap
});
```

`expectedNames` is mandatory and closed. The optional `expectedFileIdentities` must contain exactly those names plus `result-manifest.json`, each with only a positive integer `size` and lowercase hexadecimal `sha256`. When unavailable, the result explicitly has `externalArtifactMembersVerified:false`. A self-consistent log alone cannot prove that GitHub produced or accepted it. Whole-run/job/head/workflow/artifact provenance must be verified separately before the final report uses the decoded material.

The only other options are a smaller `maxOutputBytes` and an optional synchronous `sha256(Uint8Array) -> lowercaseHex` function. The default byte-oriented SHA256 is included. An injected callback is checked against empty, abc, and all 256 byte values before any input is accepted. A UTF-8-string hash callback is not the byte callback interface.

The returned `files[name]` contains exact original reconstructed `text`, `value`, byte identity, parts, encoding and unsafe-integral count. `manifestFile` is the independently reconstructed canonical result-manifest artifact identity. `rawBundles` contains byte-verified UTF-8 originals decoded from the source and publication base64 bundles. The original base64 remains available in the canonical transport values. Neither parsed values nor reserialized JSON replace original byte identities.

## Exact expected transport file sets

Source helper f539b7d6, nine framed files:

```json
[
  "accepted-pin.json",
  "accepted-source.json",
  "source-provenance.json",
  "api-final.json",
  "macosPublished.json",
  "protected-feeds.json",
  "contract-fields.json",
  "review-status.json",
  "source-readback-files.json"
]
```

Publication adapter 0111c636, sixteen framed files:

```json
[
  "accepted-pin.json",
  "accepted-source.json",
  "source-readback-files.json",
  "source-api-final.json",
  "source-review-api.json",
  "source-review-artifact-pin.json",
  "publisher-api-final.json",
  "publisher-archive-pins.json",
  "publication-receipt.json",
  "website-result.json",
  "independent-native-acceptance.json",
  "independent-public-downloads.json",
  "independent-github-readback.json",
  "publication-readback-files.json",
  "public-provenance.json",
  "publication-review-status.json"
]
```

Both helpers emit the same `MOUSE64_REVIEW_BEGIN/PART/END/MANIFEST` protocol. The source archive has ten members and the postpublication archive has seventeen because each also stores `result-manifest.json`; that manifest artifact is not an extra framed file.

## Fail-closed framing

The decoder permits ordinary job output before and after the result block. It strips only an exact optional GitHub ISO UTC timestamp prefix and the CR in CRLF line endings. Exactly one U+FEFF may occur immediately before that complete timestamp prefix, matching the byte pattern observed in the Source22 diagnostic job log. A BOM without a timestamp, two BOMs, or a BOM between the timestamp and marker is refused. No BOM is removed from PART data or reconstructed raw files; the original log identity includes every original BOM byte. It does not remove ANSI escapes, arbitrary prefixes, masking text or extra bytes. Within the result block, BEGIN/PART/END/MANIFEST lines must be contiguous.

It requires exactly one BEGIN and END per expected file, one active file at a time, contiguous zero-based part indices and the writer's exact 4096-character split. Canonical file text is ASCII, so characters equal bytes. BEGIN, END and the final single MANIFEST must agree on every identity. Every reconstructed SHA256 is recomputed; every supplied artifact identity is checked, including the manifest file. Missing parts, duplicate frames, unexpected files, unknown markers, unfinished protocol lines and any refusal marker fail. Source/publication telemetry is permitted only before result framing begins.

The complete reconstructed output is bounded by 16 MiB. The input log is bounded by 64 MiB before UTF-8 byte hashing. The parser bounds nesting to 128 and nodes to one million, and explicit maps/file counts are bounded. No option can widen these limits.

## JSON, numbers and original bytes

An independent recursive JSON parser detects duplicate decoded keys, including escape aliases, and uses null-prototype objects. It rejects invalid tokens, trailing text, nonfinite numbers, numeric underflow, malformed Unicode, unpaired surrogates and invalid UTF-8. Canonical transport JSON requires ASCII, compact structure, sorted keys using Unicode scalar order, Python ensure_ascii-compatible string escapes and exactly one trailing LF. Protocol metadata requires compact ASCII and integer numeric lexemes; BEGIN/PART/END field order is deliberately not constrained because the actual writer uses insertion order.

Finite JSON numeric lexemes are preserved in the original text. Python spellings such as `31.0` and `1e-07` are accepted without attempting JS JSON.stringify canonicalization. The parser does not pretend that a JS numeric serializer can certify Python's shortest floating-point spelling. Byte hashes and the independently pinned artifact member map bind those exact spellings. Parsed finite integers outside JS's safe range use an immutable `LosslessInteger` with the original `lexeme`; use `isLosslessInteger(value)` to detect them. They cannot pass protocol identity integer predicates. Parsed values are a convenience view, not a serialization authority.

Raw bundle records require exactly size, sha256, encoding and data; standard canonical base64 is checked for alphabet, padding and zero pad bits. SHA256 is recomputed over decoded bytes before strict UTF-8 decode and exact re-encode comparison. JSON originals are parsed strictly, without stripping BOM or normalizing whitespace/numbers. HTML/JavaScript originals remain exact UTF-8 text; a legitimate leading BOM is preserved there. This contract exports UTF-8 JSON/HTML/JavaScript, not arbitrary binary PNGs. Raw path traversal, backslashes, colon paths, empty/dot components and control characters are refused.

The source and publication bundle schemas and source/publisher bindings are checked. Closed required native/upgrade file lists and equality with the original source/publisher ZIP member pins remain responsibilities of the reviewed export helpers and final-report contract. The transport decoder does not replace those frozen readers.

## Controlled verification

The committed synthetic report records **86/86** controlled cases executed in functions.exec V8. They cover source9 and publication16 sets, LF/CRLF timestamped logs, two-part files, exact Unicode raw bytes and Python float lexemes; all framing/manifest substitutions; duplicate JSON keys; nonfinite/invalid numeric data; unsafe integral preservation; SHA vectors; base64 canonical pad bits; malformed UTF-8; path/schema refusals; and external artifact member/manifest substitution. Test artifacts include exact implementation and driver identities. The four added cases verify byte-preserving single-BOM timestamp handling and refusal of the three unsupported BOM positions.

The driver is also dependency-free and exports `runMouse64ReviewDecoderTests(createFactory)`. No Node, Python, native Windows installation, real review job or public-package download was executed by these tests. No synthetic identity is a source or publication acceptance.

## Narrow timestamp-prefix revision

The current implementation is 23,552 bytes, SHA-256 `e156ddb5016a308a2385506c1fd0134c80d61540978728ab5674e6f76063545d`. Its only code change from the 23,541-byte implementation `83a748234dabbd63641dc77ef3ba83c38a24b6272e021bdf6a1e10ec238153f2` is the optional single U+FEFF before the exact timestamp regex. The earlier implementation and its original 82-case report remain unchanged in immutable preparation commit `d3220820bcb4a6c240a88a9e9410cb6bfba8ad4c`.

The same 86-case driver against those original bytes passes 85 cases and refuses only the newly supported timestamp-prefix positive case with `Unknown or malformed review marker`. All original 82 cases and all three new malformed-prefix refusals still pass there. This is a controlled transport counterexample; it does not claim that a source or publication review has run.
