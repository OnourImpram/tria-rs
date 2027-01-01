#!/usr/bin/env bash
set -euo pipefail
HELPERS=$(realpath "$(dirname "$0")")
L=$(realpath "$1"); E=$(realpath -m "$2"); T=$(realpath "$3"); EXPECTED_TREE="$4"
B=0e579d037f6efdcce8376e1d4838f16261943333
test "$EXPECTED_TREE" = 3a0d7f43cd82d1ff27dae9e6774cb536ebfaacb7
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$EXPECTED_TREE"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = "$B"
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$EXPECTED_TREE" "$B" > "$E/source-origin.txt"
printf '%s\n' \
"f27814b7b932eb8f570778d934e59cbf5b5a24ac1e3348cf9ecd9c9b9e5177a9  crates/tria/tests/r107_escaped_data_uri.rs" \
"f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29  crates/tria/tests/r107-escaped-data-uri.tsv" \
"16241ef2e5c66fc9ce966a963ee8b5186d522c7dfeeef7d148c0aca09c91af05  scripts/r107-escaped-data-uri-reference.mjs" \
"7653d90f8ae7d5049a0a5dd205ba877e97716d1fa6d82cbe01adba0fa0ad0aee  scripts/verify-r107-escaped-data-uri.py" > "$E/frozen-SHA256SUMS"
sha256sum -c "$E/frozen-SHA256SUMS"
printf '%s  %s\n' 03a51d13f1a0235d1cb7890b39fe23887aa03c04acd6a5f045fc836cf9a59bbe crates/tria-assets/src/gltf/mod.rs > "$E/product-SHA256SUMS"
sha256sum -c "$E/product-SHA256SUMS"
printf '%s  %s\n' 571c3e400a52e1eab32dfef0ae7e69aa60367feb352a4a455bf7c6f8c96eac5a "$HELPERS/old-controls.json" a8ff60236a895c85d828481e7fd44fd9b0485460c5f16cf85ac8cf7c45e16ce3 "$HELPERS/verify-assets-old-new-join.py" | sha256sum -c -
for profile in debug release; do
  set +e
  if [[ "$profile" = debug ]]; then
    cargo test --locked -p tria --all-features --test r107_escaped_data_uri -- --test-threads=1 --nocapture >"$E/$profile.stdout" 2>"$E/$profile.stderr"
  else
    cargo test --locked -p tria --all-features --test r107_escaped_data_uri --release -- --test-threads=1 --nocapture >"$E/$profile.stdout" 2>"$E/$profile.stderr"
  fi
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$profile.exit"
  python3 -B scripts/verify-r107-escaped-data-uri.py --repo "$L" --scope native --phase green --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" > "$E/$profile.receipt.json"
done
python3 -B - "$E" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1]);a,b=(json.loads((p/(k+".receipt.json")).read_text()) for k in ("debug","release"))
for k in ("rows","terminalRows","markerRows","nativeRows","oldValues","markerSha256"):
    assert a[k]==b[k],k
assert a["oldValues"]==0 and a["nativeRows"]==55 and a["markerRows"]==57
(p/"profiles-exact.json").write_text(json.dumps({"status":"PASS","rows":55,"markers":57,"oldValues":0,"literalEqual":True,"debug":a["markerSha256"],"release":b["markerSha256"]},sort_keys=True)+"\n")
PY
set +e
node scripts/r107-escaped-data-uri-reference.mjs "$T" > "$E/official.stdout" 2> "$E/official.stderr"
rc=$?
set -e
printf '%s\n' "$rc" > "$E/official.exit"
python3 -B scripts/verify-r107-escaped-data-uri.py --repo "$L" --scope official --phase green --stdout "$E/official.stdout" --stderr "$E/official.stderr" --exit "$E/official.exit" > "$E/official.receipt.json"
python3 -B - "$E" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1]);a=json.loads((p/"official.receipt.json").read_text())
assert a["officialRows"]==18 and a["markerSha256"]=="ff1b9f11b51f7d719e2b802e9a4fc88e962a0d52fe67c5d4fd00a26955e65145"
PY
python3 -B "$HELPERS/verify-assets-old-new-join.py" --scope native --controls "$HELPERS/old-controls.json" --first "$E/debug.receipt.json" --second "$E/release.receipt.json" --official "$E/official.receipt.json" > "$E/old-new-joined.json"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum -c SHA256SUMS)
