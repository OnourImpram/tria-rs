# Canonical orthographic screen-space reflection rays

`fs_ssr` reconstructs view-space positions and a local surface normal from
Hi-Z depth. A perspective camera uses the eye-relative view vector
`normalize(-p0)`. A canonical orthographic camera instead has parallel rays:
its view-space direction from the surface toward the camera is `(0, 0, 1)`.
Use the existing validated standard orthographic camera classification for
this decision. Combined-only, perspective and unrecognized camera matrices
retain the previous eye-relative path. The private advanced uniform retains
its 448-byte layout; its former unused `pass_params.w` slot stores the flag
only for supported, enabled SSR. No march, Hi-Z, distance, tone-map or public
API change is involved. Downlevel unsupported SSR remains unsupported.

## Reproduce the native witness

The ignored integration test uses genuine native software Vulkan (Mesa
llvmpipe, CPU adapter), with Full 1x, Full 4x and forced downlevel 1x modes.
It renders distinct red and blue targets and a tilted neutral receiver from
two separately represented orthographic cameras with precisely equal combined
view-projection matrices, but different lateral eye positions. Independent
geometry checks prove that all 16 receiver ROI pixel centers can reflect the
separate target at the authored long distance, and not at the short distance.
Existing perspective and legacy combined-only cameras are separate controls.
The test checks complete 256x256 RGBA readbacks, actual render statistics,
software adapter identity and supported sample counts. It retains disabled,
zero-intensity, short-distance and repeated long-distance controls.

With a native Mesa Vulkan ICD selected by the environment, from the repository
root:

```sh
export WGPU_BACKEND=vulkan
# For a private Mesa installation, set VK_ICD_FILENAMES and VK_DRIVER_FILES
# to its actual lavapipe ICD JSON; do not substitute a different adapter.
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r58_orthographic_ssr orthographic_ssr_analytic_target_and_shifted_radial_miss \
  -- --exact

out=$(mktemp -d)
export TRIA_R58_ORTHO_SSR_RAW="$out/raw"
set +e
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml \
  --test r58_orthographic_ssr actual_orthographic_ssr_parallel_camera_invariance \
  -- --ignored --exact --nocapture --test-threads=1 > "$out/run.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$out/exit"
python3 scripts/verify-r58-orthographic-ssr.py --raw "$out/raw" \
  --log "$out/run.log" --exit-file "$out/exit" --expect green \
  --out "$out/verified.json"
```

The same test on the prior product with only the test fixture added records
four intentional guarded failures after all 108 readbacks. The independent
classifier accepts that complete old result with `--expect red` only. There is
no interpretation of partial logs as a guarded failure. A verified old receipt
can additionally be supplied to a corrected run via `--prior`: retained
perspective, legacy, downlevel and canonical disabled/zero outputs must remain
byte-identical. Within the corrected run each supported canonical camera pair
must produce the exact same full long-distance image and a nonzero independently
verified primary-color reflection. Short-distance controls and all other
invariant checks remain mandatory.

This is a bounded native software GPU regression witness, not a physical GPU
benchmark, browser WebGL2 test, full SSR correctness claim or performance
comparison.
