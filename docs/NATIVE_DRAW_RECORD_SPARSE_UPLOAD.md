# Native Full sparse draw-record uploads

## Scope

The native Full storage-buffer renderer tracks exact previous 160-byte DrawRecordV5 rows. On a trustworthy existing allocation, it trims the exact common prefix/suffix (as before), then omits at most three internal unchanged gaps of at least 64 complete records. Gaps are ranked by length, longest first, and by lower record offset on equal lengths. Selected gaps are emitted in address order, so at most four ascending, nonoverlapping whole-record queue writes are issued. The 64-row threshold avoids splitting a small unchanged region to save only a few bytes. It is a bounded policy, not a hardware-specific timing claim.

The mirror still obeys its 16 MiB host bound, whole-storage allocation limit, conservative unknown suffix after growth, empty/shrink semantics and full-write fallback for failed reservations or cap overflow. It uses fixed-size range arrays; there is no unbounded dirty-run allocation. A new/replaced buffer or explicit cache clear cannot reuse old byte trust.

Only actual queued native draw writes mark an attempted mirror pending. The first subsequent admitted cache update after a fallible uncommitted attempt discards that mirror and writes the complete active prefix again. A real sticky backend fault also invalidates it at the mutable frame boundary, even if a diagnostic was already consumed. Only a trustworthy submission commits pending trust. Portable frame validation before upload does not mark the mirror pending. This is a conservative upload-reuse guarantee, not a claim that a failed frame rolls back GPU staging.

Material-row mirrors retain the existing one-span FnOnce behavior; Wasm draw uploads, Tier1 data textures, shader/source geometry, record order, sequential IDs, and public APIs are not changed. No native hardware or speed result follows from upload byte counts.

## Evidence gate

The exact R99 main old-proof host run 52833236224, job 163547981385 independently reproduced the expected coarse writes and missing mirror-trust recovery guards on actual software Vulkan llvmpipe Full1 and negotiated Full4. Both routes selected one actual unit test, each 27 phases and 8 old negative controls. Each distant two-row edit really issued a single 655,360-byte write for 4,096 active records and eight changed image pixels. Old identical recovery after actual typed/backend post-write failures issued zero writes and was explicitly not trusted for replay, even though the old images happened to be correct. No visible corruption or physical GPU timing is asserted.

The corrected acceptance requires the same frozen fixture/actual queue observer, including 320 queued bytes in two distant whole-row writes, the deterministic threshold/ranking/cap controls, exact whole-buffer byte replay, actual independent image oracle on both native Full modes, and complete active-prefix rewrite after either admitted failure before a subsequent warm no-write. Tests check sparse range selection, growth/truncation, cap/invalid-allocation fallback and randomized byte replay. Full native/Wasm/Studio and existing R79 material/Tier1 checks remain required; source-bound outputs must be freshly verified. Corrected results are not claimed until the actual corrected proof passes.
