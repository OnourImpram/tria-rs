#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?evidence}")
H=$(realpath "${2:?helpers}")
mkdir -p "$E"
for profile in debug release; do
  flags=(); [[ "$profile" != release ]] || flags=(--release)
  for lane in geometry facade; do
    crate=tria; [[ "$lane" != geometry ]] || crate=tria-geometry
    stem="$lane-$profile"
    set +e; cargo test --locked -p "$crate" "${flags[@]}" --all-features --test r64_stl_facet_colors -- --nocapture --test-threads=1 >"$E/$stem.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" >"$E/$stem.exit"
    set +e; python3 -B "$H/verify-r64-stl-facet-colors.py" "$lane" "$E/$stem.log" "$rc" >"$E/$stem.json" 2>"$E/$stem.guard.stderr"; guard=$?; set -e; printf '%s\n' "$guard" >"$E/$stem.guard.exit"
  done
done
for f in "$E"/*.guard.exit; do [[ $(cat "$f") = 0 ]] || { cat "${f%.exit}.stderr"; exit 1; }; done
python3 - "$E" <<'PY'
import json,sys,pathlib
p=pathlib.Path(sys.argv[1])
for lane in ('geometry','facade'):
    a,b=(json.loads((p/f'{lane}-{profile}.json').read_text()) for profile in ('debug','release'))
    assert a['classification']==b['classification']=='confirmed_guarded_red' and a['rows']==b['rows'],lane
PY
