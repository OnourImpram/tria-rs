#!/usr/bin/env python3
"""Pure source and actual same-host ordinary radial diagnostic; never changes prior failures."""
import argparse,base64,gzip,hashlib,json,os,re,runpy,subprocess
from pathlib import Path
R=lambda b:{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
E=lambda x:(json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def need(x,m):
    if not x:raise AssertionError(m)
def strict(b):
    def obj(xs):
        r={}
        for k,v in xs:need(k not in r,"duplicate JSON key "+k);r[k]=v
        return r
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
OWNER=Path(__file__).resolve().parent
SRC={
 "old":{"commit":"bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79","tree":"a2e96d9635c45e06477097aca02c879badaf15ec","parent":"d7da43f150bd43a88bb3b0325ce34152840814c6","count":1084,"bytes":14947019,"map":{"bytes":257494,"sha256":"dd43a8565f320d6fdbb2666092c3ede63103f6f501b1c7fb64573d6c53192be8"},"support":{"bytes":45857,"sha256":"e92fce3e99dd94a9b0c2802175be5ba0c3ba48c7d8746ce71f8fc7419b28e4a8"},"temp":{"bytes":46934,"sha256":"d77dad62e69f44d1fbac58cbb494c361d4640eb7511fd0c970632fc2069e32d5"}},
 "current":{"commit":"b05e8f90a4636aa6d782eca81d97be64c9bf6cf1","tree":"34b96b47441748cd727ce4971a61f3b81d351295","parent":"9b67b4566b882fa39c8d4ab965faa7c73aa503d6","count":1088,"bytes":15078570,"map":{"bytes":258413,"sha256":"3a57a0d8871510e0d674dc031668fe15d4335236685f9e2af342f077b0d5c6a2"},"support":{"bytes":57168,"sha256":"fae8169e18d02e134fe57807669a88faa52a3fce18569107f4b97894f8484c4b"},"temp":{"bytes":58245,"sha256":"c4adde2acb1f1a7dde5e367247bb3c9d35de6009e629829521069e34b189b3d4"}}
}
TOP={".gitattributes","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml","scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py","scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py","scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py","scripts/r95-gpu-anisotropy-maps/verify.py","scripts/r96-gpu-view-depth-fog/verify.py","scripts/r96-studio-import-recovery/verify-recovery.py"}
SUPPORT="crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs"
TEST="r96_view_depth_fog_radial_same_host_diagnostic"
GENERATED="crates/tria-wgpu/tests/"+TEST+".rs"
SUFFIX={"bytes":1077,"sha256":"c07c43f8aeccbcf7fe180411c289e371f480cd52d3eac6e991f41457d5e6a58e"}
ORACLE={"bytes":27266,"sha256":"0d9261ebed1f56eabb3f8d423d6a521a471ea93f94c52af644232ae5ddf0dba4"}
PACK={"bytes":5932,"sha256":"97bd40eb90fdf989901743ece3a731040596e26829a5db66827b529160d53db2"}
GZIP={"bytes":4448,"sha256":"9a657997d0a6a6a402786d56e5b2f5a2ae1345c2d5ef76cf140cec1857181ae9"}
ARCHIVE={"bytes":209031,"sha256":"9512d7754f78327d464618ca7628e383c0c744580f7efdc0b8656f72445caa70"}
def gid(t,b):return hashlib.sha1(t.encode()+b" "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(p):need(p.is_file()and not p.is_symlink(),"regular file "+str(p));return p.read_bytes()
def source(role,d):
    e=SRC[role];d=d.resolve()
    def git(*args):return subprocess.check_output(["git","-C",str(d),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
    need(git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[e["commit"],e["tree"]],"exact worktree")
    b=git("cat-file","commit",e["commit"]);head=b.split(b"\n\n",1)[0].splitlines()
    need(gid("commit",b)==e["commit"]and head[0]==b"tree "+e["tree"].encode()and [x[7:].decode()for x in head if x.startswith(b"parent ")]==[e["parent"]],"exact raw Git commit and parent")
    need(not git("status","--porcelain","--untracked-files=all"),"clean tracked and untracked worktree")
    pins={}
    for entry in git("ls-tree","-r","-z","HEAD").split(b"\0"):
        if not entry:continue
        spec,n=entry.split(b"\t",1);n=n.decode()
        if not(n.startswith("crates/")or n in TOP):continue
        mode,kind,blob=spec.decode().split();p=d/n
        need(kind=="blob"and mode in ("100644","100755")and n not in pins and p.resolve()==d/n,"exact regular Git path "+n)
        raw=read(p);need(gid("blob",raw)==blob,"reconstructed Git blob "+n)
        pins[n]={"mode":mode,"blob":blob,**R(raw)}
    need(TOP<=set(pins)and len(pins)==e["count"]and sum(q["bytes"]for q in pins.values())==e["bytes"]and R(E(pins))==e["map"],"literal admitted whole source map "+role)
    support=read(d/SUPPORT);suffix=read(OWNER/"diagnostic-suffix.rs")
    need(R(support)==e["support"]and R(suffix)==SUFFIX and R(support+suffix)==e["temp"]and R(read(d/"scripts/r96-gpu-view-depth-fog/verify.py"))==ORACLE,"exact frozen source and append-only test")
    return {"role":role,"commit":e["commit"],"tree":e["tree"],"parent":e["parent"],"sourceMap":e["map"],"paths":e["count"],"sourceBytes":e["bytes"],"support":e["support"],"generated":e["temp"],"oracle":ORACLE,"clean":True}
def names():
    return {f"{m}/{n}-{r}.rgba"for m in ("full1","full4")for n,roles in (("calibration",("flat","repeat")),("legacy-unlit",("ordinary","ordinary-repeat","baked")),("radial-replaced",("ordinary","ordinary-repeat","baked")),("zero-replace",("ordinary","ordinary-repeat","baked")),("unbound-radial",("ordinary","ordinary-repeat","baked")))for r in roles}
def history():
    raw=read(OWNER/"archived.gzip64");need(R(raw)==PACK,"exact original pair compact")
    gz=base64.b64decode(raw,validate=True);need(R(gz)==GZIP,"exact gzip pair")
    b=gzip.decompress(gz);need(R(b)==ARCHIVE,"exact raw pair map")
    h=strict(b);need(h["schema"]=="tria-r96-gpu-radial-diagnostic-archived-pins-v1"and h["sourceSuffix"]==SUFFIX and h["old"]["conclusion"]=="success"and h["current"]["conclusion"]=="failure","distinct original conclusions")
    decoded={}
    for k,s in h["rawBySha256Base64"].items():
        data=base64.b64decode(s,validate=True);need(R(data)=={"bytes":16384,"sha256":k},"literal archived raw");decoded[k]=data
    need(len(decoded)==9 and set(h["maps"])=={"archivedOld","archivedCurrentFailure"} and all(set(v)==names()for v in h["maps"].values()),"complete original selected 28 each")
    old,new=(h["maps"][k]for k in ("archivedOld","archivedCurrentFailure"))
    need(sorted(n for n in old if old[n]!=new[n])==h["changed14"]and len(h["changed14"])==14,"only exact prior 14 divergent images")
    need(all(R(decoded[v["sha256"]])==v for table in h["maps"].values()for v in table.values()),"full prior raw map")
    return h,decoded
def actual(proof,role,oracle):
    def b(n):return read(proof/n)
    def ok(n):need(b(n+".exit")==b"0\n"and b(n+"-tee.exit")==b"0\n","actual process/tee "+n)
    for n in (f"{role}-source-before",f"{role}-runtime",f"{role}-source-after"):ok(n)
    p=SRC[role];pre=strict(b(role+"-source-before.log"));post=strict(b(role+"-source-after.log"))
    need(pre==post=={"role":role,"commit":p["commit"],"tree":p["tree"],"parent":p["parent"],"sourceMap":p["map"],"paths":p["count"],"sourceBytes":p["bytes"],"support":p["support"],"generated":p["temp"],"oracle":ORACLE,"clean":True},"exact source identity before/after "+role)
    need(R(b(role+"-generated.rs"))==p["temp"],"exact temporary test source "+role)
    root=proof/role/"raw";rawnames={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()}
    need(rawnames==names(),"complete 28 actual raw "+role)
    need(root.resolve()==proof/role/"raw"and all((root/n).resolve()==root/n for n in rawnames),"ordinary raw paths within actual root")
    data={n:read(root/n)for n in sorted(rawnames)};need(all(len(v)==16384 for v in data.values()),"complete raw targets")
    log=b(role+"-runtime.log").decode();ls=log.splitlines()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",log)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",log)==[TEST]and log.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1 and "R96_REFERENCE_MISMATCH"not in log and "panicked at"not in log,"exact one actual runtime and no reference mismatch")
    marks=[]
    for mode,samples in (("full1",1),("full4",4)):
        marks.append(f"R96_ADAPTER mode={mode} samples={samples} info={oracle['ADAPTER']}")
        marks.append(f"R96_LIMITS mode={mode} groups=4 bindings=1000 textures=16 samplers=16 uniforms=12 storage=8 uniform_bytes=65536 buffer_bytes=268435456 max_dimension=16384")
        take=lambda n,r:data[f"{mode}/{n}-{r}.rgba"]
        rects=[(x,0,y,64)for x,y in ((0,12),(12,24),(24,36),(36,48),(48,64))]
        need(take("calibration","flat")==take("calibration","repeat")==oracle["image"](rects,[oracle["gray"](v)for v in (0,137,187,225,255)]),"exact actual calibration")
        marks.append(f"R96_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true")
        for n in ("legacy-unlit","radial-replaced","zero-replace"):
            a=take(n,"ordinary");bake=take(n,"baked");need(a==take(n,"ordinary-repeat"),"actual ordinary repeat "+n);oracle["chart"](n,a,bake)
            marks.append(f"R96_CHART mode={mode} name={n} gap=1024 actual_mapped=false")
        n="unbound-radial";a=take(n,"ordinary");bake=take(n,"baked");need(a==take(n,"ordinary-repeat"),"actual mixed ordinary repeat");oracle["group"](n,a,bake)
        marks.append(f"R96_GROUP mode={mode} name={n} gap=512 requests=2 actual_mapped=false reversed_exact=false")
    marks.append("R96_RADIAL_DIAGNOSTIC_TERMINAL full_modes=2 raw=28 ordinary_only=true")
    need([l for l in ls if l.startswith("R96_")]==marks and len(marks)==15,"exact chronological actual marker set")
    return data,marks,pre
def compare(proof):
    h,decoded=history()
    oraclepath=Path.cwd()/"scripts/r96-gpu-view-depth-fog/verify.py";need(R(read(oraclepath))==ORACLE,"exact frozen independent oracle")
    oracle=runpy.run_path(str(oraclepath),run_name="frozen_radial")
    a,am,asrc=actual(proof,"old",oracle);b,bm,bsrc=actual(proof,"current",oracle)
    need(am==bm,"exact same actual profile/limits and independent marker chronology")
    for n in ("archived","host-before","host-after","vulkaninfo","icd","package-versions","rustc","cargo","cpu","fetch","old-attach","current-attach","old-remove","current-remove"):
        need(read(proof/(n+".exit"))==read(proof/(n+"-tee.exit"))==b"0\n","actual same-host setup/process "+n)
    need(read(proof/"host-before.log")==read(proof/"host-after.log"),"one exact host/kernel/boot witness before and after")
    package=read(proof/"package-versions.log");need(b"mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5" in package,"actual exact software implementation version")
    rt=read(proof/"rustc.log");need(b"release: 1.101.0" in rt and b"commit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25" in rt,"exact Rust toolchain")
    vk=read(proof/"vulkaninfo.log");need(b"PHYSICAL_DEVICE_TYPE_CPU" in vk and b"llvmpipe (LLVM 20.1.2, 256 bits)" in vk,"actual software CPU Vulkan, not physical hardware")
    oldmap,newmap=(h["maps"][k]for k in ("archivedOld","archivedCurrentFailure"));stable=set(names())-set(h["changed14"])
    da={n:R(v)for n,v in a.items()};db={n:R(v)for n,v in b.items()}
    pair=[n for n in sorted(names())if a[n]!=b[n]]
    stable_diff=[n for n in sorted(stable)if a[n]!=decoded[oldmap[n]["sha256"]]or b[n]!=decoded[oldmap[n]["sha256"]]]
    cross={}
    for label,table in h["maps"].items():
        cross[label]={"oldExact":sum(a[n]==decoded[table[n]["sha256"]]for n in names()),"currentExact":sum(b[n]==decoded[table[n]["sha256"]]for n in names()),"oldChanged":[n for n in sorted(names())if a[n]!=decoded[table[n]["sha256"]]],"currentChanged":[n for n in sorted(names())if b[n]!=decoded[table[n]["sha256"]]]}
    result={"schema":"tria-r96-gpu-radial-same-host-diagnostic-v1","oldSource":asrc,"currentSource":bsrc,"hostWitness":R(read(proof/"host-before.log")),"oldRaw":da,"currentRaw":db,"sameHostExact":not pair,"sameHostChanged":pair,"knownStableChanged":stable_diff,"knownArchived14":h["changed14"],"archiveComparisons":cross,"sameHostMatchesEntireArchivedOld":da==db==oldmap,"sameHostMatchesEntireArchivedCurrentFailure":da==db==newmap,"markers":am,"oldAndCurrentOriginal":{"old":h["old"],"currentFailure":h["current"]},"diagnosticOnly":True,"fullCorrectedPassClaim":False,"causalClaim":False,"softwareVulkanOnly":True}
    print(E(result).decode(),end="",flush=True)
    need(not pair and not stable_diff,"same physical-host source pair must be 28/28 byte-identical and all14 cross-run stable controls literal")
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=tuple(SRC));p.add_argument("--worktree",type=Path);p.add_argument("--proof",type=Path);p.add_argument("--history",action="store_true");a=p.parse_args()
    if a.history:
        h,_=history();print("R96_RADIAL_ARCHIVED_ORIGINS_EXACT raw=28 each changed=14 prior_success_and_failure_distinct=true");return
    if a.source:need(a.worktree is not None,"require exact source worktree");print(E(source(a.source,a.worktree)).decode(),end="");return
    need(a.proof is not None,"require original diagnostic proof");compare(a.proof.resolve())
if __name__=="__main__":main()
