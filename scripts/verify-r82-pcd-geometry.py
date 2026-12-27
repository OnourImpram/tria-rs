#!/usr/bin/env python3
"""Fail-closed test-first R82 ordinary PCD native/Node/types/reference evidence."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

NATIVE="R82_PCD_NATIVE "
WEB="R82_PCD_WEB "
OFFICIAL="R82_PCD_R188 "
NEED="R82_PCD_GEOMETRY_REQUIRED"
CAP=8*1024*1024
ENTRIES=("CPU","GPU-capable CPU")
CASES={
 "control":"existing literal point geometry and ordinary PLY control",
 "forms":"ordinary PCD all encodings, own byte views and literal render",
 "owned":"independent PCD geometry ownership, range and retirement",
 "denials":"PCD malformed data, exact source cap and atomic denial",
}
NAMES={
 "r82_pcd_import_controls":{"r82_pcd_native_prior_direct_parser_and_literal_points","r82_pcd_native_prior_schema_denials_and_exact_cap"},
 "r82_pcd_import_tests":{"r82_pcd_native_desired_forms_owned_resources_and_render","r82_pcd_native_desired_denials_are_atomic_and_byte_cap_exact"},
}
HEADER=("VERSION 0.7\nFIELDS rgb z normal_y x normal_z y normal_x\nSIZE 4 4 4 4 4 4 4\nTYPE U F F F F F F\nCOUNT 1 1 1 1 1 1 1\nWIDTH 4\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 4\nDATA ")
ROWS=[(0xff0000,.5,0.,-1.,1.,0.,0.),(0x00ff00,.25,1.,1.,0.,-0.,0.),(0x0000ff,.5,0.,-1.,0.,0.,1.),(0xffffff,-.5,0.,.25,0.,.75,-1.)]
POS=(-1.,0.,.5,1.,-0.,.25,-1.,0.,.5,.25,.75,-.5)
NORMAL=(0.,0.,1.,0.,1.,0.,1.,0.,0.,-1.,0.,0.)
COLOR=(1.,0.,0.,1.,0.,1.,0.,1.,0.,0.,1.,1.,1.,1.,1.,1.)
PLAIN=b"VERSION .7\nFIELDS z x y\nSIZE 4 4 4\nTYPE F F F\nWIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA ascii\n0.5 -1 0\n0.25 1 -0\n"

def need(ok,msg):
 if not ok:raise ValueError(msg)
def digest(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def fnv(b):
 h=0xcbf29ce484222325
 for x in b:h=((h^x)*0x100000001b3)&((1<<64)-1)
 return f"{h:016x}"
def wire(kind):
 h=(HEADER+kind+"\n").encode()
 if kind=="ascii":return h+"".join(" ".join(map(str,r))+"\n" for r in ROWS).encode()
 aos=b"".join(struct.pack("<I6f",*r) for r in ROWS)
 if kind=="binary":return h+aos
 field=b"".join(aos[28*i+4*j:28*i+4*j+4]for j in range(7)for i in range(4))
 enc=b"".join(bytes([len(field[i:i+32])-1])+field[i:i+32]for i in range(0,len(field),32))
 need(len(field)==112 and len(enc)==116,"independent LZF dimensions")
 return h+struct.pack("<II",len(enc),len(field))+enc
def packet(plain=False):
 n=2 if plain else 4
 v=POS[:6] if plain else POS; normal=[0.]*(3*n)if plain else NORMAL
 return struct.pack("<5I",1,2,n,n,0 if plain else 4)+struct.pack("<"+"f"*(len(v)+len(normal)+2*n+(0 if plain else 16)),*v,*normal,*([0.]*(2*n)),*(() if plain else COLOR))+struct.pack("<"+"I"*n,*range(n))
GOLD={k:digest(v)for k,v in {**{x:wire(x)for x in ("ascii","binary","binary_compressed")},"plain":PLAIN,"attributes":packet(),"plainAttributes":packet(True)}.items()}
need(GOLD["ascii"]["sha256"]=="746aad52b3f52ff4e7934db6ce98618db5e230d7e0eba6066d534eba3aa774f3","exact independent wire")
def h64(s):return isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s) is not None
def fields(line,prefix):
 need(line.startswith(prefix),"marker")
 words=line[len(prefix):].split();pairs=[w.split("=",1)for w in words];need(all(len(x)==2 for x in pairs),"marker fields");d=dict(pairs);need(len(d)==len(pairs),"duplicate fields");return d
def native_host(stdout,stderr,rc,phase,target="r82"):
 s,e=stdout.decode(),stderr.decode()
 raw={"stdout":digest(stdout),"stderr":digest(stderr)}
 if phase=="old-missing":
  need(target=="r82" and rc==101 and not s.strip(),"actual old missing API exit")
  errors=re.findall(r"(?m)^error\[(E\d{4})\]: (.+)$",e)
  need(len(errors)==1 and errors[0][0]=="E0599" and re.fullmatch(r"no method named \x60import_pcd\x60 found for .+ in the current scope",errors[0][1]),"sole expected missing raw import_pcd")
  need(re.search(r"r82_pcd_import_tests\.rs:8:7",e) is not None and not re.search(r"(?m)^error(?:\[(?!E0599\])[^\]]+\])?: (?!could not compile)",e),"exact sole diagnostic origin")
  return dict(classification="missing_additive_native_api_only",rc=rc,diagnostics=errors,raw=raw)
 need(phase in ("old-healthy","corrected") and rc==0 and not re.search(r"(?m)^error(?:\[.*\])?:",e),"actual native runtime")
 if target=="r82":
  wanted={f"geometry::{m}::{n}"for m,ns in NAMES.items()if phase=="corrected"or m.endswith("controls")for n in ns}
  prefixes=(NATIVE,)
 elif target=="r78-legacy":
  wanted={"r78_pcd_legacy_point_geometry_and_existing_formats"};prefixes=("R78_PCD_LEGACY ",)
 elif target=="r78-desired":
  wanted={"r78_pcd_desired_ordered_ascii_binary_and_native_exchange","r78_pcd_desired_rejects_lossy_malformed_and_bounds"};prefixes=("R78_PCD_DESIRED ","R78_PCD_DENY ","R78_PCD_BOUNDS ")
 elif target=="r80":
  wanted={"r80_pcd_lzf_legacy_controls","r80_pcd_lzf_legacy_malformed",*["r80_pcd_lzf_desired_"+k for k in ("literal_u","literal_f","overlap","window","cap")]}
  prefixes=("R80_PCD_LZF_",)
 else:raise ValueError("unexpected target")
 got=re.findall(r"(?m)^test ([a-z0-9_:]+) \.\.\. (ok|FAILED|ignored)$",s)
 need(len(got)==len(wanted) and {n for n,st in got if st=="ok"}==wanted,"exact actual named tests")
 result=re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; \d+ filtered out; finished in [\d.]+s$",s)
 need(result==[("ok",str(len(wanted)),"0","0","0")],"exact actual test summary")
 rows=[l for l in s.splitlines()if l.startswith(prefixes)]
 if target=="r82":
  by={x["case"]:x for x in (fields(l,NATIVE) for l in rows)}
  expect={"legacy","prior_denials"}|({"owned","denials"}if phase=="corrected"else set())
  need(len(rows)==len(by) and set(by)==expect,"exact actual new marker inventory")
  a=by["legacy"];allbits=dict(packet=fnv(packet()),plain=fnv(packet(True)))
  need(a["wire"]==",".join(fnv(wire(k))for k in ("ascii","binary","binary_compressed")) and all(a[k]==v for k,v in allbits.items()),"all independent exact native wire and snapshot FNV")
  need(set(a)=={"case","wire","packet","plain","rgba","depth","glb","glb_fnv","points","ply"} and a["points"]==a["ply"]=="true" and re.fullmatch(r"[0-9a-f]{16}",a["rgba"]) and re.fullmatch(r"[0-9a-f]{16}",a["glb_fnv"]) and 0<int(a["depth"])<=96*80 and int(a["glb"])>20,"actual full frame and GLB control")
  need(by["prior_denials"]==dict(case="prior_denials",malformed="18",bytes_exact=str(CAP),one_over="true",all_exact="true"),"retained direct parser denials")
  if phase=="corrected":
   b=by["owned"];need(all(b[k]==a[k]for k in ("packet","plain","rgba","depth","glb","glb_fnv")),"same actual literal native frame/snapshot as legacy")
   need(b==dict(case="owned",forms="4",**{k:a[k]for k in ("packet","plain","rgba","depth","glb","glb_fnv")},independent="true",source_copy="true",no_implicit="true",clone_range="true",retired_owned="true"),"complete owned native scope")
   need(by["denials"]==dict(case="denials",malformed="18",bytes_exact=str(CAP),one_over="true",native_exact="true",atomic="true",no_id_consumed="true",retained_frame="true"),"complete typed and atomic native denials")
 elif target=="r78-legacy":
  need(len(rows)==3 and sum(l.startswith("R78_PCD_LEGACY case=")for l in rows)==2 and "R78_PCD_LEGACY wire_fixtures=6 manual_points=true duplicate_order=true pcd_not_ply=true" in rows,"retained R78 legacy")
 elif target=="r78-desired":
  need(len(rows)==47 and sum(l.startswith("R78_PCD_DESIRED case=")for l in rows)==6 and sum(l.startswith("R78_PCD_DENY case=")for l in rows)==39 and sum(l.startswith("R78_PCD_BOUNDS ")for l in rows)==1,"retained R78 actual exact count")
 elif target=="r80":
  need(len(rows)==57 and sum(l.startswith("R80_PCD_LZF_HEALTHY ")for l in rows)==5 and sum(l.startswith("R80_PCD_LZF_GREEN ")for l in rows)==5 and sum(l.startswith("R80_PCD_LZF_HEADER ")for l in rows)==3 and sum(l.startswith("R80_PCD_LZF_DENY ")for l in rows)==44 and not any("R80_PCD_LZF_RED " in l for l in rows),"retained R80 complete actual counts")
 need(len(rows)==len(set(rows)),"all unique native markers")
 return dict(classification="native_runtime_pass",rc=rc,passed=len(wanted),namedTests=sorted(wanted),markers=sorted(rows),raw=raw)

def node_host(stdout,stderr,rc,phase):
 s=stdout.decode();need(phase in ("old","corrected") and rc==(1 if phase=="old"else 0) and not stderr and s.startswith("TAP version 13\n"),"actual Node exit/TAP")
 wanted=[(entry+": R82 "+title,k)for entry in ENTRIES for k,title in CASES.items()]
 taps=re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",s);need(len(taps)==8,"all eight exact actual cases")
 for i,((st,j,title),(want,k))in enumerate(zip(taps,wanted,strict=True),1):
  need(int(j)==i and title==want and st==("ok"if phase=="corrected"or k=="control"else "not ok"),"exact case status")
 summary=dict(re.findall(r"(?m)^# (tests|suites|pass|fail|cancelled|skipped|todo) (\d+)$",s))
 need(summary==dict(tests="8",suites="0",**{"pass":"2"if phase=="old"else"8","fail":"6"if phase=="old"else"0"},cancelled="0",skipped="0",todo="0"),"exact TAP summary")
 need(len(re.findall(r"(?m)^\s+error: ['\"]?"+NEED+r"['\"]?\s*$",s))==(6 if phase=="old"else 0),"sole intended missing API assertion")
 rows=[json.loads(l[len("# "+WEB):])for l in s.splitlines()if l.startswith("# "+WEB)]
 by={(x["entry"],x["case"]):x for x in rows};expected={(e,k if phase=="corrected"or k=="control"else k+"-absent")for e in ENTRIES for k in CASES}
 need(len(rows)==len(by)==8 and set(by)==expected,"complete marker inventory")
 for (entry,key),x in by.items():
  control=x["control"];need(x["gold"]==GOLD and set(control)=={"rgba","glb","glbBytes"}and h64(control["rgba"])and h64(control["glb"])and control["glbBytes"]>20 and control==by[(entry,"control")]["control"],"exact authored gold and actual retained frame/GLB")
  b=dict(entry=entry,case=key,gold=GOLD,control=control)
  if key=="control":want=dict(b,signedZero=True,manual=True,rawExact=True,ply=True)
  elif phase=="old":want=dict(b,types=["undefined","undefined"],unchanged=True,errorClass="TypeError")
  elif key=="forms":want=dict(b,forms=4,exactAttributePacket=True,signedZero=True,offset=True,crossRealm=True,poisonedMetadata=True,sourceCopied=True,noImplicit=True,fetches=0)
  elif key=="owned":want=dict(b,independent=True,rangeClone=True,sourceCopied=True,retiredSnapshot=True,explicitBinding=True)
  else:want=dict(b,malformed=18,invalidTypes=9,bytesExact=CAP,oneOver=True,rawNativeErrorExact=True,precopy=True,atomic=True,noIdConsumed=True,disposed=True)
  need(x==want,"exact complete marker "+key)
 for e,key in expected:
  if e==ENTRIES[0]:
   a=dict(by[e,key]);b=dict(by[ENTRIES[1],key]);a.pop("entry");b.pop("entry");need(a==b,"both actual entries exact")
 return dict(classification="missing_additive_web_api_only"if phase=="old"else"web_runtime_pass",rc=rc,tests=8,passed=int(summary["pass"]),failed=int(summary["fail"]),markers=rows,raw={"stdout":digest(stdout),"stderr":digest(stderr)})

def types_host(stdout,stderr,rc,phase):
 need(not stderr,"actual TypeScript stderr")
 if phase=="corrected":need(rc==0 and not stdout,"strict types pass");rows=[]
 else:
  need(phase=="old"and rc in (1,2),"old strict types")
  rows=stdout.decode().splitlines()
  pat=re.compile(r"^(?:.*[/\\])?r82-pcd-geometry\.types\.ts\((5|6),\d+\): error TS(2339|2551): Property 'fromPcd' does not exist on type 'Geometries'\.(?: Did you mean 'fromPly'\?)?$")
  matched=[pat.fullmatch(l)for l in rows];need(len(rows)==2 and all(matched)and {m[1]for m in matched}=={"5","6"},"exact two positive API absence diagnostics")
 return dict(classification="strict_types_pass"if phase=="corrected"else"missing_additive_types_only",rc=rc,diagnostics=rows,raw={"stdout":digest(stdout),"stderr":digest(stderr)})

def official_host(stdout,stderr,rc):
 need(rc==0 and not stderr,"actual official valid reference")
 rows=[json.loads(l[len(OFFICIAL):])for l in stdout.decode().splitlines()if l.startswith(OFFICIAL)]
 need(len(rows)==4 and len(stdout.decode().splitlines())==4,"4 actual reference rows")
 seen=set()
 for row in rows:
  kind=row["case"];need(kind in ("ascii","binary","binary_compressed","plain")and kind not in seen,"same four official cases");seen.add(kind)
  n=2 if kind=="plain"else 4
  def bits(v):return struct.pack("<"+"f"*len(v),*v).hex()
  want=dict(case=kind,revision="188",wire=GOLD[kind],points=n,indexNull=True,position=bits(POS[:3*n]),normal=None if kind=="plain"else bits(NORMAL),color=None if kind=="plain"else bits([x for i,x in enumerate(COLOR)if i%4!=3]),uvAbsent=True)
  need(row==want,"exact independent upstream ordered position / normal / linear RGB valid scope")
 return dict(classification="official_r188_actual_valid_pcd_attributes_only",rc=rc,rows=rows,raw={"stdout":digest(stdout),"stderr":digest(stderr)})

if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--kind",choices=("native","node","types","official"),required=True);p.add_argument("--phase",default="old");p.add_argument("--target",default="r82")
 for n in ("stdout","stderr","exit","out"):p.add_argument("--"+n,type=Path,required=True)
 a=p.parse_args();args=(a.stdout.read_bytes(),a.stderr.read_bytes(),int(a.exit.read_text().strip()))
 r=native_host(*args,a.phase,a.target)if a.kind=="native"else official_host(*args)if a.kind=="official"else {"node":node_host,"types":types_host}[a.kind](*args,a.phase)
 need(not a.out.exists(),"never overwrite actual receipt")
 a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(json.dumps(dict(classification=r["classification"],rc=r["rc"]),sort_keys=True))
