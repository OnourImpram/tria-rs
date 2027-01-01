#!/usr/bin/env bash
set -euo pipefail
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
BT=4714661f803ed381b5c853979b78e7e261266b55
V2T=50f7c45b69a7d11247a59dd89a304ad3d8ce3ed7
V3T=6e4bc10a7b9c69af136481641fcbf46be00b1d22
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
commit() { git -c user.name='Tria precision lint recovery' -c user.email='tria-ci@users.noreply.github.com' commit "$@"; }
cd "$GITHUB_WORKSPACE"
test "$(git rev-parse "$B^{tree}")" = "$BT"
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$O/helper-manifest.log"
git rev-parse HEAD HEAD^{tree} > "$O/helper-source.txt"
git worktree add --detach "$L" "$B" > "$O/worktree.stdout" 2> "$O/worktree.stderr"
cd "$L"
git apply --check "$P/precision-v2-full.patch"
git apply --index "$P/precision-v2-full.patch"
test "$(git write-tree)" = "$V2T"
git diff --cached --check
commit -m 'R109 exact actual formatted precision V2 source replay' > "$O/replayed-commit.log"
C=$(git rev-parse HEAD)
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/replayed-source.txt"
test "$(git rev-parse HEAD^)" = "$B"
sha256sum --strict -c "$P/precision-v2-source.sha256" > "$O/replayed-byte-check.txt"
mkdir "$O/historical"
cp "$P"/historical-* "$O/historical/"
git apply --check "$P/lint-only.patch"
git apply --index "$P/lint-only.patch"
test "$(git write-tree)" = "$V3T"
git diff --cached --check
commit -m 'R109 equivalent native test chunk iteration Clippy correction' > "$O/corrected-commit.log"
F=$(git rev-parse HEAD)
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/corrected-source.txt"
test -z "$(git status --porcelain)"
git diff --binary "$B" "$F" > "$O/corrected-full.patch"
git diff --binary "$C" "$F" > "$O/lint-only.patch"
git diff --name-only "$B" "$F" > "$O/corrected-paths.txt"
mapfile -t paths < "$O/corrected-paths.txt"
git archive --format=tar "$F" -- "${paths[@]}" > "$O/corrected-source.tar"
for file in "${paths[@]}"; do sha256sum "$file"; done > "$O/corrected-source.sha256"
python3 -B "$P/verify-text-precision-v3.py" --phase source --repo "$L" --out "$O" --replayed "$C" --corrected "$F" | tee "$O/source-receipt.json"
export CARGO_TERM_COLOR=never CARGO_TARGET_DIR="$RUNNER_TEMP/text-native-target" RUSTUP_TOOLCHAIN=stable
run rust-components rustup component add rustfmt clippy
{ rustup show active-toolchain; rustc -Vv; cargo -V; rustfmt -V; cargo clippy -V; python3 --version; } > "$O/toolchain.txt"
run fmt-check-text cargo fmt --manifest-path Cargo.toml --package tria-text -- --check
run test-text-web cargo test --locked -p tria-text --lib web::tests:: -- --nocapture --test-threads=1
run clippy-text cargo clippy --locked -p tria-text --all-targets -- -D warnings
test -z "$(git status --porcelain)"
python3 -B "$P/verify-text-precision-v3.py" --phase actual --repo "$L" --out "$O" --replayed "$C" --corrected "$F" | tee "$O/receipt.json"
