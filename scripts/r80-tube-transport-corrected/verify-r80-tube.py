#!/usr/bin/env python3
"""Fail-closed actual raw tube evidence; independent represented-output checks."""
import argparse, hashlib, json, math, re, struct
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok: raise AssertionError(msg)
def row(b):return {"bytes":len(b),"sha256":H(b)}
def words(text,count):
    items=text.split(",");need(len(items)==count and all(re.fullmatch("[0-9a-f]{8}",v) for v in items),"exact f32 raw words")
    return items
def number(w):
    need(re.fullmatch("[0-9a-f]{8}",w) is not None,"exact represented f32 word")
    x=struct.unpack(">f",bytes.fromhex(w))[0];need(math.isfinite(x),"finite represented output");return x
def vector(w):return [number(v) for v in w]
def fword(x):return struct.pack(">f",x).hex()
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def unit(v):
    n=math.sqrt(dot(v,v));need(math.isfinite(n) and n>0,"finite tangent");return [x/n for x in v]
def near(a,b,tol):return abs(a-b)<=tol
def same(a,b,tol):return all(near(x,y,tol) for x,y in zip(a,b,strict=True))
def cardinal(n,b,j):return [n,b,[-x for x in n],[-x for x in b],n][j]
def parse_markers(raw):
    out=[]
    for l in raw.decode().splitlines():
        if "R80_TUBE_" not in l: continue
        need(l.count("R80_TUBE_")==1,"duplicate/mixed marker")
        prefix,mark=l.split("R80_TUBE_",1)
        need(not prefix or re.fullmatch(r"test r80_\w+ \.\.\. ",prefix) is not None,"unexpected marker prefix")
        out.append("R80_TUBE_"+mark)
    return out
def expect_line(lines,pat):
    need(bool(lines),"missing marker "+pat)
    l=lines.pop(0);m=re.fullmatch(pat,l);need(m is not None,("exact marker",pat,l));return m
def group_case(lines,name,data,tol,mode):
    captured=[];n=len(data["samples"]);segments=n-1;pat=re.escape(name)
    def take(p):
        captured.append(lines[0] if lines else "")
        return expect_line(lines,p)
    take(fr"R80_TUBE_CASE case={pat} samples={n} vertices={n*5} indices={segments*24} point_calls={n} tangent_calls={n+1}")
    m=take(fr"R80_TUBE_INDEX case={pat} data=([0-9,]+)")
    indices=list(map(int,m[1].split(",")))
    expected=[]
    for i in range(segments):
        for j in range(4):
            a=i*5+j;b=a+5;expected += [a,a+1,b,b,a+1,b+1]
    need(indices==expected,"exact authored index sequence "+name)
    geometry=True;phase=True;points=[];max_orth=0.;max_unit=0.;max_phase=0.;max_radial=0.
    for i,s in enumerate(data["samples"]):
        m=take(fr"R80_TUBE_INPUT case={pat} ring={i} p=([0-9a-f,]+) t=([0-9a-f,]+)")
        p=words(m[1],3);t=words(m[2],3)
        need(p==s["p"] and t==s["t"],"independent exact authored represented sample "+name)
        c=vector(p);t=unit(vector(t));normals=[];offsets=[]
        for j in range(5):
            m=take(fr"R80_TUBE_VERTEX case={pat} ring={i} j={j} p=([0-9a-f,]+) n=([0-9a-f,]+) uv=([0-9a-f,]+)")
            p=vector(words(m[1],3));normal=vector(words(m[2],3));uv=words(m[3],2)
            need(uv==[fword(i/segments),fword(j/4)],"exact UV order")
            points.append(p);normals.append(normal);offsets.append([(p[k]-c[k])/.25 for k in range(3)])
        n0,b0=normals[:2]
        geometry &= near(dot(n0,b0),0.,tol) and same(cross(t,n0),b0,tol)
        kind=data["phase"];target=None
        if kind=="planar":target=([-t[2],0.,t[0]],[0.,-1.,0.])
        elif kind=="antipodal":target=([-1.,0.,0.],cross(t,[-1.,0.,0.]))
        elif kind=="spatial" and i==0:target=([-1.,0.,0.],[0.,-1.,0.])
        else:need(kind=="spatial","independent phase category")
        for j,(normal,offset) in enumerate(zip(normals,offsets,strict=True)):
            orth=max(abs(dot(normal,t)),abs(dot(offset,t)))
            unit_error=max(abs(dot(normal,normal)-1),abs(dot(offset,offset)-1))
            radial_error=max(abs(a-b) for a,b in zip(normal,offset,strict=True))
            max_orth=max(max_orth,orth);max_unit=max(max_unit,unit_error);max_radial=max(max_radial,radial_error)
            geometry &= orth<=tol and unit_error<=tol and radial_error<=tol and same(normal,cardinal(n0,b0,j),tol)
            if target:
                d=cardinal(*target,j)
                error=max(max(abs(a-b) for a,b in zip(normal,d,strict=True)),max(abs(a-b) for a,b in zip(offset,d,strict=True)))
                max_phase=max(max_phase,error);phase &= error<=tol
    m=take(fr"R80_TUBE_BOUNDS case={pat} min=([0-9a-f,]+) max=([0-9a-f,]+)")
    need(vector(words(m[1],3))==[min(p[k] for p in points) for k in range(3)] and vector(words(m[2],3))==[max(p[k] for p in points) for k in range(3)],"tight represented bounds")
    m=take(fr"R80_TUBE_RESULT case={pat} geometry=(true|false) phase=(true|false)")
    need([m[1]=="true",m[2]=="true"]==[geometry,phase],"independent geometry/phase classification "+name)
    want=[data["oldGeometry"],data["oldPhase"]] if mode=="old" else [True,True]
    need([geometry,phase]==want,("actual intended old/new classification",mode,name,geometry,phase,want))
    if mode=="old" and not phase:
        # The longitudinal defect is separated from the phase-only obtuse bug.
        if name in {"axis90","mirror90"}:need(max_orth>=.99,"nonvacuous axial longitudinal witness")
        elif name.startswith("near90"):need(max_orth>=.0002,"nonvacuous represented near-right-angle residual")
        else:need(geometry and max_phase>=1.99,"nonvacuous near-antipodal phase-only reversal")
    return {"markers":len(captured),"rawMarkerSHA256":H(("\n".join(captured)+"\n").encode()),"vertices":n*5,"indices":len(indices),"geometry":geometry,"phase":phase,"maxTangentResidual":max_orth,"maxSquaredUnitError":max_unit,"maxRadialNormalError":max_radial,"maxPhaseComponentError":max_phase}
def result(log,test_names,passed,failed,filtered=None,starts=True):
    text=log.decode()
    summaries=re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$",text)
    need(len(summaries)==1,("exact one actual test summary",test_names))
    status,p,f,ig,me,fi=summaries[0];need((status,int(p),int(f),int(ig),int(me))==("FAILED" if failed else "ok",passed,failed,0,0),"actual selected named suite counts")
    if filtered is not None:need(int(fi)==filtered,"exact focused selector filtered count")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",text)==[str(passed+failed)],"actual selected running count")
    names=re.findall(r"(?m)^test ([a-zA-Z0-9_:]+) \.\.\. ",text) if starts else []
    need(len(names)==len(set(names))==len(test_names) and set(names)==set(test_names),("actual exact test name roster",names,test_names))
    return {"passed":passed,"failed":failed,"ignored":0,"filtered":int(fi),"names":sorted(names),"actualLog":row(log)}
def phase_log(raw,exit_code,oracle,kind,mode):
    tests=oracle[kind];old_red=mode=="old" and kind=="desired"
    need(exit_code==(101 if old_red else 0),"actual intended native exit")
    r=result(raw,tests,0 if old_red else len(tests),len(tests) if old_red else 0,5 if kind=="desired" else 6)
    lines=parse_markers(raw);all_marks=lines.copy();cases={};denials={}
    while lines:
        if lines[0].startswith("R80_TUBE_CASE "):
            m=re.fullmatch(r"R80_TUBE_CASE case=(\w+) .+",lines[0]);need(m is not None,"case header")
            n=m[1];need(n in tests.values() and n!="denials" and n not in cases,"unique selected case")
            cases[n]=group_case(lines,n,oracle["cases"][n],oracle["tolerance"],mode)
        elif lines[0].startswith("R80_TUBE_DENIAL "):
            m=expect_line(lines,r"R80_TUBE_DENIAL case=(\w+) error=(\w+)");need(m[1] not in denials,"unique typed denial");denials[m[1]]=m[2]
        elif lines[0].startswith("R80_TUBE_DENIAL_RESULT "):
            expect_line(lines,r"R80_TUBE_DENIAL_RESULT invalid_preflight_calls=0 center_point_calls=3 center_tangent_calls=4")
            need(denials==oracle["denials"] and not lines,"typed denials complete and terminal")
        else:raise AssertionError("unknown actual marker "+lines[0])
    need(set(cases)==set(tests.values())-{"denials"},"all selected actual case payloads")
    need(denials==(oracle["denials"] if kind=="prior" else {}),"exact typed denials scope")
    need(len(all_marks)==(125 if kind=="prior" else 132),"complete actual marker inventory")
    text=raw.decode()
    panic=re.findall(r"(?m)^R80 intended sampled tube frame mismatch case=(\w+)\s*$",text)
    failure_names=re.findall(r"(?m)^    (r80_desired_\w+)\s*$",text)
    need(sorted(panic)==sorted(tests.values()) if old_red else not panic,"sole intended failure messages")
    need(sorted(failure_names)==sorted(tests) if old_red else not failure_names,"all and only intended failed tests")
    r.update(exit=exit_code,markers=len(all_marks),markerSHA256=H(("\n".join(all_marks)+"\n").encode()),cases=cases,denials=denials)
    return r
RETAINED={
    "facing":{"every_primitive_faces_outward"},
    "advanced":{"advanced::tests::huge_segment_counts_are_errors_and_not_crashes","advanced::tests::generates_all_advanced_primitives"},
    "facade":{"euler_quat_mat3_roundtrip_stays_within_tolerance","color_srgb_roundtrip_and_filmic_tonemapping_monotonic","advanced_primitives_and_tbn_orthogonality","shader_graph_compiles_presets_and_rejects_type_errors","particle_system_is_bitwise_deterministic","multi_light_pbr_fog_and_scene_query_diff_work_end_to_end","camera_rig_frames_aabb_and_fly_controls_move"},
}
def verify_official(raw,oracle):
    data=json.loads(raw);need(data["classification"]=="actual_official_r188_sampled_curve" and data["revision"]=="188" and set(data["cases"])==set(oracle["official"]),"official r188 actual roster")
    for name,v in data["cases"].items():
        need(len(v["positions"])==len(v["normals"])==45 and len(v["uvs"])==30 and len(v["indices"])==48,"official raw completeness")
        p=vector(v["positions"]);normals=vector(v["normals"]);uv=vector(v["uvs"]);inds=[]
        for i in range(2):
            for j in range(4):
                a=i*5+j;b=a+5;inds += [a,b,a+1,b,b+1,a+1]
        need(v["indices"]==inds,"official authored winding/order")
        orth=0.;rad=0.;unit_error=0.;aligned=1.
        for i,s in enumerate(oracle["cases"][name]["samples"]):
            t=unit(vector(s["t"]));c=vector(s["p"]);n_expected=[-t[2],0.,t[0]]
            for j in range(5):
                k=i*5+j;q=p[k*3:k*3+3];n=normals[k*3:k*3+3];delta=[a-b for a,b in zip(q,c,strict=True)]
                need(uv[k*2:k*2+2]==[i/2,j/4],"official exact UVs")
                orth=max(orth,abs(dot(n,t)),abs(dot(delta,t)/.25));rad=max(rad,abs(math.sqrt(dot(delta,delta))-.25));unit_error=max(unit_error,abs(math.sqrt(dot(n,n))-1))
                if j==3:aligned=min(aligned,dot(n,n_expected))
        tol=oracle["tolerance"];need(orth<=tol and unit_error<=tol and rad<=tol*.25,"official independent geometric invariant")
        need(v["phaseComparable"]==(name!="anti") and (name=="anti" or aligned>=1-tol),"official convention-aligned phase")
        need(all(abs(v[k]-x)<=1e-12 for k,x in [("maxOrth",orth),("maxUnit",unit_error),("maxRadius",rad),("minAlignedAxisDot",aligned)]),"official reported metrics recomputed")
    return {"actual":row(raw),"cases":len(data["cases"]),"revision":data["revision"],"independentCompleteRaw":True,"localOfficialReferenceSHA256":"00daa2cbeb1f5b535326aacb37226304befd35e7eb481ed0788a688652524a09","localOfficialCompleteBytesExact":H(raw)=="00daa2cbeb1f5b535326aacb37226304befd35e7eb481ed0788a688652524a09"}
def joined(root,oracle,mode,old=None):
    profiles={}
    for p in ("debug","release"):
        q=root/p
        r={kind:phase_log((q/(kind+".log")).read_bytes(),int((q/(kind+".exit")).read_text()),oracle,kind,mode) for kind in ("prior","desired")}
        for kind,names in RETAINED.items():
            ex=int((q/(kind+".exit")).read_text());need(ex==0,"retained actual exit "+kind)
            r[kind]=result((q/(kind+".log")).read_bytes(),names,len(names),0);r[kind]["exit"]=ex
        profiles[p]=r
    for kind in ("prior","desired"):
        need(profiles["debug"][kind]["markerSHA256"]==profiles["release"][kind]["markerSHA256"],"exact complete cross-profile raw "+kind)
        if mode=="corrected" and kind=="prior":
            need(old is not None and all(profiles[p][kind]["markerSHA256"]==old["profiles"][p][kind]["markerSHA256"] for p in profiles),"exact admitted legacy bytes retained")
    official=verify_official((root/"official.actual.json").read_bytes(),oracle)
    return {"classification":"actual_old_tube_transport_defect" if mode=="old" else "actual_corrected_tube_transport","mode":mode,"profiles":profiles,"official":official,"allCrossProfileMarkersExact":True,"oldHealthyRawRetained":mode=="corrected"}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--oracle",type=Path,required=True);p.add_argument("--mode",choices=("old","corrected"),required=True);p.add_argument("--old",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    o=json.loads(a.oracle.read_bytes());old=json.loads(a.old.read_bytes()) if a.old else None
    r=joined(a.root,o,a.mode,old);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print("PASS actual raw tube guard:",a.mode,len(r["profiles"]),r["official"]["cases"])
