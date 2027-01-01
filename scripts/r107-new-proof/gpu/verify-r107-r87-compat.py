#!/usr/bin/env python3
"""R107 current R87 compatibility proof, preserving the historical R87 verifier."""
import argparse,hashlib,json,re,runpy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
REQUIRED={"cold","jitter","cull-zero","restore-membership","empty","restore-lights","clear-cache","consumed-backend"}
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def read(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,"regular literal input "+str(p))
    return p.read_bytes()
def main():
    a=argparse.ArgumentParser();a.add_argument("--historical",type=Path,required=True);a.add_argument("--raw",type=Path,required=True);a.add_argument("--log",type=Path,required=True);a.add_argument("--exit",type=Path,required=True);a.add_argument("--prior-corrected",type=Path);args=a.parse_args()
    guide=args.historical.resolve()
    need(H(read(guide))=="7c84f6be4d81142c080d5ce2915a9333d6471eb722ce9fb6d2d9dd10955f8003","exact immutable R87 historical oracle")
    h=runpy.run_path(str(guide));phases=h["PHASES"];modes=h["MODES"];slots=h["SLOTS"];caps=h["CAPACITIES"];oracle=h["oracle"];rec=h["record"]
    raw=args.raw.resolve();need(raw.is_dir() and not args.raw.is_symlink(),"actual raw directory")
    log=read(args.log.resolve()).decode("utf8")
    need(read(args.exit.resolve())==b"0\n" and not re.search(r"error\[E\d+\]|could not compile|panicked at|test result: FAILED",log),"actual current test success")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",log)==["1"] and len(re.findall(r"(?m)^test .*::r87_actual_cluster_index_upload_reuse \.\.\. ",log))==1,"exact named harness")
    need(len(re.findall(r"(?m)^test result: ",log))==1 and "test result: ok. 1 passed; 0 failed; 0 ignored;"in log,"exact one test result")
    observed=[];expected=[];records={};hist={};changed=[];adapter_infos=[];totals={}
    for l in log.splitlines():
        m=re.search(r"(?:R87_(?:ADAPTER|FAULT|PORTABLE|ROW|MODE_TERMINAL|TERMINAL)|R107_R87_CELL_MODE) ",l)
        if m:observed.append(l[m.start():].strip())
    for mode,samples,tier in modes:
        expected_prefix=f"R87_ADAPTER mode={mode} samples={samples} info="
        actual=next((l for l in observed if l.startswith(expected_prefix)),None);need(actual is not None,"actual adapter")
        info=actual[len(expected_prefix):];need("llvmpipe"in info.lower()and "backend: Vulkan"in info and "device_type: Cpu"in info,"actual software adapter");adapter_infos.append(info);expected.append(actual)
        cell_n=cell_bytes=index_n=index_bytes=0;last_index=last_cell=None
        for p in phases:
            label,first,empty,green,jitter,w,hh,index_write=p
            if label=="consumed-backend":expected.append(f"R87_FAULT mode={mode} consumed_backend=true")
            if label=="warm-after-fault-and-portable-denial":expected.append(f"R87_PORTABLE mode={mode} typed_frame=true cluster_writes=0")
            rgba,packet=oracle(p,tier)
            # The historical corrected index packet oracle and complete lit output
            # are byte identical. Only the explicit five Full cell skips differ.
            old_payloads=(rgba,packet[0],packet[1],packet[2]if tier or index_write else b"")
            wants=(rgba,packet[0],packet[1]if tier or label in REQUIRED else b"",packet[2]if tier or index_write else b"")
            for suffix,b,old_b in zip(("color.rgba",*(s+".upload"for s in slots)),wants,old_payloads,strict=True):
                n=f"{mode}/{label}-{suffix}";v=read(raw/n);need(v==b,"literal current raw "+n);records[n]=rec(v);hist[n]=rec(old_b)
                if v!=old_b:need(not tier and suffix=="cells.upload"and label not in REQUIRED and v==b"","only intentional current cell skip");changed.append(n)
            if wants[2]:last_cell=wants[2];cell_n+=1;cell_bytes+=len(wants[2])
            if wants[3]:last_index=wants[3];index_n+=1;index_bytes+=len(wants[3])
            need(last_cell==packet[1]and last_index==packet[2],"active cell+index packet exact")
            row=h["row"](mode,p,False,tier)
            if not wants[2]:
                need(row.count(f"cell_bytes={len(packet[1])} ")==row.count(f"cell_capacity={caps[1]} ")==1,"exact historical row cell fields")
                row=row.replace(f"cell_bytes={len(packet[1])} ","cell_bytes=0 ").replace(f"cell_capacity={caps[1]} ","cell_capacity=0 ")
            expected.append(row)
        need((index_n,index_bytes)==((13,14155792)if tier else(7,7068676)),"original R87 index totals")
        need((cell_n,cell_bytes)==((13,221248)if tier else(8,129080)),"new auxiliary cell totals")
        expected.append(f"R87_MODE_TERMINAL mode={mode} phases=13 raw=52 writes={index_n} bytes={index_bytes} fault=1 portable=1")
        expected.append(f"R107_R87_CELL_MODE mode={mode} cell_calls={cell_n} cell_bytes={cell_bytes} active_cell_packets_exact=true")
        totals[mode]=dict(index_calls=index_n,index_bytes=index_bytes,cell_calls=cell_n,cell_bytes=cell_bytes)
    expected.append("R87_TERMINAL old_baseline=false phases=39 raw=156 active_index_packets_exact=true colors_exact=true")
    need(observed==expected and len(set(adapter_infos))==1,"exact all marker chronology and same software adapter")
    need(len(records)==156 and {p.relative_to(raw).as_posix()for p in raw.rglob("*")if p.is_file()}==set(records),"exact 156 raw")
    need(len(changed)==10 and all(records[n]["bytes"]==0 for n in changed),"10 corrected auxiliary cell payloads only")
    prior=None
    if args.prior_corrected:
        v=read(args.prior_corrected.resolve());j=json.loads(v);need(j["phase"]=="corrected" and j["raw"]==hist,"actual historical corrected R87 receipt join");prior=rec(v)
    print(json.dumps(dict(schema="tria-r107-current-r87-compat-strict-v1",actualAdapter=adapter_infos[0],modes=totals,raw=records,changedCellPayloads=sorted(changed),unchangedHistoricalOraclePayloads=146,priorActualCorrectedReceipt=prior),sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
