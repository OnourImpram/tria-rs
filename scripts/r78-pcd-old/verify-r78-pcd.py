#!/usr/bin/env python3
"""Exact R78 PCD test-first admission; no inferred runtime success from absent API."""
import argparse,hashlib,json,re
from pathlib import Path
NAMES=['plain-ascii','plain-binary','rgb-u-ascii','rgb-u-binary','rgb-f-ascii','rgb-f-binary']
FNVS=[10706334923072540149,7907082595168768351,9368458025861330814,10944494759900393810,16059140242247983115,3065126385154535749]
DENIALS=['version','duplicate-key','missing-key','duplicate-field','unknown-field','wrong-size','wrong-type','invalid-count','count-schema','width-mismatch','organized','zero-points','huge-dimension','compressed','unknown-data','missing-data','nan-coordinate','infinite-coordinate','overflow-coordinate','missing-scalar','extra-scalar','row-truncated','extra-row','partial-normal','nonidentity-viewpoint','rgb-range','rgb-high-byte','rgb-negative','rgb-fractional','nan-normal','float-rgb-nan','float-rgb-overflow','binary-short','binary-extra','binary-nan','binary-rgb-high-byte','header-cap-plus-one','point-cap-plus-one','file-cap-plus-one']
LEGACY='r78_pcd_legacy_point_geometry_and_existing_formats'
DESIRED=['r78_pcd_desired_ordered_ascii_binary_and_native_exchange','r78_pcd_desired_rejects_lossy_malformed_and_bounds']
FIELDS=r'rgba=(\d+) depth=(\d+) covered=(\d+) glb=(\d+) glb_bytes=(\d+) ply=(\d+)'
def req(ok,m):
    if not ok: raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def uniq(pairs):
    d={}
    for k,v in pairs:
        req(k not in d,'duplicate JSON key')
        d[k]=v
    return d
def parse(b):return json.loads(b,object_pairs_hook=uniq)
def result(raw,err,ex,kind,**more):return dict(classification=kind,rawBytes=len(raw),rawSha256=sha(raw),stderrBytes=len(err),stderrSha256=sha(err),exitSha256=sha(ex),rc=int(ex),**more)
def harness(raw,err,ex,names):
    req(ex==b'0\n' and not re.search(r'(?m)^error(?:\[|:)',err.decode()),'actual Rust success')
    s=raw.decode();req(re.findall(r'(?m)^running (\d+) tests?$',s)==[str(len(names))],'exact harness count')
    req(sorted(re.findall(r'(?m)^test (\S+) \.\.\. ok$',s))==sorted(names),'exact healthy/corrected test names')
    req(re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;',s)==[str(len(names))],'exact actual terminal')
    return re.findall(r'(?m)^R78_PCD_[^\n]+$',s)
def legacy(raw,err,ex):
    rows=harness(raw,err,ex,[LEGACY]);req(len(rows)==3,'exact legacy markers')
    out={}
    for case in ['plain','rgb']:
        m=next((re.fullmatch('R78_PCD_LEGACY case='+case+' '+FIELDS+' old_formats=true exact_workers=true',v) for v in rows if v.startswith('R78_PCD_LEGACY case='+case+' ')),None)
        req(m is not None,'complete old '+case+' control');values=list(map(int,m.groups()));req(values[2]==3 and values[4]>20 and all(0<v<2**64 for v in values),'actual nonvacuous old wire/frame')
        out[case]=values
    req(out['plain'][0]!=out['rgb'][0] and out['plain'][1]==out['rgb'][1] and out['plain'][3]!=out['rgb'][3] and out['plain'][5]!=out['rgb'][5],'independent plain vs colored complete controls')
    req('R78_PCD_LEGACY wire_fixtures=6 manual_points=true duplicate_order=true pcd_not_ply=true' in rows,'old PCD wire inventory')
    return result(raw,err,ex,'old_healthy_control',controls=out,markers=sorted(rows),passed=1)
def missing(raw,err,ex):
    req(ex==b'101\n','actual Cargo old absent API exit')
    rows=[parse(s) for s in raw.decode().splitlines()];req(rows and rows[-1]=={'reason':'build-finished','success':False},'actual unsuccessful compile terminal')
    all_errors=[r['message'] for r in rows if r.get('reason')=='compiler-message' and r['message']['level']=='error'];coded=[m for m in all_errors if m['code'] is not None];uncoded=[m for m in all_errors if m['code'] is None]
    req(len(coded)==1 and (not uncoded or len(uncoded)==1 and uncoded[0]['message'] in ['aborting due to 1 previous error','aborting due to previous error']),'sole coded missing API')
    m=coded[0];primary=[s for s in m['spans'] if s['is_primary']];req(m['code']['code']=='E0432' and m['message']=='unresolved import `tria::geometry::parse_pcd`' and len(primary)==1 and primary[0]['file_name'].replace('\\','/').endswith('tests/r78_pcd_desired.rs') and primary[0]['line_start']==primary[0]['line_end']==5,'exact old missing native route')
    req('could not compile `tria`' in err.decode() and not re.search(r'(?m)^error(?!: could not compile)',err.decode()),'no unrelated Cargo error')
    return result(raw,err,ex,'confirmed_guarded_missing_api',diagnostics=[dict(code='E0432',file=primary[0]['file_name'],line=5,message=m['message'])],runtimeExecuted=False)
def corrected(raw,err,ex,o,prior):
    rows=harness(raw,err,ex,DESIRED);req(len(rows)==47,'exact 6 valid + CRLF +39 denial +1 bounds markers');req(prior and prior['classification']=='old_healthy_control','admitted old reference')
    for i,name in enumerate(NAMES):
        m=next((re.fullmatch('R78_PCD_DESIRED case='+name+r' bytes=(\d+) wire=(\d+) '+FIELDS+' ordered=true no_weld=true owned=true',v) for v in rows if v.startswith('R78_PCD_DESIRED case='+name+' ')),None);req(m is not None,'actual corrected case '+name)
        values=list(map(int,m.groups()));req(values[:2]==[o['files'][name]['bytes'],FNVS[i]] and values[2:]==prior['controls']['rgb' if o['files'][name]['colored'] else 'plain'],'exact independent wire, old full frame/GLB/PLY '+name)
    req('R78_PCD_DESIRED crlf_ascii=true crlf_binary=true copied_source=true' in rows,'CRLF and source ownership')
    req(sorted(v for v in rows if v.startswith('R78_PCD_DENY '))==sorted('R78_PCD_DENY case='+n+' rejected=true' for n in DENIALS),'exact malformed/budget denials')
    req('R78_PCD_BOUNDS header_exact=16384 points_exact=250000 file_cap=8388608 identity=true malformed_rejected=true' in rows,'exact admitted boundary and denial')
    return result(raw,err,ex,'no_gap_observed',passed=2,oldControlsExact=True,valid=6,denials=39,markers=sorted(rows))
def official(raw,err,ex,o,ob):
    req(ex==b'0\n' and not err,'actual official reference success');d=parse(raw)
    req(set(d)=={'scope','revision','oracleSha256','rows'} and d['scope']=='genuine r188 valid ordinary LF PCD xyz/normal/linear RGB only' and d['revision']=='188' and d['oracleSha256']==sha(ob) and len(d['rows'])==6,'actual official scope')
    for name,row in zip(NAMES,d['rows']):
        f=o['files'][name];colors=o['rgb'] if f['colored'] else []
        req(set(row)=={'name','bytes','sha256','positions','normals','rgb','nonindexed','points','uvAbsent'} and row['name']==name and row['bytes']==f['bytes'] and row['sha256']==f['sha256'] and row['positions']==o['positions'] and row['normals']==(o['normals'] if f['colored'] else []) and row['nonindexed'] is True and row['points'] is True and row['uvAbsent'] is True,'official ordered exact wire/geometry '+name)
        req(len(row['rgb'])==len(colors) and all(abs(a-b)<=1e-6 for a,b in zip(row['rgb'],colors)),'independent analytic linear RGB '+name)
    return result(raw,err,ex,'official_reference_exact',rows=d['rows'])
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--kind',choices=('legacy','missing','corrected','official'),required=True)
    for k in ('stdout','stderr','exit','oracle','prior','out'):p.add_argument('--'+k,type=Path,required=k!='prior')
    a=p.parse_args();raw=a.stdout.read_bytes();err=a.stderr.read_bytes();ex=a.exit.read_bytes();ob=a.oracle.read_bytes();o=parse(ob);prior=parse(a.prior.read_bytes()) if a.prior else None
    d={'legacy':lambda:legacy(raw,err,ex),'missing':lambda:missing(raw,err,ex),'corrected':lambda:corrected(raw,err,ex,o,prior),'official':lambda:official(raw,err,ex,o,ob)}[a.kind]();d['oracleSha256']=sha(ob);a.out.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
