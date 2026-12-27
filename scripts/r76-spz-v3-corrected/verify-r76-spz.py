#!/usr/bin/env python3
"""Fail-closed old/corrected R76 SPZ test-first raw classifier."""
import argparse,hashlib,json,re,math
from pathlib import Path
ENTRIES=["CPU","GPU-capable CPU"]
TITLES=["prior native PLY and packed cloud controls","SPZ v3 copied metadata and exact complete CPU projection","SPZ v3 denials are atomic and bounded before glue","SPZ v3 exact local view, ownership, disposal and camera boundary"]
SENTINEL="R76_EXPECTED_MISSING_WEB_SPZ_V3"
CONTROL="r76_spz_native_prior_parser_and_ply_packed_controls"
NEW=["r76_spz_native_new_adoption_metadata_and_complete_projection","r76_spz_native_new_atomic_denials_and_perspective_boundary"]
DEN="R76_SPZ_NATIVE desired=denials malformed=12 caps=4 atomic=true prior_ply_exact=true restored=true ortho_boundary=true retirement=true"
def req(ok,m):
 if not ok:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def uniq(pairs):
 d={}
 for k,v in pairs:req(k not in d,"duplicate JSON key");d[k]=v
 return d
def parse(b):return json.loads(b,object_pairs_hook=uniq)
def hexs(items,count,length):
 return isinstance(items,list) and len(items)==count and all(isinstance(v,str) and re.fullmatch(r"[0-9a-f]{"+str(length)+"}",v) for v in items)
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
 req(m["code"]["code"]=="E0599" and "no method named `load_splats_spz_v3`" in m["message"] and "TriaEngine" in m["message"] and len(p)==1 and p[0]["file_name"].replace("\\","/").endswith("src/r76_spz_tests.rs") and p[0]["line_start"]==p[0]["line_end"]==7,"exact missing raw method at desired fixture")
 req("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no other Cargo stderr")
 return result(raw,rc,"confirmed_guarded_red",diagnostics=[dict(code="E0599",file=p[0]["file_name"],line=7,message=m["message"])])
def native(raw,err,rc,mode,prior=None):
 req(rc==0 and not re.search(r"(?m)^error(?:\[|:)",err.decode()),"actual native success")
 s=raw.decode();names=[CONTROL]+(NEW if mode=="corrected" else [])
 req(re.findall(r"^running (\d+) tests?$",s,re.M)==[str(len(names))],"exact running count")
 req(sorted(n.split("::")[-1] for n in re.findall(r"^test (\S+) \.\.\. ok$",s,re.M))==sorted(names),"exact native names")
 req(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact complete terminal")
 rows=re.findall(r"^R76_SPZ_NATIVE [^\n]+$",s,re.M)
 control=next((r for r in rows if r.startswith("R76_SPZ_NATIVE control=")),"")
 m=re.fullmatch(r"R76_SPZ_NATIVE control=prior degrees=4 antialias_flags=2 views=2 ply_atomic=true packed=true hashes=\[(.*)\]",control)
 req(m and hexs(m[1].split(", "),8,16),"actual prior 8 view/degree hashes")
 if mode=="old":req(rows==[control],"only old native healthy control")
 else:
  req(prior and prior["classification"]=="old_healthy_control" and prior["controls"]==[control],"exact admitted old marker")
  a=next((r for r in rows if r.startswith("R76_SPZ_NATIVE desired=adopt ")),"")
  m=re.fullmatch(r"R76_SPZ_NATIVE desired=adopt degrees=4 flags=2 views=2 exact_cloud=true full_cpu=true projection_reset=true metadata_only=true hashes=\[(.*)\]",a)
  req(m and hexs(m[1].split(", "),16,16),"actual corrected 16 render hashes")
  h=m[1].split(", ");req(all(h[i:i+2]==h[i+2:i+4] for i in range(0,16,4)) and h[0]!=h[12] and sorted(rows)==sorted([control,a,DEN]),"antialias metadata only and nonvacuous SH; all denials")
 return result(raw,rc,"old_healthy_control" if mode=="old" else "no_gap_observed",passed=len(names),names=names,controls=[control],markers=sorted(rows))
def node(raw,err,rc,mode,oracle,prior=None):
 req(not err,"no unexpected Node stderr");s=raw.decode();lines=s.splitlines();red=mode=="old";yes=2 if red else 8
 req(rc==(1 if red else 0) and lines[0]=="TAP version 13" and lines.count("1..8")==1,"exact TAP old/corrected exit")
 for k,v in (("tests",8),("suites",0),("pass",yes),("fail",8-yes),("cancelled",0),("skipped",0),("todo",0)):
  req(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
 names=[("not ok" if red and j else "ok",str(i*4+j+1),f"{e}: {t}") for i,e in enumerate(ENTRIES) for j,t in enumerate(TITLES)]
 req(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==names,"actual exact names/order")
 blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
 req(len(blocks)==8-yes,"exact failure inventory")
 for b in blocks:
  l=b.splitlines();req(l.count("  failureType: 'testCodeFailure'")==l.count("  code: 'ERR_ASSERTION'")==l.count("  name: 'AssertionError'")==1 and [x for x in l if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole deliberate absent capability sentinel")
 rows=[parse(x.removeprefix("# R76_SPZ_WEB ")) for x in lines if x.startswith("# R76_SPZ_WEB ")]
 req(len(rows)==8,"all eight marker rows");controls=[]
 for i,entry in enumerate(ENTRIES):
  c,a,d,l=rows[4*i:4*i+4];h=c.get("hashes")
  req(c==dict(entry=entry,case="control",wire=oracle["wireRows"],hashes=h,plyAtomic=True,packed=True) and hexs(h,8,64),"actual independent prior PLY/packed control");controls.append(c)
  if red:
   for row,k in zip((a,d,l),("adopt","denials","lifetime")):
    req(row==dict(entry=entry,case=k+"-absent",types=["undefined","undefined"],wire=oracle["wireRows"][3][3]),"exact absent API marker")
  else:
   actual=a.get("hashes");ph=a.get("plyHashes")
   req(a==dict(entry=entry,case="adopt",forms=8,views=2,wire=oracle["wireRows"],hashes=actual,plyHashes=ph,completePublicRaw=True,independentPlyPerByteTolerance=1,metadataOnly=True,projectionReset=True) and hexs(actual,16,64) and hexs(ph,16,64),"actual corrected complete adoption")
   req(all(actual[j:j+2]==actual[j+2:j+4] for j in range(0,16,4)) and actual[0]!=actual[12] and ph==sum([h[j:j+2]*2 for j in range(0,8,2)],[]),"AA metadata-only, SH nonvacuous and exact prior PLY reference rows")
   req(d==dict(entry=entry,case="denials",invalidJs=8,invalidRawCalls=0,malformed=12,countCaps=2,knownRawCalls=15,atomic=True,afterValid=True),"strict atomic denials")
   req(l==dict(entry=entry,case="lifetime",crossRealm=True,owned=True,independent=True,copiedMetadata=True,disposedRawCalls=0,orthoBoundary=True,retirement=True,rgba=actual[12]),"lifetime, exact same full frame")
 if not red:req(prior and prior["classification"]=="confirmed_guarded_red" and prior["controls"]==controls,"exact admitted old Web control rows")
 return result(raw,rc,"confirmed_guarded_red" if red else "no_gap_observed",tests=8,positive=yes,guardedRed=8-yes,controls=controls,witnesses=rows)
def types(raw,err,rc,mode):
 req(not err,"no TS stderr")
 if mode=="corrected":
  req(rc==0 and not raw,"corrected strict declarations");return result(raw,rc,"no_gap_observed",diagnostics=[])
 req(rc in (1,2),"old missing declaration exit")
 pat=re.compile(r"(?:.*[/\\])?r76-spz-v3\.types\.ts\((\d+),(\d+)\): error TS(\d+): (.+)")
 matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
 req(len(matches)==2 and all(matches),"exact two old missing declarations")
 want=[(int(m[1]),int(m[2]),m[3],m[4]) for m in matches]
 req(sorted(x[0] for x in want)==[5,6] and all(x[2]=="2339" and x[3]=="Property 'loadSpzV3' does not exist on type 'Splats'." for x in want),"sole missing typed method")
 return result(raw,rc,"confirmed_guarded_red",diagnostics=want)
def official(raw,err,rc,oracle,oraclebytes):
 req(rc==0 and not err,"actual valid official parser exit")
 d=parse(raw);req(d["classification"]=="genuine official r188 valid SPZ v3" and d["scope"]==oracle["scope"] and d["revision"]=="188" and d["oracleSha256"]==sha(oraclebytes),"exact official source scope")
 req(len(d["rows"])==len(oracle["reference"])==8,"all8 valid official rows")
 for row,want in zip(d["rows"],oracle["reference"]):
  req(set(row)==set(want) and all(row[k]==v for k,v in want.items() if k!="covariance") and len(row["covariance"])==len(want["covariance"]) and all(math.isfinite(a) and abs(a-b)<=2e-7*max(1,abs(b)) for a,b in zip(row["covariance"],want["covariance"])),"independent exact official centers/bytes/AA and covariance tolerance")
 return result(raw,rc,"official_reference_exact",rows=8,witnesses=d["rows"])
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--kind",choices=["native-compile","native","node","types","official"],required=True);p.add_argument("--mode",choices=["old","corrected"],required=True)
 for k in ("stdout","stderr","exit","oracle","prior","out"):p.add_argument("--"+k,type=Path,required=k!="prior")
 a=p.parse_args();raw=a.stdout.read_bytes();err=a.stderr.read_bytes();ex=a.exit.read_bytes();rc=int(ex);req(ex==f"{rc}\n".encode(),"actual exit wire");ob=a.oracle.read_bytes();o=parse(ob);prior=parse(a.prior.read_bytes()) if a.prior else None
 d=native_compile(raw,err,rc) if a.kind=="native-compile" else native(raw,err,rc,a.mode,prior) if a.kind=="native" else node(raw,err,rc,a.mode,o,prior) if a.kind=="node" else types(raw,err,rc,a.mode) if a.kind=="types" else official(raw,err,rc,o,ob)
 d.update(stderrBytes=len(err),stderrSha256=sha(err),exitSha256=sha(ex),oracleSha256=sha(ob));a.out.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
