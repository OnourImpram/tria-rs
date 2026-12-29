#!/usr/bin/env python3
"""Independent R89 actual native full RGBA/baked scalar oracle, not a renderer."""
import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path

SIZE=64
BYTES=SIZE*SIZE*4
BLACK=bytes((0,0,0,255))
GREEN=bytes((0,255,0,255))
SENTINEL=bytes((17,83,149,211))
CASES=("white-neutral","red-zero","green-split","packed-four","complementary",
       "retained-source-uv0","repeat-shift","negative-u","group-physical",
       "occluder","zero-amount","decoy-ba","no-light","half-authored-fractional")
HEALTHY={"white-neutral","zero-amount","no-light"}
EXPECTED={"white-neutral":0,"red-zero":1024,"green-split":512,
          "packed-four":768,"complementary":768,"retained-source-uv0":768,
          "repeat-shift":768,"negative-u":768,"group-physical":1152,
          "occluder":256,"zero-amount":0,"decoy-ba":768,"no-light":0,
          "half-authored-fractional":768}
# Independent literal screen-cell classification: C=authored coat value,
# N=zero amount, F=positive coat at the existing .045 roughness floor.
SWATCH={
 "white-neutral":"CCCC","red-zero":"NNNN","green-split":"FCFC",
 "packed-four":"NFNC","complementary":"FNCN","retained-source-uv0":"NCNF",
 "repeat-shift":"FNCN","negative-u":"FNCN","occluder":"GFGC",
 "zero-amount":"NNNN","decoy-ba":"NFNC","no-light":"BBBB",
}
RECTS=((16,16,32,32),(32,16,48,32),(16,32,32,48),(32,32,48,48))
GROUP=((8,16,20,48),(22,16,34,48),(36,16,48,48),(50,16,62,48))
DENIALS=[
 ("ordinal","InvalidDraw","18446744073709551615"),("duplicate","DuplicateDraw","0"),
 ("hidden","InvalidDraw","0"),("empty-draw","InvalidDraw","0"),
 ("missing-chart","MissingSecondaryUv","0"),("srgb","UnsupportedSource","0"),
 ("linear","UnsupportedSource","0"),("stored-mips","UnsupportedSource","0"),
 ("compressed","UnsupportedSource","0"),("nan-transform","InvalidTransform","0"),
 ("huge-transform","InvalidTransform","0"),("authored-custom","UnsupportedProfile","none"),
 ("blend","UnsupportedSurface","0"),("mask","UnsupportedSurface","0"),
 ("selected","UnsupportedSurface","0"),("caster","UnsupportedSurface","0"),
 ("posed","UnsupportedSurface","0"),("competing-lobe","UnsupportedSurface","0"),
 ("ibl","UnsupportedProfile","none"),("bloom","UnsupportedProfile","none"),
 ("request-budget","ResourceBudget","none"),("unique-budget","ResourceBudget","none"),
 ("wrong-format","InvalidTarget","none"),("missing-render-usage","InvalidTarget","none"),
 ("invalid-frame","Frame","none"),("hidden-unbound-selected","UnsupportedSurface","0"),
 ("perspective-camera","UnsupportedProfile","none"),("consumed-backend","Backend","none"),
]
H=lambda b:hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":H(b)}
def need(v,m):
    if not v:raise AssertionError(m)
def strict(b):
    def unique(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key "+k)
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def px(b,x,y):
    i=(y*SIZE+x)*4
    return b[i:i+4]
def uniform(b,rect):
    l,t,r,h=rect
    p=px(b,l,t)
    need(all(px(b,x,y)==p for y in range(t,h)for x in range(l,r)),f"nonuniform chart {rect}")
    return p
def gray(c):
    return len(c)==4 and c[0]==c[1]==c[2] and c[3]==255 and c[0]>0
def image(rects,colors):
    need(len(rects)==len(colors),"literal rect palette")
    out=bytearray(BLACK*(SIZE*SIZE))
    for (l,t,r,h),c in zip(rects,colors,strict=True):
        need(len(c)==4,"exact RGBA")
        for y in range(t,h):
            start=(y*SIZE+l)*4
            out[start:start+(r-l)*4]=c*(r-l)
    return bytes(out)
def gap(a,b):
    need(len(a)==len(b)==BYTES,"complete frames")
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,BYTES,4))
def chart_pair(name,a,b,palette):
    C,N,F=palette["C"],palette["N"],palette["F"]
    if name=="group-physical":
        # Standard A,B,C share an authored scalar/mesh. D is ordinary Physical,
        # independently scalar-baked, not treated as a Standard analytic color.
        od=uniform(a,GROUP[3]);nd=uniform(b,GROUP[3])
        need(gray(od)and gray(nd)and od!=nd,"genuine Physical roughness witness")
        want_a=image(GROUP,[C,C,C,od])
        want_b=image(GROUP,[N,C,F,nd])
    elif name=="half-authored-fractional":
        scalar=uniform(a,RECTS[0])
        q=[uniform(b,r)for r in RECTS]
        need(gray(scalar)and all(gray(v)for v in q),"fractional scalar swatches")
        # Source/independent represented inputs (0,255),(64,128),(192,192),
        # (255,255), authored .5 amount. Wide strict order, not ideal sRGB
        # integer codes or a pixel tolerance; full raw baked witness direct.
        need(q[0]==N and q[3]==scalar and N[0]<q[1][0]<scalar[0]<q[2][0],
             "both fractional factors and retained authored half amount")
        want_a=image(RECTS,[scalar]*4);want_b=image(RECTS,q)
    else:
        base=BLACK if name=="no-light" else N if name=="zero-amount" else C
        old_colors=[base]*4
        if name=="occluder":old_colors=[GREEN,base,GREEN,base]
        want_a=image(RECTS,old_colors)
        want_b=image(RECTS,[{"C":C,"N":N,"F":F,"B":BLACK,"G":GREEN}[v] for v in SWATCH[name]])
    need(a==want_a and b==want_b,"independent full screen chart/layout "+name)
    result=gap(a,b)
    need(result==EXPECTED[name] and (result==0)==(name in HEALTHY),"literal old gap "+name)
    return result
def palette_from(frames):
    C=uniform(frames["white-neutral"]["baked"],RECTS[0])
    N=uniform(frames["red-zero"]["baked"],RECTS[0])
    F=uniform(frames["green-split"]["baked"],RECTS[0])
    need(all(gray(v)for v in (C,N,F)) and F[0]<N[0]<C[0],"independent ordinary scalar palette, strict visible separation")
    return {"C":C,"N":N,"F":F}
def official(path):
    b=path.read_bytes()
    need(pair(b)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"},"exact official r188 tar")
    pins={
        "package/src/renderers/shaders/ShaderChunk/lights_physical_fragment.glsl.js":(4875,"31229a1837d68e03900cd93b3934e5da9b7332e8c5cfe8f8f6cb85449856ff9d"),
        "package/src/nodes/accessors/MaterialNode.js":(22865,"a10027abe67bf163a2a7e12552dc7c7d859f5f90b2ea0bdd81e946bedbb3bd8e"),
        "package/src/materials/MeshPhysicalMaterial.js":(18323,"bcc28371f30daac8529f37c2e7208cde6ce8014782f55e11da69d89cbc98c885"),
        "package/src/renderers/webgl/WebGLMaterials.js":(14600,"149021273d1557a9dd672add990647609ec3fab5d302e752629f3f309a06daae"),
    }
    out={}
    with tarfile.open(path,mode="r:gz")as t:
        p=strict(t.extractfile("package/package.json").read())
        need((p["name"],p["version"])==("three","0.188.0"),"official package")
        for n,(size,sha)in pins.items():
            m=t.getmember(n);need(m.isfile(),"regular official module")
            raw=t.extractfile(m).read();need(pair(raw)=={"bytes":size,"sha256":sha},"exact official module "+n)
            out[n]=pair(raw)
            s=raw.decode()
            if n.endswith("lights_physical_fragment.glsl.js"):
                need("material.clearcoat *= texture2D( clearcoatMap, vClearcoatMapUv ).x;"in s and
                     "material.clearcoatRoughness *= texture2D( clearcoatRoughnessMap, vClearcoatRoughnessMapUv ).y;"in s and
                     "material.clearcoatRoughness = max( material.clearcoatRoughness, 0.045 );"in s,"literal official GLSL channel factors")
            if n.endswith("MaterialNode.js"):
                need("node = clearcoatNode.mul( this.getTexture( scope ).r );"in s and
                     "node = clearcoatRoughnessNode.mul( this.getTexture( scope ).g );"in s,"literal official TSL channel factors")
    return {"tar":pair(b),"modules":out,"scope":"Official r188 channel-factor source only; no r188 rendered/BRDF parity, independent two-map transform, timing or hardware claim."}
def compiler(a,desired):
    expected=0 if desired else 101
    need(a.compile_exit.read_bytes()==f"{expected}\n".encode(),"actual API compiler exit")
    raw=a.compile_log.read_bytes()
    msgs=[];finished=[]
    for line in raw.decode().splitlines():
        if not line.startswith("{"):continue
        x=strict(line)
        if x.get("reason")=="build-finished":finished.append(x["success"])
        if x.get("reason")=="compiler-message" and x["message"]["level"]=="error":
            m=x["message"];code=m.get("code")
            spans=[s for s in m["spans"]if s["is_primary"]]
            msgs.append((code["code"]if code else None,m["message"],spans))
    need(finished==[desired],"actual Cargo build-finished")
    if desired:
        need(not msgs,"corrected API compiles without errors")
    else:
        need(sorted(m[0]for m in msgs)==["E0432","E0599"],"sole intended absent type/method diagnostics")
        for code,msg,spans in msgs:
            need(spans and all(s["file_name"].endswith("tests/r89_gpu_clearcoat_factors_api.rs") and
                 s["line_start"]==(4 if code=="E0432"else 13) for s in spans),"exact expected missing API source spans")
            if code=="E0432":
                need("GpuClearcoatFactorsError"in msg and "GpuDrawClearcoatFactors"in msg,"exact absent named public types")
            else:need("render_with_clearcoat_factors"in msg,"exact absent native method")
    return {"exit":expected,"log":pair(raw),"errors":[{"code":code,"message":msg,"primary":spans}for code,msg,spans in msgs]}
def verify(a):
    desired=a.phase=="corrected"
    raw_dir=a.raw.resolve();need(raw_dir.is_dir(),"actual complete raw root")
    maps={};markers=[]
    def read(mode,name,role):
        key=f"{mode}/{name}-{role}.rgba";p=raw_dir/key
        need(p.is_file()and not p.is_symlink()and p.resolve()==p and key not in maps,"unique regular actual raw "+key)
        b=p.read_bytes();need(len(b)==BYTES,"whole RGBA "+key)
        maps[key]=pair(b);return b
    rlog=a.runtime_log.read_bytes();need(a.runtime_exit.read_bytes()==b"0\n","actual runtime success")
    lines=rlog.decode().splitlines()
    expected_test="r89_gpu_clearcoat_factors_"+("desired" if desired else "legacy")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",rlog.decode())==["1"]and
         re.findall(r"(?m)^test (.+) \.\.\. ok$",rlog.decode())==[expected_test]and
         "test result: ok. 1 passed; 0 failed; 0 ignored;"in rlog.decode(),"actual named native test only")
    ads=[l for l in lines if l.startswith("R89_ADAPTER ")]
    adapter='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
    want_ads=[f"R89_ADAPTER mode={m} samples={s} info={adapter}"for m,s in (("full1",1),("full4",4),("tier1",1))]
    need(ads==want_ads,"exact actual pinned same software Vulkan adapters")
    summary={}
    def empty(mode,expected=None):
        x=read(mode,"empty","ordinary");y=read(mode,"empty","ordinary-repeat")
        need(x==y and (expected is None or x==expected),"literal empty ordinary "+mode)
        if expected is None:
            v=uniform(x,RECTS[0]);need(gray(v)and x==image(RECTS,[v]*4),"healthy Tier1 ordinary, no Full equality claim")
        if desired:
            need(read(mode,"empty","mapped-empty")==read(mode,"empty","mapped-empty-repeat")==x,"typed actual empty delegates ordinary "+mode)
        markers.append(f"R89_EMPTY mode={mode} ordinary_exact=true actual_empty={str(desired).lower()}")
    def denial(mode,name,error,ordinal):
        if name=="consumed-backend":markers.append(f"R89_BACKEND mode={mode} real_callback=true consumed_once=true")
        a0=read(mode,name,"deny-before");b0=read(mode,name,"deny-after")
        need(a0==b0==SENTINEL*(SIZE*SIZE),"actual unchanged target sentinel "+mode+"/"+name)
        markers.append(f"R89_DENIAL mode={mode} name={name} expected={error} ordinal={ordinal} observed={error if desired else 'not-called'} unchanged=true")
    for m in ("full1","full4"):
        markers.append(want_ads[0 if m=="full1"else 1])
        frames={}
        for n in CASES:
            x=read(m,n,"ordinary");y=read(m,n,"baked");z=read(m,n,"ordinary-repeat")
            need(x==z,"actual old/ordinary repeat "+m+"/"+n)
            frames[n]={"ordinary":x,"baked":y}
            if desired:
                p=read(m,n,"mapped");q=read(m,n,"mapped-repeat")
                need(p==q==y,"actual mapped and repeat equal independent whole scalar reference "+m+"/"+n)
                if n=="group-physical":
                    need(read(m,n,"mapped-reversed")==y,"reversed request actual exact")
                    markers.append(f"R89_GROUP mode={m} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=1 repeated_uploads=0 reversed_exact=true")
            markers.append(f"R89_CHART mode={m} name={n} gap={EXPECTED[n]} intended={str(n not in HEALTHY).lower()} actual_mapped={str(desired).lower()}")
        palette=palette_from(frames)
        gaps={n:chart_pair(n,frames[n]["ordinary"],frames[n]["baked"],palette)for n in CASES}
        need(frames["packed-four"]==frames["decoy-ba"],"R/G unchanged independent B/A/source-view decoys")
        empty(m,frames["white-neutral"]["ordinary"])
        for n,k,o in DENIALS:denial(m,n,k,o)
        if desired:
            need(read(m,"recovery","mapped")==frames["packed-four"]["baked"],"actual post-backend cache-clear recovery")
            markers.append(f"R89_RECOVERY mode={m} actual_mapped=true baked_exact=true")
        summary[m]={"palette":{k:list(v)for k,v in palette.items()},"completePerChartGap":gaps,
                    "bakedFractionalSwatches":[list(uniform(frames["half-authored-fractional"]["baked"],r))for r in RECTS]}
    markers.append(want_ads[2]);empty("tier1");denial("tier1","tier1","UnsupportedTier","none")
    markers.append(f"R89_TERMINAL desired={str(desired).lower()} charts=28 intended=22 healthy=6 denials=57")
    need([l for l in lines if l.startswith("R89_")]==markers,"complete ordered actual native chronology")
    need(set(maps)=={p.relative_to(raw_dir).as_posix()for p in raw_dir.rglob("*")if p.is_file()},"exact no missing/extra raw roles")
    need(len(maps)==(270 if desired else 204)and sum(v["bytes"]for v in maps.values())==(270 if desired else 204)*BYTES,"exact complete raw inventory")
    comp=compiler(a,desired);source=official(a.official_tar)
    prior=None
    if desired:
        need(a.prior is not None,"genuine old receipt required")
        p=a.prior.read_bytes();v=strict(p);old=v["raw"]
        need(v["schema"]=="tria-r89-clearcoat-factors-actual-v1"and v["phase"]=="old"and
             v["adapter"]==adapter and v["official"]==source and v["compile"]["exit"]==101 and
             v["runtime"]["exit"]==0 and v["typedActualDenials"]==0 and v["noCallDenialPairs"]==57 and
             len(old)==204 and all(maps.get(k)==h for k,h in old.items())and len(set(maps)-set(old))==66,
             "exact admitted old-role raw retention and 66 newly actual outputs")
        prior={"receipt":pair(p),"literalOldRaw":204,"newActualRaw":66}
    else:need(a.prior is None,"old cannot import a target result")
    return {"schema":"tria-r89-clearcoat-factors-actual-v1","phase":a.phase,
            "adapter":adapter,"official":source,"compile":comp,"runtime":{"exit":0,"log":pair(rlog)},
            "raw":maps,"completeRawMembers":len(maps),"completeRawBytes":len(maps)*BYTES,
            "intendedOldChartGaps":22,"healthyWholeCharts":6,"typedActualDenials":57 if desired else 0,
            "noCallDenialPairs":0 if desired else 57,"summary":summary,"prior":prior,
            "scope":"Native software Vulkan actual RGBA; independent Tria scalar-baked reference. No fabricated old map or typed result, no physical GPU speed/VRAM, no full r188 BRDF parity."}
def self_test():
    # Pure geometry/role oracle known-answer only. Never an actual proof.
    p={"C":bytes((132,132,132,255)),"N":bytes((119,119,119,255)),"F":bytes((116,116,116,255))}
    for n in CASES:
        if n=="group-physical":
            a=image(GROUP,[p["C"]]*3+[bytes((140,140,140,255))])
            b=image(GROUP,[p["N"],p["C"],p["F"],bytes((112,112,112,255))])
        elif n=="half-authored-fractional":
            q=[p["N"],bytes((122,122,122,255)),bytes((129,129,129,255)),bytes((126,126,126,255))]
            a=image(RECTS,[q[3]]*4);b=image(RECTS,q)
        else:
            v=BLACK if n=="no-light" else p["N"]if n=="zero-amount"else p["C"]
            a=image(RECTS,[GREEN,v,GREEN,v]if n=="occluder"else [v]*4)
            b=image(RECTS,[{"C":p["C"],"N":p["N"],"F":p["F"],"B":BLACK,"G":GREEN}[c]for c in SWATCH[n]])
        need(chart_pair(n,a,b,p)==EXPECTED[n],"pure expected gap")
        broken=bytearray(b);broken[0]=7
        try:chart_pair(n,a,bytes(broken),p)
        except AssertionError:pass
        else:raise AssertionError("pure malformed outer pixel accepted")
    print("R89_PURE_ORACLE_PASS charts=14 negatives=14 actual_runtime=false")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=("old","corrected"))
    for n in ("raw","compile-log","compile-exit","runtime-log","runtime-exit","official-tar","prior"):
        p.add_argument("--"+n,type=Path)
    a=p.parse_args()
    if a.self_test:
        self_test();return
    need(a.phase is not None and all(getattr(a,n)is not None for n in ("raw","compile_log","compile_exit","runtime_log","runtime_exit","official_tar")),"actual proof arguments")
    print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=="__main__":
    main()
