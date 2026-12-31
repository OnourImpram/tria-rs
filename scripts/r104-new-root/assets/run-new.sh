#!/usr/bin/env bash
# R104 NEW native DDS BC2 proof. The actual OLD V2 native/r188 original
# is already independently admitted; this replay is only corrected runtime.
set -euo pipefail
export LC_ALL=C CARGO_TERM_COLOR=never RUST_BACKTRACE=0
[[ $# == 2 ]] || { echo "usage: $0 LANE EVIDENCE" >&2; exit 2; }
lane=$(realpath "$1")
mkdir -p "$2"
evidence=$(realpath "$2")
[[ "$evidence/" != "$lane/"* ]]
B=af32491d0322505f51a4ea17528c97a077cb59b8
B_TREE=c2e4fdb7c212944e47befcc3dabb931e480b8f4a
LANE_TREE=12dbe77b80bd76da603330a50dca99bc406f5c62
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
diff -u <(printf 'M\tcrates/tria-assets/src/image_decoders.rs\nM\tcrates/tria-assets/src/model.rs\nA\tcrates/tria/tests/r104_dds_bc2.rs\nA\tscripts/r104-dds-bc2-official.mjs\nA\tscripts/verify-r104-dds-bc2.py\n') <(git -C "$lane" diff --name-status "$B" HEAD)
{
  printf 'base=%s\nbaseTree=%s\nlaneTree=%s\n' "$B" "$B_TREE" "$LANE_TREE"
  printf 'laneCommit='; git -C "$lane" rev-parse HEAD
  printf 'laneParents='; git -C "$lane" show -s --format=%P HEAD
  git -C "$lane" diff --name-status "$B" HEAD
  printf 'providerRun=%s\nproviderAttempt=%s\nproviderJob=%s\nproviderHostSha=%s\n' "${GITHUB_RUN_ID:-local}" "${GITHUB_RUN_ATTEMPT:-local}" "${GITHUB_JOB:-local}" "${GITHUB_SHA:-local}"
  printf 'admittedOldRun=53019534453\nadmittedOldJob=164169013921\nadmittedOldArtifact=18351438861\nadmittedOldArchiveSha256=1c7d00f65e60d5670ccdc45f22f603af430791fe4cd43faf49640292a05c0827\n'
  rustc -Vv
  cargo --version
  node --version
  python3 --version
} > "$evidence/origin.txt"
(cd "$lane" && sha256sum -c --strict <(printf '%s  %s\n' \
  e2f949733155a5b9fa371eea7b4c93604860eafe63a58d03124738c6a3d8898e crates/tria/tests/r104_dds_bc2.rs \
  e6164a8eab36492fc6ce39fd4ede92ee0995112503c9df5ecdf126634569259a scripts/r104-dds-bc2-official.mjs \
  799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4 scripts/verify-r104-dds-bc2.py \
  586750097b65d0698044b2ac281d833f20ba0b2790989066fc6567461067f5f4 crates/tria-assets/src/image_decoders.rs \
  4967cea29b8e8939b3602beb043c861e137522700563d980e69683da08c705b8 crates/tria-assets/src/model.rs)) > "$evidence/frozen-and-product-check.txt"
mkdir -p "$evidence/frozen" "$evidence/product"
cp "$lane/crates/tria/tests/r104_dds_bc2.rs" "$lane/scripts/r104-dds-bc2-official.mjs" "$lane/scripts/verify-r104-dds-bc2.py" "$evidence/frozen/"
cp "$lane/crates/tria-assets/src/image_decoders.rs" "$lane/crates/tria-assets/src/model.rs" "$evidence/product/"
python3 "$lane/scripts/verify-r104-dds-bc2.py" --repo "$lane" --phase fixtures > "$evidence/fixtures.json"
cd "$lane"
for profile in debug release; do
  args=(cargo test --locked -p tria --all-features --test r104_dds_bc2)
  if [[ "$profile" == release ]]; then args+=(--release); fi
  args+=(-- --nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$evidence/$profile.command"; printf '\n' >> "$evidence/$profile.command"
  if "${args[@]}" > "$evidence/$profile.stdout" 2> "$evidence/$profile.stderr"; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" > "$evidence/$profile.exit"
done
fail=0
for profile in debug release; do
  python3 "$lane/scripts/verify-r104-dds-bc2.py" --repo "$lane" --phase new --stdout "$evidence/$profile.stdout" --stderr "$evidence/$profile.stderr" --exit "$(cat "$evidence/$profile.exit")" > "$evidence/$profile.receipt.json" 2> "$evidence/$profile.guard.stderr" || fail=1
done
[[ "$fail" == 0 ]]
python3 -B - "$lane" "$evidence" <<'PY'
import hashlib,json,runpy,sys
from pathlib import Path
lane,p=map(Path,sys.argv[1:]); inputs=[json.loads((p/f"{x}.receipt.json").read_text()) for x in ("debug","release")]
markers=[[line[line.index("R104_BC2_"):] for line in (p/f"{x}.stdout").read_text().splitlines() if "R104_BC2_" in line] for x in ("debug","release")]
assert markers[0]==markers[1] and len(markers[0])==51
literal=hashlib.sha256("\n".join(markers[0]).encode()).hexdigest()
assert all(r["markers"]==51 and r["literalMarkerSha256"]==literal and r["passed"]==4 and not r["failed"] and r["valid"]==7 and r["healthy"]==11 and r["negative"]==24 and r["negativePriorityChanged"]==12 for r in inputs)
g=runpy.run_path(str(lane/"scripts/verify-r104-dds-bc2.py"),run_name="current_new_inverse_oracle")
v=g["valid_cases"](lane);_,held=g["prior"](lane,v)
_,changed=g["denials"](v["ascending-alpha-low-first"][2],held["bc1-four-color"][2])
old_error=g["eh"](g["OLD"])
projected=[]
for line in markers[0]:
    tag,_,body=line.partition(" ")
    values=dict(x.split("=",1) for x in body.split())
    if tag=="R104_BC2_DENIAL" and values["case"] in changed:
        before,_,_=line.rpartition(" error=")
        assert before.count(" old=false ")==1
        line=before.replace(" old=false "," old=true ",1)+" error="+old_error
    elif tag=="R104_BC2_VALID":
        assert values["old"]=="false"
        line=f"R104_BC2_VALID case={values['case']} old=true width={values['width']} height={values['height']} wire={values['wire']} error={old_error}"
    elif tag=="R104_BC2_MTL" and values["case"].startswith("target-"):
        assert values["old"]=="false"
        line=f"R104_BC2_MTL case={values['case']} old=true wire={values['wire']} error={old_error} resource_exact=true"
    elif tag in {"R104_BC2_VALID_DONE","R104_BC2_DENIAL_DONE","R104_BC2_MTL_DONE"}:
        counts={"R104_BC2_VALID_DONE":7,"R104_BC2_DENIAL_DONE":12,"R104_BC2_MTL_DONE":3}
        assert values["missing"]=="0"
        line=line.replace(" missing=0 ",f" missing={counts[tag]} ",1)
    projected.append(line)
old_projection="\n".join(projected).encode()
old_sha=hashlib.sha256(old_projection).hexdigest()
assert old_sha=="c0e761ddd813b34fde298d87c6895af7c5ce380fee8172535f552e564452f9ca"
# This is an inverse projection of actual NEW rows, not a fabricated OLD log.
(p/"new-to-old-projection.jsonl").write_bytes(old_projection)
join={"phase":"new","debugReleaseLiteralEqual":True,"markerRows":51,"literalMarkerSha256":literal,"debugReleaseActualExit":[0,0],"valid":7,"healthy":11,"typedNegative":24,"specificityChanges":12,"inverseOldProjectionSha256":old_sha,"priorActualOldArtifact":18351438861,"priorOfficialCompressedCases":7,"priorOfficialRawSha256":"acd51b6fc3bd59ef8f37879183ed907b4d394d9b4ec85c63c3128537e6b1e90f","officialNotRepeated":True,"physicalGpuClaim":False}
(p/"joined.receipt.json").write_text(json.dumps(join,sort_keys=True)+"\n")
print(json.dumps(join,sort_keys=True))
PY
[[ -z $(git -C "$lane" status --porcelain --untracked-files=no) ]]
