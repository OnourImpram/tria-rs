#!/usr/bin/env python3
"""Frozen R88 test-only exact old/desired scoped tangent guards; no Tria execution."""
import argparse,hashlib,io,json,re,struct,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
MARK="# R88_TANGENT_WEB ";SENTINEL="R88_TANGENT_REGENERATION_REQUIRED"
TITLES=("existing manual tangent stream and complete independent frame","same-ID tangent bridge exact byte cap and owned prior snapshots",
        "indexed represented chart directions, handedness and primitive policy","strict primitive inputs, native atomic denials and disposed owner")
ENTRIES=("CPU","GPU-capable CPU");KINDS=("control","bridge","policy","denials")
NAMES=("r88_tangent_native_existing_controls","r88_tangent_native_same_id_owned_and_budget","r88_tangent_native_existing_math_and_cache","r88_tangent_native_atomic_denials")
P=(-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0);I=(0,1,2,0,2,3);UV=(0,0,1,0,1,1,0,1)
PX=[1,0,0,1];MX=[1,0,0,-1];MY=[0,1,0,-1];PY=[0,1,0,1];FALLBACK=[-1,0,0,1]
f32=lambda x:struct.unpack("<f",struct.pack("<f",x))[0]
def chart_rows():
    return [dict(name=n,xyzw=v)for n,v in (("ordinary",PX*3),("mirror",MX*3),("swap",MY*3),("atlas",MY*3),("quad",PX*4),
        ("mixed",[f32(.6),f32(.8),0,1]+PX*2+PY*2),("degenerate",FALLBACK*3),("unused",PX*3+FALLBACK))]
def words(a):return [struct.unpack("<I",struct.pack("<f",x))[0] if x else 0 for x in a]
def gold():
    # 24 px per world unit, axis-aligned .5x.5 unlit quad, pixel centers strictly inside/outside.
    rgba=bytearray([0,0,0,255]*96*72)
    for cx,c in ((24,[255,0,0,255]),(72,[0,255,0,255]),(48,[0,0,255,255])):
        for y in range(30,42):
            for x in range(cx-6,cx+6):rgba[4*(y*96+x):4*(y*96+x+1)]=bytes(c)
    before=struct.pack("<5I",1,0,4,6,5)+struct.pack("<56f",*P,*([0,0,1]*4),*UV,*([.25,.75]*4),*([1,1,1,1]*4))+struct.pack("<6I",*I)
    after=struct.pack("<5I",1,0,4,6,13)+before[20:-24]+struct.pack("<16f",*(PX*4))+struct.pack("<6I",*I)
    need(len(before)==268 and len(after)==332 and len(rgba)==27648,"literal payload+header and complete RGBA")
    return dict(rgba=M(rgba),before=M(before),after=M(after))
def cases(mode):
    result=[];g=gold()
    for entry in ENTRIES:
        result.append(dict(entry=entry,case="control",gold=g,manualExact=True,independentGlb=True,cloneIndependent=True,sharedUsers=True,fullRgba=True,noRender=True))
        if mode=="red":
            result.extend(dict(entry=entry,case=k+"-absent",gold=g,types=["undefined","undefined"],unchanged=True,errorClass="TypeError")for k in KINDS[1:])
        else:
            result.extend([
                dict(entry=entry,case="bridge",gold=g,payload312=True,growthGuard=True,rawExact=True,ownedOldAndNew=True,sharedUsers=True,cloneIndependent=True,exactRepeat=True,independentGlb=True,fullRgba=True,noRender=True),
                dict(entry=entry,case="policy",gold=g,rows=chart_rows(),overwrite=True,retainedOtherStreams=True,smoothPolicy=True,primitiveDenialRetains=True,primitiveChangedEvicts=True,fullRgba=True),
                dict(entry=entry,case="denials",gold=g,invalidJs=24,invalidJsRawCalls=0,coercions=0,nativeDenials=7,rawCapDenial=True,disposedRawCalls=0,nextIdExact=True,unchanged=True,fullRgba=True)])
    return result
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact TAP8/exit")
    for k,z in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(z)],"exact TAP "+k)
    expected=[("ok"if mode=="green"or i%4==0 else "not ok",str(i+1),entry+": R88 "+t)for i,(entry,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==expected,"all eight exact named actual cases")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-positive,"only six intended missing API sentinel failures old")
    for b in blocks:
        ll=b.splitlines();need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"exact sole sentinel")
    actual=[L(x[len(MARK):])for x in lines if x.startswith(MARK)]
    need(actual==cases(mode),"all complete exact independent raw marker rows")
    controls=[x for x in actual if x["case"]=="control"]
    if mode=="green":need(prior and prior["classification"]==STATUS["red"]and prior["witnesses"]==cases("red") and prior["controls"]==controls,"literal two old actual healthy source/installed controls")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=actual,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"both corrected strict source/installed mode no diagnostics")
    else:
        need(rc==2,"actual old strict compiler exit2")
        pat=re.compile(r"(?:.*[/\\])?r88-tangent-regeneration\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'recomputeTangents' does not exist on type 'Geometries'\.")
        vals=[pat.fullmatch(x)for x in raw.decode().splitlines()];need(len(vals)==2 and all(vals),"sole two precise missing Geometries methods")
        for m,(line,col)in zip(vals,[(4,35),(5,37)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact missing TS token span");ds.append(dict(line=line,column=col,code="TS2339",method="recomputeTangents"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"expected genuine preimpl missing native method")
    lines=[L(x)for x in raw.splitlines()];need(lines[-1]==dict(reason="build-finished",success=False),"real Cargo compile failure")
    errors=[x["message"]for x in lines if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"];coded=[x for x in errors if x.get("code")is not None];extra=[x for x in errors if x.get("code")is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error"),"sole E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need("no method named `recompute_geometry_tangents`"in m["message"]and "TriaEngine"in m["message"]and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/geometry/r88_tangent_regeneration_tests.rs") and sp[0]["line_start"]==sp[0]["line_end"]==6 and sp[0]["column_start"]==7 and sp[0]["column_end"]==34,"exact sole intended native error span")
    need("could not compile `tria-wasm`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"actual no unrelated Cargo failure")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=6,column=7,method="recompute_geometry_tangents",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual selected native success")
    s=raw.decode();names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected native count")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",s,re.M))==1,"actual selected native "+n)
    want=[dict(name=r["name"],words=words(r["xyzw"]))for r in chart_rows()]
    ctrl=[dict(name=n,words=L(w))for n,w in re.findall(r"^R88_TANGENT_NATIVE_CONTROL ([^ ]+) words=(\[[^\n]*\])$",s,re.M)]
    packet=[dict(name=n,words=L(w))for n,w in re.findall(r"^R88_TANGENT_NATIVE_PACKET ([^ ]+) words=(\[[^\n]*\])$",s,re.M)]
    need(ctrl==want,"all eight exact retained native math rows")
    need(packet==(want if mode=="green"else[]),"all eight current actual bridge stored tangent rows, no old desired fake")
    expected=["R88_TANGENT_NATIVE old_math8=true manual_stream=true exact_hidden_uv0=true shared_users=true independent_clone=true full_rgba=true glb_changed=true no_render=true"]
    if mode=="green":expected.extend([
      "R88_TANGENT_NATIVE bridge=true payload344=true growth_checked=true same_handle=true literal_other_streams=true shared_clone=true arc_noop=true independent_glb=true full_rgba=true no_render=true",
      "R88_TANGENT_NATIVE math8=true existing_direction_hand=true overwrite=true exact_repeat=true smooth_policy=true primitive_denial_retains=true primitive_exact_noop_retains=true changed_evicts=true",
      "R88_TANGENT_NATIVE denials=15 full_payload_growth=true hard_vertex_index_caps=true nontriangle_empty=true no_deformation=true stale=true arcs_atomic=true next_id_exact=true full_rgba=true"])
    marks=sorted(re.findall(r"^R88_TANGENT_NATIVE [^\n]+$",s,re.M));need(marks==sorted(expected),"all exact terminal native markers")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=ctrl,packets=packet,markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual genuine r188 positive only")
    j=L(raw);want=dict(scope="r188 BufferGeometry.computeTangents; ordinary indexed nondegenerate all-used unit normals and represented numeric UV charts only",revision="188",rows=chart_rows()[:6])
    need(j==want,"exact genuine r188 six positive rows; fallback not a parity claim")
    return dict(classification="official_positive_reference",rc=0,rawBytes=len(raw),rawSha256=H(raw),reference=j)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact pinned official tar")
    want={"package/package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
          "package/build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
          "package/src/core/BufferGeometry.js":"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d"}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as tar:
        found={}
        for n,h in want.items():
            ms=[m for m in tar.getmembers()if m.name==n];need(len(ms)==1 and ms[0].isfile(),"exact official member "+n)
            b=tar.extractfile(ms[0]).read();need(H(b)==h,"exact genuine official source "+n);found[n]=M(b)
            if n=="package/package.json":need(L(b)["version"]=="0.188.0","official version")
    return dict(version="0.188.0",archive=M(raw),members=found)
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=["native-compile","native-host","node","types","official","tar","pure"],required=True);p.add_argument("--mode",choices=["red","green"],default="red")
    for k in ("stdout","stderr","exit","prior","tar"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.lane=="pure":
        need(len(chart_rows())==8 and len(cases("red"))==len(cases("green"))==8,"literal inventory")
        result=dict(classification="pure_expected_only",gold=gold(),nativeRows=8,nodeExpected=[2,6],correctedExpected=[8,0])
    elif a.lane=="tar":result=verify_tar(a.tar.read_bytes())
    else:
        b,e,c=a.stdout.read_bytes(),a.stderr.read_bytes(),int(a.exit.read_text())
        if a.lane=="native-compile":result=native_compile(b,e,c)
        elif a.lane=="native-host":result=native_host(b,e,c,a.mode)
        elif a.lane=="node":need(not e,"actual Node stderr");result=node(b,c,a.mode,L(a.prior.read_bytes())if a.prior else None)
        elif a.lane=="types":need(not e,"actual TS stderr");result=types(b,c,a.mode)
        else:need(not e,"actual official stderr");result=official(b,c)
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
