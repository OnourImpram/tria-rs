#!/usr/bin/env python3
"""Strict independent R41 CPU outline and installed public type receipts.
Usage:
  script runtime LOG EXIT_FILE RECEIPT
  script run-types PROJECT TSC EVIDENCE_DIR
  script types EVIDENCE_DIR EXIT_FILE RECEIPT
  script --self-test
Type execution is compile-only against the externally audited installed package.
A valid guarded red is a receipt, not a passing product test.
"""
import base64,copy,hashlib,json,re,subprocess,sys
from pathlib import Path

W=H=64; RED=[255,0,0,255]; BLACK=[0,0,0,255]
SAMPLE=((32,45),(45,32),(32,18),(18,32),(32,32),(0,0))
ENTRIES=("base","asset-module")
PREFIX="# R41_GEOMETRY_EDGES_WITNESS "
TESTS=tuple(f"R41 {entry}: {name}" for entry in ENTRIES for name in (
    "manual outline and independent filled/diagonal controls",
    "advertised edges returns independent local triangle snapshot"))
LABELS=("line","point","retired","fractional","overflow","negative","above-pi","nan","infinity","negative-infinity","numeric-string")
PATTERNS=(r"triangle|topology|index count",)*2+(r"geometryId.*no such object",)+(r"geometryId",)*2+(r"angle",)*6
def need(v,why):
    if not v:raise AssertionError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def ih(v):return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def integer(v):return type(v)is int and v>=0
def keys(v,*k):need(isinstance(v,dict)and set(v)==set(k),"exact witness schema: "+",".join(k))
def bbox(lo,hi):return {"min":lo,"max":hi,"center":[(a+b)/2 for a,b in zip(lo,hi)],"size":[b-a for a,b in zip(lo,hi)]}
BOX=bbox([-1,-1,0],[1,1,0]); WORLD=bbox([19,-1,0],[21,1,0]); MOVED=bbox([7,-1,0],[9,1,0])
def info(v,i,b=BOX):return {"vertices":v,"indices":i,"bounds":b}
def check_state(v):
    keys(v,"scene","telemetry","frame","nodes")
    need(ih(v["scene"])and ih(v["telemetry"])and integer(v["frame"]),"actual state hashes/frame")
    nodes=v["nodes"];need(isinstance(nodes,list)and all(integer(i)for i in nodes)and sorted(set(nodes))==nodes,"unique actual sorted nodes")
def error(v,pat,name=None):
    keys(v,"name","message")
    need(isinstance(v["name"],str)and v["name"].endswith("Error")and (name is None or v["name"]==name)and isinstance(v["message"],str)and re.search(pat,v["message"],re.I),"expected field/lifetime error "+pat)
def capture(v,kind,frame,nodes):
    keys(v,"node","before","after","picks","samples","red","black","bytes","sha256","rgba")
    a,b=v["before"],v["after"];check_state(a);check_state(b)
    need(a["frame"]==frame and b["frame"]==frame+1 and a["scene"]==b["scene"] and a["nodes"]==b["nodes"] and len(a["nodes"])==nodes and v["node"]in a["nodes"],"actual one CPU render, scene/node count")
    raw=base64.b64decode(v["rgba"],validate=True)
    need(v["bytes"]==len(raw)==W*H*4 and v["sha256"]==sha(raw),"full actual raw RGBA length/hash")
    px=[list(raw[4*(y*W+x):4*(y*W+x)+4]) for x,y in SAMPLE]
    need(px==v["samples"] and all(raw[i]==255 for i in range(3,len(raw),4)),"independently decoded sample/opaque RGBA")
    red=sum(raw[i:i+4]==bytes(RED) for i in range(0,len(raw),4));black=sum(raw[i:i+4]==bytes(BLACK)for i in range(0,len(raw),4))
    need(v["red"]==red and v["black"]==black and red>100 and black>100,"actual nonvacuous red/black pixel counts")
    hit={"nodeId":v["node"],"kind":"flatTriangle"}
    if kind=="outline":
        need(px==[RED]*4+[BLACK]*2 and v["picks"]==[hit]*4+[None,None],"all four visible flat boundaries and blank interior/corner")
    elif kind=="diagonal":
        need(px[-2:]==[RED,BLACK] and v["picks"][-2:]==[hit,None],"independent diagonal center visible/picked")
    elif kind=="filled":
        need(px[-2:]==[RED,BLACK] and v["picks"][-2:]==[{"nodeId":v["node"],"kind":"triangle"},None],"independent filled center visible/picked")
    else:raise AssertionError("unknown capture kind")
    return raw
def same(v,ref):
    need(v["rgba"]==ref["rgba"]and v["sha256"]==ref["sha256"]and v["samples"]==ref["samples"] and [p["kind"]if p else None for p in v["picks"]]==[p["kind"]if p else None for p in ref["picks"]],"exact entire same-entry independent manual outline and pick kinds")
def manual(v,entry):
    keys(v,"entry","case","manual","diagonal","filled","screen","infos","occupied","retired","ids")
    need(v["entry"]==entry and v["case"]=="manual","expected existing control entry")
    for name,kind in (("manual","outline"),("diagonal","diagonal"),("filled","filled")):capture(v[name],kind,0,1)
    a,b,c=(v[k]for k in ("manual","diagonal","filled"))
    need(a["red"]<b["red"]<c["red"] and len({a["sha256"],b["sha256"],c["sha256"]})==3,"independent outline, diagonal and filled coverage")
    need(v["infos"]==[info(8,8),info(10,10),info(4,6)],"independent manually authored topology counts/bounds")
    sc=v["screen"];keys(sc,"x","y","depth","visible")
    need(sc["visible"]is True and abs(sc["x"]-32)<1e-4 and abs(sc["y"]-(32+8*3**.5))<1e-4 and 0<=sc["depth"]<1,"independent perspective projection")
    error(v["occupied"],r"geometry \d+ is still used by 1 node")
    error(v["retired"],r"geometryId.*no such object")
    need(len(v["ids"])==2 and all(integer(i)for i in v["ids"])and v["ids"][1]==v["ids"][0]+1,"existing retired geometry ID not recycled")
def target(v,entry,ref):
    need(v["entry"]==entry and v["case"]=="target"and v["sourceInfo"]==info(4,6)and v["sourceWorld"]==WORLD,"actual local quad and translated offscreen instance")
    need(integer(v["source"])and integer(v["sourceNode"])and v["source"]==ref["ids"][0]+1,"actual independent source geometry ID")
    before=v["before"];capture(before,"outline",0,2);same(before,ref["manual"])
    need(v["sourceNode"]!=before["node"]and v["sourceNode"]in before["after"]["nodes"],"source instance really present")
    if v["method"]=="undefined":
        keys(v,"entry","case","method","source","sourceNode","sourceInfo","sourceWorld","before","after","error","next")
        error(v["error"],r"^g\.edges is not a function$","TypeError")
        after=v["after"];capture(after,"outline",1,2);same(after,ref["manual"])
        need(after["before"]==before["after"] and v["next"]==v["source"]+1,"absent method neither draws nor changes scene or next geometry ID")
        return "red"
    keys(v,"entry","case","method","source","sourceNode","sourceInfo","sourceWorld","before","derived","derivedInfo","actual",
         "counts","ids","errors","beforeReject","afterReject","unchanged","moved","removedSource","snapshot","occupied","removedDerived","remaining")
    need(v["method"]=="function" and v["derived"]==v["source"]+1 and v["derivedInfo"]==info(8,8),"new independent local line geometry")
    need(v["counts"]==[info(10,10,bbox([0,0,0],[1,1,1])),info(8,8,bbox([0,0,0],[1,1,1])),
        info(24,24,bbox([-.5,-.5,-.5],[.5,.5,.5])),info(0,0,None)],"actual fold thresholds, native cube, empty outline bounds")
    ids=v["ids"];need(ids==list(range(v["derived"]+1,v["derived"]+10)),"all ordinary derivations allocate one ID, rejected calls allocate none")
    need([r["label"]for r in v["errors"]]==list(LABELS),"exact invalid input coverage")
    for r,pat in zip(v["errors"],PATTERNS):error({k:r[k]for k in ("name","message")},pat)
    check_state(v["beforeReject"]);check_state(v["afterReject"])
    need(v["beforeReject"]==v["afterReject"] and v["beforeReject"]["frame"]==2,"no failed derivation mutates state or draws")
    for k,f in (("actual",1),("unchanged",2),("snapshot",3)):
        capture(v[k],"outline",f,1);same(v[k],ref["manual"])
        need(v[k]["node"]==before["node"],"same live outline node")
    need(v["moved"]==info(4,6,MOVED)and v["remaining"]==info(8,8),"source mutation/removal does not change derived snapshot")
    error(v["removedSource"],r"geometryId.*no such object")
    error(v["occupied"],r"geometry \d+ is still used by 1 node")
    error(v["removedDerived"],r"geometryId.*no such object")
    return "green"
def unescape_tap_payload(raw):
    # Node TAP doubles stdout comment backslashes. The actual corrected
    # numeric-string error includes two JSON-escaped quotes, so a physical
    # line can be two bytes longer than its 65536-byte stdout payload.
    # Accept only the observed round-trippable escape form; never infer or
    # insert bytes. The witness JSON and full RGBA oracle still run below.
    need(all(len(run)%2==0 for run in re.findall(r"\\+",raw)),
         "invalid TAP backslash escape")
    decoded=raw.replace("\\\\","\\")
    need(decoded.replace("\\","\\\\")==raw,"exact TAP comment escape round trip")
    return decoded

def parse_witnesses(lines):
    # Node TAP emits each stdout chunk as a separate "# " comment. The
    # baseline and corrected actual records are split inside full RGBA
    # base64 at exact 65536-byte *decoded* stdout payload boundaries.
    # Undo only the observed reporter escape/framing. Keep every original
    # JSON/byte/pixel/ownership predicate unchanged.
    witnesses=[];i=0
    while i<len(lines):
        line=lines[i];i+=1
        if not line.startswith(PREFIX):
            if line.startswith("# "):
                need(line.startswith("# Subtest: ") or re.fullmatch(
                    r"# (?:tests|suites|pass|fail|cancelled|skipped|todo|duration_ms) [0-9]+(?:\.[0-9]+)?",line),
                    "unexpected/orphan TAP comment continuation")
            continue
        fragment=unescape_tap_payload(line[2:]);payload=fragment[len(PREFIX)-2:];chunks=1
        while True:
            try:
                row=json.loads(payload)
                need(isinstance(row,dict),"complete witness object")
                break
            except json.JSONDecodeError as err:
                need(len(fragment.encode("utf-8"))==65536 and chunks<4,
                    "incomplete witness is not an exact full TAP stdout chunk")
                need(err.msg=="Unterminated string starting at" and err.pos>=7
                     and payload[err.pos-7:err.pos+1]=='"rgba":"'
                     and re.fullmatch(r"[A-Za-z0-9+/=]*",payload[err.pos+1:]),
                     "only recover a split RGBA base64 value")
                need(i<len(lines) and lines[i].startswith("# ")
                     and not lines[i].startswith(PREFIX) and re.match(r"# [A-Za-z0-9+/=]",lines[i]),
                     "missing/extraneous or truncated TAP continuation")
                fragment=unescape_tap_payload(lines[i][2:]);i+=1;chunks+=1
                need(0<len(fragment.encode("utf-8"))<=65536,"bounded exact continuation payload")
                payload+=fragment
        witnesses.append(row)
    return witnesses

def runtime(log,rc):
    lines=log.splitlines();need(lines.count("TAP version 13")==1 and lines.count("1..4")==1,"exact TAP version and plan")
    rows=[(m[1],int(m[2]),m[3])for l in lines if(m:=re.fullmatch(r"(ok|not ok) (\d+) - (R41 .+)",l))]
    need([r[1]for r in rows]==[1,2,3,4]and [r[2]for r in rows]==list(TESTS),"exact four named cases")
    need(rows[0][0]==rows[2][0]=="ok","both real existing manual controls passed")
    witnesses=parse_witnesses(lines)
    need(len(witnesses)==4,"exact 4 actual witnesses")
    variants=[]
    for i,entry in enumerate(ENTRIES):
        a,b=witnesses[2*i:2*i+2];manual(a,entry);variant=target(b,entry,a);variants.append(variant)
        need(rows[2*i+1][0]==("ok"if variant=="green"else"not ok"),"target outcome matches actual witness")
        if variant=="red":
            start=lines.index(f"not ok {2*i+2} - "+TESTS[2*i+1])
            stop=next((j for j in range(start+1,len(lines))if lines[j].startswith("# Subtest:")or re.match(r"^(?:not )?ok \d+ - ",lines[j])),len(lines))
            block="\n".join(lines[start:stop])
            need("R41_GEOMETRIES_EDGES_REQUIRED: advertised method is absent"in block and re.search(r"(?m)^  code: ['\"]?ERR_ASSERTION",block)and re.search(r"(?m)^  expected: ['\"]function['\"]",block)and re.search(r"(?m)^  actual: ['\"]undefined['\"]",block),"precise missing additive method assertion, not unrelated runtime/setup failure")
    need(variants[0]==variants[1],"both entries agree")
    green=variants[0]=="green";need(rc==(0 if green else 1),"exact original process exit")
    summary={"tests":4,"suites":0,"pass":4 if green else 2,"fail":0 if green else 2,"cancelled":0,"skipped":0,"todo":0}
    for k,val in summary.items():need([l for l in lines if l.startswith(f"# {k} ")]==[f"# {k} {val}"],"exact TAP summary "+k)
    # Keep full pixel witnesses in the raw original, concise hashes in receipt.
    reduced=copy.deepcopy(witnesses)
    for row in reduced:
        for k,c in row.items():
            if isinstance(c,dict)and "rgba"in c:del c["rgba"]
    return {"classification":"no_gap_observed"if green else"confirmed_guarded_red","classificationVerified":True,"targetPass":green,
        "contractQualification":"Advertised but previously absent additive geometry method; not a regression of a working SDK method. CPU only in both module entries.",
        "originalExit":rc,"tapSummary":summary,"actualPositiveTests":2,"actualTargetTests":2,
        "fullRgbaBuffers":sum(isinstance(c,dict)and "rgba"in c for row in witnesses for c in row.values()),"witnesses":reduced}
# Independent installed TypeScript fixture. Exactly two resolutions per case;
# existing wrong-type calls independently guard strict checking in both states.
HEADER='''import { TriaEngine as Base, type GeometryId } from "@tria-rs/web";
import { TriaEngine as Assets } from "@tria-rs/web/gpu";
declare const cpu: Base;
declare const asset: Assets;
'''
SOURCES={
 "existing":HEADER+'''const source: GeometryId = cpu.geometries.create({positions:[0,0,0,1,0,0,0,1,0]});
cpu.geometries.info(source);
asset.geometries.info(asset.geometries.primitive("box"));
''',
 "target":HEADER+'''const a: GeometryId = cpu.geometries.edges(0);
const b: GeometryId = cpu.geometries.edges(a, .02);
const c: GeometryId = asset.geometries.edges(0);
const d: GeometryId = asset.geometries.edges(c, Math.PI);
''',
 "invalid":HEADER+'''cpu.geometries.info("bad");
cpu.geometries.edges(0, "bad");
asset.geometries.info("bad");
asset.geometries.edges(0, "bad");
''',
}
MODES={"bundler":{"module":"ESNext","moduleResolution":"Bundler"},"nodenext":{"module":"NodeNext","moduleResolution":"NodeNext"}}
SPEC={"@tria-rs/web":"dist/index.d.ts","@tria-rs/web/gpu":"dist/gpu.d.ts"}
def filename(kind):return "r41-edges-"+kind+".ts"
def config(mode,kind):return {"compilerOptions":{"target":"ES2022","lib":["ES2022","DOM","ESNext.Disposable"],**MODES[mode],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]},"include":[filename(kind)]}
def jsonbytes(v):return (json.dumps(v,indent=2)+"\n").encode()
def write(p,b):
    with p.open("xb")as f:f.write(b)
def type_run(project,tsc,e):
    project=project.resolve(strict=True);tsc=tsc.resolve(strict=True)
    installed=(project/"node_modules/@tria-rs/web").resolve(strict=True)
    need(json.loads((project/"package.json").read_text())["type"]=="module","installed ESM consumer")
    need(all((installed/p).is_file()for p in SPEC.values()),"both actual package declarations present")
    e.mkdir();version=subprocess.run(["node",str(tsc),"--version"],capture_output=True,timeout=15,check=False)
    need(version.returncode==0 and version.stdout.strip()==b"Version 6.0.2"and not version.stderr,"pinned actual compiler")
    meta={"node":subprocess.check_output(["node","--version"],text=True).strip(),"compiler":version.stdout.decode().strip(),"project":str(project),"installed":str(installed)}
    write(e/"meta.json",jsonbytes(meta))
    for kind,s in SOURCES.items():
        write(project/filename(kind),s.encode());write(e/filename(kind),s.encode())
    for mode in MODES:
        for kind in SOURCES:
            name=mode+"-"+kind;base="r41-"+name+".tsconfig.json"
            cfg=jsonbytes(config(mode,kind));write(project/base,cfg);write(e/base,cfg)
            p=subprocess.run(["node",str(tsc),"--project",str(project/base),"--traceResolution","--pretty","false"],cwd=project,capture_output=True,timeout=60,check=False)
            write(e/(name+".stdout.log"),p.stdout);write(e/(name+".stderr.log"),p.stderr)
            write(e/(name+".exit.txt"),(str(p.returncode)+"\n").encode())
    return types(e)
def expected_diagnostics(kind,red):
    if kind=="existing":return []
    want=[]
    for n,line in enumerate(SOURCES[kind].splitlines(),1):
        is_edge=".edges("in line
        if kind=="target"and not red:continue
        if not is_edge and kind!="invalid":continue
        if n<=4:continue
        if is_edge and red:
            col=line.index("edges(")+1;code=2339;msg="Property 'edges' does not exist on type 'Geometries'."
        else:
            col=line.index('"bad"')+1;code=2345;msg="Argument of type 'string' is not assignable to parameter of type 'number'."
        want.append((filename(kind),n,col,code,msg))
    return want
def types(e):
    meta=json.loads((e/"meta.json").read_bytes());keys(meta,"node","compiler","project","installed")
    need(re.fullmatch(r"v\d+\.\d+\.\d+",meta["node"])and meta["compiler"]=="Version 6.0.2","actual Node/compiler version")
    project=Path(meta["project"]);installed=Path(meta["installed"])
    need(project.is_absolute()and installed==project/"node_modules/@tria-rs/web","actual installed consumer, not repo/source resolution")
    for kind,s in SOURCES.items():need((e/filename(kind)).read_bytes()==s.encode(),"exact type fixture")
    observed=[]
    for mode in MODES:
        for kind in SOURCES:
            name=mode+"-"+kind
            cfg=(e/("r41-"+name+".tsconfig.json")).read_bytes()
            need(cfg==jsonbytes(config(mode,kind)),"exact strict type config")
            raw=(e/(name+".stdout.log")).read_bytes();log=raw.decode();err=(e/(name+".stderr.log")).read_bytes()
            need(not err,"empty compiler stderr")
            rc=int((e/(name+".exit.txt")).read_text())
            resolutions=re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '([^']+)'",log)
            need(sorted(resolutions)==sorted((k,str(installed/v))for k,v in SPEC.items()),"exact two installed declaration resolutions")
            diag=[]
            for line in log.splitlines():
                if re.search(r"\berror TS\d+:",line):
                    m=re.fullmatch(r"(.+)\((\d+),(\d+)\): error TS(\d+): (.*)",line)
                    need(m is not None,"parse every compiler diagnostic")
                    diag.append((Path(m[1]).name,int(m[2]),int(m[3]),int(m[4]),m[5]))
            observed.append({"mode":mode,"kind":kind,"exit":rc,"diagnostics":diag,"resolutions":list(SPEC.items()),"sourceSha256":sha(SOURCES[kind].encode()),"configSha256":sha(cfg),"stdoutSha256":sha(raw),"stderrSha256":sha(err)})
    variants=[]
    for i in (0,3):
        new=observed[i:i+3]
        def matches(red):
            return all(r["diagnostics"]==expected_diagnostics(r["kind"],red)and r["exit"]==(2 if expected_diagnostics(r["kind"],red)else 0)for r in new)
        red,green=matches(True),matches(False);need(red!=green,"exact existing/target/negative diagnostics per mode")
        variants.append(red)
    need(variants[0]==variants[1],"Bundler and NodeNext target agreement")
    green=not variants[0]
    return {"classification":"no_gap_observed"if green else"confirmed_guarded_red","classificationVerified":True,"targetPass":green,
        "scope":"Installed public TypeScript declarations only, no application execution.","node":meta["node"],"compiler":meta["compiler"],"cases":observed}
def self_test():
    # Pure synthetic classifier branches. No real engine, renderer or compiler
    # is called and none of these bytes may be used as product evidence.
    import tempfile
    def h(s):return sha(s.encode())
    def st(frame,nodes=[0]):return {"scene":h("scene"+str(nodes)),"telemetry":h("telem"+str(frame)), "frame":frame,"nodes":nodes}
    def cap(kind,frame,nodes):
        raw=bytearray(bytes(BLACK)*(W*H))
        count={"outline":200,"diagonal":300,"filled":500}[kind]
        for i in range(1,count+1):raw[i*4:i*4+4]=bytes(RED)
        for x,y in SAMPLE[:4]:raw[4*(y*W+x):4*(y*W+x)+4]=bytes(RED)
        if kind!="outline":raw[4*(32*W+32):4*(32*W+32)+4]=bytes(RED)
        hit={"nodeId":0,"kind":"triangle"if kind=="filled"else"flatTriangle"}
        return {"node":0,"before":st(frame,nodes),"after":st(frame+1,nodes),"picks":[hit]*4+[None if kind=="outline"else hit,None],
            "samples":[list(raw[4*(y*W+x):4*(y*W+x)+4])for x,y in SAMPLE],"red":sum(raw[i:i+4]==bytes(RED)for i in range(0,len(raw),4)),
            "black":sum(raw[i:i+4]==bytes(BLACK)for i in range(0,len(raw),4)),"bytes":len(raw),"sha256":sha(raw),"rgba":base64.b64encode(raw).decode()}
    def er(msg,name="Error"):return {"name":name,"message":msg}
    occupied=er("geometry 0 is still used by 1 node");retired=er("geometryId 0: no such object")
    def cases(green):
        out=[]
        for entry in ENTRIES:
            a={"entry":entry,"case":"manual","manual":cap("outline",0,[0]),"diagonal":cap("diagonal",0,[0]),"filled":cap("filled",0,[0]),
                "screen":{"x":32,"y":32+8*3**.5,"depth":.97,"visible":True},"infos":[info(8,8),info(10,10),info(4,6)],"occupied":occupied,"retired":retired,"ids":[0,1]}
            b={"entry":entry,"case":"target","method":"function"if green else"undefined","source":1,"sourceNode":1,"sourceInfo":info(4,6),"sourceWorld":WORLD,"before":cap("outline",0,[0,1])}
            if green:
                errs=[er("triangle required"),er("triangle required"),retired,er("geometryId is invalid"),er("geometryId is invalid")]+[er("angle invalid","RangeError")]*5+[er('angleRadians is ".02", expected a number',"TypeError")]
                b.update(derived=2,derivedInfo=info(8,8),actual=cap("outline",1,[0]),counts=[info(10,10,bbox([0,0,0],[1,1,1])),info(8,8,bbox([0,0,0],[1,1,1])),info(24,24,bbox([-.5,-.5,-.5],[.5,.5,.5])),info(0,0,None)],
                    ids=list(range(3,12)),errors=[{"label":n,**v}for n,v in zip(LABELS,errs)],beforeReject=st(2),afterReject=st(2),
                    unchanged=cap("outline",2,[0]),moved=info(4,6,MOVED),removedSource=retired,snapshot=cap("outline",3,[0]),occupied=occupied,removedDerived=retired,remaining=info(8,8))
            else:b.update(after=cap("outline",1,[0,1]),error=er("g.edges is not a function","TypeError"),next=2)
            out.extend([a,b])
        return out
    def tap(w,green,marker=True):
        out=["TAP version 13",*[PREFIX+json.dumps(v,separators=(",",":")).replace("\\","\\\\")for v in w]]
        for i,name in enumerate(TESTS,1):
            out.extend(["# Subtest: "+name,("ok"if green or i%2 else"not ok")+f" {i} - "+name])
            if not green and i%2==0:
                out+=["  error: |-","    R41_GEOMETRIES_EDGES_REQUIRED: advertised method is absent"if marker else"    unrelated error",
                      "  code: 'ERR_ASSERTION'","  expected: 'function'","  actual: 'undefined'"]
        out+=["1..4","# tests 4","# suites 0",f"# pass {4 if green else 2}",f"# fail {0 if green else 2}","# cancelled 0","# skipped 0","# todo 0"]
        return "\n".join(out)+"\n"
    rejected=[]
    def reject(call,label):
        try:call()
        except Exception:rejected.append(label)
        else:raise AssertionError("accepted invalid "+label)
    g,r=cases(True),cases(False)
    need(runtime(tap(g,True),0)["targetPass"]is True,"synthetic corrected")
    need(runtime(tap(r,False),1)["targetPass"]is False,"synthetic guarded absence")
    def wrapped(log):
        out=[]
        for line in log.splitlines():
            if line.startswith(PREFIX):
                payload=unescape_tap_payload(line[2:])
                out.extend("# "+payload[i:i+65536].replace("\\","\\\\") for i in range(0,len(payload),65536))
            else:out.append(line)
        return "\n".join(out)+"\n"
    for w,rc,green in ((g,0,True),(r,1,False)):
        raw=tap(w,green);split=wrapped(raw)
        need(raw!=split and runtime(split,rc)==runtime(raw,rc),"exact wrapped/unwrapped classifier equality")
    full=wrapped(tap(r,False));parts=full.splitlines()
    begin=next(i for i,l in enumerate(parts)if l.startswith(PREFIX)and len(l.encode())==65538)
    need(parts[begin+1].startswith("# ")and not parts[begin+1].startswith(PREFIX),"synthetic split really exists")
    def change(i,row):
        modified=parts.copy()
        if row is None:modified.pop(i)
        else:modified[i]=row
        return "\n".join(modified)+"\n"
    reject(lambda:runtime(change(begin+1,None),1),"missing full chunk continuation")
    reject(lambda:runtime(change(begin,parts[begin][:-1]),1),"short predecessor cannot concatenate")
    reject(lambda:runtime(change(begin+1,parts[begin+1][2:]),1),"non-comment continuation")
    reject(lambda:runtime(change(begin+1,"# %"+parts[begin+1][3:]),1),"malformed split base64")
    reject(lambda:runtime(change(begin+1,parts[begin+1][:-1]),1),"truncated final continuation")
    orphan=parts.copy();orphan.insert(begin+2,"# AAA=")
    reject(lambda:runtime("\n".join(orphan)+"\n",1),"orphan continuation after complete witness")
    reject(lambda:runtime(change(begin+1,"# Subtest: unexpected"),1),"non-witness TAP metadata cannot concatenate")
    escaped=wrapped(tap(g,True));rows=escaped.splitlines()
    escaped_lines=[i for i,l in enumerate(rows)if l.startswith(PREFIX)and "numeric-string"in l and len(l.encode())==65540]
    need(len(escaped_lines)==2,"synthetic corrected physical +2 bytes in two target chunks")
    for i in escaped_lines:
        need(len(unescape_tap_payload(rows[i][2:]).encode())==65536,"decoded target exact original chunk size")
    i=escaped_lines[0]
    def corrupt_target(row):
        changed=rows.copy();changed[i]=row;return "\n".join(changed)+"\n"
    reject(lambda:runtime(corrupt_target(rows[i].replace("\\\\","\\",1)),0),"odd TAP backslash run")
    reject(lambda:runtime(corrupt_target(rows[i].replace("\\\\","",1)),0),"missing original JSON quote escape")
    reject(lambda:runtime(corrupt_target(rows[i].replace("\\\\","\\\\\\\\",1)),0),"extra escaped backslash")
    reject(lambda:runtime(corrupt_target(rows[i][:-1]),0),"wrong decoded target chunk length")
    reject(lambda:runtime(tap(r,False),0),"wrong process exit")
    reject(lambda:runtime(tap(r,False,False),1),"unrelated target assertion")
    reject(lambda:runtime(tap(r[:-1],False),1),"missing witness")
    reject(lambda:runtime(tap(g,True).replace("# skipped 0","# skipped 1"),0),"skipped test")
    for label,mutate,green in [
      ("tampered full RGBA",lambda w:w[0]["manual"].update(rgba=w[0]["filled"]["rgba"]),False),
      ("vacant outline pick",lambda w:w[0]["manual"]["picks"].__setitem__(0,None),False),
      ("incorrect manual geometry",lambda w:w[0]["infos"][0].update(indices=10),False),
      ("false source world",lambda w:w[1].update(sourceWorld=BOX),False),
      ("wrong absence exception",lambda w:w[1].update(error=er("unrelated","TypeError")),False),
      ("absence changed frame",lambda w:w[1]["after"]["before"].update(frame=3),False),
      ("empty count incorrect",lambda w:w[1]["counts"][3].update(bounds=BOX),True),
      ("invalid consumed ID",lambda w:w[1]["ids"].__setitem__(-1,12),True),
      ("missing invalid row",lambda w:w[1]["errors"].pop(),True),
      ("rejected operation mutation",lambda w:w[1]["afterReject"].update(scene=h("unexpected")),True),
      ("stale source snapshot",lambda w:w[1]["snapshot"].update(rgba=w[0]["filled"]["rgba"]),True),
    ]:
        w=copy.deepcopy(g if green else r);mutate(w);reject(lambda:runtime(tap(w,green),0 if green else 1),label)
    # Synthetic compiler logs: exact expected rows and independent false cases.
    with tempfile.TemporaryDirectory() as tmp:
        e=Path(tmp);proj=Path("/synthetic-r41-consumer");inst=proj/"node_modules/@tria-rs/web"
        (e/"meta.json").write_bytes(jsonbytes({"node":"v24.22.3","compiler":"Version 6.0.2","project":str(proj),"installed":str(inst)}))
        for kind,s in SOURCES.items():(e/filename(kind)).write_text(s)
        def logs(red):
            for mode in MODES:
                for kind in SOURCES:
                    name=mode+"-"+kind;ds=expected_diagnostics(kind,red)
                    (e/("r41-"+name+".tsconfig.json")).write_bytes(jsonbytes(config(mode,kind)))
                    rows=[f"Module name '{k}' was successfully resolved to '{inst/v}'."for k,v in SPEC.items()]
                    rows.extend(f"{f}({a},{b}): error TS{c}: {d}"for f,a,b,c,d in ds)
                    (e/(name+".stdout.log")).write_text("\n".join(rows)+"\n")
                    (e/(name+".stderr.log")).write_bytes(b"");(e/(name+".exit.txt")).write_text("2\n"if ds else"0\n")
        logs(True);need(types(e)["targetPass"]is False,"synthetic type absence")
        logs(False);need(types(e)["targetPass"]is True,"synthetic type support")
        p=e/"nodenext-target.stdout.log";p.write_text(p.read_text().replace(str(inst/"dist/index.d.ts"),"/repo/src/index.ts"))
        reject(lambda:types(e),"source resolver escape")
        logs(True);p=e/"bundler-invalid.stdout.log";p.write_text(p.read_text().replace("TS2345","TS9999",1))
        reject(lambda:types(e),"unrelated negative type error")
        logs(False);(e/"nodenext-target.exit.txt").write_text("2\n");reject(lambda:types(e),"failed positive type case")
        logs(True);p=e/"bundler-target.stdout.log";p.write_text(p.read_text().replace("Geometries","Other",1))
        reject(lambda:types(e),"wrong missing declaration")
    print(json.dumps({"scope":"pure synthetic classifier only, no Tria or TypeScript execution","positiveBranches":6,"rejectedControls":rejected},indent=2))
def main():
    argv=sys.argv[1:]
    if argv==["--self-test"]:self_test();return 0
    mode=argv[0]
    out={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    if mode=="run-types":
        project,tsc,e=map(Path,argv[1:]);receipt=e/"run-summary.json"
        try:out.update(type_run(project,tsc,e))
        except Exception as ex:out["error"]=str(ex)or type(ex).__name__
        if e.is_dir():write(receipt,jsonbytes(out))
        print(json.dumps(out,indent=2))
        return 0 if out["targetPass"] else 1 if out["classificationVerified"] else 2
    try:
        if mode=="runtime":
            log,exit_file,receipt=map(Path,argv[1:]);raw=log.read_bytes()
            out.update(runtime(raw.decode(),int(exit_file.read_text())),logSha256=sha(raw))
        elif mode=="types":
            e,exit_file,receipt=map(Path,argv[1:]);actual=types(e);rc=int(exit_file.read_text())
            need(rc==(0 if actual["targetPass"]else 1),"exact original type runner exit")
            out.update(actual,originalExit=rc)
        else:raise AssertionError("unknown diagnostic mode")
    except Exception as ex:out["error"]=str(ex)or type(ex).__name__
    write(receipt,jsonbytes(out));print(json.dumps(out,indent=2))
    return 0 if out["classificationVerified"]else 1
if __name__=="__main__":sys.exit(main())
