#!/usr/bin/env bash
# Test-only R105 native old admission. The root materializes the direct-B lane.
set -euo pipefail
lane=$(realpath "$1")
out=$(realpath -m "$2")
base=e962137a1b61ae4a4b923966d8e082dcef0f54ac
tree=c5dd3ad915a3a6f99c815de2328780ccde821aa4
test "$(git -C "$lane" rev-parse HEAD^)" = "$base"
test "$(git -C "$lane" rev-parse HEAD^{tree})" = "$tree"
test -z "$(git -C "$lane" status --porcelain --untracked-files=no)"
test ! -e "$out"
mkdir -p "$out"
cd "$lane"
cat > "$out/frozen-files.sha256" <<'EOF'
70918259bbf91686b6fae9076459009d84fa40d9d9e07e11d2c53793c9bf0f98  crates/tria-assets/fixtures/r105-morph-quantization.json
d42fa603f13662ebebbc135937925e47b7c51768e37609984d4fcd88768a6790  crates/tria-assets/tests/r105_morph_quantization.rs
8337dcc30bfbdef47a21ed064c2d700f7e5bc1f533e5da813ce389795b6dd2cc  scripts/verify-r105-morph-quantization.py
EOF
sha256sum -c "$out/frozen-files.sha256"
{
 git rev-parse HEAD HEAD^ HEAD^{tree} HEAD^^{tree}
 git diff-tree --no-commit-id --name-status -r HEAD
 rustc -Vv
 cargo -V
} > "$out/origin.txt"
python scripts/verify-r105-morph-quantization.py --repo "$lane" --phase fixtures > "$out/fixture-oracle.json"
for profile in debug release; do
 args=()
 if [[ "$profile" == release ]]; then args+=(--release); fi
 set +e
 cargo test --locked -p tria-assets --all-features "${args[@]}" --test r105_morph_quantization -- --nocapture --test-threads=1 > "$out/$profile.stdout" 2> "$out/$profile.stderr"
 code=$?
 set -e
 printf '%s\n' "$code" > "$out/$profile.exit"
 python scripts/verify-r105-morph-quantization.py --repo "$lane" --phase old --mode native --stdout "$out/$profile.stdout" --stderr "$out/$profile.stderr" --exit "$out/$profile.exit" --receipt "$out/$profile.receipt.json" --raw "$out/$profile.raw"
done
cmp "$out/debug.raw" "$out/release.raw"
sha256sum -c "$out/frozen-files.sha256"
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$out"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS;sha256sum -c SHA256SUMS)
