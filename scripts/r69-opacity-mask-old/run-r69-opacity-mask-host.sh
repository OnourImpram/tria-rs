#!/usr/bin/env bash
# Exact R69 native CPU old-only opacity-mask scope. The five frozen owner
# helpers are unchanged. Root binds all commit/tree placeholders after R68
# accepted main and provides the exact test-only/helper direct Git ancestry.
# No desired runtime execution and no duplicate retained whole-workspace run.
set -euo pipefail
test "$#" -eq 2
E=$(realpath -m "$1")
H=$(realpath "$2")
ROOT=$(pwd -P)
test ! -e "$E"
mkdir -p "$E"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
: "${GITHUB_SHA:?exact root-published helper commit}"
: "${TRIA_R69_HELPER_TREE:?tree resolved from the exact root-published GITHUB_SHA}"
: "${TRIA_R69_TEST_COMMIT:?exact combined test-only commit}"
: "${TRIA_R69_TEST_TREE:?exact combined test-only tree}"
: "${TRIA_R69_BASE_COMMIT:?exact accepted R68 main commit}"
: "${TRIA_R69_BASE_TREE:?exact accepted R68 main tree}"
python3 -B - "$ROOT" "$H" <<'PY' > "$E/lineage.json"
import hashlib,json,os,pathlib,re,subprocess,sys
root,h=map(pathlib.Path,sys.argv[1:])
env=os.environ
base=env["TRIA_R69_BASE_COMMIT"]; bt=env["TRIA_R69_BASE_TREE"]
test=env["TRIA_R69_TEST_COMMIT"]; tt=env["TRIA_R69_TEST_TREE"]
helper=env["GITHUB_SHA"]; ht=env["TRIA_R69_HELPER_TREE"]
assert all(re.fullmatch("[0-9a-f]{40}",v) for v in (base,bt,test,tt,helper,ht))
g=lambda *a:subprocess.check_output(["git","-C",str(root),*a],env={**env,"GIT_SHALLOW_FILE":"/dev/null"})
H=lambda b:hashlib.sha256(b).hexdigest()
assert g("rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD^^","HEAD~2^{tree}").decode().splitlines()==[helper,ht,test,tt,base,bt]
for c,p in ((helper,test),(test,base)):
    assert [x for x in g("cat-file","-p",c).decode().splitlines() if x.startswith("parent ")]==["parent "+p]
assert not g("status","--porcelain","--untracked-files=no")
prefix="crates/tria-render/tests/"
fixtures={
    prefix+"r69_opacity_mask_desired.rs":"13d24a37c10369fd36486bac56ad2efa59a471900d43b67bd297f6b451d1cc3d",
    prefix+"r69_opacity_mask_legacy.rs":"9a89d6a1514d25ca1262427626d182fb349892756d47e21ff858461f1da002d3",
    prefix+"r69_opacity_mask_support/mod.rs":"ac89666fc98c6eef538d498f0ea7908ae18febecb30e7c766738830fc1af3e36",
}
assert not g("diff","--name-status",base,test,"--","crates/tria-render/src","crates/tria-render/Cargo.toml","crates/tria-render/Cargo.lock")
assert set(g("diff","--name-status",base,test,"--",*fixtures).decode().splitlines())=={"A\t"+n for n in fixtures}
# All archived native source anchors identical to the verified R68 plan. The
# root's exact test-only parent additionally authenticates other owner's lanes.
anchors={
    "crates/tria-render/src/frame.rs":"add0af4d1610f2b33500497736fac6bbba8c49c3",
    "crates/tria-render/src/raster.rs":"4c32e6a9fc403941219d68d8470bcbf534268dcd",
    "crates/tria-render/src/baked_lightmap.rs":"0668097a3fc1278cb927584576698fd0bc20b901",
    "crates/tria-render/src/lib.rs":"b4932e3a399fd2366952582ede776c3d6aad22bc",
}
for n,oid in anchors.items():
    assert all(g("rev-parse",c+":"+n).decode().strip()==oid for c in (base,test,helper)),n
for n,d in fixtures.items():
    b=(root/n).read_bytes()
    assert all(H(g("show",c+":"+n))==d for c in (test,helper)) and H(b)==d,n
assert not g("diff","--name-status",base,test,"--","Cargo.toml","Cargo.lock","rust-toolchain.toml")
assert not g("diff","--name-status",test,helper,"--","crates","Cargo.toml","Cargo.lock","rust-toolchain.toml","apps")
helpers={
    "fixture-pins.sha256":"b49b7bd3b11c9e9d565284cb18d99788b5ae1c4abb8c370852e8e783788366e6",
    "helper-pins.sha256":"ecaefac73f2e97c7a6ff2dc416d19230855d64c945d468076034e85709845b99",
    "run-r69-opacity-mask-old.sh":"9e8fa9972c33ca65770d47c9ff8013ad0353a2ffda8fc72227aa69800900bbe0",
    "verify-r69-opacity-mask-old-joined.py":"5a105ea0434278ce3aa06ee780bbd5a9a76b06df1175035274681cf2f5732263",
    "verify-r69-opacity-mask-old.py":"efe286e4f12d2c234b58472f8440c2079adb072bba7508b043adbb7c1d1adcf2",
}
for n,d in helpers.items():
    p=(h/n).resolve()
    assert p.is_relative_to(root) and p.is_file() and not p.is_symlink()
    b=p.read_bytes()
    assert H(b)==d and g("show",helper+":"+p.relative_to(root).as_posix())==b,n
assert subprocess.check_output(["rustc","-Vv"],text=True).startswith("rustc 1.101.0 ")
assert subprocess.check_output(["cargo","-V"],text=True).startswith("cargo 1.101.0 ")
print(json.dumps({
    "schema":"tria-r69-opacity-mask-old-source-v1",
    "source":{"helper":helper,"helperTree":ht,"test":test,"testTree":tt,"acceptedBase":base,"acceptedTree":bt},
    "nativeSourceAnchors":anchors,"fixtureSha256":fixtures,"frozenHelpersSha256":helpers,
    "priorRootNativeActualScope":{"r68V3ReceiptSha256":"6623b75370beab639373438869bb9ebcb6c0f4f4f2c7c3794c540f67324ec958","passedPerProfile":1516,"failedPerProfile":0,"ignoredPerProfile":13,"groupsPerProfile":300,"historicalOnly":True},
    "scope":"Verified exact ancestry and immutable fixture/source, before native runtime. No desired execution."
},sort_keys=True,indent=2))
PY
rc=0
bash "$H/run-r69-opacity-mask-old.sh" "$E/observed" "$H" > "$E/joined.json" 2> "$E/joined.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/joined.exit"
test "$rc" = 0
test ! -s "$E/joined.stderr"
python3 -B - "$E" <<'PY'
import json,pathlib,sys,hashlib,re
E=pathlib.Path(sys.argv[1]);O=E/"observed";H=lambda b:hashlib.sha256(b).hexdigest()
source=json.loads((E/"lineage.json").read_text())["source"]
r=json.loads((E/"joined.json").read_text())
assert r["classification"]=="actual_old_cpu_base_alpha_positive_and_missing_additive_opacity_mask"
assert r["checkout"]==[source["helper"],source["helperTree"]]
assert (r["legacy_rows"],r["complete_raw_buffers"],r["complete_raw_bytes"])==(40,160,2621440)
assert r["both_legacy_runtime_green"] and r["both_missing_additive_api_diagnostics"] and r["whole_legacy_profiles_exact"]
expected={"fixture-pins.log","helper-pins.log","checkout.txt","toolchain-host.txt"}
for mode in ("debug","release"):
    D=O/mode
    owner=(D/"receipt.json").read_bytes()
    a=json.loads(owner)
    assert a["legacy"]["raw_count"]==80 and a["legacy"]["raw_bytes"]==1310720
    assert r["profiles"][mode]["sha256"]==H(owner)
    assert r["profiles"][mode]["marker_digest"]=="5ccdad3090cfc28b2c2e87550716324ebe7fff1c45e89200e6cc65e7f81a659c"
    assert [(x["code"],x["primary_lines"]) for x in sorted(a["missing"]["diagnostics"],key=lambda x:x["code"])]==[("E0432",[9,10]),("E0599",[19])]
    assert a["missing"]["fixture_sha256"]=="13d24a37c10369fd36486bac56ad2efa59a471900d43b67bd297f6b451d1cc3d"
    expected|={mode+"/"+n for n in ("legacy.log","legacy.exit","desired.jsonl","desired.stderr","desired.exit","guard.log","guard.exit","receipt.json")}
    expected|={mode+"/raw/"+n for n in a["legacy"]["raw"]}
files={p.relative_to(O).as_posix() for p in O.rglob("*") if p.is_file()}
assert files==expected and len(files)==180
assert all(not p.is_symlink() for p in E.rglob("*"))
assert {p.relative_to(E).as_posix() for p in E.rglob("*") if p.is_file()}=={"observed/"+n for n in expected}|{"lineage.json","joined.json","joined.stderr","joined.exit"}
print("R69_OPACITY_NATIVE_OLD_PASS profiles=2 legacy_rows=40 full_raw=160 exact_old_missing_api=2")
PY
