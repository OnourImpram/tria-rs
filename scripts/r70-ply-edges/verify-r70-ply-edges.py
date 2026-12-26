#!/usr/bin/env python3
"""Fail-closed R70 ordinary PLY edge baseline/corrected classifier.
Replays actual logs; no product source change. Corrected can compare immutable old receipt.
"""
import argparse,hashlib,json,re,sys,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def dump(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def digest(rows):return H('\n'.join(sorted(rows)).encode())
GEO_PRIOR={
 'r70_prior_plain_points_unknown_edges_and_zero_count':['R70_PLY_EDGE_PRIOR case=points plain_unknown_zero_empty_schema_exact=true vertices=5 indices=5'],
 'r70_prior_mixed_face_edge_strips_and_writers':['R70_PLY_EDGE_PRIOR case=mixed face_strip_exact=true writer_line_errors=2 obj_ordered_pairs=4 point_writer_all_vertices=5'],
 'r70_prior_truncated_binary_remains_exact_error':['R70_PLY_EDGE_PRIOR case=truncated binary_errors=2 exact=true']}
GEO_DESIRED={
 'r70_desired_explicit_edge_occurrences_all_encodings':('R70 explicit edge connectivity must survive all encodings',9),
 'r70_desired_explicit_edge_typed_domains_and_schema':('R70 selected edge scalar/index schema must fail closed',14),
 'r70_desired_explicit_edge_aggregate_preflight':('R70 explicit edge aggregate limits must be checked before reads/reserves',3)}
FAC_PRIOR='r70_prior_manual_line_and_point_cpu_glb'
FAC_DESIRED='r70_desired_edge_cpu_and_ordinary_glb_match_manual'
FAC_MESSAGE='R70 explicit edge connectivity must match independently baked native LineList'
PROFILES=('debug','release');SCOPES=('geometry','facade')
ENCODINGS=('ascii','binary_little_endian','binary_big_endian')
DOMAIN=('negative','fraction','nonfinite','int_overflow','uchar_overflow','outside','missing','duplicate','float','list')
PINS_FILE='fixture-pins.sha256'
def fields(row,prefix):
    need(row.startswith(prefix+' '),'exact marker prefix')
    pairs=[x.split('=',1) for x in row[len(prefix)+1:].split()];need(all(len(x)==2 for x in pairs),'marker field syntax')
    d=dict(pairs);need(len(d)==len(pairs),'duplicate marker key');return d
def ints(d,keys):
    need(all(re.fullmatch(r'[0-9]+',d[k]) for k in keys),'integer marker grammar')
    return tuple(int(d[k]) for k in keys)
def marker_body(text,tests,phase,scope):
    heads=list(re.finditer(r'(?m)^test ([A-Za-z0-9_]+) \.\.\. ',text));need(len(heads)==len(tests) and {m[1] for m in heads}==set(tests),'exact scope test names')
    rows={}
    for index,m in enumerate(heads):
        end=heads[index+1].start() if index+1<len(heads) else len(text)
        body=text[m.end():end]
        terminal=re.search(r'(?m)^(ok|FAILED)$',body);need(terminal is not None,'per-test libtest result '+m[1])
        # A no-output test would place the status on the same line; all our tests emit markers.
        expect='FAILED' if phase=='old' and m[1] in (GEO_DESIRED if scope=='geometry' else (FAC_DESIRED,)) else 'ok'
        need(terminal[1]==expect,'unexpected per-test result '+m[1])
        found=re.findall(r'R70_PLY_EDGE_[A-Z_]+[^\r\n]*',body[:terminal.start()]);need(found,'each test has exact own markers');rows[m[1]]=found
    allmarkers=re.findall(r'R70_PLY_EDGE_[A-Z_]+[^\r\n]*',text)
    need(sorted(allmarkers)==sorted(x for sub in rows.values() for x in sub),'no unbound marker rows')
    return rows

def geo_rows(rows,phase):
    for test,want in GEO_PRIOR.items():need(rows[test]==want,'immutable prior marker '+test)
    old='true' if phase=='old' else 'false';new='false' if phase=='old' else 'true'
    valid=[]
    for e in ENCODINGS:
        for a,r,c in (('false','false','false'),('false','true','true'),('true','true','true')):
            valid.append(f'R70_PLY_EDGE_SELECTED encoding={e} attributes={a} reverse={r} edge_rgb={c} old={old} selected={new} vertex_rows=5 unused_exact=true')
    domain=[f'R70_PLY_EDGE_DOMAIN case={x} old={old} selected={new} exact_diagnostic=true' for x in DOMAIN]
    for e in ENCODINGS[1:]:
        for x in ('binary_negative','binary_outside'): domain.append(f'R70_PLY_EDGE_DOMAIN case={x} encoding={e} old={old} selected={new} exact_diagnostic=true')
    cap=[f'R70_PLY_EDGE_DOMAIN case={x} old={old} selected={new} before_read=true' for x in ('indices','vertices','aggregate_indices')]
    need(rows['r70_desired_explicit_edge_occurrences_all_encodings']==valid,'nine exact valid topology witnesses')
    need(rows['r70_desired_explicit_edge_typed_domains_and_schema']==domain,'fourteen exact typed/schema witnesses')
    need(rows['r70_desired_explicit_edge_aggregate_preflight']==cap,'three exact header-only preflight witnesses')
    return {'prior':GEO_PRIOR,'desired':valid+domain+cap}

def facade_rows(rows,phase):
    prior=rows[FAC_PRIOR];desired=rows[FAC_DESIRED]
    need(len(prior)==2 and len(desired)==2,'exact four facade markers')
    controls={}
    for row,case in zip(prior,('line','point')):
        d=fields(row,'R70_PLY_EDGE_CPU_PRIOR');need(set(d)=={'case','left','right','center','glb_bytes','workers_exact','rgba_depth_exact'} and d['case']==case and d['workers_exact']==d['rgba_depth_exact']=='true','prior CPU/GLB exact fields')
        left,right,center,n=ints(d,('left','right','center','glb_bytes'))
        need(center==0 and n>20 and ((left>25 and right>25) if case=='line' else (left,right)==(2,2)),'nonvacuous line and point reference')
        controls[case]={'left':left,'right':right,'center':center,'glb_bytes':n}
    b=fields(desired[0],'R70_PLY_EDGE_CPU_BAKED');keys=('line_left','line_right','line_center','point_left','point_right','point_center','legacy_color_diff','legacy_depth_diff');need(set(b)==set(keys),'exact baked fields');ll,lr,lc,pl,pr,pc,cd,dd=ints(b,keys)
    l=controls['line'];p=controls['point'];need((ll,lr,lc)==(l['left'],l['right'],l['center']) and (pl,pr,pc)==(p['left'],p['right'],p['center']) and cd>50 and dd>50,'independent line/point separation');
    d=fields(desired[1],'R70_PLY_EDGE_CPU_TARGET');need(set(d)=={'old','selected','baked_color_diff','baked_depth_diff','glb_bytes','exact_reopened'} and d['exact_reopened']=='true','exact target fields')
    color,depth,n=ints(d,('baked_color_diff','baked_depth_diff','glb_bytes'))
    if phase=='old':need(d['old']=='true' and d['selected']=='false' and (color,depth,n)==(cd,dd,p['glb_bytes']),'old exact manual point and nonmatching line')
    else:need(d['old']=='false' and d['selected']=='true' and (color,depth,n)==(0,0,l['glb_bytes']),'corrected exact manual line and reopened GLB')
    return {'prior':prior,'baked':desired[0],'target':desired[1],'controls':controls,'legacyColorDepthDiff':[cd,dd]}

def verify(scope,phase,stdout,stderr,rc):
    t=stdout.decode();err=stderr.decode();tests=tuple(GEO_PRIOR)+tuple(GEO_DESIRED) if scope=='geometry' else (FAC_PRIOR,FAC_DESIRED)
    fail=len(GEO_DESIRED) if scope=='geometry' and phase=='old' else int(scope=='facade' and phase=='old');passed=len(tests)-fail
    need(rc==(101 if fail else 0),'actual Cargo exit code')
    need(re.findall(r'(?m)^running (\d+) tests$',t)==[str(len(tests))],'exact libtest inventory')
    result=re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$',t)
    need(result==[(('FAILED' if fail else 'ok'),str(passed),str(fail),'0','0','0')],'exact pass/fail counts')
    need(not re.search(r'(?m)^error\[[A-Z0-9]+\]:',err+t),'no compiler diagnostic')
    need(len(re.findall(r'(?m)^error: ',err))==int(bool(fail)) and (not fail or 'error: test failed' in err),'only expected cargo test failure')
    rows=marker_body(t,tests,phase,scope)
    expected=geo_rows(rows,phase) if scope=='geometry' else facade_rows(rows,phase)
    # libtest --nocapture may put panic diagnostics in stdout or stderr. No other
    # panic is admitted; explicit final assertions and complete markers are mandatory.
    both=t+'\n'+err
    messages=[m for m,n in GEO_DESIRED.values()] if scope=='geometry' else [FAC_MESSAGE]
    for m in messages:need(both.count(m)==int(bool(fail)),'exact intended final assertion '+m)
    if scope=='geometry' and phase=='old':
        for message,count in GEO_DESIRED.values():
            need(re.search(re.escape(message)+r'\r?\n\s*left: '+str(count)+r'\r?\n\s*right: 0(?:\r?\n|$)',both) is not None,'exact intended aggregate gap count '+message)
    need(both.count('panicked at')==fail,'no other panic')
    allmarkers=[v for a in rows.values() for v in a];need(len(allmarkers)==(29 if scope=='geometry' else 4),'exact marker inventory')
    return {'scope':scope,'phase':phase,'classification':'guarded_old_connectivity_gap' if fail else 'corrected_green','actualPass':passed,'actualFail':fail,'markerCount':len(allmarkers),'markerDigest':digest(allmarkers),'testMarkers':rows,'reference':expected,'stdout':M(stdout),'stderr':M(stderr),'rc':rc}

def capture(out,name,args,cwd):
    argv=list(map(str,args));r=subprocess.run(argv,cwd=cwd,capture_output=True)
    for k,b in (('stdout',r.stdout),('stderr',r.stderr),('exit',(str(r.returncode)+'\n').encode())):(out/(name+'.'+k)).write_bytes(b)
    dump(out/(name+'.command.json'),{'argv':argv,'cwd':str(cwd),'rc':r.returncode});return r.stdout,r.stderr,r.returncode

def main():
    a=argparse.ArgumentParser();a.add_argument('--repo',type=Path,required=True);a.add_argument('--mode',choices=('old','corrected'),required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--baseline',type=Path);a.add_argument('--baseline-sha256');a=a.parse_args()
    repo=a.repo.resolve();out=a.out.resolve();h=Path(__file__).resolve().parent;need(not out.exists(),'fresh output dir');out.mkdir(parents=True)
    try:
        raw,err,rc=capture(out,'fixture-pins',['sha256sum','-c',h/PINS_FILE],repo);need(rc==0 and not err and raw.count(b': OK\n')==2,'exact fixture pins')
        raw,err,rc=capture(out,'rustc',['rustc','-vV'],repo);need(rc==0 and not err and raw.startswith(b'rustc 1.101.0 '),'actual exact rustc')
        records={}
        for scope in SCOPES:
            for profile in PROFILES:
                n=scope+'-'+profile
                cmd=['cargo','test','--locked','-p','tria-geometry' if scope=='geometry' else 'tria']
                if scope=='facade':cmd+=['--no-default-features','--features','assets']
                if profile=='release':cmd+=['--release']
                r=verify(scope,a.mode,*capture(out,n,cmd+['--test','r70_ply_edges','--','--nocapture','--test-threads=1'],repo));records[n]=r;dump(out/(n+'.receipt.json'),r)
        for scope in SCOPES:need(records[scope+'-debug']['testMarkers']==records[scope+'-release']['testMarkers'],'same-profile deterministic marker rows')
        joined={'classification':'confirmed_guarded_old_ply_edge_gap' if a.mode=='old' else 'corrected_green','profiles':records,'actualPass':sum(r['actualPass'] for r in records.values()),'actualFail':sum(r['actualFail'] for r in records.values()),'allMarkers':sum(r['markerCount'] for r in records.values())}
        if a.mode=='corrected':
            need(a.baseline and a.baseline_sha256 and H(a.baseline.read_bytes())==a.baseline_sha256,'exact immutable actual old receipt');prior=json.loads(a.baseline.read_bytes())
            need(prior['classification']=='confirmed_guarded_old_ply_edge_gap' and (prior['actualPass'],prior['actualFail'],prior['allMarkers'])==(8,8,66),'actual old gate admitted')
            for profile in PROFILES:
                g=records['geometry-'+profile]['reference'];pg=prior['profiles']['geometry-'+profile]['reference'];need(g['prior']==pg['prior'],'retained exact old geometry markers')
                f=records['facade-'+profile]['reference'];pf=prior['profiles']['facade-'+profile]['reference'];need(f['prior']==pf['prior'] and f['baked']==pf['baked'],'retained exact old CPU and GLB independent references')
            joined['oldReceiptSha256']=a.baseline_sha256;joined['priorAndBakedReferencesExact']=True
        dump(out/'joined.json',joined)
    except Exception as e:
        dump(out/'summary.json',{'classification':'inconclusive','reason':str(e),'errorType':type(e).__name__});raise
    else:dump(out/'summary.json',{'classification':joined['classification']})
    finally:dump(out/'manifest.json',{'files':{p.name:M(p.read_bytes()) for p in sorted(out.iterdir()) if p.is_file() and p.name!='manifest.json'}})
if __name__=='__main__':main()
