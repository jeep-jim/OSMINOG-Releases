# Mac65 publisher: preserve the published Android64 TEST channel

This is a metadata-only successor of Releases commit
`971ff15848fa8027989c29bb901b786b44943c89` (tree
`555fd37ee5ba20720ba24f097fafa5229cdfef6f`). It does not publish a Mac source,
change an Android feed, or deploy the website.

## Verified current publication

The original [Android64 publisher run 48493531493/1](https://github.com/jeep-jim/OSMINOG-Releases/actions/runs/48493531493)
completed successfully at publisher commit
`5aa8212f94a3ddc18042784ea47257b403e663d1`. All three jobs succeeded,
including the installed Mouse Update-button check. The original
[source run 48484919155/1](https://github.com/jeep-jim/OSMINOG/actions/runs/48484919155)
also completed successfully, with both jobs bound to source
`8e91ebdbdaae7bab4700bdd1505b1ca99ee148bf`.

The [publication audit](https://github.com/jeep-jim/OSMINOG/blob/03b118017afdcacc1500ba55c4f958860bfda140/docs/desktop/evidence/mouse664-test-update-publication.json)
has blob `f5f38deca705f7a56fb1104d9f48152f2e13d5cf`. Its source,
preparation, publisher, feed, release tag and asset metadata were joined to
their original API records. This review did not repeat APK or artifact
downloads, emulator input, signing, or native acceptance.

Releases main is `fb0b2ea1681174b911c1db005baed4d1a6b95a8c`, canonical tree
`5f59de62b4f34cd453da0ef8fd63acea3f0f2900`, parent
`3a3b684fd462b1e2f2690e455dc3aa08805c738b`. Comparing all 5123 leaves in
the two complete trees identifies exactly one changed path:
`channels/mouse/home-android.json`, from Android63 blob
`ab4282d93bb7a22f4f89a56f1447e85cca5d54fa` to Android64 blob
`b59b6260ec8c97fb973ea49e281e8b537897cdbb`.

The current feed is 2113 bytes, SHA256
`cea36a69f24e272cb94efa89df165d2d3411de88458875df0795a834095e49c8`.
Android64 remains explicitly `releaseMode=test`, `prerelease=true`,
`productionQualified=false`, `physicalPhoneVerified=false`, and
`fullAcceptance=false`.

## Exact publisher change

The publisher now requires the exact verified Android64 feed blob instead of
the obsolete Android63 blob. Its refusal label names Android64 TEST. The
existing predecessor mapping additionally protects
`mouse-home-android-v6.0.64` at
`5aa8212f94a3ddc18042784ea47257b403e663d1`; all earlier tag entries remain.

The Windows56, Linux42 and TV1.0.1 protected values remain unchanged.
`registry.json` remains blob `559af7cf5589dbbd7ef5d700341a93ac7e7caea8`.
It is already protected by the full before/after registry snapshot and leaf
comparison; no registry replacement or relaxed guard is introduced.

The site helper, publication workflow and current Mac pin are unchanged.
Previously frozen helper/reader authorities remain immutable, including the
old publisher blob `eb8d1e242991a5c6edfbbed4eea6ba695d8ba0ec`. This patch
does not alter the source freezer or Windows publication authority chain.

## Existing public website observation

Before this Mac publisher change, read-only, no-cache HTTP GETs of
[`https://mouse.black/downloads.json`](https://mouse.black/downloads.json)
and [`https://mouse.black/ru/`](https://mouse.black/ru/) at
2026-12-10 07:41:11-07:41:15 UTC already exposed Android6.0.64. The catalog
was 1232 bytes, SHA256
`69c4b5961ca202e924383b65409187578aca10f4de193ebb994f83fe69774b61`;
the page contained the Android download link
`/downloads/Mouse-Home-6.0.64-Android.apk`. Both responses reported
`Last-Modified: Thu, 10 Dec 2026 07:20:22 GMT`.

That observation does not establish who changed the website or grant new
publication scope. It does not make the TEST APK production-qualified. The
separate `channels/stable/android.json` remains blob
`2239d1545406089adca19909dc5a432c6eb5be06`, with `latest=null` and
`status=not-published`. No Android or website writes were made for this patch.

## Focused verification and activation boundary

One invocation of five existing methods in
`tools/test_mouse665_macos_publish.py` passed (5/5, 0.011 seconds reported by
unittest). They exercise the actual publisher functions for the exact
Android64 baseline and tags, refusal of older Android feed blobs including
Android63, protected-feed replacement refusal, Mac-only leaf/mode changes,
canonical registry identity/truncation, and the unchanged Mac64 predecessor.
All previous rollback/tag refusal checks remain in the updated method.

This is an inactive draft. There was no CI activation, ref update, release,
or source acceptance. Root retains activation ownership and requires the
exact accepted successor Mac source and publication pin after the pending
Nora correction; these metadata tests do not satisfy that native gate.
