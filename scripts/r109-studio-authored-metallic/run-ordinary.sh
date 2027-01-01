#!/usr/bin/env bash
# Same-run native reference and trusted browser over the one existing Pages build.
set -euo pipefail
[[ $# = 4 ]]
R=$(realpath "$1"); P=$(realpath "$2"); B=$(realpath "$3"); E=$(realpath -m "$4")
S=$(cd "$(dirname "$0")" && pwd -P)
test "$S" = "$R/scripts/r109-studio-authored-metallic"
test ! -e "$E"; mkdir -p "$E"
manifest() {
  (cd "$E" || exit 1
   find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1
   test -s SHA256SUMS || exit 1
   sha256sum --strict -c SHA256SUMS >/dev/null)
}
finish() {
  local rc=$?; trap - EXIT
  printf '%s\n' "$rc" > "$E/gate.exit"
  if ! manifest; then rc=1; printf '%s\n' "$rc" > "$E/gate.exit"; fi
  exit "$rc"
}
trap finish EXIT
capture() {
  local tag=$1 result=0; shift
  printf '%q ' "$@" > "$E/$tag.command"; printf '\n' >> "$E/$tag.command"
  "$@" > "$E/$tag.stdout" 2> "$E/$tag.stderr" || result=$?
  printf '%s\n' "$result" > "$E/$tag.exit"
  cat "$E/$tag.stdout"; cat "$E/$tag.stderr" >&2
  return "$result"
}
cd "$R"
capture prepare python3 -B "$S/prepare-ordinary.py" "$R" "$P" "$B"
test ! -s "$E/prepare.stderr"
HTML=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["studio"]["sha256"])' "$E/prepare.stdout")
[[ "$HTML" =~ ^[0-9a-f]{64}$ ]]
capture fixture python3 -B "$S/fixture.py" "$E/fixture"
test ! -s "$E/fixture.stderr"
cmp "$E/fixture/static.glb" "$S/static.glb"
cmp "$E/fixture/animated.glb" "$S/animated.glb"
capture native env TRIA_R109_METALLIC_NATIVE_OUT="$E/native" cargo test --locked --manifest-path apps/studio/Cargo.toml --lib r109_authored_metallic_tests::r109_native_metallic_existing_history_reference -- --exact --nocapture --test-threads=1
test "$(grep -c 'R109_NATIVE_METALLIC_REFERENCE_PASS' "$E/native.stdout")" = 1
test "$(grep -c '^running 1 test' "$E/native.stdout")" = 1
test "$(grep -c '^test result: ok. 1 passed; 0 failed;' "$E/native.stdout")" = 1
node --check "$S/browser.cjs"
unset TRIA_R109_CHROMIUM
capture browser node "$S/browser.cjs" "$R" "$P" "$E/desired" "$HTML" desired
test ! -s "$E/browser.stderr"
capture verify python3 -B "$S/verify.py" --raw "$E/desired" --pages "$P" --fixture-dir "$S" --native "$E/native" --expect desired --runner-exit "$(cat "$E/browser.exit")"
test ! -s "$E/verify.stderr"
python3 -B - "$E" <<'PY'
import hashlib, json, sys
from pathlib import Path
e = Path(sys.argv[1])
load = lambda p: json.loads((e / p).read_bytes())
origin, browser, guard = (load(n) for n in ("prepare.stdout", "desired/receipt.json", "verify.stdout"))
expected = {"animated-denied", "shared-denied", "exact-committed-original", "temporary-not-authored", "temporary-reset", "wrong-id", "rounded-stale", "rounded-noop", "outside", "negative-tiny"}
assert origin["reusedCurrentPagesBuild"] is True and origin["runner"] == origin["compileOrigin"]
assert browser["studio"] == origin["studio"]
assert browser["targetPassed"] is guard["targetPassed"] is True and browser["mode"] == guard["mode"] == "desired"
assert len(browser["captures"]) == 14 and len(browser["healthy"]) == 10 and set(browser["healthy"]) == expected
assert guard["healthy"] == browser["healthy"] and (guard["rawFiles"], guard["nativeRows"]) == (43, 5)
assert guard["receipt"] == {"bytes": (e / "desired/receipt.json").stat().st_size, "sha256": hashlib.sha256((e / "desired/receipt.json").read_bytes()).hexdigest()}
assert {p.name for p in (e / "native").iterdir()} == {f"{name}.{ext}" for name in ("before", "temporary", "edited", "undone", "redone") for ext in ("rgba", "json", "glb")}
assert len(list((e / "desired").iterdir())) == 43
assert all((e / f"{tag}.exit").read_bytes() == b"0\n" for tag in ("prepare", "fixture", "native", "browser", "verify"))
PY
echo 'R109_PAGES_STUDIO_AUTHORED_METALLIC_HARD_PASS native=1 native_raw=15 captures=14 browser_raw=43 healthy=10 reused_pages_build=1'
