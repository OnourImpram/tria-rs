# R42 test-first: reflected skeletal tangent handedness

Scratch test-only draft on exact accepted-candidate R41 `af0a66214dbf975bb8ef6104b16689741ac92ee1` / tree `d5354284229f1abd31f354b1ce154867319aee81`. This is a source-supported hypothesis and independently calculated finite geometric oracle, not an actual renderer result, product correction, shader ABI change, or release claim.

## Source-specific discrepancy

The already corrected R41 renderer uses an inverse-transpose normal for an ordinary positive-determinant nonuniform affine skin blend and deliberately leaves reflected/singular/projective, tangent and culling behavior outside that change. The R36 model-only authored tangent parity correction remains valid. A separate negative-determinant skeletal blend has not been corrected:

- `crates/tria-render/src/raster.rs`, exact blob `645f3acca5da726353f30d601617cd283f349b61`, lines 708–709: skinning transforms tangent XYZ by the represented blended matrix, retains tangent sign W. Lines 1602 and 1625–1637 adjust tangent sign only for the draw model matrix.
- `crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl`, exact blob `ce633c3147e8c505e539445a750f7fae99832df7`: the live skinning vertex branch similarly transforms the XYZ direction and keeps W; lines 291–300 flip W for the model determinant only.
- The explicit animation bake contract in `crates/tria-animation/src/skin.rs`, exact blob `c3b62f57b68f5f53df607d67b470b2fbff941610`, lines 230–240 transforms tangent XYZ and flips its hand if the **blended** transform's determinant is negative. Its existing negative-scale deformation fixture demonstrates that this is authored behavior, not an invented extrapolation.

The exact proposed test avoids an explicit animation bake or another renderer normal/tangent calculation as its reference. It constructs independently baked vertex coordinates, authored tangent direction and sign by enumerated signed XY permutations, with the exact original triangle indices and UV convention. All joint/model linear transformations in the witnessed final geometry are signed orthogonal permutations of XY with +Z preserved. The forward and inverse-transpose normal are therefore exactly equal; the R41 normal-vector magnitude change cannot explain the expected discrepancy. Double-sided material establishes an ordinary visible square and isolates tangent parity from single-sided reflected winding/culling.

## Independent finite numeric oracle

64×64 canonical separate orthographic camera, eye at origin looking toward −Z, plane size 1×1 at Z=−2, projected integer edges [16,48)², exactly 1,024 covered pixel centers and depth .5. Constant authored T=+X, N=+Z, B=wY; nonzero hands ±1 with matching source-plane UV orientation as in prior R36. Linear nearest 1×1 RGBA8 normal map [128,218,218,255] encodes the direction proportional to (1,181,181), with length sqrt(1+2×181²). Independent baked tangent direction is the signed world image of local +X. For the intended nonzero-hand result, the accompanying bitangent follows the signed world image of local +Y times original authored w. The old handedness result keeps the skeletal parity absent, applying model parity alone.

| Case | Active authored skin linear blend | Model XY | Combined geometric T / local Y | Desired versus old sign for original +w |
|---|---|---|---|---|
| Single reflected X | diag(−1,1,1) | identity | −X / +Y | −1 / +1 |
| Mixed-source reflected X | 0.5 diag(1,1,1)+0.5 diag(−3,1,1) | identity | −X / +Y | −1 / +1 |
| Single reflected Y | diag(1,−1,1) | identity | +X / −Y | −1 / +1 |
| Skin and model reflected X | diag(−1,1,1) | reflect X | +X / +Y | +1 / −1 |

The mixed-source blend deliberately contains one positive and one negative determinant source joint with valid equal, originally unnormalized weights [1,1,0,0]. Its final linear block is exactly the single-joint X reflection. The positive mixed-source control 0.5 diag(3,1,1)+0.5 diag(−1,1,1) is exactly identity and must retain its hand. This distinguishes the determinant of the actual represented blend from any-joint parity, vote or mean.

For original +w, the independent Normal-view display RGB after reflected X is [127,218,218] desired and [127,37,218] old. Reflected Y is [128,37,218] desired and [128,218,218] old. The two X reflections compose to [128,218,218] desired vs [128,37,218] old. Original −w reverses the green channel role without changing positions or normal Z. The independent vector after X reflection is (−1,±181,181) divided by its length; a neutral PBR surface under ordinary direct sun (0,1,1)/sqrt(2) has cosine .999992369… for +Y versus exactly 0 for −Y. Actual directional probe contrast must be ≥20 display codes, in the analytically predicted direction. The full desired and legacy images must differ on every one of the 1,024 covered pixels; the original live image must exactly match one of these independently baked same-backend images. The independent Normal-view CPU code must be exact; native GPU analytic display code may differ at most one 8-bit code per channel, while same-backend full RGBA comparisons remain byte-exact.

## Complete guards and controls

Per mode, the sixteen witness rows are four witnessed geometry cases × two nonzero hands × Normal/PBR appearances. Each uses exact independent baked geometry, old/desired hand image, full positive coverage and exact 1,024-pixel separation. CPU confirms full depth, same source node/world/UV pixel picks at four probes, actual requested worker1/4 equivalence. GPU confirms only exact same-backend RGBA. No implicit nearest-depth or physical GPU/parity claim.

Per mode there are 38 positive rows independently enumerated:
- 11 ordinary nondefect poses × both authored nonzero hands, Normal view: identity, mixed-parity positive identity, exact quarter-turn Z, positive determinant double-axis skin rotation, model-only reflect X, zero and tiny weights with reflected palette, remove JOINTS or WEIGHTS independently, unbound pose, and actual active identity with inactive reflected joint.
- identity, mixed-parity positive identity, and model-only reflect X × both hands, PBR view (6 rows).
- single reflected X and combined skin+model reflect X with no normal map and zero normal-map scale, authored +w (4 rows), remain unperturbed +Z.
- single reflected X and combined skin+model reflect X with +0, −0 and absent authored tangent hand (6 rows). Explicit zero/absent are legacy visual compatibility controls, not a claim of valid glTF w=0 or independent storage-bit validation. Both signed-zero full RGBA/depth images must match; the reflected X absent derivative-basis image must separate on all 1,024 pixels. The combined reflection absent-vs-zero difference is diagnostic only, with each independently exact baked-image and analytic Normal probe still mandatory. Two additional compatibility markers carry actual zero-pair/separation guards.

Actual CPU inventory 16 witnessed + 38 positive + 2 signed-zero compatibility rows. Actual native software Vulkan Full1×, Full4×, Tier1/downlevel1× each run identical source for totals 48/114/6 and three distinct actual llvmpipe CPU adapters, HDR Rgba16Float. Distinct original image/center directions and all actual positive rows are mandatory before a red/no-gap classification. Cross-check single and mixed reflected witness full row metrics, positive mixed identity, model-only desired image-center equivalence, combined two-reflection identity, inactive/rest controls, no-map/zero-scale and signed-zero visual centers.

Strict classifier:
- `confirmed_guarded_red`: exact intended Cargo RC101; all16 CPU or48 GPU witness images exact old hand, desired_diff=1024, legacy_diff=0, expected independent reference separation; all complete positive/compat/adapters and exact sole named terminal failure vector. No unrelated panic qualifies.
- `confirmed_no_gap`: exact RC0 and named success; every witness exact desired, legacy_diff=1024, every positive/control and adapter complete.
- Missing/corrupt/mixed result, compiler/adapter/no-op, wrong independent PBR contrast or unexpected unrelated fixture control -> inconclusive. Preserve original bytes and report; do not infer a product defect from failure to complete the guards.

## Proposed actual commands (root-only after accepted source)

```sh
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features \
  --test r42_skin_tangent_handedness cpu_reflected_skin_preserves_authored_tangent_handedness \
  -- --exact --nocapture --test-threads=1
# Separate actual Linux lane, unique lvp ICD in VK_DRIVER_FILES and
# VK_ICD_FILENAMES, WGPU_BACKEND=vulkan and appropriate XDG_RUNTIME_DIR:
TRIA_R42_REQUIRE_SOFTWARE_VULKAN=1 cargo test --locked \
  --manifest-path crates/tria-wgpu/Cargo.toml --all-features \
  --test r42_skin_tangent_handedness gpu_reflected_skin_preserves_authored_tangent_handedness \
  -- --ignored --exact --nocapture --test-threads=1
python3 -B scripts/verify-r42-skin-tangent-handedness.py cpu cpu.log "$cpu_exit" cpu-receipt.json
python3 -B scripts/verify-r42-skin-tangent-handedness.py gpu gpu.log "$gpu_exit" gpu-receipt.json
```

Each wrapper records exact source identity, actual Cargo exit (before any guard), raw log, exact original owner guard replay, environment and original archive digest; only intended fully guarded red or no-gap qualifies. Root launches combined baseline when authorized. No production change proposed until actual guarded red is accepted. If confirmed, scope any repair to meaningful nonzero authored tangent W for an ordinary finite active affine blended orientation-reversing skin transform, composing with existing model parity, without changing position, tangent XYZ, normal, joint weights or shader ABI; retain absent/zero hands and unsupported singular/projective/extreme fallbacks. Reflected nonuniform inverse-transpose, arbitrary varying-pose tangent interpolation, reflected skin single-sided culling, custom shader, and storage signed-zero bit preservation beyond separately tested behavior remain outside this witness.

Local pure preflight only: Python AST accepted; independently derived analytical witness/sign/control probes passed; the exact classifier accepted four complete **synthetic** CPU/GPU red/no-gap log inventories and rejected 34 deliberate malformed, wrong-outcome, adapter, compatibility and terminal negatives. No Rust compiler or formatter was available for this scratch-only draft, and no actual native renderer executed. The first authorized hosted run must establish the real guards.
