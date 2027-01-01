#!/usr/bin/env bash
set -euo pipefail
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
BT=4714661f803ed381b5c853979b78e7e261266b55
V3T=e44046501c27e4da7be5991bef5fa8d73c969eb9
PRET=0434b82d2df045c26d86ae5b9dca392e40a10c0b
P=$(realpath "$1"); L=$(realpath -m "$2"); O=$(realpath -m "$3")
test ! -e "$O" && test ! -e "$L"
mkdir -p "$O"
finish() {
  local rc=$?; trap - EXIT
  if [[ -e "$L/.git" ]]; then
    git -C "$L" status --porcelain --untracked-files=all > "$O/final-status.txt" || rc=1
    git -C "$L" diff --binary > "$O/final-dirty.patch" || rc=1
    git -C "$L" diff --cached --binary > "$O/final-index.patch" || rc=1
  fi
  printf '%s\n' "$rc" > "$O/gate.exit"
  if ! (cd "$O" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS && test -s SHA256SUMS && sha256sum --strict -c SHA256SUMS >/dev/null); then
    rc=1; printf '%s\n' "$rc" > "$O/gate.exit"
  fi
  exit "$rc"
}
trap finish EXIT
run() {
  local name="$1"; shift; local rc=0
  printf '%s\n' "$@" > "$O/$name.command"
  "$@" > "$O/$name.stdout" 2> "$O/$name.stderr" || rc=$?
  printf '%s\n' "$rc" > "$O/$name.exit"
  cat "$O/$name.stdout" "$O/$name.stderr"
  return "$rc"
}
commit() { git -c user.name='Tria native precision' -c user.email='tria-ci@users.noreply.github.com' commit "$@"; }
cd "$GITHUB_WORKSPACE"
test "$(git rev-parse "$B^{tree}")" = "$BT"
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$O/helper-manifest.log"
git rev-parse HEAD HEAD^{tree} > "$O/helper-source.txt"
git worktree add --detach "$L" "$B" > "$O/worktree.stdout" 2> "$O/worktree.stderr"
cd "$L"
git apply --check "$P/v3-direct.patch"
git apply --index "$P/v3-direct.patch"
test "$(git write-tree)" = "$V3T"
git diff --cached --check
commit -m 'R109 exact actual native V3 source replay' > "$O/replayed-commit.log"
C=$(git rev-parse HEAD)
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/replayed-source.txt"
test "$(git rev-parse HEAD^)" = "$B"
sha256sum --strict -c "$P/v3-source.sha256" > "$O/replayed-byte-check.txt"
mkdir "$O/historical"
cp "$P"/historical-* "$P/local-diagnostic-receipt.json" "$O/historical/"
git apply --check "$P/precision-v2.patch"
git apply --index "$P/precision-v2.patch"
test "$(git write-tree)" = "$PRET"
git diff --cached --check
commit -m 'R109 world-space design-unit precision correction' > "$O/unformatted-commit.log"
U=$(git rev-parse HEAD)
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/unformatted-source.txt"
git diff --name-only "$C" "$U" > "$O/precision-paths.txt"
export CARGO_TERM_COLOR=never CARGO_TARGET_DIR="$RUNNER_TEMP/text-native-target" RUSTUP_TOOLCHAIN=stable
run rust-components rustup component add rustfmt clippy
{ rustup show active-toolchain; rustc -Vv; cargo -V; rustfmt -V; cargo clippy -V; python3 --version; } > "$O/toolchain.txt"
run format-rust rustfmt --edition 2024 crates/tria-text/src/web.rs crates/tria-text/src/web_tests.rs crates/tria-wasm/src/geometry/r109_text_tests.rs
git diff --name-only > "$O/format-paths.txt"
git diff --binary > "$O/format-only.patch"
python3 -B "$P/verify-text-precision.py" --phase format --repo "$L" --out "$O" --replayed "$C" --unformatted "$U"
git add -- crates/tria-text/src/web.rs crates/tria-text/src/web_tests.rs crates/tria-wasm/src/geometry/r109_text_tests.rs
git diff --cached --check
if ! git diff --cached --quiet; then commit -m 'R109 format changed precision Rust files only' > "$O/formatted-commit.log"; else printf 'No formatting changes\n' > "$O/formatted-commit.log"; fi
F=$(git rev-parse HEAD)
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/formatted-source.txt"
test -z "$(git status --porcelain)"
git diff --binary "$B" "$F" > "$O/precision-full.patch"
git diff --binary "$C" "$F" > "$O/precision-incremental.patch"
git diff --name-only "$B" "$F" > "$O/precision-full-paths.txt"
mapfile -t paths < "$O/precision-full-paths.txt"
git archive --format=tar "$F" -- "${paths[@]}" > "$O/precision-source.tar"
for file in "${paths[@]}"; do sha256sum "$file"; done > "$O/precision-source.sha256"
python3 -B "$P/verify-text-precision.py" --phase source --repo "$L" --out "$O" --replayed "$C" --unformatted "$U" --formatted "$F" | tee "$O/source-receipt.json"
run fmt-check-text cargo fmt --manifest-path Cargo.toml --package tria-text -- --check
run fmt-check-wasm cargo fmt --manifest-path crates/tria-wasm/Cargo.toml --package tria-wasm -- --check
run test-text-web cargo test --locked -p tria-text --lib web::tests:: -- --nocapture --test-threads=1
run test-wasm-native cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --lib geometry::r109_text_tests:: -- --nocapture --test-threads=1
lint_text=0; lint_wasm=0
run clippy-text cargo clippy --locked -p tria-text --all-targets -- -D warnings || lint_text=$?
run clippy-wasm-native cargo clippy --locked --manifest-path crates/tria-wasm/Cargo.toml --lib --tests -- -D warnings || lint_wasm=$?
if (( lint_text != 0 || lint_wasm != 0 )); then exit 1; fi
test -z "$(git status --porcelain)"
python3 -B "$P/verify-text-precision.py" --phase actual --repo "$L" --out "$O" --replayed "$C" --unformatted "$U" --formatted "$F" | tee "$O/receipt.json"
