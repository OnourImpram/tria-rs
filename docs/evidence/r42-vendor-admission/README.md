# R42 test-first plan (scratch only; not launched)

Parked until exact R41 acceptance. Candidate source is af0a66214dbf975bb8ef6104b16689741ac92ee1, tree d5354284229f1abd31f354b1ce154867319aee81. The earlier read-only synthetic CLI counterexample on its guard-normalized predecessor verified a real output-admission gap: an existing valid vendor Cargo.toml whose checksum entry alone was omitted triggered the existing strict source inventory denial, but the actual package CLI replaced a prior-output sentinel and emitted a checksum-valid archive missing the dependency's manifest. The extracted metadata checker itself accepted the incomplete inventory. A listed-file tamper was correctly rejected before replacing the sentinel; restored original metadata reproduced a healthy archive byte-identically.

The scratch draft uses only the existing synthetic product-container fixture, one self-authored vendor package in five synthetic lockfiles, and a new isolated evidence directory. It does not claim a real registry archive, actual offline Cargo compilation, source authenticity or a full vendored R41 release. The draft has not been executed. Source is pinned and not modified.

## Proposed exact baseline and corrected behavioral outcomes

1. Healthy positive: source inventory accepted, real package CLI succeeds, vendor checksum metadata + Cargo.toml + src/lib.rs present; exact outer digest verifier passes.
2. Listed file modified: source gate and package reject; prior output sentinel untouched. The old package's existing exact error is src/lib.rs; shared strict gate should preserve the more precise vendor file checksum mismatch.
3. Cargo.toml still present and exact, only its row omitted from metadata: existing source inventory rejects exact vendor inventory mismatch, old actual package succeeds and omits manifest; desired package rejection with same exact existing inventory denial and sentinel untouched.
4. Cargo.toml actually absent and its metadata row omitted: predicted old source metadata gate accepts, old package succeeds, old extracted gate accepts incomplete package; desired source and package rejection for missing mandatory vendor package manifest, sentinel untouched. This second case is a prediction until actual baseline, never a verified red by itself.
5. Restore original bytes: exact same healthy archive and source receipt. No fixture modification by the package call itself.

Strict diagnostic classification is RC1 only for both complete old target outcomes and all 3 exact controls; RC0 only both precise corrected denials with unchanged positive/restore bytes; any mixed, setup, compiler/import or control failure is inconclusive RC2. The new synthetic artifact gzip timestamp is normalized only within the fixture for independent replay. Existing real archive validators and all prior source controls must remain.

A narrow candidate correction after root authorization: delegate package's vendor admission to existing locked_inventory and verify_vendor before replacing output (same exact five lockfiles); in verify_vendor, after existing listed-vs-actual inventory check, require Cargo.toml a listed regular file for each locked package, preserving existing precise inventory mismatch priority. Then retain existing per-file SHA checks and only emit verified members. No network/authenticity guarantee, no arbitrary registry dependency change, no public API/runtime change, no new package format.

After acceptance and root explicit authorization:
```sh
python3 -B tria-evidence/r42-vendor-admission-draft.py tria-r41-source-integrated /new/isolated/r42-baseline-evidence
```

No command in this plan has been run for the draft. Actual earlier result remains the separately recorded read-only diagnostic receipt; root must approve test-only object and exact corrected source only after strict actual proof.
