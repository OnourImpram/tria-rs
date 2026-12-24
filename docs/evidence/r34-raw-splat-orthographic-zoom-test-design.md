# R34 test-only raw isotropic splat orthographic zoom

Exact source base: R33 final bound `24bcced9a118e8e28f3cd8eefd10a0324347a1a2`, tree `c4ba52bca66eb2f57af3b8b81946d25cc8683bb2`. Verified raster blob `ab9dbda84aaf2881b988303cfbf5882abadb5318`, GPU scene blob `71895078e0be0afbea70933ff38b00e2df21d151` and Frame definitions `7e1e7dc245af75bde5821825b199d6ceaf7d03cc`. The relevant splat projection functions are unchanged from the previous source-level audit. This fixture is **test-only, not compiled or executed**. No production change, workflow or branch.

## Exact source candidate

Raw SplatRecord has world-space mean and 3D scale. In `tria-render/src/raster.rs::project_splats` the perspective branch obtains pixel focal scales from camera projection m00/m11, but any nonperspective branch uses viewport width/height divided by two. In `tria-wgpu/src/scene.rs::build_splats` the raw nonperspective branch (commented as an IDENTITY fallback) uses the same viewport-only variance formula, although the predicate includes ordinary standard orthographic cameras. The world mean is correctly transformed by view-projection, but current raw isotropic footprint is not scaled by orthographic zoom.

64×64, identity view, world mean (0,0,-2), raw isotropic sigma .125, opacity .8, red color, standard ortho near0/far4. Center NDC(0,0,.5), unchanged by zoom. Wide x/y ±1 gives projected sigmas (4,4) pixels, narrow ±.5 should give (8,8). Existing raw fallback uses (4,4) for both. Wide raw sigma .25 is independent same-backend reference for narrow sigma .125: both physical pixel sigma 8. Independent already projected controls use exact diagonal covariance var=px_sigma²+.3, inverse symmetric form and 3-sigma square support. X-only narrow uses (8,4). This is only standard isotropic fallback zoom, not a covariance/orientation/world-model scaling, KHR compliance or general camera parity test.

IEEE binary32 analytic source replay, **not actual image results**:

| Projection/reference | var X/Y | Radius | Predicted CPU nonblack pixels | x48,y32 probe |
| --- | --- | ---: | ---: | --- |
| unit raw sigma .125 | 16.3/16.3 | 12.11198 | 540 | black |
| uniform zoom or unit raw sigma .25 | 64.3/64.3 | 24.05618 | 2088 | red ~87 |
| asymmetric X zoom | 64.3/16.3 | 24.05618 | 1072 | red ~87 |

Projection zoom expected positive color where old unscaled footprint is black. Actual test uses same-backend full-image equality and nonempty, distinct positive coverage/probes, not an imposed cross-adapter byte count or analytic pixel count.

## Actual test selectors (future guarded native baseline only)

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r34_raw_splat_orthographic_zoom cpu_raw_isotropic_splat_obeys_orthographic_zoom -- --exact --nocapture --test-threads=1
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r34_raw_splat_orthographic_zoom gpu_raw_isotropic_splat_obeys_orthographic_zoom -- --ignored --exact --nocapture --test-threads=1
```

GPU should run actual software Vulkan Full1x, Full4x MSAA and downlevel1x as previous named evidence, `TRIA_R34_REQUIRE_SOFTWARE_VULKAN=1` with explicit lvp ICD, WGPU_BACKEND=vulkan. Guard actual adapter CPU Vulkan/llvmpipe/Rgba16Float, no missing/NOT RUN. Tests use each backend's own independent raw and projected references, **no CPU/GPU exact pixel parity claim**. CPU depth array is directly compared (splats do not write); GPU output-only comparisons and actual opaque blocker, no GPU depth-array claim (marker na).

Per mode require exactly one `R34_ORTHO_SPLAT_REFERENCE` positive row. Wide coverage >0; expanded X coverage > wide, uniform > X. Wide x/y probes both black [0,0,0,255], uniform x/y both positive red, x-only x positive red and y black. Nonempty center etc asserted in Rust. This prevents an empty or identical reference rendering from establishing red or green.

Nine exact `R34_ORTHO_SPLAT_CONTROL` rows per mode, all color_diff0, CPU depth_diff0/GPU na, actual/ref coverage equal:
- unit_projected, scaled_projected: raw wide sigma .125 and .25 independently match already projected pixel-sigma (4,4) and (8,8); positive wide/uniform coverage distinct.
- legacy_identity: matching raw combined-only IDENTITY position z=.5 matches standard unit-scale orthographic footprint exactly.
- translated_unit: translated eye and matching world mean, unchanged orthographic unit-scale footprint.
- projected_uniform and projected_asymmetric: projected pixel-space conic is independent of standard orthographic camera scale; no double-scaling.
- clear_camera and zero_opacity: coverage0; identical clear/empty output.
- opaque_blocker: actual uniform-zoom raw splat behind the nearer opaque blue plane matches plane alone. Exact CPU depth .25 center and full depth comparison; GPU same image and blue center/probe. No inferred GPU depth-array claim.

Three `R34_ORTHO_SPLAT_WITNESS` rows per mode:
- uniform_zoom = raw sigma .125 narrow standard ortho vs raw wide sigma .25.
- translated_zoom = same narrow projection, translated camera and matching world mean, same big raw reference.
- asymmetric_x_zoom = standard asymmetric x[-.25,.75], y[-1,1], mean x=.25 centers it, reference projected (8,4), independent x/y zoom.
All nonempty, accepted center/depth, no CPU depth writes. Predicted actual baseline (must verify) reference_diff>0 and old_wide_diff=0 for each; actual_coverage=wide_coverage, actual x/y black, reference coverage uniform/X and probes as corresponding reference row. Exact guard-valid CPU red only if named RC101, all 3 witness/9 control/1 reference markers, expected terminal left3/right0 `R34_ORTHO_RAW_SPLAT_ZOOM_RED`. GPU only complete guard-valid actual red if all 3 modes, 9 witness/27 control/3 reference and 3 adapter rows and exact terminal left9/right0 RC101. The terminal failure vector lists all actual per-mode/test differences. A missing control, compiler error, wrong terminal, or unexpected adapter is inconclusive. If actual unexpected values emerge, preserve and diagnose, do not soften the guard.

Desired unchanged-test green: ref_diff0, old_wide_diff>0 with matching expanded reference coverage/probes in each mode; all original controls exact; summaries differing=0, named actual Rust tests pass. Asymmetric X probe positive and Y black, uniform both positive, explicit reference frames unchanged.

## Narrow potential fix (not implemented)

After genuine actual red, apply canonical separated orthographic camera scale absolute m00/m11 to current **isotropic fallback** pixel sigmas of both CPU and GPU. Keep identity/legacy projection sentinel and perspective paths intact, preserve model translation mean, depth, sort, opacity, low-pass/clamps, projected records and current coverage semantics. Detect standard finite orthographic projection (canonical affine W and axis-diagonal projection) only; nonstandard/combined-only camera cases retain documented legacy fallback rather than inferring scale from arbitrary view-projection. Preserve bit-exact identity fallback operation order. Do not add full raw anisotropy, affine covariance or world-model scaling, SH, or KHR compliance claim. Actual CPU and same-backend software Vulkan test results required before any source integration.
