#!/usr/bin/env python3
"""Verify immutable actual R40 corrected-v2 renderer/asset diagnostics.

Original mode verifies provider ZIP hashes and CRCs. Split mode verifies the
same raw members reconstructed losslessly from the text-only repository
evidence, not a ZIP container. Both modes replay the original pure classifiers
on immutable raw logs; neither executes Cargo, a compiler or a renderer.
"""
import hashlib, json, re, stat, subprocess, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath

BASE="1f5a977e8ba2483683a30eb0477fcaf36140da16"
SOURCE="42b72ee86f9f196d18907980d4de66056026e03c"
TREE="f959b0595333e811af9968dfc07052afda35e2da"
PARENT="a9084e2a67371c96db82b94ed9f1f677ff85f446"
HELPER="b99a58a61ed480d16ed3ede34c529710cc3cd140"
HELPER_TREE="2a55a2c6b9821088d92bd0ca94ae822322b9b186"
HELPER_SHA="8cf30aae6ea7b60aa73b63a04bc0b8dd5a64ea0c280e98c614d86c3ad6f91766"
HELPER_BLOB="7801c78b7796dcca1ff1e9fefdfed906ef267318"
RUN=51714472164
GUARD_DIR="docs/evidence/r40-native-render-assets-baselines/assets/"
RENDER_GUARD="scripts/verify-r40-orthographic-transparency.py"
RENDER_SHA="bb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e"
ASSET_SHA="ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972"
SHARED=("source.txt","source-paths.txt","source-pins.tsv","helper-paths.txt","launch-head.txt","toolchain.txt")
PROVIDERS={
 "cpu":{"job":159866082057,"artifact":17820402182,"bytes":25306,"sha256":"f192f0ab8882617c5925fd03e7dc0467e22b8ec6ab3655c8aef71c1df039e52d","entries":20,"wrapper":"success","name":"tria-r40-render-cpu-corrected"},
 "gpu":{"job":159866082046,"artifact":17820677845,"bytes":31927,"sha256":"932b2c930397eb8b24ada64866a212f0ef7cba04de48e0a5826fc174c9906cca","entries":31,"wrapper":"success","name":"tria-r40-render-gpu-corrected"},
 "assets":{"job":159866082051,"artifact":17819434890,"bytes":27919,"sha256":"4684958e50e69fa365e28ffa90d1dcf308a7283bc08baf5ab237328af2e1db3a","entries":19,"wrapper":"success","name":"tria-r40-assets-corrected"},
}
EXITS={"cpu":{"all-lib":0,"r32-cpu":0,"renderer":0,"strict-clippy":0,"strict-fmt":0},
       "gpu":{"all-lib":0,"dual-uv-gpu":0,"r32-cache":0,"r32-gpu":0,"renderer":0,"shader-es300":0,"strict-clippy":0,"strict-fmt":0,"temporal-native":0},
       "assets":{"assets":0,"no-assets":0,"prior-gltf":0,"raw-host":0}}
NATIVE={"cpu":{"all-lib":(99,0,0),"r32-cpu":(1,0,2),"renderer":(1,0,1)},
        "gpu":{"all-lib":(46,16,0),"dual-uv-gpu":(1,0,0),"r32-cache":(1,0,2),"r32-gpu":(1,0,2),"renderer":(1,0,1),"shader-es300":(7,0,0),"temporal-native":(1,0,61)},
        "assets":{"assets":(14,0,0),"no-assets":(0,0,0),"prior-gltf":(6,0,0),"raw-host":(70,0,0)}}
EXTRA={"cpu":{"backend.txt","classification.json","full-render-regression.json"},
       "gpu":{"backend.txt","classification.json","full-render-regression.json","vulkan-icd.json","vulkan-icd.sha256","vulkan-packages.log"},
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
 w=helper.read_bytes();assert len(w)==140356 and sha(w)==HELPER_SHA and blob(w)==HELPER_BLOB
 import yaml
 y=yaml.safe_load(w)
 asset_run=next(step["run"]for step in y["jobs"]["assets"]["steps"]if "<<'ASSET_GUARD'\n"in step.get("run",""))
 a,b=asset_run.split("<<'ASSET_GUARD'\n",1);asset_guard=b.split("\nASSET_GUARD\n",1)[0].encode()+b"\n"
 assert len(asset_guard)==13315 and sha(asset_guard)==ASSET_SHA and asset_guard==files["assets"]["asset-guard.py"]
 full_step=next(step["run"]for step in y["jobs"]["renderer"]["steps"]if step.get("name","").startswith("Full exact renderer"))
 full_wrapper=re.search(r"<<'PY'\n(.*?)\nPY\n",full_step,re.S).group(1)+"\n"
 assert sha(full_wrapper.encode())=="bf9c54ac615d2172860fb0e907047bac4b0648605b384ede2990720bd05bca12"
 assert asset_guard==git("show",SOURCE+":"+GUARD_DIR+"asset-guard.py")
 renderer=git("show",SOURCE+":"+RENDER_GUARD);assert len(renderer)==11507 and sha(renderer)==RENDER_SHA
 ss=files["cpu"];assert all(all(v[n]==ss[n]for n in SHARED)for v in files.values())
 assert ss["source.txt"].decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,TREE,PARENT]
 assert ss["launch-head.txt"]==(HELPER+"\n").encode()
 assert ss["helper-paths.txt"].decode().splitlines()==[".github/workflows/ci.yml",".github/workflows/r40-corrected-native-v2.yml"]
 paths=git("diff","--name-only",BASE,SOURCE).decode().splitlines()
 pins=[x.split("\t")for x in ss["source-pins.tsv"].decode().splitlines()]
 assert len(pins)==167 and [p[4]for p in pins]==paths==ss["source-paths.txt"].decode().splitlines()
 for mode,git_blob,digest,size,path in pins:
  assert git("ls-tree",SOURCE,"--",path).decode().strip()==f"{mode} blob {git_blob}\t{path}"
  raw=git("show",SOURCE+":"+path);assert mode=="100644" and inv(raw)=={"bytes":int(size),"sha256":digest,"blob":git_blob}
 out={}
 with tempfile.TemporaryDirectory(prefix="tria-r40-corrected-v2-audit-")as tmp:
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
    assert EXITS[scope]["strict-fmt"]==0 and v["strict-fmt.log"]==b""
    replay=subprocess.run([sys.executable,"-B","-c",full_wrapper,scope,str(sub)],capture_output=True,check=True,cwd=repo)
    assert (sub/"full-render-regression.json").read_bytes()==v["full-render-regression.json"]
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
   out[scope]={"provider":PROVIDERS[scope],"manifestSha256":sha(v["SHA256SUMS"]),"members":len(v),"replayedGuardSha256":sha(v["classification.json"]),"fullRegressionReceiptSha256":sha(v["full-render-regression.json"])if scope!="assets"else None,"observedStatus":rec["status"],"actualExits":EXITS[scope],"nativeSummaries":summaries}
 return {"scope":"Actual corrected-v2 originals; only independent receipt replay performed here. No new product runtime; actual strict renderer and asset wrappers succeeded.", "archiveCRCAndOuterVerified":original,"source":SOURCE,"tree":TREE,"helper":HELPER,"helperWorkflowSha256":HELPER_SHA,"run":RUN,"sourcePins":167,"sharedMemberCopies":len(SHARED),"lanes":out}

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
