#!/usr/bin/env python3
"""Frozen raw torus knot phase guard; independent parsing, no renderer/build."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

CASES={"p1q8":(1,8,512,16,.02),"p1q12":(1,12,1024,16,.02),
       "p1q16":(1,16,2048,16,.02),"ordinary-p2q3":(2,3,64,8,.2),
       "ordinary-p3q2":(3,2,96,12,.08)}
TARGETS={"p1q8":"r103_desired_p1q8","p1q12":"r103_desired_p1q12","p1q16":"r103_desired_p1q16"}
CONTROLS={"r103_control_ordinary_p2q3","r103_control_ordinary_p3q2","r103_control_invalid_budget"}
INVALID={"zero-p":"InvalidPrimitive","zero-q":"InvalidPrimitive","nan-radius":"InvalidPrimitive",
         "infinite-tube":"InvalidPrimitive","short-tubular":"InvalidPrimitive",
         "short-radial":"InvalidPrimitive","budget":"TooManyVertices"}
REF_FILES={"src/geometries/TorusKnotGeometry.js":"775c6c72fa98302716d5696b5a240859d9036ff91c5a9efce27454bd1a2733c3",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"}
REF={"version":"0.188.0","revision":"188","archiveBytes":4490394,
 "archiveSha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9","files":REF_FILES}
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
f32=lambda x:struct.unpack("<f",struct.pack("<f",x))[0]
word=lambda x:struct.unpack("<I",struct.pack("<f",x))[0]
val=lambda x:struct.unpack("<f",struct.pack("<I",x))[0]
def need(ok,msg):
    if not ok: raise ValueError(msg)
def insert(d,k,v):
    need(k not in d,"duplicate row "+str(k));d[k]=v
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def norm(a):return math.sqrt(dot(a,a))
def sub(a,b):return tuple(x-y for x,y in zip(a,b,strict=True))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def words(s):
    a=s.split();need(all(re.fullmatch("[0-9a-f]{8}",x) for x in a),"hex word");return tuple(int(x,16) for x in a)
def status(out,err,code,old):
    curr=None;seen={}
    for line in out.splitlines():
        m=re.fullmatch(r"test (r103_[a-z0-9_]+) \.\.\.(?:\s+(.*))?",line)
        if m:
            need(curr is None and m[1] in set(TARGETS.values())|CONTROLS and m[1] not in seen,"test title")
            curr=m[1];line=m[2] or ""
        if line in {"ok","FAILED"}:
            need(curr is not None,"unowned outcome");seen[curr]=line;curr=None
    expected={n:("FAILED" if old and n in TARGETS.values() else "ok") for n in set(TARGETS.values())|CONTROLS}
    need(curr is None and seen==expected,"exact 6 named test outcomes")
    need(out.splitlines().count("running 6 tests")==1,"6 tests")
    summary="test result: FAILED. 3 passed; 3 failed; 0 ignored; 0 measured; 0 filtered out;" if old else "test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"
    need(sum(x.startswith(summary) for x in out.splitlines())==1 and code==(101 if old else 0),"summary/exit")
    merged=out+"\n"+err
    need(sorted(re.findall(r"^R103_KNOT_FRAME_REQUIRED ([a-z0-9]+)\s*$",merged,re.M))==(sorted(TARGETS) if old else []),"only intended assertion sentinel")
    need(sorted(re.findall(r"^thread '([^']+)'(?: \(\d+\))? panicked at ",merged,re.M))==(sorted(TARGETS.values()) if old else []),"only intended panics")
    return seen

def header(s):
    n,p,q,seg,rad,t=s.split();expected=CASES.get(n)
    need(expected is not None and tuple(map(int,(p,q,seg,rad)))==expected[:4] and int(t,16)==word(expected[4]),"mesh header")
    return n,expected

def parse_native(out):
    headers={};rows={};indices={};obs={};invalid={}
    for line in out.splitlines():
        if "R103_KNOT_" not in line:continue
        line=line[line.index("R103_KNOT_"):]
        if line.startswith("R103_KNOT_FRAME_REQUIRED "):continue
        if line.startswith("R103_KNOT_MESH "):
            n,p=header(line.removeprefix("R103_KNOT_MESH "));insert(headers,n,p);continue
        if line.startswith("R103_KNOT_ROW ") or line.startswith("R103_KNOT_INDEX "):
            kind,n,i,w=line.split(" ",3);insert(rows if kind.endswith("ROW") else indices,(n,int(i)),words(w));continue
        m=re.fullmatch(r"R103_KNOT_OBS ([a-z0-9-]+) min=(-?[0-9]+\.[0-9]{12}) negative=(\d+) vertices=(\d+) indices=(\d+) ordinary_literal=(true|false)",line)
        if m:insert(obs,m[1],(float(m[2]),int(m[3]),int(m[4]),int(m[5]),m[6]=="true"));continue
        m=re.fullmatch(r"R103_KNOT_INVALID ([a-z-]+) ([A-Za-z]+)",line)
        if m:insert(invalid,m[1],m[2]);continue
        need(False,"unknown marker "+line[:200])
    need(headers==CASES and set(obs)==set(CASES) and invalid==INVALID,"exact native inventory")
    return rows,indices,obs

def validate_native(parsed,old):
    rows,indices,obs=parsed;want_rows=set();want_indices=set();result={}
    for n,(_,_,seg,rad,tube) in CASES.items():
        stride=rad+1;allrows=[];prev=None;min_dot=1.0;neg=0
        for i in range(seg+1):
            k=(n,i);want_rows.add(k);r=rows[k];need(len(r)==stride*8,"raw vertex counts")
            vr=[tuple(map(val,r[j:j+8])) for j in range(0,len(r),8)];allrows.append(vr)
            for j,v in enumerate(vr):
                need(all(map(math.isfinite,v)) and abs(norm(v[3:6])-1)<=2e-6,"finite unit raw normal")
                need(r[j*8+6:j*8+8]==(word(f32(i/seg)*4),word(j/rad)),"literal UV")
                if prev:
                    d=dot(v[3:6],prev[j][3:6]);min_dot=min(min_dot,d);neg+=d<0
            need(norm(sub(vr[0][:3],vr[-1][:3]))<1e-6 and norm(sub(vr[0][3:6],vr[-1][3:6]))<2e-6,"radial seam")
            prev=vr
        for a,b in zip(allrows[0],allrows[-1],strict=True):
            need(norm(sub(a[:3],b[:3]))<1e-4 and norm(sub(a[3:6],b[3:6]))<.01,"longitudinal seam")
        for i in range(seg):
            k=(n,i);want_indices.add(k);expected=[]
            for j in range(rad):
                a=i*stride+j;b=a+stride;expected.extend((a,b,a+1,b,b+1,a+1))
            need(indices[k]==tuple(expected),"exact native indices")
            for a,b,c in zip(expected[::3],expected[1::3],expected[2::3],strict=True):
                vs=[allrows[x//stride][x%stride] for x in (a,b,c)];face=cross(sub(vs[1][:3],vs[0][:3]),sub(vs[2][:3],vs[0][:3]));normals=tuple(sum(v[k] for v in vs) for k in (3,4,5));need(norm(face)>0 and dot(face,normals)>0,"outward winding")
        x=obs[n];need(abs(x[0]-min_dot)<=2e-12 and x[1:]==(neg,(seg+1)*stride,seg*rad*6,n not in TARGETS),"raw observation matches")
        need((min_dot<-.9 and neg>0) if old and n in TARGETS else (min_dot>.7 and neg==0),"target/positive continuity "+n)
        result[n]={"minDot":min_dot,"negativePairs":neg,"vertices":(seg+1)*stride,"indices":seg*rad*6,"ordinaryLiteral":n not in TARGETS}
    need(set(rows)==want_rows and set(indices)==want_indices,"exact native row/index inventory")
    return result

def reference(raw):
    meta=[];headers={};rows={};done=0
    for line in raw.decode().splitlines():
        if line.startswith("R103_KNOT_R188_META "):meta.append(json.loads(line.removeprefix("R103_KNOT_R188_META ")));continue
        if line.startswith("R103_KNOT_R188_MESH "):n,p=header(line.removeprefix("R103_KNOT_R188_MESH "));insert(headers,n,p);continue
        if line.startswith("R103_KNOT_R188_ROW "):
            _,n,i,s=line.split(" ",3);insert(rows,(n,int(i)),words(s));continue
        if line=="R103_KNOT_R188_DONE cases=5":done+=1;continue
        need(False,"unexpected official output")
    need(meta==[REF] and headers==CASES and done==1,"exact reference origin")
    result={};wanted=set()
    for n,(_,_,seg,rad,_) in CASES.items():
        prev=None;minimum=1.0
        for i in range(seg+1):
            key=(n,i);wanted.add(key);r=rows[key];need(len(r)==(rad+1)*3,"official actual row count")
            normals=[tuple(map(val,r[j:j+3])) for j in range(0,len(r),3)]
            need(all(all(map(math.isfinite,v)) and abs(norm(v)-1)<=2e-6 for v in normals),"official finite unit normals")
            if prev:minimum=min(minimum,min(dot(a,b) for a,b in zip(prev,normals,strict=True)))
            prev=normals
        need(minimum>.7,"official phase continuity "+n);result[n]=minimum
    need(set(rows)==wanted,"exact official row inventory")
    return {"raw":pair(raw),"origin":REF,"minimumDot":result}

def main():
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=("old","corrected"),required=True)
    for key in ("stdout","stderr","exit","output"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--reference",type=Path);p.add_argument("--prior-stdout",type=Path)
    a=p.parse_args();out=a.stdout.read_bytes();err=a.stderr.read_bytes();ex=a.exit.read_bytes();old=a.mode=="old"
    need(ex==(b"101\n" if old else b"0\n"),"actual exact exit bytes");statuses=status(out.decode(),err.decode(),int(ex),old)
    parsed=parse_native(out.decode());metrics=validate_native(parsed,old)
    prior=None
    if a.prior_stdout:
        need(not old,"prior comparison only corrected");before=parse_native(a.prior_stdout.read_text());validate_native(before,True)
        b_rows,b_indices,_=before;rows,indices,_=parsed;need(indices==b_indices,"literal actual index rows")
        for k,r in rows.items():
            oldr=b_rows[k];need(r==oldr if k[0] not in TARGETS else all(r[i:i+2]==oldr[i:i+2] for i in range(6,len(r),8)),"literal ordinary/raw UV")
        prior={"raw":pair(a.prior_stdout.read_bytes()),"ordinaryWholeRowsLiteral":True,"allUvIndexWordsLiteral":True}
    result={"schema":"tria-r103-torus-knot-phase-raw-v1","mode":a.mode,"stdout":pair(out),"stderr":pair(err),"exit":pair(ex),"statuses":statuses,"native":metrics,"reference":reference(a.reference.read_bytes()) if a.reference else None,"prior":prior}
    a.output.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print("R103_KNOT_GUARD",a.mode,"six tests; five full meshes; seven typed invalid controls")
if __name__=="__main__":main()
