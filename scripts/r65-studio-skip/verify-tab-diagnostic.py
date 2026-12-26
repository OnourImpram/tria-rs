"""Pure independent R65 V4 diagnostic reader. Not the formal old/green oracle."""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("formal",HERE/"verify-skip.py")
# Pure standalone parser self-test needs no checkout of unchanged formal guard.
F=None
BASE="22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b"
TREE="932a4155d861d4b64e1c8369b5b5869dfced3be6"
SCOPE="Diagnostic only: actual finite natural Tab paths and separate explicit native viewport positive, no old/desired claim"
ID="studio-skip-viewport"
ROUTES=[
 ("direct-cpu","desktop",1440,900,"studio/","physics-sandbox","#cpu",5,"6-DOF Physics Sandbox"),
 ("legacy-cpu","mobile",390,844,"","physical-pbr-matrix","#cpu",1,"Physical PBR Matrix"),
 ("legacy-webgl2","desktop",1440,900,"","gltf-pbr-gallery","#webgl2",0,"glTF PBR Gallery"),
 ("direct-auto","mobile",390,844,"studio/","physical-pbr-matrix","",1,"Physical PBR Matrix"),
]
FILES=["skip-browser.cjs","verify-skip.py","diagnose-tab-path.cjs","verify-tab-diagnostic.py"]
H=lambda b:hashlib.sha256(b).hexdigest()
integer=lambda n:type(n) is int
number=lambda n:type(n) in (float,int) and math.isfinite(n)


def keys(o,k):
    assert isinstance(o,dict) and set(o)==set(k),(set(o),set(k))


def active(a):
    keys(a,("tag","id","path","tabIndex","role","type","href","ariaLabel","text","focusVisible","documentHasFocus","inHeader","inViewport"))
    assert all(isinstance(a[k],str) for k in ("tag","id","path","text")) and a["path"].startswith("html")
    assert integer(a["tabIndex"])
    assert all(a[k] is None or isinstance(a[k],str) for k in ("role","type","href","ariaLabel"))
    assert all(type(a[k]) is bool for k in ("focusVisible","documentHasFocus","inHeader","inViewport"))


def inventory(items):
    assert isinstance(items,list) and items
    paths=[]
    for i,a in enumerate(items):
        keys(a,("index","tag","id","path","tabIndex","tabAttribute","type","href","role","ariaLabel","text","disabled",
                "hiddenAttribute","hiddenAncestor","inertAncestor","display","visibility","clientRects","rect","inHeader","inViewport"))
        assert a["index"]==i and integer(a["tabIndex"]) and integer(a["clientRects"]) and a["clientRects"]>=0
        assert all(isinstance(a[k],str) for k in ("tag","id","path","text","display","visibility"))
        assert all(a[k] is None or isinstance(a[k],str) for k in ("tabAttribute","type","href","role","ariaLabel"))
        assert all(type(a[k]) is bool for k in ("disabled","hiddenAttribute","hiddenAncestor","inertAncestor","inHeader","inViewport"))
        keys(a["rect"],("x","y","w","h"));assert all(number(v) for v in a["rect"].values())
        assert a["rect"]["w"]>=0 and a["rect"]["h"]>=0
        paths.append(a["path"])
    assert len(paths)==len(set(paths))
    viewport=[x for x in items if x["id"]=="viewport"]
    assert len(viewport)==1
    return viewport[0]


def trace(tabs,termination):
    assert isinstance(tabs,list) and 1<=len(tabs)<=128
    keys(termination,("reason","step","firstAt"))
    assert termination["step"]==len(tabs) and termination["reason"] in ("viewport","cycle","limit")
    seen={};duplicate=None
    for i,row in enumerate(tabs,1):
        keys(row,("step","active"));assert row["step"]==i
        a=row["active"];active(a);k=(a["path"],a["documentHasFocus"])
        if k in seen:
            assert i==len(tabs),"Unstopped repeated focus identity"
            duplicate=seen[k]
        else:seen[k]=i
        if a["id"]=="viewport":assert i==len(tabs)
    reason=termination["reason"]
    if reason=="viewport":
        assert tabs[-1]["active"]["id"]=="viewport" and termination["firstAt"] is None
    elif reason=="cycle":
        assert tabs[-1]["active"]["id"]!="viewport" and duplicate is not None and termination["firstAt"]==duplicate
    else:
        assert len(tabs)==128 and duplicate is None and termination["firstAt"] is None and tabs[-1]["active"]["id"]!="viewport"
    return {"termination":reason,"steps":len(tabs),"firstAt":termination["firstAt"],
            "firstActualFocus":tabs[0]["active"],"lastActualFocus":tabs[-1]["active"]}


def route(v,s):
    label,view,w,h,entry,slug,frag,id,name=s
    assert tuple(v[k] for k in ("label","view","w","h","entry","slug","hash","id","name"))==s
    if v["error"] is not None:
        assert isinstance(v["error"],str) and v["error"]
        for i,row in enumerate(v["tabs"],1):
            keys(row,("step","active"));assert row["step"]==i;active(row["active"])
        return {"route":label,"error":v["error"],"partialTabs":len(v["tabs"]),"complete":False}
    q="?scene="+slug+"&keep=opaque%20value"
    for key in ("route","afterNatural"):F.addr(v[key],"/tria-rs/studio/",q,frag)
    F.state(v["initial"],id,name,frag);F.state(v["afterNaturalState"],id,name,frag)
    active(v["initialFocus"]);active(v["afterNaturalFocus"])
    vp=inventory(v["inventory"]);assert vp==v["viewport"]
    inventory(v["inventoryAfter"])
    assert integer(v["skipCount"]) and v["skipCount"]>=0
    summary=trace(v["tabs"],v["termination"])
    assert v["afterNaturalFocus"]==v["tabs"][-1]["active"],"Actual last Tab/focus snapshot drift"
    assert v["route"]==v["afterNatural"],"Natural Tab trace modified route/document"
    natural_cpu=None
    if frag=="#cpu":
        F.frame(v["initialCpu"],id,name);F.frame(v["afterNaturalCpu"],id,name)
        natural_cpu=v["initialCpu"]["rgbaSha256"]==v["afterNaturalCpu"]["rgbaSha256"]
    else:assert v["initialCpu"] is v["afterNaturalCpu"] is None
    p=v["positive"];keys(p,("method","focusBefore","focused","focusAfter","cameraBefore","cameraAfter","cpuBefore","cpuAfter","addressAfter","ok"))
    assert p["method"]=="explicit existing viewport DOM focus; then real ArrowRight"
    for k in ("focusBefore","focused","focusAfter"):active(p[k])
    F.state(p["cameraBefore"],id,name,frag);F.state(p["cameraAfter"],id,name,frag)
    F.frame(p["cpuBefore"],id,name);F.frame(p["cpuAfter"],id,name)
    F.addr(p["addressAfter"],"/tria-rs/studio/",q,frag)
    ok=(p["focused"]["id"]==p["focusAfter"]["id"]=="viewport" and p["cpuAfter"]["serial"]>p["cpuBefore"]["serial"] and
        p["cpuBefore"]["rgbaSha256"]!=p["cpuAfter"]["rgbaSha256"] and
        p["cameraBefore"]["camera"]["yaw"]!=p["cameraAfter"]["camera"]["yaw"])
    assert p["ok"] is ok
    assert p["addressAfter"]==v["route"]
    return {"route":label,"initialActualFocus":v["initialFocus"],"viewportDom":vp,"skipElementCount":v["skipCount"],
      "naturalTrace":summary,"naturalCameraOrSceneExactlyUnchanged":v["initial"]==v["afterNaturalState"],"naturalCpuRGBAExact":natural_cpu,
      "explicitFocusNativeOrbit":ok,"complete":ok}


def verify_source(r,test,base,pages,binding_path,expected):
    t=test.resolve();root=base.resolve()
    host=r["host"]
    assert expected==host
    assert host["buildCommit"]==BASE and host["buildTree"]==TREE
    git=lambda p,*a:subprocess.check_output(["git","-C",str(p),*a])
    assert git(t,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[host["commit"],host["tree"]]
    assert git(root,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[BASE,TREE]
    assert r["compileOrigin"]=={"runId":51910477125,"jobId":160494371844,"artifactId":17897727140}
    paths={"scripts/r65-studio-skip/"+n for n in FILES};assert set(r["fixturePins"])==paths
    for n,pin in r["fixturePins"].items():
        b=(t/n).read_bytes();assert b==git(t,"show","HEAD:"+n) and pin=={"bytes":len(b),"sha256":H(b)}
    assert r["fixturePins"]["scripts/r65-studio-skip/skip-browser.cjs"]["sha256"]=="ef00c170cc7368557774d5a4d8f838d47eb1bcec037b24474db346921b44c55e"
    assert r["fixturePins"]["scripts/r65-studio-skip/verify-skip.py"]["sha256"]=="4b667b72af525c641990d660379881a69062c4e928027bde63ef17bf2cf58fdb"
    assert r["studio"]=={"bytes":3297532,"sha256":"428fc37041096b53c11691f5efecb0287e79b7bf9a01ab7b878211fdbb98183f"}
    assert r["binding"]=={"bytes":25541,"sha256":"cab9b6c1d0f54854e0265fa79651f9289d07965581b58453f8df48c3e58b6f30"}
    studio=pages/"studio/index.html";bb=binding_path.read_bytes();b=studio.read_bytes()
    assert r["studio"]=={"bytes":len(b),"sha256":H(b)} and r["binding"]=={"bytes":len(bb),"sha256":H(bb)}
    sys.path.insert(0,str(root/"scripts"))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    binding=json.loads(bb);names={n for n,p in project(root)}
    verify_binding(root,names,"studio",binding,{STUDIO:studio})
    assert len(binding["inputs"]["files"])==215 and binding["inputs"]["sha256"]=="bb2b425029d943ba6ef5c2e71c3871794b13f2780c7da50b9743128d485dc22e"
    for n,h in binding["inputs"]["files"].items():assert H(git(root,"show","HEAD:"+n))==h,n
    assert validate_studio(studio)==binding["embedded_wasm_sha256"]
    for n in ("index.html","landing.css","landing.js"):assert (pages/n).read_bytes()==git(root,"show","HEAD:apps/site/"+n)


def self_test():
    def a(id,n):
        return {"tag":"DIV","id":id,"path":"html > body:nth-of-type(1) > div:nth-of-type("+str(n)+")","tabIndex":0,
           "role":None,"type":None,"href":None,"ariaLabel":None,"text":"","focusVisible":True,"documentHasFocus":True,"inHeader":False,"inViewport":id=="viewport"}
    def rows(seq):return [{"step":i,"active":x} for i,x in enumerate(seq,1)]
    v=rows([a("header",1),a("",2),a("viewport",3)])
    c=rows([a("header",1),a("",2),a("header",1)])
    limit=rows([a("",i) for i in range(1,129)])
    assert trace(v,{"reason":"viewport","step":3,"firstAt":None})["steps"]==3
    assert trace(c,{"reason":"cycle","step":3,"firstAt":1})["firstAt"]==1
    assert trace(limit,{"reason":"limit","step":128,"firstAt":None})["steps"]==128
    def reject(data,termination):
        try:trace(data,termination)
        except (AssertionError,KeyError,TypeError,ValueError):return
        raise AssertionError("Malformed trace admitted")
    reject(v,{"reason":"cycle","step":3,"firstAt":1})
    reject(c,{"reason":"cycle","step":3,"firstAt":2})
    reject(v,{"reason":"viewport","step":2,"firstAt":None})
    reject(v[:2],{"reason":"limit","step":2,"firstAt":None})
    reject(v+rows([a("",4)]),{"reason":"viewport","step":4,"firstAt":None})
    reject(c+[{"step":4,"active":a("viewport",4)}],{"reason":"viewport","step":4,"firstAt":None})
    z=deepcopy(v);z[0]["step"]=0;reject(z,{"reason":"viewport","step":3,"firstAt":None})
    z=deepcopy(v);z[1]["active"]["documentHasFocus"]="true";reject(z,{"reason":"viewport","step":3,"firstAt":None})
    print("Pure diagnostic trace parser: 3 valid termination forms; 8 malformed traces rejected; no actual browser claim.")


def main():
    global F
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true")
    p.add_argument("--raw",type=Path);p.add_argument("--runner-exit",type=Path);p.add_argument("--test-source",type=Path)
    p.add_argument("--build-source",type=Path);p.add_argument("--pages",type=Path);p.add_argument("--binding",type=Path)
    p.add_argument("--expected-host",type=Path);a=p.parse_args()
    if a.self_test:self_test();return
    assert all((a.raw,a.runner_exit,a.test_source,a.build_source,a.pages,a.binding,a.expected_host))
    F=importlib.util.module_from_spec(spec);spec.loader.exec_module(F)
    raw=a.raw.read_bytes();r=json.loads(raw)
    keys(r,("schema","scope","host","compileOrigin","studio","binding","fixturePins","playwright","browser","routes","signals","completed"))
    assert r["schema"]=="tria-r65-studio-tab-diagnostic-v1" and r["scope"]==SCOPE
    assert r["playwright"]=="1.62.1" and re.fullmatch(r"\d+\.\d+\.\d+\.\d+",r["browser"])
    assert len(r["routes"])==4
    result=[route(v,s) for v,s in zip(r["routes"],ROUTES,strict=True)]
    complete=all(x["complete"] for x in result) and r["signals"]=={"errors":[],"external":[],"http":[]}
    assert r["completed"] is complete and int(a.runner_exit.read_text())==(0 if complete else 2)
    verify_source(r,a.test_source,a.build_source,a.pages,a.binding,json.loads(a.expected_host.read_bytes()))
    print(json.dumps({"scope":SCOPE,"classification":"diagnostic_actual_focus_path_observed" if complete else "diagnostic_incomplete",
          "rawBytes":len(raw),"rawSha256":H(raw),"host":r["host"],"compileOrigin":r["compileOrigin"],"routes":result,"signals":r["signals"]},indent=2))
    if not complete:sys.exit(2)


if __name__=="__main__":main()
