#!/usr/bin/env python3
"""Additional existing actual R79 material + Tier1 regression, separate evidence."""
import argparse,json,pathlib,re,sys
assert not sys.flags.optimize
PHASES=[
 ('cold',1024,0,1024),('warm',1024,0,0),('transform-only',1024,0,0),
 ('one-row-edit',1024,512,1),('warm-edit',1024,0,0),('shrink',512,0,0),
 ('regrow',768,512,256),('grow',4096,0,4096),('warm-grow',4096,0,0),
 ('scattered',4096,0,4096),('rotate',4096,0,4096),('empty',0,0,1),
 ('restore',4096,0,4096),('clear-cache',4096,0,4096),('warm-clear',4096,0,0),
 ('portable-recovery',4096,0,0),('backend-recovery',4096,0,4096),
]
PAL=(bytes((255,0,0,255)),bytes((0,255,0,255)),bytes((0,0,255,255)),bytes((255,255,0,255)))
BLACK=bytes((0,0,0,255))
def image(count,edit,scatter):
    return b''.join(PAL[(i+int(edit and i==512)+int(scatter and i in (0,4095)))%4] if i<count else BLACK for y in range(128) for x in range(128) for i in [(y//2)*64+x//2])
def verify(log,folder):
    assert re.findall(r'(?m)^running (\d+) tests?\s*$',log)==['1']
    assert len(re.findall(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',log))==1
    adapters={};rows={};summaries={};portable=set();backend=set();done=[]
    for line in log.splitlines():
        for tag in ('ADAPTER','ROW','MODE','PORTABLE','BACKEND','DONE'):
            token='R79_MATERIAL_UPLOAD_'+tag+' '
            if token not in line:continue
            v=line.split(token,1)[1]
            if tag=='ADAPTER':
                m=re.fullmatch(r'mode=(full1|full4|tier1) role=(candidate|reference) tier=(\w+) samples=(\d+) (.+)',v);assert m
                mode,role,tier,samples,info=m.groups();k=(mode,role)
                assert k not in adapters
                assert (tier,samples)==('WebGl2Downlevel','1') if mode=='tier1' else (tier,samples)==('WebGpuFull','4' if mode=='full4' else '1')
                assert 'llvmpipe' in info.lower() and 'backend: Vulkan' in info and 'device_type: Cpu' in info
                adapters[k]=v
                continue
            row=dict(t.split('=',1) for t in v.split())
            if tag=='ROW':
                k=row.pop('mode'),row.pop('phase'),row.pop('role');assert k not in rows
                rows[k]=row
            elif tag=='MODE':
                key=row.pop('mode');assert key not in summaries;summaries[key]=row
            elif tag=='PORTABLE':
                key=row.pop('mode');assert row=={'typed_frame':'true','writes':'0'} and key not in portable;portable.add(key)
            elif tag=='BACKEND':
                key=row.pop('mode');assert row=={'real_callback':'true','consumed_once':'true','writes':'0'} and key not in backend;backend.add(key)
            else:done.append(row)
    modes=('full1','full4','tier1');assert portable==backend==set(modes)
    assert done==[{'phase':'desired','targets':'18','unresolved':'0','healthy':'33','raw':'204'}]
    assert set(adapters)=={(m,r) for m in modes for r in ('candidate','reference')}
    assert set(rows)=={(m,p[0],r) for m in modes for p in PHASES for r in ('candidate','reference')}
    assert set(summaries)==set(modes)
    used=set()
    for m in modes:
        replay=bytearray();cap=0;edit=scatter=False;calls=total=ref_total=0
        for i,(p,count,start,n) in enumerate(PHASES):
            if p=='one-row-edit':edit=True
            if p=='scattered':scatter=True
            if cap!=(262144 if i<7 else 1048576):
                cap=262144 if i<7 else 1048576;replay=bytearray([0xcd])*cap
            active=max(1,count);tier1=m=='tier1'
            texture_rows=active*15;w,h=(texture_rows,1) if texture_rows<=2048 else (2048,(texture_rows+2047)//2048)
            full_bytes=w*h*16 if tier1 else active*240
            def read(role,expected_start,expected_bytes):
                k=m,p,role;meta=rows[k]
                assert meta=={'materials':str(active),'calls':str(int(bool(expected_bytes))),'offset':str(expected_start),'bytes':str(expected_bytes),'capacity':str(cap),'extent':f'{w}x{h}' if tier1 else '0x0','rgba_exact':'true','table_exact':'true'},(k,meta)
                prefix='-'.join(k);names=prefix+'.rgba',prefix+'.upload';used.update(names)
                img,buf=(folder/x for x in names)
                assert img.is_file() and buf.is_file() and not img.is_symlink() and not buf.is_symlink()
                assert img.read_bytes()==image(count,edit,scatter),(k,'independent integer image mismatch')
                data=buf.read_bytes();assert len(data)==expected_bytes
                return data
            ref=read('reference',0,full_bytes)
            start=0 if tier1 else start*240;size=full_bytes if tier1 else n*240
            data=read('candidate',start,size)
            assert data==ref[start:start+size]
            if tier1:assert data==ref
            else:
                if data:replay[start:start+len(data)]=data
                assert replay[:full_bytes]==ref
            calls+=int(bool(data));total+=len(data);ref_total+=len(ref)
        expected=(17,10486000,10486000) if m=='tier1' else (10,6205920,10383600)
        assert (calls,total,ref_total)==expected
        assert summaries[m]=={'phases':'17','unresolved':'0','calls':str(calls),'bytes':str(total),'reference_bytes':str(ref_total),'raw':'68'}
    assert {p.name for p in folder.iterdir()}==used and len(used)==204
    return {'status':'R79_MATERIAL_AND_TIER1_GO','runSelected':1,'passed':1,'actualAdapters':{f'{m}-{r}':v for (m,r),v in adapters.items()},'rowLogCount':len(rows),'rawFiles':204,'modes':summaries,'scope':'existing material upload and Tier1 actual software CPU Vulkan regression only'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--log',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    result=verify(a.log.read_text(),a.evidence)
    with a.out.open('x') as f:f.write(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(result['status'],json.dumps(result['modes'],sort_keys=True))
if __name__=='__main__':main()
