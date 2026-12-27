#!/usr/bin/env bash
set -euo pipefail
out=$1
tar=$2
old=$3
here=scripts/r80-tube-transport-corrected
test ! -e "$out"
mkdir -p "$out"
out=$(realpath "$out")
tar=$(realpath "$tar")
old=$(realpath "$old")
status=0
finish(){
  rc=$?
  trap - EXIT
  printf '%s\n' "$rc" > "$out/wrapper.exit"
  (cd "$out"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS)
  exit "$rc"
}
trap finish EXIT
sha256sum -c "$here/helper-pins.sha256" > "$out/helper-pins.log"
test "$(stat -c %s "$tar")" = 4490394
printf '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  %s\n' "$tar" | sha256sum -c - > "$out/official-tar-pin.log"
python3 -B "$here/verify-source.py" --out "$out/source-before.json"
python3 -B "$here/verify-old.py" --old "$old" --out "$out/old.replay.json" > "$out/old-replay.log"
{ rustc --version --verbose; cargo --version; python3 --version; node --version; } > "$out/toolchain.log"
python3 -B "$here/tube-oracle.py" --out "$out/oracle.actual.json"
cmp "$here/oracle.expected.json" "$out/oracle.actual.json"
python3 -B "$here/parser-selftest.py" > "$out/parser-pure.log"
tmp=$(mktemp -d)
tar -xzf "$tar" -C "$tmp" package/build/three.module.js package/build/three.core.js package/package.json
{
 printf '39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d  %s\n' "$tmp/package/build/three.module.js"
 printf 'd1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7  %s\n' "$tmp/package/build/three.core.js"
 printf '6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196  %s\n' "$tmp/package/package.json"
} | sha256sum -c - > "$out/official-modules.log"
official_rc=0
node "$here/official-r188-tube.mjs" "$tmp/package/build/three.module.js" "$out/oracle.actual.json" "$out/official.actual.json" > "$out/official.log" 2>&1 || official_rc=$?
rm -rf "$tmp"
printf '%s\n' "$official_rc" > "$out/official.exit"
test "$official_rc" -eq 0
capture(){
  path=$1; want=$2; shift 2
  printf '%q ' "$@" > "$path.cmd"; printf '\n' >> "$path.cmd"
  rc=0
  "$@" > "$path.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$path.exit"
  if [[ "$rc" != "$want" ]]; then status=1; fi
}
for profile in debug release; do
  p="$out/$profile"
  mkdir -p "$p"
  flags=()
  if [[ "$profile" = release ]]; then flags+=(--release); fi
  capture "$p/prior" 0 cargo test --locked --offline -p tria-geometry "${flags[@]}" --test r80_sampled_tube_transport r80_prior_ -- --nocapture --test-threads=1
  capture "$p/desired" 0 cargo test --locked --offline -p tria-geometry "${flags[@]}" --test r80_sampled_tube_transport r80_desired_ -- --nocapture --test-threads=1
  capture "$p/facing" 0 cargo test --locked --offline -p tria-geometry "${flags[@]}" --test facing -- --nocapture --test-threads=1
  capture "$p/advanced" 0 cargo test --locked --offline -p tria-geometry "${flags[@]}" --lib advanced::tests:: -- --nocapture --test-threads=1
  capture "$p/facade" 0 cargo test --locked --offline -p tria --all-features "${flags[@]}" --test v04_integration -- --nocapture --test-threads=1
done
guard_rc=0
python3 -B "$here/verify-r80-tube.py" --root "$out" --oracle "$out/oracle.actual.json" --mode corrected --old "$old/joined.json" --out "$out/joined.json" > "$out/guard.log" 2>&1 || guard_rc=$?
printf '%s\n' "$guard_rc" > "$out/guard.exit"
python3 -B "$here/verify-source.py" --out "$out/source-after.json"
cmp "$out/source-before.json" "$out/source-after.json"
test "$status" -eq 0 && test "$guard_rc" -eq 0
