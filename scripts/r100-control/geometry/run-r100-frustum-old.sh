#!/usr/bin/env bash
# Frozen geometry old-proof runner: expected 5 work-only failures / 6 positives.
# No product optimization and no hardened R99 transport overlay here.
set -euo pipefail
repo="$(git rev-parse --show-toplevel)"
cd "$repo"
guard="$repo/scripts/r100/verify-r100-frustum-subtree.py"
proof="$(realpath -m "${1:-dist/r100-frustum-old}")"
base=cbb08792f5fd235deb08765d616d39da9b6d7da5
base_tree=17cec5b0d434d328a4d15879d3483603a9ee7715
test "$(git rev-parse "$base^{tree}")" = "$base_tree"
git merge-base --is-ancestor "$base" HEAD
test -z "$(git status --porcelain --untracked-files=no)"
test ! -e "$proof" && test ! -L "$proof"
mkdir -p "$(dirname "$proof")"
mkdir "$proof"
python3 -B - "$proof/source.json" "$guard" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
out=Path(sys.argv[1]);guard=Path(sys.argv[2])
files={
 "crates/tria-geometry/src/bvh.rs":"78a9cd361f3fa3691bb36a2bbec3579f54b4c3d364303dbab34aa621d7781799",
 "crates/tria-geometry/src/frustum.rs":"2f6101ecf7e59647c82382160441b3d7dfca35b2bbd7566e9ab6e12af2266171",
 "crates/tria-geometry/src/bvh/r100_frustum_subtree_tests.rs":"9b4bebffd313ed6205ceca1274f75e1c04917de4c5b5daad7704e62df3ea88f3",
 str(guard.relative_to(Path.cwd())):"b185c21dee017f37254c46fd42cec2e220b78fdfdd732a856281bb2567cf9957",
}
for p,h in files.items():
 raw=Path(p).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=h:raise ValueError("old frozen source drift: "+p)
def git(*a):return subprocess.check_output(["git",*a],text=True).strip()
r={"source":{"commit":git("rev-parse","HEAD"),"tree":git("rev-parse","HEAD^{tree}")},
 "baseline":{"commit":"cbb08792f5fd235deb08765d616d39da9b6d7da5","tree":"17cec5b0d434d328a4d15879d3483603a9ee7715"},
 "files":files,"oldInstrumentationOnly":True,"frozenPatchSha256":"74602268c3dd95968de1de84fd634bca3c8598ab4e51f97fefa13e4bc11563d4"}
with out.open("x")as f:json.dump(r,f,indent=2,sort_keys=True);f.write("\n")
PY
rustc -Vv >"$proof/rustc.txt"
cargo -V >"$proof/cargo.txt"
failed=0
for profile in debug release; do
  p="$proof/$profile"
  mkdir -p "$p/raw"
  flags=()
  if [[ "$profile" == release ]]; then flags=(--release); fi
  rc=0
  TRIA_R100_FRUSTUM_EVIDENCE_DIR="$p/raw" \
    cargo test --locked -p tria-geometry --lib "${flags[@]}" r100_frustum -- --nocapture --test-threads=1 \
      >"$p/stdout.log" 2>"$p/stderr.log" || rc=$?
  printf '%s\n' "$rc" >"$p/exit.txt"
  grc=0
  python3 -B "$guard" old "$p/stdout.log" "$p/stderr.log" "$p/exit.txt" "$p/raw" \
      >"$p/receipt.json" 2>"$p/guard.stderr" || grc=$?
  printf '%s\n' "$grc" >"$p/guard.exit"
  # Exact original logs remain on disk, including failures; print actual bounded witness.
  cat "$p/stdout.log" "$p/stderr.log" "$p/guard.stderr" "$p/receipt.json"
  if (( grc != 0 )); then failed=1; fi
done
test -z "$(git status --porcelain --untracked-files=no)"
(
 cd "$proof"
 find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS
)
exit "$failed"
