#!/usr/bin/env bash
# Helper only: actual new and retained old CPU LUT fixture, separate raw scopes.
set -euo pipefail
[[ "$#" = 2 ]] || { echo 'usage: RUNNER OUTPUT_DIR INPUT_DIR' >&2; exit 2; }
mkdir -p "$1"
E=$(realpath "$1")
H=$(realpath "$2")
test -z "$(find "$E" -mindepth 1 -maxdepth 1 -print -quit)"
(cd "$H"; sha256sum -c SHA256SUMS)
capture() {
  local stem=$1 rc
  shift
  set +e
  "$@" >"$E/$stem.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" >"$E/$stem.exit"
}
status=0
for profile in debug release; do
  flags=()
  if [[ $profile == release ]]; then flags=(--release); fi
  for phase in legacy desired; do
    stem="$profile-$phase"
    raw="$E/$stem-raw"; mkdir "$raw"
    capture "$stem" env TRIA_R66_LUT_EVIDENCE="$raw" cargo test --locked "${flags[@]}" -p tria-render --test "r66_cpu_display_lut_$phase" -- --nocapture --test-threads=1
    capture "$stem-guard" python3 -B "$H/verify-r66-display-lut.py" --phase "$phase" --log "$E/$stem.log" --exit "$E/$stem.exit" --raw "$raw" --baseline "$H/old-$profile-legacy.receipt.json" --receipt "$E/$stem.receipt.json"
    if [[ $(cat "$E/$stem.exit") != 0 || $(cat "$E/$stem-guard.exit") != 0 ]]; then
      status=1
    fi
  done
done
if [[ $status == 0 ]]; then
  capture joined python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1])
summary={}
for phase,count,changed,unchanged,markers in (('legacy',44,0,44,23),('desired',62,12,32,42)):
    files=[]
    records=[]
    for profile in ('debug','release'):
        stem=f'{profile}-{phase}'
        raw={f.name:f.read_bytes() for f in (p/(stem+'-raw')).iterdir()}
        result=json.loads((p/(stem+'.receipt.json')).read_bytes())
        assert len(raw)==result['buffer_count']==count and len(result['markers'])==markers
        assert result['actual_exit']==0 and set(raw)==set(result['raw'])
        for n,b in raw.items():
            assert result['raw'][n]=={'size':len(b),'sha256':hashlib.sha256(b).hexdigest()}
        assert len(result['historical_baseline']['changed'])==changed
        assert len(result['historical_baseline']['unchanged'])==unchanged
        files.append(raw);records.append(result)
    assert files[0]==files[1]
    assert records[0]['markers']==records[1]['markers']
    assert records[0]['historical_baseline']['changed']==records[1]['historical_baseline']['changed']
    assert records[0]['historical_baseline']['unchanged']==records[1]['historical_baseline']['unchanged']
    summary[phase]={'actual_buffers_each':count,'debug_release_full_raw_exact':True,
                   'actual_markers_each':markers,'historical_common_changed':changed,
                   'historical_common_unchanged':unchanged}
print(json.dumps({'classification':'native_cpu_display_lut_both_profiles_exact','profiles':summary},sort_keys=True,indent=2))
PY
  if [[ $(cat "$E/joined.exit") != 0 ]]; then status=1; fi
fi
exit "$status"
