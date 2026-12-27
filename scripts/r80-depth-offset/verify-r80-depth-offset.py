#!/usr/bin/env python3
"""Independent complete R80 authored chart oracle, old/API absence and future corrected actual guard."""
import argparse, functools, hashlib, json, math, re, struct, tarfile
from pathlib import Path

N=64
SIZE=N*N*4
LEGACY_TEST="r80_legacy_ordinary_coplanar_depth_and_geometry"
DESIRED_TEST="r80_desired_polygon_depth_offsets_and_atomic_admission"
API="r80_depth_offset_api"
METHOD="render_with_depth_offsets"
ALT_TEST="raster::r50_cpu_unlit_tests::r50_cpu_unlit_same_path_controls"
CHARTS=("chronology","positive-first","shift-negative","shift-positive","strict-tie",
        "hidden-ordinal","backface","double-sided","reflected-front","reflected-back",
        "near-negative","near-exact-zero","far-edge-negative","far-exact-one",
        "max-negative","max-positive","subulp","perspective","side-clipped","shared-ordinal","budget-256")
CONTROLS=("desired-empty","desired-zero-pos","desired-zero-neg","desired-worker-zero","desired-worker-high")
DENIALS=tuple("invalid-"+n for n in (
    "index","duplicate","duplicate-zero","budget","nan","pos-inf","neg-inf","above-cap","below-cap",
    "valid-first","hidden-offset","zero-unsupported","selected","caster","custom","lit","blend","mask",
    "transmission","texture","point","line","morph","skin","outline","overlay","particles","splats",
    "bloom","ssao","taa","ssr","dof","exposure","tone-map","camera",
))
LEGACY_CASES=tuple("legacy-"+n for n in CHARTS)
DESIRED_CASES=tuple("desired-"+n for n in CHARTS)+CONTROLS+DENIALS
DELTAS=dict(zip(CHARTS,((384,384),(576,0),(0,576),(0,576),(0,0),(576,576),(0,0),
    (576,576),(576,576),(0,0),(576,576),(0,576),(0,0),(576,576),(0,576),(0,576),
    (0,0),(0,256),(0,384),(384,384),(576,576)),strict=True))
OFFICIAL={
 "package/src/materials/Material.js":"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d",
 "package/src/renderers/webgl/WebGLState.js":"0a696c732599fe30b1f87642edb8b77a5da96792434b5ac40d1c640a36b2dd23",
 "package/src/renderers/webgpu/utils/WebGPUPipelineUtils.js":"a64c1483f368ca722d78ccbc18a8573f187ef6a7eece08c95bbb27347c383454",
}
OFFICIAL_ARCHIVE={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
SENTINEL=(bytes((11,29,47,83))*4096,struct.pack("<I",0x7fc01234)*4096)
F=struct.Struct("<f")
def f32(x):return F.unpack(F.pack(x))[0]
def H(b):return hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def need(p,m):
    if not p:raise AssertionError(m)
def strict(b):
    def unique(pairs):
        d=dict(pairs);need(len(d)==len(pairs),"duplicate JSON key");return d
    return json.loads(b,object_pairs_hook=unique)
C=(0,0,0,0);R=(255,0,0,255);G=(0,255,0,255);B=(0,0,255,255);Y=(255,255,0,255)
BASE=(8,8,56,56);DECAL=(20,20,44,44);BLUE=(20,20,28,44);YELLOW=(36,20,44,44)
def d(rect,col,z,offset=0.,visible=True):return rect,col,z,offset,visible
def authored(chart):
    # Independent integer masks, explicit depth and authored chronology;
    # no loading/interpreting Rust fixture or renderer. Projection of these
    # rectangles is analytic, with original far-plane admission half-open.
    base=d(BASE,R,.5)
    green=lambda z,offset=0.,visible=True:d(DECAL,G,z,offset,visible)
    return {
        "chronology":[base,green(.5,-1/64),d(BLUE,B,15/32),d(YELLOW,Y,63/128)],
        "positive-first":[green(.5,1/64),base],
        "shift-negative":[green(.5,-1/64)],
        "shift-positive":[green(.5,1/64)],
        "strict-tie":[d(BASE,R,31/64),green(.5,-1/64)],
        "hidden-ordinal":[d(DECAL,B,.25,1/64,False),base,green(.5,-1/64)],
        "backface":[base,green(.5,-1/64,False)],
        "double-sided":[base,green(.5,-1/64)],
        "reflected-front":[base,green(.5,-1/64)],
        "reflected-back":[base,green(.5,-1/64,False)],
        "near-negative":[green(0.,-1/64)],
        "near-exact-zero":[green(1/64,-1/64)],
        "far-edge-negative":[green(1.,-1/64)],
        "far-exact-one":[green(63/64,1/64)],
        "max-negative":[green(.5,-1/16)],
        "max-positive":[green(.5,1/16)],
        "subulp":[base,green(.5,-2**-149)],
        "perspective":[d((16,28,48,36),G,lambda x,y:.5+.4*(x+.5-16)/32,-1/64)],
        "side-clipped":[d((-8,20,16,44),G,.5,-1/64)],
        "shared-ordinal":[base,d((8,20,24,44),G,.5),d((40,20,56,44),G,.5,-1/64)],
        "budget-256":[base,green(.5,-1/64)]+[d(DECAL,B,.25,1/64,False)]*255,
    }[chart]
def target_chart(name):
    if name in CONTROLS:return "chronology",name.startswith("desired-worker-")
    lane,chart=name.split("-",1);need(lane in ("legacy","desired") and chart in CHARTS,"literal chart name")
    return chart,lane=="desired"
@functools.lru_cache(maxsize=None)
def expected(name):
    if name in DENIALS:return SENTINEL
    chart,shift=target_chart(name);colors=[C]*4096;depth=[1.]*4096
    for (l,t,r,b),col,z,offset,vis in authored(chart):
        if not vis:continue
        for y in range(max(t,0),min(b,N)):
            for x in range(max(l,0),min(r,N)):
                i=y*N+x
                raw=f32(z(x,y) if callable(z) else z)
                if not 0<=raw<1:continue
                value=f32(raw+offset) if shift else raw
                if 0<=value<depth[i]:
                    colors[i]=col;depth[i]=value
    return bytes(c for col in colors for c in col),b"".join(F.pack(v) for v in depth)
def delta(a,b):return sum(a[i:i+4]!=b[i:i+4] for i in range(0,SIZE,4))
def img(bank,n,w):return bank[f"{n}-w{w}.rgba"],bank[f"{n}-w{w}.depth"]
def depth_exact(name,got,want):
    if name not in ("legacy-perspective","desired-perspective"):
        need(got==want,"complete exact depth "+name);return
    for i,(a,b) in enumerate(zip(F.iter_unpack(got),F.iter_unpack(want),strict=True)):
        if b[0]==1.:need(got[i*4:i*4+4]==want[i*4:i*4+4],"exact perspective clear")
        else:need(math.isfinite(a[0]) and abs(a[0]-b[0])<=2e-7,"independent varying-W analytic depth")
def shifted_perspective(old):
    return b"".join(F.pack(1. if x[0]==1. else f32(x[0]-1/64)) for x in F.iter_unpack(old))
def marks(lane):
    names=LEGACY_CASES if lane=="legacy" else DESIRED_CASES
    out=[]
    for w in (1,4):
        for n in names:
            out.append(f"R80_DEPTH_OFFSET_{lane.upper()} case={n} workers={w} attachments=exact")
            if n in DENIALS:out.append(f"R80_DEPTH_OFFSET_DENIAL case={n} workers={w} typed=exact atomic=exact")
    out.append("R80_DEPTH_OFFSET_LEGACY_TERMINAL images=42 raw_buffers=84" if lane=="legacy" else
               "R80_DEPTH_OFFSET_DESIRED_TERMINAL images=124 raw_buffers=248 denials=72")
    need(len(out)==(43 if lane=="legacy" else 197),"exact marker chronology")
    return out
def selected_test(log,rc,test,filtered=False):
    need(rc==0 and log.count(f"test {test} ... ")==1 and len(re.findall(r"(?m)^running 1 test\s*$",log))==1 and not re.search(r"panicked at|error\[E",log),"actual selected native "+test)
    f=r"\d+" if filtered else "0"
    need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "+f+r" filtered out; finished in [0-9.]+s$",log))==1,"exact selected terminal "+test)
def runtime(bank,log,rc,lane,legacy=None):
    names=LEGACY_CASES if lane=="legacy" else DESIRED_CASES;test=LEGACY_TEST if lane=="legacy" else DESIRED_TEST
    files={f"{n}-w{w}.{ext}" for n in names for w in (1,4) for ext in ("rgba","depth")}
    need(set(bank)==files and all(len(b)==SIZE for b in bank.values()),"complete exact raw "+lane)
    selected_test(log,rc,test)
    marker=[]
    for l in log.splitlines():
        if "R80_DEPTH_OFFSET_" not in l:continue
        m=re.fullmatch(r"(?:test "+test+r" \.\.\. )?(R80_DEPTH_OFFSET_.+)",l);need(m is not None,"exact marker grammar");marker.append(m[1])
    need(marker==marks(lane),"complete actual marker chronology")
    diffs={}
    for n in names:
        want=expected(n)
        for w in (1,4):
            got=img(bank,n,w);need(got[0]==want[0],"complete independent RGBA "+n);depth_exact(n,got[1],want[1])
            if lane=="desired" and n not in DENIALS:
                chart,active=target_chart(n);past=img(legacy,"legacy-"+chart,w)
                if n=="desired-perspective":
                    need(got[1]==shifted_perspective(past[1]),"every actual represented W-depth word offset exactly")
                count=(delta(got[0],past[0]),delta(got[1],past[1]))
                need(count==(DELTAS[chart] if active else (0,0)),"exact actual old/new RGBA/depth delta "+n)
                diffs[f"{n}-w{w}"]=list(count)
        need(img(bank,n,1)==img(bank,n,4),"all complete worker bytes "+n)
    if lane=="desired":
        need([sum(v[k] for v in diffs.values()) for k in (0,1)]==[11136,17024],"exact per-profile RGBA/depth changed pixels")
    return {"test":test,"rc":rc,"markers":len(marker),"marker_sha256":H("\n".join(marker).encode()),"raw_count":len(bank),"raw_bytes":len(bank)*SIZE,"old_current_pixel_deltas":diffs,"raw":{n:row(v) for n,v in sorted(bank.items())}}
def alternate(log,rc):
    selected_test(log,rc,ALT_TEST,filtered=True)
    markers=[]
    for l in log.splitlines():
        if "R50_CPU_UNLIT_" not in l:continue
        m=re.fullmatch(r"(?:test "+re.escape(ALT_TEST)+r" \.\.\. )?(R50_CPU_UNLIT_.+)",l)
        need(m is not None,"exact alternate marker grammar");markers.append(m[1])
    cases=("fill","plain","clipped","posed_reflected","depth_tie_mask_blend","generic_fallbacks","many_glyphs","mixed_lit","shadow_selection")
    need(len(markers)==37,"complete retained ordinary generic/specialized controls")
    j=0; hashes={}
    for c in cases:
        for w in (1,4):
            m=re.fullmatch(rf"R50_CPU_UNLIT_CONTROL case={c} workers={w} size=129x73 eligible=(\d+) draws=(\d+) tris=(\d+) coverage=(\d+) rgba=([0-9a-f]{{16}}) depth=([0-9a-f]{{16}}) exact=true prototype=true",markers[j])
            need(m is not None and int(m[2])>0 and int(m[3])>0 and int(m[4])>8,"actual alternate rendered nonblank case "+c)
            need(markers[j+1]==f"R50_CPU_UNLIT_PUBLIC case={c} workers={w} size=129x73 exact=true","actual ordinary default versus generic route")
            tup=m.groups()
            if w==1:hashes[c]=tup
            else:need(hashes[c]==tup,"ordinary route worker digests exact")
            j+=2
    m=re.fullmatch(r"R50_CPU_UNLIT_EFFECTS selection_diff=(\d+) shadow_diff=(\d+) depth_exact=true",markers[j])
    need(m is not None and all(int(x)>0 for x in m.groups()),"retained real shadow/selection controls")
    return {"test":ALT_TEST,"rc":rc,"markers":len(markers),"marker_sha256":H("\n".join(markers).encode()),"cases":{c:list(v) for c,v in hashes.items()},"effect_marker":markers[j]}
def compile_check(raw,stderr,rc,mode):
    need(rc==(101 if mode=="old" else 0),"exact API compile exit")
    j=[strict(l) for l in raw.splitlines()]
    need(j and j[-1]=={"reason":"build-finished","success":mode=="corrected"},"Cargo terminal")
    errors=[x for x in j if x.get("reason")=="compiler-message" and x["message"]["level"]=="error"]
    def scope(x):
        t=x["target"];path=t["src_path"].replace("\\","/")
        return t["name"]==API and t["kind"]==["test"] and path.endswith("/crates/tria-render/tests/"+API+".rs") and x["package_id"]=="path+file://"+path.rsplit("/tests/",1)[0]+"#1.0.0"
    result=[]
    if mode=="old":
        coded=[x for x in errors if x["message"]["code"] is not None];other=[x for x in errors if x["message"]["code"] is None]
        need(len(coded)==1 and coded[0]["message"]["code"]["code"]=="E0599" and scope(coded[0]) and (not other or len(other)==1 and other[0]["message"]["message"]=="aborting due to 1 previous error"),"sole scoped absent additive API")
        m=coded[0]["message"];primary=[p for p in m["spans"] if p["is_primary"]]
        need(len(primary)==1 and primary[0]["file_name"].replace("\\","/").endswith("/tests/"+API+".rs") and primary[0]["line_start"]==primary[0]["line_end"]==6,"frozen API sentinel line")
        need(f"no method named `{METHOD}`" in m["message"] and "SoftwareFramebuffer" in m["message"],"exact absent method and receiver")
        need(re.search(r'could not compile (`tria-render`|"tria-render") \(test (`'+API+r'`|"'+API+r'")\)',stderr.decode()) and not re.search(r"(?m)^error(?!: could not compile)",stderr.decode()),"no unrelated compile or setup errors")
        result=[{"code":"E0599","method":METHOD,"line":6,"message":m["message"]}]
    else:
        targets=[x for x in j if x.get("reason")=="compiler-artifact" and x.get("target",{}).get("name")==API and scope(x)]
        need(not errors and not re.search(rb"(?m)^error",stderr) and len(targets)==1 and targets[0]["profile"]["test"] is True,"actual corrected selected Cargo target")
    return {"rc":rc,"diagnostics":result,"jsonl":row(raw),"stderr":row(stderr)}
def read_run(p,lane,old=None):
    q=p/lane;fs=list((q/"raw").iterdir());need(all(x.is_file() and not x.is_symlink() for x in fs),"regular raw files")
    bank={x.name:x.read_bytes() for x in fs}
    return bank,runtime(bank,(q/"run.log").read_text(),int((q/"run.exit").read_text()),lane,old)
def audit(p,mode,prior):
    profiles={};banks={}
    for prof in ("debug","release"):
        q=p/prof
        old,legacy=read_run(q,"legacy");api=compile_check((q/"api.jsonl").read_bytes(),(q/"api.stderr").read_bytes(),int((q/"api.exit").read_text()),mode)
        alt=alternate((q/"alternate.log").read_text(),int((q/"alternate.exit").read_text()))
        profiles[prof]={"legacy":legacy,"api":api,"alternate":alt};banks[prof]={"legacy":old}
        if mode=="corrected":
            new,desired=read_run(q,"desired",old);banks[prof]["desired"]=new;profiles[prof]["desired"]=desired
    need(banks["debug"]==banks["release"],"whole actual worker and profile buffers")
    # Existing alternate test requires exact generic/specialized/default and worker parity within each profile.
    # Retain cross-profile observation separately; compare each actual old/new profile literally.
    res={"classification":"actual_old_ordinary_depth_and_missing_offset_api" if mode=="old" else "actual_corrected_polygon_depth_offsets_and_atomic_admission",
         "mode":mode,"profiles":profiles,"legacy_raw":168,"legacy_bytes":168*SIZE,"whole_profiles_exact":True,"alternate_profiles_digest_exact":profiles["debug"]["alternate"]==profiles["release"]["alternate"]}
    if mode=="corrected":
        need(prior is not None,"exact separately admitted actual old receipt")
        b=prior.read_bytes();hist=strict(b)
        need(hist["classification"]=="actual_old_ordinary_depth_and_missing_offset_api" and hist["legacy_raw"]==168 and hist["whole_profiles_exact"],"exact historical scope")
        for prof in profiles:
            need(hist["profiles"][prof]["legacy"]==profiles[prof]["legacy"] and hist["profiles"][prof]["alternate"]==profiles[prof]["alternate"] and hist["profiles"][prof]["api"]["rc"]==101,"all independently admitted actual old raw and alternate digests retained")
        res.update(historical_old=row(b),all_old_raw_retained=True,desired_raw=496,desired_bytes=496*SIZE,desired_typed_denial_images=144)
    return res
def official(path):
    need(row(path.read_bytes())==OFFICIAL_ARCHIVE,"literal official pinned npm archive")
    with tarfile.open(path,"r:gz") as z:
        out={}
        for n,h in OFFICIAL.items():
            i=z.getmember(n);need(i.isfile(),"regular official source")
            b=z.extractfile(i).read();need(H(b)==h,"exact official member "+n);out[n]=row(b)
    return {"archive":OFFICIAL_ARCHIVE,"members":out,"scope":"primary polygon-offset capability only; GPU hardware units/slope scale not equivalent to CPU normalized constant offset"}
def selftest():
    def bank(names):return {f"{n}-w{w}.{ext}":val for n in names for w in (1,4) for ext,val in zip(("rgba","depth"),expected(n),strict=True)}
    def log(lane):
        t=LEGACY_TEST if lane=="legacy" else DESIRED_TEST
        return f"running 1 test\ntest {t} ... "+"\n".join(marks(lane))+"\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
    need((len(CHARTS),len(CONTROLS),len(DENIALS),len(LEGACY_CASES),len(DESIRED_CASES))==(21,5,36,21,62),"literal case counts")
    a,b=bank(LEGACY_CASES),bank(DESIRED_CASES)
    for w in (1,4):b[f"desired-perspective-w{w}.depth"]=shifted_perspective(a[f"legacy-perspective-w{w}.depth"])
    ll,dl=log("legacy"),log("desired")
    old=runtime(a,ll,0,"legacy");new=runtime(b,dl,0,"desired",a)
    target={"name":API,"kind":["test"],"src_path":"/tmp/tria/crates/tria-render/tests/"+API+".rs"}
    package="path+file:///tmp/tria/crates/tria-render#1.0.0"
    err={"reason":"compiler-message","target":target,"package_id":package,"message":{"level":"error","code":{"code":"E0599"},"spans":[{"is_primary":True,"file_name":"crates/tria-render/tests/"+API+".rs","line_start":6,"line_end":6}],"message":"no method named `"+METHOD+"` found for mutable reference `&mut SoftwareFramebuffer`"}}
    raw=(json.dumps(err)+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    stderr=f"error: could not compile `tria-render` (test `{API}`) due to 1 previous error\n".encode()
    green=(json.dumps({"reason":"compiler-artifact","target":target,"package_id":package,"profile":{"test":True}})+"\n"+json.dumps({"reason":"build-finished","success":True})+"\n").encode()
    compile_check(raw,stderr,101,"old");compile_check(green,b"",0,"corrected")
    alternate_marks=[]
    for c in ("fill","plain","clipped","posed_reflected","depth_tie_mask_blend","generic_fallbacks","many_glyphs","mixed_lit","shadow_selection"):
        for w in (1,4):
            alternate_marks.extend([f"R50_CPU_UNLIT_CONTROL case={c} workers={w} size=129x73 eligible=1 draws=1 tris=2 coverage=32 rgba=0123456789abcdef depth=abcdef0123456789 exact=true prototype=true",f"R50_CPU_UNLIT_PUBLIC case={c} workers={w} size=129x73 exact=true"])
    alternate_marks.append("R50_CPU_UNLIT_EFFECTS selection_diff=5 shadow_diff=8 depth_exact=true")
    al=f"running 1 test\ntest {ALT_TEST} ... "+"\n".join(alternate_marks)+"\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 200 filtered out; finished in 0.01s\n"
    alternate(al,0)
    rejected=0
    def deny(fn,*args):
        nonlocal rejected
        try:fn(*args)
        except (AssertionError,ValueError,KeyError):rejected+=1
        else:raise AssertionError("malformed synthetic observation admitted")
    for args in ((raw.replace(b"E0599",b"E0308"),stderr,101,"old"),(raw.replace(METHOD.encode(),b"other"),stderr,101,"old"),
        (raw.replace(b'"line_start": 6',b'"line_start": 7'),stderr,101,"old"),(raw,stderr+b"error: setup\n",101,"old"),
        (raw,stderr,0,"old"),(raw.replace(b"#1.0.0",b"#0.0.0"),stderr,101,"old"),(raw,stderr,101,"corrected")):deny(compile_check,*args)
    for lane,bank_,lg,prior in (("legacy",a,ll,None),("desired",b,dl,a)):
        key=next(iter(bank_));m=dict(bank_);m[key]=bytes([m[key][0]^1])+m[key][1:];deny(runtime,m,lg,0,lane,prior)
        m=dict(bank_);del m[key];deny(runtime,m,lg,0,lane,prior)
        deny(runtime,bank_,lg.replace("attachments=exact","attachments=no",1),0,lane,prior)
        deny(runtime,bank_,lg,101,lane,prior)
    for key in ("invalid-hidden-offset-w1.depth","invalid-valid-first-w4.rgba","desired-far-edge-negative-w1.depth","desired-shared-ordinal-w4.rgba"):
        m=dict(b);m[key]=bytes([m[key][0]^1])+m[key][1:];deny(runtime,m,dl,0,"desired",a)
    m=dict(b);key="desired-perspective-w1.depth";v=bytearray(m[key]);i=(28*64+16)*4;bits,=struct.unpack_from("<I",v,i);struct.pack_into("<I",v,i,bits+1);m[key]=bytes(v)
    deny(runtime,m,dl,0,"desired",a)
    deny(alternate,al.replace("coverage=32","coverage=0",1),0)
    deny(alternate,al.replace("exact=true prototype=true","exact=false prototype=true",1),0)
    deny(alternate,al,101)
    need(rejected==23,"exact seven API, 13 raw/marker/exit and three alternate negatives")
    print(f"Pure parser/model only: 21 complete authored charts; markers 43/197 {old['marker_sha256']}/{new['marker_sha256']}; predicted 11136 RGBA and 17024 depth sample changes/profile. Seven API, 13 raw/marker/exit and three alternate-route negatives rejected. No native actual.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--official-tar",type=Path)
    p.add_argument("--mode",choices=("old","corrected"));p.add_argument("--root",type=Path);p.add_argument("--prior",type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
    if a.self_test:selftest()
    if a.official_tar:print(json.dumps(official(a.official_tar),sort_keys=True))
    if a.mode:
        need(a.root is not None and a.out is not None and not a.out.exists(),"fresh actual output")
        r=audit(a.root,a.mode,a.prior);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(r["classification"])
    else:need(a.self_test or a.official_tar is not None,"explicit parser mode")
if __name__=="__main__":main()
