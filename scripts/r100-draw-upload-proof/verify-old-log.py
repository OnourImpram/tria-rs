#!/usr/bin/env python3
"""Independent hosted old proof log/counter/phase check against the preserved raw meta."""
import argparse,json,pathlib,re,sys
assert not sys.flags.optimize
here=pathlib.Path(__file__).resolve().parent
phases=json.loads((here/'phases.json').read_text())
def main():
    p=argparse.ArgumentParser();p.add_argument('--log',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);args=p.parse_args()
    s=args.log.read_text(encoding='utf8',errors='strict')
    assert len(re.findall(r'(?m)^running 1 test\s*$',s))==1,'zero/multiple selected actual tests'
    assert not re.search(r'(?m)^running 0 tests\s*$',s)
    results=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)
    assert len(results)==1 and results[0][:4]==('1','0','0','0'),'actual selected ignored test not successful'
    adapter={}
    logrows={}
    summaries={}
    for line in s.splitlines():
        if 'R100_DRAW_ADAPTER ' in line:
            tail=line.split('R100_DRAW_ADAPTER ',1)[1]
            m=re.match(r'samples=(1|4) role=(candidate|reference) (.+)',tail);assert m
            key=(m[1],m[2]);assert key not in adapter
            assert 'llvmpipe' in m[3].lower() and 'backend: Vulkan' in m[3] and 'device_type: Cpu' in m[3],m[3]
            adapter[key]=m[3]
        elif 'R100_DRAW_ROW ' in line:
            tail=line.split('R100_DRAW_ROW ',1)[1]
            row=dict(t.split('=',1) for t in tail.split());assert set(row)=={'mode','phase','role','cap','rows','result','trusted_replay','calls','ranges','bytes'}
            k=(row.pop('mode'),row.pop('phase'),row.pop('role'));assert k not in logrows
            logrows[k]=row
        elif 'R100_DRAW_SUMMARY ' in line:
            tail=line.split('R100_DRAW_SUMMARY ',1)[1]
            row=dict(t.split('=',1) for t in tail.split());mode=row.pop('mode');assert mode not in summaries
            summaries[mode]=row
    assert set(adapter)=={(x,y) for x in ('1','4') for y in ('candidate','reference')},adapter
    expected_keys={(mode,p['n'],role) for mode in ('full1','full4') for p in phases for role in (['candidate'] if p.get('fault') else ['candidate','reference'])}
    assert set(logrows)==expected_keys and len(logrows)==102
    for k,row in logrows.items():
        raw=args.evidence/('-'.join(k)+'.meta')
        read=dict(t.split('=',1) for t in raw.read_text().splitlines());assert read==row,(k,'logged actual counters disagree with raw meta')
        if k[1] in ('typed-recovery','backend-recovery') and k[2]=='candidate':
            assert row['trusted_replay']=='false' and row['calls']=='0' and row['result']=='old-recovery-untrusted'
        if k[1] in ('typed-abort','backend-abort') and k[2]=='candidate':
            assert int(row['calls'])>0 and row['result']==('typed-post-write-rejected' if k[1]=='typed-abort' else 'backend-post-write-rejected')
    expected_calls=sum(len(p['old']) for p in phases)
    expected_bytes=sum(n*160 for p in phases for _,n in p['old'])
    assert expected_calls==15 and expected_bytes==4628960
    assert set(summaries)=={'full1','full4'}
    for mode,row in summaries.items():
        assert row=={'old':'true','unresolved':'8','phases':'27','actual_calls':'15','actual_bytes':'4628960'},(mode,row)
    assert len(list(args.evidence.iterdir()))==378,'raw old evidence count'
    result={'status':'OLD_NEGATIVE_CONTROLS_REPRODUCED','runSelected':1,'passed':1,'failed':0,'actualAdapters':{f'{i}-{role}':v for (i,role),v in adapter.items()},
            'modes':summaries,'phaseLogRows':len(logrows),'rawFiles':378,'scope':'actual software Vulkan Full1 and negotiated Full4 only; no physical/time claim'}
    with args.out.open('x') as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('R100_LOG_GO',json.dumps(result['modes'],sort_keys=True))
if __name__=='__main__':main()
