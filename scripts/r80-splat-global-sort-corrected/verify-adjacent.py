#!/usr/bin/env python3
"""Strict actual R14 mixed and R34 ortho fallback runtime marker audit."""
from pathlib import Path
import argparse,json,re,hashlib
p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
def need(ok,why):
    if not ok:raise AssertionError(why)
def R(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def selected(name,test,filtered):
    data=(a.directory/(name+".log")).read_bytes()
    code=(a.directory/(name+".exit")).read_bytes()
    t=re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]","",data.decode())
    need(code==b"0\n" and "running 1 test" in t and "error[E" not in t and "could not compile" not in t
         and "panicked at" not in t and "NOT RUN:" not in t and not re.search(r"(?m)^error:",t),
         "actual selected adjacent succeeded "+name)
    need(re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out;",t)==[("1","0","0",str(filtered))]
         and re.search(r"(?m)^test "+re.escape(test)+r" \.\.\. ",t),"exact selected adjacent summary "+name)
    return t,dict(name=test,actualExit=0,log=R(data),exitFile=R(code),filtered=filtered)
r14,r=selected("r14-mixed","mixed_raw_projected_splats_use_the_same_depth_order_on_gpu",0)
hits=re.findall(r"(Vulkan · (?:1×|Tier1)): (\d+) exact mixed raw/projected GPU ordering controls",r14)
need(hits==[("Vulkan · 1×","24"),("Vulkan · Tier1","24")],"actual R14 mixed exact controls on both tiers")
r["actualModeControls"]=hits
zoom,z=selected("r34-zoom","gpu_raw_isotropic_splat_obeys_orthographic_zoom",1)
boundary,b=selected("r34-boundary","gpu_orthographic_raw_splat_finite_and_flipped_bounds",2)
modes=[("WebGpuFull","1"),("WebGpuFull","4"),("WebGl2Downlevel","1")]
adapter_re=r' (AdapterInfo \{ name: "llvmpipe[^"]*",.+device_type: Cpu,.+backend: Vulkan \})'
def adapters(text,tag):
    hits=re.findall(tag+r" (WebGpuFull|WebGl2Downlevel) samples=(1|4) hdr=Rgba16Float"+adapter_re,text)
    need([(x,y) for x,y,_ in hits]==modes and len(set(v for _,_,v in hits))==1,"actual R34 llvmpipe software adapter each profile")
    return hits
za=adapters(zoom,"R34_ORTHO_SPLAT_ADAPTER")
ba=adapters(boundary,"R34_ORTHO_BOUNDARY_ADAPTER")
need(za==ba,"same actual software adapter adjacent controls")
mode_re=r"GPU (WebGpuFull|WebGl2Downlevel) samples=(1|4)"
zcontrols=re.findall(r"R34_ORTHO_SPLAT_CONTROL "+mode_re+r" case=(\w+) color_diff=(\d+) depth_diff=(\w+) coverage=(\d+) reference_coverage=(\d+)",zoom)
zwitness=re.findall(r"R34_ORTHO_SPLAT_WITNESS "+mode_re+r" case=(\w+) reference_diff=(\d+) old_wide_diff=(\d+) depth_diff=(\w+) coverage=(\d+) reference_coverage=(\d+) wide_coverage=(\d+) actual_x=(\[[^]]+\]) reference_x=(\[[^]]+\]) actual_y=(\[[^]]+\]) reference_y=(\[[^]]+\])",zoom)
zreference=re.findall(r"R34_ORTHO_SPLAT_REFERENCE "+mode_re+r" wide_coverage=(\d+) uniform_coverage=(\d+) x_coverage=(\d+)",zoom)
labels=["unit_projected","scaled_projected","legacy_identity","translated_unit","projected_uniform","projected_asymmetric","clear_camera","zero_opacity","opaque_blocker"]
wlabels=["uniform_zoom","translated_zoom","asymmetric_x_zoom"]
need([(x,y,n) for x,y,n,*_ in zcontrols]==[(x,y,n) for x,y in modes for n in labels]
     and all(diff=="0" and depth=="na" and c==ref for *_,diff,depth,c,ref in zcontrols),"actual 27 full-image same-backend ortho controls")
need([(x,y,n) for x,y,n,*_ in zwitness]==[(x,y,n) for x,y in modes for n in wlabels]
     and all(d=="0" and int(old)>0 and depth=="na" and int(c)>0 and c==ref and ax==rx and ay==ry
             for _,_,_,d,old,depth,c,ref,wide,ax,rx,ay,ry in zwitness),"actual9 ortho reference witnesses and positive changed old-wide")
need([(x,y) for x,y,*_ in zreference]==modes and all(0<int(w)<int(xx)<int(u) for _,_,w,u,xx in zreference)
     and zoom.count("R34_ORTHO_SPLAT_SUMMARY GPU witnesses=9 controls=27 references=3 differing=0")==1,
     "actual three orthographic reference controls/terminal")
bounds=re.findall(r"R34_ORTHO_BOUNDARY "+mode_re+r" case=(\w+) color_diff=(\d+) depth_diff=(\w+) coverage=(\d+) reference_coverage=(\d+)",boundary)
need([(x,y,n) for x,y,n,*_ in bounds]==[(x,y,n) for x,y in modes for n in ("determinant_overflow","flipped_zoom")]
     and all(diff=="0" and depth=="na" and int(c)>0 and c==ref for *_,diff,depth,c,ref in bounds),
     "actual six finite/flipped orthographic reference controls")
need(not a.out.exists(),"fresh adjacent receipt")
out=dict(verified=True,r14=r,r34Zoom={**z,"adapters":za,"controls":zcontrols,"witnesses":zwitness,"referenceFootprints":zreference},
         r34Boundary={**b,"adapters":ba,"controls":bounds},
         qualification="Current actual native software Vulkan same-backend retained test predicates. No prior full raw image artifacts re-read, no cross-host raw identity, physical GPU or timing claim.")
a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print("R80 retained adjacent actual PASS R14 48 mixed controls, R34 27+9+3 zoom, 6 boundary controls")
