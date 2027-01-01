#!/usr/bin/env bash
set -euo pipefail
# Exact B -> isolated unformatted candidate -> native-only formatting commit.
# Never push or build a Web binding/package in this lane.
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
BT=4714661f803ed381b5c853979b78e7e261266b55
T=897c5d67fd446f0efd9196147e2cbeb83e540617
P="$(realpath "$1")"
L="$(realpath -m "$2")"
O="$(realpath -m "$3")"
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
    rc=1
    printf '%s\n' "$rc" > "$O/gate.exit"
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
for patch in text.patch text-safety.patch text-new-v4.patch; do
  git apply --check "$P/$patch"
  git apply --index "$P/$patch"
done
git diff --cached --check
test "$(git write-tree)" = "$T"
git -c user.name='Tria isolated text format' -c user.email='tria-ci@users.noreply.github.com' commit -m 'R109 isolated text source v4 and frozen OLD fixtures' > "$O/unformatted-commit.log"
C="$(git rev-parse HEAD)"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/unformatted-source.txt"
git diff --name-only "$B" "$C" > "$O/unformatted-paths.txt"
git diff --binary "$B" "$C" > "$O/unformatted-full.patch"
export CARGO_TERM_COLOR=never
export CARGO_TARGET_DIR="$RUNNER_TEMP/text-native-target"
export RUSTUP_TOOLCHAIN=stable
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
{
  rustup show active-toolchain
  rustc -Vv
  cargo -V
  rustfmt -V
  cargo clippy -V
  python3 --version
} > "$O/toolchain.txt"
# Format only the two packages. A changed unrelated path fails the gate.
run fmt-text cargo fmt --manifest-path Cargo.toml --package tria-text
run fmt-wasm cargo fmt --manifest-path crates/tria-wasm/Cargo.toml --package tria-wasm
git diff --name-status > "$O/format-path-status.txt"
git diff --binary > "$O/format-only.patch"
python3 -B "$P/verify-text-native.py" --phase format --repo "$L" --out "$O" --unformatted "$C" --base "$B" | tee "$O/format-receipt.json"
run fmt-check-text cargo fmt --manifest-path Cargo.toml --package tria-text -- --check
run fmt-check-wasm cargo fmt --manifest-path crates/tria-wasm/Cargo.toml --package tria-wasm -- --check
git diff --check
# Stage exactly the already validated formatting-only source change set.
git add --update
git diff --cached --check
test -n "$(git diff --cached --name-only)"
git -c user.name='Tria isolated text format' -c user.email='tria-ci@users.noreply.github.com' commit -m 'R109 isolated deterministic native text rustfmt' > "$O/formatted-commit.log"
F="$(git rev-parse HEAD)"
test "$(git rev-parse HEAD^)" = "$C"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/formatted-source.txt"
git diff --binary "$B" "$F" > "$O/formatted-full.patch"
git diff --binary "$C" "$F" > "$O/formatted-only.patch"
cmp "$O/format-only.patch" "$O/formatted-only.patch"
git diff --name-only "$B" "$F" > "$O/formatted-paths.txt"
mapfile -t paths < "$O/formatted-paths.txt"
git archive --format=tar "$F" -- "${paths[@]}" > "$O/formatted-source.tar"
for file in "${paths[@]}"; do sha256sum "$file"; done > "$O/formatted-source.sha256"
sha256sum --strict -c "$O/formatted-source.sha256"
# Preserve actual compiler/test stdout, stderr and exit separately. No stale WASM.
run test-text cargo test --locked -p tria-text --lib -- --nocapture --test-threads=1
run test-wasm-native cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --lib geometry::r109_text_tests::r109_text_rejection_is_atomic_across_registry_and_mesh_store -- --exact --nocapture --test-threads=1
# These are the two touched Rust packages, not a comprehensive release matrix.
run clippy-text cargo clippy --locked -p tria-text --all-targets -- -D warnings
run clippy-wasm-native cargo clippy --locked --manifest-path crates/tria-wasm/Cargo.toml --lib --tests -- -D warnings
test -z "$(git status --porcelain)"
python3 -B "$P/verify-text-native.py" --phase actual --repo "$L" --out "$O" --unformatted "$C" --base "$B" | tee "$O/receipt.json"
