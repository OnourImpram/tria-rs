# Rust 1.101 Clippy compatibility: redundant closure borrow

The R30 scoped native runtime job on exact source
`4eeeb2489015237534468e466069e94f93657ac0`
([run 51601323875](https://github.com/OnourImpram/tria-rs/actions/runs/51601323875),
job 159490538808) passed all debug/release runtime tests but failed
strict Clippy on stable Rust 1.101.0 (4fe83d837 2026-12-22), reporting
`needless_borrows_for_generic_args` at `crates/tria-physics/src/mesh.rs:584`.

The file was byte-identical on the clean R29 parent and corrected R30
candidate (Git blob `70e288477a4cf018ea807f478bbb0fdecbf4b614`).
Replace `across.try_normalize().map(&spans)` with
`across.try_normalize().map(spans)`. The non-move closure only uses
immutable captures of the box reference and triangle corner array; it
implements Copy and its invocation, projection computations, iteration
and return type are unchanged. Passing the closure by value rather than
borrowing it is compatible with the Rust 1.88 minimum toolchain. This is a
one-line compatibility cleanup, independent of R30's contact graph
behavior; no collision math, tolerance or test change.

Source SHA256 before `45225d306df74265a0a58075d8af2bdb2b9f00d2eb6e62a1f8bcfbc4114c00f2`, after `0db8ade96d35df46299099884763d60b589501981aaa1d8477d1be57976d5489`.
The original actual runtime test receipts and Clippy failure remain
recorded. A separate current-stable scoped Clippy/format check is
required; no old-toolchain pin or lint suppression.
