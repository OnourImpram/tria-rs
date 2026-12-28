#!/usr/bin/env python3
"""R84 exact authored wire and actual old/corrected owner classifiers; no runtime invoked."""
import argparse,hashlib,json,re
from pathlib import Path

def need(ok,msg):
    if not ok:raise ValueError(msg)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"duplicate marker key "+k);d[k]=v
    return d
def load(s):return json.loads(s,object_pairs_hook=unique)
def lines(seq):return ("\n".join(seq)+"\n").encode()
VERT=["v 0 0 0","v 2 0 0","v 0 1 0","v 3 3 0"]
UV=["vt 0 0.75","vt 1 0.5","vt 0.5 0","vt 0.25 1"]
NORM=["vn 0 0 1"]*4
FACE=["f 1/1/1 2/2/2 3/3/3","f 3/3/3 2/2/2 1/1/1"]
WIRE={
    "triangles":lines(["# Tria.rs",*VERT,*UV,*NORM,*FACE]),
    "lines":lines(["# Tria.rs",*VERT,*UV,"l 1/1 2/2","l 2/2 1/1","l 2/2 3/3","l 2/2 3/3"]),
    "points":lines(["# Tria.rs",*VERT,"p 3","p 1","p 3"]),
    "edited":lines(["# Tria.rs",VERT[0],"v 3 0 0",*VERT[2:],*UV,*NORM,*FACE])
}
GOLD={k:pair(b)for k,b in WIRE.items()}
GOLD.update(capped=dict(bytes=8388608,sha256="1278a40975056daa9a55e63cef91ef6b94a23c64d914ebb25977c08fa72b092e"),over=dict(bytes=8388609,sha256="13c8c85984a0226645d9ef465f7bf2012aa85c0753cec67b62293fbb10111f5c"))
def cap_oracle():
    prefix=b"# Tria.rs\n"+b"v 0 0 0\n"*250000
    good=prefix+b"p 250000\n"*388598+b"p 10000\n"*361402
    over=prefix+b"p 250000\n"*388599+b"p 10000\n"*361401
    need(pair(good)==GOLD["capped"]and pair(over)==GOLD["over"],"independent complete exact byte-cap oracle")
    return {k:v for k,v in GOLD.items()}
HEALTHY=("r84_obj_export_native_legacy_order_and_rgb","r84_obj_export_native_legacy_static_scene_and_range")
DESIRED=("r84_obj_export_native_owned_all_topologies_and_edit","r84_obj_export_native_loss_caps_and_stale_denials","r84_obj_export_native_exact_whole_file_and_count_caps")
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("existing PLY STL and local geometry controls","owned exact local indexed OBJ for all topologies","exact complete 8 MiB and source count boundaries","invalid caps and lossy stream denials remain atomic")
CASES=("healthy","owned","caps","denials")
def fields(text,tag):
    rows=[]
    for l in text.splitlines():
        if l.startswith(tag+" "):
            parts=[x.split("=",1)for x in l.removeprefix(tag+" ").split()]
            need(all(len(x)==2 for x in parts),"exact marker syntax")
            rows.append(unique(parts))
    return rows
def native_missing(stdout,stderr,rc):
    need(rc==101 and not stdout.strip(),"actual sole intended compile-time API red")
    errors=re.findall(r"(?m)^error\[(E\d{4})\]: (.+)$",stderr)
    need(len(errors)==2 and {c for c,_ in errors}=={"E0432","E0599"},"two exact missing native symbols")
    d=dict(errors)
    need(d["E0432"]=="unresolved import `tria::geometry::to_obj_bounded`","exact missing facade native writer")
    need(re.match(r"no method named `export_geometry_obj` found for reference `&TriaEngine` in the current scope$",d["E0599"])is not None,"exact missing raw bridge")
    loc=re.findall(r"(?m)^\s*--> (?:[^\n]*[/\\])?r84_obj_export_tests\.rs:(\d+):(\d+)$",stderr)
    need(sorted(loc)==[("5","43"),("7","7")],"precise native missing symbol spans")
    need(not any(x.startswith("error:") and "could not compile `tria-wasm`" not in x for x in stderr.splitlines()),"no unrelated unnumbered compiler error")
    return dict(phase="old-missing",diagnostics=2,spans=loc)
def native(stdout,stderr,rc,phase):
    need(rc==0 and not re.search(r"(?m)^error",stderr),"actual completed scoped native run")
    names=re.findall(r"(?m)^test geometry::r84_obj_export_(?:controls|tests)::(r84_obj_export_native_[a-z_]+) \.\.\. ok$",stdout)
    expect=set(HEALTHY+(DESIRED if phase=="corrected"else ()))
    need(len(names)==len(expect) and set(names)==expect,"exact actual named tests")
    need(re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",stdout)==[str(len(expect))],"exact native passed counts")
    rows=fields(stdout,"R84_OBJ_NATIVE");d={r["case"]:r for r in rows}
    need(len(rows)==len(d)==len(expect),"one exact native witness per test")
    h={"case":"healthy-wire","triangle":WIRE["triangles"].hex(),"line":WIRE["lines"].hex(),"point":WIRE["points"].hex(),"rgb":"true","legacy_alpha_omitted":"true","empty_legacy":"true"}
    need(d["healthy-wire"]==h,"all old literal OBJ wires")
    h=d["healthy-scene"];need(h["edited"]==WIRE["edited"].hex() and all(re.fullmatch(r"[0-9a-f]{16}",h[k])for k in ("rgba","glb")) and int(h["depth"])>0 and all(h[k]=="true"for k in ("ply_stl","range","clone")) and set(h)=={"case","edited","rgba","depth","glb","ply_stl","range","clone"},"old static scene control")
    if phase=="corrected":
        need(d["owned"]=={"case":"owned","topology":"3","rgb_opaque":"3","triangle":WIRE["triangles"].hex(),"line":WIRE["lines"].hex(),"point":WIRE["points"].hex(),"edited":WIRE["edited"].hex(),"local":"true","owned":"true","immutable":"true","range":"true"},"complete desired native bytes/topology/ownership")
        need(d["denials"]==dict(case="denials",losses="14",caps="3",stale="2",native_and_raw="true",immutable="true",no_id_consumed="true"),"all exact native typed denials")
        need(d["records"]==dict(case="records",vertices="250000",indices="750000",bytes="8388608",over_bytes="8388609",vertex_over="250001",index_over="750001",six_digit="388598",five_digit="361402",fnv="8b373b04454972f9",all_records_exact="true",immutable="true"),"exact complete cap/count native oracle")
    return dict(phase=phase,passed=len(expect),names=sorted(names),markers=d)
def marker_json(text,tag):
    rows=[]
    for l in text.splitlines():
        if l.startswith("# "):l=l[2:]
        if l.startswith(tag+" "):rows.append(load(l.removeprefix(tag+" ")))
    return rows
def web(stdout,stderr,rc,phase):
    need(not stderr and rc==(1 if phase=="old"else 0),"exact actual Node exit")
    rows=list(re.finditer(r"(?m)^(ok|not ok) (\d+) - ((?:CPU|GPU-capable CPU): R84 .+)$",stdout))
    names=[entry+": R84 "+title for entry in ENTRIES for title in TITLES]
    need([(int(m[2]),m[3])for m in rows]==list(enumerate(names,1)),"exact eight TAP case names")
    need([m[1]for m in rows]==((["ok"]+["not ok"]*3)*2 if phase=="old"else ["ok"]*8),"exact scoped TAP classifications")
    need(re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["8"],"exact TAP plan")
    for k,v in (("tests",8),("suites",0),("pass",2 if phase=="old"else 8),("fail",6 if phase=="old"else 0),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(v)],"exact TAP count "+k)
    mark=marker_json(stdout,"R84_OBJ_WEB")
    need(len(mark)==8,"all eight raw actual Web markers")
    common=mark[0]["gold"]
    need(set(common)==set(GOLD)|{"ply","stl","rgba","rgbaBytes","glb","glbBytes"} and all(common[k]==v for k,v in GOLD.items()) and common["rgbaBytes"]==20480 and type(common["glbBytes"])is int and common["glbBytes"]>0 and all(re.fullmatch(r"[0-9a-f]{64}",common[k])for k in ("ply","stl","rgba","glb")),"independent complete gold and prior healthy state")
    for j,(entry,case) in enumerate((e,k)for e in ENTRIES for k in CASES):
        actual=mark[j];base=dict(entry=entry,case=case,gold=common)
        if case=="healthy":want=dict(**base,existingPlyStl=True,threeTopology=True,range=True,cloneIndependent=True)
        elif phase=="old":
            want=dict(entry=entry,case=case+"-absent",gold=common,types=["undefined","undefined"],errorClass="TypeError",unchanged=True)
            block=stdout[rows[j].end():rows[j+1].start()if j+1<len(rows)else len(stdout)]
            expected_error="R84_OBJ_EXPORT_REQUIRED "+case
            need(len(re.findall(r"(?m)^[ \t]+error: ['\"]?"+re.escape(expected_error)+r"['\"]?[ \t]*$",block))==1,"exact intentional missing API assertion "+case)
            for tag,value in (("failureType","testCodeFailure"),("code","ERR_ASSERTION"),("name","AssertionError")):
                need(len(re.findall(r"(?m)^[ \t]+"+tag+r": ['\"]?"+value+r"['\"]?[ \t]*$",block))==1,"exact intended Node diagnostic "+tag+"/"+case)
        elif case=="owned":want=dict(**base,allTopology=3,opaqueRgb=3,exactLocal=True,rawExact=True,independent=True,rangeExact=True,retiredCopy=True,noRender=True,wire={k:v.hex()for k,v in WIRE.items()})
        elif case=="caps":want=dict(**base,vertices=250000,indices=750000,sixDigit=388598,fiveDigit=361402,exactCap=8388608,oneOver=8388609,vertexOver=250001,indexOver=750001,unchanged=True)
        else:want=dict(**base,invalidJs=13,coercions=0,disposalRawCalls=0,lossy=9,staleOrUnknown=2,rawDenials=3,unchanged=True,noIdConsumed=True)
        need(actual==want,"complete literal actual marker "+entry+"/"+case)
    return dict(phase=phase,cases=8,healthy=2,intentionalMissing=6 if phase=="old"else 0,markers=mark)
def types(stdout,stderr,rc,phase):
    need(not stderr,"empty exact TypeScript stderr")
    if phase=="corrected":
        need(rc==0 and not stdout.strip(),"actual strict corrected source/installed type success")
        return dict(phase=phase,strict=True)
    need(rc==2,"actual strict old missing additive TS method")
    ls=[l for l in stdout.splitlines()if l.strip()];need(len(ls)==2,"two exact missing TS diagnostics")
    expected=[("4","39"),("5","40")];codes=[]
    for line,loc in zip(ls,expected):
        m=re.search(r"r84-obj-export\.types\.ts\((\d+),(\d+)\): error TS(2339|2551): Property 'exportObj' does not exist on type 'Geometries'\.(?: Did you mean '(exportPly|exportStl)'\?)?$",line)
        need(m is not None and m.groups()[:2]==loc and (m[3]=="2339" and m[4]is None or m[3]=="2551" and m[4]in ("exportPly","exportStl")),"exact TS missing property and primary span; only actual existing exporter suggestion allowed")
        codes.append(m[3])
    return dict(phase=phase,diagnostics=2,spans=expected,codes=codes)
def official(stdout,stderr,rc):
    need(rc==0 and not stderr,"genuine official r188 positive actual")
    a=marker_json(stdout,"R84_OBJ_OFFICIAL");need(len(a)==1,"one official result")
    pos=[0,0,0,2,0,0,0,1,0,3,3,0]
    data=[
        ("triangles",lines(["o triangles",*VERT,*UV,*NORM,*FACE]),dict(positions=pos,uv=[0,.75,1,.5,.5,0,.25,1],normal=[0,0,1]*4,faces=[["1/1/1","2/2/2","3/3/3"],["3/3/3","2/2/2","1/1/1"]])),
        ("lines",lines(["o lines",*VERT,"l 1 2","l 2 1","l 2 3","l 2 3"]),dict(positions=pos,pairs=[[1,2],[2,1],[2,3],[2,3]])),
        ("identity-points",lines(["o identity-points",*VERT,"p 1 2 3 4 "]),dict(positions=pos,identityPoints=[1,2,3,4]))
    ]
    want=dict(revision=188,scope="identity mesh positions normals fileUV face refs, indexed line position refs only, identity point refs only",results=[dict(name=k,**pair(b),hex=b.hex(),semantic=sem)for k,b,sem in data])
    need(a[0]==want,"all genuine official raw bytes and bounded semantic positives")
    return a[0]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=["native","native-missing","web","types","official","oracle"]);p.add_argument("phase",choices=["old","corrected"])
    p.add_argument("stdout",nargs="?");p.add_argument("stderr",nargs="?");p.add_argument("exit",nargs="?")
    a=p.parse_args()
    if a.kind=="oracle":x=cap_oracle()
    else:
        s=Path(a.stdout).read_text();t=Path(a.stderr).read_text();rc=int(Path(a.exit).read_text())
        x=native_missing(s,t,rc)if a.kind=="native-missing"else official(s,t,rc)if a.kind=="official"else globals()[a.kind](s,t,rc,a.phase)
    print(json.dumps(x,sort_keys=True))
if __name__=="__main__":main()
