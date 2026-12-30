#!/usr/bin/env bash
# Actual corrected R100 geometry proof. The original old evidence is retained
# separately and independently joined to these complete raw outputs after CI.
set -euo pipefail
repo="$(git rev-parse --show-toplevel)"
cd "$repo"
guard="$repo/scripts/r100/verify-r100-frustum-subtree.py"
proof="$(realpath -m "${1:-dist/r100-frustum-corrected}")"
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
 "crates/tria-geometry/src/bvh.rs":"9d402f68ac45826be86542a18de89c36cae2b07c4c54775a0205759b03092aea",
 "crates/tria-geometry/src/frustum.rs":"5a3d1fb17f1013962e09c14f0c3c2c8dfdb1c07bea691b7a0d1ea3891a24f732",
 "crates/tria-geometry/src/bvh/r100_frustum_subtree_tests.rs":"9b4bebffd313ed6205ceca1274f75e1c04917de4c5b5daad7704e62df3ea88f3",
 "docs/FRUSTUM_SELECTION.md":"15e9eedfcaf212f3e725f7f1044a2ca1995f95e33b4f165e48980784de298e49",
 str(guard.relative_to(Path.cwd())):"b185c21dee017f37254c46fd42cec2e220b78fdfdd732a856281bb2567cf9957",
}
for p,h in files.items():
 raw=Path(p).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=h:raise ValueError("corrected frozen source drift: "+p)
def git(*a):return subprocess.check_output(["git",*a],text=True).strip()
r={"source":{"commit":git("rev-parse","HEAD"),"tree":git("rev-parse","HEAD^{tree}")},
 "baseline":{"commit":"cbb08792f5fd235deb08765d616d39da9b6d7da5","tree":"17cec5b0d434d328a4d15879d3483603a9ee7715"},
 "files":files,"mode":"corrected","correctedPatchSha256":"47ecff17d309987141f8c0cd9cb4ccb76bb33f8036fddfa3fa8c2c189c13462f",
 "originalOld":{"run":52833236224,"job":163547981677,"artifact":18273474712,"laneCommit":"f13052af6c1ffd83a2bf33d6ef392eb07269c966","laneTree":"a7dd991e00000a3986609ef295e6f88f1b4423bb","artifactSha256":"76d71a0987a705c40a63c8b177ad992372a5980ac492b7c47e984ebae2b8b15b"}}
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
  python3 -B "$guard" corrected "$p/stdout.log" "$p/stderr.log" "$p/exit.txt" "$p/raw" \
      >"$p/receipt.json" 2>"$p/guard.stderr" || grc=$?
  printf '%s\n' "$grc" >"$p/guard.exit"
  cat "$p/stdout.log" "$p/stderr.log" "$p/guard.stderr" "$p/receipt.json"
  if (( grc != 0 )); then failed=1; fi

  # Additional direct controls are separate from the frozen 11-test filter.
  rc=0
  cargo test --locked -p tria-geometry --lib "${flags[@]}" contained_subtree_tests -- --nocapture --test-threads=1 \
      >"$p/interval.stdout" 2>"$p/interval.stderr" || rc=$?
  printf '%s\n' "$rc" >"$p/interval.exit"
  cat "$p/interval.stdout" "$p/interval.stderr"
  if (( rc != 0 )); then failed=1; fi

  # Retain the unchanged R45 rational exact-feasibility and uncertainty suites.
  rc=0
  cargo test --locked -p tria-geometry "${flags[@]}" --test r45_frustum_triangle_selection --test r45_frustum_multiplane_uncertainty -- --nocapture --test-threads=1 \
      >"$p/r45.stdout" 2>"$p/r45.stderr" || rc=$?
  printf '%s\n' "$rc" >"$p/r45.exit"
  cat "$p/r45.stdout" "$p/r45.stderr"
  if (( rc != 0 )); then failed=1; fi

  grc=0
  python3 -B - "$p" <<'PY' >"$p/controls.json" 2>"$p/controls.stderr" || grc=$?
import hashlib,json,re,sys
from pathlib import Path
p=Path(sys.argv[1])
expected={
 "interval":([2],["contained_subtree_id_interval_matches_descendant_walk","contained_subtree_degenerate_hulls_keep_original_ordinals"]),
 "r45":([1,4],["exact_closed_region_rejects_aabb_corner_false_positive_and_keeps_crossings","seeded_dyadic_selection_matches_independent_rational_feasibility_and_original_ids","bvh_candidate_margin_must_cover_conservative_narrow_uncertainty","empty_and_non_triangle_topology_regions_are_empty","conservative_multi_plane_uncertainty_keeps_only_nonseparated_regions"]),
}
receipt={}
for name,(counts,titles) in expected.items():
 out,err,rc=[(p/(name+"."+ext)).read_bytes()for ext in ("stdout","stderr","exit")]
 text=out.decode()
 if rc!=b"0\n":raise ValueError(name+" actual exit")
 rows=re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored;",text)
 if sorted(rows)!=sorted([("ok",str(n),"0")for n in counts]):raise ValueError(name+" actual outcomes")
 if not all(len(re.findall(r"(?m)^test (?:[^\r\n]*::)?"+re.escape(t)+r" \.\.\.",text))==1 for t in titles):raise ValueError(name+" actual test titles")
 receipt[name]={"passed":sum(counts),"titles":titles,"logs":{ext:{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}for ext,raw in (("stdout",out),("stderr",err),("exit",rc))}}
print(json.dumps(receipt,indent=2,sort_keys=True))
PY
  printf '%s\n' "$grc" >"$p/controls.exit"
  cat "$p/controls.stderr" "$p/controls.json"
  if (( grc != 0 )); then failed=1; fi
done
test -z "$(git status --porcelain --untracked-files=no)"
(
 cd "$proof"
 find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS
)
exit "$failed"
