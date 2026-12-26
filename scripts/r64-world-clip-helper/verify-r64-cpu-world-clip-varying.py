#!/usr/bin/env python3
"""R64 varying-W continuity: exact retained old bytes, independent projected mask."""
import argparse,hashlib,json,re,struct
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
BLACK=bytes((0,0,0,255))
PALETTE=[bytes(x)for x in [(255,0,0,255),(0,255,0,255),(0,255,255,255),(255,255,0,255)]]
FAR=struct.pack("<f",1.0)
def f32(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def diff(a,b):
    assert len(a)==len(b)==16384
    return sum(a[i:i+4]!=b[i:i+4]for i in range(0,16384,4))
def analytic(rgb,depth,cut):
    values=struct.unpack("<4096f",depth)
    for y in range(64):
        for x in range(64):
            i=y*64+x;visible=16<=x<48 and 16<=y<48 and (not cut or x>=32)
            if visible:
                s=(x+0.5-16.)/32.;u=3.*s/(5.-2.*s)
                assert rgb[4*i:4*i+4]==PALETTE[int(u*4)]
                assert abs(values[i]-(.5+(f32(.9)-.5)*s))<=2e-7
            else:
                assert rgb[4*i:4*i+4]==BLACK and values[i]==1.
def runtime(a):
    assert a.exit.read_bytes()==b"0\n";log=a.log.read_text()
    selector="r64_legacy_world_cutaway_varying_w_gap" if a.phase=="legacy" else "r64_desired_world_cutaway_varying_w_continuity"
    assert re.findall(r"(?m)^test (r64_[a-z0-9_]+) \.\.\.",log)==[selector]
    assert re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",log)==[("ok","1","0","0","0","0")]
    seen={}
    def raw(label,ext):
        p=a.raw/f"varying-{label}.{ext}";assert p.is_file() and not p.is_symlink() and p.name not in seen
        b=p.read_bytes();assert len(b)==16384;seen[p.name]=H(b);return b
    arms={name:(raw(name,"rgba"),raw(name,"depth-f32le"))for name in ("old","target","worker","literal","manual")}
    assert {p.name for p in a.raw.iterdir()}==set(seen) and len(seen)==10
    old,target,literal,manual=(arms[n]for n in ("old","target","literal","manual"))
    analytic(*old,False);analytic(*manual,True)
    expected=[bytearray(old[0]),bytearray(old[1])]
    for y in range(64):
        for x in range(32):
            i=4*(y*64+x);expected[0][i:i+4]=BLACK;expected[1][i:i+4]=FAR
    assert literal==tuple(bytes(b)for b in expected)
    assert manual[0]==literal[0]
    manual_delta=[abs(x-y)for x,y in zip(struct.unpack("<4096f",manual[1]),struct.unpack("<4096f",literal[1]))]
    manual_count=sum(d>0 for d in manual_delta);manual_max=max(manual_delta);assert manual_max<=4e-7
    assert (diff(old[0],literal[0]),diff(old[1],literal[1]))==(512,512)
    assert target==arms["worker"]==(old if a.phase=="legacy" else literal)
    for y in range(16,48):
        for x in range(32,48):
            i=4*(y*64+x)
            assert target[0][i:i+4]==old[0][i:i+4] and target[1][i:i+4]==old[1][i:i+4]
    od=sum(d<1. for d in struct.unpack("<4096f",old[1]));kept=sum(d<1. for d in struct.unpack("<4096f",literal[1]))
    assert (od,kept)==(1024,512)
    tc,td=diff(target[0],literal[0]),diff(target[1],literal[1])
    expected_marker=f"phase={a.phase} old_coverage=1024 retained=512 old_color=512 old_depth=512 target_color={tc} target_depth={td} manual_depth_differing={manual_count} manual_max_delta_bits={struct.pack('>f',manual_max).hex()} retained_exact=true worker=exact"
    assert re.findall(r"R64_WORLD_CLIP_VARYING ([^\r\n]+)",log)==[expected_marker]
    assert len(re.findall(r"R64_WORLD_CLIP_",log))==1
    return {"classification":"legacy_varying_w_cutaway_gap" if a.phase=="legacy" else "varying_w_retained_raw_exact","phase":a.phase,"exit":0,"old_coverage":1024,"retained":512,"old_color":512,"old_depth":512,"target_color":tc,"target_depth":td,"manual_depth_differing":manual_count,"manual_max_delta":manual_max,"manual_max_delta_bits":struct.pack(">f",manual_max).hex(),"raw_count":10,"actual_log_sha256":H(a.log.read_bytes()),"raw_sha256":seen,"scope":"Independent projected mask, old retained values byte exact; analytic finite depth tolerance only for independently triangulated diagnostic, not target fidelity."}
def missing(a):
    assert a.exit.read_bytes()==b"101\n";log=a.log.read_text()
    method=[i for i,s in enumerate(a.fixture.read_text().splitlines(),1)if ".render_with_world_clipping(" in s];assert len(method)==1
    e=re.findall(r"(?m)^error\[(E\d+)\]: ([^\r\n]+)\r?\n\s*-->\s*([^\r\n]+)",log)
    assert len(e)==2 and [r[0]for r in e]==["E0432","E0599"]
    assert e[0][1].startswith("unresolved imports ") and set(re.findall(r"`tria_render::(\w+)`",e[0][1]))=={"CpuDrawClipPlane","CpuWorldClipError"}
    assert re.search(r"r64_cpu_world_clip_varying_desired\.rs:\d+:\d+$",e[0][2])
    assert "no method named `render_with_world_clipping` found" in e[1][1]
    loc=re.search(r"r64_cpu_world_clip_varying_desired\.rs:(\d+):\d+$",e[1][2]);assert loc and int(loc[1])==method[0]
    assert len(re.findall(r"(?m)^error:",log))==1
    assert 'could not compile `tria-render` (test "r64_cpu_world_clip_varying_desired") due to 2 previous errors' in log
    assert "R64_WORLD_CLIP_" not in log and "test result:" not in log
    return {"classification":"missing_native_cpu_world_cutaway_api","exit":101,"diagnostics":e,"fixture_sha256":H(a.fixture.read_bytes()),"actual_log_sha256":H(a.log.read_bytes()),"runtime_executed":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--phase",choices=("legacy","desired","compile"),required=True);p.add_argument("--log",type=Path,required=True);p.add_argument("--exit",type=Path,required=True);p.add_argument("--raw",type=Path);p.add_argument("--fixture",type=Path);p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args();result=missing(a)if a.phase=="compile"else runtime(a);result["schema"]="tria-r64-varying-w-cpu-world-clip-independent-v1"
    a.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in result.items()if k!="raw_sha256"},sort_keys=True))
if __name__=="__main__":main()
