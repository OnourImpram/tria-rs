#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); E=$(realpath -m "$2"); T=$(realpath "$3"); EXPECTED_TREE="$4"
B=827fcf19ead697b1dbd6f53f69fdf1b98658bb22
test "$EXPECTED_TREE" = 4d5bba04ca0714d64d36edae3e812ce7d34e3838
test ! -e "$E"; mkdir -p "$E"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = "$EXPECTED_TREE"
test "$(git cat-file -p HEAD | sed -n 's/^parent //p')" = "$B"
test -z "$(git status --porcelain)"
printf '%s\n' "$(git rev-parse HEAD)" "$EXPECTED_TREE" "$B" > "$E/source-origin.txt"
printf '%s\n' \
"83e197907617e48b9d32e3f6be26af46df76d41b8a10ccf49b0629adb010aede  crates/tria/tests/r106_tga_rgb555.rs" \
"53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037  crates/tria/tests/r106-tga-rgb555.tsv" \
"d3797684d4c0e5770def9f231deb6c2586fb0fc9586a05cb1480dedb8432fa74  scripts/r106-tga-rgb555-reference.mjs" \
"32399dea835f48e6d91091a4006798e1682b6073e5e576ad0432912a440fbc54  scripts/verify-r106-tga-rgb555.py" \
"98ca76f4fe9fb6189c77a0c922fe28c4c62d5f4c39068f3313be8014e63ba26d  crates/tria-assets/src/image_decoders.rs" > "$E/frozen-SHA256SUMS"
sha256sum -c "$E/frozen-SHA256SUMS"
for profile in debug release; do
  set +e
  if [[ "$profile" = debug ]]; then
    cargo test --locked -p tria --all-features --test r106_tga_rgb555 -- --test-threads=1 --nocapture >"$E/$profile.stdout" 2>"$E/$profile.stderr"
  else
    cargo test --locked -p tria --all-features --test r106_tga_rgb555 --release -- --test-threads=1 --nocapture >"$E/$profile.stdout" 2>"$E/$profile.stderr"
  fi
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$profile.exit"
  python3 scripts/verify-r106-tga-rgb555.py --repo "$L" --scope native --phase green --stdout "$E/$profile.stdout" --stderr "$E/$profile.stderr" --exit "$E/$profile.exit" > "$E/$profile.receipt.json"
done
# Reuse unchanged historical native gray-alpha test, including prior typed
# unselected truecolor16 descriptor8, raw/RLE, truncation and model controls.
for profile in debug release; do
  set +e
  if [[ "$profile" = debug ]]; then
    cargo test --locked -p tria --all-features --test r86_tga_gray_alpha -- --test-threads=1 --nocapture >"$E/r86-$profile.stdout" 2>"$E/r86-$profile.stderr"
  else
    cargo test --locked -p tria --all-features --test r86_tga_gray_alpha --release -- --test-threads=1 --nocapture >"$E/r86-$profile.stdout" 2>"$E/r86-$profile.stderr"
  fi
  rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/r86-$profile.exit"
  python3 scripts/verify-r86-tga-gray-alpha.py native --phase corrected --stdout "$E/r86-$profile.stdout" --stderr "$E/r86-$profile.stderr" --exit "$E/r86-$profile.exit" --out "$E/r86-$profile.receipt.json"
done
python3 - "$E" <<'PY'
from pathlib import Path
import json,sys
p=Path(sys.argv[1])
a,b=(json.loads((p/(k+".receipt.json")).read_text()) for k in ("debug","release"))
for k in ("rows","modelRowsRaw","terminalRows","nativeRows","modelRows","oldValues"):
    assert a[k]==b[k],k
assert a["oldValues"]==0 and a["nativeRows"]==47 and a["modelRows"]==5
old_a,old_b=(json.loads((p/("r86-"+k+".receipt.json")).read_text()) for k in ("debug","release"))
assert old_a["rows"]==old_b["rows"] and old_a["oldMissing"]==old_b["oldMissing"]==0
assert old_a["namedResult"]["passed"]==old_b["namedResult"]["passed"]==5
(p/"profiles-exact.json").write_text(json.dumps({"status":"PASS","rows":47,"modelRows":5,"typedOld":0,"literalEqual":True,"debug":a["markerSha256"],"release":b["markerSha256"]},sort_keys=True)+"\n")
PY
set +e
node scripts/r106-tga-rgb555-reference.mjs "$T" > "$E/official.stdout" 2>"$E/official.stderr"
rc=$?
set -e
printf '%s\n' "$rc" > "$E/official.exit"
python3 scripts/verify-r106-tga-rgb555.py --repo "$L" --scope official --phase green --stdout "$E/official.stdout" --stderr "$E/official.stderr" --exit "$E/official.exit" > "$E/official.receipt.json"
test -z "$(git status --porcelain)"
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS; sha256sum -c SHA256SUMS)

