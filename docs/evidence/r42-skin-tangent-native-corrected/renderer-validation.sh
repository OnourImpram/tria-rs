set -euo pipefail
# Embed after immutable corrected-source checkout, source pins and Linux
# renderer prerequisites. The GPU lane must already have the one lavapipe
# ICD in both VK_DRIVER_FILES / VK_ICD_FILENAMES and WGPU_BACKEND=vulkan.
e="${R42_EVIDENCE_DIR:-$RUNNER_TEMP/r42-native-corrected}"
mkdir -p "$e"
test "$BACKEND" = cpu || test "$BACKEND" = gpu
printf '%s\n' "$BACKEND" > "$e/backend.txt"
bad=0
run_case() {
  local label="$1"; shift
  set +e
  "$@" > "$e/$label.log" 2>&1
  local rc=$?
  set -e
  printf '%s\n' "$rc" > "$e/$label.exit"
  cat "$e/$label.log"
  if [[ "$rc" != 0 ]]; then bad=1; fi
}
export CARGO_TERM_COLOR=never
if [[ "$BACKEND" == gpu ]]; then
  test "${WGPU_BACKEND:-}" = vulkan
  test -n "${VK_DRIVER_FILES:-}" && test "$VK_DRIVER_FILES" = "${VK_ICD_FILENAMES:-}"
  test -f "$VK_DRIVER_FILES"
  case "$VK_DRIVER_FILES" in */lvp_icd*.json) ;; *) exit 2;; esac
  export TRIA_R42_REQUIRE_SOFTWARE_VULKAN=1 TRIA_R36_REQUIRE_SOFTWARE_VULKAN=1 TRIA_R41_REQUIRE_SOFTWARE_VULKAN=1 TRIA_R40_REQUIRE_SOFTWARE_VULKAN=1 TRIA_R38_REQUIRE_SOFTWARE_VULKAN=1
fi
args=(); if [[ "$BACKEND" == gpu ]]; then args+=(--ignored); fi
run_case r41-normal cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r41_skin_normal_transform "${BACKEND}_skinned_nonuniform_normals_match_baked_inverse_transpose" -- "${args[@]}" --exact --nocapture --test-threads=1
run_case r41-normal-guard python3 -B scripts/verify-r41-skin-normal-transform.py "$BACKEND" "$e/r41-normal.log" "$(cat "$e/r41-normal.exit")" "$e/r41-classification.json"
run_case renderer cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r42_skin_tangent_handedness "${BACKEND}_reflected_skin_preserves_authored_tangent_handedness" -- "${args[@]}" --exact --nocapture --test-threads=1
run_case renderer-guard python3 -B scripts/verify-r42-skin-tangent-handedness.py "$BACKEND" "$e/renderer.log" "$(cat "$e/renderer.exit")" "$e/classification.json"
# Retrieve the exact existing R36 guard from the already audited R41 final archive.
python3 - "$e/r36-owner-guard.py" <<'PYR42_R36'
from pathlib import Path
import hashlib,sys,zipfile
prior=Path("docs/evidence/r41-final-native-retained-renderer-controls/tria-r41-native-named-final.zip")
assert hashlib.sha256(prior.read_bytes()).hexdigest()=="fbdf9422970b6025d713240e25c24b7aaf184b2bb542bde833fa917ea70820f2"
with zipfile.ZipFile(prior) as z: raw=z.read("renderer-guard.py")
assert hashlib.sha256(raw).hexdigest()=="c7adb8c9c3a7760766cdd88ae2ab7dac1e71d51b5adce9d499d8936f6834a78f"
Path(sys.argv[1]).write_bytes(raw)
PYR42_R36
run_case r36-model cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r36_mirrored_tangent_frame "${BACKEND}_static_mirrored_model_preserves_authored_tangent_frame_handedness" -- "${args[@]}" --exact --nocapture --test-threads=1
run_case r36-model-guard python3 -B "$e/r36-owner-guard.py" "$BACKEND" "$e/r36-model.log" "$(cat "$e/r36-model.exit")" "$e/r36-classification.json"
run_case r36-zero cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r36_mirrored_tangent_zero_hand "${BACKEND}_mirrored_zero_or_absent_tangent_hand_preserves_existing_behavior" -- "${args[@]}" --exact --nocapture --test-threads=1
if [[ "$BACKEND" == cpu ]]; then
  run_case all-lib cargo test --locked -p tria-render --all-features --lib -- --nocapture --test-threads=1
  run_case r15-skin-cpu cargo test --locked --manifest-path crates/tria-render/Cargo.toml --all-features --test r15_skin_weight_audit -- --nocapture --test-threads=1
  run_case posed-picking-cpu cargo test --locked --manifest-path crates/tria-render/Cargo.toml --all-features --test posed_picking -- --nocapture --test-threads=1
  run_case r23-mixed-pose-cpu cargo test --locked --manifest-path crates/tria-render/Cargo.toml --all-features --test r23_camera_mixed_pose -- --nocapture --test-threads=1
  run_case r9-morph-cpu cargo test --locked --manifest-path crates/tria-render/Cargo.toml --all-features --test r9_morph_weight_audit -- --nocapture --test-threads=1
else
  run_case all-lib cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --lib -- --nocapture --test-threads=1
  run_case r9-morph-gpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r9_morph_weight_gpu -- --ignored --nocapture --test-threads=1
  run_case tangent-morph-gpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test tangent_morph_gpu -- --ignored --nocapture --test-threads=1
  run_case r18-unpaired-gpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r18_unpaired_skin_streams_gpu -- --ignored --nocapture --test-threads=1
  run_case r16-skin-order-gpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r16_active_skin_sort_gpu -- --ignored --nocapture --test-threads=1
fi
run_case r38-compat cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r38_static_small_tangent_compat "${BACKEND}_static_tangent_restoration_preserves_degenerate_and_bound_pose_paths" -- "${args[@]}" --exact --nocapture --test-threads=1
run_case r40-order cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r40_orthographic_transparency_order "${BACKEND}_canonical_orthographic_transparency_is_view_depth_ordered" -- "${args[@]}" --exact --nocapture --test-threads=1
run_case r40-order-guard python3 -B scripts/verify-r40-orthographic-transparency.py "$BACKEND" "$e/r40-order.log" "$(cat "$e/r40-order.exit")" "$e/r40-classification.json"
if [[ "$BACKEND" == cpu ]]; then
  run_case strict-clippy cargo clippy --locked -p tria-render --all-features --all-targets -- -D warnings
  run_case strict-fmt cargo fmt -p tria-render -- --check
else
  run_case r40-dual-uv-gpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r40_dual_uv_sampling gpu_dual_uv_slot_views_match_independent_baked_and_clipped_references -- --ignored --exact --nocapture --test-threads=1
  run_case shader-es300 cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test wave0_webgl2_spike -- --nocapture --test-threads=1
  run_case strict-clippy cargo clippy --locked --manifest-path crates/tria-wgpu/Cargo.toml --all-features --all-targets -- -D warnings
  run_case strict-fmt cargo fmt --manifest-path crates/tria-wgpu/Cargo.toml --all --check
fi
run_case corrected-regression-guard python3 - "$BACKEND" "$e" <<'PYR42_RENDER'
import collections, hashlib, itertools, json, pathlib, re, sys, zipfile
backend = sys.argv[1]
e = pathlib.Path(sys.argv[2])
assert backend in ("cpu", "gpu")
gpu = backend == "gpu"
modes = {("WebGpuFull", "1"), ("WebGpuFull", "4"), ("WebGl2Downlevel", "1")}
old_modes = {"Vulkan · 1×", "Vulkan · Tier1"}
log = lambda label: (e / (label + ".log")).read_text()
rc = lambda label: int((e / (label + ".exit")).read_text())
res = lambda s: re.findall(
    r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",
    s,
)
names = lambda s: collections.Counter(re.findall(r"(?m)^test ([^\n]+?) \.\.\.", s))
def exact_summary(label, passed, ignored=0, filtered=0, tests=None):
    s = log(label)
    assert rc(label) == 0 and "NOT RUN" not in s and "could not compile" not in s, label
    assert res(s) == [(str(passed), "0", str(ignored), "0", str(filtered))], (label, res(s))
    if tests is not None:
        assert names(s) == collections.Counter(tests), (label, names(s), tests)
    return s
def adapter_ok(info):
    return all(x in info for x in ("backend: Vulkan", "device_type: Cpu", 'driver: "llvmpipe"'))
def receipt(label, scope, witnesses, controls, adapter_count):
    r = json.loads((e / label).read_text())
    assert r["status"] == "confirmed_no_gap" and r["cargo_exit"] == 0 and r["differing"] == 0, scope
    assert (r["witnesses"], r["controls"], len(r["adapters"])) == (witnesses, controls, adapter_count), scope
    return r
# The original owner guards run unchanged as independent CLI commands.
primary = receipt("r41-classification.json", "R41 live skin normals", 12 if gpu else 4, 54 if gpu else 18, 3 if gpu else 0)
assert rc("r41-normal") == rc("r41-normal-guard") == 0
assert all(r["desired_diff"] == 0 and r["legacy_diff"] == r["separation"] == 256 for r in primary["witness_rows"])
assert all(r["actual"] == r["desired"] for r in primary["witness_rows"])
r40 = receipt("r40-classification.json", "R40 orthographic transparency", 12 if gpu else 6, 42 if gpu else 16, 3 if gpu else 0)
assert rc("r40-order") == rc("r40-order-guard") == 0
# R42 retains the exact original test + independent strict complete inventory.
r42 = receipt("classification.json", "R42 reflected skin tangent authored hand",
              48 if gpu else 16, 114 if gpu else 38, 3 if gpu else 0)
assert rc("renderer") == rc("renderer-guard") == 0
assert r42["compat"] == (6 if gpu else 2)
assert all(r["desired_diff"] == 0 and r["legacy_diff"] == r["separation"] == 1024
           and r["actual"] == r["desired"] for r in r42["witness_rows"])
r36 = receipt("r36-classification.json", "R36 model tangent parity",
              24 if gpu else 8, 54 if gpu else 18, 3 if gpu else 0)
assert rc("r36-model") == rc("r36-model-guard") == 0
assert all(r["reference_diff"] == 0 and r["legacy_diff"] == r["separation"] == 1024
           and r["actual"] == r["expected"] for r in r36["witness_rows"])

# Exact former final artifact (already archived in R41 ancestry) binds every
# retained library test name, not just the aggregate result count.
prior = pathlib.Path("docs/evidence/r41-final-native-retained-renderer-controls/tria-r41-native-named-final.zip")
assert hashlib.sha256(prior.read_bytes()).hexdigest() == "fbdf9422970b6025d713240e25c24b7aaf184b2bb542bde833fa917ea70820f2"
with zipfile.ZipFile(prior) as z:
    former_lib = z.read(f"old-{backend}-lib.log").decode()
    former_compat = z.read(f"compat-{backend}.log").decode()
    former_r40 = json.loads(z.read(f"ortho-{backend}-classification.json"))
    former_r36 = json.loads(z.read(f"tangent-{backend}-classification.json"))
    former_zero = z.read(f"zero-{backend}.log").decode()
extra = [
    "gpu::r42_hiz_tests::normalized_footprints_cover_every_fine_center",
    "gpu::r42_hiz_tests::actual_product_hiz_normalized_conservative_mips",
] if gpu else [
    "raster::tests::skinned_tangent_handedness_requires_safe_active_affine_orientation",
]
current_lib = exact_summary("all-lib", 47 if gpu else 102, 17 if gpu else 0)
assert names(current_lib) == names(former_lib) + collections.Counter(extra), (
    names(current_lib) - names(former_lib), names(former_lib) - names(current_lib))
for test in extra:
    state = "ignored" if test.endswith("actual_product_hiz_normalized_conservative_mips") else "ok"
    assert current_lib.count("test " + test + " ... " + state) == 1, test

# R36 zero-hand controls remain separate from the reflected skin path.
zero = exact_summary("r36-zero", 1, filtered=1,
                     tests=[backend + "_mirrored_zero_or_absent_tangent_hand_preserves_existing_behavior"])
expected_modes = {"CPU"} if not gpu else {f"GPU {tier} samples={samples}" for tier, samples in modes}
zero_rows = re.findall(r"R36_ZERO_HAND_CONTROL (CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14]) case=(mirror_[xy]) hand=(plus_zero|minus_zero|absent) coverage=1024 reference_diff=0 depth=(exact|na) green=(\d+) zero_pair_exact=true", zero)
want_zero = set(itertools.product(expected_modes, ("mirror_x", "mirror_y"), ("plus_zero", "minus_zero", "absent")))
assert len(zero_rows) == len(want_zero) == zero.count("R36_ZERO_HAND_CONTROL ") and {r[:3] for r in zero_rows} == want_zero
for _, case, hand, depth, green in zero_rows:
    want = 230 if ((case == "mirror_x") == (hand == "absent")) else 25
    assert abs(int(green) - want) <= 1 and depth == ("na" if gpu else "exact")
zero_adapter = re.findall(r"R36_ZERO_HAND_ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=Rgba16Float (AdapterInfo \{[^\n]+\})", zero)
assert len(zero_adapter) == zero.count("R36_ZERO_HAND_ADAPTER ") == (3 if gpu else 0)
assert {r[:2] for r in zero_adapter} == (modes if gpu else set()) and all(adapter_ok(a) for _,_,a in zero_adapter)
assert re.findall(r"R36_ZERO_HAND_SUMMARY (CPU|GPU) controls=(\d+)", zero) == [(backend.upper(), str(len(want_zero)))]

# R38 bound/degenerate tangent paths are separate from the corrected live
# normal direction. Require the original full-image comparisons and geometry
# controls, not cross-run byte identity as a substitute for execution.
compat = exact_summary(
    "r38-compat", 1, filtered=1,
    tests=[backend + "_static_tangent_restoration_preserves_degenerate_and_bound_pose_paths"],
)
cases = {"LowSource", "Parallel", "ZeroVector", "MorphActive", "MorphZero", "MorphUnbound",
         "SkinBound", "SkinZeroWeights", "SkinUnpaired"}
restored = {"MorphUnbound", "SkinUnpaired"}
mode_pattern = r"(CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14])"
expected_modes = {"CPU"} if not gpu else {f"GPU {tier} samples={samples}" for tier, samples in modes}
rows = re.findall(
    r"R38_TANGENT_COMPAT_CONTROL " + mode_pattern
    + r" case=(\w+) restored=(true|false) coverage=1024 reference_diff=0"
      r" depth=(exact|na) pick=(exact|na) worker=(exact|na) center=(\[[0-9, ]+\])",
    compat,
)
want = {(mode, case) for mode in expected_modes for case in cases}
assert len(rows) == len(want) == compat.count("R38_TANGENT_COMPAT_CONTROL ") and {r[:2] for r in rows} == want
geo = "na" if gpu else "exact"
for mode, case, used, depth, pick, worker, center in rows:
    assert (used == "true") == (case in restored) and depth == pick == worker == geo
    p = json.loads(center)
    assert len(p) == 4 and all(type(x) is int and 0 <= x <= 255 for x in p) and p[3] == 255
    assert abs(p[0] - (230 if case in restored else 168)) <= 1
adapters = re.findall(r"R38_TANGENT_COMPAT_ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=(\S+) (AdapterInfo \{[^\n]+\})", compat)
assert len(adapters) == compat.count("R38_TANGENT_COMPAT_ADAPTER ") == (3 if gpu else 0)
assert {r[:2] for r in adapters} == (modes if gpu else set())
assert all(h == "Rgba16Float" and adapter_ok(a) for _, _, h, a in adapters)
assert re.findall(r"R38_TANGENT_COMPAT_SUMMARY (CPU|GPU) controls=(\d+)", compat) == [(backend.upper(), str(len(want)))]
semantic = lambda s, prefix: [x for x in re.findall(prefix + r"[^\n]+", s) if "ADAPTER" not in x]
result = {
    "backend": backend, "primary": {"witnesses": primary["witnesses"], "controls": primary["controls"], "adapters": len(primary["adapters"]), "status": primary["status"]},
    "r42Tangent": {"witnesses": r42["witnesses"], "controls": r42["controls"], "compat": r42["compat"], "adapters": len(r42["adapters"]), "status": r42["status"]},
    "r36Model": {"witnesses": r36["witnesses"], "controls": r36["controls"], "adapters": len(r36["adapters"]), "priorOwnerRowsEqual": all(r36[k] == former_r36[k] for k in ("witness_rows", "control_rows"))},
    "r36Zero": {"controls": len(zero_rows), "adapters": len(zero_adapter), "priorSemanticRowsByteEqual": semantic(zero, "R36_ZERO_HAND_") == semantic(former_zero, "R36_ZERO_HAND_")},
    "fullLib": res(current_lib), "formerNames": sum(names(former_lib).values()), "newNames": sum(names(current_lib).values()),
    "newPrivateTests": extra, "r38Compat": {"controls": len(rows), "adapters": len(adapters), "priorSemanticRowsByteEqual": semantic(compat, "R38_TANGENT_COMPAT_") == semantic(former_compat, "R38_TANGENT_COMPAT_")},
    "r40Orthographic": {"witnesses": r40["witnesses"], "controls": r40["controls"], "adapters": len(r40["adapters"]), "status": r40["status"], "priorOwnerRowsEqual": all(r40[k] == former_r40[k] for k in ("witness_rows", "control_rows"))},
}
if not gpu:
    skin = exact_summary("r15-skin-cpu", 2, tests=[
        "valid_skin_weights_render_and_pick_exactly_like_baked_plane_with_or_without_culling",
        "nonconvex_or_overflowed_weights_never_reach_a_frame",
    ])
    skin_rows = re.findall(r"weights=(\[[^\n]+?\]), joints=(\[[^\n]+?\]), fully_weighted=(true|false), cull=(true|false): exact baked coverage=1024 and picks", skin)
    assert len(skin_rows) == len(set(skin_rows)) == 10
    assert collections.Counter(r[3] for r in skin_rows) == {"true": 5, "false": 5}
    exact_summary("posed-picking-cpu", 3, tests=[
        "morph_then_skin_changes_the_picked_triangle_and_raster_coverage_together",
        "different_poses_of_one_shared_mesh_are_not_aliased",
        "overflow_in_a_pose_is_reported_by_the_index_not_used_as_a_rest_pose_hit",
    ])
    mixed = exact_summary("r23-mixed-pose-cpu", 1, tests=[
        "mixed_morph_siblings_across_cameras_and_live_ancestor_edits_remain_exact",
    ])
    mixed_rows = re.findall(r"step=(\d+) camera=([01]): culled/full and shared/unique, combined/separate, cold/warm exact, draws=(\d+)", mixed)
    assert len(mixed_rows) == 8 and {(int(s), int(c)) for s, c, _ in mixed_rows} == set(itertools.product(range(4), range(2)))
    assert all(0 < int(n) < 10 for _, _, n in mixed_rows)
    assert mixed.count("48 exact CPU images and old snapshot preserved") == 1
    morph = exact_summary("r9-morph-cpu", 2, tests=[
        "small_finite_morph_weights_have_mathematically_correct_bounds_raster_and_picks",
        "small_morphs_move_casters_in_the_cpu_shadow_pass",
    ])
    morph_rows = re.findall(r"(incoming|outgoing) weight=(\S+) delta=(\S+) shift=(\S+) cull_draws=\d+ colored cull/full/reference=\d+/\d+/\d+ center single/prepared=\[[^\n]+?\]/\[[^\n]+?\] exact=(true|false)", morph)
    assert len(morph_rows) == 12 and len({(r[0],r[1]) for r in morph_rows}) == 12 and all(r[-1] == "true" for r in morph_rows)
    result.update({"oldSkinWeightControls": 10, "posedPickingTests": 3, "oldMixedPoseComparisons": 48, "oldSmallMorphControls": 12})
else:
    morph = exact_summary("r9-morph-gpu", 1, tests=["small_nonzero_morphs_match_baked_color_normal_tangent_and_shadow"])
    assert set(re.findall(r"tiny morph color and shadow exact on (Vulkan · (?:1×|Tier1))", morph)) == old_modes
    assert morph.count("tiny morph color and shadow exact on ") == 2
    exact_summary("tangent-morph-gpu", 1, tests=["tangent_only_morph_matches_cpu_baked_reference_on_gpu"])
    unpaired = exact_summary("r18-unpaired-gpu", 2, tests=[
        "unpaired_skin_stream_removal_matches_baked_rest_and_culling",
        "shared_palette_stays_live_for_paired_draws_and_reattachment",
    ])
    urows = re.findall(r"(Vulkan · (?:1×|Tier1)) (opaque depth|camera culling) (Paired|RemovedJoints|RemovedWeights|RemovedBoth|RestoredJoints|RestoredWeights) cull=(true|false): CPU=baked; actual (\[[0-9, ]+\]), expected (\[[0-9, ]+\]), differing_pixels=(\d+)", unpaired)
    wanted = set(itertools.product(old_modes, ("opaque depth", "camera culling"), ("Paired","RemovedJoints","RemovedWeights","RemovedBoth","RestoredJoints","RestoredWeights"), ("true","false")))
    assert len(urows) == len(wanted) == 48 and {r[:4] for r in urows} == wanted
    assert all(r[4] == r[5] and r[6] == "0" for r in urows)
    shared = re.findall(r"(Vulkan · (?:1×|Tier1)) shared live palette offset=([^\n ]+) right_paired=(true|false): exact baked CPU/GPU", unpaired)
    assert len(shared) == 12 and collections.Counter(r[0] for r in shared) == {m: 6 for m in old_modes}
    expected_shared = collections.Counter([("0","false"),("0.4","false"),("-0.4","false"),("-0.4","true"),("0.4","true"),("0.4","false")])
    for m in old_modes:
        assert collections.Counter(r[1:] for r in shared if r[0] == m) == expected_shared
    order = exact_summary("r16-skin-order-gpu", 1, tests=["inactive_skin_joints_and_rest_fallback_keep_transparent_gpu_order"])
    order_rows = re.findall(r"(Vulkan · (?:1×|Tier1)): all inactive/active joint ordering and warm palette edit baked controls exact", order)
    assert len(order_rows) == 2 and set(order_rows) == old_modes
    dual = exact_summary("r40-dual-uv-gpu", 1, tests=["gpu_dual_uv_slot_views_match_independent_baked_and_clipped_references"])
    dual_adapters = re.findall(r"(?m)R40_DUAL_UV_GPU_ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=Rgba16Float (AdapterInfo \{[^\n]+\})$", dual)
    assert len(dual_adapters) == 3 and {r[:2] for r in dual_adapters} == modes and all(adapter_ok(a) for _, _, a in dual_adapters)
    dual_rows = re.findall(r"(?m)R40_DUAL_UV_GPU (WebGpuFull|WebGl2Downlevel) samples=([14]) primary=([01]) ao=(true|false) emissive=(true|false) differing=(\d+) separation=(\d+)$", dual)
    expected = {(a,s,p,ao,em) for (a,s),p,(ao,em) in itertools.product(modes, ["0","1"], [("true","false"),("false","true"),("true","true")])}
    assert len(dual_rows) == 18 and {r[:5] for r in dual_rows} == expected and all(int(r[5]) == 0 and int(r[6]) > 500 for r in dual_rows)
    clip = re.findall(r"(?m)R40_DUAL_UV_GPU_CLIP (WebGpuFull|WebGl2Downlevel) samples=([14]) primary=([01]) differing=(\d+) separation=(\d+)$", dual)
    assert len(clip) == 6 and {r[:3] for r in clip} == {(a,s,p) for (a,s),p in itertools.product(modes, ["0","1"])} and all(int(r[3]) == 0 and int(r[4]) > 100 for r in clip)
    assert dual.count("R40_DUAL_UV_GPU_SUMMARY modes=3 constant=18 clipped=6") == 1
    shader = exact_summary("shader-es300", 7, tests=[
        "static_source_tangent_private_interface_lowers_to_es300",
        "styled_line_shader_lowers_to_webgl2_with_constant_uv_fallback",
        "validate_all_six_live_wgsl_shaders_with_naga",
        "probe_a_csm_depth_2d_array_es300_webgl",
        "probe_b_live_shaders_and_depth_msaa_es300_webgl",
        "probe_c_data_texture_load_es300_webgl",
        "wave_a_all_tier1_composed_shaders_lower_to_es300_and_meet_webgl2_budgets",
    ])
    assert shader.count("R38_TANGENT_INTERFACE locations=9 components=25 perspective_center=true es300=4") == 1
    wgsl = re.findall(r"\[WGSL OK\] (\w+\.wgsl) \((\d+) bytes\)", shader)
    assert len(wgsl) == 6 and {n for n,_ in wgsl} == {"clustered_pbr_v5.wgsl","csm_shadow_v5.wgsl","gaussian_splat_v5.wgsl","particles_v4.wgsl","post_v4.wgsl","primitives.wgsl"} and all(int(v) > 0 for _,v in wgsl)
    es = re.findall(r"\[TIER1 ES300 OK\] (\w+::\w+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)", shader)
    exact = ["pbr_tier1::vs_main","pbr_tier1::fs_main","pbr_tier1::fs_selection","pbr_tier1::fs_primitive","csm_tier1::vs_csm_depth","csm_tier1::fs_csm_depth","post_tier1::vs_fullscreen","post_tier1::fs_bloom_downsample","post_tier1::fs_bloom_upsample","post_tier1::fs_ssao_blur","post_tier1::fs_main","post_tier1::fs_fxaa","particles_v4::vs_main","particles_v4::fs_main","gaussian_splat_v5::vs_splat","gaussian_splat_v5::fs_splat","primitives::vs_debug_line","primitives::fs_debug_line","primitives::vs_custom"]
    assert [x[0] for x in es] == exact and shader.count("[TIER1 ES300 OK]") == 19
    assert all(int(u) <= 11 and int(t) <= 16 and int(st) == 0 and int(v) > 0 for _,u,t,st,v in es)
    result.update({"oldMorphGpuModes":2,"tangentMorphGpuTests":1,"oldUnpairedGpuControls":48,"oldSharedLivePaletteControls":12,"oldTransparentSkinOrderModes":2,"nativeDualUv":{"constant":18,"clipped":6,"adapters":3},"shader":{"tests":7,"wgsl":6,"es300":19,"locations":9,"components":25}})
assert rc("strict-clippy") == rc("strict-fmt") == 0
result["classification"] = "confirmed_all_exact_native_scope_pass"
result["scope"] = "Actual native CPU and strict software Vulkan; original R42, R41, R40 and R36 owner guards, prior retained same-backend controls, no physical GPU, cross-run image byte or benchmark claim"
(e / "full-render-regression.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, sort_keys=True))
PYR42_RENDER
test "$bad" = 0
