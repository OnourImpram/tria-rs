#!/usr/bin/env python3
"""Fail-closed exact old/corrected R77 PLY export fixture classifier."""
import argparse,hashlib,json,math,re
from pathlib import Path
ENTRIES=["CPU","GPU-capable CPU"]
TITLES=["R77 existing ordinary PLY import, local scene and range reference","R77 explicit local owned export, range edit and retirement","R77 triangle/point/color exact cap and raw parity","R77 malformed caps, stale IDs and lossy stream denials"]
SENTINEL="R77_PLY_EXPORT_REQUIRED"
CONTROL="r77_ply_export_native_legacy_exact_and_edit_control"
NEW=["r77_ply_export_native_owned_exact_local_and_range","r77_ply_export_native_loss_and_domain_denials_are_atomic","r77_ply_export_native_bounded_record_counts_precede_output"]
DEN="R77_PLY_EXPORT_NATIVE corrected=denials loss=17 domain=5 unchanged=true all_streams=true no_id_consumed=true"
COUNT="R77_PLY_EXPORT_NATIVE corrected=records vertex_count=250001 index_count=750003 unchanged=true"
def req(ok,m):
 if not ok:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def uniq(pairs):
 d={}
 for k,v in pairs:req(k not in d,"duplicate JSON key");d[k]=v
 return d
def parse(b):return json.loads(b,object_pairs_hook=uniq)
def hexhash(v):return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def result(raw,rc,classification,**extra):
 return dict(rawBytes=len(raw),rawSha256=sha(raw),rc=rc,classification=classification,**extra)
def native_compile(raw,err,rc):
 req(rc==101,"actual Cargo missing API exit")
 rows=[parse(s) for s in raw.decode().splitlines()]
 req(rows and rows[-1]=={"reason":"build-finished","success":False},"actual build terminal")
 errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
 coded=[r for r in errors if r["code"] is not None];extra=[r for r in errors if r["code"] is None]
 req(len(coded)==1 and (not extra or len(extra)==1 and extra[0]["message"] in ("aborting due to 1 previous error","aborting due to previous error")),"only one coded error")
 m=coded[0];p=[s for s in m["spans"] if s["is_primary"]]
 req(m["code"]["code"]=="E0599" and "no method named `export_geometry_ply`" in m["message"] and "TriaEngine" in m["message"] and len(p)==1 and p[0]["file_name"].replace("\\","/").endswith("src/geometry/r77_ply_export_tests.rs") and p[0]["line_start"]==p[0]["line_end"]==8,"exact missing raw method at desired fixture")
 req("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no other Cargo stderr")
 return result(raw,rc,"confirmed_guarded_red",diagnostics=[dict(code="E0599",file=p[0]["file_name"],line=8,message=m["message"])])
def native(raw,err,rc,mode,oracle,prior=None):
 req(rc==0 and not re.search(r"(?m)^error(?:\[|:)",err.decode()),"actual native success")
 s=raw.decode();names=[CONTROL]+(NEW if mode=="corrected" else [])
 req(re.findall(r"^running (\d+) tests?$",s,re.M)==[str(len(names))],"exact running count")
 req(sorted(n.split("::")[-1] for n in re.findall(r"^test (\S+) \.\.\. ok$",s,re.M))==sorted(names),"exact native names")
 req(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact complete terminal")
 rows=re.findall(r"^R77_PLY_EXPORT_NATIVE [^\n]+$",s,re.M);c=next((r for r in rows if r.startswith("R77_PLY_EXPORT_NATIVE control=")),"")
 fields=r"tri=(\d+) point=(\d+) edited=(\d+) colors=(\d+) other=(\d+) rgba=([0-9a-f]{16}) depth=(\d+) glb=(\d+)"
 m=re.fullmatch("R77_PLY_EXPORT_NATIVE control=legacy "+fields+" legacy_loss=true line_reject=true",c)
 req(m and [int(v) for v in m.groups()[:3]]==[oracle["wire"][x]["fnv"] for x in ("triangle","point","edited")] and 0<int(m[4])<2**64 and 0<int(m[5])<2**64 and m[4]!=m[5] and 0<int(m[7])<=7680 and int(m[8])>20,"actual original wire FNV, distinct color streams, nonblank scene")
 if mode=="old":req(rows==[c],"only old native healthy control")
 else:
  req(prior and prior["classification"]=="old_healthy_control" and prior["controls"]==[c],"exact admitted old marker")
  a=next((r for r in rows if r.startswith("R77_PLY_EXPORT_NATIVE corrected=owned ")),"")
  n=re.fullmatch("R77_PLY_EXPORT_NATIVE corrected=owned "+fields+" local=true immutable=true",a)
  req(n and n.groups()==m.groups() and sorted(rows)==sorted([c,a,DEN,COUNT]),"all actual corrected raw bytes/frame equal retained old and exact denials/record caps")
 return result(raw,rc,"old_healthy_control" if mode=="old" else "no_gap_observed",passed=len(names),names=names,controls=[c],markers=sorted(rows))
def node(raw,err,rc,mode,oracle,prior=None):
 req(not err,"no unexpected Node stderr");s=raw.decode();lines=s.splitlines();red=mode=="old";yes=2 if red else 8
 req(rc==(1 if red else 0) and lines[0]=="TAP version 13" and lines.count("1..8")==1,"exact TAP exit")
 for k,v in (("tests",8),("suites",0),("pass",yes),("fail",8-yes),("cancelled",0),("skipped",0),("todo",0)):
  req(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
 names=[("not ok" if red and j else "ok",str(i*4+j+1),f"{entry}: {title}") for i,entry in enumerate(ENTRIES) for j,title in enumerate(TITLES)]
 req(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==names,"exact actual names/order")
 blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
 req(len(blocks)==8-yes,"exact failure inventory")
 for b in blocks:
  l=b.splitlines();req(l.count("  failureType: 'testCodeFailure'")==l.count("  code: 'ERR_ASSERTION'")==l.count("  name: 'AssertionError'")==1 and [x for x in l if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole deliberate absent capability sentinel")
 rows=[parse(x.removeprefix("# R77_PLY_EXPORT_WEB ")) for x in lines if x.startswith("# R77_PLY_EXPORT_WEB ")]
 req(len(rows)==8,"all eight marker rows");controls=[]
 for i,entry in enumerate(ENTRIES):
  c,a,w,d=rows[4*i:4*i+4];gold=c.get("gold")
  req(isinstance(gold,dict) and set(gold)==set(oracle["gold"])|{"rgba","rgbaBytes","glb","glbBytes"} and all(gold[k]==v for k,v in oracle["gold"].items()) and hexhash(gold["rgba"]) and hexhash(gold["glb"]) and gold["rgbaBytes"]==96*80*4 and isinstance(gold["glbBytes"],int) and gold["glbBytes"]>20,"exact literal bytes and complete actual reference frame/GLB")
  updated=c.get("updatedGlb")
  req(hexhash(updated) and updated!=gold["glb"] and c==dict(entry=entry,case="legacy-control",gold=gold,updatedGlb=updated,priorReadImport=True,rangeExact=True,cloneIndependent=True),"actual independent healthy import/range control");controls.append(c)
  if red:
   for row,k in zip((a,w,d),("owned","wire","denials")):
    req(row==dict(entry=entry,case=k+"-absent",gold=gold,types=["undefined","undefined"],unchanged=True),"exact absent API marker")
  else:
   req(a==dict(entry=entry,case="owned",gold=gold,exactWire=True,local=True,independent=True,rangeExact=True,retiredCopy=True,noRender=True),"exact owned output and local edit proof")
   color,other=w.get("color"),w.get("other")
   req(hexhash(color) and hexhash(other) and color!=other and w==dict(entry=entry,case="wire",gold=gold,color=color,other=other,rawExact=True,exactCaps=True,reimport=True,noMutation=True),"exact raw parity/semantic colors/caps")
   req(d==dict(entry=entry,case="denials",gold=gold,invalidJs=12,disposalRawCalls=0,nativeDenials=14,unchanged=True,noIdConsumed=True),"exact malformed/loss/native/ownership denials")
 if not red:req(prior and prior["classification"]=="confirmed_guarded_red" and prior["controls"]==controls,"exact admitted old Web controls")
 return result(raw,rc,"confirmed_guarded_red" if red else "no_gap_observed",tests=8,positive=yes,guardedRed=8-yes,controls=controls,witnesses=rows)
def types(raw,err,rc,mode):
 req(not err,"no TS stderr")
 if mode=="corrected":
  req(rc==0 and not raw,"corrected strict declarations");return result(raw,rc,"no_gap_observed",diagnostics=[])
 req(rc in (1,2),"old missing declaration exit")
 pat=re.compile(r"(?:.*[/\\])?r77-ply-export\.types\.ts\((\d+),(\d+)\): error TS(\d+): (.+)")
 matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
 req(len(matches)==2 and all(matches),"exact two old missing declarations")
 want=[(int(m[1]),int(m[2]),m[3],m[4]) for m in matches]
 req(sorted(x[0] for x in want)==[4,5] and all(x[2]=="2339" and x[3]=="Property 'exportPly' does not exist on type 'Geometries'." for x in want),"sole missing typed method")
 return result(raw,rc,"confirmed_guarded_red",diagnostics=want)
def official(raw,err,rc,oracle,oraclebytes,samples):
 req(rc==0 and not err,"actual valid official exporter/loader exit")
 d=parse(raw);req(d["classification"]=="genuine official r188 identity ordinary PLY" and d["scope"]==oracle["scope"] and d["revision"]=="188" and d["oracleSha256"]==sha(oraclebytes),"exact official scope")
 req(len(d["rows"])==4 and samples is not None,"all four actual authored official outputs")
 lengths=[364,460,241,337]
 hashes=["8eb7cdca7d58a894193dc2b76eff20f8bc42f7331da3b0eb9236c4e01a3c41b0","af0eaa16dba3cf28ddee108ab160944ee18ccc78a8cc5c54114fb6a6271171c1","b622dcbf8ad8e9a1d54cc63ab39fed28982c80e6df2a544412b563ad9c71d9fd","be117a067ac5d4e370bc4f4fa3aa6e07c34a2f6e147279755cd560069a7219c9"]
 for i,row in enumerate(d["rows"]):
  point=i>=2;color=i%2==1;name=("point" if point else "triangle")+("-rgb" if color else "-plain");b=(samples/("r188-"+name+".ply")).read_bytes()
  req(row==dict(name=name,positions=oracle["positions"],normals=oracle["normals"],fileUv=[] if point else oracle["fileUv"],rgb=oracle["rgb"] if color else [],indices=[] if point else oracle["indices"],bytes=lengths[i],sha256=hashes[i],loaderExact=True) and len(b)==lengths[i] and sha(b)==hashes[i],"actual exact four scoped official semantic/wire samples")
 return result(raw,rc,"official_reference_exact",rows=4,witnesses=d["rows"])
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--kind",choices=["native-compile","native","node","types","official"],required=True);p.add_argument("--mode",choices=["old","corrected"],required=True)
 for k in ("stdout","stderr","exit","oracle","prior","out","samples"):p.add_argument("--"+k,type=Path,required=k not in ("prior","samples"))
 a=p.parse_args();raw=a.stdout.read_bytes();err=a.stderr.read_bytes();ex=a.exit.read_bytes();rc=int(ex);req(ex==f"{rc}\n".encode(),"actual exit wire");ob=a.oracle.read_bytes();o=parse(ob);prior=parse(a.prior.read_bytes()) if a.prior else None
 d=native_compile(raw,err,rc) if a.kind=="native-compile" else native(raw,err,rc,a.mode,o,prior) if a.kind=="native" else node(raw,err,rc,a.mode,o,prior) if a.kind=="node" else types(raw,err,rc,a.mode) if a.kind=="types" else official(raw,err,rc,o,ob,a.samples)
 d.update(stderrBytes=len(err),stderrSha256=sha(err),exitSha256=sha(ex),oracleSha256=sha(ob));a.out.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
