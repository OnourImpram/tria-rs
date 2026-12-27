#!/usr/bin/env python3
"""R83 exact authored-camera owner scope classifiers; no tests run by this verifier."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

SOURCE="{\"asset\":{\"version\":\"2.0\"},\"cameras\":[{\"name\":\"duplicate\",\"type\":\"perspective\",\"perspective\":{\"aspectRatio\":1.5,\"yfov\":0.75,\"znear\":0.25,\"zfar\":16}},{\"name\":\"duplicate\",\"type\":\"orthographic\",\"orthographic\":{\"xmag\":2,\"ymag\":1,\"znear\":0,\"zfar\":20}},{\"type\":\"perspective\",\"perspective\":{\"yfov\":1,\"znear\":0.5}},{\"name\":\"\",\"type\":\"orthographic\",\"orthographic\":{\"xmag\":-2,\"ymag\":1,\"znear\":-0.0,\"zfar\":12}}],\"nodes\":[{\"name\":\"rig\",\"translation\":[3,0,0],\"children\":[1,2]},{\"name\":\"front\",\"camera\":0,\"translation\":[0,0,4]},{\"name\":\"shared\",\"camera\":0,\"translation\":[1,0,4]},{\"name\":\"ortho\",\"camera\":1,\"translation\":[0,2,5]},{\"name\":\"infinite\",\"camera\":2},{\"name\":\"excluded\",\"camera\":0}],\"scenes\":[{\"nodes\":[0,3,4]},{\"nodes\":[5]}],\"scene\":0}"
HEALTHY_WEB=[
 ("R83 retained source scene and active frame", {"case":"healthy-scene","selected":4,"excluded":1,"frameExact":True,"activeCamera":True,"ordinaryExport":True,"baseNotAssets":True,"wire":{"bytes":731,"sha256":"81689579d69564cf33539419c82254ca377e8fc0bd54da9d57e0a5bb7ad66146"},"glb":{"bytes":752,"sha256":"d68758564b4170276eeec0318222b465b3ea8a70f2029e0f24c9bb2ea3f181e6"}}),
 ("R83 retained ordinary glTF resolver and OBJ loading", {"case":"healthy-load","resolverCalls":0,"obj":True,"selected":4}),
]
DESIRED_WEB=[
 ("R83 literal packet and no camera or scene mutation","packet",{"case":"packet","bytes":242,"rawExact":True,"owned":True,"frameExact":True,"stateExact":True,"mockZeroDistinct":True}),
 ("R83 live source association is not a name lookup or clone binding","lifetime",{"case":"lifetime","twins":True,"reparent":True,"duplicateUnbound":True,"retiredNull":True,"replacementNotRebound":True,"stale":True,"sceneReplaced":True}),
 ("R83 names Unicode and absent vs empty, JSON route","names",{"case":"names","nameBytes":25,"bom":True,"nul":True,"emptyDistinct":True,"signedZero":True,"resolverCalls":0}),
 ("R83 strict cap boundary, invalid values before raw and ABI parser denial","denials",{"case":"denials","invalidCaps":9,"coercions":0,"nativeCaps":2,"badPackets":21,"stateExact":True}),
 ("R83 additive retention budget exact boundary does not invalidate legacy imported models","retention",{"case":"retention","recordBoundary":True,"combinedBoundary":True,"nameBoundary":True,"legacyLoadValid":True}),
 ("R83 OBJ empty snapshot and disposed owner no raw call","empty-disposed",{"case":"empty-disposed","empty":True,"cap":True,"disposedRawCalls":0}),
]
HEALTHY_NATIVE=[
 ("r83_camera_native_existing_metadata_and_active_view","healthy=metadata defs=4 bindings=5 selected=4 signed_zero=true duplicate_names=true active_frame_exact=true ordinary_export=true"),
 ("r83_camera_native_existing_large_metadata_and_unbound","healthy=retention_limits legacy_count_at_and_over=true legacy_combined_at_and_over=true legacy_name_at_and_over=true retirement=true"),
]
DESIRED_NATIVE=[
 ("r83_camera_native_literal_packet_and_no_state_change","corrected=packet bytes=242 exact=true caps=4 no_state_change=true owned=true"),
 ("r83_camera_native_live_source_association_and_retirement","corrected=lifetime twins=true reparent=true duplicate_unbound=true retired_null=true replacement_not_rebound=true model_stale=true scene_replaced=true"),
 ("r83_camera_native_text_and_retention_boundaries","corrected=retention count_exact_and_over=true combined_exact_and_over=true names_exact_and_over=true unicode=true obj_empty=true"),
]

def require(ok,label):
 if not ok: raise ValueError(label)
def read(path):
 return Path(path).read_text(encoding="utf-8")
def number(path):
 return int(read(path).strip())
def marker_json(text,tag):
 rows=[]
 for line in text.splitlines():
  match=re.fullmatch(r"(?:# )?"+re.escape(tag)+r" (\{.*\})",line)
  if match: rows.append(json.loads(match.group(1)))
 return rows

def analytic_packet(ids):
 require(len(ids)==5 and ids[4] is None and all(type(x) is int and 0<=x<=0xffffffff for x in ids[:4]) and len(set(ids[:4]))==4,"live binding ids")
 definitions=[([0,7,0,9],[.75,.25,1.5,16]),([1,1,9,9],[2,1,0,20]),([0,0,18,0],[1,.5,0,0]),([1,1,18,0],[-2,1,-0.,12])]
 return (struct.pack("<4I",1,4,5,18)+b"".join(struct.pack("<4I4f",*h,*v) for h,v in definitions)
         +b"".join(struct.pack("<4I",s,c,int(i is not None),0 if i is None else i) for s,c,i in zip([1,2,3,4,5],[0,0,1,2,0],ids))
         +b"duplicateduplicate")
def web_packet(text,phase):
 packets=marker_json(text,"R83_CAM_WEB_PACKET")
 if phase=="old":
  require(not packets,"unexpected old full packet")
  return None
 require(len(packets)==1,"one actual full Web packet")
 p=packets[0]
 require(bytes.fromhex(p["rawHex"])==analytic_packet(p["rawIds"]),"complete actual raw packet")
 analytic_packet(p["wrapperIds"])
 require(p["mockZero"] is True and p["zeroIds"]==[0,*p["wrapperIds"][1:]] and bytes.fromhex(p["zeroHex"])==analytic_packet(p["zeroIds"]),"exact explicit mocked zero/live vs absent")
 return p
def native_wire(text):
 rows=re.findall(r"R83_CAM_NATIVE_WIRE json=([0-9a-f]+) glb=([0-9a-f]+)",text)
 require(len(rows)==1,"one exact native source/GLB wire")
 source,glb=map(bytes.fromhex,rows[0]);expected=SOURCE.encode();n=(len(expected)+3)//4*4
 require(source==expected and glb==b"glTF"+struct.pack("<III",2,20+n,n)+b"JSON"+expected.ljust(n,b" "),"complete native source/GLB bytes")
 return {"source":{"bytes":len(source),"sha256":hashlib.sha256(source).hexdigest()},"glb":{"bytes":len(glb),"sha256":hashlib.sha256(glb).hexdigest()}}
def native_packet(text,phase):
 rows=re.findall(r"R83_CAM_NATIVE_PACKET ids=([0-9,null]+) hex=([0-9a-f]+)",text)
 if phase=="old":
  require(not rows,"unexpected native old packet")
  return None
 require(len(rows)==1,"one actual native full packet")
 names,hexed=rows[0];ids=[None if n=="null" else int(n) for n in names.split(",")]
 b=bytes.fromhex(hexed);require(b==analytic_packet(ids),"complete native authored packet")
 return {"ids":ids,"hex":hexed,"sha256":hashlib.sha256(b).hexdigest()}
def web(text,code,phase):
 require(code==(1 if phase=="old" else 0),"expected Node exit")
 rows=list(re.finditer(r"^(ok|not ok) (\d+) - (R83 .+)$",text,re.M))
 names=[n for n,_ in HEALTHY_WEB]+[n for n,_,_ in DESIRED_WEB]
 require([(int(r[2]),r[3]) for r in rows]==list(enumerate(names,1)),"exact TAP cases")
 require([r[1] for r in rows]==["ok"]*2+(["not ok"]*6 if phase=="old" else ["ok"]*6),"exact TAP status")
 for label,count in (("tests",8),("pass",2 if phase=="old" else 8),("fail",6 if phase=="old" else 0),("cancelled",0),("skipped",0),("todo",0)):
  require(re.findall(r"^# "+label+r" (\d+)$",text,re.M)==[str(count)],"TAP "+label)
 if phase=="old":
  for i,(_,label,_) in enumerate(DESIRED_WEB,2):
   block=text[rows[i].end():rows[i+1].start() if i+1<len(rows) else len(text)]
   require("R83_AUTHORED_CAMERAS_OLD_GAP "+label in block and "ERR_ASSERTION" in block,"sole intended old API gap "+label)
  require("R83_AUTHORED_CAMERAS_RAW_OLD_GAP" not in text,"old JS stopped at first missing public method, native separate")
 expect=[r for _,r in HEALTHY_WEB]+([r for _,_,r in DESIRED_WEB] if phase=="corrected" else [])
 actual=marker_json(text,"R83_CAM_WEB")
 require(actual==expect,"exact Web raw marker rows")
 return {"phase":phase,"cases":8,"healthy":2,"intentionalMissing":6 if phase=="old" else 0,"markers":actual,"packet":web_packet(text,phase)}

def native(text,code,phase):
 require(code==0,"native completed test exit")
 rows=HEALTHY_NATIVE+(DESIRED_NATIVE if phase=="corrected" else [])
 actual=re.findall(r"(?:^|\n)test (?:[A-Za-z0-9_]+::)+(r83_camera_native_[A-Za-z0-9_]+) \.\.\. ",text)
 require(len(actual)==len(rows) and set(actual)=={n for n,_ in rows},"exact native test names")
 require(re.search(r"test result: ok\. "+str(len(rows))+r" passed; 0 failed; 0 ignored;",text) is not None,"native test result")
 found=re.findall(r"R83_CAM_NATIVE ([^\r\n]+)",text)
 require(sorted(found)==sorted(row for _,row in rows),"exact native raw markers")
 return {"phase":phase,"passed":len(rows),"markers":sorted(found),"wire":native_wire(text),"packet":native_packet(text,phase)}

def native_old_compile(text,code):
 require(code==101,"expected old Rust compiler exit")
 require(re.findall(r"^error\[(E\d+)\]:",text,re.M)==["E0599"],"sole missing method diagnostic")
 require(re.search(r"no method named \x60model_authored_camera_snapshot\x60 found",text) is not None,"exact missing raw API")
 require(re.findall(r"^\s*--> (.+r83_authored_cameras_tests\.rs:\d+:\d+)$",text,re.M)==["src/models/r83_authored_cameras_tests.rs:6:7"] or re.findall(r"^\s*--> (?:.*[/\\])?r83_authored_cameras_tests\.rs:(\d+):(\d+)$",text,re.M)==[("6","7")],"exact owner fixture primary span")
 require(not re.search(r"^error(?:\[.*?\])?:",text,re.M) or all("model_authored_camera_snapshot" in line or "could not compile" in line or "aborting due" in line for line in text.splitlines() if line.startswith("error")),"no unrelated Rust diagnostics")
 return {"phase":"old","expectedCode":"E0599","rawMethod":"model_authored_camera_snapshot"}

def types(text,code,phase):
 if phase=="corrected":
  require(code==0 and not text.strip(),"strict corrected TS empty diagnostics")
  return {"phase":phase,"strict":True}
 require(code==2,"expected old strict TS exit")
 lines=[s for s in text.splitlines() if s.strip()]
 require(len(lines)==2 and [re.search(r"r83-authored-cameras\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'getAuthoredCameras' does not exist on type 'Model'\.",s).groups() if re.search(r"r83-authored-cameras\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'getAuthoredCameras' does not exist on type 'Model'\.",s) else None for s in lines]==[("13","33"),("14","32")],"exact two missing public TS method diagnostics/spans")
 return {"phase":phase,"expectedCode":"TS2339","diagnostics":2}

def official(text,code):
 require(code==0,"official reference exit")
 rows=marker_json(text,"R83_CAM_OFFICIAL")
 require(len(rows)==1,"one official raw result")
 expected={"revision":188,"sourceBytes":len(SOURCE.encode()),"sourceSha256":hashlib.sha256(SOURCE.encode()).hexdigest(),"definitions":4,"selectedScene":True,"excludedAbsent":True,"rows":[
  {"name":"front","position":[3,0,4],"projection":{"kind":"perspective","yfov":.75,"aspectRatio":1.5,"znear":.25,"zfar":16}},
  {"name":"shared","position":[4,0,4],"projection":{"kind":"perspective","yfov":.75,"aspectRatio":1.5,"znear":.25,"zfar":16}},
  {"name":"ortho","position":[0,2,5],"projection":{"kind":"orthographic","xmag":2,"ymag":1,"znear":0,"zfar":20}},
 ],"scope":"explicit finite positive projections and live world translation only"}
 require(rows[0]==expected,"exact official finite projection/pose rows")
 return rows[0]

if __name__=="__main__":
 ap=argparse.ArgumentParser()
 ap.add_argument("kind",choices=["web","native","native-old-compile","types","official"])
 ap.add_argument("phase",choices=["old","corrected"])
 ap.add_argument("log")
 ap.add_argument("exit")
 a=ap.parse_args();s=read(a.log);code=number(a.exit)
 if a.kind=="official": out=official(s,code)
 elif a.kind=="native-old-compile": out=native_old_compile(s,code)
 else: out=globals()[a.kind](s,code,a.phase)
 print(json.dumps(out,sort_keys=True))
