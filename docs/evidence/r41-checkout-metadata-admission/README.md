# R41 checkout metadata destination admission: guarded red and corrected proof

The accepted R40 verifier is from `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`, SHA-256 `6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13`. The exact test-only object is `e5ab99afe9beba9a3957b209f2cccbe6deb99af2`, tree `aaa14922d8d7d5aa270f7ee51ae955c75d35b374`; it adds the guarded CLI diagnostic and design only. The actual corrected one-path source object is `cb099e831fd1f5d094256bffaf96c20ead319e31`, tree `67e558dd7ea918f3c4c38964b25be059c518e214`, direct child of the test-only object. Corrected verifier SHA-256 `5a7d325da545b60eac61ec20e69b1b841aba705ece9c751dee493243a7ba9d9d`, exact ten added preflight lines, no deletions. Both invalid metadata destinations are inspected before either write; missing and ordinary regular tracked outputs retain their existing behavior.

## Actual original and corrected controls

The original unchanged verifier was actually run in five new isolated disposable Git fixtures (ten child CLI calls). It returned guarded red exit 1, five retained healthy controls and three exact forbidden write effects. Both ordinary stale and missing tracked metadata cases regenerated the independent exact counters and manifest, then verified read-only; all three invalid destination read-only controls refused without writes.

- Original BUNDLE.json symlink: the self-authored sibling sentinel became exact generated BUNDLE bytes and ordinary SHA256SUMS was rewritten before the original non-regular refusal.
- Original SHA256SUMS symlink: its sibling sentinel became exact generated checksum bytes and ordinary BUNDLE.json was rewritten before the original non-regular refusal.
- Original SHA256SUMS directory: ordinary BUNDLE.json was rewritten before the directory failure, with directory child and sibling sentinel unchanged.

All link paths were relative to self-authored sibling sentinels inside the corresponding fresh temporary case. No real checkout, external file, network, package output or existing user data was modified. The original full receipt SHA-256 is `0fce11d76710a73d307bf92ef17d4945fae52f05300342dc239e07b664126d72`.

The identical test fixture was actually run with the corrected verifier. It returned `no_gap_observed`, exit 0: five healthy controls and all three target subprocesses refused with their exact invalid-destination path before either metadata write. Complete before/after states were unchanged for each target, the two ordinary success receipts and three read-only refusal errors exactly matched the original, and fixture source/index bytes were unchanged. Corrected full receipt SHA-256 `57545b99db434211e1ab89c6782d0d7d5ee50cbc4782f46ed226a8b619a4b0cb`. The root independently reran the same original and corrected probes and reproduced both receipt hashes; no duplicate root raw set is stored. This is a static destination-kind preflight guarantee only, not atomic two-file commit, hardlink, concurrent writer, crash recovery, or general adversarial filesystem proof.

## Existing actual controls

Inside an isolated complete corrected checkout, 75 pure Python unittests passed (24 release-quality, 22 package inventory, 9 Web sources, 6 dependency inventory, 4 native readback, 4 npm inventory, 6 Three renderer input). All three wiring-gate controls passed. Full ordinary checkout metadata regeneration and subsequent read-only verification each matched all 3,733 checks; only the two metadata outputs changed in the isolated working tree. The real candidate checkout did not change. Actual Python receipt SHA-256 `44ffb2f7a5f280764df614d8d5154b97b4ba0139cefbe6cf7eec756bedf6e542`. Cargo was absent locally; the genuine offline Cargo suite was **not** rerun in this local proof and remains an actual hosted gate, not a purported skip/pass.

## Canonical lossless retention and independent replay

Each actual raw member is retained exactly once in one text bundle: `baseline-raw.json` (43 members), `corrected-raw.json` (43 members), or `python-raw.json` (21 members). These include original stdout, stderr, numeric exits, complete before/after path states and original receipts. Encode each member's JSON `text` value as UTF-8 to reproduce the exact original bytes; length and SHA-256 are recorded for every member. No raw binary/archive duplication or lossy log normalization is used.

`audit.py` is a separate read-only raw-state verifier. It independently recomputes the expected fixture manifests using the two exact verifier bytes, authenticates each raw member by its recorded length/hash, rechecks the original forbidden effects and corrected complete state equality, compares all healthy controls, and verifies exact existing Python exit/count/log receipts. Its actual `audit-actual.json` passed all checks. It never executes the product or creates a sentinel. Reproduce with the exact original and corrected verifier files:

```sh
git show f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9:scripts/verify_bundle.py > /tmp/r41-old-verifier.py
git show cb099e831fd1f5d094256bffaf96c20ead319e31:scripts/verify_bundle.py > /tmp/r41-new-verifier.py
python3 -B audit.py THIS_EVIDENCE_DIRECTORY /tmp/r41-old-verifier.py /tmp/r41-new-verifier.py
```

This directory is evidence-only. No product source, workflow, tag, or release ref is altered by it.
