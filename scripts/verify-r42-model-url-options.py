#!/usr/bin/env python3
"""Strict test-first R42 model URL option receipt, raw TAP and actual bytes only.
Usage: verify-r42-model-url-options.py LOG EXIT_FILE RECEIPT
No JS/Tria/browser execution. A valid guarded red is a classification, not a
passing product test. This draft has not run any product or guard fixtures.
"""
import base64, copy, hashlib, json, math, re, struct, sys
from pathlib import Path

PREFIX="# R42_MODEL_URL_OPTIONS_WITNESS "
FORMATS=("gltf","glb")
S=32;RED=[255,0,0,255];BLACK=[0,0,0,255];SAMPLES=((16,16),(23,16),(0,0))
MODES={"plain-visible":True,"plain-hidden":False,"getter-visible":True,"getter-hidden":False,"absent":True,"undefined":True,"empty":True}
PLACEMENT_KEYS=["lights","name","parent","position","rotation","scale","visible"]
LAYOUT={
  "controls":(("direct-plain","direct","plain-visible"),("direct-getter","direct","getter-visible"),("url-plain","url","plain-visible"),
      ("direct-hidden","direct","getter-hidden"),("url-hidden","url","plain-hidden"),("url-unnamed","url","absent"),("url-empty","url","empty")),
  "getters":(("direct-visible","direct","getter-visible"),("url-visible","url","getter-visible"),("direct-hidden","direct","getter-hidden"),("url-hidden","url","getter-hidden")),
  "default":(("url-absent","url","absent"),("url-undefined","url","undefined")),
}
NAMES={"controls":"direct and URL ModelOptions positive controls","getters":"URL retains stable prototype getters","default":"URL undefined name adopts requested filename"}
TESTS=tuple(f"R42 {f}: {NAMES[c]}"for f in FORMATS for c in LAYOUT)
RECORD_KEYS=("route","mode","keys","inherited","request","progress","raw","parent","root","mesh","name","above","meshAbove","visible","meshVisible","local","world","bounds","geometry","materials","ids","parentChildren","rootChildren","before","after","scene","rgba","rgbaSha256","rgbaBytes","colors","picks","red","black")
def need(v,why):
    if not v:raise AssertionError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def obj(pairs):
    d={}
    for k,v in pairs:need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=obj,parse_constant=lambda n:(_ for _ in ()).throw(ValueError(n)))
def compact(x):return json.dumps(x,separators=(",",":"),ensure_ascii=True).encode()
def strict_keys(d,keys,label):need(isinstance(d,dict)and set(d)==set(keys),"exact "+label+" keys")
def b64(s,label):
    need(isinstance(s,str),"base64 field "+label);b=base64.b64decode(s,validate=True)
    need(base64.b64encode(b).decode()==s,"canonical complete base64 "+label);return b
def fixture_bytes(kind):
    # Independent exact fixture construction, no source script import or WASM.
    pos=struct.pack("<18f",-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,-.5,0,.5,.5,0,-.5,.5,0)
    doc={"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{"byteLength":len(pos)}],
        "bufferViews":[{"buffer":0,"byteLength":len(pos),"target":34962}],
        "accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-.5,-.5,0],"max":[.5,.5,0]}],
        "materials":[{"name":"red","doubleSided":True,"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1],"metallicFactor":0},"extensions":{"KHR_materials_unlit":{}}}],
        "meshes":[{"primitives":[{"attributes":{"POSITION":0},"material":0}]}],"nodes":[{"name":"square","mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    if kind=="gltf":
        doc["buffers"][0]["uri"]="data:application/octet-stream;base64,"+base64.b64encode(pos).decode();return compact(doc)
    j=compact(doc);j+=b" "*((4-len(j)%4)%4);p=pos+b"\0"*((4-len(pos)%4)%4)
    return b"glTF"+struct.pack("<III",2,28+len(j)+len(p),len(j))+b"JSON"+j+struct.pack("<I",len(p))+b"BIN\0"+p
FIX={k:{"bytes":len(fixture_bytes(k)),"sha256":sha(fixture_bytes(k))}for k in FORMATS}
def box(lo,hi):return {"min":lo,"max":hi,"center":[(a+b)/2 for a,b in zip(lo,hi)],"size":[b-a for a,b in zip(lo,hi)]}
BASE=box([-.5,-.5,0],[.5,.5,0]);PLACED=box([.75,-.25,0],[1.25,.25,0])
def requested(f):return f"https://fixture.invalid/requested/model.{f}?rev=1"
def retrieved(f):return f"https://fixture.invalid/retrieved/other.{f}"
def basename(f):return f"model.{f}"
def expected_rgba(placed,visible):
    # Analytic square coverage at pixel centers. Orthographic-in-screen
    # perspective at common depth 4 with FOV pi/3; authored triangle diagonal
    # does not change full square coverage. Edge distances from the nearest
    # center are nonzero; no boundary tolerance or measured-output fitting.
    mul=S/(2*4*math.tan(math.pi/6))
    bounds=PLACED if placed else BASE
    lo,hi=bounds["min"],bounds["max"]
    left=S/2+mul*lo[0];right=S/2+mul*hi[0];top=S/2-mul*hi[1];bottom=S/2-mul*lo[1]
    return b"".join(bytes(RED if visible and left < x+.5 < right and top < y+.5 < bottom else BLACK)for y in range(S)for x in range(S))
def pixels(raw):
    return [list(raw[4*(y*S+x):4*(y*S+x)+4])for x,y in SAMPLES]
def progress(r,fmt):
    rows=r["progress"]
    if r["route"]=="direct" and fmt=="glb":need(rows==[],"direct synchronous GLB has no transfer events");return
    need(isinstance(rows,list)and len(rows)>=2,"actual admitted transport progress")
    prev=0;phase=[]
    for x in rows:
        strict_keys(x,("phase","sourceBytes","dependencyBytes","resourcesCompleted","resourcesTotal"),"progress row")
        need(type(x["sourceBytes"])is int and prev<=x["sourceBytes"]<=FIX[fmt]["bytes"] and all(type(x[k])is int and x[k]==0 for k in ("dependencyBytes","resourcesCompleted","resourcesTotal")),"no external dependencies/actual byte count")
        if x["phase"]=="source":need(x["sourceBytes"]>prev,"strictly increasing admitted source chunks")
        else:need(x["sourceBytes"]==FIX[fmt]["bytes"],"non-source progress only after full source")
        phase.append(x["phase"]);prev=x["sourceBytes"]
    n=phase.count("source");need(n>=1 and phase==["source"]*n+(["dependencies"]if fmt=="gltf"else[])+["import"],"exact embedded JSON/standalone GLB progress order")
    if r["route"]=="direct":need(n==1,"direct JSON single source charge")
    need(prev==FIX[fmt]["bytes"],"exact full source charge")
def general(r,fmt,route,mode):
    strict_keys(r,RECORD_KEYS,"capture")
    need(r["route"]==route and r["mode"]==mode,"exact actual capture route/mode")
    keys=PLACEMENT_KEYS if mode.startswith("plain-")else ["name"]if mode in ("undefined","empty")else []
    need(r["keys"]==keys and r["inherited"]==(PLACEMENT_KEYS if mode.startswith("getter-")else []),"exact ordinary own/prototype option keys, no Proxy")
    want=[]if route=="direct"else [{"requested":requested(fmt),"returned":retrieved(fmt),"sourceBytes":FIX[fmt]["bytes"],"sourceSha256":FIX[fmt]["sha256"]}]
    need(r["request"]==want,"one actual synthetic Response source request only or none for direct")
    progress(r,fmt)
    raw=r["raw"];strict_keys(raw,("method","inputBytes","inputSha256","name","lights","files"),"actual raw admission")
    need(raw["method"]==("load_gltf"if fmt=="gltf"else"load_glb")and raw["inputBytes"]==FIX[fmt]["bytes"]and raw["inputSha256"]==FIX[fmt]["sha256"]and raw["files"]==[],"actual exact live native importer bytes/no sidecars")
    need(type(raw["lights"])is bool and isinstance(raw["name"],str)and raw["name"]==r["name"],"actual native name/light flag and public name")
    need([r[k]for k in ("parent","root","mesh")]==[0,1,2]and all(type(r[k])is int for k in ("parent","root","mesh")),"one fresh independent group/root/mesh ID each")
    need(r["ids"]==[0,1,2]and r["meshAbove"]==r["root"]and r["rootChildren"]==[r["mesh"]]and r["meshVisible"]is True,"actual coherent hierarchy IDs")
    need(r["materials"]==[0]and r["geometry"]=={"vertices":6,"indices":6,"bounds":BASE},"actual independent scene geometry/one material")
    raw_scene=b64(r["scene"],"canonical scene");scene=load(raw_scene)
    need(isinstance(scene,dict)and isinstance(scene.get("nodes"),list)and len(scene["nodes"])==3,"actual canonical scene exact three nodes")
    for label,frame in (("before",0),("after",1)):
        st=r[label];strict_keys(st,("frame","nodes","width","height","sceneSha256"),label+" telemetry")
        need(st=={"frame":frame,"nodes":3,"width":S,"height":S,"sceneSha256":sha(raw_scene)},"one actual CPU frame, no scene mutation")
    need(r["above"] in (None,r["parent"])and type(r["visible"])is bool,"coherent root parent/visibility")
    need(r["parentChildren"]==([r["root"]]if r["above"] is not None else []),"actual parent children before and after placement")
    rgba=b64(r["rgba"],"full RGBA");need(len(rgba)==r["rgbaBytes"]==S*S*4 and r["rgbaSha256"]==sha(rgba),"exact full raw pixel length/hash")
    need(r["colors"]==pixels(rgba),"independently decoded actual sample pixels")
    nred=sum(rgba[i:i+4]==bytes(RED)for i in range(0,len(rgba),4));nblack=sum(rgba[i:i+4]==bytes(BLACK)for i in range(0,len(rgba),4))
    need(nred==r["red"] and nblack==r["black"] and nred+nblack==S*S,"full opaque red/black pixel accounting")
    return scene,rgba
def shape(r,fmt,route,mode,placed,visible,name,lights):
    scene,rgba=general(r,fmt,route,mode)
    need(r["name"]==name and r["raw"]["lights"]is lights and r["visible"]is visible,"exact root name/visible/native lights")
    need(r["above"]==(0 if placed else None)and r["local"]=={"position":[.5,0,0]if placed else [0,0,0],"rotation":[0,0,0,1],"scale":[.5,.5,.5]if placed else [1,1,1]},"expected root-local transform and parent")
    need(r["world"]==([1,0,0]if placed else [0,0,0])and r["bounds"]==(PLACED if placed else BASE),"independent exact world placement and bounds")
    need(rgba==expected_rgba(placed,visible),"independent analytic entire 32x32 square/hidden RGBA, no same-bug reference")
    picks=([None,r["mesh"],None]if placed else [r["mesh"],None,None])if visible else [None,None,None]
    need(r["picks"]==picks,"analytic disjoint pixel pick and blank corner")
    # Inspect canonical scene itself independently of public getters. The
    # serialized order is parent group first, model root, asset mesh.
    group,root,mesh=scene["nodes"]
    need(group.get("name")=="parent"and group.get("parent")is None and group.get("translation")==[.5,0,0],"actual canonical independent parent")
    need(root.get("name")==name and root.get("parent")==r["above"] and root.get("visible",True)is visible
         and root.get("translation",[0,0,0])==r["local"]["position"]and root.get("rotation",[0,0,0,1])==r["local"]["rotation"]and root.get("scale",[1,1,1])==r["local"]["scale"],"actual canonical root values independently agree")
    need(mesh.get("name")=="square"and mesh.get("parent")==1 and mesh.get("visible",True)is True,"actual canonical live asset mesh")
    return scene
EXCLUDED={"route","mode","keys","inherited","request","progress"}
def comparable(r):return {k:v for k,v in r.items()if k not in EXCLUDED}
def identical(a,b,why):need(comparable(a)==comparable(b),why)
def same_except_name(a,b):
    # Compare entire captured state and actual scene semantics with only the
    # documented name field changed. Do not reconstruct or ignore pixels.
    ra,rb=copy.deepcopy(comparable(a)),copy.deepcopy(comparable(b))
    da,db=load(b64(ra.pop("scene"),"control scene")),load(b64(rb.pop("scene"),"target scene"));db["nodes"][1]["name"]=da["nodes"][1]["name"]
    rb["name"]=ra["name"];rb["raw"]["name"]=ra["raw"]["name"]
    for n in ("before","after"):rb[n]["sceneSha256"]=ra[n]["sceneSha256"]
    need(ra==rb and da==db,"default-name defect isolated to root name, every other captured byte/state equal")
def verify_case(f,c,r,controls):
    n=basename(f)
    if c=="controls":
        for label,route,mode in LAYOUT[c]:
            if label=="url-unnamed":shape(r[label],f,route,mode,False,True,n,True)
            elif label=="url-empty":shape(r[label],f,route,mode,False,True,"",True)
            else:shape(r[label],f,route,mode,True,MODES[mode],"placed asset",False)
        identical(r["direct-plain"],r["direct-getter"],"direct prototype and plain same actual whole scene/frame")
        identical(r["direct-plain"],r["url-plain"],"direct and URL plain same actual whole scene/frame")
        identical(r["direct-hidden"],r["url-hidden"],"direct getter and URL plain hidden same actual whole scene/frame")
        same_except_name(r["url-unnamed"],r["url-empty"])
        return "control"
    if c=="getters":
        for label,route,mode in LAYOUT[c]:general(r[label],f,route,mode)
        shape(r["direct-visible"],f,"direct","getter-visible",True,True,"placed asset",False)
        shape(r["direct-hidden"],f,"direct","getter-hidden",True,False,"placed asset",False)
        identical(controls["direct-getter"],r["direct-visible"],"independent direct visible getter reference")
        identical(controls["direct-hidden"],r["direct-hidden"],"independent direct hidden getter reference")
        a,b=r["url-visible"],r["url-hidden"]
        if a["name"]==b["name"]=="placed asset":
            shape(a,f,"url","getter-visible",True,True,"placed asset",False);shape(b,f,"url","getter-hidden",True,False,"placed asset",False)
            identical(r["direct-visible"],a,"actual URL visible getter preserves direct scene/frame")
            identical(r["direct-hidden"],b,"actual URL hidden getter preserves direct scene/frame")
            return "green"
        # Exact predicted *complete* spread loss, not a generic render mismatch.
        shape(a,f,"url","getter-visible",False,True,n,True);shape(b,f,"url","getter-hidden",False,True,n,True)
        identical(controls["url-unnamed"],a,"URL getter baseline lost all inherited placement")
        identical(controls["url-unnamed"],b,"URL getter baseline lost inherited hidden/false flag")
        return "red"
    a,b=r["url-absent"],r["url-undefined"]
    shape(a,f,"url","absent",False,True,n,True);identical(controls["url-unnamed"],a,"independent absent-name URL control")
    if b["name"]==n:
        shape(b,f,"url","undefined",False,True,n,True);identical(a,b,"actual undefined optional name equals omitted")
        return "green"
    shape(b,f,"url","undefined",False,True,"model",True);same_except_name(a,b)
    return "red"
def exact_failure(lines,index,fmt,case):
    start=lines.index(f"not ok {index} - R42 {fmt}: {NAMES[case]}")
    stop=next((i for i in range(start+1,len(lines))if lines[i].startswith("# Subtest:")or re.match(r"^(?:not )?ok \d+ - ",lines[i])),len(lines))
    block="\n".join(lines[start:stop]);sentinel="R42_URL_MODEL_OPTIONS_GETTERS_REQUIRED"if case=="getters"else"R42_URL_MODEL_OPTIONAL_NAME_DEFAULT_REQUIRED"
    need(sentinel in block and re.search(r"(?m)^  code: ['\"]?ERR_ASSERTION['\"]?$",block)and re.search(r"(?m)^  operator: ['\"]?strictEqual['\"]?$",block),"precise target assertion only")
    want,actual=("0","2")if case=="getters"else(basename(fmt),"model")
    for key,value in (("expected",want),("actual",actual)):
        need(re.search(rf"(?m)^  {key}: ['\"]?{re.escape(value)}['\"]?$",block),"exact target assertion "+key)
    need("r42-model-url-options.test.mjs:"in block or "installed-r42-model-url-options.test.mjs:"in block,"exact actual target fixture stack")
def runtime(text,rc):
    lines=text.splitlines();need(lines.count("TAP version 13")==1 and lines.count("1..6")==1,"exact TAP plan six")
    cases=[(m[1],int(m[2]),m[3])for l in lines if(m:=re.fullmatch(r"(ok|not ok) (\d+) - (R42 .+)",l))]
    need([r[1]for r in cases]==list(range(1,7))and [r[2]for r in cases]==list(TESTS),"exact six named actual tests")
    need(sum(bool(re.match(r"^(?:not )?ok \d+ - ",l))for l in lines)==6,"no unrelated top-level test outcomes")
    planned=[(f,c,label)for f in FORMATS for c,rows in LAYOUT.items()for label,_,_ in rows]
    records=[];results={f:{}for f in FORMATS}
    for l in lines:
        if not l.startswith(PREFIX):
            if l.startswith("# "):need(l.startswith("# Subtest: ")or re.fullmatch(r"# (?:tests|suites|pass|fail|cancelled|skipped|todo|duration_ms) [0-9]+(?:\.[0-9]+)?",l),"unexpected/orphan TAP witness comment")
            continue
        need(len(l.encode())<65536,"single bounded exact TAP stdout witness")
        value=load(b64(l.removeprefix(PREFIX),"complete encoded witness"));strict_keys(value,("format","case","label","record"),"witness")
        records.append(value);f,c,label=value["format"],value["case"],value["label"]
        need(f in FORMATS and c in LAYOUT and label not in results[f].setdefault(c,{}),"unique expected witness")
        results[f][c][label]=value["record"]
    need([(x["format"],x["case"],x["label"])for x in records]==planned,"exact 26 independently captured full-frame rows")
    variants=[];i=0
    for f in FORMATS:
        for c in LAYOUT:
            result=verify_case(f,c,results[f][c],results[f]["controls"]);variants.append(result);i+=1
            need(cases[i-1][0]==("not ok"if result=="red"else"ok"),"actual TAP outcome agrees with raw oracle")
            if result=="red":exact_failure(lines,i,f,c)
    need(variants==["control","red","red","control","red","red"]or variants==["control","green","green","control","green","green"],"both actual JSON/GLB branches agree, no incomplete or mixed classification")
    green=variants[1]=="green";need(rc==(0 if green else 1),"actual original process exit")
    summary={"tests":6,"suites":0,"pass":6 if green else 2,"fail":0 if green else 4,"cancelled":0,"skipped":0,"todo":0}
    for k,v in summary.items():need([l for l in lines if l.startswith(f"# {k} ")]==[f"# {k} {v}"],"exact TAP summary "+k)
    reduced=[]
    for w in records:
        r=copy.deepcopy(w);capture=r["record"];del capture["rgba"];del capture["scene"];reduced.append(r)
    return {"classification":"no_gap_observed"if green else"confirmed_guarded_red","classificationVerified":True,"targetPass":green,"originalExit":rc,
        "contractQualification":"Documented requested filename default with explicit undefined, and stable structurally valid model option getters across direct and URL loading. No async caller mutation promise. Actual asset-enabled module, CPU rendering only.",
        "fixture":FIX,"tapSummary":summary,"positiveTests":2,"targetTests":4,"fullRgbaBuffers":len(records),"fullSceneDocuments":len(records),"variants":variants,"witnesses":reduced}
def main(argv):
    log,exit_file,receipt=map(Path,argv);raw=log.read_bytes();result={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"logSha256":sha(raw)}
    try:result.update(runtime(raw.decode(),int(exit_file.read_text())))
    except Exception as e:result["error"]=str(e)or type(e).__name__
    data=(json.dumps(result,indent=2)+"\n").encode();receipt.write_bytes(data);print(data.decode(),end="")
    return 0 if result["classificationVerified"]else 2
if __name__=="__main__":sys.exit(main(sys.argv[1:]))
