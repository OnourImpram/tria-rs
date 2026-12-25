#!/usr/bin/env python3
"""Independent actual product Hi-Z raw mip classifier (native software Vulkan).
No GPU, Rust build, product import, or rendering. --self-test is synthetic only.
"""
import hashlib,json,math,re,struct,sys,tempfile
from pathlib import Path

D=lambda b:hashlib.sha256(b).hexdigest()
CASES=(
 ("even-control",96,72,((0,0,.625),(1,0,.375),(50,36,.375),(51,37,.625),(95,71,.25))),
 ("odd-clear-control",97,73,()),
 ("odd-x-interior",97,72,((4,4,.625),(50,36,.375))),
 ("odd-y-interior",96,73,((4,4,.625),(48,38,.375))),
 ("odd-xy-terminal",97,73,((4,4,.625),(96,72,.25))),
 ("tiny-three",3,3,((0,0,.625),(2,2,.375))),
 ("thin-vertical",1,7,((0,4,.625),(0,6,.25))),
 ("thin-horizontal",7,1,((4,0,.625),(6,0,.25))),
 ("even-then-odd",98,74,((4,4,.625),(52,40,.375),(97,73,.25))),
)
# Indices derived independently from normalized fine-center lookup, actual
# one-mip dimensions and authored markers. Every named target needs its own
# exact raw result, not merely some pyramid mismatch.
TARGETS=(
 ("odd-x-interior",1,24,18,1.,.375),
 ("odd-y-interior",1,24,18,1.,.375),
 ("odd-xy-terminal",1,47,35,1.,.25),
 ("tiny-three",1,0,0,.625,.375),
 ("thin-vertical",1,0,2,.625,.25),
 ("thin-horizontal",1,2,0,.625,.25),
 ("even-then-odd",2,12,9,1.,.375),
)
def need(v,m):
    if not v:raise ValueError(m)
def extent(w,h,m):return max(1,w>>m),max(1,h>>m)
def levels(w,h):return min(4,max(w,h).bit_length())
def fine_index(x,y,w):return y*w+x
def footprint(s,d,i):
    # Positive normalized texel-cell overlap in an exact rational lattice.
    return tuple(p for p in range(s)if p*d<(i+1)*s and (p+1)*d>i*s)
def min_next(values,w,h,normalized):
    W,H=max(1,w//2),max(1,h//2)
    fx=[footprint(w,W,i)if normalized else (min(2*i,w-1),min(2*i+1,w-1))for i in range(W)]
    fy=[footprint(h,H,i)if normalized else (min(2*i,h-1),min(2*i+1,h-1))for i in range(H)]
    return tuple(min(values[fine_index(x,y,w)]for y in yy for x in xx)for yy in fy for xx in fx)
def expected():
    rows={}
    for name,w,h,marks in CASES:
        first=[1.]*(w*h)
        for x,y,v in marks:first[fine_index(x,y,w)]=v
        old=new=tuple(first)
        for m in range(levels(w,h)):
            W,H=extent(w,h,m)
            if m:
                sw,sh=extent(w,h,m-1);old=min_next(old,sw,sh,False);new=min_next(new,sw,sh,True)
            need(len(old)==len(new)==W*H,"exact independent mip extent")
            rows[(name,m)]=(W,H,old,new)
    return rows
def pack(v):return struct.pack("<"+"f"*len(v),*v)
def unpack(raw,w,h):
    need(len(raw)==w*h*4,"exact tightly packed actual R32Float byte count")
    a=struct.unpack("<"+"f"*(w*h),raw)
    need(all(math.isfinite(x)and 0.<=x<=1. for x in a),"actual finite R32Float depth range")
    return a
def mip_mismatches(actual,expected):
    # Bytewise f32 values, including signed zero, not tolerance.
    return sum(struct.pack("<f",a)!=struct.pack("<f",b)for a,b in zip(actual,expected,strict=True))
def fine_center_violations(fine,w,h,coarse,W,H):
    # Exact rational normalized pixel-center lookup, independent of reduction.
    num=0
    for y in range(h):
        cy=((2*y+1)*H)//(2*h)
        for x in range(w):
            cx=((2*x+1)*W)//(2*w)
            if coarse[fine_index(cx,cy,W)]>fine[fine_index(x,y,w)]:num+=1
    return num
def verify(root,logfile,exitfile):
    rows=expected();log=logfile.read_bytes();text=log.decode("utf-8");rc=int(exitfile.read_text().strip())
    # Dedicated exact ignored test on one actual software Vulkan host, not a
    # generic expected-nonzero. Every row and final marker must be present.
    native=[line.split("R42_HIZ_ADAPTER\t",1)[1]for line in text.splitlines()if "R42_HIZ_ADAPTER\t"in line]
    need(len(native)==1,"one actual adapter record")
    adapter=native[0].split("\t");need(len(adapter)==7 and adapter[:5]==["Vulkan","Cpu","WebGpuFull","Rgba16Float","1"]and re.search(r"llvmpipe|lavapipe",adapter[5],re.I)and adapter[6].strip(),"actual full HDR software Vulkan adapter, no fallback")
    logged=[]
    for line in text.splitlines():
        if "R42_HIZ_MIP\t"in line:
            n,m,w,h,count,bad=line.split("R42_HIZ_MIP\t",1)[1].split("\t")
            logged.append((n,int(m),int(w),int(h),int(count),int(bad)))
    need(len(logged)==len(rows)==32 and [(n,m)for n,m,*_ in logged]==list(rows),"exact all nine complete cases and 32 mip rows")
    need(root.is_dir()and not root.is_symlink(),"actual fresh evidence directory")
    files={f"{name}-mip{m}.f32le"for name,m in rows}
    got={p.name for p in root.iterdir()};need(got==files and all(p.is_file()and not p.is_symlink()for p in root.iterdir()),"exact complete 32 raw files/no extras")
    actual={};raw_hashes={};details=[];violations=0;total=0;old_bad=new_bad=0
    for name,m,w,h,count,bad in logged:
        W,H,old,new=rows[(name,m)];need((w,h,count)==(W,H,W*H),"actual dimensions and full row log")
        path=f"{name}-mip{m}.f32le";raw=(root/path).read_bytes();v=unpack(raw,W,H);actual[(name,m)]=v;raw_hashes[path]=D(raw)
        a_old=mip_mismatches(v,old);a_new=mip_mismatches(v,new);old_bad+=a_old;new_bad+=a_new
        need(bad==a_new,"actual reported mismatch count independently recomputed")
        if m:
            prev=actual[(name,m-1)];sw,sh=rows[(name,m-1)][:2]
            n=fine_center_violations(prev,sw,sh,v,W,H)
        else:
            need(a_new==a_old==0,"actual uploaded mip0 exactly authored")
            n=0
        violations+=n;total+=count
        if name in ("even-control","odd-clear-control")or(name=="even-then-odd"and m==1):
            need(a_old==a_new==0 and n==0,"healthy actual even/aligned/clear controls")
        details.append({"case":name,"mip":m,"extent":[W,H],"texels":count,"oldMismatches":a_old,"conservativeMismatches":a_new,"fineCenterViolations":n,"sha256":D(raw)})
    finish=[line.split("R42_HIZ_FINISHED\t",1)[1]for line in text.splitlines()if "R42_HIZ_FINISHED\t"in line]
    need(total==56043 and len(finish)==1 and tuple(map(int,finish[0].split("\t")))==(len(CASES),len(rows),new_bad),"actual complete finish and exact texel/mismatch count")
    targets=[]
    for n,m,x,y,legacy,minimum in TARGETS:
        W,H,old,new=rows[(n,m)];i=fine_index(x,y,W)
        need(old[i]==legacy and new[i]==minimum and legacy>minimum,"independent nonvacuous exact target oracle")
        targets.append({"case":n,"mip":m,"pixel":[x,y],"legacy":legacy,"conservative":minimum,"actual":actual[(n,m)][i]})
    need("gpu::r42_hiz_tests::actual_product_hiz_normalized_conservative_mips"in text,"actual exactly named product test")
    if old_bad==0 and new_bad==31 and violations==12 and all(x["actual"]==x["legacy"]for x in targets):
        need(rc==101 and "R42_HIZ_NONCONSERVATIVE normalized footprint omitted or misaddressed depth"in text and re.search(r"test result: FAILED\. 0 passed; 1 failed;",text),"actual complete named expected-red test exit, not compile/backend failure")
        cls="confirmed_guarded_red"
    elif new_bad==0 and old_bad==31 and violations==0 and all(x["actual"]==x["conservative"]for x in targets):
        need(rc==0 and "R42_HIZ_NONCONSERVATIVE"not in text and re.search(r"test result: ok\. 1 passed; 0 failed;",text),"actual complete corrected-green named test exit")
        cls="no_gap_observed"
    else:raise ValueError("mixed or unexplained actual Hi-Z result")
    return {"schema":1,"scope":"Actual full HDR native software Vulkan product Hi-Z downsample pipeline; independent exact raw R32Float readback and normalized footprint arithmetic. Not a full SSR image or physical GPU claim.","classification":cls,"classificationVerified":True,"targetPass":cls=="no_gap_observed","originalExit":rc,"adapter":adapter,"cases":len(CASES),"mips":len(rows),"rawFiles":len(raw_hashes),"actualTexels":total,"oldMismatches":old_bad,"conservativeMismatches":new_bad,"fineCenterViolations":violations,"targets":targets,"details":details,"rawSha256":raw_hashes,"logSha256":D(log)}
def pure_synthetic():
    rows=expected()
    need(len(rows)==32,"exact independent case inventory")
    for S in range(1,257):
        N=max(1,S//2);need(max(len(footprint(S,N,i))for i in range(N))<=3,"bounded overlap")
        for p in range(S):need(p in footprint(S,N,((2*p+1)*N)//(2*S)),"pure fine-center conservative")
    with tempfile.TemporaryDirectory(prefix="r42-hiz-pure-only-")as td:
        p=Path(td);root=p/"synthetic";root.mkdir();log=p/"synthetic.log";ex=p/"synthetic.exit"
        def write(red):
            ls=["test gpu::r42_hiz_tests::actual_product_hiz_normalized_conservative_mips ...","R42_HIZ_ADAPTER\tVulkan\tCpu\tWebGpuFull\tRgba16Float\t1\tllvmpipe synthetic pure oracle\tMesa pure synthetic"]
            bad=0
            for (name,m),(w,h,old,new)in rows.items():
                values=old if red else new;delta=mip_mismatches(values,new);bad+=delta
                (root/f"{name}-mip{m}.f32le").write_bytes(pack(values))
                ls.append(f"R42_HIZ_MIP\t{name}\t{m}\t{w}\t{h}\t{len(values)}\t{delta}")
            ls.append(f"R42_HIZ_FINISHED\t{len(CASES)}\t{len(rows)}\t{bad}")
            if red:ls.extend(["R42_HIZ_NONCONSERVATIVE normalized footprint omitted or misaddressed depth","test result: FAILED. 0 passed; 1 failed; 0 ignored;"])
            else:ls.append("test result: ok. 1 passed; 0 failed; 0 ignored;")
            log.write_text("\n".join(ls)+"\n");ex.write_text("101\n"if red else"0\n")
        write(True);r=verify(root,log,ex);need(r["classification"]=="confirmed_guarded_red"and not r["targetPass"],"synthetic legacy exact red")
        write(False);r=verify(root,log,ex);need(r["classification"]=="no_gap_observed"and r["targetPass"],"synthetic corrected exact green")
        negatives=0
        for which in ("wrong-adapter","missing-raw","extra-raw","corrupt-raw","generic-error","missing-finish","wrong-shape","mixed-raw","wrong-mip0"):
            write(True)
            q=root/"odd-x-interior-mip1.f32le";old=q.read_bytes()
            if which=="wrong-adapter":log.write_text(log.read_text().replace("\tCpu\t","\tDiscreteGpu\t"))
            elif which=="missing-raw":q.unlink()
            elif which=="extra-raw":(root/"extra").write_bytes(b"x")
            elif which=="corrupt-raw":q.write_bytes(old[:-4])
            elif which=="generic-error":log.write_text(log.read_text().replace("R42_HIZ_NONCONSERVATIVE normalized footprint omitted or misaddressed depth","generic compile failure"))
            elif which=="missing-finish":log.write_text("\n".join(l for l in log.read_text().splitlines()if not l.startswith("R42_HIZ_FINISHED"))+"\n")
            elif which=="wrong-shape":log.write_text(log.read_text().replace("R42_HIZ_MIP\todd-x-interior\t1\t48\t36","R42_HIZ_MIP\todd-x-interior\t1\t49\t36"))
            elif which=="mixed-raw":
                q.write_bytes(pack(rows[("odd-x-interior",1)][3]))
                ls=log.read_text().splitlines()
                ls=[l.rsplit("\t",1)[0]+"\t0"if l.startswith("R42_HIZ_MIP\todd-x-interior\t1\t")else l for l in ls]
                ls=[l.rsplit("\t",1)[0]+"\t29"if l.startswith("R42_HIZ_FINISHED\t")else l for l in ls]
                log.write_text("\n".join(ls)+"\n")
            elif which=="wrong-mip0":(root/"even-control-mip0.f32le").write_bytes(pack([1.]*(96*72)))
            try:verify(root,log,ex)
            except (ValueError,KeyError,FileNotFoundError,struct.error):negatives+=1
            else:raise AssertionError("accepted synthetic negative: "+which)
            if (root/"extra").exists():(root/"extra").unlink()
        need(negatives==9,"all pure negative controls")
    print(json.dumps({"scope":"Pure synthetic exact reference/classifier checks only; no GPU or native test execution.","positive":2,"negative":negatives,"cases":9,"mips":32}))
if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        pure_synthetic()
    else:
        need(len(sys.argv)==5,"usage: verify-r42-hiz-native.py raw-dir log exit-file receipt-json")
        out=Path(sys.argv[4])
        try:
            r=verify(*map(Path,sys.argv[1:4]))
            out.write_text(json.dumps(r,indent=2)+"\n");print(json.dumps({k:r[k]for k in ("classification","classificationVerified","targetPass","cases","mips","rawFiles","conservativeMismatches","fineCenterViolations")}));sys.exit(0)
        except Exception as e:
            out.write_text(json.dumps({"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False,"reason":str(e)or type(e).__name__},indent=2)+"\n")
            print("R42 Hi-Z independent guard inconclusive:",str(e),file=sys.stderr);sys.exit(1)
