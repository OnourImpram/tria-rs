#!/usr/bin/env python3
"""Validate genuine old CPU API red, all prior controls and all emitted raw."""
import ast,base64,hashlib,json,math,pathlib,re,struct,sys
import oracle
P=pathlib.Path('scripts/r90-screen-absorption-old');E=pathlib.Path(sys.argv[1])
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def read(n):return (E/n).read_bytes()
def demand(v,msg):
 if not v:raise AssertionError(msg)
def literal(n,b):demand(read(n)==b,n+' literal')
def marker_groups(b,tests,prefix):
 """Real --nocapture prefixes the first marker with the active libtest name.
 Exact per-test order; never filter a malformed/unknown marker to green."""
 lines=b.decode().splitlines();out={};active=None
 want=list(tests);headers=0;finished=0
 for line in lines:
  if not line:continue
  if line==f'running {len(tests)} test'+('s'if len(tests)>1 else ''):
   demand(headers==0 and not out,'libtest unique header');headers+=1;continue
  if line.startswith('test result:'):
   pat=rf'test result: ok\. {len(tests)} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s'
   demand(active is None and len(out)==len(want) and re.fullmatch(pat,line),'libtest strict summary');finished+=1;continue
  demand(headers==1 and finished==0,'libtest content within header/summary')
  if line.startswith('test '):
   m=re.fullmatch(r'test ([a-z0-9_]+) \.\.\. ?(.*)',line)
   demand(m and active is None and len(out)<len(want) and m.group(1)==want[len(out)],'libtest exact ordered test: '+line)
   active=m.group(1);out[active]=[];line=m.group(2)
   if not line:continue
  demand(active is not None,'libtest active test '+line)
  if line=='ok':
   demand(len(out[active])==tests[active],'complete exact per-test markers '+active);active=None;continue
  demand(line.startswith(prefix),'unexpected stdout: '+line)
  out[active].append(line)
 demand(headers==finished==1 and active is None and list(out)==want,'all actual libtest groups');return out
def rgba(x):
 q=ast.literal_eval(x)
 demand(isinstance(q,list)and len(q)==4 and all(type(n)is int and 0<=n<=255 for n in q)and q[3]==255,'exact RGBA packet '+x)
 return q
R='[255, 0, 0, 255]';B='[0, 0, 255, 255]';G='[0, 255, 0, 255]'
LIT=dict(
 r54_bent_scene_color_and_exact_opaque_depth=12,
 r54_normal_incidence_fresnel_preserves_the_transmitted_energy_share=1,
 r54_optical_transmission_does_not_dim_the_reflective_lobe=2,
 r54_reused_framebuffer_has_no_stale_snapshot_and_can_return_to_legacy=5,
 r54_scene_color_replaces_environment_through_and_scales_ambient_diffuse=2,
 r54_unsupported_profiles_and_ordinary_frames_keep_legacy_exact=19)
def r54_check(data):
 x=marker_groups(data,LIT,'R54_')
 vec=r'\[(?:\d{1,3}, ){3}\d{1,3}\]'
 dig=r'rgba=([0-9a-f]{16}) depth=([0-9a-f]{16})'
 glass=[('ortho_bend',49,R),('ortho_reverse',79,B),('ortho_swap',49,B),('ortho_ior_one',64,B),('ortho_thin',64,B),('ortho_exit_blocked',64,B),('ortho_offscreen',64,B),('ortho_center_blocked',64,G),('perspective_bend',59,R),('perspective_reverse',69,B),('perspective_ior_one',64,B),('perspective_thin',64,B)]
 for line,(n,i,c) in zip(x['r54_bent_scene_color_and_exact_opaque_depth'],glass):
  m=re.fullmatch(r'R54_GLASS name='+n+r' source_x='+str(i)+r' source='+re.escape(c)+r' old=('+vec+r') actual='+re.escape(c)+r' wanted='+re.escape(c)+r' depth_exact=true worker_exact=true '+dig+r' active=true',line)
  demand(m is not None and (rgba(m.group(1))==rgba(c))==(n=='ortho_center_blocked'),'exact R54 glass '+line)
 demand(x['r54_normal_incidence_fresnel_preserves_the_transmitted_energy_share']==['R54_FRESNEL old=[0, 0, 237, 255] actual=[0, 0, 250, 255] expected=[0, 0, 250, 255] worker_exact=true depth_exact=true'],'exact R54 Fresnel')
 for e,line in zip(('false','true'),x['r54_optical_transmission_does_not_dim_the_reflective_lobe']):
  m=re.fullmatch(r'R54_REFLECT environment='+e+r' legacy=('+vec+r') expected=('+vec+r') actual=('+vec+r') diff=0 exact_workers=true active=true',line)
  demand(m is not None and rgba(m.group(2))==rgba(m.group(3))!=[0,0,0,255] and rgba(m.group(1))!=rgba(m.group(2)),'exact R54 reflection '+line)
 reuse=x['r54_reused_framebuffer_has_no_stale_snapshot_and_can_return_to_legacy'];hashes=[]
 for line,(n,c) in zip(reuse[:4],(('red',R),('blue',B),('red_again',R),('extreme_ray',B))):
  m=re.fullmatch(r'R54_REUSE name='+n+r' center='+re.escape(c)+r' '+dig+r' exact=true',line);demand(m,'exact R54 reuse '+line);hashes.append(m.groups())
 demand(reuse[-1]=='R54_REUSE name=ordinary_after_opted exact=true' and hashes[0]==hashes[2],'R54 reuse actual literal repeated frame')
 partial=repr(list(oracle.encode((.3125,.125,.0625))[0]))
 for line,(n,c) in zip(x['r54_scene_color_replaces_environment_through_and_scales_ambient_diffuse'],(('partial_tint',partial),('ibl_through',R))):
  m=re.fullmatch(r'R54_ENERGY name='+n+r' old=('+vec+r') desired='+re.escape(c)+r' actual='+re.escape(c)+r' depth_exact=true worker_exact=true active=true',line)
  demand(m is not None and rgba(m.group(1))!=rgba(c),'R54 independent analytic energy '+line)
 fallback=[('no_target','NoOpticalDraw'),('nan_length','InvalidSettings'),('negative_length','InvalidSettings'),('infinite_length','InvalidSettings'),('combined_only','Camera'),('jitter','Camera'),('default_reinhard','Post'),('selected_outline','Post'),('fxaa','Post'),('authored_blend','Material'),('explicit_mask_zero','Material'),('rough','Material'),('metal','Material'),('double_sided','Material'),('legacy_ior','Material'),('two_glass','Scene'),('mixed_blend','Scene'),('unsorted','Scene'),('transparent_clear','Post')]
 for line,(n,c) in zip(x['r54_unsupported_profiles_and_ordinary_frames_keep_legacy_exact'],fallback):
  demand(re.fullmatch(r'R54_FALLBACK name='+n+r' reason='+c+r' '+dig+r' exact=true active=true',line),'R54 fallback '+line)
 return x

expected=json.loads((P/'oracle-expected.json').read_bytes());actual=json.loads(read('pure-oracle.json'))
model=oracle.self_test()
demand(actual==model and set(expected)==set(model),'complete independent frozen analytic model')
for n,row in model.items():
 demand(row.keys()==expected[n].keys() and all(v==expected[n][k] if k!='margin' else (v>.001 and abs(v-expected[n][k])<1e-10)for k,v in row.items()),'literal frozen analytic color/hash model '+n)
# Full 784 complete raw attachments; the frozen oracle checks every chart,
# baked reference, stripe mask and source, reflection/refraction, reuse,
# invalid untouched sentinel and exact across the two profiles/workers.
observed=oracle.verify(E/'primary')
demand(observed['oldRaw']==784 and observed['newRaw']==0 and observed['allActualProfilesWorkersExact'] and observed['analyticModel']==model,'full frozen raw oracle')
# Supplement independent visible old reflection depth and authored opaque
# reference geometry, and neutral/no-optical old backgrounds.
Z=struct.pack('<f',.5)*4096
Z_ref=b''.join(struct.pack('<f',.25 if 16<=x<48 and 16<=y<48 else .5)for y in range(64)for x in range(64))
for p in ('debug','release'):
 for w in (1,4):
  for k in ('direct','ibl'):
   literal(f'primary/{p}/legacy-reflection-{k}-w{w}.depth',Z)
   literal(f'primary/{p}/legacy-reflection-reference-{k}-w{w}.depth',Z_ref)
  for n in ('no-target','hidden-target'):
   literal(f'primary/{p}/legacy-fallback-{n}-w{w}.rgba',bytes([255]*4)*4096)
   literal(f'primary/{p}/legacy-fallback-{n}-w{w}.depth',Z)
expected_legacy=[]
for w in (1,4):
 for c in oracle.CHARTS:
  expected_legacy.append(f"R90_ABSORPTION role=legacy case={c['name']} workers={w} changed={str(model[c['name']]['changed']).lower()} complete=exact")
 for n in ('direct','ibl'):
  expected_legacy.append(f'R90_ABSORPTION role=legacy case=reflection-{n} workers={w} reflection=exact')
 for n,c,_,_ in oracle.STRIPES:
  expected_legacy.append(f'R90_ABSORPTION role=legacy case=stripe-{n} workers={w} source={list(c)} complete=exact')
 for n in oracle.FALLBACKS:
  kind=('NoOpticalDraw' if n in ('no-target','hidden-target')else 'LegacyFallback(Unsupported'+('Camera' if n in ('camera','jitter')else 'Post'if n in ('reinhard','fxaa','clear','selected')else 'Material'if n in ('rough','metal','double','blend','mask','legacy-ior')else 'Scene')+')')
  expected_legacy.append(f'R90_ABSORPTION role=legacy case=fallback-{n} workers={w} status={kind} complete=exact')
 for n in ('red','blue','red-again','ordinary'):
  expected_legacy.append(f'R90_ABSORPTION role=legacy case=reuse-{n} workers={w} complete=exact')
 expected_legacy.append(f'R90_ABSORPTION role=legacy case=invalid-camera workers={w} typed=exact atomic=exact')
expected_legacy.append('R90_ABSORPTION_LEGACY_TERMINAL charts=23 baked=22 reflection=2 stripes=9 fallbacks=17 reuse=4 denial=1 workers=2 raw_buffers=392')
demand(len(expected_legacy)==113,'113 exact intended markers')
commands=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml ']
markers={};errors={}
for p in ('debug','release'):
 mode=' --release' if p=='release'else ''
 cmd='cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml'+mode
 for phase,suffix,rc in (('api',' --test r90_screen_absorption_api --no-run',101),('legacy',' --test r90_screen_absorption_legacy -- r90_legacy_screen_refraction_and_baked_absorption_controls --exact --nocapture --test-threads=1',0),('r54',' --test r54_screen_refraction -- --nocapture --test-threads=1',0)):
  n=p+'/'+phase;commands.append(n+'\t'+cmd+suffix+' ');literal(n+'.exit',f'{rc}\n'.encode())
  if phase=='api':
   e=read(n+'.stderr').decode();o=read(n+'.stdout')
   es=[l for l in e.splitlines()if l.startswith('error')]
   demand(es==['error[E0599]: no method named \x60render_with_screen_refraction_absorption\x60 found for mutable reference \x60&mut SoftwareFramebuffer\x60 in the current scope','error: could not compile \x60tria-render\x60 (test "r90_screen_absorption_api") due to 1 previous error'],'actual sole API absence '+p)
   demand(e.count('crates/tria-render/tests/r90_screen_absorption_api.rs:6:20')==1 and 'render_with_screen_refraction_absorption(frame, ScreenRefractionSettings { ray_length: 1. }, [0.25, 0.5, 1.], 1., 1)' in e and 'test result:'not in e and b'test result:'not in o and b'running 'not in o,'actual source/error/no runtime '+p)
   errors[p]={'stdout':pair(o),'stderr':pair(e.encode()),'exit':101}
  else:
   e=read(n+'.stderr').decode()
   demand(not re.search(r'(?m)^error(?:\[|:)|panicked at|FAILED',e)and e.count('Running tests/')==1 and e.count('Running tests/'+('r90_screen_absorption_legacy.rs' if phase=='legacy'else 'r54_screen_refraction.rs')+' (')==1,'actual selected healthy cargo invocation '+n)
   data=read(n+'.stdout')
   if phase=='legacy':
    actual=marker_groups(data,{'r90_legacy_screen_refraction_and_baked_absorption_controls':113},'R90_ABSORPTION')
    demand(actual['r90_legacy_screen_refraction_and_baked_absorption_controls']==expected_legacy,'actual exact old named markers '+p)
    markers[p]=actual
   else:markers[p].update(r54_check(data))
demand(markers['debug']==markers['release'],'all actual R54/legacy per-test marker bytes across profiles')
literal('commands.txt',('\n'.join(commands)+'\n').encode())
literal('fetch.exit',b'0\n');literal('runner.exit',b'0\n');literal('status-after.txt',b'')
for n in ('helper-pins.sha256','source.sha256','official-source.json'):literal(n,(P/n).read_bytes())
checks=[]
for l in read('helper-pins.sha256').decode().splitlines():
 d,n=l.split('  ',1);demand(d==H(pathlib.Path(n).read_bytes()),'actual owner file '+n);checks.append(n+': OK')
literal('helper-check.txt',('\n'.join(checks)+'\n').encode())
literal('official-source-replay.txt',base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True))
origin=json.loads(read('source-check.json'));host=json.loads(read('host.json'))
demand(origin['baseRows']==341 and origin['canonicalRows']==345 and origin['fixtureRows']==4 and origin['allCurrentGitAndDiskExact'] and origin['priorSourceAllLiteral'] and origin['helper']['commit']==host['GITHUB_SHA'] and origin['canonicalSource']==pair(read('source.sha256')),'exact source receipt')
demand(host['GITHUB_JOB']=='r90-screen-absorption-old' and host['RUNNER_OS']=='Linux' and host['RUNNER_ARCH']=='X64' and int(host['GITHUB_RUN_ID'])>0 and int(host['GITHUB_RUN_ATTEMPT'])>0,'actual runner host')
demand(read('rustc.txt').splitlines()[0].startswith(b'rustc 1.101.0 ')and read('cargo.txt').startswith(b'cargo 1.101.0 '),'actual pinned toolchain')
# No unknown emitted raw, no desired runtime claims. Every pre-finalization
# file in the evidence directory is inventoried, including both red channels.
metadata={'helper-pins.sha256','helper-check.txt','source.sha256','source-check.json','official-source.json','official-source-replay.txt','pure-oracle.json','host.json','rustc.txt','cargo.txt','commands.txt','status-after.txt','runner.exit','verified.json','verify.stderr'}
captured={'fetch.'+s for s in ('exit','stdout','stderr')}|{f'{p}/{phase}.{s}'for p in ('debug','release')for phase in ('api','legacy','r54')for s in ('exit','stdout','stderr')}
raw={'primary/'+n for n in observed['oldRawSha256']}
names={p.relative_to(E).as_posix() for p in E.rglob('*')if p.is_file()}
demand(names==metadata|captured|raw and len(names)==820,'all exact pre-finalization paths')
for path in E.rglob('*'):demand(not path.is_symlink(),'no symlink evidence')
print(json.dumps({'schema':'tria-r90-screen-absorption-old-actual-v1','source':origin,'host':host,'actualOldApiAbsentBoth':True,'actualDesiredNotRun':True,'actualLegacyBoth':True,'r54ActualBoth':True,'observed':observed,'markerGroups':markers,'compilerRed':errors,'commandReceipt':pair(read('commands.txt')),'actualCapturePins':{n:pair(read(n))for n in sorted(captured)},'artifactExpectedMembers':822},sort_keys=True,indent=2))
