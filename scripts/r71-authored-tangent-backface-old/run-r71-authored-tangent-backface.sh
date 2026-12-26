#!/usr/bin/env bash
# R71 existing CPU normal mapping scoped actual proof (old or corrected).
set -euo pipefail
test "$#" -ge 3 && test "$#" -le 4
mode=$1; R=$(realpath -m "$2"); H=$(realpath "$3")
[[ "$mode" == old || "$mode" == corrected ]]
if [[ "$mode" == old ]]; then test "$#" -eq 3; else test "$#" -eq 4; OLD=$(realpath "$4"); fi
test ! -e "$R"; mkdir -p "$R"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$R" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
: "${GITHUB_SHA:?exact helper commit}"
: "${TRIA_R71_EVIDENCE_PARENT_COMMIT:?exact test-only or corrected source}"
: "${TRIA_R71_EVIDENCE_PARENT_TREE:?exact source tree}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$TRIA_R71_EVIDENCE_PARENT_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R71_EVIDENCE_PARENT_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(rustc +1.101.0 -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
git log -2 --format='%H %T %P' > "$R/checkout.txt"
{ rustc +1.101.0 -Vv; cargo +1.101.0 -V; uname -a; } > "$R/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$R/fixture-pins.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$R/helper-pins.log"
if [[ "$mode" == old ]]; then sha256sum -c "$H/source-pins-old.sha256" > "$R/source-pins-old.log"; fi
rc=0
for profile in debug release; do
    E="$R/$profile"; mkdir -p "$E/raw"
    flags=(); [[ "$profile" == release ]] && flags=(--release)
    code=0
    TRIA_R71_TANGENT_RAW_DIR="$E/raw" cargo +1.101.0 test --locked --offline -p tria-render "${flags[@]}" --test r71_authored_tangent_backface r71_authored_tangent_backface_normal_map_matches_baked_reference -- --exact --nocapture --test-threads=1 > "$E/run.log" 2>&1 || code=$?
    printf '%s\n' "$code" > "$E/run.exit"
    args=()
    if [[ "$mode" == corrected ]]; then args=(--old-map "$OLD/$profile/receipt.json"); fi
    code=0
    python3 -B "$H/verify-r71-authored-tangent-backface.py" --phase "$mode" --root "$E" "${args[@]}" --out "$E/receipt.json" > "$E/guard.log" 2>&1 || code=$?
    printf '%s\n' "$code" > "$E/guard.exit"
    [[ "$code" == 0 ]] || rc=1
done
test "$rc" = 0
python3 -B - "$R" "$mode" <<'PY'
import hashlib,json,pathlib,sys
p=pathlib.Path(sys.argv[1]);phase=sys.argv[2]
r={m:json.loads((p/m/"receipt.json").read_text()) for m in ("debug","release")}
assert r["debug"]["raw"]==r["release"]["raw"]
assert all(v["phase"]==phase and v["raw_count"]==152 and v["raw_bytes"]==2490368 for v in r.values())
assert all(v["runtime"]["unresolved"]==(5 if phase=="old" else 0) and v["healthy_rows"]==14 for v in r.values())
if phase=="corrected":
    assert all((v["old_new"]["changed"],v["old_new"]["retained"])==(10,142) for v in r.values())
out={"classification":"R71_actual_two_profile_"+phase+"_strict","complete_raw":304,"complete_raw_bytes":4980736,"cross_profile_whole_raw_exact":True,"profiles":{m:{"receipt_sha256":hashlib.sha256((p/m/"receipt.json").read_bytes()).hexdigest(),"raw_canonical_sha256":v["raw_canonical_sha256"],"marker_sha256":v["runtime"]["marker_sha256"],"runtime":v["runtime"]["actual_exit"]} for m,v in r.items()}}
(p/"joined.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\n");print(out["classification"])
PY
