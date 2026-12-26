#!/usr/bin/env bash
# R68 V3 helper-only: one fresh official standalone Studio compile + genuine
# WGSL retrieval observation on the same hosted producer, before Web mutation.
# Existing SDK original artifact inventory and all old fixtures stay unchanged.
set -euo pipefail
if [[ $# != 7 ]]; then
  echo 'Usage: run-r68-corrected-studio-v3.sh TEST_SOURCE CLEAN_BUILD_SOURCE EVIDENCE_DIR SOURCE_COMMIT SOURCE_TREE INPUT_COUNT INPUT_SHA256' >&2
  exit 2
fi
T=$(realpath "$1"); B=$(realpath "$2"); E=$(realpath -m "$3")
SOURCE="$4"; TREE="$5"; COUNT="$6"; INPUT_SHA="$7"
R="$T/scripts/r68-studio-wgsl"
P="$RUNNER_TEMP/r68-corrected-pages"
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
target.write_text(json.dumps({"scope":"R68 actual corrected fresh Studio native WGSL retrieval observation (same V3 hosted producer with focus-reveal correction; no hardware claim)","files":files},sort_keys=True,indent=2)+"\n")
print("R68_STUDIO_CORRECTED_FILES",len(files)+1)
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
    "apps/studio/index.html":(80514,"d7e53c1cad3f2c119fcaa28d70cd48e7fd9949bc8f06850e071015e1d2fc5bcf"),
    "scripts/r68-studio-wgsl/wgsl-browser.cjs":(16320,"e7eaa4fbd9a9e922ef61b26e6c2cfcd1ed03810a703f658545c4c3c06649c992"),
    "scripts/r68-studio-wgsl/verify-wgsl.py":(19416,"1d7795a2eadc16f1a38b39d49d134ea0dd4a1508c9ac3360621bd4b40e06869e"),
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
node --check "$R/wgsl-browser.cjs"
python3 -B "$R/verify-wgsl.py" --self-test > "$E/pure.log"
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
origin={"schema":"tria-r68-studio-build-origin-v1","mode":"fresh_for_observation","source":{"commit":host["buildCommit"],"tree":host["buildTree"]},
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
capture "$E/actual.json" "$E/actual.stderr" "$E/actual.exit" node "$R/wgsl-browser.cjs" "$T" "$B" "$P" "$E/studio-pages.build.json" "$E/origin.json" "$E/rgba"
runner=$?
capture "$E/receipt.json" "$E/guard.stderr" "$E/guard.exit" python3 -B "$R/verify-wgsl.py" --expect desired --raw "$E/actual.json" --runner-exit "$E/actual.exit" --test-source "$T" --build-source "$B" --pages "$P" --binding "$E/studio-pages.build.json" --origin "$E/origin.json" --expected-origin-sha "$(sha256sum "$E/origin.json" | cut -d ' ' -f 1)" --expected-host "$E/expected-host.json" --evidence "$E/rgba"
guard=$?
set -e
[[ "$runner" = 0 && "$guard" = 0 && ! -s "$E/actual.stderr" && ! -s "$E/guard.stderr" ]]
python3 -B - "$E" <<'PY'
import hashlib,json,sys
from pathlib import Path
E=Path(sys.argv[1]);raw=json.loads((E/"actual.json").read_bytes());r=json.loads((E/"receipt.json").read_bytes())
assert r["classification"]=="observed_native_wgsl_retrieval" and r["allExact"]
assert (r["actualGrantedCopies"],r["actualDeniedCopies"],r["actualNativeDownloads"],r["sourceFiles"],r["rawRgba"],r["noJsControls"])==(4,4,8,8,24,2)
assert raw["targetPassed"] and raw["signals"]=={"errors":[],"external":[],"http":[]}
assert len(list((E/"rgba").iterdir()))==40
# Exact original old native generated WGSL bytes, no new shader generation claim.
# All current complete CPU frame pairs and native downloads independently
# compared without demanding a universal cross-compile binary equality.
expected={0:(2401,"6dbf18539b8bb0653c7d23679b38c41e17993cf61c69bace9bd6aa21ba034ea8"),
          6:(4013,"07d2bbfabd650d903b3df706d2ccaba47fff2d1b6088a4ecf07892449fd15de6")}
H=lambda b:hashlib.sha256(b).hexdigest()
# All four independent complete V1 current CPU frame pairs were observed
# in both permissions and all three phases. The scoped CSS/inspector correction must not
# change these measured canvas bytes; this is not a universal build claim.
prior_v1={
    ("desktop",0):(1696320,"cacc2fb5838304ff88ca033039b132816f6732137e6f168967907ef7eb9f8e14"),
    ("desktop",6):(1696320,"3b5a3d54b748dba71d84e5364b38da2e270e13176e04fb14c8109f3166f80873"),
    ("mobile",0):(678528,"76cf0c1535bf1321b6a18f62a4c615449dc7c72118729d704f2984a958c74c59"),
    ("mobile",6):(678528,"c932e191119662626177357f8b8620f83cdfaba5814d435360230dd57597973b"),
}
for view in ("desktop","mobile"):
    for permission in ("granted","denied"):
        for preset in (0,6):
            prefix=view+"-"+permission+"-p"+str(preset)
            source=(E/"rgba"/(prefix+".wgsl")).read_bytes()
            download=(E/"rgba"/(prefix+"-download.wgsl")).read_bytes()
            assert source==download and (len(source),H(source))==expected[preset]
            frames=[(E/"rgba"/(prefix+s+".rgba")).read_bytes() for s in ("-before","-after-copy","-after-download")]
            assert frames[0]==frames[1]==frames[2] and (len(frames[0]),H(frames[0]))==prior_v1[(view,preset)]
assert sum(1 for p in (E/"rgba").iterdir() if p.suffix==".wgsl")==16
assert sum(1 for p in (E/"rgba").iterdir() if p.suffix==".rgba")==24
print("R68 corrected genuine native WGSL: four granted and four denied copies, eight native byte-exact downloads, eight original-source exact pairs, 24 complete same-run CPU frames, two noJS controls.")
PY
