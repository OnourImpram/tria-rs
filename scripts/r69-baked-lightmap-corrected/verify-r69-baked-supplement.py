#!/usr/bin/env python3
"""Complete current supplemental independent same-backend raw replay."""
import argparse,json,runpy
from pathlib import Path
P=runpy.run_path(str(Path(__file__).resolve().with_name("verify-r69-gpu-baked-lightmap.py")))
need=P["need"]
roles=("ordinary","reference","active","warm","hidden","zero","after-invalid",
       "tie-cold","tie-red-reference","tie-green-reference","tie-red","tie-green")

def verify(log,exit_code,raw):
    P["selected"](log,exit_code,0)
    modes=("full1","full4","tier1")
    paths={f"{m}-{r}.rgba" for m in modes for r in roles}
    images=P["read_raw"](raw,paths)
    adapters=P["marker"](log,"R69_BAKED_SUPPLEMENT_ADAPTER ")
    markers=P["marker"](log,"R69_BAKED_SUPPLEMENT ")
    need(len(adapters)==len(markers)==3,"all three genuine actual supplementary modes")
    rows=[]
    for i,m in enumerate(modes):
        tier1=m=="tier1"
        need(adapters[i].startswith("mode="+m+" ") and "llvmpipe" in adapters[i].lower() and
             "backend: Vulkan" in adapters[i] and "device_type: Cpu" in adapters[i],"actual software Vulkan adapter")
        P["exact"](P["data_row"](markers[i]),dict(mode=m,order_exact="true",hidden_zero_exact="true",
                   typed_errors=5,recovery_exact="true",ties_exact="true",draws=1 if tier1 else 3,
                   uploads=0 if tier1 else 2,warm=0,raw=12))
        a={r:images[f"{m}-{r}.rgba"] for r in roles}
        need(a["ordinary"]!=a["reference"] and P["alpha_exact"](a["ordinary"],a["reference"]),
             "actual nonvacuous independent multi-panel reference and exact alpha")
        need(a["active"]==a["warm"]==a["after-invalid"]==a["ordinary" if tier1 else "reference"],
             "full buffer ordered, warm, post-invalid recovery")
        need(a["ordinary"]==a["hidden"]==a["zero"],"hidden/zero ordinary full bytes")
        for x,c in ((12,0),(30,0),(66,1),(84,1)):
            q=P["pixel"](a["reference"],x,48)
            need(q[c]>100 and q[1-c]==0 and q[2]==0 and q[3]==255,"independent positive panels")
        need(P["pixel"](a["reference"],48,48)==bytes((0,0,0,255)),"ordinary central panel exact")
        need(all(P["pixel"](b,90,90)==bytes(4) for b in a.values()),"actual transparent clear")
        for color,channel in (("red",0),("green",1)):
            q=P["pixel"](a[f"tie-{color}-reference"],48,48)
            need(q[channel]>100 and q[1-channel]==0 and q[2]==0 and q[3]==255,"nonvacuous equal-depth original order")
            need(a[f"tie-{color}"]==a["tie-cold" if tier1 else f"tie-{color}-reference"],
                 "whole equal-depth output honors original record order, not request order")
        need(a["tie-red-reference"]!=a["tie-green-reference"],"distinct independent equal-depth order")
        rows.append(dict(mode=m,orderExact=True,tieExact=True,typedErrors=5,logicalColorDraws=1 if tier1 else 3,
                         activeSourceUploads=0 if tier1 else 2,raw=12))
    return dict(verified=True,rawCount=36,rows=rows,adapters=adapters,
                raw={n:P["byte_row"](b) for n,b in images.items()})

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--log",type=Path,required=True);p.add_argument("--exit-code",type=int,required=True)
    p.add_argument("--raw",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();need(not a.out.exists(),"fresh supplementary receipt")
    r=verify(a.log.read_text(),a.exit_code,a.raw)
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print("R69_BAKED_SUPPLEMENT_INDEPENDENT_PASS 3 36")

if __name__=="__main__":main()
