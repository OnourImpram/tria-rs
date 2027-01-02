#!/usr/bin/env bash
set -euo pipefail
B=216041ab156f258a369b1abb935aad893f6b170b
T=9374c01b7231f9e8f816e9260d2a9f1841492c88
P=$(realpath "$1"); L=$2; O=$(realpath -m "$3")
test ! -e "$L"; test ! -e "$O"; mkdir -p "$O/commands"
finish() {
 local rc=$?; trap - EXIT
 printf '%s\n' "$rc" > "$O/producer.exit"
 if ! (cd "$O" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; test -s SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
   rc=1; printf '%s\n' "$rc" > "$O/producer.exit"
 fi
 exit "$rc"
}
trap finish EXIT
capture() {
 local n=$1 rc=0; shift
 printf '%q ' "$@" > "$O/commands/$n.command"; printf '\n' >> "$O/commands/$n.command"
 "$@" > "$O/commands/$n.stdout" 2> "$O/commands/$n.stderr" || rc=$?
 printf '%s\n' "$rc" > "$O/commands/$n.exit"
 cat "$O/commands/$n.stdout"; cat "$O/commands/$n.stderr" >&2
 return "$rc"
}
test "$GITHUB_EVENT_NAME" = push; test "$GITHUB_REF" = refs/heads/hezarfen/r114-format-producer
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = 74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1
test -z "$(git status --porcelain)"
(git rev-parse HEAD HEAD^{tree} HEAD^; printf '%s\n' "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB") > "$O/host.txt"
(cd "$P"; sha256sum --strict -c SHA256SUMS) | tee "$O/helper-pins.txt"
git worktree add --detach "$L" "$B"
cd "$L"
git apply --check "$P/ordinary-preformat.patch"; git apply --index "$P/ordinary-preformat.patch"
git diff --cached --check; test "$(git write-tree)" = "$T"
git -c user.name='Tria ordinary producer' -c user.email='tria-ci@users.noreply.github.com' commit -m 'Exact R114 ordinary preformat'
test -z "$(git status --porcelain)"
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never
args=(--lane "$L" --out "$O" --pins "$P/ordinary-preformat-receipt.json")
capture preflight python3 -B "$P/verify-source.py" before "${args[@]}"
capture install-toolchain rustup toolchain install 1.101.0 --profile minimal --component rustfmt --component clippy --target wasm32-unknown-unknown
capture rust-version rustc -Vv
capture cargo-version cargo -V
test "$(rustc --version | cut -d' ' -f2)" = 1.101.0
test "$(cargo --version | cut -d' ' -f2)" = 1.101.0
capture rustfmt-version rustfmt --version
capture clippy-version cargo clippy --version
capture format-root cargo fmt --manifest-path Cargo.toml -p tria -p tria-assets -p tria-scene -p tria-render
capture format-gpu cargo fmt --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu
capture format-wasm cargo fmt --manifest-path crates/tria-wasm/Cargo.toml -p tria-wasm
capture verify-format python3 -B "$P/verify-source.py" format "${args[@]}"
capture format-root-check cargo fmt --manifest-path Cargo.toml -p tria -p tria-assets -p tria-scene -p tria-render -- --check
capture format-gpu-check cargo fmt --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu -- --check
capture format-wasm-check cargo fmt --manifest-path crates/tria-wasm/Cargo.toml -p tria-wasm -- --check
git add -u; git diff --cached --check
git -c user.name='Tria ordinary producer' -c user.email='tria-ci@users.noreply.github.com' commit --allow-empty -m 'Actual canonical R114 rustfmt'
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/formatted-source.txt"
git diff "$B" HEAD --binary --full-index > "$O/formatted-full.patch"
test -z "$(git status --porcelain)"
# Strict lint actual, no tests or extra browser/package build.
capture apt-update sudo apt-get update
capture apt-install sudo apt-get install -y libxkbcommon-dev libxkbcommon-x11-0 libwayland-dev libx11-dev
for scope in core gpu wasm studio; do
 case "$scope" in
 core) path=Cargo.toml ;;
 gpu) path=crates/tria-wgpu/Cargo.toml ;;
 wasm) path=crates/tria-wasm/Cargo.toml ;;
 studio) path=apps/studio/Cargo.toml ;;
 esac
 capture "$scope-native-lint" cargo clippy --locked --manifest-path "$path" --workspace --all-features --all-targets -- -D warnings
 capture "$scope-wasm-lint" cargo clippy --locked --manifest-path "$path" --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings
done
test -z "$(git status --porcelain)"
capture install-bindgen cargo +1.101.0 install wasm-bindgen-cli --version 0.2.105 --locked
capture bindgen-version wasm-bindgen --version
test "$(wasm-bindgen --version)" = 'wasm-bindgen 0.2.105'
capture dual-web python3 -B scripts/web_sources.py --build
capture binding-check python3 -B scripts/web_sources.py
capture verify-output python3 -B "$P/verify-source.py" after "${args[@]}"
git add -u; git diff --cached --check
git write-tree > "$O/generated-source-tree.txt"
git diff "$B" --cached --binary --full-index > "$O/final-direct-M-with-generated.patch"
# Root reconstructs and checks the final actual tree before independently
# auditing semantic-only formatter changes, explicitly updating only current
# fixture pins if needed, and regenerating BUNDLE.json/SHA256SUMS. No ordinary
# runtime or standalone Studio build in this helper.
