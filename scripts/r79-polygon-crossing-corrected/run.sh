#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
H="$ROOT/scripts/r79-polygon-crossing-corrected"
E="$(realpath -m "${1:?evidence directory}")"
TAR="$(realpath "${2:?exact pinned r188 package tar}")"
OLD="$(realpath "${3:?exact downloaded admitted V2 old artifact directory}")"
test ! -e "$E"
mkdir -p "$E"
trap 'code=$?; printf "%s\n" "$code" > "$E/wrapper.exit"; (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS); exit "$code"' EXIT
(cd "$H"; sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
python3 -B "$H/verify-source.py" --root "$ROOT" --out "$E/source-before.json"
python3 -B "$H/verify-old.py" --old "$OLD" --helper "$H" --out "$E" > "$E/old-replay.log"
{ rustc -Vv; cargo -Vv; uname -a; node --version; python3 --version; } > "$E/toolchain.log"
python3 -B "$H/polygon-oracle.py" --out "$E/oracle.actual.json"
cmp "$E/oracle.actual.json" "$H/oracle.expected.json"
python3 -B "$H/parser-selftest.py" > "$E/parser-pure.log"
printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$TAR" | sha256sum -c - > "$E/official-tar-pin.log"
python3 -B - "$TAR" "$E/official-package" <<'PY'
import hashlib,json,sys,tarfile
from pathlib import Path
root=Path(sys.argv[2]);pins={'package/build/three.module.js':'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d','package/build/three.core.js':'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'}
with tarfile.open(sys.argv[1],'r:gz') as tar:
    for p in [*pins,'package/package.json']:
        m=tar.getmember(p);assert m.isfile();raw=tar.extractfile(m).read()
        if p in pins:assert hashlib.sha256(raw).hexdigest()==pins[p]
        else:assert json.loads(raw)['version']=='0.188.0' and json.loads(raw)['type']=='module'
        out=root/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)
PY
node "$H/official-r188-polygon.mjs" "$E/official-package/package/build/three.module.js" "$H/oracle.expected.json" "$E/official.actual.json" > "$E/official.log"
cmp "$E/official.actual.json" "$H/official.expected.json"
rm -r "$E/official-package"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$RUNNER_TEMP/r79-polygon-crossing-corrected-target}" CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never RUST_BACKTRACE=0
run() {
    local name="$1";shift;local rc=0
    printf '%q ' "$@" > "$name.cmd";printf '\n' >> "$name.cmd"
    "$@" > "$name.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$name.exit"
}
for profile in debug release; do
    D="$E/$profile";mkdir -p "$D";flags=()
    [[ "$profile" != release ]] || flags=(--release)
    common=(--locked --offline --all-features "${flags[@]}")
    run "$D/prior" cargo test "${common[@]}" -p tria-geometry --test r79_polygon_crossings -- r79_prior_ --nocapture --test-threads=1
    run "$D/desired" cargo test "${common[@]}" -p tria-geometry --test r79_polygon_crossings -- r79_desired_ --nocapture --test-threads=1
    run "$D/polygon" cargo test "${common[@]}" -p tria-geometry --lib polygon::tests:: -- --nocapture --test-threads=1
    run "$D/extrude" cargo test "${common[@]}" -p tria-geometry --lib extrude::tests:: -- --nocapture --test-threads=1
done
rc=0
python3 -B "$H/verify-r79-polygon.py" --oracle "$H/oracle.expected.json" --root "$E" --mode corrected --old-receipt "$E/old-joined.replay.json" --out "$E/joined.json" > "$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/guard.exit"
cat "$E/guard.log"
test "$rc" = 0
python3 -B "$H/verify-source.py" --root "$ROOT" --out "$E/source-after.json"
cmp "$E/source-before.json" "$E/source-after.json"
