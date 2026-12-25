#!/usr/bin/env python3
"""Verify immutable actual R40 corrected-v1 renderer/asset diagnostics.

Original mode verifies provider ZIP hashes and CRCs. Split mode verifies the
same raw members reconstructed losslessly from the text-only repository
evidence, not a ZIP container. Both modes replay the original pure classifiers
on immutable raw logs; neither executes Cargo, a compiler or a renderer.
"""
import hashlib, json, re, stat, subprocess, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath

BASE="1f5a977e8ba2483683a30eb0477fcaf36140da16"
SOURCE="3e4497620c6d8baa21d9a3b6942c5156c993fb45"
TREE="eaac6c88f90c4159f94ac5be26b8586b26fe5dde"
PARENT="5060469085c23c2f6dc7837f748bd9cce11c2cad"
HELPER="165f32de07ae485e5b6243abe89110f9707e742a"
HELPER_TREE="3faf51231c67e48aa1cb07dd7e3409fe89170d3e"
HELPER_SHA="6f90bf1dfa0bd219bad4c9bf59b6a9b569e6568a4c109101f92719eaa9a1a5a6"
HELPER_BLOB="8a83fa98c7f1a79148f4d65a5555f66b663b4d9c"
RUN=51713616505
GUARD_DIR="docs/evidence/r40-native-render-assets-baselines/assets/"
RENDER_GUARD="scripts/verify-r40-orthographic-transparency.py"
RENDER_SHA="bb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e"
ASSET_SHA="ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972"
SHARED=("source.txt","source-paths.txt","source-pins.tsv","helper-paths.txt","launch-head.txt","toolchain.txt")
PROVIDERS={
 "cpu":{"job":159863334246,"artifact":17819578622,"bytes":24863,"sha256":"8d24d1df0e243aee380ec0052781fd6a9026603e636593b7a259394edd28cda5","entries":19,"wrapper":"failure","name":"tria-r40-render-cpu-corrected"},
 "gpu":{"job":159863334497,"artifact":17819804661,"bytes":40251,"sha256":"eadc59609e7f04f0e78faa23d03400c1a8f6121c6476bb53f8358e669f3de50c","entries":30,"wrapper":"failure","name":"tria-r40-render-gpu-corrected"},
 "assets":{"job":159863334210,"artifact":17820342779,"bytes":26340,"sha256":"5c1c6e9c186acdb427975c4c3a1da0157b67bcf35194716acd47607b5acfa593","entries":19,"wrapper":"success","name":"tria-r40-assets-corrected"},
}
EXITS={"cpu":{"all-lib":0,"r32-cpu":0,"renderer":0,"strict-clippy":0,"strict-fmt":1},
       "gpu":{"all-lib":0,"dual-uv-gpu":0,"r32-cache":0,"r32-gpu":0,"renderer":0,"shader-es300":0,"strict-clippy":0,"strict-fmt":1,"temporal-native":0},
       "assets":{"assets":0,"no-assets":0,"prior-gltf":0,"raw-host":0}}
NATIVE={"cpu":{"all-lib":(99,0,0),"r32-cpu":(1,0,2),"renderer":(1,0,1)},
        "gpu":{"all-lib":(46,16,0),"dual-uv-gpu":(1,0,0),"r32-cache":(1,0,2),"r32-gpu":(1,0,2),"renderer":(1,0,1),"shader-es300":(7,0,0),"temporal-native":(1,0,61)},
        "assets":{"assets":(14,0,0),"no-assets":(0,0,0),"prior-gltf":(6,0,0),"raw-host":(70,0,0)}}
EXTRA={"cpu":{"backend.txt","classification.json"},
       "gpu":{"backend.txt","classification.json","vulkan-icd.json","vulkan-icd.sha256","vulkan-packages.log"},
       "assets":{"asset-guard.py","classification.json","guard-self-test.json","raw-host-regression.json"}}
NEW_RAW={"engine_tests::r40_secondary_uv_view_survives_raw_texture_and_geometry_updates",
         "tests::temporal_owner_only_commits_submitted_engines","tests::temporal_owner_is_move_stable_and_does_not_keep_engine_alive"}

def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(("blob %d\0"%len(b)).encode()+b).hexdigest()
def inv(b):return {"bytes":len(b),"sha256":sha(b),"blob":blob(b)}
def safe(n):
 p=PurePosixPath(n)
 return p.as_posix()==n and not p.is_absolute() and ".." not in p.parts and not any(c in n for c in "\\\r\n\t\0")
def expected(scope):
 return set(SHARED)|EXTRA[scope]|{base+suffix for base in EXITS[scope] for suffix in (".log",".exit")}|{"SHA256SUMS"}
def validate_members(scope,files):
 assert len(files)==PROVIDERS[scope]["entries"] and set(files)==expected(scope),(scope,len(files),set(files)^expected(scope))
 pairs=[(n.removeprefix("./"),h)for h,n in (line.split("  ",1)for line in files["SHA256SUMS"].decode().splitlines())]
 assert len(pairs)==len(dict(pairs))==len(files)-1 and set(dict(pairs))==set(files)-{"SHA256SUMS"}
 assert all(re.fullmatch(r"[0-9a-f]{64}",h) and sha(files[n])==h for n,h in pairs)
 for name,rc in EXITS[scope].items():assert files[name+".exit"]==f"{rc}\n".encode()
 return files
def read_zip(path,scope):
 b=path.read_bytes();v=PROVIDERS[scope]
 assert len(b)==v["bytes"] and sha(b)==v["sha256"]
 with zipfile.ZipFile(path) as z:
  names=z.namelist()
  assert len(names)==len(set(names))==len({n.casefold()for n in names})==v["entries"]
  assert z.testzip() is None and all(safe(n) and len(PurePosixPath(n).parts)==1 and not z.getinfo(n).is_dir()and stat.S_IFMT(z.getinfo(n).external_attr>>16)in(0,stat.S_IFREG)for n in names)
  return validate_members(scope,{n:z.read(n)for n in names})
def read_split(root,git):
 mapping=json.loads((root/"member-storage.json").read_text())
 assert set(mapping)==set(PROVIDERS)
 out={}
 for scope,rows in mapping.items():
  files={}
  for n,v in rows.items():
   assert safe(n) and safe(v["path"])
   if v["encoding"]=="git":
    assert v["path"]==GUARD_DIR+n and n in {"asset-guard.py","guard-self-test.json"}
    b=git("show",SOURCE+":"+v["path"])
   elif v["encoding"]=="utf8-json":
    raw=json.loads((root/v["path"]).read_text());assert set(raw)=={"encoding","text"} and raw["encoding"]=="utf-8"
    b=raw["text"].encode()
   else:
    assert v["encoding"]=="verbatim";b=(root/v["path"]).read_bytes()
   assert inv(b)==v["raw"];files[n]=b
  out[scope]=validate_members(scope,files)
 return out

def audit(repo,helper,files,original):
 git=lambda *args:subprocess.check_output(["git","-C",str(repo),*args])
 assert git("cat-file","-p",SOURCE).decode().splitlines()[:2]==["tree "+TREE,"parent "+PARENT]
 w=helper.read_bytes();assert len(w)==129026 and sha(w)==HELPER_SHA and blob(w)==HELPER_BLOB
 import yaml
 y=yaml.safe_load(w)
 asset_run=next(step["run"]for step in y["jobs"]["assets"]["steps"]if "<<'ASSET_GUARD'\n"in step.get("run",""))
 a,b=asset_run.split("<<'ASSET_GUARD'\n",1);asset_guard=b.split("\nASSET_GUARD\n",1)[0].encode()+b"\n"
 assert len(asset_guard)==13315 and sha(asset_guard)==ASSET_SHA and asset_guard==files["assets"]["asset-guard.py"]
 assert asset_guard==git("show",SOURCE+":"+GUARD_DIR+"asset-guard.py")
 renderer=git("show",SOURCE+":"+RENDER_GUARD);assert len(renderer)==11507 and sha(renderer)==RENDER_SHA
 ss=files["cpu"];assert all(all(v[n]==ss[n]for n in SHARED)for v in files.values())
 assert ss["source.txt"].decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,TREE,PARENT]
 assert ss["launch-head.txt"]==(HELPER+"\n").encode()
 assert ss["helper-paths.txt"].decode().splitlines()==[".github/workflows/ci.yml",".github/workflows/r40-corrected-native.yml"]
 paths=git("diff","--name-only",BASE,SOURCE).decode().splitlines()
 pins=[x.split("\t")for x in ss["source-pins.tsv"].decode().splitlines()]
 assert len(pins)==147 and [p[4]for p in pins]==paths==ss["source-paths.txt"].decode().splitlines()
 for mode,git_blob,digest,size,path in pins:
  assert git("ls-tree",SOURCE,"--",path).decode().strip()==f"{mode} blob {git_blob}\t{path}"
  raw=git("show",SOURCE+":"+path);assert mode=="100644" and inv(raw)=={"bytes":int(size),"sha256":digest,"blob":git_blob}
 out={}
 with tempfile.TemporaryDirectory(prefix="tria-r40-corrected-v1-audit-")as tmp:
  root=Path(tmp);rg=root/"renderer.py";rg.write_bytes(renderer);ag=root/"asset-guard.py";ag.write_bytes(asset_guard)
  selftest=subprocess.run([sys.executable,"-B",str(ag),"--self-test"],capture_output=True,check=True)
  assert selftest.stderr==b"" and selftest.stdout==files["assets"]["guard-self-test.json"]==git("show",SOURCE+":"+GUARD_DIR+"guard-self-test.json")
  for scope,v in files.items():
   sub=root/scope;sub.mkdir()
   for n,raw in v.items():(sub/n).write_bytes(raw)
   if scope=="assets":
    p=subprocess.run([sys.executable,"-B",str(ag),str(sub/"assets.log"),str(sub/"assets.exit")],capture_output=True,check=True)
    assert p.stderr==b"" and p.stdout==v["classification.json"]
    rec=json.loads(p.stdout);assert rec["status"]=="observed_no_gap" and rec["exit"]==0 and len(rec["rows"])==14 and all(r[1]=="ok"for r in rec["rows"])
   else:
    receipt=sub/"replayed.json";p=subprocess.run([sys.executable,"-B",str(rg),scope,str(sub/"renderer.log"),"0",str(receipt)],capture_output=True,check=True)
    assert p.stderr==b"" and receipt.read_bytes()==v["classification.json"]
    rec=json.loads(receipt.read_bytes());assert rec["status"]=="confirmed_no_gap" and rec["cargo_exit"]==0 and rec["differing"]==0
    assert (rec["witnesses"],rec["controls"],len(rec["adapters"]))=={"cpu":(6,16,0),"gpu":(12,42,3)}[scope]
   summaries={}
   for name,(count,ignored,filtered)in NATIVE[scope].items():
    text=v[name+".log"].decode()
    rows=re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",text)
    assert rows==[(str(count),"0",str(ignored),"0",str(filtered))] and "test result: FAILED"not in text and "panicked at"not in text,(scope,name,rows)
    summaries[name]={"passed":count,"ignored":ignored,"filtered":filtered}
   if scope=="assets":
    names=re.findall(r"(?m)^test (\S+) \.\.\. ok$",v["raw-host.log"].decode())
    assert len(names)==len(set(names))==70 and NEW_RAW<=set(names)
    assert json.loads(v["raw-host-regression.json"])=={"noAssetsFixture":0,"hostFull":70,"newExactNames":3}
   else:
    fmt=v["strict-fmt.log"].decode()
    assert EXITS[scope]["strict-fmt"]==1 and re.search(r"(?m)^Diff in ",fmt)
   if scope=="gpu":
    log=v["dual-uv-gpu.log"].decode()
    norm=re.findall(r"R40_DUAL_UV_GPU (WebGpuFull samples=[14]|WebGl2Downlevel samples=1) primary=([01]) ao=(true|false) emissive=(true|false) differing=(\d+) separation=(\d+)",log)
    clip=re.findall(r"R40_DUAL_UV_GPU_CLIP (WebGpuFull samples=[14]|WebGl2Downlevel samples=1) primary=([01]) differing=(\d+) separation=(\d+)",log)
    modes={"WebGpuFull samples=1","WebGpuFull samples=4","WebGl2Downlevel samples=1"}
    assert len(norm)==18 and {(m,p,a,e)for m,p,a,e,d,s in norm}=={(m,p,a,e)for m in modes for p in "01" for a,e in [("true","false"),("false","true"),("true","true")]}
    assert len(clip)==6 and {(m,p)for m,p,d,s in clip}=={(m,p)for m in modes for p in "01"}
    assert all(int(d)==0 and int(s)>0 for *_,d,s in norm+clip)
    assert log.count("R40_DUAL_UV_GPU_ADAPTER ")==3 and log.count("R40_DUAL_UV_GPU_SUMMARY modes=3 constant=18 clipped=6")==1
    assert "temporal_owner_mask_preserves_history_on_portable_rejection" in v["temporal-native.log"].decode()
   out[scope]={"provider":PROVIDERS[scope],"manifestSha256":sha(v["SHA256SUMS"]),"members":len(v),"replayedGuardSha256":sha(v["classification.json"]),"observedStatus":rec["status"],"actualExits":EXITS[scope],"nativeSummaries":summaries}
 return {"scope":"Actual corrected-v1 originals; only independent receipt replay performed here. No new product runtime, no formatter success claimed for renderer.", "archiveCRCAndOuterVerified":original,"source":SOURCE,"tree":TREE,"helper":HELPER,"helperWorkflowSha256":HELPER_SHA,"run":RUN,"sourcePins":147,"sharedMemberCopies":len(SHARED),"lanes":out}

def main(argv):
 assert len(argv) in (5,7),"usage: audit.py REPO HELPER_YAML split EVIDENCE_DIR | audit.py REPO HELPER_YAML original CPU_ZIP GPU_ZIP ASSETS_ZIP"
 repo=Path(argv[1]).resolve();helper=Path(argv[2]).resolve();mode=argv[3]
 git=lambda *args:subprocess.check_output(["git","-C",str(repo),*args])
 if mode=="original":
  assert len(argv)==7;files={k:read_zip(Path(p),k)for k,p in zip(PROVIDERS,argv[4:],strict=True)}
 else:
  assert mode=="split" and len(argv)==5;files=read_split(Path(argv[4]).resolve(),git)
 print(json.dumps(audit(repo,helper,files,mode=="original"),indent=2))

if __name__=="__main__":main(sys.argv)
