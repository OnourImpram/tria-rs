#!/usr/bin/env python3
"""Exact native corrected-only mixed legacy-group color order/shadow range oracle."""
import argparse,hashlib,json,pathlib,re
H=lambda b:hashlib.sha256(b).hexdigest()
BLUE=bytes((0,0,255,255));RED=bytes((255,0,0,255));GREEN=bytes((0,255,0,255))
TEST="r68_gpu_reflected_intra_group_order_and_shadow_runs"
def need(v,m):
    if not v:raise AssertionError(m)
def expected_image(front):
    outside=BLUE*64
    inside=BLUE*8+(RED if front else BLUE)*16+BLUE*16+GREEN*16+BLUE*8
    return outside*16+inside*32+outside*16
def verify(log,rc,raw_dir):
    need(rc==0,"actual native corrected supplement green")
    s=log.decode()
    need(len(re.findall(r"(?m)^\s*Running tests/r68_reflected_intra_group_order\.rs \([^\n]+\)\s*$",s))==1,"exact actual test target")
    need(len(re.findall(r"(?m)^running 1 test\s*$",s))==1,"single actual native test")
    need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [^\n]+$",s))==1,"single exact terminal result")
    need("panicked at" not in s and not re.search(r"(?m)^error",s),"no setup/native failures")
    markers=[]
    for line in s.splitlines():
        if "R68_ORDER_" not in line:continue
        m=re.fullmatch(r"(?:test "+re.escape(TEST)+r" \.\.\. )?(R68_ORDER_.+)",line)
        need(m is not None,"strict marker framing");markers.append(m[1])
    need(len(markers)==4,"adapter, 2 ordered rows, summary")
    adapter=markers[0]
    need(adapter.startswith("R68_ORDER_ADAPTER mode=full1 tier=WebGpuFull samples=1 ")
        and "AdapterInfo" in adapter and "device_type: Cpu" in adapter and 'driver: "llvmpipe"' in adapter
        and "backend: Vulkan" in adapter,"genuine native software Vulkan Full1")
    wanted=[f"R68_ORDER_ROW face={face} red={512 if face=='front' else 0} green=512 rgba_diff=0 instances=4 triangles=8 color_draws=4 control_draws=2 shadow_draws=1 control_shadow_draws=1" for face in ("front","back")]
    wanted.append("R68_ORDER_SUMMARY rows=2 gaps=0 raw=6")
    need(markers[1:]==wanted,"exact order/coverage/shadow/command markers")
    exp={}
    for face in ("front","back"):
        for arm in ("actual","reference","legacy-double-control"):
            exp[f"{face}--{arm}.rgba"]=expected_image(face=="front" or arm=="legacy-double-control")
    found={x.name:x for x in raw_dir.iterdir()}
    need(set(found)==set(exp) and all(x.is_file() and not x.is_symlink() for x in found.values()),"exact exclusive six raw files")
    for name,b in exp.items():need(found[name].read_bytes()==b,"whole independent row-string reference "+name)
    return {"classification":"confirmed_corrected_intra_legacy_group_order_shadow_control","exit":0,"rows":2,"gaps":0,
            "actual_color_draws":4,"legacy_double_control_draws":2,"shadow_draws_both":1,"raw_files":6,"raw_bytes":98304,
            "marker_sha256_sorted_no_terminal_lf":H("\n".join(sorted(wanted)).encode()),"adapters":[adapter],
            "raw":{n:{"bytes":len(b),"sha256":H(b)} for n,b in sorted(exp.items())},
            "scope":"Corrected-only distinct equal-depth order and nonempty shadow-group control. No original runtime red or shadow-pixel parity assertion."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("log","exit","raw","receipt"):p.add_argument("--"+name,type=pathlib.Path,required=True)
    a=p.parse_args();r=verify(a.log.read_bytes(),int(a.exit.read_text()),a.raw)
    a.receipt.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(r["classification"])
if __name__=="__main__":main()
