#!/usr/bin/env bash
# R69 helper-only: one fresh official standalone Studio compile + genuine
# zero NodeId hierarchy selection observation on the same producer, before Web mutation.
# Existing SDK original artifact inventory and all old fixtures stay unchanged.
set -euo pipefail
if [[ $# != 7 ]]; then
  echo 'Usage: run-r69-corrected-studio.sh TEST_SOURCE CLEAN_BUILD_SOURCE EVIDENCE_DIR SOURCE_COMMIT SOURCE_TREE INPUT_COUNT INPUT_SHA256' >&2
  exit 2
fi
T=$(realpath "$1"); B=$(realpath "$2"); E=$(realpath -m "$3")
SOURCE="$4"; TREE="$5"; COUNT="$6"; INPUT_SHA="$7"
R="$T/scripts/r69-studio-zero-node"
P="$RUNNER_TEMP/r69-corrected-pages"
[[ "$T" != "$B" && "$E" = "$RUNNER_TEMP/"* && "$P" != "$E" && ! -e "$E" && ! -e "$P" ]]
mkdir "$E"
finish() {
  local rc=$?
  trap - EXIT
  git -C "$T" status --porcelain --untracked-files=no > "$E/test-status-after.txt" || rc=2
  git -C "$B" status --porcelain --untracked-files=no > "$E/build-status-after.txt" || rc=2
  if [[ -s "$E/test-status-after.txt" || -s "$E/build-status-after.txt" ]]; then rc=2; fi
  printf '%s\n' "$rc" > "$E/wrapper.exit"
  if ! python3 -B - "$E" <<'PY'
import hashlib,json,stat,sys
from pathlib import Path
root=Path(sys.argv[1]); target=root/"manifest.json"
assert not target.exists()
files={}
for p in sorted(root.rglob("*")):
    s=p.lstat()
    assert not stat.S_ISLNK(s.st_mode)
    if stat.S_ISDIR(s.st_mode):continue
    assert stat.S_ISREG(s.st_mode)
    b=p.read_bytes();files[p.relative_to(root).as_posix()]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
target.write_text(json.dumps({"scope":"R69 actual corrected fresh Studio native zero NodeId hierarchy selection observation (same hosted producer; no hardware claim)","files":files},sort_keys=True,indent=2)+"\n")
print("R69_STUDIO_CORRECTED_FILES",len(files)+1)
PY
  then rc=2; fi
  exit "$rc"
}
trap finish EXIT

capture() {
  local stdout="$1" stderr="$2" exitfile="$3" rc=0; shift 3
  "$@" > "$stdout" 2> "$stderr" || rc=$?
  printf '%s\n' "$rc" > "$exitfile"
  return "$rc"
}
git -C "$T" rev-parse HEAD HEAD^{tree} > "$E/test-source.txt"
git -C "$B" rev-parse HEAD HEAD^{tree} > "$E/build-source.txt"
python3 -B - "$T" "$B" "$E" "$SOURCE" "$TREE" "$COUNT" "$INPUT_SHA" <<'PY'
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
T=Path(sys.argv[1]);B=Path(sys.argv[2]);E=Path(sys.argv[3])
source,tree,count,digest=sys.argv[4:]
H=lambda b:hashlib.sha256(b).hexdigest()
G=lambda root,*x:subprocess.check_output(["git","-C",str(root),*x])
assert re.fullmatch("[0-9a-f]{40}",source) and re.fullmatch("[0-9a-f]{40}",tree) and re.fullmatch("[0-9a-f]{64}",digest)
tc,tt=G(T,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
assert tc==os.environ["GITHUB_SHA"] and G(T,"rev-parse","HEAD^").decode().strip()==source
assert G(B,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[source,tree]
assert not G(T,"status","--porcelain","--untracked-files=no") and not G(B,"status","--porcelain","--untracked-files=no")
expected={
    "apps/studio/index.html":(80588,"f09b0f807eed1c67d1b185947f96749a5781481ac9b3ee89f0e0f8884d5172a4"),
    "apps/studio/src/browser.rs":(18161,"2f5f553cdd207d154fd905f61f89127609bcaa90fd6f2a4b0d837005697f4548"),
    "apps/studio/src/lib.rs":(60189,"4e77f979827b400ad1eb03234c1f7cae9e69ec37ff6b3742945d431f97661fef"),
    "scripts/r69-studio-zero-node/zero-node-browser.cjs":(15724,"d39de1a202e9d186dcf38a2b7136bc699846efaf2edd8685e06bd85310b00026"),
    "scripts/r69-studio-zero-node/verify-zero-node.py":(22869,"500d69b28cae4ee74f8bfd069ae918ed69e5cc0e69f01bde841029c3750eec7c"),
}
pins={}
for n,(size,h) in expected.items():
    raw=(B/n).read_bytes()
    assert raw==G(B,"show","HEAD:"+n)==(T/n).read_bytes()==G(T,"show","HEAD:"+n),n
    assert len(raw)==size and H(raw)==h,n
    pins[n]={"bytes":size,"sha256":h}
sys.path.insert(0,str(B/"scripts"))
from artifact_inputs import input_snapshot
from package import project
from build_pages import collect_pages_static,validate_landing
names={n for n,_ in project(B)}
s=input_snapshot(B,names,"studio")
assert len(s["files"])==int(count) and s["sha256"]==digest
for n,h in s["files"].items():
    b=G(B,"show","HEAD:"+n)
    assert H(b)==h and b==(B/n).read_bytes()==G(T,"show","HEAD:"+n)==(T/n).read_bytes(),n
tnames={n for n,_ in project(T)}
assert input_snapshot(T,tnames,"studio")==s
f=collect_pages_static(B,names);inventory={n:H(b) for n,b in sorted(f.items())}
assert len(f)==35 and sum(map(len,f.values()))==756709 and len(validate_landing(f))==37
assert H(json.dumps(inventory,sort_keys=True,separators=(",",":")).encode())=="1f3f0d7a517ce053eb7038b0523bb24bc8eeea22da2e046cc1d3a2649226c72e"
host={"commit":tc,"tree":tt,"buildCommit":source,"buildTree":tree,"runId":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":os.environ["GITHUB_JOB"]}
assert host["runId"]>0 and host["attempt"]>0 and host["job"]=="fresh-web"
(E/"expected-host.json").write_text(json.dumps(host,sort_keys=True,indent=2)+"\n")
(E/"source-pin.json").write_text(json.dumps({"host":host,"fixtures":pins,"studio":s,"static":inventory,"staticBytes":sum(map(len,f.values()))},sort_keys=True,indent=2)+"\n")
PY
node --check "$R/zero-node-browser.cjs"
python3 -B "$R/verify-zero-node.py" --self-test > "$E/pure.log"
# Existing pinned Rust/WASM tools have already been installed by fresh-web.
# This is the only Studio compilation in this producer, before SDK raw WASM.
(
  cd "$B"
  capture "$E/build.log" "$E/build.stderr" "$E/build.exit" python3 -B scripts/build_pages.py --output "$P" --report "$E/studio-pages.build.json"
)
python3 -B - "$T" "$B" "$P" "$E" <<'PY'
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
T,B,P,E=map(Path,sys.argv[1:]);H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
pin=json.loads((E/"source-pin.json").read_bytes());host=pin["host"]
sys.path.insert(0,str(B/"scripts"))
from artifact_inputs import verify_binding
from package import project,validate_studio,STUDIO
from build_pages import collect_pages_static,validate_landing,verify_output
names={n for n,_ in project(B)}
files=collect_pages_static(B,names);assert {n:H(b) for n,b in sorted(files.items())}==pin["static"]
verify_output(files,P,validate_landing(files))
studio=P/"studio/index.html";binding=E/"studio-pages.build.json"
sb=studio.read_bytes();bb=binding.read_bytes();record=json.loads(bb)
assert record["mode"]=="fresh_build" and record["kind"]=="studio" and record["inputs"]==pin["studio"]
verify_binding(B,names,"studio",record,{STUDIO:studio})
assert validate_studio(studio)==record["embedded_wasm_sha256"]
assert record["outputs"]=={STUDIO:H(sb)}
built={**pair(sb),"bindingSha256":H(bb),"bindingBytes":len(bb),"embeddedWasmSha256":record["embedded_wasm_sha256"],
       "inputCount":len(record["inputs"]["files"]),"inputSha256":record["inputs"]["sha256"]}
origin={"schema":"tria-r69-studio-build-origin-v1","mode":"fresh_for_observation","source":{"commit":host["buildCommit"],"tree":host["buildTree"]},
        "compileOrigin":{k:host[k] for k in ("runId","attempt","job")},"studio":built}
assert host["runId"]==int(os.environ["GITHUB_RUN_ID"]) and host["job"]==os.environ["GITHUB_JOB"]
(E/"origin.json").write_text(json.dumps(origin,sort_keys=True,indent=2)+"\n")
members={}
for p in sorted(P.rglob("*")):
    assert not p.is_symlink()
    if p.is_dir():continue
    assert p.is_file() and p.resolve()==p
    members[p.relative_to(P).as_posix()]=pair(p.read_bytes())
assert len(members)==37 and members[".nojekyll"]==pair(b"")
(E/"pages-members.json").write_text(json.dumps(members,sort_keys=True,indent=2)+"\n")
shutil.copyfile(studio,E/"studio.html");assert (E/"studio.html").read_bytes()==sb
PY

# Pinned browser tooling only; no dependency change to the Web package.
(
  cd "$T"
  capture "$E/npm-install.log" "$E/npm-install.stderr" "$E/npm-install.exit" npm install --no-save --no-package-lock --ignore-scripts playwright@1.62.1
  capture "$E/chromium-install.log" "$E/chromium-install.stderr" "$E/chromium-install.exit" npx playwright install --with-deps chromium
)
set +e
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$R/zero-node-browser.cjs" "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/rgba"
runner=$?
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$R/verify-zero-node.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/rgba"
guard=$?
set -e
[[ "$runner" = 0 && "$guard" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
E=Path(sys.argv[1]);raw=json.loads((E/"actual.json").read_bytes());r=json.loads((E/"receipt.json").read_bytes())
assert r["classification"]=="observed_native_zero_node_selection" and r["allExact"]
assert (r["targetActions"],r["actualTargetSelected"],r["healthyChildAndReentered"],r["clearControls"],r["rawRgba"],r["noJsControls"])==(6,6,4,10,26,2)
assert raw["targetPassed"] and raw["signals"]=={"errors":[],"external":[],"http":[]}
assert len(list((E/"rgba").iterdir()))==26
# All current complete CPU frames compared to the admitted exact native old V2
# actual on the same authored scene/viewport paths. This scoped release witness
# is not a universal rendered-output or cross-compile binary claim.
H=lambda b:hashlib.sha256(b).hexdigest()
prior={
    "desktop":{"base":(1696320,"cacc2fb5838304ff88ca033039b132816f6732137e6f168967907ef7eb9f8e14"),
               "away":(1696320,"a6863d45aed1aea4fc8fb5d151c4f519bd17cf3874512c95510f44843786d59d"),
               "child-enter":(1696320,"f47911a70abf6990255e748fe8e39f7d561a47f49a1710c6630629b0550d3be8")},
    "mobile":{"base":(678528,"76cf0c1535bf1321b6a18f62a4c615449dc7c72118729d704f2984a958c74c59"),
              "away":(678528,"3e9fbbb6ef63ac8723fdf63c00c39157d929684d728951e1e153c6e5bd6e0caf"),
              "child-enter":(678528,"a927aac52cb8f9852f1c872c83b09710f43eabd8e61c7ed2328aaf27fc5abe43")},
}
kinds=("initial","away","home","zero-enter","clear-enter","zero-space","clear-space","zero-pointer","clear-pointer","child-enter","clear-child","reentered-root","clear-reentered-root")
assert {p.name for p in (E/"rgba").iterdir()}=={v+"-"+k+".rgba" for v in prior for k in kinds}
for view,expected in prior.items():
    base=(E/"rgba"/(view+"-initial.rgba")).read_bytes()
    for kind in kinds:
        frame=(E/"rgba"/(view+"-"+kind+".rgba")).read_bytes()
        bucket=kind if kind in ("away","child-enter") else "base"
        assert (len(frame),H(frame))==expected[bucket],(view,kind)
        assert (frame==base)==(bucket=="base"),(view,kind)
print("R69 corrected genuine native zero NodeId: six selected target actions, four healthy child/reentered controls, ten explicit clears, 26 complete CPU frames exact prior old V2, two noJS controls.")
PY
