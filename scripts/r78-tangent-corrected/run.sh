#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
H="$ROOT/scripts/r78-tangent-corrected"
E="$(realpath -m "${1:?proof output directory}")"
TAR="$(realpath "${2:?exact official package tar}")"
OLD="$(realpath "${3:?immutable prior old actual downloaded members}")"
mkdir -p "$E"
trap 'code=$?; printf "%s\n" "$code" > "$E/wrapper.exit"; (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS); exit "$code"' EXIT
(cd "$H"; sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
python3 -B "$H/verify-source.py" --root "$ROOT" --out "$E/source-before.json"
python3 -B "$H/verify-old.py" --root "$OLD" --helper "$H" --out "$E/old-actual-replay.json"
{ rustc -Vv; cargo -Vv; uname -a; node --version; python3 --version; } > "$E/toolchain.log"
python3 -B "$H/tangent-oracle.py" --out "$E/oracle.actual.json"
cmp "$E/oracle.actual.json" "$H/oracle.expected.json"
python3 -B "$H/verify-r78-tangent.py" --oracle "$H/oracle.expected.json" --self-test > "$E/parser-pure.log"
printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$TAR" | sha256sum -c - > "$E/official-tar-pin.log"
# Load only known, exact static r188 source modules from the already provided tar.
python3 -B - "$TAR" "$E/official-package" <<'PY'
import hashlib,json,sys,tarfile
from pathlib import Path
root=Path(sys.argv[2])
pins={"package/build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d","package/build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"}
with tarfile.open(sys.argv[1],"r:gz") as tar:
    for p in [*pins,"package/package.json"]:
        m=tar.getmember(p);assert m.isfile();raw=tar.extractfile(m).read()
        if p in pins:assert hashlib.sha256(raw).hexdigest()==pins[p]
        else:assert json.loads(raw)["version"]=="0.188.0" and json.loads(raw)["type"]=="module"
        dest=root/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
PY
node "$H/official-r188-tangent.mjs" "$E/official-package/package/build/three.module.js" "$H/oracle.expected.json" "$E/official.actual.json" > "$E/official.log"
# Do not inflate the proof archive with third-party source; exact tar and module
# SHA pins already identify it and the official raw result remains complete.
rm -r "$E/official-package"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$RUNNER_TEMP/r78-tangent-corrected-target}" CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never RUST_BACKTRACE=0
run() {
    local name="$1";shift;local code=0
    printf '%q ' "$@" > "$name.cmd";printf '\n' >> "$name.cmd"
    "$@" > "$name.log" 2>&1 || code=$?
    printf '%s\n' "$code" > "$name.exit"
}
for profile in debug release; do
    D="$E/$profile";mkdir -p "$D";flags=()
    [[ "$profile" != release ]] || flags=(--release)
    common=(--locked --offline --all-features "${flags[@]}")
    run "$D/prior" cargo test "${common[@]}" -p tria-geometry --test r78_uv_chart_tangents -- r78_prior_ --nocapture --test-threads=1
    run "$D/desired" cargo test "${common[@]}" -p tria-geometry --test r78_uv_chart_tangents -- r78_desired_ --nocapture --test-threads=1
    run "$D/torus" cargo test "${common[@]}" -p tria-geometry --lib tangent::tests::tangents_are_unit_and_orthogonal_to_normals -- --exact --nocapture --test-threads=1
    run "$D/facade" cargo test "${common[@]}" -p tria --test v04_integration advanced_primitives_and_tbn_orthogonality -- --exact --nocapture --test-threads=1
done
code=0
python3 -B "$H/verify-r78-tangent.py" --oracle "$H/oracle.expected.json" --root "$E" --mode corrected --old-receipt "$OLD/joined.json" --out "$E/joined.json" > "$E/guard.log" 2>&1 || code=$?
printf '%s\n' "$code" > "$E/guard.exit"
cat "$E/guard.log"
test "$code" = 0
python3 -B "$H/verify-source.py" --root "$ROOT" --out "$E/source-after.json"
cmp "$E/source-before.json" "$E/source-after.json"
