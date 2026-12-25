"""Verify the exact R53 test-only baseline and corrected raw artifacts; no renderer execution."""
import argparse, hashlib, json, re, statistics, struct
from pathlib import Path

if not __debug__:
    raise SystemExit("Do not disable the verifier assertions.")

P = re.compile(r'R53_DEFERRED_PREP (\S+) full=(true|false) size=(\d+) count=(\d+) capacity=(\d+) live=(\d+) reserved=(\d+) exact=true')
G = re.compile(r'R53_DEFERRED_GPU mode=(\d+) (\S+) size=(\d+) count=(\d+) capacity=(\d+) instances=(\d+) draws=(\d+) shadows=(\d+) exact=true')
T = re.compile(r'R53_DEFERRED_TIME side=(\d+) 15x16 ns_per_prepare=(\[[^\]]+\]) storage=\((\d+), (\d+), (\d+)\)')
EXPECT_H = {f'hierarchy-{s}-{p}' for s in (16,32) for p in range(4)}
EXPECT_P = {(n,f) for n in EXPECT_H | {'mixed','reverse','pose','tiny','empty'} for f in ('true','false')}
EXPECT_G = {(str(m),n) for m in range(3) for n in EXPECT_H | {'mixed','pose'}}

def digest(data):return hashlib.sha256(data).hexdigest()
def load_log(path, pattern):
    raw = path.read_text()
    rows = {}
    for match in pattern.finditer(raw):
        x=match.groups();key=x[:2]; assert key not in rows,key
        rows[key]=tuple(map(int,x[2:]))
    return raw,rows

def lane(folder, label, baseline):
    prep,pr=load_log(folder/f'{label}-prep.log',P);gpu,gr=load_log(folder/f'{label}-gpu.log',G)
    assert set(pr)==EXPECT_P and set(gr)==EXPECT_G
    size=184 if baseline else 56
    for key,(sz,count,cap,live,reserved) in pr.items():
        assert sz==size and cap>=count and live==sz*count and reserved==sz*cap
        name,_=key
        if name.startswith('hierarchy-'):assert count==int(name.split('-')[1])**2 and cap==count
        elif name=='tiny':assert count==1 and cap>=1
        elif name=='empty':assert count==cap==0
        else:assert 0<count<256
    for (mode,name),(sz,count,cap,instances,draws,shadows) in gr.items():
        assert sz==size and cap>=count
        if name.startswith('hierarchy-'):assert count==int(name.split('-')[1])**2==instances and cap==count and draws==1 and shadows==0
        elif name=='pose':assert 0<count<256 and draws>1 and shadows>0
        else:assert 0<count<256 and draws>1
    assert f'R53_DEFERRED_TOTAL rows=26 logical={sum(x[3] for x in pr.values())} reserved={sum(x[4] for x in pr.values())} target_red={24 if baseline else 0}' in prep
    assert f'R53_DEFERRED_GPU_TOTAL rows=30 target_red={30 if baseline else 0}' in gpu
    assert len(re.findall(r'R53_DEFERRED_ADAPTER mode=\d .*backend: Vulkan',gpu))==3
    assert all('llvmpipe' in x and 'device_type: Cpu' in x for x in gpu.splitlines() if 'R53_DEFERRED_ADAPTER mode=' in x)
    for name,log in [('prep',prep),('gpu',gpu)]:
        assert int((folder/f'{label}-{name}.exit').read_text())==(101 if baseline else 0)
        if baseline:assert 'test result: FAILED.' in log and '1 failed' in log and 'temporary opaque vector' in log
        else:assert 'test result: ok.' in log and '1 passed; 0 failed' in log
    return pr,gr

NAMES = ({f'{n}-{full}.prepared' for n,full in EXPECT_P}
         | {f'gpu-{m}-{n}.{suffix}' for m,n in EXPECT_G for suffix in ('rgba','stats')})
STATS = re.compile(r"Stats \{ instances: (\d+), triangles: (\d+), color_draws: (\d+), shadow_draws: (\d+), mesh_uploads: (\d+), texture_uploads: (\d+), resident_meshes: (\d+), resident_textures: (\d+) \}\n?")

def parse_stats(data):
    m = STATS.fullmatch(data.decode('ascii'))
    assert m is not None
    return tuple(map(int, m.groups()))

def parse_prepared(data):
    fields=[];offset=0
    while offset<len(data):
        assert offset+8<=len(data) and len(fields)<12
        n=struct.unpack_from('<Q',data,offset)[0];offset+=8
        assert n<=len(data)-offset
        fields.append(data[offset:offset+n]);offset+=n
    assert offset==len(data) and len(fields)==12
    assert len(fields[8])==272 and len(fields[9])==1600
    for i,stride in enumerate((160,240,64,4,56,64,8,4)):
        assert len(fields[i])%stride==0 and (i==4 or len(fields[i])>0)
    for start in range(0,len(fields[0]),160):
        mat,skin_offset,skin_count,morph_offset=struct.unpack_from('<4I',fields[0],start+128)
        morph_count,_,mask,raw=struct.unpack_from('<4I',fields[0],start+144)
        assert mat<len(fields[1])//240 and mask in (0,1) and raw in (0,1)
        if skin_count: assert skin_offset+skin_count<=len(fields[2])//64
        if morph_count: assert morph_offset+morph_count<=len(fields[3])//4
    for lane in ('opaque_blend','lines','points','flat','caster','selected'):
        assert re.search(rf'^%s \d+$' % lane,fields[10].decode('ascii'),re.M)
    return parse_stats(fields[11])

def raw_inventory(folder):
    entries=list(folder.iterdir())
    assert all(x.is_file() and not x.is_symlink() for x in entries)
    assert {x.name for x in entries}==NAMES

def validate_raw(name,data,pr,gr):
    if name.endswith('.prepared'):
        key=name.removesuffix('.prepared').rsplit('-',1);key=tuple(key)
        stats=parse_prepared(data);assert key in pr
        if key[0].startswith('hierarchy-'):
            assert stats[:4]==(pr[key][1],4*pr[key][1],1,0)
    else:
        match=re.fullmatch(r'gpu-(\d+)-(.+)\.(rgba|stats)',name);assert match
        mode,case,suffix=match.groups();row=gr[mode,case]
        if suffix=='rgba':
            assert len(data)==320*240*4 and any(data[i:i+3]!=b'\0\0\0' for i in range(0,len(data),4))
        else:
            stats=parse_stats(data);assert (stats[0],stats[2],stats[3])==row[3:6] and stats[4:6]==(0,0)

def exact_pair(name,a,b,oldp,oldg,newp,newg):
    validate_raw(name,a,oldp,oldg);validate_raw(name,b,newp,newg)
    assert a==b,name
    return {'sha256':digest(a),'bytes':len(a)}

def rejected(fn):
    try: fn()
    except (AssertionError,ValueError,KeyError,UnicodeError): return
    raise AssertionError('negative control was accepted')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('folder',type=Path);ap.add_argument('--baseline-only',action='store_true');ap.add_argument('--negative-controls',action='store_true');opts=ap.parse_args();f=opts.folder
    oldp,oldg=lane(f,'baseline',True);old=f/'baseline';raw_inventory(old)
    if opts.baseline_only:
        for n in NAMES: validate_raw(n,(old/n).read_bytes(),oldp,oldg)
        print('GUARDED BASELINE RED: 26 preparation rows,30 actual software Vulkan rows,24+30 storage targets fail after healthy exact content and image controls.');return
    newp,newg=lane(f,'corrected',False)
    for k in oldp:assert oldp[k][1:3]==newp[k][1:3]
    for k in oldg:assert oldg[k][1:]==newg[k][1:]
    new=f/'corrected';raw_inventory(new)
    checks={}
    for n in sorted(NAMES):
        checks[n]=exact_pair(n,(old/n).read_bytes(),(new/n).read_bytes(),oldp,oldg,newp,newg)
    negatives=0
    if opts.negative_controls:
        n='gpu-0-hierarchy-32-0.rgba';a=(old/n).read_bytes();bad=bytearray(a);bad[len(bad)//2]^=1
        rejected(lambda:exact_pair(n,a,bytes(bad),oldp,oldg,newp,newg));negatives+=1
        n='hierarchy-32-0-true.prepared';a=(old/n).read_bytes()
        rejected(lambda:parse_prepared(a[:-1]));negatives+=1
        bad=bytearray(a);struct.pack_into('<I',bad,8+128,0xffffffff)
        rejected(lambda:parse_prepared(bytes(bad)));negatives+=1
        rejected(lambda:validate_raw('gpu-0-hierarchy-32-0.stats',b'Stats { invalid }',newp,newg));negatives+=1
        rejected(lambda:validate_raw('gpu-0-hierarchy-32-0.rgba',bytes(320*240*4),newp,newg));negatives+=1
        print(f'R53 NEGATIVE CONTROLS: {negatives} rejected raw alterations')
    timing={}
    for log in sorted(f.glob('timing-*.log')):
        rows={}
        for m in T.finditer(log.read_text()):
            side,raw,sz,count,cap=m.groups();values=json.loads(raw);assert len(values)==15 and all(isinstance(x,int) and x>0 for x in values);assert int(sz) in (56,184) and int(count)==int(cap)==int(side)**2;assert side not in rows
            v=sorted(values);rows[side]={'rawNs':values,'medianNs':statistics.median(v),'maxNs':v[-1],'minNs':v[0],'itemBytes':int(sz)}
        assert set(rows)=={'16','32'};timing[log.name]=rows
    receipt={'verified':True,'scope':'actual CPU Vulkan software modes and native host prepare observation only; no browser/physical GPU or universal speed claim','preparationRows':26,'gpuRows':30,'itemBytes':[184,56],'preparedFiles':26,'rgbaFiles':30,'statsFiles':30,'logicalBytes':[sum(x[3] for x in oldp.values()),sum(x[3] for x in newp.values())],'reservedBytes':[sum(x[4] for x in oldp.values()),sum(x[4] for x in newp.values())],'rawExact':checks,'timing':timing,'negativeControls':negatives}
    (f/'independent-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('R53 CORRECTED: all exact raw preparations and actual GPU RGBA/stats retained; actual temporary storage 184 -> 56 bytes/item.')
if __name__=='__main__':main()
