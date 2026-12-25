# Frozen integration checklist (read-only review)

- Previous integrated R23 commit 2fcedfb has an independently verified
  fresh Web binding: 205 source and 11 generated output files match;
  the npm binding check also passes. The R24 additive raw method is
  deliberately absent from these old generated files.
- Integrate only f22b7dd's scoped delta after R23. Regenerate both CPU
  and GPU-capable WASM modules, their JS glue, both high- and low-level
  declarations and BUILD_BINDING/SOURCES together through web_sources.py
  --build. Do not hand-stamp or fabricate declarations. Verify fresh
  binding, tsc and actual Node suite (179 prior +12 R24 =191 absent
  other parallel additions).
- The resolved read touches only the selected light node, leaves stored
  values untouched, and uses the exact render/export fallback for
  collapsed basis. Omitted pose under invalid world composition must
  error before writing; fully explicit pose can detach and survive
  removing invalid former node. Non-detach edits and raw attach_light
  retain their previous semantics. Failed finish/shadow validation
  retains the previous stored values and attachment.
- Do not describe arbitrary previous spotlight rollback as bitwise
  exact (see separate rollback-drift.md; existing pre-R24 behavior).
  No expansion of R24 scope.
- Actual local/Node/native evidence does not establish arbitrary GPU
  adapter or hosted CI success. Frozen hosted Linux Vulkan evidence
  separately records constant-alpha next-up leakage only for tilted
  UV: 44 (Vulkan 1x), 52 (4x), 44 (Tier1) pixels; later headed
  steps not run in that hosted job. This is unrelated to R24.
- Portable evidence should have only repository-relative checkout
  and redacted host-target paths; R23 archived SDK folder scan found
  no residual private filesystem prefixes.
