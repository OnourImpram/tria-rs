#!/usr/bin/env bash
# Run only on complete final formatted source, with exact combined direct-B lane.
# Inputs: helper dir, lane dir, fresh evidence dir, clean consumer dir, exact tree, exact compiler closure SHA/count.
set -euo pipefail
P=$(realpath "$1"); L=$(realpath "$2"); O=$(realpath -m "$3"); Q=$(realpath -m "$4"); T=$5; S=$6; N=$7
[[ "$T" =~ ^[a-f0-9]{40}$ && "$S" =~ ^[a-f0-9]{64}$ && "$N" =~ ^[0-9]+$ ]]
test ! -e "$O"; test ! -e "$Q"; mkdir -p "$O/commands" "$O/canonical" "$Q"
finish() {
  local rc=$?; trap - EXIT
  printf '%s\n' "$rc" > "$O/producer.exit"
  if ! (cd "$O" || exit 1; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
    rc=1; printf '%s\n' "$rc" > "$O/producer.exit"
  fi
  exit "$rc"
}
trap finish EXIT
capture() {
  local name=$1 rc=0; shift
  printf '%q ' "$@" > "$O/commands/$name.command"; printf '\n' >> "$O/commands/$name.command"
  "$@" > "$O/commands/$name.stdout" 2> "$O/commands/$name.stderr" || rc=$?
  printf '%s\n' "$rc" > "$O/commands/$name.exit"
  cat "$O/commands/$name.stdout"; cat "$O/commands/$name.stderr" >&2
  return "$rc"
}
cd "$L"
export CARGO_TERM_COLOR=never RUSTUP_TOOLCHAIN=1.101.0
args=(--lane "$L" --out "$O" --consumer "$Q" --tree "$T" --input-sha "$S" --input-count "$N")
capture preflight python3 -B "$P/verify-canonical.py" before "${args[@]}"
capture toolchain rustc -Vv
capture cargo-version cargo -V
capture node-version node --version
capture npm-version npm --version
capture wasm-bindgen-version wasm-bindgen --version
test "$(wasm-bindgen --version)" = 'wasm-bindgen 0.2.105'
# Exactly one fresh dual module compilation invocation. Do not call --update.
capture dual-wasm python3 -B scripts/web_sources.py --build
# Source/outputs verified again by explicit package prepack contract. No compile.
capture fresh-binding python3 -B scripts/web_sources.py
cd "$L/packages/tria-web"
capture npm-ci npm ci --ignore-scripts --no-audit --no-fund
capture binding-check node check-wasm-binding.mjs
capture ts-emit npm run build
# One pack, skip prepack since binding check+TS emit already succeeded.
capture npm-pack npm pack --ignore-scripts --pack-destination "$O/canonical" --json
C="$O/canonical/tria-rs-web-1.0.0.tgz"; test -f "$C"
printf '{"name":"r109-combined-proof","private":true,"type":"module"}\n' > "$Q/package.json"
cd "$Q"
capture consumer-install npm install --offline --ignore-scripts --no-audit --no-fund --no-package-lock "$C"
cd "$L"
capture canonical-verify python3 -B "$P/verify-canonical.py" after "${args[@]}"
# Producer intentionally does NOT repeat targeted source/installed fixture tests.
# The enclosing workflow calls each scope's independently reviewed wrapper once.
