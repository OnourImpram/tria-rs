#!/usr/bin/env python3
"""R107 exact independent literal actual queue/packet/frame witness."""
import argparse,hashlib,json,re,struct
from pathlib import Path
PHASES=[
    ("cold-empty",0,0,0,0,1,1,1),
    ("repeat-empty",0,0,0,0,1,0,0),
    ("warm",2,0,0,0,1,1,1),
    ("repeat",2,0,0,0,1,0,0),
    ("recolor",2,1,0,0,1,0,0),
    ("jitter-on",2,1,1,0,1,1,0),
    ("jitter-change",2,1,2,0,1,0,0),
    ("camera-query",2,1,2,1,1,1,0),
    ("camera-repeat",2,1,2,1,1,0,0),
    ("projection-query",2,1,2,1,2,1,0),
    ("jitter-reset",2,1,0,1,2,1,0),
    ("camera-no-query",2,1,0,0,2,0,0),
    ("cull-dim",1,1,0,0,2,1,1),
    ("repeat-cull",1,1,0,0,2,0,0),
    ("clear",1,1,0,0,2,1,1),
    ("typed-abort",2,1,0,0,2,1,1),
    ("typed-recovery",2,1,0,0,2,1,1),
    ("typed-repeat",2,1,0,0,2,0,0),
    ("backend-abort",1,1,0,0,2,1,1),
    ("backend-recovery",1,1,0,0,2,1,1),
    ("portable-recovery",1,1,0,0,2,0,0),
    ("shrink-empty",0,0,0,0,2,1,1),
    ("repeat-shrink",0,0,0,0,2,0,0),
    ("regrow",2,0,0,0,1,1,1),
    ("final-repeat",2,0,0,0,1,0,0),
]
TIER=(0,1,2,3,4,5,6,7,9,12,21,23)
W=H=64
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def exact_file(path):
    need(path.is_file() and not path.is_symlink() and path.resolve()==path,"regular raw "+str(path));return path.read_bytes()
def pack_f(*v):return struct.pack("<"+"f"*len(v),*v)
def pack_u(*v):return struct.pack("<"+"I"*len(v),*v)
def packets(p,tier):
    name,count,green,jitter,camera,focal,cell_write,index_write=p
    if count==0:return (bytes(64),bytes(16 if tier else 8),bytes(16 if tier else 4))
    lights=b""
    for i in range(2):
        is_bright=i==1;omit=i==0 and count==1
        c=([0,1,0] if green else [1,0,0])if is_bright else[0,0,0]
        lights+=pack_f(0,0,-1000 if omit else -1,1,*c,1024 if is_bright else 0,0,-1,0,1 if omit else 128,1,0,0,0)
    word=pack_f if tier else pack_u
    cells=b"".join(word(i*count,count) for i in range(2304))
    indices=word(*range(2-count,2))*2304
    if jitter:cells+=pack_f(focal,0,0,focal*camera/4,0,focal,0,0,0,0,-1,0)
    return (lights,cells,indices)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--raw",required=True,type=Path);ap.add_argument("--log",required=True,type=Path);ap.add_argument("--exit",required=True,type=Path);ap.add_argument("--old",action="store_true");a=ap.parse_args()
    root=a.raw.resolve();need(root.is_dir() and not a.raw.is_symlink(),"actual raw directory");need(exact_file(a.exit.resolve())==b"0\n","actual named test exit zero")
    text=exact_file(a.log.resolve()).decode("utf8");need(not re.search(r"error\[E\d+\]|could not compile|panicked at|test result: FAILED",text),"no harness failure")
    lines=text.splitlines();need(lines.count("running 1 test")==1,"one named test")
    name="test gpu::r107_cluster_cell_upload_tests::r107_actual_cluster_cell_uploads ... "
    named=[x for x in lines if x.startswith(name)];need(len(named)==1,"one exact named test")
    tail=named[0][len(name):];need((tail=="ok" and lines.count("ok")==0)or(tail.startswith("R107_CELL_ADAPTER mode=full1 role=candidate ")and lines.count("ok")==1),"actual test result")
    need(len([x for x in lines if x.startswith("test result:")])==1 and re.search(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [\d.]+s$",text),"one exact success summary")
    markers=[]
    for l in lines:
        if "R107_CELL_" not in l:continue
        if l.startswith(name):l=l[len(name):]
        need(l.startswith("R107_CELL_")and l.count("R107_CELL_")==1,"exact marker prefix");markers.append(l)
    raw={};results=[];infos=[]
    def consume(want):
        need(markers and markers.pop(0)==want,"exact chronology "+want)
    def adapter(mode,role,tier,samples):
        prefix=f"R107_CELL_ADAPTER mode={mode} role={role} tier1={str(tier).lower()} samples={samples} "
        need(bool(markers),"adapter record");m=markers.pop(0);need(m.startswith(prefix),"adapter prefix")
        info=m[len(prefix):];need(info.startswith('AdapterInfo { name: "llvmpipe')and "device_type: Cpu" in info and "backend: Vulkan }" in info,"actual nonhardware software adapter");infos.append(info)
    def literal(mode,p,role,k,expected):
        n=f"{mode}-{p}-{role}.{k}";need(n not in raw,"unique witness");b=exact_file(root/n);need(b==expected,"literal independent packet/frame "+n);raw[n]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()};return b
    def row(mode,p,role,tier,grown,replay):
        name,count,green,jitter,camera,focal,cell_write,index_write=p;ref=role=="reference";want_cell=bool(a.old or tier or ref or cell_write);want_index=bool(tier or ref or index_write)
        grown|=bool(count);cap=32768 if grown else 256 if tier else 1024
        expected=packets(p,tier);lights=literal(mode,name,role,"lights",expected[0]);cells=literal(mode,name,role,"cells",expected[1]if want_cell else b"");indices=literal(mode,name,role,"indices",expected[2]if want_index else b"")
        if cells:replay[0]=cells
        if indices:replay[1]=indices
        need(replay==list(expected[1:]),"active exact whole packets from observed writes")
        image=ref or tier or name not in ("typed-abort","backend-abort")
        if image:
            pixel=bytes([0,0,0,255]if not count else[0,255,0,255]if green else[255,0,0,255]);literal(mode,name,role,"rgba",pixel*(W*H))
        consume(f"R107_CELL_ROW mode={mode} phase={name} role={role} cell_calls={int(want_cell)} cell_bytes={len(cells)} cell_capacity={cap if want_cell else 0} index_calls={int(want_index)} index_bytes={len(indices)} index_capacity={cap if want_index else 0} lights_bytes={len(lights)} lights_capacity={256 if tier else 1024} image={str(image).lower()} exact=true")
        return grown,int(want_cell),len(cells)
    for mode,samples in (("full1",1),("full4",4)):
        adapter(mode,"candidate",False,samples);adapter(mode,"reference",False,samples)
        grown=False;ref_grown=False;live=[b"",b""];cold=[b"",b""];calls=total=red=0
        for p in PHASES:
            phase=p[0]
            if phase=="portable-recovery":
                for k in ("lights","cells","indices"):literal(mode,"portable-denial","candidate",k,b"")
                consume(f"R107_CELL_PORTABLE mode={mode} typed_frame=true writes=0")
            if phase in ("typed-abort","backend-abort"):consume(f"R107_CELL_ABORT mode={mode} phase={phase} typed={str(phase=='typed-abort').lower()} backend={str(phase=='backend-abort').lower()} consumed_once=true")
            grown,n,size=row(mode,p,"candidate",False,grown,live);ref_grown,_,_=row(mode,p,"reference",False,ref_grown,cold)
            calls+=n;total+=size;red+=int(n!=p[6])
        need((calls,total,red)==((25,387344,11)if a.old else(14,221344,0)),"exact independent totals")
        consume(f"R107_CELL_MODE mode={mode} phases=25 calls={calls} bytes={total} reference_bytes=387344 red={red} raw=201")
        results.append(dict(mode=mode,calls=calls,bytes=total,red=red))
    adapter("tier1","control",True,1);grown=False;replay=[b"",b""]
    for i in TIER:grown,_,_=row("tier1",PHASES[i],"control",True,grown,replay)
    consume(f"R107_CELL_DONE phase={'legacy' if a.old else 'desired'} targets=22 red={22 if a.old else 0} raw=450")
    need(not markers and len(raw)==450 and {x.name for x in root.iterdir()}==set(raw),"exact complete raw inventory")
    need(len(set(infos))==1,"same actual software adapter across both Full and Tier1")
    print(json.dumps(dict(schema="tria-r107-cluster-cell-strict-v1",phase="legacy"if a.old else"desired",modes=results,tier1Controls=12,targets=22,red=22 if a.old else 0,raw=raw,actualAdapter=infos[0]),sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
