#!/usr/bin/env bash
# Corrected R66 native PLY actuals, exact old receipts, r188 and retained controls.
# E must not exist; H carries the exact owner helpers and old receipts.
# Optional S holds caller-verified full-command target slices <label>.log/exit.
# A slice is reused only with its exact actual command exit; missing paired
# evidence is an error. Missing both files runs the corresponding focused test.
set -euo pipefail
[[ "$#" == 3 || "$#" == 4 ]]
E=$(realpath -m "$1");H=$(realpath "$2");REF=$(realpath "$3")
S=;if [[ "$#" == 4 ]];then S=$(realpath "$4");[[ -d "$S" ]];fi
[[ ! -e "$E" ]];mkdir -p "$E"
capture(){ local name=$1 rc;shift;if "$@" >"$E/$name.log" 2>&1;then rc=0;else rc=$?;fi;printf '%s\n' "$rc" >"$E/$name.exit"; }
receipt(){ local name=$1 rc;shift;if "$@" >"$E/$name.json" 2>"$E/$name.stderr";then rc=0;else rc=$?;fi;printf '%s\n' "$rc" >"$E/$name.exit"; }
actual(){
    local name=$1;shift
    if [[ -n "$S" && ( -e "$S/$name.log" || -e "$S/$name.exit" ) ]];then
        [[ -f "$S/$name.log" && -f "$S/$name.exit" ]]
        cp "$S/$name.log" "$S/$name.exit" "$E/"
        printf '%s\tverified-full-target-slice\n' "$name" >>"$E/test-inputs.tsv"
    else
        capture "$name" "$@"
        printf '%s\tfocused-command\n' "$name" >>"$E/test-inputs.tsv"
    fi
}
# Root must re-pin only these exact R66 fixture bytes after actual rustfmt.
fixture_pins(){
  local p="$H/fixture-pins.sha256"
  [[ $(awk '{print $2}' "$p") == "$(printf "%s\n" crates/tria-geometry/tests/r66_ply_face_colors.rs crates/tria/tests/r66_ply_face_colors.rs)" ]] || return 1
  sha256sum -c "$p" || return 1
  sha256sum -c - <<'CHECKSUMS'
8cf4eade015a2b9087e7bc9a5c08848776ef092c4cc05da118409b1e3f3e74cf  crates/tria-geometry/tests/r57_ply_face_uv.rs
6c8d3d17ff20ad9f688925339a972c00099992fc010cc6f4566cfb35b525a02c  crates/tria/tests/r57_ply_face_uv.rs
548cd5b55bf786bc243d725b10ca169b965d57a202310944d863f90052376e2d  crates/tria-splats/src/lib.rs
CHECKSUMS
}
capture fixture-pins fixture_pins
[[ $(cat "$E/fixture-pins.exit") == 0 ]]
for mode in debug release;do
 flags=();if [[ $mode == release ]];then flags=(--release);fi
 for lane in geometry facade;do
  if [[ $lane == geometry ]];then pkg=tria-geometry;features=();else pkg=tria;features=(--all-features);fi
  label="$lane-$mode"
  actual "$label" cargo test --locked "${flags[@]}" -p "$pkg" "${features[@]}" --test r66_ply_face_colors -- --nocapture --test-threads=1
  receipt "$label-guard" python3 -B "$H/verify-r66-ply-face-colors.py" "$lane" "$E/$label.log" "$(cat "$E/$label.exit")" --baseline "$H/old/$label-guard.json"
  actual "prior-$label" cargo test --locked "${flags[@]}" -p "$pkg" "${features[@]}" --test r57_ply_face_uv -- --nocapture --test-threads=1
 done
 # Always preserve the exact selected Gaussian test command and filtered count.
 capture "gaussian-$mode" cargo test --locked "${flags[@]}" -p tria-splats --lib parses_ -- --nocapture --test-threads=1
done
capture official-reference node "$H/r66-official-r188-ply-face-colors.mjs" "$REF/package" "$REF/three.tgz"
receipt joined python3 -B "$H/verify-r66-ply-corrected-joined.py" "$E" "$H"
[[ $(cat "$E/joined.exit") == 0 ]] || { cat "$E/joined.stderr" >&2;exit 1; }
