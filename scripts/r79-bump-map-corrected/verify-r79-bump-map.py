#!/usr/bin/env python3
"""Independent full-frame R79 scalar height oracle and old/desired actual gate."""
import argparse
import collections
import functools
import hashlib
import json
import math
import re
import struct
import tarfile
from pathlib import Path

N=64
SIZE=N*N*4
LEGACY_TEST="r79_legacy_ordinary_surface_and_baked_normals"
DESIRED_TEST="r79_desired_scalar_bump_maps_and_atomic_admission"
API_TEST="r79_bump_map_api"
METHOD="render_with_bump_maps"
CHARTS=(
    "x-clamp","x-repeat","x-mirror","y-clamp","checker","negative","zero-scale",
    "constant-red","other-channels","repeat-offset","u-flip","complementary",
    "retained-complementary","constant-uv","texture-flag","hidden","back",
    "lit-z","lit-x","perspective","prior-normal","pair-reversed","budget-256",
)
DENIALS=tuple("invalid-"+n for n in (
    "duplicate","index","valid-first","budget","selected","caster","double-sided",
    "unlit","blend","mask","transmission","custom","physical","normal-map","anisotropy",
    "line","point","morph","skin","reflected","scale-nan","scale-range","transform",
    "transform-overflow","missing-secondary","srgb","linear-filter","mip","compressed",
    "camera-combined","tone-map","exposure","bloom","outline","overlay","particles","splats","camera",
))
LEGACY_CASES=tuple("legacy-"+n for n in CHARTS)+("legacy-baked-lit-z","legacy-baked-lit-x","legacy-invalid-camera")
DESIRED_CASES=tuple("desired-"+n for n in CHARTS)+("desired-empty","desired-worker-clamp")+DENIALS
DELTAS=dict(zip(CHARTS,(992,1024,992,992,1023,992,0,0,992,1024,992,992,992,0,992,0,0,992,480,184,0,1984,992),strict=True))
SENTINEL=(bytes((11,29,47,83))*4096,struct.pack("<I",0x7fc01234)*4096)
OFFICIAL={
    "package/src/renderers/shaders/ShaderChunk/bumpmap_pars_fragment.glsl.js":"262903707a8b271adc1882da9f1d60e919726660c082e91bb10c83b5c54bf76c",
    "package/src/renderers/shaders/ShaderChunk/normal_fragment_maps.glsl.js":"7e23407015f8f3dcda7ff6371cb0ab700c586aaeec48273eed5bb0e8c53ec050",
    "package/src/materials/MeshStandardMaterial.js":"4a8bfcf2afdf38c00c013e58bee18d2031b1cb35595a367d33ad0b3691b35b2b",
    "package/src/materials/MeshNormalMaterial.js":"c0fc73aa76687695e2e99e83ae9d15ffa3c52b85d167bac303c8c1b676092bfc",
    "package/src/renderers/shaders/ShaderLib/meshnormal.glsl.js":"3fc3202f96d8031f29444df6d80becc0d1bea99be87be8dafcc5b6b3efd67150",
}
OFFICIAL_ARCHIVE={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}

def H(b):return hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def need(ok,why):
    if not ok:raise AssertionError(why)
def strict(b):
    def unique(pairs):
        d=dict(pairs);need(len(d)==len(pairs),"duplicate JSON key");return d
    return json.loads(b,object_pairs_hook=unique)

def normal_code(n):
    # Existing Tria Normal diagnostic is display encoded, not a second gamma.
    return tuple(math.floor(min(1.,max(0.,v*.5+.5))*255+.5) for v in n)+(255,)
def norm(a):
    l=math.sqrt(sum(v*v for v in a))
    return tuple(v/l for v in a)
def encoded_red(v):
    s=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
    return (math.floor(min(1.,max(0.,s))*255+.5),0,0,255)

def perspective(x,y,new):
    # Independent analytic authored world plane X+2Z=-15/4, screen-local
    # s=(x+.5-16)/32, world W=(15/2)/(5-2s), +/-1 texel RED map.
    # The exact perspective texture coordinate is 3s/(5-2s), not affine.
    s=(x+.5-16)/32; t=(31.5-y)/32; q=s+1/32
    p=lambda u:tuple(v*7.5/(5-2*u) for v in (u-.5,t,-1))
    h=lambda u:min(31,math.floor(32*3*u/(5-2*u)))%2
    delta=h(q)-h(s)
    n=(1/math.sqrt(5),0.,2/math.sqrt(5));r=(-n[2],0.,n[0])
    if new and delta:
        a,b=p(s),p(q)
        tangent=norm(tuple(by-ax for ax,by in zip(a,b,strict=True)))
        det=sum(tx*rx for tx,rx in zip(tangent,r,strict=True))
        need(det<0.,"authored top-down orientation")
        n=norm(tuple(-det*nx+delta*rx for nx,rx in zip(n,r,strict=True)))
    return normal_code(n),.5+.4*s

def pixel(chart,new,x,y):
    # Independent integer center intervals from authored rectangles.
    if chart=="perspective":
        return perspective(x,y,new) if 16<=x<48 and 28<=y<36 else ((0,0,0,0),1.)
    in_panel=16<=y<48 and (chart=="pair-reversed" or 16<=x<48)
    if not in_panel or chart=="back":return (0,0,0,0),1.
    if chart=="prior-normal":return (218,128,218,255),.25
    dx=dy=0
    if new and chart not in ("hidden","zero-scale","constant-red","constant-uv"):
        i=x%32 if chart=="pair-reversed" else x-16
        j=y-16
        # Each projected integer center maps to the center of one authored
        # RED texel. Only terminal wrap changes the x+1/y+1 sample.
        step_x=1-(i%2)*2
        step_y=1-(j%2)*2
        at_x=i<31 or chart in ("x-repeat","repeat-offset")
        at_y=j<31
        if chart=="y-clamp":dy=step_y if at_y else 0
        elif chart=="checker":
            parity=1-((i+j)%2)*2
            dx=parity if at_x else 0
            dy=parity if at_y else 0
        else:
            dx=step_x if at_x else 0
            if chart in ("negative","repeat-offset","u-flip") or (chart=="pair-reversed" and x>=32):dx=-dx
    n=norm((-dx,dy,1.))
    if chart=="lit-z":c=encoded_red(n[2])
    elif chart=="lit-x":c=encoded_red(max(0.,n[0]))
    else:c=normal_code(n)
    return c,.25

@functools.lru_cache(maxsize=None)
def expected(n):
    if n=="legacy-invalid-camera" or n in DENIALS:return SENTINEL
    if n=="desired-empty":chart,new="x-clamp",False
    elif n=="desired-worker-clamp":chart,new="x-clamp",True
    elif n.startswith("legacy-baked-"):chart,new=n[13:],True
    else:
        lane,chart=n.split("-",1);need(lane in ("legacy","desired") and chart in CHARTS,"named chart "+n)
        new=lane=="desired"
    c=bytearray();d=bytearray()
    for y in range(N):
        for x in range(N):
            px,z=pixel(chart,new,x,y);c.extend(px);d.extend(struct.pack("<f",z))
    return bytes(c),bytes(d)

def compare_depth(n,actual,want):
    if n not in ("legacy-perspective","desired-perspective"):
        need(actual==want,"complete exact represented depth "+n)
        return
    need(len(actual)==len(want)==SIZE,"complete perspective depth")
    for i,(a,b) in enumerate(zip(struct.iter_unpack("<f",actual),struct.iter_unpack("<f",want),strict=True)):
        if b[0]==1.:need(actual[i*4:i*4+4]==want[i*4:i*4+4],"exact clear depth "+n)
        else:need(math.isfinite(a[0]) and abs(a[0]-b[0])<=2e-7,"analytic varying-W depth "+n)

def image(bank,n,w):return bank[f"{n}-w{w}.rgba"],bank[f"{n}-w{w}.depth"]
def delta(a,b):return sum(a[i:i+4]!=b[i:i+4] for i in range(0,SIZE,4))

def marks(lane):
    names=LEGACY_CASES if lane=="legacy" else DESIRED_CASES
    out=[]
    for w in (1,4):
        for n in names:
            out.append(f"R79_BUMP_{lane.upper()} case={n} workers={w} attachments=exact")
            if n=="legacy-invalid-camera":out.append(f"R79_BUMP_LEGACY_DENIAL workers={w} typed=InvalidCamera atomic=exact")
            elif n in DENIALS:out.append(f"R79_BUMP_DENIAL case={n} workers={w} typed=exact atomic=exact")
    out.append("R79_BUMP_LEGACY_TERMINAL images=52 raw_buffers=104" if lane=="legacy" else "R79_BUMP_DESIRED_TERMINAL images=126 raw_buffers=252 denials=76")
    need(len(out)==(55 if lane=="legacy" else 203),"literal named marker chronology")
    return out

def runtime(bank,log,rc,lane,legacy=None):
    names=LEGACY_CASES if lane=="legacy" else DESIRED_CASES
    test=LEGACY_TEST if lane=="legacy" else DESIRED_TEST
    files={f"{n}-w{w}.{ext}" for n in names for w in (1,4) for ext in ("rgba","depth")}
    need(set(bank)==files and all(len(v)==SIZE for v in bank.values()),"complete raw inventory "+lane)
    need(rc==0 and log.count(f"test {test} ... ")==1 and len(re.findall(r"(?m)^running 1 test\s*$",log))==1 and not re.search(r"panicked at|error\[E",log),"actual selected test "+lane)
    need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"actual terminal "+lane)
    marker=[]
    for l in log.splitlines():
        if "R79_BUMP_" in l:
            m=re.fullmatch(r"(?:test "+re.escape(test)+r" \.\.\. )?(R79_BUMP_.+)",l)
            need(m is not None,"marker grammar")
            marker.append(m[1])
    need(marker==marks(lane),"actual chronological complete markers")
    counts={}
    for n in names:
        want=expected(n)
        for w in (1,4):
            got=image(bank,n,w)
            need(got[0]==want[0],"complete independent RGBA "+n)
            compare_depth(n,got[1],want[1])
            if lane=="desired" and n.startswith("desired-"):
                need(legacy is not None,"actual retained baseline required")
                chart="x-clamp" if n in ("desired-empty","desired-worker-clamp") else n[8:]
                prior=image(legacy,"legacy-"+chart,w)
                need(got[1]==prior[1],"whole historical depth actual byte exact "+n)
                value=delta(got[0],prior[0]);want_delta=0 if n=="desired-empty" else DELTAS[chart]
                need(value==want_delta,"exact independent old/new pixel delta "+n)
                counts[f"{n}-w{w}"]=value
            if lane=="desired" and n in ("desired-lit-z","desired-lit-x"):
                need(got==image(legacy,"legacy-baked-"+n[8:],w),"full independent old baked normal reference "+n)
        need(image(bank,n,1)==image(bank,n,4),"complete worker parity "+n)
    if lane=="desired":
        need(sum(counts.values())==35246,"exact per-profile changed pixel occurrences")
        for w in (1,4):
            for control in ("x-mirror","other-channels","complementary","retained-complementary","texture-flag","budget-256","worker-clamp"):
                need(image(bank,"desired-"+control,w)==image(bank,"desired-x-clamp",w),"complete exact equivalent chart "+control)
    return {"test":test,"rc":rc,"markers":len(marker),"marker_sha256":H("\n".join(marker).encode()),"raw_count":len(bank),"raw_bytes":sum(map(len,bank.values())),"old_current_pixel_deltas":counts,"raw":{n:row(v) for n,v in sorted(bank.items())}}

def compile_check(raw,stderr,rc,mode):
    need(rc==(101 if mode=="old" else 0),"exact selected API compile exit")
    j=[strict(l) for l in raw.splitlines()]
    need(j and j[-1]=={"reason":"build-finished","success":mode=="corrected"},"Cargo terminal")
    errors=[x["message"] for x in j if x.get("reason")=="compiler-message" and x["message"]["level"]=="error"]
    result=[]
    if mode=="old":
        coded=[m for m in errors if m["code"] is not None];other=[m for m in errors if m["code"] is None]
        need(len(coded)==1 and coded[0]["code"]["code"]=="E0599" and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole intended missing method")
        m=coded[0];primary=[p for p in m["spans"] if p["is_primary"]]
        need(len(primary)==1 and primary[0]["file_name"].replace("\\","/").endswith("/tests/"+API_TEST+".rs") and primary[0]["line_start"]==primary[0]["line_end"]==6,"frozen missing API call site")
        need(f"no method named `{METHOD}`" in m["message"] and "SoftwareFramebuffer" in m["message"],"method and receiver exact")
        need(re.search(r'could not compile (`tria-render`|"tria-render") \(test (`'+API_TEST+r'`|"'+API_TEST+r'")\)',stderr.decode()) and not re.search(r"(?m)^error(?!: could not compile)",stderr.decode()),"no unrelated setup/compile error")
        result=[{"code":"E0599","method":METHOD,"line":6,"message":m["message"]}]
    else:
        targets=[x for x in j if x.get("reason")=="compiler-artifact" and x.get("target",{}).get("name")==API_TEST and x["target"]["kind"]==["test"]]
        need(not errors and not re.search(rb"(?m)^error",stderr) and len(targets)==1,"sole corrected selected API target")
    return {"rc":rc,"diagnostics":result,"jsonl":row(raw),"stderr":row(stderr)}

def read_run(root,lane,legacy=None):
    d=root/lane;fs=list((d/"raw").iterdir())
    need(all(f.is_file() and not f.is_symlink() for f in fs),"regular raw data")
    bank={f.name:f.read_bytes() for f in fs}
    return bank,runtime(bank,(d/"run.log").read_text(),int((d/"run.exit").read_text()),lane,legacy)

def audit(root,mode,prior):
    profiles={};banks={}
    for profile in ("debug","release"):
        d=root/profile
        old,l=read_run(d,"legacy")
        profiles[profile]={"legacy":l,"api":compile_check((d/"api.jsonl").read_bytes(),(d/"api.stderr").read_bytes(),int((d/"api.exit").read_text()),mode)}
        banks[profile]={"legacy":old}
        if mode=="corrected":
            new,res=read_run(d,"desired",old);profiles[profile]["desired"]=res;banks[profile]["desired"]=new
    need(banks["debug"]==banks["release"],"all actual debug/release buffers exact")
    result={"classification":"actual_old_ordinary_surface_baked_controls_and_missing_bump_api" if mode=="old" else "actual_corrected_scalar_height_bump_maps_and_atomic_admission","mode":mode,"profiles":profiles,"legacy_raw":208,"legacy_bytes":208*SIZE,"whole_profiles_exact":True}
    if mode=="corrected":
        need(prior is not None,"immutable historical receipt required")
        b=prior.read_bytes();actual=strict(b)
        need(actual["classification"]=="actual_old_ordinary_surface_baked_controls_and_missing_bump_api" and actual["legacy_raw"]==208 and actual["legacy_bytes"]==208*SIZE and actual["whole_profiles_exact"],"actual historical scope")
        for p in profiles:
            need(actual["profiles"][p]["api"]["rc"]==101 and actual["profiles"][p]["api"]["diagnostics"][0]["method"]==METHOD,"historical sole scoped missing API")
            need(actual["profiles"][p]["legacy"]==profiles[p]["legacy"],"all historical complete raw and markers exact")
        result.update(historical_old=row(b),all_old_raw_retained=True,desired_raw=504,desired_bytes=504*SIZE,desired_typed_denials=152)
    return result

def verify_official(path):
    need(row(path.read_bytes())==OFFICIAL_ARCHIVE,"exact pinned official npm archive")
    with tarfile.open(path,"r:gz") as t:
        out={}
        for n,digest in OFFICIAL.items():
            m=t.getmember(n);need(m.isfile(),"actual official member")
            b=t.extractfile(m).read();need(H(b)==digest,"exact official member "+n);out[n]=row(b)
    return {"archive":OFFICIAL_ARCHIVE,"members":out,"scope":"primary source formula/capability reference only; not a rendered pixel parity claim"}

def selftest():
    def fake_bank(names):return {f"{n}-w{w}.{ext}":v for n in names for w in (1,4) for ext,v in zip(("rgba","depth"),expected(n),strict=True)}
    def fake_log(lane):
        t=LEGACY_TEST if lane=="legacy" else DESIRED_TEST
        return f"running 1 test\ntest {t} ... "+"\n".join(marks(lane))+"\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
    need(len(CHARTS)==23 and len(DENIALS)==38 and len(LEGACY_CASES)==26 and len(DESIRED_CASES)==63,"exact frozen inventories")
    old,new=fake_bank(LEGACY_CASES),fake_bank(DESIRED_CASES);ll,dl=fake_log("legacy"),fake_log("desired")
    a=runtime(old,ll,0,"legacy");b=runtime(new,dl,0,"desired",old)
    pc=collections.Counter(tuple(new["desired-perspective-w1.rgba"][i:i+4]) for i in range(0,SIZE,4));pc.pop((0,0,0,0))
    need(pc=={(185,128,242,255):72,(87,128,248,255):96,(248,128,168,255):88},"independent projective reference literal counts")
    diag={"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":f"no method named `{METHOD}` found for mutable reference `&mut SoftwareFramebuffer`","spans":[{"file_name":"crates/tria-render/tests/"+API_TEST+".rs","line_start":6,"line_end":6,"is_primary":True}]}}
    raw=(json.dumps(diag)+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    stderr=f"error: could not compile `tria-render` (test `{API_TEST}`) due to 1 previous error\n".encode()
    compile_check(raw,stderr,101,"old")
    green=(json.dumps({"reason":"compiler-artifact","target":{"name":API_TEST,"kind":["test"]}})+"\n"+json.dumps({"reason":"build-finished","success":True})+"\n").encode()
    compile_check(green,b"",0,"corrected")
    rejected=0
    def deny(fn,*xs):
        nonlocal rejected
        try:fn(*xs)
        except (AssertionError,ValueError,KeyError):rejected+=1
        else:raise AssertionError("malformed synthetic observation admitted")
    for xs in ((raw.replace(b"E0599",b"E0308"),stderr,101,"old"),(raw.replace(METHOD.encode(),b"unrelated"),stderr,101,"old"),(raw,stderr+b"error: setup\n",101,"old"),(raw,stderr,0,"old"),(raw.replace(b'"line_start": 6',b'"line_start": 7'),stderr,101,"old"),(raw,stderr,101,"corrected")):deny(compile_check,*xs)
    for lane,bank,log,prior in (("legacy",old,ll,None),("desired",new,dl,old)):
        key=next(iter(bank));m=dict(bank);v=m[key];m[key]=bytes([v[0]^1])+v[1:];deny(runtime,m,log,0,lane,prior)
        m=dict(bank);del m[key];deny(runtime,m,log,0,lane,prior)
        deny(runtime,bank,log.replace("attachments=exact","attachments=no",1),0,lane,prior)
        deny(runtime,bank,log,101,lane,prior)
    for key in ("invalid-normal-map-w1.rgba","invalid-valid-first-w4.depth","desired-perspective-w1.depth","desired-lit-x-w1.rgba"):
        m=dict(new);v=m[key];m[key]=bytes([v[0]^1])+v[1:];deny(runtime,m,dl,0,"desired",old)
    # A small represented geometry depth change within the independent
    # perspective tolerance must STILL fail direct old-vs-current parity.
    m=dict(new);key="desired-perspective-w1.depth";v=bytearray(m[key]);i=(28*64+16)*4
    bits,=struct.unpack_from("<I",v,i);struct.pack_into("<I",v,i,bits+1);m[key]=bytes(v)
    deny(runtime,m,dl,0,"desired",old)
    m=dict(old);key="legacy-baked-lit-z-w1.rgba";v=m[key];m[key]=bytes([v[0]^1])+v[1:]
    deny(runtime,new,dl,0,"desired",m)
    need(rejected==20,"exact 6 compile and 14 raw/marker/exit negatives")
    print(f"Parser-only: 23 complete analytic charts, 55/203 marker inventories {a['marker_sha256']}/{b['marker_sha256']}, 35246 predicted changed pixel occurrences/profile, 6 compile and 14 runtime-record negatives. No native actual.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode",choices=("old","corrected"));p.add_argument("--root",type=Path);p.add_argument("--prior",type=Path);p.add_argument("--out",type=Path)
    p.add_argument("--self-test",action="store_true");p.add_argument("--official-tar",type=Path)
    a=p.parse_args()
    if a.official_tar is not None:print(json.dumps(verify_official(a.official_tar),sort_keys=True))
    if a.self_test:selftest()
    if a.mode is not None:
        need(a.root is not None and a.out is not None and not a.out.exists(),"fresh actual output")
        res=audit(a.root,a.mode,a.prior);a.out.write_text(json.dumps(res,sort_keys=True,indent=2)+"\n");print(res["classification"])
    else:need(a.self_test or a.official_tar is not None,"explicit pure or actual mode")
if __name__=="__main__":main()
