#!/usr/bin/env python3
"""Frozen independent R100 light-binding source/installed TAP admission."""
import argparse, hashlib, json, re, struct
from pathlib import Path

SOURCE_SHA="97705720d99ac0b4bfca9d77f91b9fc4a9f14e268ed670d592270dd7db10bf7f"
INSTALLED_SHA="0c069479d246586283692b8089cd9565b61a916040fe6f2b0dc4add4848ed225"
SOURCE_TYPE_SHA="9978452022975757880f5cff35f03edbada5e602f117be488dea8fb58a157521"
INSTALLED_TYPE_SHA="336f2a0ebde768ff640a704637aa87b98476d09c13d873f2bd14701db75d4459"
E=("CPU","GPU-capable CPU")
T=(
 "old co-located identity and authored shadow controls",
 "owned binding snapshots, exact authored f32 and raw single-call packet",
 "per-kind compaction, shadow insertion order, rejections and detach",
 "JSON re-adoption creates fresh free ids but keeps authored shadow settings",
 "binding remains readable through collapsed and overflowed world transforms",
 "strict public id, raw packet and lifecycle boundary",
)
TITLES=[f"{e}: {t}" for e in E for t in T]+[
 "GPU-capable CPU: old glTF light owner and special sun controls",
 "GPU-capable CPU: imported binding follows live source node, not model root or sun",
]
OLD_PASSES={1,7,13}

def unique(pairs):
 d={}
 for k,v in pairs:
  assert k not in d,k
  d[k]=v
 return d
def load(value):
 return json.loads(value,object_pairs_hook=unique,parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
def digest(b):
 return hashlib.sha256(b).hexdigest()
def f32(x):
 return struct.unpack("<f",struct.pack("<f",x))[0]
def ref(entry,case,**fields):
 return dict(entry=entry,case=case,**fields)
def expected(mode):
 rows=[]
 for entry in E:
  rows.append(ref(entry,"old",json="67fbbddae294fc434872c98d3e2c3981e0ad15d7abf085688e26c76b3b59c17d",
     ids=list(range(7)),nodes=[0,1],frame=0,indistinguishable=True,movementDistinct=True,removeDistinct=True))
  if mode=="green":
   raw=[[1,0,1,f32(.8),f32(.02)],[1,1,0,0,0],[1,1,0,0,0],[1,0,0,0,0],
        [0,0,1,f32(3.3),"-0"],[1,1,1,f32(.6),f32(.04)],[0,0,1,f32(.7),f32(.03)]]
   rows += [
    ref(entry,"identity",nodeZero=0,free=None,near=f32(3.3),bias="-0",calls=7,raw=raw),
    ref(entry,"compaction",retired=4,scopedShadows=True,failedEditsUnchanged=True,reparented=True,detached=True,oldSnapshot=True),
    ref(entry,"json",freshIds=list(range(7,14)),allFree=True,shadows=4,frame=0),
    ref(entry,"pose",collapsed=True,overflowIndependent=True,explicitDetach=True,frame=0),
    ref(entry,"boundary",invalidIds=17,hostileCoercions=0,rawPacketsRejected=36,syntheticHighId=True,staleNativeCalls=0,postReturnGuard=True),
   ]
 rows.append(ref(E[1],"old-model",json="ea1efe3b55329a26d7ec7692f7108f00b378c6ece461a994aa420735f36b1df2",
    nodes=[2,3,4],ids=[0,1,2],specialSun=True,escapedNode=True,lightsFalse=True,frame=0))
 if mode=="green":
  rows.append(ref(E[1],"model",sourceNodes=[2,3,4],regularIds=[0,1,2],specialSunExcluded=True,survivedReparent=True,removedNodeRetired=True,lightsFalse=True,frame=0))
 return rows

def validate(text, mode):
 """Accept only actual 14-case TAP; old red is absence-classified, never green."""
 assert mode in ("red","green")
 lines=text.splitlines()
 assert lines.count("TAP version 13")==lines.count("1..14")==1
 observed=re.findall(r"^(not ok|ok) (\d+) - (.+)$",text,re.M)
 assert len(observed)==14
 for i,(status,no,title) in enumerate(observed,1):
  assert int(no)==i and title==TITLES[i-1],(i,title)
  assert (status=="ok")==(mode=="green" or i in OLD_PASSES),(i,status)
  if status=="not ok":
   start=lines.index(f"not ok {i} - {title}")
   end=next((j for j in range(start+1,len(lines)) if lines[j].startswith("# Subtest:") or lines[j]=="1..14"),len(lines))
   diagnostic=lines[start:end]
   assert diagnostic.count("    R100_REQUIRED_SDK_API")==1
   assert diagnostic.count("  code: 'ERR_ASSERTION'")==1
   assert diagnostic.count("  expected: 'function'")==1 and diagnostic.count("  actual: 'undefined'")==1
 for k,v in dict(tests=14,suites=0,pass_=14 if mode=="green" else 3,fail=0 if mode=="green" else 11,cancelled=0,skipped=0,todo=0).items():
  k=k.removesuffix("_")
  assert [l for l in lines if l.startswith(f"# {k} ")]==[f"# {k} {v}"]
 prefix="# R100_LIGHT_BINDING "
 texts=[l.removeprefix(prefix) for l in lines if l.startswith(prefix)]
 rows=[load(v) for v in texts]
 assert rows==expected(mode),(rows,expected(mode))
 # JSON's numeric bool alias is forbidden by the exact canonical representation.
 assert json.dumps(rows,sort_keys=True,separators=(",",":"))==json.dumps(expected(mode),sort_keys=True,separators=(",",":"))
 return dict(mode=mode,tests=14,passes=14 if mode=="green" else 3,guardedRed=0 if mode=="green" else 11,
  rows=rows,markerSha256=digest("\n".join(texts).encode()),sourceFixtureSha256=SOURCE_SHA,
  installedFixtureSha256=INSTALLED_SHA,sourceTypeFixtureSha256=SOURCE_TYPE_SHA,installedTypeFixtureSha256=INSTALLED_TYPE_SHA)

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("mode",choices=["red","green"])
 parser.add_argument("source",type=Path);parser.add_argument("installed",type=Path)
 parser.add_argument("--source-exit",type=int,required=True);parser.add_argument("--installed-exit",type=int,required=True)
 args=parser.parse_args()
 code=0 if args.mode=="green" else 1
 assert args.source_exit==args.installed_exit==code
 a,b=[validate(p.read_text(),args.mode) for p in [args.source,args.installed]]
 assert a==b
 a["sourceTapSha256"]=digest(args.source.read_bytes())
 a["installedTapSha256"]=digest(args.installed.read_bytes())
 print(json.dumps(a,indent=2))
if __name__=="__main__":main()

