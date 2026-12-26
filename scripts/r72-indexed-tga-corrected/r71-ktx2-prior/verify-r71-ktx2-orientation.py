#!/usr/bin/env python3
"""Replay actual libtest stdout/stderr/exits; pure synthetic tests are not native proof."""
import argparse, hashlib, json, re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def need(ok,s):
    if not ok:raise ValueError(s)
def fields(row,key,expected):
    pieces=row.split()
    need(pieces[0]==key,'marker kind')
    pairs=[v.split('=',1) for v in pieces[1:]]
    need(all(len(v)==2 for v in pairs),'marker grammar')
    d=dict(pairs)
    need(len(d)==len(pairs) and set(d)==set(expected),'exact marker field names')
    return d
TESTS=(
 'r71_prior_ktx2_default_and_explicit_rd',
 'r71_prior_ktx2_orientation_bounds',
 'r71_desired_ktx2_explicit_logical_orientation',
 'r71_desired_ktx2_invalid_explicit_orientation',
)
BOUNDS=('width','pixels','encoded','metadata_outside','metadata_zero','metadata_overlap')
PRIOR=('omitted','rd','rd_with_unknown')
TARGET=('ru','ld','lu')
DOMAIN=('invalid_symbol','too_short_2d','too_long_2d','unterminated','duplicate')
TARGET_MSG='R71 explicit KTX2 orientation must produce top-left RGBA8'
DOMAIN_MSG='R71 malformed explicit KTX2 orientation must be rejected'
def verify(std,err,rc,mode,oracle):
    heads=list(re.finditer(r'(?m)^test ([A-Za-z0-9_]+) \.\.\. ',std))
    need(len(heads)==4 and {m[1] for m in heads}==set(TESTS),'exact four named tests')
    rows={};status={}
    all_markers=[]
    for i,m in enumerate(heads):
        body=std[m.end():heads[i+1].start() if i+1<len(heads) else len(std)]
        end=re.search(r'(?m)^(ok|FAILED)$',body)
        need(end is not None,'per-test terminal')
        marks=re.findall(r'R71_KTX_ORIENTATION_[A-Z_]+[^\r\n]*',body[:end.start()])
        rows[m[1]]=marks;status[m[1]]=end[1];all_markers.extend(marks)
    need(len(all_markers)==17 and sorted(all_markers)==sorted(re.findall(r'R71_KTX_ORIENTATION_[A-Z_]+[^\r\n]*',std)),'exact marker inventory')
    def wire(d,case):
        known=oracle[case]
        need(d['case']==case and d['encoded']==str(known['wire_bytes']) and d['direct_detected_exact']=='true','actual metadata case/size/direct-detect')
        raw=bytes.fromhex(d['wire'])
        need(len(raw)==known['wire_bytes'] and raw.hex()==d['wire'] and H(raw)==known['wire_sha256'],'independent actual wire bytes')
        return known
    pri=rows[TESTS[0]]
    need(len(pri)==3,'three healthy canonical/metadata controls')
    for row,case in zip(pri,PRIOR):
        d=fields(row,'R71_KTX_ORIENTATION_PRIOR',('case','encoded','rgba','wire','direct_detected_exact'))
        known=wire(d,case)
        need(d['rgba']==known['logical_top_left_hex'],'prior exact pixels')
    need(rows[TESTS[1]]==[f'R71_KTX_ORIENTATION_BOUND case={case} exact=true' for case in BOUNDS],'six exact bounded errors')
    targets=rows[TESTS[2]]
    need(len(targets)==3,'three asymmetric noncanonical orientations')
    for row,case in zip(targets,TARGET):
        d=fields(row,'R71_KTX_ORIENTATION_TARGET',('case','encoded','old','selected','rgba','physical','canonical','wire','direct_detected_exact'))
        known=wire(d,case)
        need(d['physical']==known['decoded_physical_hex'] and d['canonical']==known['logical_top_left_hex'] and d['physical']!=d['canonical'],'independent physical and canonical rows')
        old=(mode=='old')
        need((d['old'],d['selected'],d['rgba'])==(('true','false',d['physical']) if old else ('false','true',d['canonical'])),'strict old gap/corrected target')
    dom=rows[TESTS[3]];need(len(dom)==5,'five explicit malformed domain witnesses')
    admitted=[]
    for row,case in zip(dom,DOMAIN):
        d=fields(row,'R71_KTX_ORIENTATION_DOMAIN',('case','encoded','old_admitted','rejected','wire','direct_detected_exact'))
        wire(d,case)
        need((d['old_admitted'],d['rejected']) in (('true','false'),('false','true')),'precise malformed old observation')
        if d['old_admitted']=='true':admitted.append(case)
    if mode=='corrected':need(not admitted,'corrected rejects every explicit malformed orientation')
    old_fail=int(mode=='old')
    domain_fail=int(bool(admitted))
    expect={TESTS[0]:'ok',TESTS[1]:'ok',TESTS[2]:'FAILED' if old_fail else 'ok',TESTS[3]:'FAILED' if domain_fail else 'ok'}
    need(status==expect,'exact individual test terminals')
    fail=old_fail+domain_fail;passed=4-fail
    need(rc==(101 if fail else 0),'actual cargo exit')
    need(re.findall(r'(?m)^running (\d+) tests$',std)==['4'],'actual target inventory')
    need(re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$',std)==[('FAILED' if fail else 'ok',str(passed),str(fail),'0','0','0')],'actual results')
    both=std+'\n'+err
    need(not re.search(r'(?m)^error\[[A-Z0-9]+\]:',both) and both.count('panicked at')==fail,'no compiler or unrelated panic')
    need(len(re.findall(r'(?m)^error: ',err))==int(bool(fail)) and (not fail or 'error: test failed' in err),'only intended cargo test failure')
    for msg,n in [(TARGET_MSG,3 if old_fail else 0),(DOMAIN_MSG,len(admitted))]:
        need(both.count(msg)==int(bool(n)),'exact scoped terminal message')
        if n:need(re.search(re.escape(msg)+r'\r?\n\s*left: '+str(n)+r'\r?\n\s*right: 0(?:\r?\n|$)',both) is not None,'actual aggregate assertion count')
    return {'pass':passed,'fail':fail,'domainAdmitted':admitted,'targetUnnormalized':3*old_fail,'markers':len(all_markers),'markerDigest':H('\n'.join(sorted(all_markers)).encode()),'rows':rows}
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=('old','corrected'),required=True)
    p.add_argument('--oracle',type=Path,required=True)
    p.add_argument('--log-dir',type=Path,required=True,help='Four native captures: debug/release.stdout,.stderr,.exit')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    oracle=json.loads(a.oracle.read_bytes())
    need(oracle.get('classification')=='pure_test_fixture_wire_calculation_only','independent wire oracle')
    rs={}
    for profile in ('debug','release'):
        paths={kind:a.log_dir/(profile+'.'+kind) for kind in ('stdout','stderr','exit')}
        raw={k:p.read_bytes() for k,p in paths.items()}
        rc=int(raw['exit'].decode())
        need(raw['exit']==f'{rc}\n'.encode(),'exact exit wire')
        result=verify(raw['stdout'].decode(),raw['stderr'].decode(),rc,a.mode,oracle['ktx2_2d_rgba8'])
        result['raw']={k:{'bytes':len(b),'sha256':H(b)} for k,b in raw.items()}
        rs[profile]=result
    need(rs['debug']['rows']==rs['release']['rows'] and rs['debug']['domainAdmitted']==rs['release']['domainAdmitted'],'both profiles exact marker outcomes')
    report={'classification':'guarded_actual_old_orientation_gap' if a.mode=='old' else 'guarded_actual_corrected_orientation_green','profiles':rs,'oracleSha256':H(a.oracle.read_bytes()),'markers':sum(x['markers'] for x in rs.values()),'actualPass':sum(x['pass'] for x in rs.values()),'actualFail':sum(x['fail'] for x in rs.values())}
    a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
