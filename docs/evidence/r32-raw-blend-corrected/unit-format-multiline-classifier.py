import json
import pathlib
import re

root=pathlib.Path("dist/r32-raw-blend-unit-format")
expected=("unit","clippy-render","clippy-gpu","fmt-core","fmt-gpu")
lines=(root/"rc.txt").read_text().splitlines()
rc={k:int(v) for k,v in (line.split("=",1) for line in lines)}
assert len(lines)==len(expected) and set(rc)==set(expected), rc
log=(root/"unit.log").read_text()
result=re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",log)
required=(
    "raw_blend_joins_stable_transparent_order_without_mask_markers",
    "raw_mask_line_buffer_runs_preserve_original_group_order",
    "shared_material_rows_are_exact_and_first_seen_for_every_draw_pass",
    "styled_line_shader_lowers_to_webgl2_with_constant_uv_fallback",
    "wave_a_all_tier1_composed_shaders_lower_to_es300_and_meet_webgl2_budgets",
)
# Special handling only for the one named test whose nocapture stdout spans lines.
# Expected names and budgets are from the exact tested wave0_webgl2_spike.rs cases.
def named_pass(n, text):
    if n+" ... ok" in text:
        return True
    if n!="wave_a_all_tier1_composed_shaders_lower_to_es300_and_meet_webgl2_budgets":
        return False
    prefix="test "+n+" ... "
    if text.count(prefix)!=1:
        return False
    rest=text.split(prefix,1)[1].splitlines()
    expected=["pbr_tier1::vs_main","pbr_tier1::fs_main","pbr_tier1::fs_selection","pbr_tier1::fs_primitive","csm_tier1::vs_csm_depth","csm_tier1::fs_csm_depth","post_tier1::vs_fullscreen","post_tier1::fs_bloom_downsample","post_tier1::fs_bloom_upsample","post_tier1::fs_ssao_blur","post_tier1::fs_main","post_tier1::fs_fxaa","particles_v4::vs_main","particles_v4::fs_main","gaussian_splat_v5::vs_splat","gaussian_splat_v5::fs_splat","primitives::vs_debug_line","primitives::fs_debug_line","primitives::vs_custom"]
    if len(rest)<len(expected)+1 or rest[len(expected)]!="ok":
        return False
    rows=[]
    for line in rest[:len(expected)]:
        m=re.fullmatch(r"\[TIER1 ES300 OK\] ([A-Za-z0-9_]+::[A-Za-z0-9_]+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)",line)
        if m is None:
            return False
        label,u,t,s,g=m.groups()
        if int(u)>11 or int(t)>16 or int(s)!=0 or int(g)<=0:
            return False
        rows.append(label)
    return rows==expected and text.count("[TIER1 ES300 OK]")==len(expected)

receipt={
    "tested_source":"4743960fada29e8bcc932903507870f4d7ba1c3b",
    "source_tree":"9beea282bb8c208e88efbe6f6e5447ffccb032bd",
    "rc":rc,"regular_lib_and_shader_test_counts":result,
    "named_passes":{n:named_pass(n,log) for n in required},
    "scope":"follow-up regular GPU library unit/Naga GLSL source tests and strict lint/format only; original actual renderer controls belong to d163b4f; no actual adapter runtime in this follow-up"
}
(root/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
assert rc==dict.fromkeys(expected,0), rc
assert result==[("42","0","15"),("6","0","0")], result
assert all(receipt["named_passes"].values()),receipt["named_passes"]
assert "test result: FAILED" not in log and "NOT RUN:" not in log
print("R32_UNIT_FORMAT_CLIPPY_GREEN regular_lib=42 ignored_adapter=15 shader=6")
