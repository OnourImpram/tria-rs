#!/usr/bin/env bash
set -euo pipefail
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
BT=4714661f803ed381b5c853979b78e7e261266b55
V2T=3a73d85c56456da3448b5bfe21cf64f84768060c
V3T=e44046501c27e4da7be5991bef5fa8d73c969eb9
P="$(realpath "$1")"; L="$(realpath -m "$2")"; O="$(realpath -m "$3")"
test ! -e "$O" && test ! -e "$L"
mkdir -p "$O"
finish() {
  local rc=$?
  trap - EXIT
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
cd "$GITHUB_WORKSPACE"
test "$(git rev-parse "$B^{tree}")" = "$BT"
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$O/helper-manifest.log"
git rev-parse HEAD HEAD^{tree} > "$O/helper-source.txt"
git worktree add --detach "$L" "$B" > "$O/worktree.stdout" 2> "$O/worktree.stderr"
cd "$L"
git apply --check "$P/v2-corrected-full.patch"
git apply --index "$P/v2-corrected-full.patch"
git diff --cached --check
test "$(git write-tree)" = "$V2T"
git -c user.name='Tria V3 native recovery' -c user.email='tria-ci@users.noreply.github.com' commit -m 'R109 exact V2 corrected text source replay' > "$O/replayed-commit.log"
C="$(git rev-parse HEAD)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/replayed-source.txt"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$V2T"
sha256sum --strict -c "$P/v2-corrected-source.sha256" > "$O/replayed-byte-check.txt"
mkdir "$O/historical"
for f in "$P"/v1-*.stdout "$P"/v1-*.stderr "$P"/v1-*.exit "$P"/v2-*.txt "$P"/v2-*.sha256 "$P"/v2-*.stdout "$P"/v2-*.stderr "$P"/v2-*.exit "$P"/v2-*.json; do cp "$f" "$O/historical/"; done
git apply --check "$P/v3-clippy-equivalent.patch"
git apply --index "$P/v3-clippy-equivalent.patch"
git diff --cached --check
test "$(git write-tree)" = "$V3T"
git -c user.name='Tria V3 native recovery' -c user.email='tria-ci@users.noreply.github.com' commit -m 'R109 three equivalent Clippy corrections' > "$O/corrected-commit.log"
F="$(git rev-parse HEAD)"
test "$(git rev-parse HEAD^)" = "$C"
test "$(git rev-parse HEAD^{tree})" = "$V3T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/corrected-source.txt"
git diff --binary "$C" "$F" > "$O/clippy-only.patch"
git diff --binary "$B" "$F" > "$O/corrected-full.patch"
git diff --name-only "$B" "$F" > "$O/corrected-paths.txt"
mapfile -t paths < "$O/corrected-paths.txt"
git archive --format=tar "$F" -- "${paths[@]}" > "$O/corrected-source.tar"
for file in "${paths[@]}"; do sha256sum "$file"; done > "$O/corrected-source.sha256"
python3 -B "$P/verify-text-native-v3.py" --phase source --repo "$L" --out "$O" --replayed "$C" --corrected "$F" | tee "$O/source-receipt.json"
export CARGO_TERM_COLOR=never CARGO_TARGET_DIR="$RUNNER_TEMP/text-native-target" RUSTUP_TOOLCHAIN=stable
run() {
  local name="$1"; shift
  local rc=0
  printf '%s\n' "$@" > "$O/$name.command"
  "$@" > "$O/$name.stdout" 2> "$O/$name.stderr" || rc=$?
  printf '%s\n' "$rc" > "$O/$name.exit"
  cat "$O/$name.stdout" "$O/$name.stderr"
  return "$rc"
}
run rust-components rustup component add rustfmt clippy
{ rustup show active-toolchain; rustc -Vv; cargo -V; rustfmt -V; cargo clippy -V; python3 --version; } > "$O/toolchain.txt"
run fmt-check-text cargo fmt --manifest-path Cargo.toml --package tria-text -- --check
run fmt-check-wasm cargo fmt --manifest-path crates/tria-wasm/Cargo.toml --package tria-wasm -- --check
# Only the five Web-profile native tests whose implementation was touched,
# and the one affected atomic registry test. Historical legacy and camera
# tests are retained from V1/V2, not duplicated or relabelled.
run test-text-web cargo test --locked -p tria-text --lib web::tests:: -- --nocapture --test-threads=1
run test-wasm-native cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --lib geometry::r109_text_tests::r109_text_rejection_is_atomic_across_registry_and_mesh_store -- --exact --nocapture --test-threads=1
lint_text=0; lint_wasm=0
run clippy-text cargo clippy --locked -p tria-text --all-targets -- -D warnings || lint_text=$?
run clippy-wasm-native cargo clippy --locked --manifest-path crates/tria-wasm/Cargo.toml --lib --tests -- -D warnings || lint_wasm=$?
if (( lint_text != 0 || lint_wasm != 0 )); then exit 1; fi
test -z "$(git status --porcelain)"
python3 -B "$P/verify-text-native-v3.py" --phase actual --repo "$L" --out "$O" --replayed "$C" --corrected "$F" | tee "$O/receipt.json"
