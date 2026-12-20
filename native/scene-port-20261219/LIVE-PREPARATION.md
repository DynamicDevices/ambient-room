# Offline native live preparation

Preparation does not launch a sender, observer or standalone qualification and
never supplies broadcast authority. Genuine review, required CI, protected
integration and a separate exact production approval remain mandatory.

`prepareNativeLiveTrial(productionProposal, {priorProofPath})` requires an
explicit absolute path to the retained native packet proof's `result.json`
inside the signed private-evidence directory. The proof must contain successful
build/native/decode receipts, source/tool hashes and its matching executable.
The original path is private configuration, not a random directory hard-coded
into this source. Pass `priorProofPath` through `prepareLocalNative` and
`prepareNativeWorker` when calling them directly. Missing input fails with a
specific prerequisite error; it never triggers a new test or searches other runs.

The CLI takes two arguments: the future production proposal path, then that
retained proof path. Both prerequisites are checked before creating output.

The accepted AAC source is selected exclusively by the original signed grant's
`resources.renderer_assets.accepted_audio.path` and `.sha256`. No replacement
soundtrack is inferred. Preserve the proof, audio and their licence/source
records when retaining or moving private evidence. Changing a granted resource
requires the applicable approval; an explicit path parameter grants no rights.

The final renderer manifest binds the executable SHA-256, compiler SHA-256 and
exact build arguments as well as the full source closure, guest and audio hashes.
Old test/compile receipts alone do not establish live or audience acceptance.

CI limitation: the portable native test compiles the parser/frustum/primitives,
not the complete EGL/GLES/VAAPI renderer. Full renderer compilation currently
uses the installed SDK on the admitted development host and exact-source build
receipts; this is not CI GPU-source coverage or a renderer execution claim.
Adding SDK packages to hosted CI needs its own package-authority coverage.
Keep this low-priority review finding visible rather than installing packages
under the existing no-new-dependencies grant.
A full-renderer build matching the final renderer sources is an existing release
prerequisite, enforced by `prepareNativeWorker` and its source/build bindings.
Parser-only CI never satisfies that prerequisite. Hosted full-renderer CI
coverage remains deferred, not passed or silently waived.

GPL-3.0-or-later. Assisted-by: Briar.
h/t Hans Scharler — inspired by CheerLights Live / Dial-Up Dusk:
https://cheerlights.com/live/
