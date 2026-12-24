# R31 bounded Web model transport: isolated pure helper evidence

The exact source-only corrected object is
`67c3b66f856a6be313a81631e300a2e36760ff8b` (tree
`aa66ba324c5cd5ebf3c276dab39429d9c6acf098`), based on the tested R31 owner
guard and separate test-first object. It requires the exact independently
verified native manifest API from `a3128af89f8c8c8a0a5314294ce05e58e57b065e`.

Actual local Node 24.24.0 observations, no WASM invocation:

- Test-first pure helper import failed because the helper did not exist.
- An intermediate implementation failed one added case: a fetch wrapper
  ignored abort, returned a Response afterward, and its unused body remained
  uncancelled. Five preceding pure controls passed. The intermediate
  working draft was not committed as a separate release source object.
- The corrected helper cancels an unlocked late response body without
  awaiting a noncooperating cancel promise. Eleven pure tests pass, including
  actual UTF-8/source limits, cumulative byte charging across concurrent
  readers, child cancellation, original synchronous callback errors, ignored
  late resolver results, normalized custom subview byte accounting, bounded
  decoded-text re-encoding, direct GLB cap checking and native-compatible null
  resolver semantics. These are fake in-memory transport controls, not an
  internet or memory-leak test.

The source contains 14 new WASM-backed integration cases. Their JavaScript
syntax was checked, but their runtime and the new Rust bridge/TypeScript
compilation were **not run** here. They must run against a fresh integrated
asset-enabled WASM build; the old R30 binary has no manifest bridge. The
source-only peer review covered shared native metadata admission, exact URI
strings, redirect handling, bounded reads, cancellation, owner/adoption
checks, error compatibility and nullable resolver semantics. It found no
remaining blocking static issue after correction, but it is not runtime
evidence.

The final build must retain the CPU package ABI and existing tests; the
new model manifest bridge is in the asset-enabled module. Rebuild and verify
both generated modules and declarations, run the full SDK suite, validate
the installed package and check exact artifact source binding. Transport
limits are not peak process memory; custom resolvers own their I/O. Standalone
texture URL loading is unchanged. Timing values in the logs are test runner
durations, not performance comparisons.

The two red logs normalize only the private checkout path prefix to
`/tria/` and remove trailing line whitespace. The green log is byte-exact.
The receipt records both original and normalized SHA-256 digests.
