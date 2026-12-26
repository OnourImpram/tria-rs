"""Strict independent parser of the R64 TEST-ONLY actual browser fixture.

Both exact old-gap and desired branches are admissible classifications. A
control/setup error, mixed target, stale pin, browser error or missing row is
inconclusive, never a forced red. --self-test is parser-only synthetic input.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re

SCOPE="Actual built Studio CPU WASM hierarchy keyboard and focus only"
VIEWS=[("desktop",1440,900),("mobile",390,844)]
NAV=[("ArrowDown",1,2),("ArrowUp",2,1),("Home",2,0),("End",2,36),("ArrowUp",0,0),("ArrowDown",36,36)]
ACT=[("Enter",2),("Space",3)]
FRACTIONS=[[.5,.5],[.43,.5],[.57,.5]]
SHA=lambda n: isinstance(n,str) and bool(re.fullmatch(r"[0-9a-f]{64}",n))
GIT=lambda n: isinstance(n,str) and bool(re.fullmatch(r"[0-9a-f]{40}",n))
def integer(n):return type(n) is int
def number(n):return type(n) in (float,int) and math.isfinite(n)
def keys(o,k):assert isinstance(o,dict) and set(o)==set(k), (set(o),set(k))
def selected(s):return [i for i,n in enumerate(s["native"]) if n["selected"]]
def stops(s):return [i for i,n in enumerate(s["rows"]) if n["tab"]==0]
def meta(s):return [{k:v for k,v in n.items() if k!="selected"} for n in s["native"]]
def shape(s):return [{k:v for k,v in n.items() if k not in ("selected","id")} for n in s["native"]]
def state(s,w,nodes=None):
 keys(s,("native","rows","picked","active","camera","treeScroll","pageScroll","scrollWidth","viewport"))
 assert isinstance(s["native"],list) and isinstance(s["rows"],list) and len(s["native"])==len(s["rows"])>=2
 ids=[]
 for i,(n,d) in enumerate(zip(s["native"],s["rows"],strict=True)):
  keys(n,("id","name","depth","visible","selected"));keys(d,("text","tab","level","role","selected"))
  assert integer(n["id"]) and 0<=n["id"]<2**53 and integer(n["depth"]) and 0<=n["depth"]<=17
  assert isinstance(n["name"],str) and type(n["visible"]) is bool and type(n["selected"]) is bool
  ids.append(n["id"])
  assert d["text"]==n["name"]+("" if n["visible"] else " (culled)") and d["role"]=="treeitem"
  assert d["selected"]==str(n["selected"]).lower() and integer(d["tab"]) and d["tab"] in (-1,0)
  assert d["level"] is None or (isinstance(d["level"],str) and d["level"].isdigit())
 assert len(set(ids))==len(ids) and len(selected(s))<=1
 assert s["picked"]==(s["native"][selected(s)[0]]["name"] if selected(s) else "—")
 if nodes is not None:assert meta(s)==nodes
 a=s["active"];keys(a,("index","id","tag","license"))
 assert integer(a["index"]) and -1<=a["index"]<len(ids) and isinstance(a["id"],str) and isinstance(a["tag"],str) and type(a["license"]) is bool
 assert not (a["license"] and a["index"]>=0)
 if a["index"]>=0:assert a["tag"]=="BUTTON"
 if a["license"]:assert a["tag"]=="SUMMARY"
 c=s["camera"];keys(c,("yaw","pitch","zoom","time","playing"));assert all(number(c[k]) for k in ("yaw","pitch","zoom","time")) and c["playing"] is False
 assert all(number(s[k]) and s[k]>=0 for k in ("treeScroll","pageScroll","scrollWidth","viewport"))
 assert s["viewport"]<=w+1 and s["scrollWidth"]<=w+1 and s["viewport"]>=w-1
 return meta(s)
def frame(f,scene,prev=0):
 keys(f,("scene","serial","name","backend","width","height","uniqueColors","rgbaSha256"))
 assert f["scene"]==scene and f["name"]==["glTF PBR Gallery","Physical PBR Matrix"][scene] and f["backend"]=="CPU · Rust/WASM"
 assert integer(f["serial"]) and f["serial"]>prev and all(integer(f[k]) and f[k]>0 for k in ("width","height"))
 assert integer(f["uniqueColors"]) and 32<f["uniqueColors"]<=f["width"]*f["height"] and SHA(f["rgbaSha256"])
def access(a):
 keys(a,("focusIndex","focusVisible","outlineStyle","outlineWidth","outlineContrast","outlineTreeContrast","textContrast","minHeight","transitionMs","visibleWithinTree","help","helpVisible","treeRole"))
 assert integer(a["focusIndex"]) and isinstance(a["outlineStyle"],str) and isinstance(a["help"],str) and a["treeRole"]=="tree"
 assert all(number(a[k]) and a[k]>=0 for k in ("outlineWidth","outlineContrast","outlineTreeContrast","textContrast","minHeight","transitionMs"))
 assert all(type(a[k]) is bool for k in ("focusVisible","visibleWithinTree","helpVisible"))
 assert a["textContrast"]>=4.5 and a["transitionMs"]==0
def access_target(a,i):
 return (a["focusIndex"]==i and a["focusVisible"] and a["visibleWithinTree"] and a["outlineStyle"]!="none" and
  a["outlineWidth"]>=2 and a["outlineContrast"]>=3 and a["outlineTreeContrast"]>=3 and a["textContrast"]>=4.5 and
  a["minHeight"]>=44 and a["transitionMs"]==0 and a["helpVisible"] and
  all(re.search(p,a["help"],re.I) for p in ("(?:up|↑)","(?:down|↓)","home","end","enter","space")))
def one_and_levels(s):
 return len(stops(s))==1 and all(d["level"]==str(n["depth"]+1) for n,d in zip(s["native"],s["rows"],strict=True))
def old_many(s):return stops(s)==list(range(len(s["rows"]))) and all(d["level"] is None for d in s["rows"])
def inspect_view(v,label,w,h):
 keys(v,("label","width","height","gallery","pbr","switched","galleryInitial","initial","enterTree","leaveTree","reenterTree","leaveBackward",
  "activation","navigation","accessBefore","accessAfter","access","clear","picks","departing","externalScene","reloaded","resetFocus"))
 assert (v["label"],v["width"],v["height"])==(label,w,h)
 frame(v["gallery"],0);frame(v["pbr"],1,v["gallery"]["serial"])
 assert v["gallery"]["rgbaSha256"]!=v["pbr"]["rgbaSha256"]
 gi=v["galleryInitial"];old_gallery=state(gi,w);assert not selected(gi)
 start=v["initial"];pbr=state(start,w)
 assert len(pbr)==37 and not selected(start)
 assert [(n["name"],n["depth"]) for n in pbr[:3]]==[("Physical PBR Matrix",0),("Transmission Backdrop",1),("EON Copper · Rough 0.00",1)]
 assert all(n["depth"]==1 for n in pbr[1:])
 assert set(n["id"] for n in old_gallery).isdisjoint(n["id"] for n in pbr)
 all_states=[gi,start]
 for k in ("enterTree","leaveTree","reenterTree","leaveBackward"):
  s=v[k];state(s,w,pbr);assert not selected(s) and s["camera"]==start["camera"];all_states.append(s)
 assert v["enterTree"]["active"]["index"]==v["reenterTree"]["active"]["index"]==0
 assert v["leaveBackward"]["active"]["id"]=="clear-pick" and v["leaveBackward"]["active"]["index"]==-1
 assert isinstance(v["activation"],list) and len(v["activation"])==2
 for a,(key,i),prior in zip(v["activation"],ACT,([], [2]),strict=True):
  keys(a,("key","index","before","after","rowReplaced","access"));assert (a["key"],a["index"])==(key,i) and a["rowReplaced"] is True
  b,z=a["before"],a["after"];state(b,w,pbr);state(z,w,pbr)
  assert b["active"]["index"]==i and selected(b)==prior and selected(z)==[i] and b["camera"]==z["camera"]
  access(a["access"]);assert a["access"]["focusIndex"]==z["active"]["index"];all_states.extend((b,z))
 assert isinstance(v["navigation"],list) and len(v["navigation"])==len(NAV)
 for a,(k,f,t) in zip(v["navigation"],NAV,strict=True):
  keys(a,("key","from","to","event","before","after"));assert (a["key"],a["from"],a["to"])==(k,f,t)
  e=a["event"];keys(e,("key","index","prevented"));assert e["key"]==k and e["index"]==f and type(e["prevented"]) is bool
  b,z=a["before"],a["after"];state(b,w,pbr);state(z,w,pbr)
  assert b["active"]["index"]==f and selected(b)==selected(z)==[3] and b["camera"]==z["camera"]
  all_states.extend((b,z))
 b,z=v["accessBefore"],v["accessAfter"]
 state(b,w,pbr);state(z,w,pbr);access(v["access"])
 assert b["active"]["index"]==2 and z["active"]["index"]==v["access"]["focusIndex"] and selected(b)==selected(z)==[3] and b["camera"]==z["camera"]
 all_states.extend((b,z))
 clear=v["clear"];state(clear,w,pbr);assert not selected(clear) and clear["active"]["id"]=="clear-pick" and clear["active"]["index"]==-1
 assert clear["camera"]==z["camera"];all_states.append(clear)
 assert isinstance(v["picks"],list) and 1<=len(v["picks"])<=len(FRACTIONS)
 prev=v["pbr"]["serial"]
 for i,p in enumerate(v["picks"]):
  keys(p,("fraction","frame","state"));assert p["fraction"]==FRACTIONS[i];frame(p["frame"],1,prev);prev=p["frame"]["serial"]
  s=p["state"];state(s,w,pbr);assert s["active"]["id"]=="viewport" and s["active"]["index"]==-1 and s["camera"]==clear["camera"]
  assert bool(selected(s))==(i==len(v["picks"])-1);all_states.append(s)
 frame(v["switched"],0,prev)
 depart=v["departing"];state(depart,w,pbr);assert depart["active"]["index"]==36 and selected(depart)==selected(v["picks"][-1]["state"]);all_states.append(depart)
 assert v["externalScene"]=={"isSceneButton":True,"activeId":""}
 r=v["reloaded"];fresh_gallery=state(r,w);assert not selected(r)
 assert shape(r)==shape(gi) and set(n["id"] for n in fresh_gallery).isdisjoint(n["id"] for n in [*old_gallery,*pbr])
 reset=v["resetFocus"];state(reset,w,fresh_gallery);assert not selected(reset) and reset["active"]["index"]==0
 all_states.extend((r,reset))
 # Strict *complete* old and desired syndromes; mixed rows are inconclusive.
 desired=(all(one_and_levels(s) for s in all_states) and stops(gi)==stops(start)==stops(r)==stops(reset)==[0] and
  v["leaveTree"]["active"]["license"] and
  all(a["after"]["active"]["index"]==a["index"] and stops(a["after"])==[a["index"]] and access_target(a["access"],a["index"]) for a in v["activation"]) and
  all(a["event"]["prevented"] and a["after"]["active"]["index"]==a["to"] and stops(a["after"])==[a["to"]] for a in v["navigation"]) and
  access_target(v["access"],36))
 old=(all(old_many(s) for s in all_states) and v["leaveTree"]["active"]["index"]==1 and not v["leaveTree"]["active"]["license"] and
  all(a["after"]["active"]["index"]==-1 and a["after"]["active"]["tag"]=="BODY" and not a["access"]["helpVisible"] for a in v["activation"]) and
  all(not a["event"]["prevented"] and a["after"]["active"]["index"]==a["from"] for a in v["navigation"]) and
  v["access"]["focusIndex"]==2 and not v["access"]["helpVisible"] and v["access"]["help"]=="" and
  (v["access"]["minHeight"]<44 if label=="desktop" else v["access"]["minHeight"]>=44))
 assert old!=desired, "Neither exact old syndrome nor complete desired behavior"
 return {"view":label,"classification":"desired" if desired else "old","actualNativeRows":[len(gi["native"]),37,len(r["native"])],
  "nativeEnterSpaceSelections":2,"nativeExternalClear":True,"positiveViewportPick":True,"externalSceneNoSteal":True,
  "keyboardRows":len(v["navigation"]),"nativeStableInputs":True,"oldMissingLevels":old,"newSingleTabStop":desired,
  "newFocusRetainedOnRebuild":desired,"newArrowsPrevented":desired,"newVisibleInstructions":desired,
  "access":v["access"]}
def inspect(raw,cfg,runner_exit):
 assert type(cfg) is dict and GIT(cfg.get("sourceCommit")) and GIT(cfg.get("sourceTree"))
 assert SHA(cfg.get("templateSha256")) and SHA(cfg.get("studioSha256"))
 assert integer(cfg.get("studioBytes")) and 0<cfg["studioBytes"]<=8*1024*1024
 assert cfg.get("mode") in ("provider-original","hosted-build")
 if cfg["mode"]=="provider-original":
  keys(cfg,("mode","sourceCommit","sourceTree","templateSha256","studioSha256","studioBytes","providerArtifact"))
  assert integer(cfg.get("providerArtifact")) and cfg["providerArtifact"]>0
 else:
  keys(cfg,("mode","sourceCommit","sourceTree","templateSha256","studioSha256","studioBytes","acceptedMain","acceptedTree","studioInputCount","studioInputSha256","studioBindingSha256","embeddedWasmSha256","buildRunId","buildRunAttempt","buildJobName"))
  assert cfg["acceptedMain"]=="0ee78676809bbe507e9ff48d6924e01a017a0df1"
  assert cfg["acceptedTree"]=="f948f958f91e5d276e5efb52dd2dd5108f98a4da"
  assert cfg["templateSha256"]=="f75e4b3f05c478fc962c98f488f3eddc00fd7c67c798ab873258940b19c186c0"
  assert cfg["studioInputCount"]==213 and cfg["studioInputSha256"]=="c9f4c1351e01835b0ff21afa6cfebe2c9ea3f231ac85fa5e36bd523749828b61"
  assert SHA(cfg["studioBindingSha256"]) and SHA(cfg["embeddedWasmSha256"])
  assert integer(cfg["buildRunId"]) and cfg["buildRunId"]>0 and integer(cfg["buildRunAttempt"]) and cfg["buildRunAttempt"]>0
  assert isinstance(cfg["buildJobName"],str) and re.fullmatch(r"[A-Za-z0-9_-]+",cfg["buildJobName"])
 r=json.loads(raw)
 keys(r,("schema","scope","source","playwright","browser","views","signals","targetPassed"))
 assert r["schema"]=="tria-r64-studio-hierarchy-keyboard-v1" and r["scope"]==SCOPE and r["source"]==cfg
 assert r["playwright"]=="1.62.1" and isinstance(r["browser"],str) and re.fullmatch(r"\d+\.\d+\.\d+\.\d+",r["browser"])
 assert r["signals"]=={"errors":[],"external":[],"http":[]} and type(r["targetPassed"]) is bool
 assert isinstance(r["views"],list) and len(r["views"])==len(VIEWS)
 views=[inspect_view(v,*spec) for v,spec in zip(r["views"],VIEWS,strict=True)]
 assert all(v["classification"]==views[0]["classification"] for v in views)
 desired=views[0]["classification"]=="desired"
 assert r["targetPassed"]==desired and runner_exit==(0 if desired else 1)
 return {"scope":"Strict R64 hierarchy keyboard browser receipt, native CPU WASM only; no hardware or screen-reader claim",
  "classification":"observed_no_gap" if desired else "confirmed_guarded_old_focus_navigation_gap",
  "runnerExit":runner_exit,"rawBytes":len(raw),"rawSha256":hashlib.sha256(raw).hexdigest(),"source":cfg,
  "browser":r["browser"],"playwright":r["playwright"],"views":views,
  "nativeHealthyControls":2*4,"keyboardDirections":2*6,"allExact":True}
def synthetic(desired):
 # Deliberately artificial parser-only inputs, never an actual-run witness.
 cfg={"mode":"provider-original","sourceCommit":"1"*40,"sourceTree":"2"*40,"templateSha256":"3"*64,
      "studioSha256":"4"*64,"studioBytes":123,"providerArtifact":1}
 def mk_nodes(kind,first):
  names=["Physical PBR Matrix","Transmission Backdrop","EON Copper · Rough 0.00"]+[f"Mock {i}" for i in range(3,37)] if kind==1 else ["Gallery","Floor","Part"]
  return [{"id":first+i,"name":n,"depth":0 if i==0 else 1,"visible":True,"selected":False} for i,n in enumerate(names)]
 def view(label,w,h):
  gallery=mk_nodes(0,0);pbr=mk_nodes(1,10);fresh=mk_nodes(0,100)
  def s(nodes,focus=-1,select=-1,id="",license=False,stop=None):
   n=deepcopy(nodes)
   for i,v in enumerate(n):v["selected"]=i==select
   if stop is None:stop=focus if focus>=0 else 0
   return {"native":n,"rows":[dict(text=v["name"],tab=(0 if (i==stop or not desired) else -1),
      level=str(v["depth"]+1) if desired else None,role="treeitem",selected=str(v["selected"]).lower()) for i,v in enumerate(n)],
    "picked":n[select]["name"] if select>=0 else "—","active":{"index":focus,"id":id,"tag":"BUTTON" if focus>=0 or id=="clear-pick" else ("SUMMARY" if license else ("DIV" if id=="viewport" else "BODY")),"license":license},
    "camera":{"yaw":0,"pitch":0,"zoom":1,"time":0,"playing":False},"treeScroll":0,"pageScroll":0,"scrollWidth":w,"viewport":w}
  def a(focus):return {"focusIndex":focus,"focusVisible":desired or focus>=0,"outlineStyle":"solid","outlineWidth":2,
   "outlineContrast":7,"outlineTreeContrast":7,"textContrast":8,"minHeight":44 if desired or label=="mobile" else 36,
   "transitionMs":0,"visibleWithinTree":True,"help":"Up Down Home End Enter Space" if desired else "",
   "helpVisible":desired,"treeRole":"tree"}
  def f(i,k):return dict(scene=i,serial=k,name=["glTF PBR Gallery","Physical PBR Matrix"][i],backend="CPU · Rust/WASM",
   width=256,height=128,uniqueColors=50,rgbaSha256=str(i+1)*64)
  return dict(label=label,width=w,height=h,gallery=f(0,1),pbr=f(1,2),switched=f(0,4),galleryInitial=s(gallery),initial=s(pbr),
   enterTree=s(pbr,0),leaveTree=s(pbr,license=True) if desired else s(pbr,1),reenterTree=s(pbr,0),leaveBackward=s(pbr,id="clear-pick"),
   activation=[dict(key=k,index=i,before=s(pbr,i,prior),after=s(pbr,i if desired else -1,i),rowReplaced=True,access=a(i if desired else -1)) for (k,i),prior in zip(ACT,(-1,2),strict=True)],
   navigation=[{"key":k,"from":b,"to":t,"event":{"key":k,"index":b,"prevented":desired},"before":s(pbr,b,3),"after":s(pbr,t if desired else b,3)} for k,b,t in NAV],
   accessBefore=s(pbr,2,3),accessAfter=s(pbr,36 if desired else 2,3),access=a(36 if desired else 2),
   clear=s(pbr,id="clear-pick"),picks=[{"fraction":FRACTIONS[0],"frame":f(1,3),"state":s(pbr,select=4,id="viewport")}],
   departing=s(pbr,36,4),externalScene={"isSceneButton":True,"activeId":""},reloaded=s(fresh),resetFocus=s(fresh,0))
 return {"schema":"tria-r64-studio-hierarchy-keyboard-v1","scope":SCOPE,"source":cfg,"playwright":"1.62.1","browser":"151.0.1.2","views":[view(*v) for v in VIEWS],"signals":{"errors":[],"external":[],"http":[]},"targetPassed":desired},cfg
def self_test():
 def encode(r):return json.dumps(r).encode()
 for desired in (False,True):
  r,cfg=synthetic(desired)
  assert inspect(encode(r),cfg,0 if desired else 1)["classification"]==("observed_no_gap" if desired else "confirmed_guarded_old_focus_navigation_gap")
 r,cfg=synthetic(True)
 old,oc=synthetic(False)
 hosted={k:v for k,v in oc.items() if k not in ("mode","providerArtifact")}
 hosted.update(mode="hosted-build",acceptedMain="0ee78676809bbe507e9ff48d6924e01a017a0df1",acceptedTree="f948f958f91e5d276e5efb52dd2dd5108f98a4da",
  templateSha256="f75e4b3f05c478fc962c98f488f3eddc00fd7c67c798ab873258940b19c186c0",
  studioInputCount=213,studioInputSha256="c9f4c1351e01835b0ff21afa6cfebe2c9ea3f231ac85fa5e36bd523749828b61",
  studioBindingSha256="6"*64,embeddedWasmSha256="7"*64,buildRunId=1,buildRunAttempt=1,buildJobName="test")
 old["source"]=hosted
 assert inspect(encode(old),hosted,1)["classification"]=="confirmed_guarded_old_focus_navigation_gap"
 for key,value in (("providerArtifact",1),("buildRunId",0),("templateSha256","8"*64),("studioInputCount",212)):
  cfg_bad={**hosted,key:value};mutant=deepcopy(old);mutant["source"]=cfg_bad
  try:inspect(encode(mutant),cfg_bad,1)
  except AssertionError:pass
  else:raise AssertionError("Malformed hosted proof mode accepted")
 def bad(f,rc=0,c=None):
  x=deepcopy(r);f(x)
  try:inspect(encode(x),cfg if c is None else c,rc)
  except (AssertionError,KeyError,TypeError,ValueError):return
  raise AssertionError("Malformed synthetic receipt was admitted")
 bad(lambda x:x["signals"]["errors"].append("error"))
 bad(lambda x:x["signals"]["external"].append("network"))
 bad(lambda x:x["signals"]["http"].append("http"))
 bad(lambda x:x["views"].pop())
 bad(lambda x:x["views"][0]["pbr"].update(uniqueColors=1))
 bad(lambda x:x["views"][0]["activation"][0]["after"]["native"][2].update(selected=False))
 bad(lambda x:x["views"][0]["activation"][0].update(rowReplaced=False))
 bad(lambda x:x["views"][0]["navigation"][0]["after"]["camera"].update(yaw=1))
 bad(lambda x:x["views"][0]["navigation"][0]["event"].update(prevented=False))
 bad(lambda x:x["views"][0]["initial"]["rows"][0].update(level="5"))
 bad(lambda x:x["views"][0]["access"].update(minHeight=36))
 bad(lambda x:x["views"][0]["access"].update(outlineTreeContrast=2.9))
 bad(lambda x:x["views"][0]["access"].update(helpVisible=False))
 bad(lambda x:x["views"][0]["clear"]["active"].update(id="tree"))
 bad(lambda x:x["views"][0]["picks"][0]["state"]["active"].update(id="tree"))
 bad(lambda x:x["views"][0]["reloaded"]["native"][0].update(id=0))
 bad(lambda x:None,rc=1)
 bad(lambda x:None,c={**cfg,"studioSha256":"5"*64})
 old,_=synthetic(False);mixed=deepcopy(r);mixed["views"][0]=old["views"][0]
 try:inspect(encode(mixed),cfg,0)
 except AssertionError:pass
 else:raise AssertionError("mixed old/desired admitted")
 print("Parser-only synthetic checks: 3 valid classifications (including hosted mode); 23 malformed/mixed receipts rejected. No actual browser/native claim.")
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true")
 p.add_argument("--raw",type=Path);p.add_argument("--config",type=Path);p.add_argument("--runner-exit",type=Path)
 p.add_argument("--expect",choices=("old","desired"));a=p.parse_args()
 if a.self_test:self_test();return
 assert a.raw and a.config and a.runner_exit and a.expect
 rc=a.runner_exit.read_text().strip();assert re.fullmatch(r"(?:0|1)",rc)
 result=inspect(a.raw.read_bytes(),json.loads(a.config.read_bytes()),int(rc))
 assert result["classification"]==("confirmed_guarded_old_focus_navigation_gap" if a.expect=="old" else "observed_no_gap")
 print(json.dumps(result,indent=2))
if __name__=="__main__":main()
