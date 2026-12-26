#!/usr/bin/env bash
# R67 corrected native scope: one pinned host, exact immutable old archive,
# one verified official r188 package, and three unchanged owner runtime lanes.
set -euo pipefail
[[ $# == 5 ]] || { echo 'usage: RUN E H OLD_ACTUAL NORMALIZED_SOURCE NORMALIZED_TREE' >&2; exit 2; }
E=$(realpath -m "$1")
H=$(realpath "$2")
OLD=$(realpath "$3")
SRC=$4; SRC_TREE=$5
test ! -e "$E"
mkdir -p "$E"
(cd "$H"; sha256sum -c source-helper.sha256) > "$E/helper-pins.log"
python3 -B "$H/verify-r67-native-corrected-source.py" --source "$SRC" --tree "$SRC_TREE" --fixture-pins "$H/normalized-fixture-pins.sha256" > "$E/corrected-source-binding.json"
# Verify every original member and replay old raw/diagnostic guards from the
# actual immutable old extraction (never rerun old native tests).
python3 -B "$H/verify-r67-native-old-retained.py" --old "$OLD" --helpers "$H" --map "$H/r67-native-old-actual-map.json" > "$E/old-binding.json"
# One official package download for all actual native owner reference checks.
REF="${RUNNER_TEMP:?runner temp}/r67-native-official-three-r188"
test ! -e "$REF"
mkdir -p "$REF"
curl --fail --silent --show-error --location 'https://registry.npmjs.org/three/-/three-0.188.0.tgz' -o "$REF/three.tgz"
test "$(wc -c < "$REF/three.tgz")" = 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$REF/three.tgz" | sha256sum -c - > "$E/official-pins.log"
tar -xzf "$REF/three.tgz" -C "$REF" \
    package/build/three.module.js package/build/three.core.js package/package.json package/LICENSE \
    package/examples/jsm/exporters/GLTFExporter.js
python3 -B - "$REF" <<'PY' > "$E/official-source.json"
import hashlib,json,pathlib,sys
P=pathlib.Path(sys.argv[1])
known={"package/build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
       "package/build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
       "package/package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
       "package/LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"}
exporter="package/examples/jsm/exporters/GLTFExporter.js"
H=lambda b:hashlib.sha256(b).hexdigest()
data=(P/"three.tgz").read_bytes()
assert len(data)==4490394 and H(data)=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
members={}
for name in [*known,exporter]:
 b=(P/name).read_bytes()
 assert not (P/name).is_symlink()
 blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
 if name in known:assert H(b)==known[name]
 else:assert blob=="0e39f51964593a4cc9e7a708b52c4a44cc02fc54"
 members[name]={"bytes":len(b),"sha256":H(b),"git_blob":blob}
assert json.loads((P/"package/package.json").read_bytes())["version"]=="0.188.0"
print(json.dumps({"classification":"one_verified_official_r188_archive","archive":{"bytes":len(data),"sha256":H(data)},"members":members},sort_keys=True,indent=2))
PY
# Run all three corrected owner scopes, preserving actual partial logs on
# any failure. No full previous native suite is repeated in this scoped lane.
capture(){
 local label=$1 rc;shift
 if "$@" > "$E/$label.log" 2>&1;then rc=0;else rc=$?;fi
 printf '%s\n' "$rc" > "$E/$label.exit"
 if ((rc!=0));then tail -50 "$E/$label.log" >&2;fi
}
capture render-owner bash "$H/render/run-r67-cpu-dof-odd.sh" corrected "$E/render" "$H/render/verify-r67-cpu-dof-odd.py" "$OLD/render"
capture physics-owner bash "$H/physics/run-r67-checked-framing.sh" corrected "$E/physics" "$H/physics"
capture assets-owner bash "$H/assets/run-r67-authored-camera-exchange.sh" corrected "$E/assets" "$H/assets" "$REF"
if [[ $(cat "$E/render-owner.exit") != 0 || $(cat "$E/physics-owner.exit") != 0 || $(cat "$E/assets-owner.exit") != 0 ]]; then
    echo 'One or more corrected native owner guards stopped; preserve actual partial evidence.' >&2
    exit 1
fi
# Top guard verifies old extraction still immutable, replays all current
# guards, compares full old/new raw bytes and exact retained witnesses.
if python3 -B "$H/verify-r67-native-corrected-joined.py" --root "$E" --old "$OLD" --helpers "$H" > "$E/joined.json" 2> "$E/joined.stderr";then rc=0;else rc=$?;fi
printf '%s\n' "$rc" > "$E/joined.exit"
if ((rc!=0));then cat "$E/joined.stderr" >&2;exit "$rc";fi
