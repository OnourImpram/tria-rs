#!/usr/bin/env bash
# Exact old proof runner only, in a disposable lane checkout.
# Usage: run-old.sh native|web|all CHECKOUT PROOF [CONSUMER_DIR THREE_TGZ THREE_PACKAGE_ROOT]
# The caller stages/commits lane-only files from the two supplied patches.
# CONSUMER_DIR must already contain the independently installed accepted R99 npm package.
set -euo pipefail
MODE=$1
SRC=$(realpath "$2")
PROOF=$(realpath -m "$3")
HELPER=$(cd "$(dirname "$0")" && pwd)
BASE=cbb08792f5fd235deb08765d616d39da9b6d7da5
TREE=17cec5b0d434d328a4d15879d3483603a9ee7715
test "$MODE" = native || test "$MODE" = web || test "$MODE" = all
mkdir -p "$PROOF"
cd "$SRC"
test "$(git rev-parse "$BASE^{tree}")" = "$TREE"
test "$(git rev-parse HEAD)" = "$BASE" || test "$(git rev-parse HEAD^)" = "$BASE"
test -z "$(git status --porcelain --untracked-files=no)"
git diff --name-only "$BASE" HEAD | awk '
   !/^(crates\/tria\/tests\/r100_unlit_glb(_old)?\.rs|packages\/tria-web\/test\/r100-unlit-glb\.test\.mjs)$/ {bad=1;print "outside lane", $0 > "/dev/stderr"}
   END {exit bad?1:0}
'
python3 - "$SRC" "$BASE" "$TREE" "$MODE" "$PROOF" <<'PY'
import hashlib,json,pathlib,subprocess,sys
s=pathlib.Path(sys.argv[1]); base,tree,mode=sys.argv[2:5]; out=pathlib.Path(sys.argv[5])
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert h(s/"packages/tria-web/wasm/BUILD_BINDING.json")=="c9ec572e3e3da704212753d36d8f0ac7565093f2c67cb6985ad617c7ddd9d150"
j=json.loads((s/"packages/tria-web/wasm/BUILD_BINDING.json").read_bytes())
assert j["mode"]=="fresh_build"and len(j["inputs"]["files"])==438 and len(j["outputs"])==11
assert all(h(s/k)==v for k,v in {**j["inputs"]["files"],**j["outputs"]}.items())
tests={"crates/tria/tests/r100_unlit_glb.rs":"7e108b19aff4d6ceb0e8333b161da1657a8f8a7dd183c3235ae47fd969991f11",
       "crates/tria/tests/r100_unlit_glb_old.rs":"9d5ba4094f294393c3fcf21a3bc04f5a476613afa60622ff492aef0433e870f4",
       "packages/tria-web/test/r100-unlit-glb.test.mjs":"2d4eb5b6dd5c92df3de9f302f2c88f7f5b598d8b915f621595b5056b0ffb75ca"}
if mode in ("native","all"):assert all(h(s/k)==v for k,v in tests.items()if k.startswith("crates/"))
if mode in ("web","all"):assert h(s/"packages/tria-web/test/r100-unlit-glb.test.mjs")==tests["packages/tria-web/test/r100-unlit-glb.test.mjs"]
host={"base":base,"baseTree":tree,"head":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),"headTree":subprocess.check_output(["git","rev-parse","HEAD^{tree}"],text=True).strip(),"changed":subprocess.check_output(["git","diff","--name-only",base,"HEAD"],text=True).splitlines(),"mode":mode,"webBinding":h(s/"packages/tria-web/wasm/BUILD_BINDING.json"),"webInputs":len(j["inputs"]["files"]),"webOutputs":len(j["outputs"]),"presentTestPins":{k:h(s/k)for k in tests if (s/k).is_file()}}
path=out/("host-"+mode+".json");assert not path.exists();path.write_text(json.dumps(host,indent=2,sort_keys=True)+"\n")
PY
capture(){
    local label=$1 expected=$2 output=$3
    shift 3
    test ! -e "$label.exit"
    printf '%q ' "$@" > "$label.command"; printf '\n' >> "$label.command"
    set +e
    "$@" > "$output" 2> "$label.stderr"
    local rc=$?
    set -e
    printf '%s\n' "$rc" > "$label.exit"
    test "$rc" = "$expected"
}
if [[ "$MODE" = native || "$MODE" = all ]]; then
    rustc --version --verbose > "$PROOF/rustc.txt"
    cargo --version --verbose > "$PROOF/cargo.txt"
    for profile in debug release; do
        E="$PROOF/$profile"
        mkdir -p "$E/raw"
        flags=()
        if [[ "$profile" = release ]]; then flags+=(--release); fi
        capture "$E/observer" 0 "$E/observer.stdout" env TRIA_R100_UNLIT_RAW="$E/raw" cargo test --locked "${flags[@]}" -p tria --no-default-features --test r100_unlit_glb_old -- --nocapture --test-threads=1
        capture "$E/desired-no-assets" 101 "$E/desired-no-assets.stdout" cargo test --locked "${flags[@]}" -p tria --no-default-features --test r100_unlit_glb -- --nocapture --test-threads=1
        capture "$E/desired-assets" 101 "$E/desired-assets.stdout" cargo test --locked "${flags[@]}" -p tria --test r100_unlit_glb -- --nocapture --test-threads=1
    done
fi
if [[ "$MODE" = web || "$MODE" = all ]]; then
    CONSUMER=$(realpath "$4"); THREE_TGZ=$(realpath "$5"); THREE_ROOT=$(realpath "$6")
    node --version > "$PROOF/node.txt"
    test "$(stat -c %s "$THREE_TGZ")" = 4490394
    test "$(sha256sum "$THREE_TGZ" | cut -d ' ' -f 1)" = 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9
    printf '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  three-0.188.0.tgz\n' > "$PROOF/official-tar.sha256"
    python3 - "$SRC" "$CONSUMER" "$PROOF" <<'PY'
import pathlib,json,hashlib,sys
src,consumer,out=map(pathlib.Path,sys.argv[1:]);p=consumer/"node_modules/@tria-rs/web";s=src/"packages/tria-web"
h=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
assert h(p/"wasm/BUILD_BINDING.json")==h(s/"wasm/BUILD_BINDING.json")
d=json.loads((s/"wasm/BUILD_BINDING.json").read_bytes())
pin={k.removeprefix("packages/tria-web/"):v for k,v in d["outputs"].items()}
for k,v in pin.items():assert h(p/k)==v
for q in (s/"src").rglob("*.ts"):assert h(p/q.relative_to(s))==h(q)
assert h(p/"wasm/SOURCES.sha256")==h(s/"wasm/SOURCES.sha256")
(out/"installed-binding.json").write_text(json.dumps({"binding":h(p/"wasm/BUILD_BINDING.json"),"generatedOutputs":pin,"sourceTs":{str(q.relative_to(s)):h(q)for q in (s/"src").rglob("*.ts")}},sort_keys=True,indent=2)+"\n")
PY
    node "$CONSUMER/node_modules/@tria-rs/web/check-wasm-binding.mjs" > "$PROOF/installed-binding.log"
    sdk="$SRC/packages/tria-web/test/r100-unlit-glb.test.mjs"
    installed="$CONSUMER/r100-unlit-glb.test.mjs"
    test ! -e "$installed"
    python3 "$HELPER/installed-test.py" "$sdk" "$installed"
    cp "$installed" "$PROOF/installed-test.mjs"
    capture "$PROOF/source-old" 1 "$PROOF/source-old.tap" node --test --test-reporter=tap "$sdk"
    capture "$PROOF/installed-old" 1 "$PROOF/installed-old.tap" node --test --test-reporter=tap "$installed"
    capture "$PROOF/official" 0 "$PROOF/official.stdout" node "$HELPER/official.mjs" "$THREE_ROOT" "$PROOF/official"
    python3 "$HELPER/verify.py" --proof "$PROOF" --sdk-only > "$PROOF/old-sdk-verified.json"
fi
test -z "$(git status --porcelain --untracked-files=no)"
if [[ "$MODE" = all ]]; then
    python3 "$HELPER/verify.py" --proof "$PROOF" > "$PROOF/old-full-verified.json"
fi
