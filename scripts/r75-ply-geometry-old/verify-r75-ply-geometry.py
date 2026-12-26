#!/usr/bin/env python3
"""Strict R75 ordinary PLY native, Node, declaration and genuine r188 classifiers.
Pure synthetic checks are not native, Web or upstream runtime evidence.
"""
import argparse,hashlib,json,re
from pathlib import Path
ENTRIES=('CPU','GPU-capable CPU')
TITLES=('R75 retained STL, existing Gaussian PLY and baked ordinary geometry',
        'R75 ordinary PLY all encodings and explicit geometry modes',
        'R75 bounded PLY malformed input and exact transport atomicity',
        'R75 exact views, independent geometry edits, release and disposal')
SENTINEL='R75_PLY_GEOMETRY_REQUIRED'
CONTROLS=('r75_ply_native_existing_formats_and_seams','r75_ply_native_existing_cpu_and_distinct_splats_stl')
RAW=('r75_ply_raw_formats_ownership_and_full_cpu','r75_ply_raw_caps_and_atomic_denials')
BUDGET=('r75_ply_bounded_exact_tiny_profile_and_each_preflight','r75_ply_bounded_checks_both_seam_expansions','r75_ply_bounded_default_web_profile_pinned')
CONTROL_MARK='R75_PLY_NATIVE control=formats alias_forms=9 canonical=1 combined_seam_vertices=6 seam_indices=6 malformed=5 exact=true'
DENIAL_MARK='R75_PLY_NATIVE corrected=denials malformed=5 early_caps=7 bytes_exact=8388608 one_over=true atomic=true no_id_consumed=true'
BUDGET_MARKS=(
 'R75_PLY_BUDGET case=triangle exact_header=true scalar_reads=13 indices=3 vertices=3 ten_boundaries=true legacy_equal=true',
 'R75_PLY_BUDGET case=seams source=4 final=6 scalar_reads=54 indices=6 uv_and_color_caps=true legacy_equal=true',
 'R75_PLY_BUDGET case=default source_bytes=8388608 header_bytes=65536 elements=64 properties=512 records=1000000 source_vertices=250000 scalar_items=4000000 indices=750000 final_vertices=500000 polygon_corners=1024')
def need(b,m):
 if not b:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(items):
 d={}
 for k,v in items:need(k not in d,'duplicate JSON field');d[k]=v
 return d
def parse(raw):return json.loads(raw,object_pairs_hook=unique)
def hexsha(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def result(raw,rc,classification,**extra):return dict(classification=classification,rc=rc,rawBytes=len(raw),rawSha256=sha(raw),**extra)
def native_compile(raw,err,rc,kind):
 need(rc==101,'actual missing API Cargo exit');rows=[parse(s) for s in raw.decode().splitlines()]
 need(rows and rows[-1]=={'reason':'build-finished','success':False},'exact build failure terminal')
 errors=[r['message'] for r in rows if r.get('reason')=='compiler-message' and r['message']['level']=='error']
 coded=[m for m in errors if m['code'] is not None];extra=[m for m in errors if m['code'] is None]
 need(len(coded)==1,'exact single coded missing API diagnostic')
 need(not extra or len(extra)==1 and extra[0]['message'] in ('aborting due to 1 previous error','aborting due to previous error'),'no unrelated uncoded errors')
 m=coded[0];spans=[s for s in m['spans'] if s['is_primary']];need(bool(spans),'primary missing API span')
 if kind=='raw-compile':
  code='E0599';line=8;suffix='src/geometry/r75_ply_import_tests.rs';crate='tria-wasm'
  need(len(spans)==1 and 'no method named `import_ply`' in m['message'] and 'TriaEngine' in m['message'],'only missing import_ply method')
 else:
  code='E0432';line=2;suffix='tests/r75_ply_bounded.rs';crate='tria-geometry'
  need(len(spans) in (1,2) and m['message'].startswith('unresolved import') and '`tria_geometry::PlyImportLimits`' in m['message'] and '`tria_geometry::parse_ply_with_limits`' in m['message'],'only two missing bounded parser imports')
 need(m['code']['code']==code and all(q['line_start']==q['line_end']==line and q['file_name'].replace('\\','/').endswith(suffix) for q in spans),'exact diagnostic code/source line')
 e=err.decode();need('could not compile `'+crate+'`' in e and not re.search(r'^error(?!: could not compile)',e,re.M),'no unrelated Cargo stderr')
 return result(raw,rc,'confirmed_guarded_red',diagnostics=[dict(code=code,line=line,file=spans[0]['file_name'],message=m['message'])])
def native_host(raw,err,rc,mode,kind,prior=None):
 need(rc==0 and not re.search(r'(?m)^error(?:\[|:)',err.decode()),'actual native positive exit');s=raw.decode()
 names=BUDGET if kind=='budget-host' else CONTROLS if mode=='old' else CONTROLS+RAW
 need(re.findall(r'^running (\d+) tests?$',s,re.M)==[str(len(names))],'exact intended running count')
 got=re.findall(r'^test (\S+) \.\.\. ok$',s,re.M)
 need(sorted(n.split('::')[-1] for n in got)==sorted(names),'exact actual named tests')
 need(re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',s,re.M)==[str(len(names))],'exact native complete terminal')
 markers=re.findall(r'^R75_PLY_(?:NATIVE|BUDGET) [^\n]+$',s,re.M)
 if kind=='budget-host':
  need(mode=='corrected' and sorted(markers)==sorted(BUDGET_MARKS),'all exact bounded-parser witnesses');controls=[]
 else:
  cpu=next((x for x in markers if x.startswith('R75_PLY_NATIVE control=cpu ')),'')
  m=re.fullmatch(r'R75_PLY_NATIVE control=cpu rgba=([0-9a-f]{16}) depth_count=(\d+) glb_bytes=(\d+) stl=true gaussian=true separate=true',cpu)
  need(m and int(m[2])>400 and int(m[3])>500,'actual nonvacuous CPU/depth/GLB and retained native STL/Gaussian');controls=sorted([CONTROL_MARK,cpu]);want=list(controls)
  if mode=='corrected':
   want += [DENIAL_MARK,f'R75_PLY_NATIVE corrected=adoption forms=10 owned=true independent=true full_cpu=true glb=true rgba={m[1]} depth_count={m[2]} glb_bytes={m[3]}']
   need(prior and prior['classification']=='old_healthy_control' and prior['controls']==controls,'actual immutable old native controls exact')
  need(sorted(markers)==sorted(want),'complete native marker inventory')
 return result(raw,rc,'old_healthy_control' if mode=='old' else 'no_gap_observed',namedTests=list(names),passed=len(names),controls=controls,markers=sorted(markers))
def node(raw,err,rc,mode,oracle,prior=None):
 need(not err,'no unexpected Node stderr');s=raw.decode();lines=s.splitlines();red=mode=='old';positive=2 if red else 8
 need(rc==(1 if red else 0) and lines[0]=='TAP version 13' and lines.count('1..8')==1,'exact Node TAP span and exit')
 for k,v in (('tests',8),('suites',0),('pass',positive),('fail',8-positive),('cancelled',0),('skipped',0),('todo',0)):
  need(re.findall(r'^# '+k+r' (\d+)$',s,re.M)==[str(v)],'exact actual TAP '+k)
 want=[('not ok' if red and j else 'ok',str(i*4+j+1),f'{entry}: {title}') for i,entry in enumerate(ENTRIES) for j,title in enumerate(TITLES)]
 need(re.findall(r'^(ok|not ok) (\d+) - (.+)$',s,re.M)==want,'exact case names/order')
 blocks=re.findall(r'^not ok [^\n]+\n(.*?^  \.\.\.$)',s,re.M|re.S);need(len(blocks)==8-positive,'exact failure inventory')
 for b in blocks:
  l=b.splitlines();need(l.count("  failureType: 'testCodeFailure'")==l.count("  code: 'ERR_ASSERTION'")==l.count("  name: 'AssertionError'")==1 and [x for x in l if x.startswith('  error:')]==["  error: '"+SENTINEL+"'"],'sole deliberate absent API sentinel')
 rows=[parse(x.removeprefix('# R75_PLY_WEB ')) for x in lines if x.startswith('# R75_PLY_WEB ')];need(len(rows)==8,'exact all8 marker records')
 controls=[]
 for i,entry in enumerate(ENTRIES):
  c,ad,d,l=rows[4*i:4*i+4];need(c==dict(entry=entry,case='control',wire=oracle['wireMarker'],rgba=c.get('rgba'),glb=c.get('glb'),stl=True,gaussian=True,separate=True) and hexsha(c['rgba']) and hexsha(c['glb']),'exact old/new valid existing geometry and STL/Gaussian control');controls.append(c)
  if red:
   for r,k in zip((ad,d,l),('adopt','denials','lifetime')):
    need(r==dict(entry=entry,case=k+'-absent',types=['undefined','undefined'],atomic=True,wire=oracle['wireMarker'][0][3]),'exact missing API '+entry+' '+k)
  else:
   cases=ad.get('cases');seam=ad.get('seam');need(ad==dict(entry=entry,case='adopt',forms=11,cases=cases,seam=seam,noImplicitScene=True,owned=True,fetches=0) and isinstance(cases,list) and len(cases)==3,'exact adoption form/topology group')
   for r,k,n in zip(cases,('triangles','lines','points'),(3,8,3)):
    need(r==dict(mode=k,vertices=3,indices=n,rgba=r.get('rgba'),glb=r.get('glb'),glbBytes=r.get('glbBytes')) and hexsha(r['rgba']) and hexsha(r['glb']) and type(r['glbBytes']) is int and r['glbBytes']>500,'actual full RGBA/GLB baked/public/raw equality '+k)
   need((cases[0]['rgba'],cases[0]['glb'])==(c['rgba'],c['glb']),'actual retained baked triangle exact')
   need(isinstance(seam,dict) and seam==dict(vertices=6,indices=6,rgba=seam.get('rgba'),glb=seam.get('glb'),glbBytes=seam.get('glbBytes')) and hexsha(seam['rgba']) and hexsha(seam['glb']) and type(seam['glbBytes']) is int and seam['glbBytes']>500,'actual exact two-phase seam CPU/GLB')
   need(d==dict(entry=entry,case='denials',invalidJs=6,invalidJsRawCalls=0,malformed=5,earlyCaps=7,atomic=True,noIdConsumed=True,afterValid=True),'exact malformed/atomic controls')
   need(l==dict(entry=entry,case='lifetime',crossRealm=True,view=True,owned=True,independent=True,retired=True,disposedRawCalls=0),'exact ownership/view/lifetime controls')
 if not red:need(prior and prior['classification']=='confirmed_guarded_red' and prior['controls']==controls,'admitted old source/install controls exact')
 return result(raw,rc,'confirmed_guarded_red' if red else 'no_gap_observed',tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=rows)
def types(raw,err,rc,mode):
 need(not err,'no TS stderr')
 if mode=='corrected':need(rc==0 and raw==b'','actual corrected strict TS');return result(raw,rc,'no_gap_observed',diagnostics=[])
 need(rc in (1,2),'actual old TS failure');pat=re.compile(r'(?:.*[/\\])?r75-ply-geometry\.types\.ts\((\d+),(\d+)\): error TS(\d+): (.+)');m=[pat.fullmatch(x) for x in raw.decode().splitlines()]
 need(len(m)==2 and all(m),'exact two intended TS diagnostics');got=sorted((int(x[1]),int(x[2]),x[3],x[4]) for x in m)
 for (ln,col),row in zip(((5,36),(6,37)),got):
  need(row[:2]==(ln,col) and row[2:] in (('2339',"Property 'fromPly' does not exist on type 'Geometries'."),('2551',"Property 'fromPly' does not exist on type 'Geometries'. Did you mean 'fromStl'?")), 'sole missing method diagnostic')
 return result(raw,rc,'confirmed_guarded_red',diagnostics=[dict(line=l,column=c,code='TS'+n,message=m) for l,c,n,m in got])
def upstream(raw,oracle,oracle_bytes):
 d=parse(raw);need(d['classification']=='actual_official_r188_original_PLY_valid_streams' and d['revision']=='188' and d['oracleSha256']==sha(oracle_bytes),'exact r188 reference provenance')
 want=[]
 for c in oracle['cases']:
  if c['mode']=='lines' or c['encoding']=='seam':continue
  want.append(dict(encoding=c['encoding'],mode=c['mode'],source=c['sha256'],positions=sum(oracle['positions'],[]),normals=sum(oracle['normals'],[]),rawUV=sum(oracle['rawUV'],[]),rgb=[v[:3] for v in oracle['rgba']],indices=oracle['triangleIndices'] if c['mode']=='triangles' else None))
 need(len(want)==7 and d['rows']==want and d['scope']=='valid ordered triangle and point positions, authored normals, raw UV and RGB endpoints only; no edge/seam/alpha/malformed/renderer parity','exact independent seven r188 stream results')
 return result(raw,0,'official_reference_exact',rows=len(want),witnesses=want)
def synthetic(oracle):
 rows=[]
 for e in ENTRIES:
  rows.append(dict(entry=e,case='control',wire=oracle['wireMarker'],rgba='1'*64,glb='2'*64,stl=True,gaussian=True,separate=True));rows.extend(dict(entry=e,case=k+'-absent',types=['undefined','undefined'],atomic=True,wire=oracle['wireMarker'][0][3]) for k in ('adopt','denials','lifetime'))
 ls=['TAP version 13']
 for i,r in enumerate(rows):
  title=f'{ENTRIES[i//4]}: {TITLES[i%4]}';ls+=['# R75_PLY_WEB '+json.dumps(r),f"{'ok' if i%4==0 else 'not ok'} {i+1} - {title}"]
  if i%4:ls+=['  ---',"  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'",'  ...']
 raw=('\n'.join(ls+['1..8','# tests 8','# suites 0','# pass 2','# fail 6','# cancelled 0','# skipped 0','# todo 0'])+'\n').encode();old=node(raw,b'',1,'old',oracle);need(len(old['controls'])==2,'pure old controls')
 desired=[]
 for e,c in zip(ENTRIES,old['controls']):
  desired += [c,dict(entry=e,case='adopt',forms=11,cases=[dict(mode=k,vertices=3,indices=n,rgba='1'*64,glb='2'*64,glbBytes=1000) for k,n in (('triangles',3),('lines',8),('points',3))],seam=dict(vertices=6,indices=6,rgba='3'*64,glb='4'*64,glbBytes=1200),noImplicitScene=True,owned=True,fetches=0),dict(entry=e,case='denials',invalidJs=6,invalidJsRawCalls=0,malformed=5,earlyCaps=7,atomic=True,noIdConsumed=True,afterValid=True),dict(entry=e,case='lifetime',crossRealm=True,view=True,owned=True,independent=True,retired=True,disposedRawCalls=0)]
 lines=['TAP version 13'];
 for i,r in enumerate(desired):lines+=['# R75_PLY_WEB '+json.dumps(r),f'ok {i+1} - {ENTRIES[i//4]}: {TITLES[i%4]}']
 good=('\n'.join(lines+['1..8','# tests 8','# suites 0','# pass 8','# fail 0','# cancelled 0','# skipped 0','# todo 0'])+'\n').encode();node(good,b'',0,'corrected',oracle,old)
 def reject(fn):
  try:fn()
  except (ValueError,KeyError):return
  raise AssertionError('malformed evidence admitted')
 for bad,rc in ((raw.replace(SENTINEL.encode(),b'setup failure'),1),(raw.replace(b'"atomic": true',b'"atomic": false'),1),(raw,0),(raw.replace(b'# tests 8',b'# tests 7'),1)):
  reject(lambda:node(bad,b'',rc,'old',oracle))
 reject(lambda:node(good.replace(b'"earlyCaps": 7',b'"earlyCaps": 6'),b'',0,'corrected',oracle,old));reject(lambda:node(good.replace(b'"glbBytes": 1000',b'"glbBytes": 2'),b'',0,'corrected',oracle,old));reject(lambda:node(good,b'',0,'corrected',oracle,{**old,'controls':[]}))
 ts=("r75-ply-geometry.types.ts(5,36): error TS2551: Property 'fromPly' does not exist on type 'Geometries'. Did you mean 'fromStl'?\n"+"r75-ply-geometry.types.ts(6,37): error TS2339: Property 'fromPly' does not exist on type 'Geometries'.\n").encode();types(ts,b'',2,'old');reject(lambda:types(ts.replace(b'TS2339',b'TS2307'),b'',2,'old'))
 def cargo(kind):
  code='E0599' if kind=='raw-compile' else 'E0432';line=8 if kind=='raw-compile' else 2;suffix='src/geometry/r75_ply_import_tests.rs' if kind=='raw-compile' else 'tests/r75_ply_bounded.rs';msg='no method named `import_ply` found for mutable reference `&mut TriaEngine`' if kind=='raw-compile' else 'unresolved imports `tria_geometry::PlyImportLimits`, `tria_geometry::parse_ply_with_limits`';crate='tria-wasm' if kind=='raw-compile' else 'tria-geometry'
  b=(json.dumps(dict(reason='compiler-message',message=dict(level='error',code=dict(code=code),message=msg,spans=[dict(is_primary=True,line_start=line,line_end=line,file_name=suffix)])))+'\n'+json.dumps(dict(reason='build-finished',success=False))+'\n').encode();e=f'error: could not compile `{crate}`\n'.encode();native_compile(b,e,101,kind);reject(lambda:native_compile(b.replace(code.encode(),b'E0308'),e,101,kind))
 for k in ('raw-compile','budget-compile'):cargo(k)
 cp='R75_PLY_NATIVE control=cpu rgba=0123456789abcdef depth_count=500 glb_bytes=1000 stl=true gaussian=true separate=true';ad='R75_PLY_NATIVE corrected=adoption forms=10 owned=true independent=true full_cpu=true glb=true rgba=0123456789abcdef depth_count=500 glb_bytes=1000'
 def host(names,marks):return ('running '+str(len(names))+' tests\n'+'\n'.join('test x::'+x+' ... ok' for x in names)+'\n'+'\n'.join(marks)+f'\ntest result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.1s\n').encode()
 n=native_host(host(CONTROLS,[cp,CONTROL_MARK]),b'',0,'old','raw-host');g=host(CONTROLS+RAW,[cp,CONTROL_MARK,ad,DENIAL_MARK]);native_host(g,b'',0,'corrected','raw-host',n);reject(lambda:native_host(g.replace(b'depth_count=500 glb_bytes=1000\n',b'depth_count=501 glb_bytes=1000\n'),b'',0,'corrected','raw-host',n));q=host(BUDGET,BUDGET_MARKS);native_host(q,b'',0,'corrected','budget-host');reject(lambda:native_host(q.replace(b'scalar_reads=54',b'scalar_reads=55'),b'',0,'corrected','budget-host'))
 print('R75 pure synthetic old/corrected classifiers accepted only exact intended cases and rejected 12 malformed controls; no actual runtime.')
def main():
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--kind',choices=('node','types','raw-compile','budget-compile','raw-host','budget-host','r188'));p.add_argument('--mode',choices=('old','corrected'));p.add_argument('--oracle',type=Path,required=True);p.add_argument('--stdout',type=Path);p.add_argument('--stderr',type=Path);p.add_argument('--exit',type=Path);p.add_argument('--prior',type=Path);p.add_argument('--out',type=Path);a=p.parse_args();ob=a.oracle.read_bytes();o=parse(ob);need(o['classification']=='pure_R75_original_PLY_wire_and_analytic_controls' and len(o['cases'])==11,'exact independent wire oracle')
 if a.self_test:synthetic(o);return
 raw=a.stdout.read_bytes();err=a.stderr.read_bytes();x=a.exit.read_bytes();rc=int(x);need(x==f'{rc}\n'.encode(),'exact exit wire');prior=parse(a.prior.read_bytes()) if a.prior else None
 if a.kind=='node':v=node(raw,err,rc,a.mode,o,prior)
 elif a.kind=='types':v=types(raw,err,rc,a.mode)
 elif a.kind in ('raw-compile','budget-compile'):need(a.mode=='old','old compile-only');v=native_compile(raw,err,rc,a.kind)
 elif a.kind=='r188':need(rc==0 and not err,'actual r188 success/no diagnostics');v=upstream(raw,o,ob)
 else:v=native_host(raw,err,rc,a.mode,a.kind,prior)
 v.update(stderrBytes=len(err),stderrSha256=sha(err),exitSha256=sha(x),oracleSha256=sha(ob));a.out.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
