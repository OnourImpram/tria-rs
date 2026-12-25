# R41 checkout metadata destination admission probe

This is a test-first diagnostic of `scripts/verify_bundle.py --write-checkout`, not a new source archive/authenticity check, and not a concurrent-writer or general filesystem security claim. Baseline source is accepted R40 `f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9`; original verifier SHA-256 `6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13`.

The checkout metadata builder deliberately derives the two manifests from ordinary tracked bytes. The test independently computes the exact expected BUNDLE.json counters and SHA256SUMS from three synthetic tracked fixture files, including the exact copied verifier. It exercises only new disposable Git checkouts and self-authored sentinel paths within a fresh temporary directory. No existing checkout, external sentinel, user file, package archive, source mutation, network, or compiler is involved. Git index names and index bytes, all ordinary fixture bytes, all output kinds and relative link targets, and sibling/child sentinel contents are observed before and after each actual CLI call.

## Five healthy controls and three guarded target cases

1. Ordinary stale tracked BUNDLE.json and SHA256SUMS regenerate to the independently calculated exact bytes, then ordinary `--checkout` verifies without writes.
2. Both tracked metadata paths absent in the working tree regenerate to the same exact bytes, then ordinary `--checkout` verifies without writes.
3. For each of the three invalid destination fixtures below, the existing read-only `--checkout` refuses without changing bytes. These are three separate positive controls.

The guarded target cases replace only a single output destination in otherwise independent identical fixture copies:

- BUNDLE.json is a real relative symlink to a self-authored sibling sentinel under that case's temporary directory. SHA256SUMS remains an ordinary stale tracked file.
- SHA256SUMS is a real relative symlink to its own sibling sentinel. BUNDLE.json remains an ordinary stale tracked file.
- SHA256SUMS is a directory with a self-authored child sentinel. BUNDLE.json remains an ordinary stale tracked file.

The original expected refusal is strict: child exit 1, no stdout, known existing non-regular path or directory error, and the exact old forbidden side effects. For the first link, only the sibling sentinel (now exact generated BUNDLE bytes) and ordinary SHA256SUMS change. For the second, only the sibling sentinel (now exact generated checksum bytes) and ordinary BUNDLE.json change. For the directory, only BUNDLE.json changes before refusal; the directory and child, sibling sentinel, index, and all ordinary source bytes remain unchanged. The test never counts a generic error or setup failure as the desired red.

The intended narrow corrected admission rejects either invalid output before writing **either** destination. The exact corrected child diagnostic is `Invalid checkout metadata destination: BUNDLE.json` or `Invalid checkout metadata destination: SHA256SUMS`, exit 1, no stdout, with all before/after fixture states byte-identical. The ordinary stale/missing and existing read-only controls remain unchanged. A symlink creation failure or mixed/unknown result is inconclusive, not a skipped success. This is a pre-write admission guarantee for these observed static path kinds, not a claim of an atomic two-file transaction or race-free operation.

## Run and evidence

```sh
python3 -B scripts/verify-r41-checkout-metadata-destinations.py scripts/verify_bundle.py /tmp/r41-new-evidence
```

Use a new evidence directory. The test defaults to the exact accepted R40 verifier SHA-256. For a later separately reviewed corrected verifier, pass its exact `--verifier-sha256` (the supplied file must match). The original and corrected semantic guards are identical. Exit 1 and `confirmed_guarded_red` (all three old effects, five healthy controls), or exit 0 and `no_gap_observed` (all three refused before either write, five healthy controls), are the only guard-valid end states. Exit 2 is inconclusive. The test saves original stdout/stderr/exit and complete before/after path states for all ten actual child CLI calls, plus a separate structured receipt. The controlled temporary directories are removed, so no deliberately invalid destination persists in the real checkout.
