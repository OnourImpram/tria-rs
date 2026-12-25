# R40 test-first: canonical generated crate member consistency

R39 checks ordinary tracked nested crate member bytes and sanctioned shared literal relocations against the source. The accepted distribution also independently matched 38 root license copies and 18 generated README files, but the package validation's ordinary member set excludes those generated destinations. The staged original Cargo manifest is another explicitly generated exception. This diagnostic investigates these three narrowly defined categories, not normalized Cargo manifests, package authenticity, signatures, transport security, or any runtime capability.

## Exact baseline and positive oracle

The only allowed input is the already accepted R39 inner ZIP, 25,611,546 bytes, SHA-256 `4859a90cc1665e4d290f3cce4252e6fede515ec547e51b8b81730ab78ae6da0b`, final commit `1f5a977e8ba2483683a30eb0477fcaf36140da16`, tree `66008101d278b87d60c81bd4cd431864d75f2cb4`. The guard independently checks all 3,214 unique regular entries, CRC and 3,213 manifest hashes, exact 3,190 tracked source rows, pinned original source scripts, 19 crate inventories, 26 shared literal occurrences, 13 canonical shared copies and 14 rewritten consumers. The R39 independent 450 content rows remain exact. The new independent line-based oracle checks all 19 actual `Cargo.toml.orig` members: only the 66 sanctioned local Tria dependency version pin insertions are allowed and exactly reverse to the source text, preserving parsed TOML outside those pins. Combined exact byte rows: 469 (367 ordinary, 14 rewritten, 13 shared canonical, 38 canonical licenses, 18 generated README, 19 staged original manifests).

The retained validator's actual `package.artifacts()` must consume all 22 generated paths before the diagnostic. This is an actual local copy-only test; the original ZIP must stay exact, and there is no new build, browser, compiler, network, package-manager or publication.

## Four separate disposable negatives

Each case begins at the original exact `tria-physics-1.0.0.crate` (53 regular members). The two license-heading case changes and the generated README case change are deliberately same-length and nonfunctional; the staged `Cargo.toml.orig` change affects only the description casing. The normalized `Cargo.toml`, all dependency pins, all other member bytes, order, sizes and semantic tar metadata must remain exact. The two affected crate-report output hashes are the only report changes, checked both semantically and in raw JSON bytes. The full extracted inventory can differ only in this one nested crate and the report. All four changes are independent, each restored before the next.

| Nested member | Expected diagnostic distinction |
| --- | --- |
| `LICENSE-MIT` | Canonical root license copy exact |
| `LICENSE-APACHE` | Canonical root license copy exact |
| `README.md` | Canonically generated description/version/prose exact |
| `Cargo.toml.orig` | Source manifest plus precisely sanctioned version inserts exact |

The independent oracle must identify exactly the chosen mismatch among 469 rows, with all other content rows and source bytes intact. All original/restored product gate results must be identical and include exactly 22 generated paths. A guard-valid baseline red is only all four exact independent mutant mismatches plus all four old product gate acceptances; a corrected no-gap result is only all four precise category-independent crate/member byte denials `Generated crate member bytes differ in tria-physics-1.0.0.crate: <member>`, with every positive verified. Mixed, missing, unrelated or generic failures remain inconclusive. No mutant archive is returned or published; only original and altered report text, exact witness rows and receipt are retained. Root may later authorize a separate narrowly scoped production correction if the actual guarded red is verified.

## Commands

Run the pure classifier control only:

```sh
python3 -B scripts/verify-r40-generated-crate-member-content.py --self-test
```

Run the exact local diagnostic only against an authorized, previously verified original archive and a new evidence directory:

```sh
python3 -B scripts/verify-r40-generated-crate-member-content.py ACCEPTED_R39_INNER.zip NEW_EVIDENCE_DIR
```

Exit 1 is a confirmed guarded gap, exit 0 is the precise no-gap classification, exit 2 is inconclusive. The design is a test-first hypothesis, not an assurance that the expected gap has occurred before an actual receipt.
