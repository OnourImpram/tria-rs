#!/usr/bin/env python3
"""Independent original PLY wire and analytic stream oracle; no Tria or Three runtime."""
import hashlib
import json
import math
import struct

P=((-0.5,0.25,0.25),(1,0.25,0.25),(-0.5,1.5,0.25))
N=((1,0,0),(0,1,0),(0,0,1))
UV=((0.125,0.25),(0.75,0.5),(0.25,0.875))
C=((255,0,0,255),(0,255,0,128),(0,0,255,0))
NAMES="x y z nx ny nz s t red green blue alpha".split()
ALT="px py pz normalx normaly normalz tx ty diffuse_r diffuse_g diffuse_b alpha".split()
ORDER=(2,8,0,4,9,7,1,3,10,6,5,11)
ENC={"ascii":"ascii","le":"binary_little_endian","be":"binary_big_endian"}
TYPES=["double"]*3+["float"]*5+["uchar"]*4
EDGES=(2,0,0,1,2,0)
REQUIRED="PLY element `vertex` needs the properties x, y and z"
DOMAIN_COLOR="PLY aliased vertex color must be an integer of its declared unsigned-byte type"
TESTS=[
    "r73_prior_canonical_legacy_and_optional_custom",
    "r73_prior_position_rejection_and_bounds",
    "r73_desired_position_aliases",
    "r73_desired_optional_alias_groups",
    "r73_desired_combined_alias_topologies",
    "r73_desired_selected_alias_domains",
]
def digest(raw):return hashlib.sha256(raw).hexdigest()
def columns(names=NAMES):
    return [(names[i],i,None) for i in ORDER]
def changed(start,end,values=None):
    names=NAMES.copy()
    names[start:end]=ALT[start:end] if values is None else values
    return columns(names)
def overwrite(cols,slot,v):
    return [(n,i,v if i==slot else old) for n,i,old in cols]
def wire(enc,cols,top):
    h=["ply",f"format {ENC[enc]} 1.0","element vertex 3"]
    h.extend(f"property {TYPES[i]} {name}" for name,i,_ in cols)
    if top=="triangle":h.extend(("element face 1","property list uchar int vertex_indices"))
    if top=="edge":h.extend(("element edge 3","property int vertex1","property int vertex2"))
    raw=bytearray(("\n".join(h)+"\nend_header\n").encode())
    endian="<" if enc=="le" else ">"
    for p,n,uv,c in zip(P,N,UV,C):
        slots=(*p,*n,*uv,*c)
        data=[slots[i] if override is None else override for _,i,override in cols]
        if enc=="ascii":
            raw.extend((" ".join(format(x,"g") for x in data)+"\n").encode())
        else:
            for (_,i,_),x in zip(cols,data):
                raw.extend(struct.pack(endian+("d" if i<3 else "f" if i<8 else "B"), int(x) if i>=8 else x))
    if top=="triangle":
        raw.extend(b"3 0 1 2\n" if enc=="ascii" else struct.pack(endian+"Biii",3,0,1,2))
    if top=="edge":
        raw.extend(b"2 0\n0 1\n2 0\n" if enc=="ascii" else struct.pack(endian+"6i",*EDGES))
    return bytes(raw)
def fbits(x):return struct.pack(">f",x).hex()
def bits(rows):return "".join(fbits(x) for r in rows for x in r)
def streams(top,n=True,uv=True,c=True,midtone=False):
    norms=N if n else ((0,0,1),)*3 if top=="triangle" else ((0,0,0),)*3
    tex=tuple((u,1-v) for u,v in UV) if uv else ((0,0),)*3
    colors=tuple(tuple(x/255 for x in col) for col in C) if c else None
    if midtone:
        colors=tuple((((128/255+0.055)/1.055)**2.4,*col[1:]) for col in colors)
    return dict(top=top,p=bits(P),n=bits(norms),uv=bits(tex),rgba=bits(colors) if colors else "none",
                indices=",".join(map(str,EDGES if top=="edge" else (0,1,2))))
def empty():return dict(top="none",p="none",n="none",uv="none",rgba="none",indices="none")
def fields(state,s,writer,error=""):
    return dict(state=state,**s,writer=writer,error=error.encode().hex())
def put(rows,test,case,raw,old,corrected,ref=False,midtone=False):
    rows.append(dict(test=TESTS[test],case=case,wire=raw.hex(),bytes=len(raw),sha256=digest(raw),
                     old=old,corrected=corrected,reference=ref,midtone=midtone))
def writer(top):return "unsupported" if top=="edge" else "exact"
def add_target(rows,test,case,raw,top,old_attrs=None,midtone=False,ref=True):
    old=fields("old_gap",empty(),"not_admitted",REQUIRED) if old_attrs is None else fields("old_gap",streams(top,*old_attrs),"not_admitted")
    new=fields("corrected",streams(top,midtone=midtone),writer(top))
    put(rows,test,case,raw,old,new,ref and top!="edge" and not midtone,midtone)
def main():
    rows=[]
    for enc in ENC:
        legacy=NAMES.copy();legacy[6:11]=["texture_u","texture_v","diffuse_red","diffuse_green","diffuse_blue"]
        both=columns()+[(n,i,9 if i<8 else 17) for n,i,_ in columns(ALT) if i!=11]
        for label,cols in (("canonical",columns()),("legacy",columns(legacy)),("canonical_wins",both)):
            s=fields("healthy",streams("triangle"),"exact")
            put(rows,0,f"{label}_{enc}",wire(enc,cols,"triangle"),s,s,label=="canonical")
        partial=[("x",0,None),("y",1,None),("z",2,None),("normalx",3,None),("tx",6,None),("diffuse_g",9,None)]
        s=fields("healthy",streams("triangle",False,False,False),"not_compared")
        put(rows,0,f"partial_custom_{enc}",wire(enc,partial,"triangle"),s,s)
    head="ply\nformat ascii 1.0\nelement vertex 3\n"
    for case,props in (
        ("missing_position","property float px\nproperty float py\n"),
        ("mixed_position","property float px\nproperty float posy\nproperty float pz\n"),
        ("ambiguous_position","property float px\nproperty float py\nproperty float pz\nproperty float posx\nproperty float posy\nproperty float posz\n"),
        ("duplicate_position","property float px\nproperty float px\nproperty float py\nproperty float pz\n"),
        ("list_position","property list uchar float px\nproperty float py\nproperty float pz\n"),
        ("wrong_type_position","property uchar px\nproperty float py\nproperty float pz\n"),
    ):
        s=fields("domain_rejected",empty(),"not_admitted",REQUIRED)
        put(rows,1,case,(head+props+"end_header\n").encode(),s,s)
    s=fields("domain_rejected",empty(),"not_admitted","PLY header line 3: `element vertex 33554433`")
    put(rows,1,"vertex_count_cap",b"ply\nformat ascii 1.0\nelement vertex 33554433\nproperty float px\nproperty float py\nproperty float pz\nend_header\n",s,s)
    for enc in ENC:
        for label,cols in (("px",changed(0,3)),("posx",changed(0,3,["posx","posy","posz"]))):
            add_target(rows,2,f"{label}_{enc}",wire(enc,cols,"triangle"),"triangle")
    for enc in ENC:
        for label,lo,hi,old in (("normal",3,6,(False,True,True)),("uv",6,8,(True,False,True)),("rgb",8,11,(True,True,False))):
            add_target(rows,3,f"{label}_{enc}",wire(enc,changed(lo,hi),"triangle"),"triangle",old)
    for enc in ENC:
        for top in ("triangle","point","edge"):
            add_target(rows,4,f"all_{top}_{enc}",wire(enc,columns(ALT),top),top)
    add_target(rows,4,"rgb_midtone_ascii",wire("ascii",overwrite(changed(8,11),8,128),"triangle"),"triangle",(True,True,False),True)
    for case,v in (("rgb_fraction",0.5),("rgb_below",-1),("rgb_above",256)):
        o=fields("old_gap",streams("triangle",True,True,False),"not_admitted")
        n=fields("corrected",empty(),"not_admitted",DOMAIN_COLOR)
        put(rows,5,case,wire("ascii",overwrite(changed(8,11),8,v),"triangle"),o,n)
    for case,slot,hi,old in (("normal_nonfinite",3,6,(False,True,True)),("uv_nonfinite",6,8,(True,False,True))):
        o=fields("old_gap",streams("triangle",*old),"not_admitted")
        n=fields("corrected",empty(),"not_admitted","invalid mesh data: non-finite vertex attribute")
        put(rows,5,case,wire("le",overwrite(changed(slot,hi),slot,math.inf),"triangle"),o,n)
    o=fields("old_gap",empty(),"not_admitted",REQUIRED)
    n=fields("corrected",empty(),"not_admitted","the PLY file ends too early")
    put(rows,5,"truncated_position",wire("le",changed(0,3),"triangle")[:-1],o,n)
    assert len(rows)==50 and len({r["case"] for r in rows})==50
    assert sum(r["reference"] for r in rows)==24
    print(json.dumps(dict(classification="pure_original_r73_ply_alias_wire_analytic_oracle",
                          tests=TESTS,position=P,normal=N,rawUv=UV,rgba=C,rows=rows),sort_keys=True,indent=2))
if __name__=="__main__":main()
