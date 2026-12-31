#!/usr/bin/env bash
set -euo pipefail
H="$(git rev-parse --show-toplevel)"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
W="${1:?worktree}"; E="${2:?evidence}"
test ! -e "$W"; test ! -e "$E"; mkdir -p "$E"
manifest(){ (cd "$E"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum --strict -c SHA256SUMS >/dev/null); }
trap 'rc=$?; trap - EXIT; manifest || rc=1; exit "$rc"' EXIT
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = 45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
test -z "$(git status --porcelain --untracked-files=no)"
git rev-parse HEAD HEAD^{tree} HEAD^ HEAD^^{tree} > "$E/host-source.txt"
echo "6ce4f9d22b21c0d5531ea4e770e55a02e4df68b37bc863b66125ef18bf4ed085  scripts/r103-format/integrated-rust.patch" | sha256sum --strict -c -
git worktree add --detach "$W" "$BASE"
git -C "$W" apply --check --index "$H/scripts/r103-format/integrated-rust.patch"
git -C "$W" apply --index "$H/scripts/r103-format/integrated-rust.patch"
git -C "$W" diff --cached --name-only > "$E/changed-rust.txt"
test "$(wc -l < "$E/changed-rust.txt")" = 13
grep -vE '^crates/tria-(assets|geometry|render|wasm|wgpu)/.*\.rs$' "$E/changed-rust.txt" && exit 1 || true
git -C "$W" -c user.name='Tria format witness' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R103 exact integrated Rust source before formatting"
git -C "$W" rev-parse HEAD HEAD^{tree} HEAD^ > "$E/source-origin.txt"
(cd "$W"; while IFS= read -r p; do mkdir -p "$E/before/$(dirname "$p")"; cp "$p" "$E/before/$p"; done < "$E/changed-rust.txt")
rustc -Vv > "$E/rustc.txt"; rustfmt -V > "$E/rustfmt.txt"; cargo -V > "$E/cargo.txt"
cd "$W"
for m in Cargo.toml crates/tria-wgpu/Cargo.toml crates/tria-wasm/Cargo.toml apps/studio/Cargo.toml apps/showcase-game/Cargo.toml; do
 name="${m//\//_}"
 cargo fmt --manifest-path "$m" --all > "$E/$name.format.log" 2>&1
done
for m in Cargo.toml crates/tria-wgpu/Cargo.toml crates/tria-wasm/Cargo.toml apps/studio/Cargo.toml apps/showcase-game/Cargo.toml; do
 name="${m//\//_}"
 cargo fmt --manifest-path "$m" --all -- --check > "$E/$name.check.log" 2>&1
done
git diff --name-only > "$E/formatted-paths.txt"
python3 -B - "$E" <<'PY'
from pathlib import Path
import sys
e=Path(sys.argv[1]);a=set((e/'changed-rust.txt').read_text().splitlines());b=set((e/'formatted-paths.txt').read_text().splitlines());assert b<=a,(a,b)
PY
git diff --check
git diff --binary > "$E/format-only.patch"
while IFS= read -r p; do mkdir -p "$E/after/$(dirname "$p")"; cp "$p" "$E/after/$p"; done < "$E/changed-rust.txt"
manifest
trap - EXIT
echo "R103_FORMAT_ONLY_SUCCESS exact Rust paths13, all five fmt/check; no compilation"
