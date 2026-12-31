#!/usr/bin/env bash
# Exact, additive R103 Radiance HDR OLD native lane. No product changes.
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: run-old.sh LANE_CHECKOUT NEW_EVIDENCE_DIR' >&2; exit 2; }
D="$(cd -- "$(dirname -- "$0")" && pwd -P)"
ROOT="$(cd -- "$1" && pwd -P)"
OUT="$(realpath -m -- "$2")"
[[ ! -e "$OUT" && "$OUT" != "$ROOT" && "$OUT" != "$ROOT/"* ]]
mkdir -p -- "$OUT"
manifest() {
    ( cd "$OUT"
      find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS
      [[ -s SHA256SUMS ]]
      sha256sum --strict -c SHA256SUMS >/dev/null
    )
}
finish() {
    local rc=$?
    trap - EXIT
    manifest || rc=1
    exit "$rc"
}
trap finish EXIT
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
BT=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
LT=2d606838259151366076c265c9abb321324a1838
PATCH_SHA=5cbe4d247e393793c1b8da4b0594036967d9b70e09e319d0eb8d68a1a07a0a7a
NATIVE=crates/tria-assets/tests/r103_hdr_legacy_rle.rs
WEB=packages/tria-web/test/r103-hdr-legacy-rle.test.mjs
GUARD=scripts/verify-r103-hdr-legacy-rle.py
HOST="$(git -C "$D" rev-parse --show-toplevel)"
cd "$ROOT"
# Source: exactly one parent, exact accepted old product and exactly the three
# additive test/guard paths. Neither this runner nor host workflow enters lane.
[[ "$(git rev-parse HEAD^)" == "$BASE" ]]
[[ "$(git rev-parse HEAD^^{tree})" == "$BT" ]]
[[ "$(git rev-parse HEAD^{tree})" == "$LT" ]]
[[ "$(git rev-list --parents -n1 HEAD | wc -w)" == 2 ]]
[[ -z "$(git status --porcelain --untracked-files=no)" ]]
[[ "$(git diff --name-status HEAD^ HEAD)" == "$(printf 'A\t%s\nA\t%s\nA\t%s' "$NATIVE" "$WEB" "$GUARD")" ]]
[[ "$(sha256sum "$D/r103-assets-old-only.patch" | cut -d' ' -f1)" == "$PATCH_SHA" ]]
[[ "$(sha256sum "$NATIVE" | cut -d' ' -f1)" == 489b0650a34163a1b8297b3699196f6fb41ea63947dd482901fa65fcb66d121e ]]
[[ "$(sha256sum "$WEB" | cut -d' ' -f1)" == 32b3962e5028a51ac103396d7b3fd165b1b849be1ff2059de7859c76fbf43b73 ]]
[[ "$(sha256sum "$GUARD" | cut -d' ' -f1)" == e0ac2e601b1e9fe6e6c99223b7017dee78384362d57136902a3815827b0672a2 ]]
[[ "$(sha256sum crates/tria-assets/src/image_decoders.rs | cut -d' ' -f1)" == 0e2279ebafa857e1eda18d8403f0547d682159d9eb7d8efde0eff56a009dc5b7 ]]
git apply --reverse --check --whitespace=error "$D/r103-assets-old-only.patch"
# Actual host identity, not a fabricated local-provider environment.
[[ "$(git -C "$HOST" rev-parse HEAD)" == "${GITHUB_SHA:?actual host commit}" ]]
[[ "$(git -C "$HOST" rev-parse HEAD^)" == "$BASE" ]]
[[ -z "$(git -C "$HOST" status --porcelain --untracked-files=no)" ]]
[[ "${GITHUB_RUN_ID:?actual provider run}" =~ ^[1-9][0-9]*$ ]]
[[ "${GITHUB_RUN_ATTEMPT:?actual provider attempt}" =~ ^[1-9][0-9]*$ ]]
[[ "${GITHUB_JOB:?actual provider job}" =~ ^[A-Za-z0-9_-]+$ ]]
rustc -Vv > "$OUT/rustc.txt"
cargo -V > "$OUT/cargo.txt"
python3 -B - "$ROOT" "$HOST" "$D" "$OUT" <<'PY'
import hashlib,json,os,subprocess,sys
from pathlib import Path
root,host,helper,out=map(Path,sys.argv[1:])
def git(r,*a):
    return subprocess.check_output(["git","-C",str(r),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
def text(r,*a):
    return git(r,*a).decode().strip()
def meta(b):
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
base="ac966eebf065259d76d2672d8a2316fd93d3de56"
base_tree="45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096"
lane_tree="2d606838259151366076c265c9abb321324a1838"
add=["crates/tria-assets/tests/r103_hdr_legacy_rle.rs",
     "packages/tria-web/test/r103-hdr-legacy-rle.test.mjs",
     "scripts/verify-r103-hdr-legacy-rle.py"]
product="crates/tria-assets/src/image_decoders.rs"
assert text(root,"rev-parse","HEAD^","HEAD^^{tree}","HEAD^{tree}").splitlines()==[base,base_tree,lane_tree]
paths=text(root,"diff","--name-status","HEAD^","HEAD").splitlines()
assert paths==["A\t"+n for n in add]
files={}
for n in add+[product]:
    b=(root/n).read_bytes()
    assert b==git(root,"show","HEAD:"+n)
    if n==product: assert b==git(root,"show",base+":"+n)
    files[n]=meta(b)
helpers={}
for n in ["run-old.sh","r103-assets-old-only.patch"]:
    p=helper/n
    relative=p.relative_to(host).as_posix()
    b=p.read_bytes()
    assert b==git(host,"show","HEAD:"+relative)
    helpers[relative]=meta(b)
result=dict(schema="tria-r103-hdr-native-old-origin-v1",
    host=dict(commit=text(host,"rev-parse","HEAD"),tree=text(host,"rev-parse","HEAD^{tree}"),
              parents=text(host,"rev-list","--parents","-n1","HEAD").split()[1:]),
    runner=dict(runId=int(os.environ["GITHUB_RUN_ID"]),attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),job=os.environ["GITHUB_JOB"]),
    product=dict(commit=base,tree=base_tree),
    lane=dict(commit=text(root,"rev-parse","HEAD"),tree=lane_tree,parents=[base],changedPaths=paths),
    literalFiles=files,helpers=helpers,rustc=meta((out/"rustc.txt").read_bytes()),cargo=meta((out/"cargo.txt").read_bytes()),
    noProductMutation=True)
(out/"source.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
PY
export CARGO_TERM_COLOR=never RUST_BACKTRACE=0
# Both profiles run independently before either observer is allowed to end
# the gate. Original stdout, stderr, real exit and command always retained.
for profile in debug release; do
    p="$OUT/$profile"
    mkdir -p "$p"
    cmd=(cargo test --locked -p tria-assets)
    if [[ "$profile" == release ]]; then cmd+=(--release); fi
    cmd+=(--test r103_hdr_legacy_rle -- --nocapture --test-threads=1)
    printf '%s\n' "${cmd[*]}" > "$p/command.txt"
    rc=0
    "${cmd[@]}" > "$p/stdout.txt" 2> "$p/stderr.txt" || rc=$?
    printf '%s\n' "$rc" > "$p/exit.txt"
    cat "$p/stdout.txt"
    tail -n 48 "$p/stderr.txt"
done
failed=0
for profile in debug release; do
    p="$OUT/$profile"
    rc=0
    python3 -B "$ROOT/$GUARD" native old "$p/stdout.txt" "$p/stderr.txt" "$p/exit.txt" > "$p/receipt.json" 2> "$p/verify.stderr" || rc=$?
    printf '%s\n' "$rc" > "$p/verify.exit"
    if [[ "$rc" != 0 || -s "$p/verify.stderr" ]]; then
        cat "$p/verify.stderr" >&2
        failed=1
    fi
done
[[ "$failed" == 0 ]]
python3 -B - "$OUT" <<'PY'
import hashlib,json,sys
from pathlib import Path
out=Path(sys.argv[1])
def digest(p):
    b=p.read_bytes()
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
profiles={}
for profile in ("debug","release"):
    p=out/profile
    assert (p/"exit.txt").read_bytes()==b"101\n"
    assert (p/"verify.exit").read_bytes()==b"0\n" and not (p/"verify.stderr").read_bytes()
    receipt=json.loads((p/"receipt.json").read_bytes())
    assert (receipt["mode"],receipt["passed"],receipt["failed"],receipt["markerRows"])==("old",3,7,26)
    files={name:digest(p/name) for name in ["command.txt","stdout.txt","stderr.txt","exit.txt","receipt.json","verify.stderr","verify.exit"]}
    profiles[profile]=dict(files=files,markerSha256=receipt["markerSha256"],markers=receipt["markers"])
# Exact profile agreement for all observed old results (including wrong and
# improperly accepted bit digests); no expected-output repair or rerun.
assert profiles["debug"]["markers"]==profiles["release"]["markers"]
assert profiles["debug"]["markerSha256"]==profiles["release"]["markerSha256"]
joined=dict(schema="tria-r103-hdr-native-old-joined-v1",source=digest(out/"source.json"),profiles=profiles,
            markerRowsPerProfile=26,healthyPerProfile=3,oldRedPerProfile=7,actualExitPerProfile=101,
            identicalProfileMarkerRows=True,productMutation=False)
(out/"joined.json").write_text(json.dumps(joined,sort_keys=True,indent=2)+"\n")
PY
[[ -z "$(git status --porcelain --untracked-files=no)" ]]
manifest
trap - EXIT
echo 'R103_HDR_NATIVE_OLD_HARD_PASS debug=3+7 release=3+7 markers=26+26 original_exit=101+101'
