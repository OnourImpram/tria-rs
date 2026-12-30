#!/usr/bin/env python3
"""Independent corrected actual raw/log joins, exact selected tests."""
import argparse,json,pathlib,re,sys
assert not sys.flags.optimize
here=pathlib.Path(__file__).resolve().parent
phases=json.loads((here/'phases.json').read_text())
UNIT_NAMES={
 'sequential_id_prefix_reuses_shrink_and_growth_within_high_water',
 'record_mirror_replays_exactly_one_dirty_span_into_simulated_gpu_memory',
 'randomized_dirty_records_never_leave_stale_bytes_or_split_writes',
 'native_sparse_draw_upload_gaps_rank_by_length_then_leftmost',
 'native_sparse_draw_upload_growth_shrink_and_clear_are_conservative',
 'native_sparse_draw_upload_cap_and_allocation_failure_drop_mirror',
 'native_sparse_draw_upload_matches_independent_random_gap_oracle',
}
def selected(s,n):
    assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==[str(n)]
    matches=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)
    assert len(matches)==1 and matches[0][:4]==(str(n),'0','0','0'),matches
def units(s):
    selected(s,7)
    names=re.findall(r'(?m)^test draw_upload::tests::(\w+) \.\.\. ok\s*$',s)
    assert len(names)==7 and set(names)==UNIT_NAMES,names
    return sorted(names)
def corrected(s,folder):
    selected(s,1)
    adapter={};logrows={};summaries={}
    for line in s.splitlines():
        if 'R100_DRAW_ADAPTER ' in line:
            tail=line.split('R100_DRAW_ADAPTER ',1)[1]
            m=re.fullmatch(r'samples=(1|4) role=(candidate|reference) (.+)',tail);assert m
            key=m[1],m[2];assert key not in adapter
            assert 'llvmpipe' in m[3].lower() and 'backend: Vulkan' in m[3] and 'device_type: Cpu' in m[3],m[3]
            adapter[key]=m[3]
        elif 'R100_DRAW_ROW ' in line:
            row=dict(t.split('=',1) for t in line.split('R100_DRAW_ROW ',1)[1].split())
            assert set(row)=={'mode','phase','role','cap','rows','result','trusted_replay','calls','ranges','bytes'}
            k=row.pop('mode'),row.pop('phase'),row.pop('role');assert k not in logrows
            logrows[k]=row
        elif 'R100_DRAW_SUMMARY ' in line:
            row=dict(t.split('=',1) for t in line.split('R100_DRAW_SUMMARY ',1)[1].split())
            mode=row.pop('mode');assert mode not in summaries;summaries[mode]=row
    assert set(adapter)=={(x,y) for x in ('1','4') for y in ('candidate','reference')}
    expected_keys={(mode,p['n'],role) for mode in ('full1','full4') for p in phases for role in (['candidate'] if p.get('fault') else ['candidate','reference'])}
    assert set(logrows)==expected_keys and len(logrows)==102
    for k,row in logrows.items():
        raw=folder/('-'.join(k)+'.meta')
        assert dict(t.split('=',1) for t in raw.read_text().splitlines())==row,(k,'logged counters disagree with original raw meta')
        if k[2]=='candidate':
            if k[1] in ('typed-recovery','backend-recovery'):
                assert row['trusted_replay']=='true' and row['calls']=='1' and row['bytes']=='655360' and row['ranges']=='0:4096' and row['result']=='accepted'
            elif k[1] in ('warm-typed-recovery','warm-backend-recovery','portable-recovery'):
                assert row['trusted_replay']=='true' and row['calls']=='0' and row['bytes']=='0' and row['result']=='accepted'
            elif k[1] in ('typed-abort','backend-abort'):
                assert row['trusted_replay']=='false' and row['calls']=='2' and row['bytes']=='320' and row['result']==('typed-post-write-rejected' if k[1]=='typed-abort' else 'backend-post-write-rejected')
            elif k[1]=='distant':
                assert row['trusted_replay']=='true' and row['calls']=='2' and row['bytes']=='320' and row['ranges']=='0:1,4095:1'
    totals=sum(len(p['new']) for p in phases),sum(n*160 for p in phases for _,n in p['new'])
    assert totals==(25,3842880),totals
    assert set(summaries)=={'full1','full4'}
    for mode,row in summaries.items():
        assert row=={'old':'false','unresolved':'0','phases':'27','actual_calls':'25','actual_bytes':'3842880'},(mode,row)
    names={p.name for p in folder.iterdir()}
    assert len(names)==398 and sum(n.endswith('.meta') for n in names)==102 and sum(n.endswith('.table') for n in names)==102 and sum(n.endswith('.rgba') for n in names)==96 and sum('.upload-' in n for n in names)==98
    return {'runSelected':1,'passed':1,'failed':0,'actualAdapters':{f'{i}-{role}':v for (i,role),v in adapter.items()},'modes':summaries,'phaseLogRows':len(logrows),'rawFiles':398}
def main():
    p=argparse.ArgumentParser()
    for a in ('unit-log','log','evidence','out'):p.add_argument('--'+a,type=pathlib.Path,required=True)
    a=p.parse_args()
    result=corrected(a.log.read_text(),a.evidence)
    result.update(status='CORRECTED_TRACE_AND_LOG_GO',unitTests=units(a.unit_log.read_text()),scope='actual software CPU Vulkan Full1 and negotiated Full4 only, no physical/time claim')
    with a.out.open('x') as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('R100_CORRECTED_LOG_GO',json.dumps(result['modes'],sort_keys=True),'actual unit tests',len(result['unitTests']))
if __name__=='__main__':main()
