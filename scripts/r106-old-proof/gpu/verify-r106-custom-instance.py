#!/usr/bin/env python3
"""R106 independent actual custom-instance queue, indexed draw and analytic RGBA verifier."""
import argparse,hashlib,json,re,struct
from pathlib import Path
P=[["warm",64,8192,0,7168],["repeat",64,8192,0,0],["camera",64,8192,0,0],["params",64,8192,0,0],["normal",64,8192,784,112],["signed-zero",64,8192,896,112],["shift",64,8192,1120,112],["filtered",64,8192,0,0],["shrink",32,8192,0,0],["regrow",64,8192,3584,3584],["reorder",64,8192,0,7168],["clear",64,8192,0,7168],["empty",0,8192,0,0],["empty-repeat",0,8192,0,0],["after-empty",64,8192,0,7168],["cap",585,65536,0,65520],["cap-repeat",585,65536,0,0],["over",586,131072,0,65632],["over-repeat",586,131072,0,65632],["fallback-return",64,131072,0,7168],["typed-abort",64,131072,6944,112],["typed-recovery",64,131072,0,7168],["backend-abort",64,131072,6832,112],["backend-recovery",64,131072,0,7168],["portable-recovery",64,131072,0,0],["final-repeat",64,131072,0,0]]
ROW=112
ABORT={"typed-abort","backend-abort"}
BLACK=b"\0\0\0\xff";GREEN=b"\0\xff\0\xff";RED=b"\xff\0\0\xff";BLUE=b"\0\0\xff\xff"
def need(value,message):
    if not value:raise ValueError(message)
def digest(data):return hashlib.sha256(data).hexdigest()
def read(path):
    need(path.is_file() and not path.is_symlink() and path.resolve()==path,"literal regular file "+str(path))
    return path.read_bytes()
class State:
    def __init__(self):self.camera=0;self.red=False;self.normal=set();self.signed=False;self.shift=0;self.reverse=False
    def advance(self,name):
        if name=="camera":self.camera=2
        elif name=="params":self.red=True
        elif name=="normal":self.normal.add(7)
        elif name=="signed-zero":self.signed=True
        elif name=="shift":self.shift=2
        elif name=="reorder":self.reverse=True
        elif name=="typed-abort":self.normal.add(1)
        elif name=="backend-abort":self.normal.add(2)
    def order(self,n):return list(range(n-1,-1,-1) if self.reverse else range(n))
    def packet(self,n):
        rows=[]
        for a in self.order(n):
            x=((a%32)*8+4+(self.shift if a==10 else 0)-128)/128
            y=(128-((a//32)*8+4))/128
            k=2 if a in self.normal else 1
            # Explicit column-major affine and inverse-transpose normal lanes,
            # including sign on the model's affine zero. No Rust matrix code.
            row=[1,0,0,-0. if a==8 and self.signed else 0,0,1,0,0,0,0,k,0,x,y,-2,1,
                 1,0,0,-x,0,1,0,-y,0,0,1/k,2/k]
            rows.append(struct.pack("<28f",*row))
        return b"".join(rows)
    def draws(self,n,first):
        order=self.order(n);pairs=sorted(enumerate(order),key=lambda row:row[1]%2)
        return b"".join(struct.pack("<IIIIQ",a%2,i,i if first else 0,6,0 if first else i*ROW) for i,a in pairs)
    def pixels(self,n):
        image=bytearray(BLACK*(256*256))
        for actor in range(n):
            x=(actor%32)*8+2+self.camera+(self.shift if actor==10 else 0)
            y=(actor//32)*8+2
            color=BLUE if actor in self.normal else RED if self.red else GREEN
            need(0<=x<=252 and 0<=y<=252,"analytic rectangle inside target")
            for row in range(y,y+4):
                at=(row*256+x)*4
                need(image[at:at+16]==BLACK*4,"independent non-overlapping cells")
                image[at:at+16]=color*4
        return bytes(image)
def run(raw,log,exitfile,old):
    raw=raw.resolve();log=log.resolve();exitfile=exitfile.resolve()
    need(raw.is_dir() and not raw.is_symlink(),"literal raw directory")
    need(read(exitfile)==b"0\n","actual native cargo exit")
    lines=read(log).decode().splitlines()
    needs=[x for x in lines if re.fullmatch(r"running \d+ tests?",x)]
    need(needs==["running 1 test"],"exact one actual native test")
    summaries=[x for x in lines if x.startswith("test result:")]
    need(len(summaries)==1 and re.fullmatch(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s",summaries[0]),"unique success result")
    title="test gpu::r106_custom_instance_tests::r106_actual_custom_instance_uploads ... "
    names=[x for x in lines if re.match(r"^test .+ \.\.\. ",x)]
    need(len(names)==1 and names[0].startswith(title),"exact selected test")
    tail=names[0][len(title):]
    need((tail=="ok" and lines.count("ok")==0) or (tail.startswith("R106_CUSTOM_ADAPTER mode=full1 role=candidate ") and lines.count("ok")==1),"actual named test result")
    marks=[]
    for line in lines:
        if "R106_CUSTOM_" not in line:continue
        if line.startswith(title):line=line[len(title):]
        need(line.startswith("R106_CUSTOM_") and line.count("R106_CUSTOM_")==1,"single exact marker prefix")
        marks.append(line)
    def take(want):
        need(bool(marks),"missing marker "+want)
        got=marks.pop(0);need(got==want,"literal trace "+want+" != "+got)
    def adapter(mode,role,tier,samples):
        need(bool(marks),"missing adapter")
        got=marks.pop(0);prefix=f"R106_CUSTOM_ADAPTER mode={mode} role={role} tier1={str(tier).lower()} samples={samples} first="
        need(got.startswith(prefix),"actual adapter identity")
        match=re.fullmatch(r'(true|false) AdapterInfo \{ name: "[^"]*llvmpipe[^"]*", vendor: \d+, device: \d+, device_type: Cpu, driver: "[^"]*", driver_info: "[^"]*", backend: Vulkan \}',got[len(prefix):],re.I)
        need(match is not None,"actual CPU llvmpipe software Vulkan")
        first=match.group(1)=="true"
        need(not tier or not first,"downlevel has sliced instance binding")
        return first
    raw_inventory={};modes=[]
    def rawfile(name,want):
        need(name not in raw_inventory,"duplicate raw path")
        got=read(raw/name);need(got==want,"exact raw "+name)
        raw_inventory[name]={"bytes":len(got),"sha256":digest(got)};return got
    def observe(mode,name,role,n,cap,off,amount,packet,draws,pixels):
        sent=rawfile(f"{mode}-{name}-{role}.upload",packet[off:off+amount])
        rawfile(f"{mode}-{name}-{role}.draw",draws)
        if pixels is not None:rawfile(f"{mode}-{name}-{role}.rgba",pixels)
        take(f"R106_CUSTOM_ROW mode={mode} phase={name} role={role} calls={int(amount>0)} offset={off} bytes={amount} capacity={cap} draws={len(draws)//24} image={str(pixels is not None).lower()} exact=true")
        return sent
    for mode,samples in [("full1",1),("full4",4)]:
        first=adapter(mode,"candidate",False,samples);cold_first=adapter(mode,"reference",False,samples)
        need(first==cold_first,"same adapter binding path")
        s=State();storage=bytearray();lastcap=0;writes=byte_count=refs=red=0
        for name,n,cap,off,size in P:
            s.advance(name);packet=s.packet(n);pixels=s.pixels(n);abort=name in ABORT
            if name=="portable-recovery":
                rawfile(f"{mode}-portable-denial-candidate.upload",b"")
                rawfile(f"{mode}-portable-denial-candidate.draw",b"")
                take(f"R106_CUSTOM_PORTABLE mode={mode} typed_frame=true writes=0 draws=0")
            if abort:take(f"R106_CUSTOM_ABORT mode={mode} phase={name} typed={str(name=='typed-abort').lower()} backend={str(name=='backend-abort').lower()} consumed_once=true writes=1 draws=0")
            ao,al=(0,len(packet)) if old else (off,size)
            red+=int((ao,al)!=(off,size));writes+=int(al>0);byte_count+=al;refs+=len(packet)
            need(ao%ROW==al%ROW==0 and ao+al<=len(packet)<=cap,"aligned and bounded actual active span")
            if cap!=lastcap:
                storage=bytearray(b"\xcd"*cap);lastcap=cap
                need(ao==0 and al==len(packet),"complete first upload on reallocation")
            got=observe(mode,name,"candidate",n,cap,ao,al,packet,b"" if abort else s.draws(n,first),None if abort else pixels)
            if al:storage[ao:ao+al]=got
            need(storage[:len(packet)]==packet,"independent active packet replay")
            observe(mode,name,"reference",n,cap,0,len(packet),packet,s.draws(n,cold_first),pixels)
        need((writes,byte_count,refs,red)==((24,402080,402080,14) if old else (16,251104,402080,0)),"literal totals")
        take(f"R106_CUSTOM_MODE mode={mode} phases=26 red={red} calls={writes} bytes={byte_count} reference_bytes={refs} raw=156")
        modes.append(dict(mode=mode,first_instance=first,writes=writes,bytes=byte_count,red=red,reference_bytes=refs))
    first=adapter("tier1","control",True,1);s=State()
    for i in [0,1,2,3,4,5,12,14]:
        name,n,cap,*_=P[i];s.advance(name);packet=s.packet(n)
        observe("tier1",name,"control",n,cap,0,len(packet),packet,s.draws(n,first),s.pixels(n))
    take(f"R106_CUSTOM_DONE phase={'legacy' if old else 'desired'} targets=28 red={28 if old else 0} raw=336")
    need(not marks and len(raw_inventory)==336 and {p.name for p in raw.iterdir()}==set(raw_inventory),"complete exact regular raw inventory")
    return dict(schema="tria-r106-custom-instance-actual-v1",phase="legacy" if old else "desired",targets=28,unresolved=28 if old else 0,modes=modes,tier1_controls=8,raw=raw_inventory,scope="actual software Vulkan queue and draw/readback evidence; no physical throughput claim")
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--old",action="store_true")
    parser.add_argument("--raw",type=Path,required=True);parser.add_argument("--log",type=Path,required=True);parser.add_argument("--exit",type=Path,required=True)
    a=parser.parse_args();print(json.dumps(run(a.raw,a.log,a.exit,a.old),sort_keys=True,indent=2))
