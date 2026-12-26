#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?new evidence directory}")
test ! -e "$E";mkdir -p "$E"
for profile in debug release;do
  flags=();[[ "$profile" == release ]] && flags=(--release)
  rc=0
  cargo test --locked "${flags[@]}" -p tria-camera --test r67_checked_framing_scale -- --nocapture --test-threads=1 > "$E/$profile.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$E/$profile.exit"
done
python3 -B - "$E" <<'PY' > "$E/receipt.json"
import hashlib,json,pathlib,re,sys
E=pathlib.Path(sys.argv[1]); rows={}
expected=[f"R67_FRAME_SCALE case={case} corners=8 relative_fit=true homogeneous=exact depth=exact projection=exact shake=exact repeat=exact" for case in ("micro","dyadic","milliscale","ordinary")]
for p in ("debug","release"):
 raw=(E/f"{p}.log").read_bytes();assert (E/f"{p}.exit").read_bytes()==b"0\n"
 text=raw.decode();lines=[l[l.index("R67_FRAME_SCALE "):] for l in text.splitlines() if "R67_FRAME_SCALE " in l]
 assert lines==expected and "test result: ok. 1 passed; 0 failed;" in text
 assert len([l for l in text.splitlines() if "test result:" in l])==1
 rows[p]={"tests":1,"markers":len(lines),"rawSha256":hashlib.sha256(raw).hexdigest()}
print(json.dumps({"scope":"Supplemental corrected scale-relative framing control only; no old runtime or broad cross-scale claim.","profiles":rows,"orderedMarkers":expected},indent=2,sort_keys=True))
PY
