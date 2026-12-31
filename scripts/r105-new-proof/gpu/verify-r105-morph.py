#!/usr/bin/env python3
"""R105 actual native morph-weight OLD/NEW queue and analytic-pixel oracle."""
import argparse,hashlib,json,re,struct
from pathlib import Path
P=[
("warm",64,16384,0,16384),("repeat",64,16384,0,0),("camera",64,16384,0,0),("model",64,16384,0,0),
("active",64,16384,2044,4),("signed-zero",64,16384,2052,4),("excess",64,16384,0,0),
("shrink",32,16384,0,0),("regrow",64,16384,8192,8192),("reorder",64,16384,0,16384),
("clear",64,16384,0,16384),("empty",0,16384,0,4),("sentinel",0,16384,0,0),("after-empty",64,16384,0,16384),
("cap",256,65536,0,65536),("cap-repeat",256,65536,0,0),("over",257,131072,0,65792),("over-repeat",257,131072,0,65792),
("fallback-return",64,131072,0,16384),("typed-abort",64,131072,16124,4),("typed-recovery",64,131072,0,16384),
("backend-abort",64,131072,15868,4),("backend-recovery",64,131072,0,16384),("portable-recovery",64,131072,0,0),
("final-repeat",64,131072,0,0)]
ABORT={"typed-abort","backend-abort"}
BLACK=b"\0\0\0\xff";GREEN=b"\0\xff\0\xff";W=H=256
HSH=lambda b:hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise ValueError(m)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,"regular literal "+str(p));return p.read_bytes()
class State:
    def __init__(self):
        self.live={i for i in range(257)if i%2};self.camera=False;self.model=False;self.signed=False;self.reverse=False
    def advance(self,n):
        if n=="camera":self.camera=True
        elif n=="model":self.model=True
        elif n=="active":self.live.remove(7)
        elif n=="signed-zero":self.signed=True
        elif n=="reorder":self.reverse=True
        elif n=="typed-abort":self.live.remove(1)
        elif n=="backend-abort":self.live.add(2)
    def packet(self,n):
        result=bytearray()
        for a in (range(n-1,-1,-1)if self.reverse else range(n)):
            for j in range(64):
                val=(int(a in self.live)if j==63 else (-0. if self.signed else 0.)if (a,j)==(8,1)else (a*64+j+1)/65536)
                result.extend(struct.pack("<f",val))
        return bytes(result)or b"\0"*4
    def pixels(self,n):
        out=bytearray(BLACK*(W*H))
        for a in range(n):
            x=(a%18)*14+4+4*(a in self.live)+2*self.camera+2*(self.model and a==10)
            y=(a//18)*14+4
            for row in range(y,y+4):
                start=(row*W+x)*4;need(out[start:start+16]==BLACK*4,"overlap in independent oracle");out[start:start+16]=GREEN*4
        return bytes(out)
def run(raw,log,exitfile,old):
    raw=raw.resolve();log=log.resolve();exitfile=exitfile.resolve()
    need(raw.is_dir()and not raw.is_symlink(),"raw regular directory")
    need(read(exitfile)==b"0\n","actual cargo exit status")
    text=read(log).decode("utf-8")
    lines=text.splitlines()
    running=[x for x in lines if re.fullmatch(r"running \d+ tests?",x)]
    need(running==["running 1 test"],"exact one actual native test selected")
    summaries=[x for x in lines if x.startswith("test result:")]
    need(len(summaries)==1 and re.fullmatch(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s",summaries[0]),"unique actual success summary")
    title="test gpu::r105_morph_upload_tests::r105_actual_morph_weight_uploads ... "
    titles=[x for x in lines if re.match(r"^test .+ \.\.\. ",x)]
    need(len(titles)==1 and titles[0].startswith(title),"exact selected test identity")
    tail=titles[0][len(title):]
    # libtest with --nocapture may print the first adapter after the test
    # title and standalone ok later, or the named ok after captured lines.
    if tail=="ok":
        need(lines.count("ok")==0,"unexpected separate result")
    else:
        need(tail.startswith("R105_MORPH_ADAPTER mode=full1 role=candidate ")and lines.count("ok")==1,"actual named test completed")
    markers=[]
    for line in lines:
        if "R105_MORPH_" not in line:continue
        if line.startswith(title):line=line[len(title):]
        need(line.startswith("R105_MORPH_")and line.count("R105_MORPH_")==1,"exact single marker prefix")
        markers.append(line)
    # Adapters are actual Rust AdapterInfo debug lines; require exact stable labels and actual software Vulkan CPU values.
    def take(expected):
        need(bool(markers),"missing marker "+expected);got=markers.pop(0);need(got==expected,"literal trace "+expected+" != "+got)
    def adapter(mode,role,tier,samples):
        need(bool(markers),"missing adapter");got=markers.pop(0)
        prefix=f"R105_MORPH_ADAPTER mode={mode} role={role} tier1={str(tier).lower()} samples={samples} "
        need(got.startswith(prefix)and re.fullmatch(r'AdapterInfo \{ name: "[^"]*llvmpipe[^"]*", vendor: \d+, device: \d+, device_type: Cpu, driver: "[^"]*", driver_info: "[^"]*", backend: Vulkan \}',got[len(prefix):],re.I),"actual software Vulkan adapter "+got)
    seen={};traces=[]
    def rawfile(n,want):
        need(n not in seen,"duplicate raw name")
        got=read(raw/n);need(got==want,"raw exact "+n)
        seen[n]={"bytes":len(got),"sha256":HSH(got)}
        return got
    total_red=0
    for mode,samples in [("full1",1),("full4",4)]:
        adapter(mode,"candidate",False,samples);adapter(mode,"reference",False,samples)
        s=State();storage=bytearray();lastcap=0;calls=bytes_count=reference_count=red=0
        for name,n,cap,off,length in P:
            s.advance(name);packet=s.packet(n);pixels=s.pixels(n)
            if name=="portable-recovery":
                rawfile(f"{mode}-portable-denial-candidate.upload",b"");take(f"R105_MORPH_PORTABLE mode={mode} typed_frame=true nonfinite=true writes=0")
            aborted=name in ABORT
            if aborted:take(f"R105_MORPH_ABORT mode={mode} phase={name} typed={str(name=='typed-abort').lower()} real_backend={str(name=='backend-abort').lower()} consumed_once=true writes=1")
            if old:offset,amount=0,len(packet)
            else:offset,amount=off,length
            actual=(int(amount>0),offset,amount);desired=(int(length>0),off,length)
            red+=actual!=desired;calls+=actual[0];bytes_count+=amount;reference_count+=len(packet)
            if cap!=lastcap:
                storage=bytearray(b"\xcd"*cap);lastcap=cap
                need(offset==0 and amount==len(packet),"full on reallocation")
            got=rawfile(f"{mode}-{name}-candidate.upload",packet[offset:offset+amount])
            if amount:storage[offset:offset+amount]=got
            need(storage[:len(packet)]==packet,"independent replay active range")
            if not aborted:rawfile(f"{mode}-{name}-candidate.rgba",pixels)
            take(f"R105_MORPH_ROW mode={mode} phase={name} role=candidate calls={actual[0]} offset={offset} bytes={amount} capacity={cap} image={str(not aborted).lower()} exact=true")
            rawfile(f"{mode}-{name}-reference.upload",packet);rawfile(f"{mode}-{name}-reference.rgba",pixels)
            take(f"R105_MORPH_ROW mode={mode} phase={name} role=reference calls=1 offset=0 bytes={len(packet)} capacity={cap} image=true exact=true")
        need((calls,bytes_count,red,reference_count)==((25,565768,14,565768)if old else(16,320020,0,565768)),"exact totals")
        take(f"R105_MORPH_MODE mode={mode} phases=25 red={red} calls={calls} bytes={bytes_count} reference_bytes={reference_count} raw=99")
        traces.append(dict(mode=mode,calls=calls,bytes=bytes_count,red=red,reference_bytes=reference_count));total_red+=red
    adapter("tier1","control",True,1)
    s=State()
    for i in (0,4,5):
        n,count,*_=P[i];s.advance(n)
        rawfile(f"tier1-{n}-control.rgba",s.pixels(count));take(f"R105_MORPH_TIER1 phase={n} storage_calls=0 image=true exact=true")
    take(f"R105_MORPH_DONE phase={'legacy'if old else'desired'} modes=2 targets=28 red={total_red} raw=201")
    need(not markers,"extra trace markers");need(len(seen)==201 and {p.name for p in raw.iterdir()}==set(seen),"complete literal regular raw inventory")
    return dict(schema="tria-r105-morph-weights-actual-v1",phase="legacy"if old else "desired",modes=traces,targets=28,unresolved=total_red,raw=seen,scope="Actual software Vulkan queue writes and analytic RGBA, no physical throughput claim.")
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--old",action="store_true");a.add_argument("--raw",type=Path,required=True);a.add_argument("--log",type=Path,required=True);a.add_argument("--exit",type=Path,required=True)
    args=a.parse_args();print(json.dumps(run(args.raw,args.log,args.exit,args.old),sort_keys=True,indent=2))
