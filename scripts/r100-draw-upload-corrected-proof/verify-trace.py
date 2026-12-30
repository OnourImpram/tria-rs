#!/usr/bin/env python3
"""Independent frozen R100 span contract + actual trace checker. No GPU or repository import."""
import argparse, json, pathlib, random, struct
ROOT=pathlib.Path(__file__).resolve().parent
PHASES=json.loads((ROOT/'phases.json').read_text())
ROW=160
COUNT=4096
WIDTH=HEIGHT=256
def ranges(previous,next_,sparse):
    dirty=[i for i,r in enumerate(next_) if i>=len(previous) or previous[i]!=r]
    if not dirty:return []
    if not sparse:return [[dirty[0],dirty[-1]-dirty[0]+1]]
    # Contract oracle, not optimized product implementation: rank all internal
    # untouched runs, take up to 3 longest (ties earliest), then split in order.
    gaps=[(b-a-1,a+1,b) for a,b in zip(dirty,dirty[1:]) if b-a-1>=64]
    selected=sorted(sorted(gaps,key=lambda x:(-x[0],x[1]))[:3],key=lambda x:x[1])
    spans=[];start=dirty[0]
    for _,gap_start,gap_end in selected:
        spans.append([start,gap_start-start]);start=gap_end
    spans.append([start,dirty[-1]+1-start])
    return spans
def authored():
    shifted=[False]*COUNT;rotated=False
    for p in PHASES:
        for i in p.get('t',[]):shifted[i]=not shifted[i]
        if 'rotate' in p:rotated=p['rotate']
        active=list(range(p['a']))
        if rotated and active:active=active[17:]+active[:17]
        yield p,active,shifted.copy()
def selftest():
    prev={False:[],True:[]}
    for p,active,shifted in authored():
        data=[(i,shifted[i]) for i in active] or [None]
        for sparse,tag in [(False,'old'),(True,'new')]:
            if p.get('reset') or p['n']=='cold':prev[sparse]=[]
            actual=[] if p.get('fault')=='portable' else ranges(prev[sparse],data,sparse)
            assert actual==p[tag],(p['n'],tag,actual,p[tag])
            if p.get('fault')!='portable':
                prev[sparse]=[] if sparse and p.get('fault') in ('typed','backend') else data
    r=random.Random(0x100d12)
    for case in range(1024):
        n=r.randrange(0,4097);m=r.randrange(0,4097)
        previous=[r.randrange(4) for _ in range(n)]
        next_=previous[:m]+[r.randrange(4) for _ in range(max(0,m-n))]
        for _ in range(r.randrange(32)):
            if m:next_[r.randrange(m)]=r.randrange(4)
        sparse=ranges(previous,next_,True);old=ranges(previous,next_,False)
        assert len(sparse)<=4 and sum(n for _,n in sparse)<=sum(n for _,n in old)
        sim=previous[:m]+[-1]*max(0,m-n)
        for start,count in sparse:
            assert count and 0<=start<start+count<=len(next_)
            sim[start:start+count]=next_[start:start+count]
        assert sim==next_
    assert sum(p['old']!=p['new'] for p in PHASES)==8
    distant=next(p for p in PHASES if p['n']=='distant')
    assert sum(n*ROW for _,n in distant['old'])==655360 and sum(n*ROW for _,n in distant['new'])==320
    print('OFFLINE_PHASE_ORACLE_PASS phases=27 randomized=1024 old_red_phases=8 Full1/Full4 theoretical_distant_bytes=655360->320; no product execution')
def expected_image(active,shifted):
    # Direct integer pixel oracle independent of rasterizer and candidate.
    result=bytearray(bytes([0,0,0,255])*(WIDTH*HEIGHT))
    for i in active:
        sx=4*(i%64)+1+int(shifted[i]);sy=4*(i//64)+1
        for y in (sy,sy+1):
            for x in (sx,sx+1):
                off=(y*WIDTH+x)*4;result[off:off+4]=bytes([0,255,0,255])
    return bytes(result)
def check_table(table,active,shifted):
    assert len(table)==max(1,len(active))*ROW
    if not active:
        assert table==bytes(ROW);return
    for j,i in enumerate(active):
        data=struct.unpack_from('<32f8I',table,j*ROW)
        x=-1+(4*(i%64)+2+int(shifted[i]))/128
        y=1-(4*(i//64)+2)/128
        model=(1,0,0,0,0,1,0,0,0,0,1,0,x,y,0,1)
        normal=(1,0,0,-x,0,1,0,-y,0,0,1,0,0,0,0,1)
        assert data[:16]==model and data[16:32]==normal and data[32:]==(0,0,0,0,0,4,0,0),(j,i,data)
def check_evidence(folder,old):
    used=set();summary={}
    def get(n):
        used.add(n);p=folder/n
        assert p.is_file() and not p.is_symlink(),n
        return p.read_bytes()
    for mode in ('full1','full4'):
        replay=None;trusted=False;cap=0;calls_total=bytes_total=0
        for phase,active,shifted in authored():
            p=phase['n'];expected_cap=262144 if p in ('cold','warm','one','gap63','gap64','shrink','regrow') else 1048576
            expected_ranges=phase['old' if old else 'new']
            role='candidate';prefix=f'{mode}-{p}-{role}.'
            def read(role,expected_ranges,expected_result,expected_trust):
                prefix=f'{mode}-{p}-{role}.'
                meta=dict(s.split('=',1) for s in get(prefix+'meta').decode().splitlines())
                assert set(meta)=={'cap','rows','result','trusted_replay','calls','ranges','bytes'}
                assert int(meta['cap'])==expected_cap and int(meta['rows'])==max(1,len(active))
                assert meta['result']==expected_result and meta['trusted_replay']==str(expected_trust).lower()
                spans=[[int(x) for x in s.split(':')] for s in meta['ranges'].split(',') if s]
                assert spans==expected_ranges and int(meta['calls'])==len(spans)<=4
                table=get(prefix+'table');check_table(table,active,shifted)
                observed=[]
                for j,(start,count) in enumerate(spans):
                    b=get(prefix+f'upload-{j}');assert b==table[start*ROW:(start+count)*ROW] and len(b)==count*ROW
                    assert 0<=start*ROW<=(start+count)*ROW<=len(table)<=expected_cap
                    observed.append((start*ROW,b))
                assert int(meta['bytes'])==sum(len(b) for _,b in observed)
                if phase.get('fault') is None:
                    assert get(prefix+'rgba')==expected_image(active,shifted),prefix
                return table,observed
            reject=phase.get('fault')
            if reject:
                label={'portable':'portable-rejected','typed':'typed-post-write-rejected','backend':'backend-post-write-rejected'}[reject]
                table,writes=read(role,expected_ranges,label,False)
                if reject!='portable':replay=bytearray([0xcd])*expected_cap;trusted=False;cap=expected_cap
                calls_total+=len(writes);bytes_total+=sum(len(b) for _,b in writes);continue
            ref_table,ref_writes=read('reference',[[0,max(1,len(active))]],'accepted',True)
            untrusted=old and (phase.get('recovery') or p.startswith('warm-') and not trusted and not expected_ranges)
            if untrusted:
                label='old-recovery-untrusted' if phase.get('recovery') else 'old-warm-untrusted'
                table,writes=read(role,expected_ranges,label,False);assert not writes and not trusted
            else:
                table,writes=read(role,expected_ranges,'accepted',True)
                if cap!=expected_cap or phase.get('clear'):
                    replay=bytearray([0xcd])*expected_cap;trusted=False;cap=expected_cap
                assert replay is not None
                if not trusted:assert writes==[(0,table)],'untrusted must fully write; never synthesize missing bytes'
                for start,b in writes:replay[start:start+len(b)]=b
                assert replay[:len(table)]==table;trusted=True
            assert ref_table==table and ref_writes==[(0,table)]
            calls_total+=len(writes);bytes_total+=sum(len(b) for _,b in writes)
        summary[mode]={'calls':calls_total,'actualQueuedBytes':bytes_total,'unresolved':8 if old else 0}
    actual={p.name for p in folder.iterdir()}
    assert actual==used,('unexpected or missing original files',actual-used,used-actual)
    print(json.dumps({'status':'OLD_NEGATIVE_CONTROLS_REPRODUCED' if old else 'CORRECTED_TRACE_GO','scope':'software Full1/Full4 record uploads only; no timings','summary':summary,'files':len(used)},indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--evidence',type=pathlib.Path);parser.add_argument('--old',action='store_true');args=parser.parse_args()
    selftest()
    if args.evidence:check_evidence(args.evidence,args.old)
