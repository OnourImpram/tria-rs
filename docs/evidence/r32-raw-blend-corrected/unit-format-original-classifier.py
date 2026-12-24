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
receipt={
    "tested_source":"4743960fada29e8bcc932903507870f4d7ba1c3b",
    "source_tree":"9beea282bb8c208e88efbe6f6e5447ffccb032bd",
    "rc":rc,"regular_lib_and_shader_test_counts":result,
    "named_passes":{n:(n+" ... ok" in log) for n in required},
    "scope":"follow-up regular GPU library unit/Naga GLSL source tests and strict lint/format only; original actual renderer controls belong to d163b4f; no actual adapter runtime in this follow-up"
}
(root/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
assert rc==dict.fromkeys(expected,0), rc
assert result==[("42","0","15"),("6","0","0")], result
assert all(receipt["named_passes"].values()),receipt["named_passes"]
assert "test result: FAILED" not in log and "NOT RUN:" not in log
print("R32_UNIT_FORMAT_CLIPPY_GREEN regular_lib=42 ignored_adapter=15 shader=6")
