# R39 corrected native physics v1: named runtime passed, wrapper parser failed

The two original actual corrected debug/release artifacts of helper `c66e5abb52cbdc55a22a7fe88e4ab3e3e6c0232e`, [run 51701734646](https://github.com/OnourImpram/tria-rs/actions/runs/51701734646), tested source `8ca60d5a7e43a9c95836d947854c91bd7502d228`, tree `f8707737bd96012dafbcadcb52ab1fd351e33e47`. These are preserved once, separately from original guarded red baseline archives retained under `../r39-guarded-native-baselines/`.

Both actual named Rust tests exited 0. Both emitted all 216 rows, 184 controls, 32 candidates with zero faults, and exact terminal test success. The original wrapper nevertheless failed: the unchanged owner classifier expected an independent `ok` success line and received libtest's exact alternate `test spherical_plane_overlap_is_invariant_under_exact_tangent_translation ... ok` line after the complete summary. The original inconclusive owner receipt (RC0, reason `actual no-gap success`) remains in both raw archives, byte-identical after replay. All subsequent full physics, Clippy and formatter commands were skipped; no full-suite or strict-wrapper success is claimed for v1.

Independent verification checked both outer provider digests and byte counts, all 11 unique ZIP entries/CRCs and 10-member manifests, exact 53 source pins and the original embedded classifier. An in-memory adapter split only the exact unique alternate named success line, strictly after the complete terminal summary and before the exact Rust result. It did not edit the original archives or any of the 217 raw row/summary markers. Running the original classifier on this adapted input confirmed complete no-gap receipts in both profiles, byte-identical SHA-256 `42c9400170856307c03eb35a6b68b883e53d425afc29dedbae62ec6301f52c05`. All 184 original control rows and stable represented input digests exactly match the original red baseline; all 32 candidate mismatches are now matched.

Example: positive translated sphere near miss now has zero contact, and near hit one finite contact of depth 0.0004711132497. Poses and velocities are unchanged. The adapter source (SHA-256 `61f929dc55e1a003c1ec2112f35200d483f875cc5a57cae14045f245ddcf90ac`) is included verbatim. Parser-only synthetic preflight accepted the previously documented standalone-success and actual alternate named-success forms, retained original guarded red unchanged, and rejected 14 malformed/ambiguous cases. This is independent reclassification of actual raw named test logs, not an extra native execution or a passing overall wrapper.

Read-only audit:
```sh
python3 -B physics-independent-audit.py r39-physics-debug-corrected-v1.zip r39-physics-release-corrected-v1.zip
```

The independent audit script includes the exact adapter bytes at its start; the separately pinned adapter file also supplies the future temporary helper correction. No product source, tested fixture or original owner guard changed.
