#!/usr/bin/env bash
# Actual R67 CPU DoF old/corrected proof, independent raw classifier.
# No execution until source is externally pinned and authorized.
set -euo pipefail
mode=${1:?old-or-corrected}
E=$(realpath -m "${2:?fresh-output-directory}")
guard=$(realpath "${3:?frozen-guard.py}")
old=${4:-}
[[ "$mode" == old || "$mode" == corrected ]]
if [[ "$mode" == corrected ]]; then old=$(realpath "${old:?immutable-old-evidence-directory}"); else test -z "$old"; fi
test ! -e "$E"
mkdir -p "$E"
printf '%s  %s\n' \
  8b1df6a68d86fa113e038140a58c4e6e7cef5eb2ca7c7f3489dc480bc511d152 "$guard" \
  e3698b6cce6d42863073b201b39921a7486001183e49f605de1f40f49f3ee75f crates/tria-render/tests/r67_cpu_dof_odd_desired.rs \
  bb0b632fea6ecaf9d561af4e60c7d5656b18bb4d760d95ab6a924f46bd990557 crates/tria-render/tests/r67_cpu_dof_odd_legacy.rs \
  ff0f22785a891fb577792d58a0788fdb7da00b741a4acab0e8b76aae4669e9a8 crates/tria-render/tests/r67_dof_odd_support/mod.rs | sha256sum -c - > "$E/fixture-pins.log"
capture() {
  local label=$1 rc; shift
  if "$@" > "$label.log" 2>&1; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" > "$label.exit"
}
for profile in debug release; do
  flags=()
  if [[ "$profile" == release ]]; then flags=(--release); fi
  P="$E/$profile"; mkdir "$P"
  for phase in legacy desired; do
    label="$P/$phase"
    mkdir "$label-raw"
    capture "$label" env TRIA_R67_DOF_RAW_DIR="$label-raw" cargo test --locked "${flags[@]}" -p tria-render --test "r67_cpu_dof_odd_$phase" -- --nocapture --test-threads=1
    args=()
    if [[ "$phase" == desired ]]; then args+=(--legacy-receipt "$P/legacy-receipt.json"); fi
    if [[ "$mode" == corrected ]]; then args+=(--old-receipt "$old/$profile/$phase-receipt.json"); fi
    capture "$label-guard" python3 -B "$guard" --phase "$mode-$phase" --log "$label.log" --exit "$label.exit" --raw "$label-raw" --receipt "$label-receipt.json" "${args[@]}"
    test "$(cat "$label-guard.exit")" = 0
  done
done
capture "$E/joined" python3 -B - "$E" "$mode" <<'PY'
import hashlib,json,pathlib,sys
E=pathlib.Path(sys.argv[1]);mode=sys.argv[2]
summary={}
for phase,n,m in (("legacy",72,37),("desired",84,49)):
    expect=101 if mode=="old" and phase=="desired" else 0
    left,right=[json.loads((E/p/f"{phase}-receipt.json").read_bytes()) for p in ("debug","release")]
    assert left["phase"]==right["phase"]==mode+"-"+phase
    assert left["exit"]==right["exit"]==expect
    assert len(left["raw"])==len(right["raw"])==n and left["raw"]==right["raw"]
    assert left["rows"]==right["rows"] and left["pairs"]==right["pairs"]
    assert left["markers"]==right["markers"]==m
    assert left["marker_sha256_sorted_no_terminal_lf"]==right["marker_sha256_sorted_no_terminal_lf"]
    for profile in ("debug","release"):
        q=E/profile
        assert (q/f"{phase}.exit").read_text().strip()==str(expect)
        assert (q/f"{phase}-guard.exit").read_text().strip()=="0"
        assert (q/f"{phase}-guard.log").read_bytes().startswith(b"confirmed_")
    for name,digest in left["raw"].items():
        a,b=[(E/p/f"{phase}-raw"/name).read_bytes() for p in ("debug","release")]
        assert a==b and len(a)==digest["bytes"] and hashlib.sha256(a).hexdigest()==digest["sha256"]
    summary[phase]={"files_per_profile":n,"markers_per_profile":m,"debug_release_full_raw_exact":True,"target_exit":expect,"marker_digest":left["marker_sha256_sorted_no_terminal_lf"]}
result={"classification":"confirmed_old_odd_footprint_gap_both_profiles" if mode=="old" else "confirmed_corrected_odd_footprint_both_profiles","scope":"CPU only; actual whole frame color/depth and old retained controls, no GPU/Web claim","profiles":summary}
print(json.dumps(result,sort_keys=True,indent=2))
PY
test "$(cat "$E/joined.exit")" = 0
