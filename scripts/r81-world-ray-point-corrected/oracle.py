#!/usr/bin/env python3
"""Independent exact-fraction world-axis ray payload oracle (not Rust execution)."""
import argparse,json,struct
from fractions import Fraction as F
from pathlib import Path
ROUTES=("brute","borrowed","owned","borrowed-both","owned-both","borrowed-inverse","owned-inverse")
LOCAL_ROUTES=ROUTES[:3]
NEAR=F(65537,65536)
RESOLVED=F(9,8)
CASES=[
 ("identity-positive",1,(1,1,1),(0,0,0)),
 ("identity-negative",-1,(1,1,1),(0,0,0)),
 ("translated",1,(1,1,1),(0,0,16)),
 ("scaled",1,(2,F(1,2),4),(0,0,16)),
 ("reflected",1,(F(1,2),2,-4),(0,0,16)),
 ("anisotropic-negative",-1,(2,F(1,2),2),(3,-4,-8)),
]
ORDINARY=("ordinary-nondyadic",1,(3,2,3),(0,0,0))
PRIOR_TESTS=["r81_prior_misses_and_invalid_transforms","r81_prior_non_dyadic_exact_local_parameter","r81_prior_object_space_nearest_and_all","r81_prior_world_ties_and_resolvable_layers"]
DESIRED_TESTS={"r81_desired_"+n.replace("-","_"):n for n,*_ in CASES}
DENIALS=("miss","empty","lines","points","singular","projective","nonfinite")
def f32(x):return struct.unpack(">f",struct.pack(">f",float(x)))[0]
def word(x):return struct.pack(">f",0.0 if not x else float(x)).hex()
def words(xs):return ",".join(map(word,xs))
def frac(x):return [x.numerator,x.denominator]
def calc(case,depth,near):
    n,sign,sc,tr=case
    x,y,z=map(F,tr);sx,sy,sz=map(F,sc)
    origin=(x,y,z+sz*sign*1024)
    point=(x,y,z+sz*sign*depth)
    t=abs(origin[2]-point[2])
    direction=-1 if sz*sign>0 else 1
    # Independently model represented inverse magnitude and the local narrowed
    # distance in legacy world conversion. Non-dyadic healthy controls have
    # exact local parameter (1023 or 1022.875) despite inverse rounding.
    inv=abs(F(f32(1/sz)))
    old_distance=f32(F(f32(1024-depth))/inv)
    assert word(old_distance)==word(t),("legacy distance should match expected",n,depth)
    old=(x,y,F(f32(F(f32(origin[2]))+direction*F(old_distance))))
    normal=(1,0,0) if near else (0,0,1 if sz>0 else -1)
    uv=(F(9,16),F(1,2)) if near else (F(1,16),F(1,8))
    return {"name":n,"origin":[frac(a) for a in origin],"direction":direction,"scale":[frac(F(a)) for a in sc],"translation":[frac(F(a)) for a in tr],"localSign":sign,"localDepth":frac(depth),"worldParameter":frac(t),"triangle":1 if near else 0,"distance":word(t),"point":words(point),"oldPoint":words(old),"bary":words((F(1,4),F(1,4),F(1,2))),"normal":words(normal),"uv":words(uv)}
def hit(kind,case,variant,route,expected,mode):
    p=expected["point"] if mode=="corrected" else expected["oldPoint"]
    return f'R81_{kind} case={case} variant={variant} route={route} triangle={expected["triangle"]} distance={expected["distance"]} point={p} bary={expected["bary"]} normal={expected["normal"]} uv={expected["uv"]}'
def result(case,variant,ok):
    return f"R81_RESULT case={case} variant={variant} routes=7 point_matches={7 if ok else 0}"
def oracle():
    prior=[]
    for n in DENIALS:
        prior.extend(f"R81_DENIAL case={n} route={route} hit=false" for route in ROUTES)
    official=[];des_old=[];des_new=[]
    # Cargo's test names sort lexically. Compare the complete marker set and
    # same-profile emitted order rather than imposing a guessed runner order.
    for case in CASES:
        exp=calc(case,NEAR,True);assert exp["oldPoint"]!=exp["point"]
        official.append(dict(exp,variant="near"))
        for route in ROUTES:
            des_old.append(hit("WORLD",case[0],"near",route,exp,"old"))
            des_new.append(hit("WORLD",case[0],"near",route,exp,"corrected"))
        des_old.append(result(case[0],"near",False));des_new.append(result(case[0],"near",True))
    for case in CASES+[ORDINARY]:
        for variant,depth,near in (("tie",F(1),False),("resolved",RESOLVED,True)):
            exp=calc(case,depth,near);assert exp["oldPoint"]==exp["point"]
            official.append(dict(exp,variant=variant))
            prior.extend(hit("WORLD",case[0],variant,route,exp,"corrected") for route in ROUTES)
            prior.append(result(case[0],variant,True))
    for case in CASES[:2]:
        for route in LOCAL_ROUTES:
            for variant,dep,near in (("nearest",NEAR,True),("all-near",NEAR,True),("all-far",F(1),False)):
                exp=calc(case,dep,near)
                prior.append(hit("LOCAL",case[0],variant,route,exp,"corrected"))
    assert len(prior)==len(set(prior))==179 and len(des_old)==len(set(des_old))==len(des_new)==len(set(des_new))==48 and len(official)==20
    return {"classification":"independent_fraction_f32_expected_not_native_runtime","priorTests":sorted(PRIOR_TESTS),"desiredTests":DESIRED_TESTS,"priorMarkers":sorted(prior),"oldDesiredMarkers":sorted(des_old),"correctedDesiredMarkers":sorted(des_new),"official":sorted(official,key=lambda x:(x["name"],x["variant"]))}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(oracle(),sort_keys=True,indent=2)+"\n")
