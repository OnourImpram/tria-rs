#!/usr/bin/env bash
# R104 OLD native DDS BC2 lane. This runs only frozen additive tests on exact R103 B.
set -euo pipefail
export LC_ALL=C CARGO_TERM_COLOR=never RUST_BACKTRACE=0
[[ $# == 3 ]] || { echo "usage: $0 LANE EVIDENCE VERIFIED_R188_ROOT" >&2; exit 2; }
lane=$(realpath "$1")
mkdir -p "$2"
evidence=$(realpath "$2")
official=$(realpath "$3")
[[ "$evidence/" != "$lane/"* ]]
B=af32491d0322505f51a4ea17528c97a077cb59b8
B_TREE=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
LANE_TREE=bb327fbfb402e9c28377ad779ff1b5979bedee6e
# Preserve partial evidence too; actual original failure is not overwritten or hidden.
finish() {
  local rc=$?
  trap - EXIT
  (cd "$evidence" && find . -type f ! -name ROOT-SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > ROOT-SHA256SUMS)
  exit "$rc"
}
trap finish EXIT
[[ $(git -C "$lane" rev-parse "$B^{tree}") == "$B_TREE" ]]
[[ $(git -C "$lane" rev-parse 'HEAD^{tree}') == "$LANE_TREE" ]]
[[ $(git -C "$lane" show -s --format=%P HEAD) == "$B" ]]
[[ -z $(git -C "$lane" status --porcelain --untracked-files=no) ]]
diff -u <(printf 'A\tcrates/tria/tests/r104_dds_bc2.rs\nA\tscripts/r104-dds-bc2-official.mjs\nA\tscripts/verify-r104-dds-bc2.py\n') <(git -C "$lane" diff --name-status "$B" HEAD)
{
  printf 'base=%s\nbaseTree=%s\nlaneTree=%s\n' "$B" "$B_TREE" "$LANE_TREE"
  printf 'laneCommit='; git -C "$lane" rev-parse HEAD
  printf 'laneParents='; git -C "$lane" show -s --format=%P HEAD
  git -C "$lane" diff --name-status "$B" HEAD
  printf 'providerRun=%s\nproviderAttempt=%s\nproviderJob=%s\nproviderHostSha=%s\n' "${GITHUB_RUN_ID:-local}" "${GITHUB_RUN_ATTEMPT:-local}" "${GITHUB_JOB:-local}" "${GITHUB_SHA:-local}"
  rustc -Vv
  cargo --version
  node --version
  python3 --version
} > "$evidence/origin.txt"
(cd "$lane" && sha256sum -c --strict <(printf '%s  %s\n' \
  e2f949733155a5b9fa371eea7b4c93604860eafe63a58d03124738c6a3d8898e crates/tria/tests/r104_dds_bc2.rs \
  e6164a8eab36492fc6ce39fd4ede92ee0995112503c9df5ecdf126634569259a scripts/r104-dds-bc2-official.mjs \
  799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4 scripts/verify-r104-dds-bc2.py)) > "$evidence/frozen-check.txt"
mkdir -p "$evidence/frozen" "$evidence/reference/examples/jsm/loaders" "$evidence/reference/build"
cp "$lane/crates/tria/tests/r104_dds_bc2.rs" "$lane/scripts/r104-dds-bc2-official.mjs" "$lane/scripts/verify-r104-dds-bc2.py" "$evidence/frozen/"
for f in examples/jsm/loaders/DDSLoader.js build/three.module.js build/three.core.js package.json; do
  [[ -f "$official/$f" && ! -L "$official/$f" ]]
  cp "$official/$f" "$evidence/reference/$f"
done
(cd "$evidence/reference" && sha256sum -c --strict <(printf '%s  %s\n' \
  c0ebc0ccd6ab51852958f2fcd5b04d99c550b016c750b87c94e96e50460f9301 examples/jsm/loaders/DDSLoader.js \
  39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d build/three.module.js \
  d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7 build/three.core.js \
  6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196 package.json)) > "$evidence/reference-check.txt"
python3 "$lane/scripts/verify-r104-dds-bc2.py" --repo "$lane" --phase fixtures > "$evidence/fixtures.json"
cd "$lane"
# Two distinct planned profiles, never rerun either to fabricate evidence. Preserve raw even if a guard fails.
for profile in debug release; do
  args=(cargo test --locked -p tria --all-features --test r104_dds_bc2)
  if [[ "$profile" == release ]]; then args+=(--release); fi
  args+=(-- --nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$evidence/$profile.command"; printf '\n' >> "$evidence/$profile.command"
  if "${args[@]}" > "$evidence/$profile.stdout" 2> "$evidence/$profile.stderr"; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" > "$evidence/$profile.exit"
done
if node "$lane/scripts/r104-dds-bc2-official.mjs" "$evidence/reference" > "$evidence/official.stdout" 2> "$evidence/official.stderr"; then rc=0; else rc=$?; fi
printf '%s\n' "$rc" > "$evidence/official.exit"
fail=0
for profile in debug release; do
  python3 "$lane/scripts/verify-r104-dds-bc2.py" --repo "$lane" --phase old --stdout "$evidence/$profile.stdout" --stderr "$evidence/$profile.stderr" --exit "$(cat "$evidence/$profile.exit")" > "$evidence/$profile.receipt.json" 2> "$evidence/$profile.guard.stderr" || fail=1
done
[[ $(cat "$evidence/official.exit") == 0 && ! -s "$evidence/official.stderr" ]] || fail=1
python3 "$lane/scripts/verify-r104-dds-bc2.py" --repo "$lane" --phase official --stdout "$evidence/official.stdout" > "$evidence/official.receipt.json" 2> "$evidence/official.guard.stderr" || fail=1
[[ "$fail" == 0 ]]
python3 - "$evidence" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1]); inputs=[json.loads((p/f"{x}.receipt.json").read_text()) for x in ("debug","release")]
markers=[[line[line.index("R104_BC2_"):] for line in (p/f"{x}.stdout").read_text().splitlines() if "R104_BC2_" in line] for x in ("debug","release")]
assert markers[0]==markers[1] and len(markers[0])==51
literal=hashlib.sha256("\n".join(markers[0]).encode()).hexdigest()
assert all(r["markers"]==51 and r["literalMarkerSha256"]==literal and r["passed"]==1 and len(r["failed"])==3 and r["valid"]==7 and r["healthy"]==11 and r["negative"]==24 and r["negativePriorityChanged"]==12 for r in inputs)
ref=json.loads((p/"official.receipt.json").read_text())
assert ref["cases"]==7 and ref["reference"]==188 and ref["compressedOnly"] is True
join={"phase":"old","debugReleaseLiteralEqual":True,"markerRows":51,"literalMarkerSha256":literal,"debugReleaseActualExit":[101,101],"valid":7,"healthy":11,"typedNegative":24,"expectedSpecificityChanges":12,"officialCompressedCases":7,"physicalGpuClaim":False}
(p/"joined.receipt.json").write_text(json.dumps(join,sort_keys=True)+"\n")
print(json.dumps(join,sort_keys=True))
PY
[[ -z $(git -C "$lane" status --porcelain --untracked-files=no) ]]
