"""R66 test-only exact native focus-contained shortcut comparator.

Actual old admission requires all six outside-focus witnesses (three per view)
plus all healthy native controls. Mixed/invalid runs reject. Source and fresh
build provenance are independently bound; pure parser tests are not browser evidence.
"""
import argparse,hashlib,json,math,re,subprocess,sys,tempfile
from copy import deepcopy
from pathlib import Path

SCOPE="Actual native Studio shortcut isolation and existing keyboard controls; no GPU availability claim"
VIEWS=[("desktop",1440,900),("mobile",390,844)]
CASES=[("summary-space","license","Space"),("summary-enter","license","Enter"),("home-arrow","home-link","ArrowRight"),
       ("source-digit","preset-source-link","3"),("viewport","viewport",None),("play","play",None)]
NAMES={1:"Physical PBR Matrix",2:"4-Cascade CSM Shadows"}
OLD_COMMIT="7d3a5a56d7a3a470e930f78ccfe04a30d96c20cd"
OLD_TREE="9584d87ed75e6c1ee58935bb0ba0630d9d95c39c"
OLD_INPUT="d3a42add898fbd7dc481caf3e6a37ad543ebaf1b81f83414e10cb0dd5db18f2e"
OLD_ORIGIN="56acf5f0c88a0277d9f5d0cd5f7bc454671cbc431a4989615729e80bf7e1ddb6"
FILES=("apps/studio/index.html","scripts/r66-studio-shortcuts/shortcut-browser.cjs","scripts/r66-studio-shortcuts/verify-shortcuts.py")
SKIP="studio-skip-viewport"
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
is_sha=lambda x:isinstance(x,str) and bool(re.fullmatch("[0-9a-f]{64}",x))
is_git=lambda x:isinstance(x,str) and bool(re.fullmatch("[0-9a-f]{40}",x))
num=lambda x:type(x) in (int,float) and math.isfinite(x)

def keys(d,ls):assert isinstance(d,dict) and set(d)==set(ls),(set(d),set(ls))
def strict(raw):
    def pairs(ls):
        d={}
        for k,v in ls:assert k not in d;d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def regular(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
    return p.read_bytes()

def address(a):
    keys(a,("path","search","hash","historyLength","navigationEntries","timeOrigin"))
    assert (a["path"],a["search"],a["hash"])==("/tria-rs/studio/","?scene=physical-pbr-matrix&keep=opaque%20value","#cpu")
    assert type(a["historyLength"]) is int and a["historyLength"]>=1 and a["navigationEntries"]==1
    assert num(a["timeOrigin"]) and a["timeOrigin"]>0

def active(a,target=None):
    keys(a,("id","tag","path","license","focusVisible","documentHasFocus"))
    assert all(isinstance(a[k],str) for k in ("id","tag","path")) and a["path"].startswith("html")
    assert all(type(a[k]) is bool for k in ("license","focusVisible","documentHasFocus"))
    assert not a["license"] or a["tag"]=="SUMMARY"
    if target is not None:
        if target=="license":assert a["tag"]=="SUMMARY" and a["license"]
        else:
            tag={SKIP:"BUTTON","viewport":"DIV","play":"BUTTON","home-link":"A","preset-source-link":"A"}[target]
            assert a["id"]==target and a["tag"]==tag and not a["license"]
        assert a["focusVisible"] and a["documentHasFocus"]

def state(s):
    keys(s,("scene","name","picked","tree","camera","engine","preference","backend","forcedCpu","forcedWebGl2","licenseOpen"))
    assert type(s["scene"]) is int and NAMES.get(s["scene"])==s["name"]
    assert (s["engine"],s["preference"],s["backend"])==("cpu","cpu","CPU · Rust/WASM")
    assert s["forcedCpu"] is True and s["forcedWebGl2"] is False and type(s["licenseOpen"]) is bool
    assert isinstance(s["picked"],str) and isinstance(s["tree"],list) and len(s["tree"])>=2
    ids=[];selected=[]
    for row in s["tree"]:
        keys(row,("id","name","depth","visible","selected"))
        assert type(row["id"]) is int and row["id"]>=0 and type(row["depth"]) is int and row["depth"]>=0
        assert isinstance(row["name"],str) and type(row["visible"]) is bool and type(row["selected"]) is bool
        ids.append(row["id"])
        if row["selected"]:selected.append(row["name"])
    assert len(set(ids))==len(ids) and len(selected)<=1 and s["picked"]==(selected[0] if selected else "—")
    c=s["camera"];keys(c,("yaw","pitch","zoom","time","playing"))
    assert all(num(c[n]) for n in ("yaw","pitch","zoom","time")) and c["zoom"]>0 and c["time"]>=0 and type(c["playing"]) is bool

def equivalent(a,b,ignore_camera=(),license_change=False,visibility=False):
    for k in a:
        if k in ("camera","tree") or (license_change and k=="licenseOpen"):continue
        assert a[k]==b[k],k
    for k in a["camera"]:
        if k not in ignore_camera:assert a["camera"][k]==b["camera"][k],k
    ta,tb=a["tree"],b["tree"]
    if visibility:
        ta,tb=([{k:v for k,v in n.items() if k!="visible"} for n in x] for x in (ta,tb))
    assert ta==tb

class Evidence:
    def __init__(self,root):self.root=root.resolve();self.seen=set()
    def frame(self,f,s,name):
        keys(f,("scene","serial","backend","name","w","h","uniqueColors","file","bytes","sha256"))
        assert f["file"]==name and name not in self.seen and re.fullmatch(r"[a-z0-9-]+\.rgba",name)
        assert (f["scene"],f["name"],f["backend"])==(s["scene"],s["name"],s["backend"])
        assert all(type(f[k]) is int and f[k]>0 for k in ("serial","w","h","uniqueColors","bytes"))
        assert f["w"]*f["h"]<=16_777_216
        b=regular(self.root/name);assert f["bytes"]==len(b)==f["w"]*f["h"]*4 and H(b)==f["sha256"]
        assert f["uniqueColors"]==len(set(memoryview(b).cast("I"))) and f["uniqueColors"]>32
        self.seen.add(name);return b
    def finish(self):
        assert self.seen=={p.name for p in self.root.iterdir()} and len(self.seen)==24

def exact_pixels(a,b,raw_a,raw_b):
    assert (a["w"],a["h"])==(b["w"],b["h"]) and raw_a==raw_b and a["sha256"]==b["sha256"]

def changed_pixels(a,b,raw_a,raw_b):
    assert (a["w"],a["h"])==(b["w"],b["h"]) and raw_a!=raw_b and a["sha256"]!=b["sha256"] and b["serial"]>a["serial"]

def events(v,a,key,prevented,clicks):
    assert isinstance(v,list) and len(v)==1+len(clicks)
    kd=[x for x in v if x.get("kind")=="keydown"];cs=[x for x in v if x.get("kind")=="play-click"]
    assert len(kd)==1 and len(cs)==len(clicks)
    k=kd[0];keys(k,("kind","key","id","tag","trusted","repeat","defaultPrevented"))
    assert k=={"kind":"keydown","key":" " if key=="Space" else key,"id":a["id"],"tag":a["tag"],"trusted":True,"repeat":False,"defaultPrevented":prevented}
    for x,t in zip(cs,clicks,strict=True):keys(x,("kind","trusted"));assert x["trusted"] is t

def shot(x,a,target=None,before=False):
    keys(x,("address","active","state","pixels") if before else ("address","active","state"))
    address(x["address"]);assert x["address"]==a
    active(x["active"],target);state(x["state"])

def step(x,b,key,target,with_pixels):
    keys(x,("key","address","active","state","events","pixels"))
    assert x["key"]==key;shot({k:x[k] for k in ("address","active","state")},b["address"],target)
    assert x["active"]==b["active"]
    assert (x["pixels"] is not None)==with_pixels

def orbit(a,b):
    equivalent(a,b,("yaw",),visibility=True)
    assert a["camera"]["playing"] is False and b["camera"]["playing"] is False
    assert b["camera"]["yaw"]==a["camera"]["yaw"]-14*0.0085

def digit(a,b):
    assert a["scene"]==1 and b["scene"]==2 and a["camera"]["playing"] is b["camera"]["playing"] is False
    assert b["camera"]=={"yaw":.56,"pitch":.42,"zoom":1,"time":0,"playing":False}
    for k in ("engine","preference","backend","forcedCpu","forcedWebGl2","licenseOpen"):assert a[k]==b[k]
    assert a["picked"]==b["picked"]=="—"

def play_step(a,b,key,click_trusted,expected_play,prevented):
    step(b,a,key,"play" if click_trusted else "viewport",False)
    events(b["events"],a["active"],key,prevented,[click_trusted])
    x,y=a["state"],b["state"];equivalent(x,y,("playing","time"),visibility=True)
    assert x["camera"]["playing"] is (not expected_play) and y["camera"]["playing"] is expected_play
    assert y["camera"]["time"]>=x["camera"]["time"]

def lane(v,view,spec,ev):
    label,w,h=view;name,target,key=spec
    keys(v,("view","w","h","case","target","initial","navigation","before","steps"))
    assert (v["view"],v["w"],v["h"],v["case"],v["target"])==(label,w,h,name,target)
    a=v["initial"]["address"];initial=v["initial"];shot(initial,a)
    assert initial["active"]["tag"]=="BODY" and initial["active"]["documentHasFocus"]
    assert initial["state"]["scene"]==1 and not initial["state"]["camera"]["playing"] and not initial["state"]["licenseOpen"]
    nav=v["navigation"];keys(nav,("firstBefore","trace","activation"))
    assert nav["firstBefore"]==initial["active"]
    trace=nav["trace"];assert 2<=len(trace)<=128
    for x in trace:active(x)
    active(trace[0],SKIP);active(trace[-1],target)
    assert len({(x["path"],x["documentHasFocus"]) for x in trace})==len(trace)
    if target=="viewport":assert len(trace)==2 and nav["activation"]==("Enter" if label=="desktop" else "Space")
    else:assert nav["activation"] is None
    before=v["before"];shot(before,a,target,True)
    assert before["state"]==initial["state"] and before["active"]==trace[-1]
    prefix=label+"-"+name
    raw0=ev.frame(before["pixels"],before["state"],prefix+"-before.rgba")
    out={"view":label,"case":name,"target":target,"naturalTabSteps":len(trace),"addressExact":True,"initialFocusNotStolen":True}
    ss=v["steps"];x=before["state"]
    if name in ("summary-space","summary-enter","home-arrow","source-digit"):
        assert len(ss)==1;s=ss[0];step(s,before,key,target,True)
        y=s["state"];raw=ev.frame(s["pixels"],y,prefix+"-after.rgba")
        old=False
        if name=="summary-space":
            old=y["camera"]["playing"] is True
            if old:
                events(s["events"],before["active"],key,True,[False])
                equivalent(x,y,("playing","time"),True,True);assert y["camera"]["time"]>=x["camera"]["time"]
                # Browser native disclosure response is recorded, not guessed.
            else:
                events(s["events"],before["active"],key,False,[])
                equivalent(x,y,license_change=True);assert y["licenseOpen"] is True
                exact_pixels(before["pixels"],s["pixels"],raw0,raw)
            out.update(nativeDisclosureOpened=y["licenseOpen"],playWasTriggered=y["camera"]["playing"],completeNativeRgbaExact=raw0==raw)
        elif name=="summary-enter":
            events(s["events"],before["active"],key,False,[])
            equivalent(x,y,license_change=True);assert y["licenseOpen"] is True
            exact_pixels(before["pixels"],s["pixels"],raw0,raw)
            out.update(nativeDisclosureOpened=True,playWasTriggered=False,completeNativeRgbaExact=True)
        elif name=="home-arrow":
            old=y["camera"]["yaw"]!=x["camera"]["yaw"]
            events(s["events"],before["active"],key,old,[])
            if old:orbit(x,y);changed_pixels(before["pixels"],s["pixels"],raw0,raw)
            else:equivalent(x,y);exact_pixels(before["pixels"],s["pixels"],raw0,raw)
            out.update(orbitTriggered=old,yawBefore=x["camera"]["yaw"],yawAfter=y["camera"]["yaw"],completeNativeRgbaExact=raw0==raw)
        else:
            old=y["scene"]!=x["scene"]
            events(s["events"],before["active"],key,old,[])
            if old:digit(x,y);changed_pixels(before["pixels"],s["pixels"],raw0,raw)
            else:equivalent(x,y);exact_pixels(before["pixels"],s["pixels"],raw0,raw)
            out.update(sceneChanged=old,beforeScene=x["scene"],afterScene=y["scene"],completeNativeRgbaExact=raw0==raw)
        out["classification"]="positive" if name=="summary-enter" else "old" if old else "desired"
    elif name=="viewport":
        assert len(ss)==4
        s,t,u,z=ss
        step(s,before,"ArrowRight","viewport",True);events(s["events"],before["active"],"ArrowRight",True,[])
        orbit(x,s["state"]);raw1=ev.frame(s["pixels"],s["state"],prefix+"-arrow.rgba")
        changed_pixels(before["pixels"],s["pixels"],raw0,raw1)
        step(t,s,"3","viewport",True);events(t["events"],s["active"],"3",True,[])
        digit(s["state"],t["state"]);raw2=ev.frame(t["pixels"],t["state"],prefix+"-digit.rgba")
        changed_pixels(s["pixels"],t["pixels"],raw1,raw2)
        play_step(t,u,"Space",False,True,True);play_step(u,z,"Space",False,False,True)
        out.update(classification="positive",nativeViewportOrbit=True,nativeViewportSceneSwitch=True,nativeViewportPlayPause=True,
                   rawFrames=[before["pixels"]["sha256"],s["pixels"]["sha256"],t["pixels"]["sha256"]])
    else:
        assert name=="play" and len(ss)==2
        play_step(before,ss[0],"Space",True,True,False);play_step(ss[0],ss[1],"Space",True,False,False)
        out.update(classification="positive",nativePlayButtonExactlyOneClickEach=True)
    return out

def inspect(raw,rc,evidence):
    r=strict(raw);keys(r,("schema","scope","source","playwright","browser","lanes","signals","targetPassed"))
    assert r["schema"]=="tria-r66-studio-focus-shortcuts-v1" and r["scope"]==SCOPE
    assert r["playwright"]=="1.62.1" and re.fullmatch(r"\d+\.\d+\.\d+\.\d+",r["browser"])
    assert r["signals"]=={"errors":[],"external":[],"http":[]} and type(r["targetPassed"]) is bool
    ev=Evidence(evidence);ls=[lane(v,w,s,ev) for v,(w,s) in zip(r["lanes"],[(w,s) for w in VIEWS for s in CASES],strict=True)]
    assert len(ls)==12;ev.finish()
    positives=[x for x in ls if x["classification"]=="positive"];targets=[x for x in ls if x["classification"]!="positive"]
    assert len(positives)==len(targets)==6
    kinds={x["classification"] for x in targets};assert len(kinds)==1,"Mixed or incomplete shortcut result"
    desired=kinds=={"desired"};assert r["targetPassed"]==desired and rc==(0 if desired else 1)
    return {"scope":SCOPE,"classification":"observed_focus_contained_shortcuts" if desired else "confirmed_guarded_old_outside_focus_shortcuts",
            "runnerExit":rc,"raw":pair(raw),"browser":r["browser"],"playwright":r["playwright"],"targetCount":6,"positiveLanes":6,"rawRgbaFiles":24,
            "observations":ls,"allExact":True,"noExternalOrHttpOrPageErrors":True}

def verify_source(raw,a):
    data=strict(raw);s=data["source"];keys(s,("commit","tree","buildCommit","buildTree","runId","attempt","job","files","built","origin"))
    host=strict(regular(a.expected_host.resolve()))
    for k in ("commit","tree","buildCommit","buildTree"):assert is_git(s[k])
    for k in ("runId","attempt"):assert type(s[k]) is int and s[k]>0
    assert re.fullmatch(r"[A-Za-z0-9_-]+",s["job"]) and {k:s[k] for k in ("commit","tree","buildCommit","buildTree","runId","attempt","job")}==host
    T=a.test_source.resolve();B=a.build_source.resolve();P=a.pages.resolve()
    G=lambda r,*x:subprocess.check_output(["git","-C",str(r),*x])
    assert G(T,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[s["commit"],s["tree"]]
    assert G(B,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[s["buildCommit"],s["buildTree"]]
    assert not G(T,"status","--porcelain","--untracked-files=no") and not G(B,"status","--porcelain","--untracked-files=no")
    assert set(s["files"])==set(FILES)
    for n,pin in s["files"].items():
        root=B if n.startswith("apps/") else T
        b=regular(root/n);assert b==G(root,"show","HEAD:"+n) and pair(b)==pin,n
    sys.path.insert(0,str(B/"scripts"))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    names={n for n,_ in project(B)}
    studio=regular(P/"studio/index.html");bb=regular(a.binding.resolve());binding=strict(bb)
    verify_binding(B,names,"studio",binding,{STUDIO:P/"studio/index.html"})
    assert binding["mode"]=="fresh_build" and validate_studio(P/"studio/index.html")==binding["embedded_wasm_sha256"]
    for n,h in binding["inputs"]["files"].items():assert H(G(B,"show","HEAD:"+n))==h,n
    built={**pair(studio),"bindingSha256":H(bb),"bindingBytes":len(bb),"embeddedWasmSha256":binding["embedded_wasm_sha256"],
           "inputCount":len(binding["inputs"]["files"]),"inputSha256":binding["inputs"]["sha256"]}
    assert built==s["built"]
    ob=regular(a.origin.resolve());obj=strict(ob)
    assert s["origin"]==pair(ob) and obj["schema"]=="tria-r66-studio-build-origin-v1" and obj["source"]=={"commit":s["buildCommit"],"tree":s["buildTree"]} and obj["studio"]==built
    if a.expect=="old":
        assert H(ob)==OLD_ORIGIN and obj["mode"]=="reused_verified_main_pages"
        assert (s["buildCommit"],s["buildTree"],built["inputCount"],built["inputSha256"])==(OLD_COMMIT,OLD_TREE,215,OLD_INPUT)
        # New hosted observation never masquerades as the accepted compiler.
        assert s["runId"]!=obj["compileOrigin"]["runId"]==51918948073
    elif obj["mode"]=="fresh_for_observation":
        keys(obj,("schema","mode","source","compileOrigin","studio"))
        assert obj["compileOrigin"]=={"runId":s["runId"],"attempt":s["attempt"],"job":s["job"]}
    else:raise AssertionError("Desired run must be a newly bound actual build")
    return s,obj

def self_test():
    # Synthetic complete parser-only observations + actual disposable RGBA
    # byte files, never a runtime/browser claim.
    def build(root,desired):
        def address0():return {"path":"/tria-rs/studio/","search":"?scene=physical-pbr-matrix&keep=opaque%20value","#hash":"bad"}
        addr=address0();addr.pop("#hash");addr.update(hash="#cpu",historyLength=2,navigationEntries=1,timeOrigin=12.5)
        def act(target):
            tag={"": "BODY",SKIP:"BUTTON","license":"SUMMARY","home-link":"A","preset-source-link":"A","viewport":"DIV","play":"BUTTON"}[target]
            return {"id":"" if target=="license" else target,"tag":tag,"path":"html > synthetic-"+target,"license":target=="license",
                    "focusVisible":bool(target),"documentHasFocus":True}
        def state0():
            return {"scene":1,"name":NAMES[1],"picked":"—","tree":[{"id":0,"name":"root","depth":0,"visible":True,"selected":False},{"id":1,"name":"node","depth":1,"visible":True,"selected":False}],
                    "camera":{"yaw":.08,"pitch":.08,"zoom":1,"time":0,"playing":False},"engine":"cpu","preference":"cpu",
                    "backend":"CPU · Rust/WASM","forcedCpu":True,"forcedWebGl2":False,"licenseOpen":False}
        def px(name,s,seed,serial):
            b=bytes(v for i in range(64) for v in ((i+seed)%256,(i*3+seed)%256,(i*5+seed)%256,255));(root/name).write_bytes(b)
            return {"scene":s["scene"],"name":s["name"],"backend":s["backend"],"w":8,"h":8,"serial":serial,"uniqueColors":64,"file":name,**pair(b)}
        def shot0(target,s):
            return {"address":deepcopy(addr),"active":act(target),"state":deepcopy(s)}
        def ev(target,key,prevented,clicks=()):
            a=act(target)
            return [{"kind":"keydown","key":" " if key=="Space" else key,"id":a["id"],"tag":a["tag"],"trusted":True,"repeat":False,"defaultPrevented":prevented}]+[{"kind":"play-click","trusted":x} for x in clicks]
        def st(target,key,s,prevented,clicks=(),pixels=None):return {"key":key,**shot0(target,s),"events":ev(target,key,prevented,clicks),"pixels":pixels}
        lanes=[]
        for view,w,h in VIEWS:
            for case,target,key in CASES:
                name=view+"-"+case;ini=state0();before=shot0(target,ini);before["pixels"]=px(name+"-before.rgba",ini,0,1)
                r={"view":view,"w":w,"h":h,"case":case,"target":target,"initial":shot0("",ini),"before":before,
                   "navigation":{"firstBefore":act(""),"trace":[act(SKIP),act(target)],"activation":("Enter" if view=="desktop" else "Space") if target=="viewport" else None}}
                a=deepcopy(ini);b=deepcopy(ini)
                if case=="summary-space":
                    if desired:a["licenseOpen"]=True;clicks=[];prevented=False
                    else:a["camera"]["playing"]=True;clicks=[False];prevented=True
                    r["steps"]=[st(target,key,a,prevented,clicks,px(name+"-after.rgba",a,0,1))]
                elif case=="summary-enter":
                    a["licenseOpen"]=True;r["steps"]=[st(target,key,a,False,(),px(name+"-after.rgba",a,0,1))]
                elif case=="home-arrow":
                    if not desired:a["camera"]["yaw"]-=14*0.0085
                    r["steps"]=[st(target,key,a,not desired,(),px(name+"-after.rgba",a,0 if desired else 1,1 if desired else 2))]
                elif case=="source-digit":
                    if not desired:a.update(scene=2,name=NAMES[2],camera={"yaw":.56,"pitch":.42,"zoom":1,"time":0,"playing":False})
                    r["steps"]=[st(target,key,a,not desired,(),px(name+"-after.rgba",a,0 if desired else 2,1 if desired else 2))]
                elif case=="viewport":
                    a["camera"]["yaw"]-=14*0.0085
                    b.update(scene=2,name=NAMES[2],camera={"yaw":.56,"pitch":.42,"zoom":1,"time":0,"playing":False})
                    c=deepcopy(b);c["camera"]["playing"]=True;c["camera"]["time"]=.01
                    z=deepcopy(c);z["camera"]["playing"]=False
                    r["steps"]=[st(target,"ArrowRight",a,True,(),px(name+"-arrow.rgba",a,1,2)),
                        st(target,"3",b,True,(),px(name+"-digit.rgba",b,2,3)),
                        st(target,"Space",c,True,[False]),st(target,"Space",z,True,[False])]
                else:
                    a["camera"]["playing"]=True;a["camera"]["time"]=.01
                    b=deepcopy(a);b["camera"]["playing"]=False
                    r["steps"]=[st(target,"Space",a,False,[True]),st(target,"Space",b,False,[True])]
                lanes.append(r)
        return {"schema":"tria-r66-studio-focus-shortcuts-v1","scope":SCOPE,"source":{},"playwright":"1.62.1","browser":"151.0.0.1","lanes":lanes,
                "signals":{"errors":[],"external":[],"http":[]},"targetPassed":desired}
    enc=lambda x:json.dumps(x).encode()
    with tempfile.TemporaryDirectory(prefix="r66-pure-") as tmp:
        d=Path(tmp);old=d/"old";good=d/"desired";old.mkdir();good.mkdir()
        r0=build(old,False);r1=build(good,True)
        assert inspect(enc(r0),1,old)["classification"]=="confirmed_guarded_old_outside_focus_shortcuts"
        assert inspect(enc(r1),0,good)["classification"]=="observed_focus_contained_shortcuts"
        def reject(m,desired=True,rc=None):
            x=deepcopy(r1 if desired else r0);m(x)
            try:inspect(enc(x),int(not desired) if rc is None else rc,good if desired else old)
            except (AssertionError,TypeError,KeyError,ValueError):return
            raise AssertionError("Malformed or mixed shortcut observation admitted")
        reject(lambda x:x["lanes"].pop())
        reject(lambda x:x["lanes"].reverse())
        reject(lambda x:x.update(targetPassed=False))
        reject(lambda x:x["lanes"][0]["navigation"]["trace"][0].update(id="play"))
        reject(lambda x:x["lanes"][0]["steps"][0]["state"].update(licenseOpen=False))
        reject(lambda x:x["lanes"][0]["steps"][0]["events"].append({"kind":"play-click","trusted":False}))
        reject(lambda x:x["lanes"][1]["steps"][0]["state"]["camera"].update(playing=True))
        reject(lambda x:x["lanes"][2]["steps"][0]["state"]["camera"].update(yaw=2))
        reject(lambda x:x["lanes"][3]["steps"][0]["pixels"].update(sha256="0"*64))
        reject(lambda x:x["lanes"][4]["steps"][0]["state"]["camera"].update(yaw=.08))
        reject(lambda x:x["lanes"][4]["steps"][1]["pixels"].update(serial=1))
        reject(lambda x:x["lanes"][5]["steps"][0]["events"][-1].update(trusted=False))
        reject(lambda x:x["lanes"][3]["steps"][0]["address"].update(hash=""))
        reject(lambda x:x["signals"]["external"].append("unexpected"))
        reject(lambda x:x["lanes"][2]["steps"][0]["events"][0].update(defaultPrevented=False),False)
        reject(lambda x:x["lanes"][0]["steps"][0]["events"][-1].update(trusted=True),False)
        reject(lambda x:x["lanes"][3]["steps"][0]["state"].update(scene=1),False)
        reject(lambda x:None,True,1)
        b=good/"desktop-home-arrow-after.rgba";original=b.read_bytes();b.write_bytes(bytes(len(original)))
        try:inspect(enc(r1),0,good)
        except AssertionError:pass
        else:raise AssertionError("Tampered full RGBA accepted")
    print("Parser-only R66 shortcut checks: exact old/desired branches; 19 malformed/mixed rejected. No actual browser claim.")

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true")
    for n in ("raw","runner-exit","test-source","build-source","pages","binding","origin","expected-host","evidence"):p.add_argument("--"+n,type=Path)
    p.add_argument("--expect",choices=("old","desired"));a=p.parse_args()
    if a.self_test:self_test();return
    assert all(getattr(a,n.replace("-","_")) is not None for n in ("raw","runner-exit","test-source","build-source","pages","binding","origin","expected-host","evidence","expect"))
    raw=regular(a.raw.resolve());rc=regular(a.runner_exit.resolve());assert rc in (b"0\n",b"1\n")
    result=inspect(raw,int(rc),a.evidence)
    assert result["classification"]==("confirmed_guarded_old_outside_focus_shortcuts" if a.expect=="old" else "observed_focus_contained_shortcuts")
    result["source"],result["compileOrigin"]=verify_source(raw,a)
    print(json.dumps(result,indent=2))

if __name__=="__main__":main()
