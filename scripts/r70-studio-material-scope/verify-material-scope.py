"""R70 independent actual material override scope discovery and native frame comparator."""
import argparse,hashlib,json,math,re,subprocess,sys,tempfile
from copy import deepcopy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual standalone CPU Studio material override scope discovery and native frame controls; no renderer or screen-reader claim'
FILES=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','scripts/r70-studio-material-scope/material-scope-browser.cjs','scripts/r70-studio-material-scope/verify-material-scope.py')
VIEWS=(('desktop',1440,900),('mobile',390,844))
def keys(x,v):assert isinstance(x,dict) and set(x)==set(v),(set(x),set(v))
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def reg(p):
 assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
 return p.read_bytes()
NONE="No selection: all eligible shaded scene draws. Unlit and custom shaders are excluded."
def chosen(n):return f"Selected node: {n}. Only its direct eligible shaded draws; not descendants. Unlit and custom shaders are excluded. A node may have no eligible draws."
SID="mat-override-scope"
KINDS=("rough-end","metal-home","global-on","global-off","root-select","root-on","root-clear-on","global-off-after-clear","child-select","child-on","child-off-repeat","child-on-repeat","child-clear-on","global-off-final","shader-scene","custom-select","custom-on","custom-off","custom-clear")
INS=("initial-global","selected-zero-root","cleared-global-on","selected-pbr-child","child-cleared-global-on","selected-custom-shader","final-global")
SHADER=("Live Shader Stage","Shader Plinth","Shader Knot","Shader Sphere","Displaced Wave Sheet")
NOSCRIPT="This is a real Rust/WebAssembly rendering studio. Enable JavaScript and WebAssembly to load and use it."
def address(a):
 keys(a,("path","search","hash","historyLength","navigationEntries","timeOrigin"))
 assert (a["path"],a["search"],a["hash"])==("/tria-rs/studio/","?scene=physical-pbr-matrix&keep=opaque%20value","#cpu")
 assert type(a["historyLength"]) is int and a["historyLength"]>=1 and a["navigationEntries"]==1 and type(a["timeOrigin"]) in (int,float) and a["timeOrigin"]>0
def focus(f):
 keys(f,("id","nodeId","tag","path","focusVisible","documentHasFocus","rect","viewport","scrollWidth","outlineWidth","outlineStyle"))
 assert all(isinstance(f[k],str) for k in ("id","tag","path","outlineStyle")) and f["path"].startswith("html")
 assert f["nodeId"] is None or type(f["nodeId"]) is int and f["nodeId"]>=0
 assert all(type(f[k]) is bool for k in ("focusVisible","documentHasFocus"))
 keys(f["rect"],("x","y","w","h"));assert all(type(v) in (int,float) and math.isfinite(v) for v in f["rect"].values())
 assert len(f["viewport"])==2 and all(type(v) in (int,float) and v>0 for v in f["viewport"])
 assert type(f["scrollWidth"]) is int and 1<=f["scrollWidth"]<=f["viewport"][0]+1
 assert type(f["outlineWidth"]) in (float,int) and math.isfinite(f["outlineWidth"])
def keyboard(f,id=None,node=None):
 focus(f);assert f["focusVisible"] and f["documentHasFocus"]
 if id is not None:assert f["id"]==id and f["nodeId"] is None
 if node is not None:assert f["nodeId"]==node and f["tag"]=="BUTTON"
def selected(s):return [n["id"] for n in s["tree"] if n["selected"]]
def mat_values(s):return {k:float(v) for k,v in s["material"]["values"].items()}
def state(s,desired,scene,sel,enabled,rough,metal):
 keys(s,("scene","name","picked","nativeName","tree","rows","selectedTab","material","camera","engine","backend","forcedCpu","forcedWebGl2","controls","address","guideCount","downloadCount","licenseOpen","active"))
 assert (s["scene"],s["name"])==(scene,"Physical PBR Matrix" if scene==1 else "Live Shader Graph")
 assert (s["engine"],s["backend"],s["forcedCpu"],s["forcedWebGl2"],s["guideCount"],s["downloadCount"],s["licenseOpen"])==("cpu","CPU · Rust/WASM",True,False,1,1,False)
 assert s["camera"]=={"yaw":.08 if scene==1 else .44,"pitch":.08 if scene==1 else .28,"zoom":1,"time":0,"playing":False}
 assert s["controls"]=={"light":"-16","elev":"49","speed":"1"};address(s["address"]);focus(s["active"])
 assert s["selectedTab"] in ("tab-scenes","tab-inspector","tab-tree")
 assert len(s["tree"])==len(s["rows"])==(37 if scene==1 else 5)
 ids=[]
 for n,r in zip(s["tree"],s["rows"],strict=True):
  keys(n,("id","name","depth","visible","selected"));keys(r,("id","text","selected","level","tabIndex"))
  assert type(n["id"]) is int and n["id"]>=0 and type(n["depth"]) is int and n["depth"]>=0 and isinstance(n["name"],str) and n["name"] and type(n["visible"]) is type(n["selected"]) is bool
  assert (r["id"],r["text"],r["selected"],r["level"])==(n["id"],n["name"]+("" if n["visible"] else " (culled)"),str(n["selected"]).lower(),n["depth"]+1)
  assert type(r["tabIndex"]) is int and r["tabIndex"] in (0,-1);ids.append(n["id"])
 assert len(set(ids))==len(ids) and sum(r["tabIndex"]==0 for r in s["rows"])==1 and selected(s)==sel
 if scene==1:
  assert ids[0]==0 and tuple(n["name"] for n in s["tree"][:3])==("Physical PBR Matrix","Transmission Backdrop","EON Copper · Rough 0.00")
 else:
  assert ids[0]>0 and tuple(n["name"] for n in s["tree"])==SHADER
 name=next((n["name"] for n in s["tree"] if n["selected"]),"")
 assert s["nativeName"]==name and s["picked"]==(name or "—")
 m=s["material"];keys(m,("enabled","label","values","scope"))
 assert m["enabled"] is enabled and m["label"]=="Override Selected / Scene PBR" and mat_values(s)=={"rough":rough,"metal":metal,"coat":0,"sheen":0,"irid":0}
 q=m["scope"];keys(q,("count","text","role","live","atomic","describedBy","visible"))
 if desired:
  assert q["count"]==1 and q["text"]==(chosen(name) if sel else NONE)
  assert (q["role"],q["live"],q["atomic"])==("status","polite","true") and SID in q["describedBy"].split()
  assert q["visible"] is (s["selectedTab"]=="tab-inspector")
 else:
  assert q=={"count":0,"text":None,"role":None,"live":None,"atomic":None,"describedBy":None,"visible":False}
class Evidence:
 def __init__(self,d):self.d=d.resolve();self.seen=set()
 def frame(self,q,n,scene):
  keys(q,("scene","serial","w","h","file","bytes","sha256"));assert q["scene"]==scene and all(type(q[k]) is int and q[k]>0 for k in ("serial","w","h"))
  assert q["file"]==n and n not in self.seen and re.fullmatch("[a-z0-9-]+[.]rgba",n)
  b=reg(self.d/n);assert pair(b)=={k:q[k] for k in ("bytes","sha256")} and len(b)==q["w"]*q["h"]*4 and len(set(memoryview(b).cast("I")))>32
  self.seen.add(n);return b
 def finish(self):assert self.seen=={p.name for p in self.d.iterdir()} and len(self.seen)==40
def trusted(a,kind,sel_before,sel_after):
 e=a["events"];assert isinstance(e,list) and e
 for x in e:
  keys(x,("type","target","nodeId","sceneButton","key","detail","pointerType","trusted","prevented"))
  assert x["trusted"] is True and type(x["prevented"]) is bool and x["type"] in ("keydown","pointerdown","click","input","change")
 keysdown=[v for v in e if v["type"]=="keydown"];clicks=[v for v in e if v["type"]=="click"]
 if kind=="shader-scene":
  assert a["key"] is None and a["sceneButton"]==7 and not keysdown
  assert all(v["sceneButton"]==7 and v["nodeId"] is None for v in e)
  assert len(clicks)==1 and clicks[0]["detail"]>=1 and any(v["type"]=="pointerdown" and v["pointerType"]=="mouse" for v in e)
  return
 assert a["sceneButton"] is None and len(keysdown)==1 and not keysdown[0]["prevented"]
 assert not any(v["type"]=="pointerdown" for v in e)
 if kind in ("rough-end","metal-home"):
  id,key=("mat-rough","End") if kind=="rough-end" else ("mat-metal","Home")
  assert a["key"]==keysdown[0]["key"]==key and not clicks and any(v["type"]=="input" for v in e)
  assert all(v["target"]==id and v["nodeId"] is None and v["sceneButton"] is None for v in e)
 elif kind.endswith("-select"):
  assert a["key"]==keysdown[0]["key"]=="Enter" and len(clicks)==1 and clicks[0]["detail"]==0
  assert len(sel_after)==1 and all(v["target"]=="" and v["nodeId"]==sel_after[0] and v["sceneButton"] is None for v in e)
 elif kind in ("root-clear-on","child-clear-on","custom-clear"):
  assert sel_before and not sel_after and a["key"]==keysdown[0]["key"]=="Enter" and len(clicks)==1 and clicks[0]["detail"]==0
  assert all(v["target"]=="clear-pick" and v["nodeId"] is None and v["sceneButton"] is None for v in e)
 else:
  assert a["key"]=="Space" and keysdown[0]["key"]==" " and len(clicks)==1 and clicks[0]["detail"]==0
  assert any(v["type"]=="input" for v in e) and all(v["target"]=="mat-enable" and v["nodeId"] is None and v["sceneButton"] is None for v in e)
def stage_rows(s):return [(n["id"],n["name"],n["depth"],n["visible"]) for n in s["tree"]]
def same_state(a,b):
 for k in ("scene","camera","engine","backend","forcedCpu","forcedWebGl2","address","controls","guideCount","downloadCount","licenseOpen"):assert a[k]==b[k],k
 assert stage_rows(a)==stage_rows(b)
def expected_after(kind,s,scene,sel,enabled,rough,metal):
 if kind=="rough-end":rough=1.0
 elif kind=="metal-home":metal=0.0
 elif kind=="shader-scene":scene=7;sel=[]
 elif kind=="root-select":sel=[0]
 elif kind=="child-select":sel=[s["tree"][2]["id"]]
 elif kind=="custom-select":sel=[s["tree"][2]["id"]]
 elif kind in ("root-clear-on","child-clear-on","custom-clear"):sel=[]
 else:enabled=not enabled
 return scene,sel,enabled,rough,metal
def inspect(raw,rc,d):
 r=strict(raw);keys(r,("schema","scope","source","playwright","browser","lanes","noJs","signals","targetPassed"))
 assert (r["schema"],r["scope"],r["playwright"])==("tria-r70-studio-material-scope-v1",SCOPE,"1.62.1")
 assert re.fullmatch("[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+",r["browser"]) and r["signals"]=={"errors":[],"external":[],"http":[]}
 all_scope=[x["state"]["material"]["scope"]["count"] for l in r["lanes"] for x in l["inspections"]]
 assert len(all_scope)==14 and (all_scope==[0]*14 or all_scope==[1]*14)
 desired=all_scope==[1]*14;assert r["targetPassed"] is desired and rc==int(not desired)
 ev=Evidence(d);rows=[]
 for l,(view,w,h) in zip(r["lanes"],VIEWS,strict=True):
  keys(l,("view","w","h","initial","initialFrame","first","viewport","inspections","actions"));assert (l["view"],l["w"],l["h"])==(view,w,h)
  scene,sel,enabled,rough,metal=1,[],False,.36,.5
  initial=l["initial"];state(initial,desired,scene,sel,enabled,rough,metal)
  assert initial["active"]["tag"]=="BODY" and initial["selectedTab"]=="tab-scenes"
  keyboard(l["first"],id="studio-skip-viewport");focus(l["viewport"]);assert l["viewport"]["id"]=="viewport" and l["viewport"]["documentHasFocus"]
  base=ev.frame(l["initialFrame"],view+"-initial.rgba",1);frames={"initial":base}
  previous=initial;last_serial=l["initialFrame"]["serial"];states={}
  for kind,a in zip(KINDS,l["actions"],strict=True):
   keys(a,("kind","key","sceneButton","before","after","events","pixels"));assert a["kind"]==kind
   before,after=a["before"],a["after"];state(before,desired,scene,sel,enabled,rough,metal);same_state(previous,before)
   old_sel=sel
   scene,sel,enabled,rough,metal=expected_after(kind,before,scene,sel,enabled,rough,metal)
   state(after,desired,scene,sel,enabled,rough,metal)
   if kind!="shader-scene":same_state(before,after)
   else:
    assert before["address"]==after["address"] and before["engine"]==after["engine"] and not set(n["id"] for n in before["tree"])&set(n["id"] for n in after["tree"])
   trusted(a,kind,old_sel,sel)
   panel="tab-scenes" if kind=="shader-scene" else "tab-tree" if kind.endswith("-select") or kind in ("root-clear-on","child-clear-on","custom-clear") else "tab-inspector"
   assert before["selectedTab"]==after["selectedTab"]==panel
   if kind.endswith("-select"):keyboard(before["active"],node=sel[0]);keyboard(after["active"],node=sel[0])
   elif kind in ("root-clear-on","child-clear-on","custom-clear"):keyboard(before["active"],id="clear-pick");keyboard(after["active"],id="clear-pick")
   elif kind in ("rough-end","metal-home"):keyboard(before["active"],id="mat-rough" if kind=="rough-end" else "mat-metal");keyboard(after["active"],id="mat-rough" if kind=="rough-end" else "mat-metal")
   elif kind!="shader-scene":keyboard(before["active"],id="mat-enable");keyboard(after["active"],id="mat-enable")
   f=ev.frame(a["pixels"],view+"-"+kind+".rgba",scene)
   assert a["pixels"]["serial"]>last_serial and (a["pixels"]["w"],a["pixels"]["h"])==(l["initialFrame"]["w"],l["initialFrame"]["h"])
   frames[kind]=f;last_serial=a["pixels"]["serial"];previous=after;states[kind]=after
  # Full-buffer controls demonstrate unchanged existing scope policy; no local
  # pixel-mask assumptions or thresholds, and no synthetic renderer.
  for name in ("rough-end","metal-home","global-off","root-select","root-on","global-off-after-clear","global-off-final"):assert frames[name]==base,name
  assert frames["global-on"]!=base and frames["root-clear-on"]==frames["child-clear-on"]==frames["global-on"]
  assert frames["child-select"]!=base and frames["child-on"]!=frames["child-select"]
  assert frames["child-off-repeat"]==frames["child-select"] and frames["child-on-repeat"]==frames["child-on"]
  assert frames["shader-scene"]!=base and frames["custom-on"]==frames["custom-off"]==frames["custom-select"] and frames["custom-clear"]==frames["shader-scene"]
  ins_states={"initial-global":initial,"selected-zero-root":states["root-select"],"cleared-global-on":states["root-clear-on"],"selected-pbr-child":states["child-select"],"child-cleared-global-on":states["child-clear-on"],"selected-custom-shader":states["custom-select"],"final-global":states["custom-clear"]}
  for name,x in zip(INS,l["inspections"],strict=True):
   assert x["kind"]==name;keys(x,("kind","state"));q=x["state"];p=ins_states[name]
   vals=mat_values(p);state(q,desired,p["scene"],selected(p),p["material"]["enabled"],vals["rough"],vals["metal"]);same_state(p,q)
   assert q["selectedTab"]=="tab-inspector";keyboard(q["active"],id="mat-enable")
  rows.append({"view":view,"scopeStates":7,"rootZeroSelected":True,"globalChanged":True,"rootGroupNoEffect":True,"pbrChildChangedExactRepeat":True,"customShaderNoEffect":True,"clearToGlobalExact":True,"fullRgba":20})
 for n,(view,w,h) in zip(r["noJs"],VIEWS,strict=True):
  assert n=={"view":view,"w":w,"h":h,"scopeCount":int(desired),"scopeVisible":False,"inspectorHidden":True,"skipHidden":True,"noscript":NOSCRIPT}
 ev.finish()
 return {"scope":SCOPE,"classification":"observed_material_override_scope" if desired else "confirmed_guarded_old_material_scope_absence","runnerExit":rc,"raw":pair(raw),"browser":r["browser"],"playwright":r["playwright"],"scopeStates":14,"actualExplicitScopes":14 if desired else 0,"rawRgba":40,"healthyGlobalRootChildCustomControls":8,"noJsControls":2,"rows":rows,"allExact":True}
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
    assert oi["schema"]=="tria-r70-studio-build-origin-v1" and oi["source"]=={"commit":r["buildCommit"],"tree":r["buildTree"]} and oi["studio"]==built
    if a.expect=="old":
        assert oi["mode"]=="reused_verified_main_pages" and oi["compileOrigin"]["runId"]!=r["runId"]
        for n in ("deploymentArtifact","browserArtifact"):
            v=oi["compileOrigin"][n];assert v["artifact"]>0 and v["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",v["sha256"])
    else:
        assert oi["mode"]=="fresh_for_observation" and oi["compileOrigin"]=={k:r[k] for k in ("runId","attempt","job")}
    return r,oi


def self_test():
 # Pure synthetic parser tests only. No actual browser/rendering claim.
 def synthetic(d,desired):
  def fc(id="",node=None,k=True,tag="BUTTON"):
   return {"id":id,"nodeId":node,"tag":tag,"path":"html>"+str(id or node),"focusVisible":k,"documentHasFocus":True,
           "rect":{"x":10,"y":10,"w":80,"h":48},"viewport":[390,844],"scrollWidth":390,"outlineWidth":2,"outlineStyle":"solid"}
  def st(scene,sel,enabled,rough,metal,active,tab):
   names=("Physical PBR Matrix","Transmission Backdrop","EON Copper · Rough 0.00")+tuple("PBR "+str(i) for i in range(34)) if scene==1 else SHADER
   first=0 if scene==1 else 37
   tr=[{"id":first+i,"name":n,"depth":0 if i==0 else 1,"visible":True,"selected":first+i in sel} for i,n in enumerate(names)]
   tabstop=active["nodeId"] if active["nodeId"] is not None else first
   rows=[{"id":n["id"],"text":n["name"],"selected":str(n["selected"]).lower(),"level":n["depth"]+1,"tabIndex":0 if n["id"]==tabstop else -1} for n in tr]
   name=next((n["name"] for n in tr if n["selected"]),"")
   scope={"count":1,"text":chosen(name) if sel else NONE,"role":"status","live":"polite","atomic":"true","describedBy":SID,"visible":tab=="tab-inspector"} if desired else {"count":0,"text":None,"role":None,"live":None,"atomic":None,"describedBy":None,"visible":False}
   return {"scene":scene,"name":"Physical PBR Matrix" if scene==1 else "Live Shader Graph","picked":name or "—","nativeName":name,"tree":tr,"rows":rows,
      "selectedTab":tab,"material":{"enabled":enabled,"label":"Override Selected / Scene PBR","values":{"rough":str(rough),"metal":str(metal),"coat":"0","sheen":"0","irid":"0"},"scope":scope},
      "camera":{"yaw":.08 if scene==1 else .44,"pitch":.08 if scene==1 else .28,"zoom":1,"time":0,"playing":False},"engine":"cpu","backend":"CPU · Rust/WASM","forcedCpu":True,"forcedWebGl2":False,
      "controls":{"light":"-16","elev":"49","speed":"1"},"address":{"path":"/tria-rs/studio/","search":"?scene=physical-pbr-matrix&keep=opaque%20value","hash":"#cpu","historyLength":2,"navigationEntries":1,"timeOrigin":1},
      "guideCount":1,"downloadCount":1,"licenseOpen":False,"active":active}
  def fr(view,name,scene,serial,shade):
   b=bytes((i+shade)%251 for i in range(8*8*4));f=view+"-"+name+".rgba";(d/f).write_bytes(b)
   return {"scene":scene,"serial":serial,"w":8,"h":8,"file":f,**pair(b)}
  def events(id,node,scene,key,pointer,slider=False,check=False):
   def e(t,k=None,de=None,pt=None):return {"type":t,"target":id,"nodeId":node,"sceneButton":scene,"key":k,"detail":de,"pointerType":pt,"trusted":True,"prevented":False}
   if pointer:return [e("pointerdown",de=0,pt="mouse"),e("click",de=1)]
   r=[e("keydown"," " if key=="Space" else key,de=0)]
   if not slider:r.append(e("click",de=0))
   if slider or check:r.extend((e("input"),e("change")))
   return r
  shades={k:0 for k in KINDS}
  for k in ("global-on","root-clear-on","child-clear-on"):shades[k]=1
  for k in ("child-select","child-off-repeat"):shades[k]=2
  for k in ("child-on","child-on-repeat"):shades[k]=3
  for k in ("shader-scene","custom-clear"):shades[k]=4
  for k in ("custom-select","custom-on","custom-off"):shades[k]=5
  lanes=[];no=[]
  for view,w,h in VIEWS:
   scene,sel,enabled,rough,metal=1,[],False,.36,.5
   initial=st(scene,sel,enabled,rough,metal,fc(k=False,tag="BODY"),"tab-scenes")
   init_frame=fr(view,"initial",scene,1,0);actions=[];states={}
   for i,kind in enumerate(KINDS,2):
    panel="tab-scenes" if kind=="shader-scene" else "tab-tree" if kind.endswith("-select") or kind in ("root-clear-on","child-clear-on","custom-clear") else "tab-inspector"
    if kind in ("rough-end","metal-home"):id,key=("mat-rough","End") if kind=="rough-end" else ("mat-metal","Home");node=None;tag="INPUT"
    elif kind.endswith("-select"):id="";key="Enter";node={"root-select":0,"child-select":2,"custom-select":39}[kind];tag="BUTTON"
    elif kind in ("root-clear-on","child-clear-on","custom-clear"):id,key,node,tag="clear-pick","Enter",None,"BUTTON"
    elif kind=="shader-scene":id,key,node,tag="",None,None,"BUTTON"
    else:id,key,node,tag="mat-enable","Space",None,"INPUT"
    act=fc(id,node,k=kind!="shader-scene",tag=tag)
    before=st(scene,sel,enabled,rough,metal,act,panel)
    scene,sel,enabled,rough,metal=expected_after(kind,before,scene,sel,enabled,rough,metal)
    after=st(scene,sel,enabled,rough,metal,act,panel)
    sc=7 if kind=="shader-scene" else None
    actions.append({"kind":kind,"key":key,"sceneButton":sc,"before":before,"after":after,
       "events":events(id,node,sc,key,kind=="shader-scene",kind in ("rough-end","metal-home"),id=="mat-enable"),"pixels":fr(view,kind,scene,i,shades[kind])})
    states[kind]=after
   ins_states={"initial-global":initial,"selected-zero-root":states["root-select"],"cleared-global-on":states["root-clear-on"],"selected-pbr-child":states["child-select"],"child-cleared-global-on":states["child-clear-on"],"selected-custom-shader":states["custom-select"],"final-global":states["custom-clear"]}
   ins=[]
   for k,p in ins_states.items():
    v=mat_values(p);ins.append({"kind":k,"state":st(p["scene"],selected(p),p["material"]["enabled"],v["rough"],v["metal"],fc("mat-enable",tag="INPUT"),"tab-inspector")})
   lanes.append({"view":view,"w":w,"h":h,"initial":initial,"initialFrame":init_frame,"first":fc("studio-skip-viewport"),"viewport":fc("viewport",tag="DIV"),"inspections":ins,"actions":actions})
   no.append({"view":view,"w":w,"h":h,"scopeCount":int(desired),"scopeVisible":False,"inspectorHidden":True,"skipHidden":True,"noscript":NOSCRIPT})
  return {"schema":"tria-r70-studio-material-scope-v1","scope":SCOPE,"source":{},"playwright":"1.62.1","browser":"151.0.0.1","lanes":lanes,"noJs":no,"signals":{"errors":[],"external":[],"http":[]},"targetPassed":desired}
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp);enc=lambda x:json.dumps(x).encode();old=synthetic(d,False);new=synthetic(d,True)
  assert inspect(enc(old),1,d)["classification"]=="confirmed_guarded_old_material_scope_absence"
  assert inspect(enc(new),0,d)["classification"]=="observed_material_override_scope"
  count=0
  def reject(fn,r=new,rc=0):
   nonlocal count
   q=deepcopy(r);fn(q)
   try:inspect(enc(q),rc,d)
   except (AssertionError,KeyError,ValueError,TypeError,FileNotFoundError):count+=1;return
   raise AssertionError("malformed fixture admitted")
  reject(lambda x:x["lanes"][0]["inspections"][1]["state"]["material"]["scope"].update(text=NONE))
  reject(lambda x:x["lanes"][1]["inspections"][0]["state"]["material"]["scope"].update(count=0))
  reject(lambda x:x["lanes"][0]["inspections"][3]["state"]["material"]["scope"].update(role="note"))
  reject(lambda x:x["lanes"][0]["inspections"][1]["state"]["material"]["scope"].update(describedBy="other"))
  reject(lambda x:x["lanes"][1]["inspections"][2]["state"]["material"]["scope"].update(visible=False))
  reject(lambda x:x["lanes"][0]["actions"][4]["after"]["tree"][0].update(selected=False))
  reject(lambda x:x["lanes"][0]["actions"][9]["after"].update(nativeName="wrong"))
  reject(lambda x:x["lanes"][0]["actions"][0]["events"][0].update(trusted=False))
  reject(lambda x:x["lanes"][0]["actions"][2]["after"]["camera"].update(yaw=1))
  reject(lambda x:x["lanes"][1]["actions"][2]["after"]["address"].update(hash="#auto"))
  reject(lambda x:x["lanes"][0]["actions"][7]["after"].update(selectedTab="tab-scenes"))
  reject(lambda x:x["lanes"][0]["actions"][0]["after"]["material"]["values"].update(rough=".4"))
  # Native range sanitization: min .04, step .02, authored .35 ties upward to .36.
  reject(lambda x:x["lanes"][0]["initial"]["material"]["values"].update(rough=".35"))
  reject(lambda x:x["lanes"][0]["actions"][4]["after"]["rows"][1].update(tabIndex=0))
  reject(lambda x:x["lanes"][0]["actions"][5]["pixels"].update(sha256="0"*64))
  reject(lambda x:x["lanes"][1]["actions"][5]["pixels"].update(file="mobile-global-on.rgba"))
  reject(lambda x:x["lanes"][0]["actions"][15]["after"]["tree"][0].update(id=0))
  reject(lambda x:x["noJs"][0].update(scopeVisible=True))
  reject(lambda x:x["signals"]["errors"].append("x"))
  reject(lambda x:x.update(targetPassed=False))
  reject(lambda x:None,old,0)
  reject(lambda x:x["lanes"][0]["inspections"][0]["state"]["material"]["scope"].update(count=1),old,1)
  # Full buffer causal negative: recompute the file digest, still reject if
  # the actual global effect is absent, not just metadata tampering.
  p=d/"desktop-global-on.rgba";orig=p.read_bytes()
  try:
   b=(d/"desktop-initial.rgba").read_bytes();p.write_bytes(b)
   reject(lambda x:x["lanes"][0]["actions"][2]["pixels"].update(pair(b)))
  finally:p.write_bytes(orig)
  assert count==23,count
 print("Parser-only R70 material scope checks: exact old/desired branches; 23 malformed/mixed or missing-effect rejected; no actual browser claim.")
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true")
 for n in ("raw","runner-exit","test-source","build-source","pages","binding","origin","expected-host","evidence"):p.add_argument("--"+n,type=Path)
 p.add_argument("--expect",choices=("old","desired"));p.add_argument("--expected-origin-sha")
 a=p.parse_args()
 if a.self_test:self_test();return
 assert all(getattr(a,n.replace("-","_")) is not None for n in ("raw","runner-exit","test-source","build-source","pages","binding","origin","expected-host","evidence","expect","expected-origin-sha"))
 raw=reg(a.raw.resolve());rc=reg(a.runner_exit.resolve());assert rc in (b"0\n",b"1\n")
 r=inspect(raw,int(rc),a.evidence);assert r["classification"]==("confirmed_guarded_old_material_scope_absence" if a.expect=="old" else "observed_material_override_scope")
 r["source"],r["compileOrigin"]=provenance(raw,a);print(json.dumps(r,indent=2))
if __name__=="__main__":main()
