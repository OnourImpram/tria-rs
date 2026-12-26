"""R65 independent test-only parser: actual old/desired keyboard bypass.

Old exact missing first-tab Studio affordance is classified only after every
landing/route/native control passes. Mixed or malformed observations reject.
No GPU availability guarantee, no actual browser claim from --self-test.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys

SCOPE = "Actual native Studio keyboard bypass and startup route preservation; no GPU availability certification"
SKIP = "studio-skip-viewport"
PREFIX = "/tria-rs/"
ROUTES = [
    ("direct-cpu","desktop",1440,900,"studio/","physics-sandbox","#cpu",5,"6-DOF Physics Sandbox","Enter"),
    ("legacy-cpu","mobile",390,844,"","physical-pbr-matrix","#cpu",1,"Physical PBR Matrix","Space"),
    ("legacy-webgl2","desktop",1440,900,"","gltf-pbr-gallery","#webgl2",0,"glTF PBR Gallery","Enter"),
    ("direct-auto","mobile",390,844,"studio/","physical-pbr-matrix","",1,"Physical PBR Matrix","Space"),
]
LANDINGS = [("landing-desktop",1440,900,False),("landing-mobile",390,844,False),("landing-no-js",390,844,True)]
OLD_TRACE_FILE=Path(__file__).with_name("old-tab-trace.json")
OLD_TRACE_SHA256="0af0bb40d7c0b9212a1daa6601946bbe8e4919544faf81427a20f51398b365a2"
# Actual V4 diagnostic origination is pinned, not a guessed tab sequence.
assert hashlib.sha256(OLD_TRACE_FILE.read_bytes()).hexdigest()==OLD_TRACE_SHA256
OLD_PROOF=json.loads(OLD_TRACE_FILE.read_bytes())
assert OLD_PROOF["schema"]=="tria-r65-old-natural-tab-trace-v1"
assert OLD_PROOF["provider"]["rawSha256"]=="1cbed830ecfeeefd6f8beb139536c6cce51afb5a86aa15c410ae6eeca0c17451"
OLD_TRACE=OLD_PROOF["routes"]
assert [(n,len(rows),rows[0]["id"]) for n,rows in OLD_TRACE.items()]==[
 ("direct-cpu",32,"play"),("legacy-cpu",28,"play"),("legacy-webgl2",7,"home-link"),("direct-auto",7,"home-link")]

FILES = ["apps/site/index.html","apps/site/landing.css","apps/site/landing.js","apps/studio/index.html",
         "scripts/r65-studio-skip/skip-browser.cjs","scripts/r65-studio-skip/verify-skip.py","scripts/r65-studio-skip/old-tab-trace.json"]
SHA = lambda s: isinstance(s,str) and bool(re.fullmatch(r"[0-9a-f]{64}",s))
GIT = lambda s: isinstance(s,str) and bool(re.fullmatch(r"[0-9a-f]{40}",s))
integer = lambda n: type(n) is int
number = lambda n: type(n) in (int,float) and math.isfinite(n)
H = lambda b: hashlib.sha256(b).hexdigest()


def keys(d, seq):
    assert isinstance(d,dict) and set(d)==set(seq), (set(d),set(seq))


def addr(a, path, query, fragment):
    keys(a,("path","search","hash","historyLength","navigationEntries","timeOrigin"))
    assert (a["path"],a["search"],a["hash"])==(path,query,fragment)
    assert integer(a["historyLength"]) and a["historyLength"]>=1
    assert a["navigationEntries"]==1 and number(a["timeOrigin"]) and a["timeOrigin"]>0


def active(a):
    keys(a,("id","tag","cls","text","href","inHeader","inMain","focusVisible","path","documentHasFocus"))
    assert all(isinstance(a[k],str) for k in ("id","tag","cls","text","path")) and a["path"].startswith("html")
    assert a["href"] is None or isinstance(a["href"],str)
    assert all(type(a[k]) is bool for k in ("inHeader","inMain","focusVisible","documentHasFocus"))
    assert not (a["inHeader"] and a["inMain"])


def trace_identity(a):
    # Dynamic renderer status or control telemetry text is not an identity
    # on a named element. For anonymous buttons/SUMMARY/BODY retain actual
    # text as well as exact path, tag, focus-visible and document focus.
    return {**{k:a[k] for k in ("id","tag","path","documentHasFocus","focusVisible","inHeader","inMain")},
            "anonymousText":a["text"] if not a["id"] else None}


def access(a,w,h):
    keys(a,("rect","viewport","scrollWidth","visibility","display","focusVisible","outlineStyle","outlineWidth",
        "outlineContrast","outlineParentContrast","textContrast","transitionMs","fullyVisible"))
    keys(a["rect"],("x","y","width","height"))
    assert all(number(v) for v in a["rect"].values()) and min(a["rect"]["width"],a["rect"]["height"])>0
    assert a["viewport"]==[w,h] and number(a["scrollWidth"]) and a["scrollWidth"]<=w+1
    assert a["visibility"]=="visible" and a["display"]!="none"
    assert isinstance(a["outlineStyle"],str) and type(a["focusVisible"]) is type(a["fullyVisible"]) is bool
    assert all(number(a[k]) and a[k]>=0 for k in ("outlineWidth","outlineContrast","outlineParentContrast","textContrast","transitionMs"))


def focus_target(a,w,h):
    access(a,w,h)
    return (a["focusVisible"] and a["fullyVisible"] and min(a["rect"]["width"],a["rect"]["height"])>=44 and
            a["outlineStyle"]!="none" and a["outlineWidth"]>=2 and
            min(a["outlineContrast"],a["outlineParentContrast"])>=3 and a["textContrast"]>=4.5 and a["transitionMs"]==0)


def frame(f,id,name):
    keys(f,("scene","serial","backend","name","w","h","uniqueColors","rgbaSha256"))
    assert (f["scene"],f["backend"],f["name"])==(id,"CPU · Rust/WASM",name)
    assert all(integer(f[k]) and f[k]>0 for k in ("w","h","serial"))
    assert integer(f["uniqueColors"]) and 32<f["uniqueColors"]<=f["w"]*f["h"] and SHA(f["rgbaSha256"])


def state(s,id,name,frag):
    keys(s,("scene","name","picked","tree","camera","engine","preference","backend","forcedCpu","forcedWebGl2"))
    assert (s["scene"],s["name"])==(id,name)
    assert s["forcedCpu"] is (frag=="#cpu") and s["forcedWebGl2"] is (frag=="#webgl2")
    assert s["preference"]=={"#cpu":"cpu","#webgl2":"webgl2","":"auto"}[frag]
    assert s["engine"] in ("auto","cpu") and isinstance(s["backend"],str) and s["backend"]
    assert isinstance(s["picked"],str) and isinstance(s["tree"],list) and len(s["tree"])>=2
    ids=[]
    for n in s["tree"]:
        keys(n,("id","name","depth","visible","selected"))
        assert integer(n["id"]) and n["id"]>=0 and integer(n["depth"]) and n["depth"]>=0
        assert isinstance(n["name"],str) and type(n["visible"]) is bool and type(n["selected"]) is bool
        ids.append(n["id"])
    assert len(ids)==len(set(ids))
    picked=[n["name"] for n in s["tree"] if n["selected"]]
    assert len(picked)<=1 and s["picked"]==(picked[0] if picked else "—")
    keys(s["camera"],("yaw","pitch","zoom","time","playing"))
    assert all(number(s["camera"][k]) for k in ("yaw","pitch","zoom","time")) and s["camera"]["playing"] is False


def landing(v,spec):
    label,w,h,njs=spec
    keys(v,("label","w","h","noJS","before","first","focused","activated","after","next","anchor","staticScenes","iframeBeforeUserStart"))
    assert (v["label"],v["w"],v["h"],v["noJS"])==(label,w,h,njs)
    for a in ("first","activated","next"):active(v[a])
    assert v["first"]["cls"]=="skip-link" and v["first"]["href"]=="#main" and v["first"]["focusVisible"]
    assert v["next"]["inMain"] and not v["next"]["inHeader"] and v["next"]["href"]=="studio/"
    access(v["focused"],w,h);assert v["focused"]["fullyVisible"] and v["focused"]["focusVisible"]
    before,after=v["before"],v["after"]
    # The existing JS landing URLSearchParams serialization is observed to
    # produce + for this exact space; without JS the original %20 remains.
    # Require the literal per-lane value at all three points, not generic
    # normalization. The Studio route/no-JS guards retain their exact %20.
    q="?keep=opaque%20value" if njs else "?keep=opaque+value"
    addr(before,PREFIX,q,"");addr(after,PREFIX,q,"#main");addr(v["anchor"],PREFIX,q,"#quickstart")
    assert before["timeOrigin"]==after["timeOrigin"]
    assert v["staticScenes"]==10 and v["iframeBeforeUserStart"] is False
    return {"view":label,"existingNativeSkip":True,"mainSequentialFocus":True,"deepAnchorPreserved":True}


def route(v,spec):
    label,view,w,h,entry,slug,frag,id,name,key=spec
    keys(v,("label","view","w","h","entry","slug","hash","id","name","key","route","initial","firstBefore","first","count",
        "tabPath","bypass","destination","destinationAccess","afterNavigation","afterState","cpuBefore","cpuAfter",
        "cpuControl","orbitBefore","orbit","orbitAfter","finalAddress"))
    assert tuple(v[k] for k in ("label","view","w","h","entry","slug","hash","id","name","key"))==spec
    q="?scene="+slug+"&keep=opaque%20value"
    for k in ("route","afterNavigation","finalAddress"):addr(v[k],PREFIX+"studio/",q,frag)
    assert v["route"]==v["afterNavigation"]==v["finalAddress"],"Route, query, hash, history, or document identity changed"
    for k in ("initial","afterState","orbitBefore","orbitAfter"):state(v[k],id,name,frag)
    for k in ("firstBefore","first","destination"):active(v[k])
    assert v["firstBefore"]["tag"]=="BODY" and v["firstBefore"]["documentHasFocus"]
    assert v["destination"]["id"]=="viewport" and v["destination"]["focusVisible"]
    access(v["destinationAccess"],w,h);assert v["destinationAccess"]["focusVisible"] and v["destinationAccess"]["outlineWidth"]>=2
    assert v["initial"]==v["afterState"],"Skip/tab navigation altered scene, backend preference, camera, animation or picks"
    c,o=v["cpuControl"],v["orbit"]
    frame(c,id,name);frame(o,id,name)
    assert o["serial"]>c["serial"] and c["rgbaSha256"]!=o["rgbaSha256"] and (c["w"],c["h"])==(o["w"],o["h"])
    b,a=v["orbitBefore"],v["orbitAfter"]
    assert b["engine"]==a["engine"]=="cpu" and b["backend"]==a["backend"]=="CPU · Rust/WASM"
    assert b["camera"]["yaw"]!=a["camera"]["yaw"]
    assert {k:x for k,x in b["camera"].items() if k!="yaw"}=={k:x for k,x in a["camera"].items() if k!="yaw"}
    assert b["picked"]==a["picked"] # visibility/culling telemetry may naturally change after orbit
    if frag=="#cpu":
        frame(v["cpuBefore"],id,name);frame(v["cpuAfter"],id,name)
        assert (v["cpuBefore"]["rgbaSha256"],v["cpuBefore"]["w"],v["cpuBefore"]["h"])==(v["cpuAfter"]["rgbaSha256"],v["cpuAfter"]["w"],v["cpuAfter"]["h"])
        assert v["cpuBefore"]["rgbaSha256"]==c["rgbaSha256"]
    else:assert v["cpuBefore"] is v["cpuAfter"] is None
    assert integer(v["count"]) and v["count"] in (0,1)
    if v["count"]==0:
        assert v["bypass"] is None
        expected=OLD_TRACE[label]
        assert len(v["tabPath"])==len(expected)
        for x in v["tabPath"]:active(x)
        assert [trace_identity(x) for x in v["tabPath"]]==expected,"Natural old Tab path differs from exact V4 observed route"
        assert v["tabPath"][0]==v["first"] and v["tabPath"][-1]==v["destination"] and v["destination"]["inMain"]
        assert len({(x["path"],x["documentHasFocus"]) for x in v["tabPath"]})==len(expected)
        classification="old"
    else:
        s=v["bypass"]
        keys(s,("key","focused","header","returned","beforeActivation","afterActivation","beforeState","afterState"))
        assert not v["tabPath"] and v["first"]["id"]==SKIP and v["first"]["tag"]=="BUTTON" and v["first"]["focusVisible"]
        assert s["key"]==key and focus_target(s["focused"],w,h)
        for x in ("header","returned"):active(s[x])
        assert s["header"]["id"]=="home-link" and s["header"]["inHeader"]
        assert s["returned"]["id"]==SKIP
        assert s["beforeActivation"]==s["afterActivation"]==v["route"]
        assert s["beforeState"]==s["afterState"]==v["initial"]
        assert v["destinationAccess"]["outlineStyle"]!="none" and v["destinationAccess"]["outlineContrast"]>=3
        classification="desired"
    return {"route":label,"classification":classification,"startupPreference":v["initial"]["preference"],
        "actualCPU":True,"exactSkipState":True,"addressExact":True,"nativeOrbit":True,
        "cpuPixelsBeforeAfterExact":frag=="#cpu","nativeTabViewport":True,"naturalTabSteps":len(v["tabPath"]) if not v["count"] else None,
        "firstActualFocus":trace_identity(v["first"])}


def inspect(raw,rc):
    r=json.loads(raw)
    keys(r,("schema","scope","source","playwright","browser","landings","routes","noJS","signals","targetPassed"))
    assert r["schema"]=="tria-r65-studio-skip-v1" and r["scope"]==SCOPE
    assert r["playwright"]=="1.62.1" and re.fullmatch(r"\d+\.\d+\.\d+\.\d+",r["browser"])
    assert r["signals"]=={"errors":[],"external":[],"http":[]} and type(r["targetPassed"]) is bool
    assert len(r["landings"])==len(LANDINGS) and len(r["routes"])==len(ROUTES)
    ls=[landing(v,s) for v,s in zip(r["landings"],LANDINGS,strict=True)]
    rs=[route(v,s) for v,s in zip(r["routes"],ROUTES,strict=True)]
    kinds={x["classification"] for x in rs};assert len(kinds)==1,"Mixed old/desired bypass result"
    desired=kinds=={"desired"};assert r["targetPassed"]==desired and rc==(0 if desired else 1)
    no=r["noJS"];keys(no,("before","after","count","visible","first","notice"))
    addr(no["before"],PREFIX+"studio/","?scene=physics-sandbox&keep=opaque%20value","#cpu")
    assert no["after"]==no["before"] and no["count"]==(1 if desired else 0) and no["visible"] is False
    active(no["first"]);assert no["first"]["id"]!=SKIP
    assert "Enable JavaScript and WebAssembly" in no["notice"]
    return {"scope":SCOPE,"classification":"observed_no_gap" if desired else "confirmed_guarded_old_missing_studio_skip",
            "runnerExit":rc,"rawBytes":len(raw),"rawSha256":H(raw),"browser":r["browser"],"playwright":r["playwright"],
            "landingControls":ls,"routeControls":rs,"noJSRoutePreserved":True,"allExact":True}


def verify_source(raw,test_source,build_source,pages,binding_path,expected,expect):
    # The combined test fixture checkout may include unrelated Rust test
    # modules. Bind genuine old built bytes to pristine accepted main instead,
    # while independently pinning the exact hosted test checkout.
    test_root=test_source.resolve()
    root=build_source.resolve()
    sys.path.insert(0,str(root/"scripts"))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    git=lambda location,*args:subprocess.check_output(["git","-C",str(location),*args])
    r=json.loads(raw);s=r["source"]
    keys(s,("commit","tree","buildCommit","buildTree","buildRunId","buildAttempt","buildJob","files","studio","binding","studioInputCount","studioInputSha256","embeddedWasmSha256"))
    for k in ("commit","tree","buildCommit","buildTree"):assert GIT(s[k])
    for k in ("buildRunId","buildAttempt"):assert integer(s[k]) and s[k]>0
    assert re.fullmatch(r"[A-Za-z0-9_-]+",s["buildJob"])
    assert {k:s[k] for k in ("commit","tree","buildCommit","buildTree","buildRunId","buildAttempt","buildJob")}==expected
    assert git(test_root,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[s["commit"],s["tree"]]
    assert git(root,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[s["buildCommit"],s["buildTree"]]
    if expect=="old":
        assert (s["buildCommit"],s["buildTree"])==("22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b","932a4155d861d4b64e1c8369b5b5869dfced3be6")
        assert (s["studioInputCount"],s["studioInputSha256"])==(215,"bb2b425029d943ba6ef5c2e71c3871794b13f2780c7da50b9743128d485dc22e")
    assert set(s["files"])==set(FILES)
    for n,pin in s["files"].items():
        location=root if n.startswith("apps/") else test_root
        b=(location/n).read_bytes();assert b==git(location,"show","HEAD:"+n)
        assert pin=={"bytes":len(b),"sha256":H(b)},n
    for n in ("index.html","landing.css","landing.js"):
        assert (pages/n).read_bytes()==(root/"apps/site"/n).read_bytes()
    b=binding_path.read_bytes();studio=pages/"studio/index.html";html=studio.read_bytes()
    assert s["binding"]=={"bytes":len(b),"sha256":H(b)}
    assert s["studio"]=={"bytes":len(html),"sha256":H(html)}
    binding=json.loads(b);names={n for n,p in project(root)}
    verify_binding(root,names,"studio",binding,{STUDIO:studio})
    for n,h in binding["inputs"]["files"].items():assert H(git(root,"show","HEAD:"+n))==h,n
    assert (s["studioInputCount"],s["studioInputSha256"])==(len(binding["inputs"]["files"]),binding["inputs"]["sha256"])
    assert validate_studio(studio)==binding["embedded_wasm_sha256"]==s["embeddedWasmSha256"]
    return s


def self_test():
    # Fully synthetic parser-only fixtures. Never an actual native witness.
    def address(path,query,hash):
        return {"path":path,"search":query,"hash":hash,"historyLength":1,
                "navigationEntries":1,"timeOrigin":12.5}
    def focus(id="",tag="BUTTON",cls="",href=None,header=False,main=False):
        return {"id":id,"tag":tag,"cls":cls,"text":"synthetic","href":href,
                "inHeader":header,"inMain":main,"focusVisible":True,
                "path":"html > body:nth-of-type(1) > "+tag.lower()+":nth-of-type(1)","documentHasFocus":True}
    def old_focus(a):
        return {**{k:a[k] for k in ("id","tag","path","documentHasFocus","focusVisible","inHeader","inMain")},
                "cls":"","href":"../" if a["id"]=="home-link" else None,
                "text":a["anonymousText"] if a["anonymousText"] is not None else "synthetic named"}
    def accessible(w,h):
        return {"rect":{"x":4,"y":4,"width":50,"height":44},"viewport":[w,h],
                "scrollWidth":w,"visibility":"visible","display":"block","focusVisible":True,
                "outlineStyle":"solid","outlineWidth":2,"outlineContrast":5,
                "outlineParentContrast":4,"textContrast":8,"transitionMs":0,"fullyVisible":True}
    def landing_fixture(spec):
        label,w,h,no=spec;q="?keep=opaque%20value" if no else "?keep=opaque+value"
        return {"label":label,"w":w,"h":h,"noJS":no,"before":address(PREFIX,q,""),
                "first":focus(tag="A",cls="skip-link",href="#main"),"focused":accessible(w,h),
                "activated":focus(tag="BODY"),"after":address(PREFIX,q,"#main"),
                "next":focus(tag="A",href="studio/",main=True),"anchor":address(PREFIX,q,"#quickstart"),
                "staticScenes":10,"iframeBeforeUserStart":False}
    def route_fixture(spec,desired):
        l,view,w,h,entry,slug,frag,id,name,key=spec
        q="?scene="+slug+"&keep=opaque%20value";a=address(PREFIX+"studio/",q,frag)
        n={"scene":id,"name":name,"picked":"—","tree":[
                {"id":1,"name":"scene","depth":0,"visible":True,"selected":False},
                {"id":2,"name":"node","depth":1,"visible":True,"selected":False}],
           "camera":{"yaw":1,"pitch":0,"zoom":1,"time":0,"playing":False},
           "engine":"cpu" if frag=="#cpu" else "auto","backend":"CPU · Rust/WASM" if frag=="#cpu" else "WebGL2",
           "preference":{"#cpu":"cpu","#webgl2":"webgl2","":"auto"}[frag],
           "forcedCpu":frag=="#cpu","forcedWebGl2":frag=="#webgl2"}
        cpu=deepcopy(n);cpu.update(engine="cpu",backend="CPU · Rust/WASM")
        moved=deepcopy(cpu);moved["camera"]["yaw"]=1.1
        f={"scene":id,"name":name,"backend":"CPU · Rust/WASM","serial":1,"w":100,"h":80,"uniqueColors":50,"rgbaSha256":"a"*64}
        orbit={**f,"serial":2,"rgbaSha256":"b"*64}
        path=[old_focus(x) for x in OLD_TRACE[l]]
        first=focus(SKIP) if desired else path[0]
        end=focus("viewport",tag="DIV",main=True) if desired else path[-1]
        bypass={"key":key,"focused":accessible(w,h),"header":focus("home-link",tag="A",href="../",header=True),"returned":first,
                "beforeActivation":a,"afterActivation":a,"beforeState":n,"afterState":n} if desired else None
        return dict(zip(("label","view","w","h","entry","slug","hash","id","name","key"),spec),
              route=a,initial=n,firstBefore=focus(tag="BODY"),first=first,count=int(desired),
              tabPath=[] if desired else path,bypass=bypass,destination=end,destinationAccess=accessible(w,h),
              afterNavigation=a,afterState=n,cpuBefore=f if frag=="#cpu" else None,cpuAfter=f if frag=="#cpu" else None,
              cpuControl=f,orbitBefore=cpu,orbit=orbit,orbitAfter=moved,finalAddress=a)
    def receipt(desired):
        a=address(PREFIX+"studio/","?scene=physics-sandbox&keep=opaque%20value","#cpu")
        return {"schema":"tria-r65-studio-skip-v1","scope":SCOPE,"source":{},"playwright":"1.62.1","browser":"151.0.0.1",
                "landings":[landing_fixture(s) for s in LANDINGS],
                "routes":[route_fixture(s,desired) for s in ROUTES],
                "noJS":{"before":a,"after":a,"count":int(desired),"visible":False,"first":focus("engine",tag="SELECT",header=True),
                        "notice":"Enable JavaScript and WebAssembly"},"signals":{"errors":[],"external":[],"http":[]},"targetPassed":desired}
    def enc(r):return json.dumps(r).encode()
    good=receipt(True);old=receipt(False)
    assert inspect(enc(good),0)["classification"]=="observed_no_gap"
    assert inspect(enc(old),1)["classification"]=="confirmed_guarded_old_missing_studio_skip"
    def reject(f,rc=0):
        # Reencode first to avoid shared object aliasing in synthetic fixtures.
        r=json.loads(enc(good));f(r)
        try:inspect(enc(r),rc)
        except (AssertionError,KeyError,ValueError,TypeError):return
        raise AssertionError("Malformed or mixed synthetic skip proof accepted")
    reject(lambda r:r["routes"].pop())
    reject(lambda r:r["routes"].reverse())
    reject(lambda r:r["routes"].__setitem__(0,old["routes"][0]))
    reject(lambda r:r["routes"][0]["afterNavigation"].update(hash="#viewport"))
    reject(lambda r:r["routes"][1]["afterNavigation"].update(search=""))
    reject(lambda r:r["routes"][2]["finalAddress"].update(historyLength=2))
    reject(lambda r:r["routes"][0]["bypass"]["afterActivation"].update(timeOrigin=17))
    reject(lambda r:r["routes"][0]["afterState"]["camera"].update(yaw=2))
    reject(lambda r:r["routes"][0]["cpuAfter"].update(rgbaSha256="c"*64))
    reject(lambda r:r["routes"][2]["bypass"]["focused"]["rect"].update(height=43))
    reject(lambda r:r["routes"][1]["bypass"]["focused"].update(outlineContrast=2.9))
    reject(lambda r:r["routes"][3]["destination"].update(id="engine"))
    reject(lambda r:r["routes"][2]["initial"].update(preference="cpu"))
    reject(lambda r:r["routes"][0]["orbit"].update(serial=1))
    reject(lambda r:r["routes"][0]["orbit"].update(rgbaSha256="a"*64))
    reject(lambda r:r["routes"][0]["orbitBefore"]["camera"].update(playing=True))
    reject(lambda r:r["landings"][1]["next"].update(inHeader=True))
    reject(lambda r:r["landings"][0]["before"].update(search="?keep=opaque%20value"))
    reject(lambda r:r["landings"][1]["after"].update(search="?keep=opaque%20value"))
    reject(lambda r:r["landings"][2]["anchor"].update(search="?keep=opaque+value"))
    reject(lambda r:r["routes"][0]["route"].update(search="?scene=physics-sandbox&keep=opaque+value"))

    reject(lambda r:r["noJS"].update(visible=True))
    reject(lambda r:r["signals"]["external"].append("unexpected"))
    reject(lambda r:r["signals"]["http"].append("unexpected"))
    reject(lambda r:r["signals"]["errors"].append("unexpected"))
    reject(lambda r:r.update(targetPassed=False))
    reject(lambda r:None,rc=1)
    def reject_old(f):
        r=json.loads(enc(old));f(r)
        try:inspect(enc(r),1)
        except (AssertionError,KeyError,ValueError,TypeError):return
        raise AssertionError("Unobserved or forged old natural path accepted")
    reject_old(lambda r:r["routes"][0]["tabPath"].pop(9))
    reject_old(lambda r:r["routes"][0]["tabPath"][9].update(path="html > bad"))
    reject_old(lambda r:r["routes"][0]["tabPath"][9].update(text="wrong anonymous control"))
    reject_old(lambda r:r["routes"][0]["tabPath"][24].update(documentHasFocus=True))
    reject_old(lambda r:r["routes"][1]["tabPath"][0].update(id="home-link"))
    reject_old(lambda r:r["routes"][2]["tabPath"].insert(1,r["routes"][2]["tabPath"][0]))
    print("Parser-only synthetic checks: 2 exact old/desired classifications; 33 malformed/mixed rejected. No actual browser claim.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--raw",type=Path);p.add_argument("--runner-exit",type=Path)
    p.add_argument("--test-source",type=Path);p.add_argument("--build-source",type=Path);p.add_argument("--pages",type=Path)
    p.add_argument("--binding",type=Path);p.add_argument("--expected-host",type=Path)
    p.add_argument("--expect",choices=["old","desired"])
    a=p.parse_args()
    if a.self_test:self_test();return
    assert a.raw and a.runner_exit and a.test_source and a.build_source and a.pages and a.binding and a.expected_host and a.expect
    raw=a.raw.read_bytes()
    rc=a.runner_exit.read_text().strip();assert rc in ("0","1")
    result=inspect(raw,int(rc))
    assert result["classification"]==("observed_no_gap" if a.expect=="desired" else "confirmed_guarded_old_missing_studio_skip")
    result["source"]=verify_source(raw,a.test_source,a.build_source,a.pages,a.binding,json.loads(a.expected_host.read_bytes()),a.expect)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
