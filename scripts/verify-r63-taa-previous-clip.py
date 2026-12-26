#!/usr/bin/env python3
"""Independently classify complete actual native R63 TAA previous clip witness."""
import argparse,hashlib,json,math,pathlib,re,sys
W=128
BYTES=W*W*4
CASES=("cold","disabled","far-prior","far-warm","far-prior-repeat","far-warm-repeat",
       "near-prior","near-warm","near-prior-repeat","near-warm-repeat",
       "valid-prior","valid-warm","valid-prior-repeat","valid-warm-repeat",
       "zero-prior","zero-warm","reset-prior","reset-warm","static-prior","static-warm","static-prior-repeat","static-warm-repeat","constant-prior","constant-warm")
GRAY=("far-prior","far-prior-repeat","near-prior","near-prior-repeat","valid-prior-repeat","zero-prior","reset-prior","constant-prior","constant-warm")
COLD=("disabled","zero-warm","reset-warm","static-prior","static-prior-repeat")
MODES=(("WebGpuFull",1),("WebGpuFull",4),("WebGl2Downlevel",1))
ROW=re.compile(r"^R63_TAA_ROW mode=(\d+) width=(\d+) case=([\w-]+) enabled=(true|false) blend=([\d.]+) graph=(true|false) clear=(red|gray) prev_depth=([-\d.]+) now_depth=([-\d.]+) w=([\d.]+) bytes=(\d+) instances=1 triangles=(\d+) draws=1 shadows=0 fence=true$")
ADAPTER=re.compile(r"^R63_TAA_ADAPTER mode=(\d+) tier=(\w+) samples=(\d+) hdr=Rgba16Float (AdapterInfo \{.*\})$")
TARGET=re.compile(r"^R63_TAA_TARGET mode=(\d+) width=(\d+) kind=(far|near) old=(true|false) exact_cold=(true|false) exact_valid=(true|false) differing_cold=(\d+) differing_valid=(\d+) valid_differing_cold=(\d+)$")
CONTROL=re.compile(r"^R63_TAA_CONTROL mode=(\d+) width=(\d+) rows=24 mask=true repeats=true gray=true valid_positive=(true|false) downlevel=(true|false)$")
GEOM=re.compile(r"^R63_TAA_GEOMETRY widths=1,2 pixels=32768 current=([-\d.]+) far=([-\d.]+) near=([-\d.]+) same_xy=true$")
STATIC=re.compile(r"^R63_TAA_STATIC mode=(\d+) width=(\d+) black=(\d+) white=(\d+) differing_cold=(\d+) repeat_exact=true constant_exact=true$")
DONE=re.compile(r"^R63_TAA_DONE rows=144 red=(\d+) full_actual=true$")
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def depth(near,far):return far/(far-near)-far*near/((far-near)*4.0)
DEPTH={"current":depth(.1,10.),"far":depth(.1,2.),"near":depth(5.,10.)}
def tag(m,w,n):return f"mode{m}-width{w}-{n}.rgba"
def expected(w):
    line=b''.join(bytes([v,v,v,255]) for x in range(W) for v in [255*((x//w)%2)])
    return line*W
def diff(a,b):return sum(a[i:i+4]!=b[i:i+4] for i in range(0,BYTES,4))
def phase(n):
    if n.startswith("far-") or n.startswith("zero-") or n.startswith("reset-"):return "far"
    if n.startswith("near-"):return "near"
    return "current"
def current_phase(n):
    return phase(n) if "-prior" in n and not n.startswith(("valid-","static-")) else "current"
def read_raw(p):
    paths=list(p.iterdir())
    need(all(n.is_file() and not n.is_symlink() and n.suffix==".rgba" for n in paths),"exact regular raw path types")
    actual={n.name:n.read_bytes() for n in paths}
    needed={tag(m,w,n) for m in range(3) for w in (1,2) for n in CASES}
    need(set(actual)==needed and len(actual)==144,"exact all144 complete named buffers")
    need(all(len(b)==BYTES and all(x==255 for x in b[3::4]) for b in actual.values()),"all128x128 opaque RGBA")
    return actual
def geometry(log,actual,scope):
    # libtest may prepend the running test name to the first marker. Strip
    # exactly that known prefix on the geometry line only.
    name="actual_taa_rejects_static_points_outside_previous_depth_clip" if actual else "taa_previous_clip_depth_and_projected_stripe_oracle"
    lines=log.splitlines();found=[]
    for line in lines:
        prefix="test "+name+" ... "
        if line.startswith(prefix+"R63_TAA_GEOMETRY "):line=line[len(prefix):]
        if line.startswith("R63_TAA_GEOMETRY"):
            k=GEOM.fullmatch(line);need(k,"exact geometry marker "+scope);found.append(k)
    need(len(found)==1,"exact one analytic geometry marker "+scope)
    for actual_float,expected_float in zip(map(float,found[0].groups()),(DEPTH["current"],DEPTH["far"],DEPTH["near"])):
        need(math.isfinite(actual_float) and abs(actual_float-expected_float)<=1e-7,"independent analytic homogeneous depth "+scope)
    need(0.0<DEPTH["current"]<1.0 and DEPTH["far"]>1.0 and DEPTH["near"]<0.0,"actual targeted valid current and impossible previous homogeneous Z")
def unique_matches(log,regex,marker,key):
    rows={}
    for line in log.splitlines():
        if line.startswith(marker):
            m=regex.fullmatch(line);need(m,"malformed actual marker "+line)
            k=key(m);need(k not in rows,"duplicate actual marker "+str(k));rows[k]=m
    return rows
def check_actual(log,raw,want,rc,pure,pure_rc):
    geometry(pure,False,"pure")
    need(pure_rc==0 and re.search(r"test result: ok\. 1 passed; 0 failed;.*1 ignored|test result: ok\. 1 passed; 0 failed;.*1 filtered out",pure),"actual selected pure analytic oracle")
    geometry(log,True,"native")
    adapters=unique_matches(log,ADAPTER,"R63_TAA_ADAPTER",lambda m:int(m[1]))
    need(set(adapters)=={0,1,2},"exact native actual adapter modes")
    for mode,(tier,samples) in enumerate(MODES):
        a=adapters[mode];need(a[2]==tier and int(a[3])==samples and "llvmpipe" in a[4] and "device_type: Cpu" in a[4] and "backend: Vulkan" in a[4],"actual native genuine expected adapter/tier/samples")
    rows=unique_matches(log,ROW,"R63_TAA_ROW",lambda m:(int(m[1]),int(m[2]),m[3]))
    need(set(rows)=={(m,w,n) for m in range(3) for w in (1,2) for n in CASES},"all144 exact actual row records")
    for (m,w,n),v in rows.items():
        enabled=n!="disabled";blend=0 if n=="zero-warm" else .85;active=m<2 and enabled
        need((v[4]=='true')==enabled and float(v[5])==blend and (v[6]=='true')==active and (v[7]=='red')==(n in ('valid-prior','valid-prior-repeat','constant-prior','constant-warm')) and float(v[10])==4.0 and int(v[11])==BYTES and int(v[12])==2*W//w,"actual exact graph/option/stats/native fence/geometry row "+str((m,w,n)))
        need(abs(float(v[8])-DEPTH[phase(n)])<1e-6 and abs(float(v[9])-DEPTH[current_phase(n)])<1e-6,"actual prior/current depth clip projection "+n)
    controls=unique_matches(log,CONTROL,"R63_TAA_CONTROL",lambda m:(int(m[1]),int(m[2])))
    static=unique_matches(log,STATIC,"R63_TAA_STATIC",lambda m:(int(m[1]),int(m[2])))
    need(set(static)=={(m,w) for m in range(3) for w in (1,2)},"exact six actual static history control rows")
    targets=unique_matches(log,TARGET,"R63_TAA_TARGET",lambda m:(int(m[1]),int(m[2]),m[3]))
    need(set(controls)=={(m,w) for m in range(3) for w in (1,2)} and set(targets)=={(m,w,k) for m in (0,1) for w in (1,2) for k in ("far","near")},"exact six scope controls and8 target records")
    reports=[];red=0
    for mode in range(3):
        for width in (1,2):
            get=lambda n:raw[tag(mode,width,n)]
            cold=get("cold")
            need(cold==expected(width),"actual complete current independent pixel mask")
            need(all(get(n)==cold for n in COLD),"exact disabled/zero/reset/static repeat full controls")
            gray=get("valid-prior");sample=gray[:4]
            need(sample[0]==sample[1]==sample[2] and 186<=sample[0]<=189 and sample[3]==255 and gray==sample*(W*W),"actual valid gray panel fully covers its logged contrasting red clear (no presumed exact encoding)")
            need(all(get(n)==gray for n in GRAY),"all prior clipped/valid/reset complete gray history identical")
            need(all(get(k+"-warm")==get(k+"-warm-repeat") for k in ("far","near","valid")),"all complete warm/cold repeated pairs")
            c=controls[(mode,width)]
            static_warm=get("static-warm")
            need(static_warm==get("static-warm-repeat"),"same-run full reseeded static stripe repeat")
            if mode==2 or width==2:
                black,white=0,255
                need(static_warm==cold,"no-clipping static stripe exact cold")
            else:
                black,white=static_warm[8],static_warm[4]
                # Independent f64 ideal gamma1.25 variance bound and blend,
                # exact adjacent quantized secondary control classes only.
                def clip_code(c,mean):
                    sigma=math.sqrt(mean-mean*mean)
                    h=max(mean-1.25*sigma,min(mean+1.25*sigma,c))
                    v=.15*c+.85*h
                    return 255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055)
                b=clip_code(0.,2/3);w=clip_code(1.,1/3)
                need(black in {math.floor(b),math.ceil(b)} and white in {math.floor(w),math.ceil(w)},"actual stationary stripe classes independently predicted adjacent code brackets")
                line=b''.join(bytes([v,v,v,255]) for x in range(W) for v in [0 if x==0 else 255 if x==W-1 else black if x%2==0 else white])
                need(static_warm==line*W,"exact stationary clipped interior uniform classes and border endpoints")
            sn=static[(mode,width)]
            need((int(sn[3]),int(sn[4]),int(sn[5]))==(black,white,diff(static_warm,cold)),"actual static class row independently rederived")
            valid=get("valid-warm")
            out={"mode":mode,"width":width,"maskPixels":W*W,"priorGray":list(sample),"validDifferingCold":diff(valid,cold),"staticClasses":[black,white],"staticDifferingCold":diff(static_warm,cold),"targets":[]}
            if mode==2:
                need((c[3],c[4])==("false","true") and all(get(n)==cold for n in ("far-warm","near-warm","valid-warm")),"actual genuine forced-tier1 TAA graph bypass full exact")
            else:
                need((c[3],c[4])==("true","false"),"actual valid native positive marker")
                deltas=[]
                for y in range(4,W-4):
                    for x in range(4,W-4):
                        i=(y*W+x)*4;p=valid[i:i+4];v=cold[i]
                        need(p[0]==p[1]==p[2] and p[3]==255,"valid prior color grayscale")
                        d=p[0] if v==0 else 255-p[0]
                        need(d>=16,"nonvacuous actual valid history on every independent stripe interior")
                        deltas.append(d)
                need(len(deltas)==14400 and diff(valid,cold)>0,"actual complete positive valid history sensitivity")
                out["validMinInteriorAttenuation"]=min(deltas)
                for kind in ("far","near"):
                    warm=get(kind+"-warm");old=warm==valid and warm!=cold;corrected=warm==cold
                    need(old!=corrected,"inconclusive native prior depth target "+str((mode,width,kind)))
                    t=targets[(mode,width,kind)]
                    factor=(t[4]=='true',t[5]=='true',t[6]=='true',int(t[7]),int(t[8]),int(t[9]))
                    actual=(old,corrected,warm==valid,diff(warm,cold),diff(warm,valid),diff(valid,cold))
                    need(factor==actual,"actual native target log independently rederived exact")
                    red+=int(old);out["targets"].append({"kind":kind,"old":old,"completeColdExact":corrected,"completeValidExact":warm==valid,"differingCold":actual[3],"differingValid":actual[4]})
            reports.append(out)
    done=[DONE.fullmatch(x) for x in log.splitlines() if x.startswith("R63_TAA_DONE")]
    need(len(done)==1 and done[0] and int(done[0][1])==red,"exact actual native terminal marker")
    if want=="red":
        need(rc==101 and red==8 and "R63 TAA previous homogeneous depth clip gap" in log and re.search(r"test result: FAILED\. 0 passed; 1 failed;.*1 filtered out",log),"exact actual guarded old red, no setup/partial failure")
    else:
        need(rc==0 and red==0 and re.search(r"test result: ok\. 1 passed; 0 failed;.*1 filtered out",log),"exact actual corrected green")
    return {"verified":True,"classification":want,"actualExit":rc,"pureExit":pure_rc,"redTargets":red,"rawFiles":144,"actualAdapters":[adapters[m][4] for m in range(3)],"analytic":DEPTH,"scopes":reports,"raw":{n:{"bytes":len(b),"sha256":H(b)} for n,b in raw.items()},"scope":"Actual native software Vulkan static same-world previous camera depth clip; complete current/valid-history/repeat/disabled/zero/reset controls; no moving-object, general TAA, browser, physical GPU or timing claim."}
def main():
    p=argparse.ArgumentParser()
    for arg in ("raw","log","exit-file","pure-log","pure-exit","out"):
        p.add_argument("--"+arg,type=pathlib.Path,required=True)
    p.add_argument("--expect",choices=("red","green"),required=True);a=p.parse_args()
    try:r=check_actual(a.log.read_text(),read_raw(a.raw),a.expect,int(a.exit_file.read_text()),a.pure_log.read_text(),int(a.pure_exit.read_text()))
    except Exception as e:r={"verified":False,"classification":"inconclusive","error":str(e)}
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k!="raw"},sort_keys=True))
    raise SystemExit(0 if r.get("verified") else 1)
if __name__=="__main__":main()
