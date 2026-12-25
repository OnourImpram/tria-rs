# R42 actual vendor-admission regression and correction

The earlier parked hypothesis and scratch test-first source are retained in the parent folder. After R41 acceptance, the exact unchanged fixture `../baseline-draft.py` (SHA-256 `f007ddb24bde18103dd22dae51a13e6c83bc560910d6eb0db93b16eda0fd9a60`) was executed on the independently verified accepted checkout `af0a66214dbf975bb8ef6104b16689741ac92ee1`. The exact common R42 test-only source is `3a8b5d6b5b1d90404e927c8458432b07c508cd1a`, tree `beb35e3a445bb71d76314e043018ab9ed35c9475`.

## Actual guarded red

Original fixture exit 1, classification `confirmed_guarded_red`, all three healthy controls and both exact target cases proved. The healthy vendor archive included all three expected members and 37 archive digests. A listed-file hash tamper failed with the original exact `src/lib.rs` diagnostic and did not replace the prior output. Restoring source and metadata gave byte-identical healthy archive output.

With only the Cargo.toml checksum row omitted, the source file was still present and byte-identical. The existing strict source vendor checker correctly rejected the inconsistent inventory. Nevertheless the actual package CLI returned zero, replaced its prior output, and emitted a checksum-valid 36-digest synthetic ZIP missing the dependency's Cargo.toml. The extracted vendor metadata checker also accepted the incomplete inventory. Independently removing the source Cargo.toml while leaving the same omitted checksum row reproduced the exact same incomplete ZIP bytes, and the original source metadata gate accepted this second case. The two actual target outcomes were not inferred from a compiler failure or synthetic parser output.

## Actual narrow correction

Both approved product changes were tested in an isolated local checkout with exact old and new file bytes. The package vendor path now shares the existing lockfile union and full vendor admission check before creating the temporary ZIP, retaining per-member validation and output ordering. The vendor inventory checker now rejects missing listed Cargo.toml after its existing inventory mismatch priority; all listed paths continue to use the existing regular-file and SHA-256 validation.

| Path | Old Git blob | Corrected Git blob |
|---|---|---|
| scripts/package.py | 3829add05e7af86a5a468c719d3f696db035e932 | b0ed91593867022cccf621cacad23776b616e82f |
| scripts/dependency_inventory.py | 7fc748049e9f53c997c1c1275b72d6883a04ba2d | 2e6023eb1db6e4fb92caff1038ed0032faf9aac7 |
| scripts/test_dependency_inventory.py (fixture-only) | 0a8b04765bfdd656ef859b3e1622a9ed8816e789 | 637c60565533327a02719d0c742d284f35b0fdcd |

The unchanged fixture on the corrected product returned zero, `no_gap_observed`, both targets denied with the exact expected syndrome-specific errors and their prior output bytes retained. The original fixture input bytes were compared across both runs; all matched. Positive/restore archive byte equality holds within each run, not across product source changes. Both test-only and product receipts are explicitly local synthetic-container evidence, not a real Cargo build, registry artifact authenticity check, vendored distribution certification, or external dependency claim.

The unchanged existing dependency-inventory suite initially failed exactly its old synthetic positive because it did not create a Cargo.toml for each synthetic package. That original failure is preserved. The sole approved positive fixture adjustment added canonical self-authored manifests and checksum entries (3 to 6 verified files), without weakening the prior negative controls. Subsequently all 75 pure Python unittest cases across seven suites and all three custom wiring controls passed with strict original exits zero. The initial local receipt wrapper mistakenly treated the custom wiring output as unittest output; the retained original logs have exact custom success markers and were independently replayed without re-running the suites. The genuine Cargo offline gate was not run locally because Cargo is unavailable; the actual hosted gate remains required.

## Lossless raw evidence

`raw-members.json` holds all 55 original UTF-8 log, exit and receipt files with 22 unique content-addressed payloads. Duplicate bytes such as identical receipt/stdout and empty logs are stored only once; every original path, length and SHA-256 can be recovered. No synthetic release ZIP, duplicate baseline draft, duplicate previous read-only receipt, or actual provider distribution is stored here. `audit.py` is an independent replay of the actual original raw bytes; `audit-actual.json` records its actual successful result.

Replay from this directory without running the product:

```sh
python3 -B audit.py raw-members.json
```
