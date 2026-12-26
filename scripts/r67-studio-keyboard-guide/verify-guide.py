"""R67 test-only native keyboard essentials discovery comparator.

Old is a discoverability gap only: existing engine controls must pass. The exact
same fixture admits desired only with actual native disclosure keyboard/noJS,
all prior focus and complete native CPU frame controls. No product change.
"""
import argparse,hashlib,json,math,re,subprocess,sys,tempfile
from copy import deepcopy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
SCOPE="Actual standalone CPU Studio keyboard essentials discovery and native input controls; no hardware or assistive-technology claim"
VIEWS=[("desktop",1440,900),("mobile",390,844)]
NAMES={1:"Physical PBR Matrix",2:"4-Cascade CSM Shadows",9:"SDF/fBm Terrain + QEM LOD + Octree"}
DEFAULTS={1:(.08,.08),2:(.56,.42),9:(.68,.42)}
FILES=("apps/studio/index.html","scripts/r67-studio-keyboard-guide/guide-browser.cjs","scripts/r67-studio-keyboard-guide/verify-guide.py")
SKIP="studio-skip-viewport"
KEYS=[("ArrowRight","orbit"),("=","zoom-in"),("-","zoom-out"),("r","reset"),("3","scene-three"),("0","scene-ten"),("2","scene-home"),("Space",None),("Space",None),("r","play-reset")]
INTRO="In a running Studio, focus the viewport first: use Tab and activate Skip to viewport, or click its canvas."
ROWS=[
 {"key":"Arrow keys","action":"Orbit the view."},
 {"key":"+ or = / -","action":"Zoom in or out."},
 {"key":"1–9 / 0","action":"Open presets 1–9 or preset 10."},
 {"key":"Space","action":"Play or pause."},
 {"key":"R","action":"Reset the view, timeline, lighting and playback-speed controls."},
]
DOM_KEYS=("address","active","guide","hint","skipHidden")
def keys(x,ls):assert isinstance(x,dict) and set(x)==set(ls),(set(x),set(ls))
def strict(b):
    def pairs(xs):
        out={}
        for k,v in xs:assert k not in out;out[k]=v
        return out
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def reg(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
    return p.read_bytes()
def valid(p,n):return type(p) is (int if n=="int" else bool) if n in ("int","bool") else type(p) in (int,float) and math.isfinite(p)
def address(a):
    keys(a,("path","search","hash","historyLength","navigationEntries","timeOrigin"))
    assert (a["path"],a["search"],a["hash"])==("/tria-rs/studio/","?scene=physical-pbr-matrix&keep=opaque%20value","#cpu")
    assert type(a["historyLength"]) is int and a["historyLength"]>=1 and a["navigationEntries"]==1 and valid(a["timeOrigin"],"num") and a["timeOrigin"]>0
def active(a,target=None):
    keys(a,("tag","id","path","guideSummary","focusVisible","documentHasFocus"))
    assert all(isinstance(a[k],str) for k in ("tag","id","path")) and a["path"].startswith("html")
    assert all(type(a[k]) is bool for k in ("guideSummary","focusVisible","documentHasFocus"))
    if target in (SKIP,"viewport","guide"):
        assert a["focusVisible"] and a["documentHasFocus"]
        if target=="guide":assert a["guideSummary"] and a["tag"]=="SUMMARY"
        else:assert not a["guideSummary"] and a["id"]==target and a["tag"]==("BUTTON" if target==SKIP else "DIV")
def guide(g,view,opened=None,focused=False):
    keys(g,("count","tag","open","summaryCount","summary","intro","rows","summaryRect","summaryVisible","focusVisible","outlineWidth","outlineStyle","contentVisible","contentTextVisible","viewport","scrollWidth"))
    assert g["count"]==g["summaryCount"]==1 and g["tag"]=="DETAILS" and g["summary"]=="Keyboard controls" and g["intro"]==INTRO and g["rows"]==ROWS
    assert type(g["open"]) is bool and g["contentVisible"] is g["open"] and isinstance(g["contentTextVisible"],str)
    assert g["summaryVisible"] is True and type(g["focusVisible"]) is bool
    if opened is not None:assert g["open"] is opened
    rect=g["summaryRect"];keys(rect,("width","height","x","y"));assert all(valid(v,"num") for v in rect.values())
    assert rect["width"]>0 and rect["height"]>0
    if view=="mobile":assert rect["width"]>=44 and rect["height"]>=44
    w,h=g["viewport"];assert w>0 and h>0 and g["scrollWidth"]<=w+1
    if focused:
        assert g["focusVisible"] and g["outlineWidth"]>=2 and g["outlineStyle"] not in ("none","hidden")
        assert rect["x"]>=-1 and rect["y"]>=-1 and rect["x"]+rect["width"]<=w+1 and rect["y"]+rect["height"]<=h+1
    if g["open"]:
        assert all(row["key"] in g["contentTextVisible"] and row["action"] in g["contentTextVisible"] for row in ROWS)
def state(s):
    keys(s,("scene","name","picked","tree","camera","engine","preference","backend","forcedCpu","forcedWebGl2","licenseOpen","controls"))
    assert type(s["scene"]) is int and NAMES.get(s["scene"])==s["name"]
    assert (s["engine"],s["preference"],s["backend"])==("cpu","cpu","CPU · Rust/WASM")
    assert s["forcedCpu"] is True and s["forcedWebGl2"] is False and s["licenseOpen"] is False
    assert s["picked"]=="—" and isinstance(s["tree"],list) and len(s["tree"])>=2
    ids=[]
    for n in s["tree"]:
        keys(n,("id","name","depth","visible","selected"));assert type(n["id"]) is int and type(n["depth"]) is int and n["depth"]>=0 and isinstance(n["name"],str)
        assert type(n["visible"]) is bool and n["selected"] is False;ids.append(n["id"])
    assert len(set(ids))==len(ids)
    c=s["camera"];keys(c,("yaw","pitch","zoom","time","playing"))
    assert all(valid(c[k],"num") for k in ("yaw","pitch","zoom","time")) and c["zoom"]>0 and c["time"]>=0 and type(c["playing"]) is bool
    assert s["controls"]=={"light":"-16","elev":"49","speed":"1"}
def dom(d,a,view,desired,target=None,opened=None,focused=False,nojs=False):
    address(d["address"]);assert d["address"]==a
    active(d["active"],target)
    keys(d["hint"],("text","visible"));assert d["hint"]["text"]=="Drag orbit · Wheel zoom · Click pick · G/E/S gizmo · Drop .glb/.obj/.ply/.hdr/.exr"
    assert d["hint"]["visible"] is (view=="desktop") and d["skipHidden"] is nojs
    if desired:guide(d["guide"],view,opened,focused)
    else:assert d["guide"] is None
def shot(d,a,view,desired,target=None,opened=None,focused=False,pix=False):
    keys(d,DOM_KEYS+("state",)+(("pixels",) if pix else ()));dom(d,a,view,desired,target,opened,focused);state(d["state"])
def equivalent(a,b,ignore=(),vis=False):
    for k in a:
        if k not in ("camera","tree"):assert a[k]==b[k],k
    for k in a["camera"]:
        if k not in ignore:assert a["camera"][k]==b["camera"][k],k
    at,bt=a["tree"],b["tree"]
    if vis:at,bt=([{k:v for k,v in row.items() if k!="visible"} for row in arr] for arr in (at,bt))
    assert at==bt
def authored_home_reentry(a,b):
    # A rebuilt Studio instance creates new process-global NodeIds. Keep all
    # ordered authored rows and other controls exact, but require fresh IDs.
    assert {n["id"] for n in a["tree"]}.isdisjoint(n["id"] for n in b["tree"])
    aa,bb=deepcopy(a),deepcopy(b)
    for v in (aa,bb):
        v["tree"]=[{k:x for k,x in n.items() if k!="id"} for n in v["tree"]]
    equivalent(aa,bb)
def reset(s,scene):
    yaw,pitch=DEFAULTS[scene]
    assert s["scene"]==scene and s["camera"]=={"yaw":yaw,"pitch":pitch,"zoom":1,"time":0,"playing":False}
class Evidence:
    def __init__(self,d):self.d=d.resolve();self.seen=set()
    def frame(self,p,s,n):
        keys(p,("scene","serial","backend","name","w","h","uniqueColors","file","bytes","sha256"))
        assert p["file"]==n and n not in self.seen and re.fullmatch("[a-z0-9-]+[.]rgba",n)
        assert (p["scene"],p["backend"],p["name"])==(s["scene"],s["backend"],s["name"])
        assert all(type(p[k]) is int and p[k]>0 for k in ("w","h","serial","uniqueColors","bytes")) and p["w"]*p["h"]<=16777216
        b=reg(self.d/n);assert pair(b)=={"bytes":p["bytes"],"sha256":p["sha256"]} and len(b)==p["w"]*p["h"]*4
        assert p["uniqueColors"]==len(set(memoryview(b).cast("I")))>32
        self.seen.add(n);return b
    def finish(self,n):assert self.seen=={p.name for p in self.d.iterdir()} and len(self.seen)==n
def event(e,key,target,prevent,click=False):
    assert isinstance(e,list) and len(e)==1+int(click)
    kd=[x for x in e if x.get("kind")=="keydown"];cs=[x for x in e if x.get("kind")=="play-click"]
    assert len(kd)==1 and len(cs)==int(click)
    assert kd[0]=={"kind":"keydown","key":" " if key=="Space" else key,"id":target["id"],"tag":target["tag"],"trusted":True,"repeat":False,"defaultPrevented":prevent}
    if click:assert cs==[{"kind":"play-click","trusted":False}]
def step(x,a,view,desired,key,target,pixels,opened=None):
    keys(x,DOM_KEYS+("state","key","events","pixels"));assert x["key"]==key and (x["pixels"] is not None)==pixels
    dom(x,a,view,desired,target,opened,target=="guide");state(x["state"])
def trace(xs,last="guide"):
    assert isinstance(xs,list) and 1<=len(xs)<=128
    for x in xs:active(x)
    assert len({(x["path"],x["documentHasFocus"]) for x in xs})==len(xs)
    active(xs[-1],last)
def frame_eq(p,q,a,b):
    assert (p["w"],p["h"])==(q["w"],q["h"]) and a==b and p["sha256"]==q["sha256"]
def frame_ne(p,q,a,b):
    assert (p["w"],p["h"])==(q["w"],q["h"]) and a!=b and q["serial"]>p["serial"]
def lane(r,v,desired,ev):
    view,w,h=v;keys(r,("view","w","h","initial","first","activation","viewport","native","count","guide"));assert (r["view"],r["w"],r["h"])==v
    assert r["count"]==int(desired)
    a=r["initial"]["address"];shot(r["initial"],a,view,desired,opened=False if desired else None)
    assert r["initial"]["active"]["tag"]=="BODY" and r["initial"]["active"]["documentHasFocus"]
    reset(r["initial"]["state"],1)
    shot(r["first"],a,view,desired,SKIP,False if desired else None)
    assert r["activation"]==("Enter" if view=="desktop" else "Space")
    b=r["viewport"];shot(b,a,view,desired,"viewport",False if desired else None,pix=True)
    assert r["initial"]["state"]==r["first"]["state"]==b["state"]
    raw0=ev.frame(b["pixels"],b["state"],view+"-initial.rgba")
    native=r["native"];assert len(native)==len(KEYS)
    prior=b;last_frame=b["pixels"];last_raw=raw0
    home=b["state"];seen_ids={n["id"] for n in home["tree"]}
    for i,(x,(key,name)) in enumerate(zip(native,KEYS,strict=True)):
        step(x,a,view,desired,key,"viewport",name is not None,False if desired else None)
        assert x["active"]==b["active"];event(x["events"],key,b["active"],True,click=key=="Space")
        s,t=prior["state"],x["state"]
        if key=="ArrowRight":equivalent(s,t,("yaw",),True);assert t["camera"]["yaw"]==s["camera"]["yaw"]-14*.0085
        elif key in ("=","-"):equivalent(s,t,("zoom",),True);assert t["camera"]["zoom"]==s["camera"]["zoom"]*(.85 if key=="=" else 1.18)
        elif key=="r":reset(t,1);equivalent(home,t)
        elif key in ("3","0","2"):
            reset(t,{"3":2,"0":9,"2":1}[key])
            fresh={n["id"] for n in t["tree"]}
            assert seen_ids.isdisjoint(fresh)
            seen_ids.update(fresh)
            if key=="2":
                authored_home_reentry(b["state"],t)
                home=t
        else:
            assert key=="Space";equivalent(s,t,("time","playing"),True);assert t["camera"]["playing"] is (not s["camera"]["playing"]) and t["camera"]["time"]>=s["camera"]["time"]
        if name:
            p=x["pixels"];raw=ev.frame(p,t,view+"-"+name+".rgba")
            assert p["serial"]>last_frame["serial"]
            if name in ("reset","scene-home","play-reset"):frame_eq(b["pixels"],p,raw0,raw)
            else:frame_ne(last_frame,p,last_raw,raw)
            last_frame,last_raw=p,raw
        prior=x
    if not desired:assert r["guide"] is None
    else:
        g=r["guide"];keys(g,("trace","before","toggles","next","returned"));trace(g["trace"])
        before=g["before"];shot(before,a,view,True,"guide",False,True,True)
        assert before["state"]==home and before["active"]==g["trace"][-1]
        gr=ev.frame(before["pixels"],before["state"],view+"-guide-before.rgba")
        frame_eq(b["pixels"],before["pixels"],raw0,gr)
        assert len(g["toggles"])==4
        for i,(x,key,opened) in enumerate(zip(g["toggles"],("Enter","Space","Space","Enter"),(True,False,True,False),strict=True)):
            step(x,a,view,True,key,"guide",True,opened);event(x["events"],key,before["active"],False)
            assert x["active"]==before["active"] and x["state"]==before["state"]
            p=x["pixels"];raw=ev.frame(p,x["state"],view+"-guide-"+str(i)+".rgba")
            frame_eq(before["pixels"],p,gr,raw)
        shot(g["next"],a,view,True,opened=False);assert g["next"]["active"]!=before["active"] and not g["next"]["active"]["guideSummary"]
        shot(g["returned"],a,view,True,"guide",False,True)
        assert g["returned"]["active"]==before["active"] and g["next"]["state"]==g["returned"]["state"]==before["state"]
    return {"view":view,"nativeArrowZoomResetScenePlayExact":True,"existingSkipExact":True,"guidePresent":desired,
            "nativeGuideToggleAndPixelsExact":desired,"hintVisible":view=="desktop"}
def nojs(r,v,desired):
    view,w,h=v;keys(r,("view","w","h","initial","count","guide"));assert (r["view"],r["w"],r["h"])==v and r["count"]==int(desired)
    ini=r["initial"];keys(ini,DOM_KEYS);a=ini["address"];dom(ini,a,view,desired,opened=False if desired else None,nojs=True)
    assert ini["active"]["tag"]=="BODY"
    if not desired:assert r["guide"] is None
    else:
        g=r["guide"];keys(g,("trace","before","opened","closed"));trace(g["trace"])
        for n,opened in (("before",False),("opened",True),("closed",False)):
            x=g[n];keys(x,DOM_KEYS);dom(x,a,view,True,"guide",opened,True,True);assert x["active"]==g["trace"][-1]
    return {"view":view,"guidePresent":desired,"nativeNoJsDisclosureExact":desired,"existingSkipHidden":True}
def inspect(raw,rc,path):
    r=strict(raw);keys(r,("schema","scope","source","playwright","browser","lanes","noJs","signals","targetPassed"))
    assert r["schema"]=="tria-r67-studio-keyboard-guide-v1" and r["scope"]==SCOPE and r["playwright"]=="1.62.1" and re.fullmatch("[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+",r["browser"])
    assert r["signals"]=={"errors":[],"external":[],"http":[]} and type(r["targetPassed"]) is bool
    counts=[x["count"] for x in r["lanes"]+r["noJs"]]
    assert len(counts)==4 and set(counts) in ({0},{1})
    desired=counts==[1,1,1,1];assert r["targetPassed"] is desired and rc==(0 if desired else 1)
    ev=Evidence(path);lanes=[lane(x,v,desired,ev) for x,v in zip(r["lanes"],VIEWS,strict=True)];jobs=[nojs(x,v,desired) for x,v in zip(r["noJs"],VIEWS,strict=True)]
    ev.finish(28 if desired else 18)
    return {"scope":SCOPE,"classification":"observed_native_keyboard_guide" if desired else "confirmed_guarded_old_discoverability_gap",
            "runnerExit":rc,"raw":pair(raw),"browser":r["browser"],"playwright":r["playwright"],"views":lanes,"noJs":jobs,
            "nativeCoreLanes":2,"discoveryLanes":4,"rawRgbaFiles":28 if desired else 18,"allExact":True}
def provenance(raw,a):
    r=strict(raw)["source"];keys(r,("commit","tree","buildCommit","buildTree","runId","attempt","job","files","built","origin"))
    host=strict(reg(a.expected_host.resolve()))
    assert {k:r[k] for k in ("commit","tree","buildCommit","buildTree","runId","attempt","job")}==host
    assert all(re.fullmatch("[0-9a-f]{40}",host[k]) for k in ("commit","tree","buildCommit","buildTree"))
    assert all(type(host[k]) is int and host[k]>0 for k in ("runId","attempt")) and re.fullmatch("[A-Za-z0-9_-]+",host["job"])
    T,B,P=a.test_source.resolve(),a.build_source.resolve(),a.pages.resolve()
    G=lambda d,*x:subprocess.check_output(["git","-C",str(d),*x])
    for d,c,t in ((T,r["commit"],r["tree"]),(B,r["buildCommit"],r["buildTree"])):
        assert G(d,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[c,t] and not G(d,"status","--porcelain","--untracked-files=no")
    assert set(r["files"])==set(FILES)
    for n,pin in r["files"].items():
        root=B if n.startswith("apps/") else T
        b=reg(root/n);assert b==G(root,"show","HEAD:"+n) and pair(b)==pin,n
    sys.path.insert(0,str(B/"scripts"))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    p=P/"studio/index.html";b=reg(p);bb=reg(a.binding.resolve());binding=strict(bb)
    verify_binding(B,{n for n,_ in project(B)},"studio",binding,{STUDIO:p})
    assert validate_studio(p)==binding["embedded_wasm_sha256"]
    for n,h in binding["inputs"]["files"].items():assert H(G(B,"show","HEAD:"+n))==h,n
    built={**pair(b),"bindingSha256":H(bb),"bindingBytes":len(bb),"embeddedWasmSha256":binding["embedded_wasm_sha256"],"inputCount":len(binding["inputs"]["files"]),"inputSha256":binding["inputs"]["sha256"]}
    assert built==r["built"]
    ob=reg(a.origin.resolve());oi=strict(ob)
    assert re.fullmatch("[0-9a-f]{64}",a.expected_origin_sha) and H(ob)==a.expected_origin_sha and r["origin"]==pair(ob)
    assert oi["schema"]=="tria-r67-studio-build-origin-v1" and oi["source"]=={"commit":r["buildCommit"],"tree":r["buildTree"]} and oi["studio"]==built
    if a.expect=="old":
        assert oi["mode"]=="reused_verified_main_pages" and oi["compileOrigin"]["runId"]!=r["runId"]
        for n in ("deploymentArtifact","browserArtifact"):
            v=oi["compileOrigin"][n];assert v["artifact"]>0 and v["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",v["sha256"])
    else:
        assert oi["mode"]=="fresh_for_observation" and oi["compileOrigin"]=={k:r[k] for k in ("runId","attempt","job")}
    return r,oi
def self_test():
    # Synthetic schema controls only; never actual browser proof.
    def synth(directory,desired):
        def addr():return {"path":"/tria-rs/studio/","search":"?scene=physical-pbr-matrix&keep=opaque%20value","hash":"#cpu","historyLength":2,"navigationEntries":1,"timeOrigin":12.5}
        def act(target):
            tag={"body":"BODY",SKIP:"BUTTON","viewport":"DIV","guide":"SUMMARY","next":"BUTTON"}[target]
            return {"tag":tag,"id":"" if target in ("body","guide") else target,"path":"html > synthetic-"+target,"guideSummary":target=="guide","focusVisible":target!="body","documentHasFocus":True}
        def guide0(view,opened=False,focus=False):
            if not desired:return None
            return {"count":1,"tag":"DETAILS","open":opened,"summaryCount":1,"summary":"Keyboard controls","intro":INTRO,"rows":deepcopy(ROWS),
                "summaryRect":{"width":160,"height":44,"x":10,"y":20},"summaryVisible":True,"focusVisible":focus,"outlineWidth":2 if focus else 0,"outlineStyle":"solid" if focus else "none",
                "contentVisible":opened,"contentTextVisible":" ".join(row["key"]+" "+row["action"] for row in ROWS) if opened else "",
                "viewport":[390,844] if view=="mobile" else [1440,900],"scrollWidth":390 if view=="mobile" else 1440}
        def dom0(view,target,opened=False,no=False):
            return {"address":addr(),"active":act(target),"guide":guide0(view,opened,target=="guide"),
                "hint":{"text":"Drag orbit · Wheel zoom · Click pick · G/E/S gizmo · Drop .glb/.obj/.ply/.hdr/.exr","visible":view=="desktop"},"skipHidden":no}
        def neutral(scene=1,first_id=1):
            yaw,pitch=DEFAULTS[scene]
            return {"scene":scene,"name":NAMES[scene],"picked":"—","tree":[{"id":first_id,"name":"one","depth":0,"visible":True,"selected":False},{"id":first_id+1,"name":"two","depth":1,"visible":True,"selected":False}],
                "camera":{"yaw":yaw,"pitch":pitch,"zoom":1,"time":0,"playing":False},"engine":"cpu","preference":"cpu","backend":"CPU · Rust/WASM",
                "forcedCpu":True,"forcedWebGl2":False,"licenseOpen":False,"controls":{"light":"-16","elev":"49","speed":"1"}}
        def shot0(view,target,s,opened=False):return {**dom0(view,target,opened),"state":deepcopy(s)}
        def px(n,s,seed,serial):
            b=bytes(c for i in range(64) for c in ((i+seed)%256,(i*3+seed)%256,(i*5+seed)%256,255));(directory/n).write_bytes(b)
            return {"scene":s["scene"],"name":s["name"],"backend":s["backend"],"serial":serial,"w":8,"h":8,"uniqueColors":64,"file":n,**pair(b)}
        def events0(target,k,prevent,click=False):
            a=act(target)
            return [{"kind":"keydown","key":" " if k=="Space" else k,"id":a["id"],"tag":a["tag"],"trusted":True,"repeat":False,"defaultPrevented":prevent}]+([{"kind":"play-click","trusted":False}] if click else [])
        ls=[];nj=[]
        for view,w,h in VIEWS:
            base=neutral();initial=shot0(view,"body",base);first=shot0(view,SKIP,base);vp=shot0(view,"viewport",base);vp["pixels"]=px(view+"-initial.rgba",base,0,1)
            x=deepcopy(base);steps=[];serial=1;first_id=1
            for key,name in KEYS:
                if key=="ArrowRight":x["camera"]["yaw"]-=14*.0085
                elif key in ("=","-"):x["camera"]["zoom"]*=.85 if key=="=" else 1.18
                elif key=="r":x=neutral(first_id=first_id)
                elif key in ("3","0","2"):
                    first_id+=2
                    x=neutral({"3":2,"0":9,"2":1}[key],first_id)
                else:x["camera"]["playing"]=not x["camera"]["playing"];x["camera"]["time"]+=.01
                step0={"key":key,**shot0(view,"viewport",x),"events":events0("viewport",key,True,key=="Space"),"pixels":None}
                if name:
                    serial+=1;seed=0 if name in ("reset","scene-home","play-reset") else serial
                    step0["pixels"]=px(view+"-"+name+".rgba",x,seed,serial)
                steps.append(step0)
            row={"view":view,"w":w,"h":h,"initial":initial,"first":first,"activation":"Enter" if view=="desktop" else "Space","viewport":vp,"native":steps,"count":int(desired),"guide":None}
            static={"view":view,"w":w,"h":h,"initial":dom0(view,"body",no=True),"count":int(desired),"guide":None}
            if desired:
                home=deepcopy(x)
                bf=shot0(view,"guide",home);bf["pixels"]=px(view+"-guide-before.rgba",home,0,serial)
                toggles=[{"key":key,**shot0(view,"guide",home,opened),"events":events0("guide",key,False),"pixels":px(view+"-guide-"+str(i)+".rgba",home,0,serial)} for i,(key,opened) in enumerate(zip(("Enter","Space","Space","Enter"),(True,False,True,False),strict=True))]
                row["guide"]={"trace":[act("guide")],"before":bf,"toggles":toggles,"next":shot0(view,"next",home),"returned":shot0(view,"guide",home)}
                static["guide"]={"trace":[act("guide")],"before":dom0(view,"guide",no=True),"opened":dom0(view,"guide",True,True),"closed":dom0(view,"guide",no=True)}
            ls.append(row);nj.append(static)
        return {"schema":"tria-r67-studio-keyboard-guide-v1","scope":SCOPE,"source":{},"playwright":"1.62.1","browser":"151.0.0.1","lanes":ls,"noJs":nj,"signals":{"errors":[],"external":[],"http":[]},"targetPassed":desired}
    enc=lambda x:json.dumps(x).encode()
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);old=d/"old";new=d/"new";old.mkdir();new.mkdir()
        x=synth(old,False);y=synth(new,True)
        assert inspect(enc(x),1,old)["classification"]=="confirmed_guarded_old_discoverability_gap"
        assert inspect(enc(y),0,new)["classification"]=="observed_native_keyboard_guide"
        def reject(m,desired=True,rc=None):
            data=deepcopy(y if desired else x);m(data)
            try:inspect(enc(data),int(not desired) if rc is None else rc,new if desired else old)
            except (AssertionError,TypeError,KeyError,ValueError):return
            raise AssertionError("Malformed/mixed observation accepted")
        reject(lambda a:a["lanes"].pop());reject(lambda a:a["noJs"].pop())
        reject(lambda a:a["noJs"][0].update(count=0));reject(lambda a:a.update(targetPassed=False))
        reject(lambda a:a["lanes"][0]["native"][0]["state"]["camera"].update(yaw=1))
        reject(lambda a:a["lanes"][0]["native"][1]["state"]["camera"].update(zoom=1))
        reject(lambda a:a["lanes"][0]["native"][5]["state"].update(scene=1))
        reject(lambda a:a["lanes"][0]["native"][7]["state"]["camera"].update(playing=False))
        reject(lambda a:a["lanes"][0]["guide"]["toggles"][0]["guide"].update(open=False))
        reject(lambda a:a["lanes"][0]["guide"]["toggles"][1]["state"]["camera"].update(playing=True))
        reject(lambda a:a["lanes"][0]["guide"]["toggles"][0]["events"][0].update(defaultPrevented=True))
        reject(lambda a:a["lanes"][0]["guide"]["before"]["guide"]["rows"][0].update(action="Invented"))
        reject(lambda a:a["noJs"][1]["guide"]["opened"]["guide"].update(contentVisible=False))
        reject(lambda a:a["lanes"][1]["guide"]["before"]["guide"]["summaryRect"].update(height=20))
        reject(lambda a:a["lanes"][0]["guide"]["next"].update(active=a["lanes"][0]["guide"]["before"]["active"]))
        reject(lambda a:a["lanes"][0]["native"][0]["pixels"].update(sha256="0"*64))
        reject(lambda a:a["signals"]["external"].append("unexpected"))
        reject(lambda a:a["lanes"][1]["initial"]["hint"].update(visible=True),False)
        reject(lambda a:None,True,1)
        reject(lambda a:a["lanes"][0]["native"][0]["state"]["tree"][0].update(id=999))
        reject(lambda a:a["lanes"][0]["native"][3]["state"]["tree"][0].update(id=999))
        reject(lambda a:a["lanes"][0]["native"][4]["state"]["tree"][0].update(id=4))
        reject(lambda a:a["lanes"][0]["native"][5]["state"]["tree"][0].update(id=1))
        reject(lambda a:a["lanes"][0]["native"][6]["state"]["tree"][0].update(id=3))
        reject(lambda a:a["lanes"][0]["native"][6]["state"]["tree"][0].update(name="changed"))
        reject(lambda a:a["lanes"][0]["native"][6]["state"]["tree"].reverse())
        reject(lambda a:a["lanes"][0]["native"][6]["state"]["tree"][0].update(visible=False))
        reject(lambda a:a["lanes"][0]["native"][9]["state"]["tree"][0].update(id=1))
        reject(lambda a:a["lanes"][0]["guide"]["before"]["state"]["tree"][0].update(id=1))
    print("Parser-only R67 guide checks: exact old/desired branches; 29 malformed/mixed rejected; no actual browser claim.")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true")
    for n in ("raw","runner-exit","test-source","build-source","pages","binding","origin","expected-host","evidence"):p.add_argument("--"+n,type=Path)
    p.add_argument("--expect",choices=("old","desired"));p.add_argument("--expected-origin-sha")
    a=p.parse_args()
    if a.self_test:self_test();return
    assert all(getattr(a,n.replace("-","_")) is not None for n in ("raw","runner-exit","test-source","build-source","pages","binding","origin","expected-host","evidence","expect","expected-origin-sha"))
    raw=reg(a.raw.resolve());rc=reg(a.runner_exit.resolve());assert rc in (b"0\n",b"1\n")
    r=inspect(raw,int(rc),a.evidence)
    assert r["classification"]==("confirmed_guarded_old_discoverability_gap" if a.expect=="old" else "observed_native_keyboard_guide")
    r["source"],r["compileOrigin"]=provenance(raw,a)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
