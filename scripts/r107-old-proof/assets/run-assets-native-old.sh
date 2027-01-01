#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); E=$(realpath -m "$2"); T=$(realpath "$3"); EXPECTED_TREE="$4"
B=0e579d037f6efdcce8376e1d4838f16261943333
test "$EXPECTED_TREE" = 8f4dad647dba73bcb257348d6363b797dc670d0a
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
  python3 -B scripts/verify-r107-escaped-data-uri.py --repo "$L" --scope native --phase old --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" > "$E/$profile.receipt.json"
done
python3 -B - "$E" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1]);a,b=(json.loads((p/(k+".receipt.json")).read_text()) for k in ("debug","release"))
for k in ("rows","terminalRows","markerRows","nativeRows","oldValues","markerSha256"):
    assert a[k]==b[k],k
assert a["oldValues"]==34 and a["nativeRows"]==55 and a["markerRows"]==57
(p/"profiles-exact.json").write_text(json.dumps({"status":"PASS","rows":55,"markers":57,"oldValues":34,"literalEqual":True,"debug":a["markerSha256"],"release":b["markerSha256"]},sort_keys=True)+"\n")
PY
set +e
node scripts/r107-escaped-data-uri-reference.mjs "$T" > "$E/official.stdout" 2> "$E/official.stderr"
rc=$?
set -e
printf '%s\n' "$rc" > "$E/official.exit"
python3 -B scripts/verify-r107-escaped-data-uri.py --repo "$L" --scope official --phase old --stdout "$E/official.stdout" --stderr "$E/official.stderr" --exit "$E/official.exit" > "$E/official.receipt.json"
python3 -B - "$E" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1]);a=json.loads((p/"official.receipt.json").read_text())
assert a["officialRows"]==18 and a["markerSha256"]=="ff1b9f11b51f7d719e2b802e9a4fc88e962a0d52fe67c5d4fd00a26955e65145"
PY
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum -c SHA256SUMS)
