#!/usr/bin/env python3
"""R84 corrected OBJ scope, exact old evidence replay + actual current native or shared Web proofs."""
import argparse,base64,gzip,hashlib,io,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
S='scripts/r84-obj-export-corrected/'
GUARD='scripts/verify-r84-obj-export.py'
FIXTURE='packages/tria-web/test/r84-obj-export.test.mjs'
TYPES='packages/tria-web/test/r84-obj-export.types.ts'
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
canon=lambda o:json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
BASE='d47f6d9bacf63c297c522d0e72d538dd67d7a82f';BT='3275c691c041c48e3860846cf98175831ffd4ded';TEST='57328d9d104373bf53cea3f48830eca9db2cde8d';TT='ae159b9e72c07061b1be49dc5975a87134db42ee'
def need(v,msg):
 if not v:raise ValueError(msg)
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
 return d
L=lambda b:json.loads(b,object_pairs_hook=unique)
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def direct(r,rev,n):return git(r,'show',rev+':'+n)
def dump(p,x):
 need(not p.exists(),'never overwrite '+str(p));p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def capture(e,n,cmd,cwd):
 cmd=list(map(str,cmd))
 try:p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,s=p.returncode,p.stdout,p.stderr
 except OSError as ex:rc,b,s=127,b'',str(ex).encode()
 for k,v in [('stdout',b),('stderr',s),('exit',(str(rc)+'\n').encode())]:(e/(n+'.'+k)).write_bytes(v)
 dump(e/(n+'.command.json'),dict(argv=cmd,cwd=str(cwd),exit=rc));return rc,b,s
def read_raw(f,n,fn,*args):
 rc=int(f[n+'.exit']);b=f[n+'.stdout'];s=f[n+'.stderr'];need(f[n+'.exit']==(str(rc)+'\n').encode(),'exact old exit bytes')
 r=fn(b.decode(),s.decode(),rc,*args);row={**r,'stdout':M(b),'stderr':M(s),'exitFile':M(f[n+'.exit'])}
 need(canon(row)==canon(L(f[n+'.receipt.json'])),'exact independent prior raw guard '+n);return r
def source(a,e):
 r=a.repo;p=L((HERE/'source-pins.json').read_bytes());head,ht=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 need((p['base'],p['baseTree'],p['test'],p['testTree'])==(BASE,BT,TEST,TT),'accepted and test identities')
 chain=[(head,ht),(p['normalized'],p['normalizedTree']),(p['preformat'],p['preformatTree']),(TEST,TT),(BASE,BT)]
 for idx,(rev,tree)in enumerate(chain):
  need(re.fullmatch(r'[0-9a-f]{40}',rev) and re.fullmatch(r'[0-9a-f]{40}',tree) and git(r,'rev-parse',rev+'^{tree}').decode().strip()==tree,'exact source tree '+rev)
  if idx+1<len(chain):need(git(r,'show','-s','--format=%P',rev).decode().split()==[chain[idx+1][0]],'exact single-parent corrected lineage')
 for n,v in p['files'].items():
  b=(r/n).read_bytes();need(M(b)==v and b==direct(r,p['normalized'],n)==direct(r,head,n),'exact formatted/current owner source '+n)
 need(M((HERE/'source-pins.json').read_bytes())==M(direct(r,head,S+'source-pins.json')),'exact bound helper input')
 for n in (GUARD,FIXTURE,TYPES,'scripts/r84-obj-export-official.mjs'):need(direct(r,TEST,n)==(r/n).read_bytes(),'unchanged canonical fixture '+n)
 if a.lane=='native':need(not git(r,'status','--porcelain','--untracked-files=all'),'clean native actual helper checkout')
 dump(e/'source-pin.json',dict(head=head,tree=ht,chain=chain,sourcePins=M((HERE/'source-pins.json').read_bytes()),files=p['files'],formatter=p['formatter']))
 return p
def old(e,g):
 raw=(HERE/'prior-old-raw.json.gz.b64').read_bytes();need(M(raw)==dict(bytes=63257,sha256='c557ff3c086495b48da4cc2eb1de2e640c3768942f51820b03ac756b9c2f9070'),'exact retained old actual encoded map')
 z=base64.b64decode(raw.strip(),validate=True);need(M(z)==dict(bytes=47440,sha256='43dc5de8702154a86a0e90c58203d61fae46d356f21739d08ef208e654daf6fc'),'exact old map compressed')
 data=gzip.decompress(z);need(M(data)==dict(bytes=242014,sha256='e73d6acdf66c3a075a17b0521ac01e41889d9e1267255fc4b2b7ef721e4a8e48'),'exact retained old raw map')
 m=L(data);need(m['origin']==dict(run='52246424708',helper='6c6f65b38b27cff053f2cc9de5e48e0f82725adb',tree='d390780a1c323b1718f8f584c777a2a0c2769f36',canonical=TEST,base=BASE,independentFullReceipt=dict(bytes=113643,sha256='cf50df15b91c9187c9a3ca6e3ccb9d7bde74957f7793dc6b9683b1d25649ff98')),'exact admitted actual old origin')
 ret={}
 for name,nart,oc,oh,cc,nsel in (
  ('native','18031130375',39761,'2290201ba91aaa9550f2c24777121dbbae3cd790fc636ca96cb45d53d0cf0528',77,58),
  ('node','18029343248',39348,'b87e116962fd7accd9b63b351bccc71c26db0f1ba4342658d95df8daa2353d8f',62,40),
  ('official','18030176454',6632,'827bf53432a530e25ad1494215fb0ab390934d6e1012a1426fb5b9d6b0a2f2d1',16,12)):
  row=m['lanes'][name];need(row['artifact']==nart and row['original']==dict(bytes=oc,sha256=oh) and len(row['actualCompleteMemberMap'])==cc and len(row['selectedExactRaw'])==nsel and row['proofLog']['rootGuardVerified'] and row['proofLog']['uploadVerified'],'actual immutable old source artifact origin')
  f={}
  for n,v in row['selectedExactRaw'].items():
   b=base64.b64decode(v['base64'],validate=True);need(M(b)=={k:v[k]for k in ('bytes','sha256')}==row['actualCompleteMemberMap'][n],'prior raw member '+n);f[n]=b
  need(L(f['summary.json'])==dict(classification='confirmed_guarded_red'if name!='official'else'official_r188_actual_obj_identity_subset',lane=name,failedGuards=[]),'exact admitted old scope summary')
  need(L(f['wire-oracle.json'])==g['cap_oracle'](),'old full literal wire gold')
  ret[name]=f
 for profile in ('debug','release'):
  read_raw(ret['native'],'native-'+profile+'-missing',g['native_missing'])
  read_raw(ret['native'],'native-'+profile+'-healthy',g['native'],'old')
 q={n:read_raw(ret['node'],n,g['web'],'old')for n in ('source','installed')}
 need(q['source']['markers']==q['installed']['markers'],'entire literal source+installed prior old witnesses')
 for scope in ('source','installed'):
  for mode in ('Bundler','NodeNext'):read_raw(ret['node'],scope+'-type-'+mode,g['types'],'old')
 off=read_raw(ret['official'],'official',g['official'])
 need(len(off['results'])==3,'genuine prior r188 valid identity subset')
 dump(e/'old-replay.json',dict(allExact=True,origin=m['origin'],oldMap=M(raw),nativeOld= L(ret['native']['native-join.json']),nodeOld=L(ret['node']['node-join.json']),officialOld=L(ret['official']['official-join.json']),officialActualRows=off['results']))
 return ret,m
def native(a,e,g,ret,m):
 w=a.repo
 for n,cmd,prefix in (('rustc',['rustc','-vV'],b'rustc 1.101.0 '),('cargo',['cargo','--version'],b'cargo 1.101.0 ')):
  rc,b,s=capture(e,n,cmd,w);need(rc==0 and b.startswith(prefix)and not s,'exact actual native tool')
 prior=L(ret['native']['native-join.json'])['semantics']
 prefixes={'r76_position_range_native_':'R76_POSITION_RANGE_NATIVE ','r77_ply_export_native_':'R77_PLY_EXPORT_NATIVE ','r81_stl_export_native_':'R81_STL_EXPORT_NATIVE ','r62':'R62 '}
 previous=None;records={}
 for profile in ('debug','release'):
  cmd=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features','--features','assets']+(['--release']if profile=='release'else[])
  n='native-'+profile+'-corrected';rc,b,s=capture(e,n,cmd+['r84_obj_export_native_','--','--show-output','--test-threads=1'],w)
  row=g['native'](b.decode(),s.decode(),rc,'corrected');dump(e/(n+'.receipt.json'),dict(**row,stdout=M(b),stderr=M(s),exitFile=M((e/(n+'.exit')).read_bytes())))
  currentHealthy={k:row['markers'][k]for k in ('healthy-wire','healthy-scene')}
  need(row['passed']==5 and currentHealthy==prior['healthy']['markers'],'current 5 passing; exact retained old native healthy wire and scene')
  compare=dict(current=prior['healthy'],corrected=row)
  for filt in ('r76_position_range_native_','r77_ply_export_native_','r81_stl_export_native_','r62'):
   n=profile+'-'+('r62_obj_raw_export'if filt=='r62'else filt.rstrip('_'))
   priorFiles=ret['native'];ptext=priorFiles[n+'.stdout'].decode()
   def raw_sem(text):return dict(names=re.findall(r'(?m)^test (.+) \.\.\. ok$',text),markers=[x for x in text.splitlines()if x.startswith(prefixes[filt])],passed=len(re.findall(r'(?m)^test (.+) \.\.\. ok$',text)))
   oldSem=raw_sem(ptext);need(int(priorFiles[n+'.exit'])==0 and oldSem==prior[filt] and L(priorFiles[n+'.receipt.json'])==dict(semantic=oldSem,stdout=M(priorFiles[n+'.stdout']),stderr=M(priorFiles[n+'.stderr']),exit=0),'exact actual prior retained raw '+n)
   cc=cmd+[filt,'--','--show-output','--test-threads=1']if filt!='r62'else ['cargo','test','--locked','-p','tria-geometry','--all-features','--test','r62_obj_raw_export']+(['--release']if profile=='release'else[])+['--','--show-output','--test-threads=1']
   rc,b,s=capture(e,n,cc,w);now=raw_sem(b.decode())
   need(rc==0 and not re.search(r'(?m)^error',s.decode()) and now==oldSem and re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;',b.decode())==[str(oldSem['passed'])],'actual retained current target exact old '+filt)
   dump(e/(n+'.receipt.json'),dict(semantic=now,stdout=M(b),stderr=M(s),exit=0));compare[filt]=now
  sem={k:v for k,v in compare.items()if k!='corrected'};sem['corrected']={k:row[k]for k in ('passed','names','markers')}
  if previous is not None:need(sem==previous,'both actual corrected profiles full semantic equality')
  else:previous=sem
  records[profile]=compare
 need(not git(w,'status','--porcelain','--untracked-files=all'),'native source unmodified')
 dump(e/'native-join.json',dict(allExact=True,allFiveCurrentEach=True,retainedHealthyEach=2,priorNativeEach=17,oldActualReceipt=m['origin']['independentFullReceipt'],strictRawOldReplay=True,profiles=records))
def web(a,e,g,ret,m):
 w=a.repo;E=a.shared
 paths={k:E/n for k,n in [('sdkLog','sdk.log'),('consumerLog','npm-consumer.log'),('archive','npm/tria-rs-web-1.0.0.tgz'),('report','npm/web-package-report.json'),('emission','sdk-emission.json')]}
 need((E/'sdk.exit').read_bytes()==b'0\n' and (E/'npm-consumer.exit').read_bytes()==b'0\n','actual single shared producer source/consumer pass')
 log=paths['sdkLog'].read_text();packed=paths['consumerLog'].read_text();report=L(paths['report'].read_bytes());em=L(paths['emission'].read_bytes())
 expectedTitles=[entry+': R84 '+title for entry in g['ENTRIES'] for title in g['TITLES']]
 sourceMarkers=g['marker_json'](log,'R84_OBJ_WEB')
 need(len(sourceMarkers)==8 and all(len(re.findall(r'(?m)^[ \t]*✔[ \t]+'+re.escape(n)+r'[ \t]+\([^\n]+\)[ \t]*$',log))==1 for n in expectedTitles),'actual source spec eight named passing cases')
 starts=list(re.finditer(r'(?m)^TAP version 13$',packed));found=[]
 for j,s in enumerate(starts):
  candidate=packed[s.start():starts[j+1].start()if j+1<len(starts)else len(packed)]
  if '# R84_OBJ_WEB 'in candidate:
   end=re.search(r'(?m)^# duration_ms [^\n]+$',candidate)
   need(end is not None,'actual packed TAP end');found.append(candidate[:end.end()]+'\n')
 need(len(found)==1,'one actual canonical packed focused TAP block')
 tap=found[0];(e/'canonical-installed.tap').write_text(tap)
 packedRow=g['web'](tap,'',0,'corrected')
 need(packedRow['markers']==sourceMarkers,'exact actual full source and installed all8 markers')
 oldRows=L(ret['node']['node-join.json'])['markers'];need(all(r['gold']==oldRows[i]['gold']for i,r in enumerate(sourceMarkers)) and [sourceMarkers[i]for i in (0,4)]==[oldRows[i]for i in (0,4)],'exact retained old source+installed entire gold and healthy rows')
 witness=report['objExportWitness']
 want=dict(sourceFixtureSha256='11e3be091dea2d97b7dc1ed03e3c63ea82f2bee9fb807c4950b76f8fb19e6ac7',installedFixtureSha256='aea77e951d2edfb4f6187efb28ad2101869d653c8359c22bd40d01e40f2f1805',literalReplacements=6,inverseExact=True,tests=8,cases=sourceMarkers,ownedLocalUtf8Obj=True,completeFileCap=8388608,storedVertexCap=250000,indexItemCap=750000,noMutation=True,invalidJsAndDisposedRawCalls=0,retainedOldReferenceExact=True,types=dict(fixtureSha256=H((w/TYPES).read_bytes()),resolutions=['Bundler','NodeNext']))
 need(witness==want and all(packed.count('Packed strict declarations passed: '+n)==1 for n in ('Bundler','NodeNext')),'actual canonical witness all fields + installed both strict mode log')
 tar=paths['archive'].read_bytes();files={}
 with tarfile.open(fileobj=io.BytesIO(tar),mode='r:gz')as t:
  for x in t:
   n=x.name.removeprefix('package/');need(x.isfile() and x.name.startswith('package/') and not PurePosixPath(n).is_absolute() and '\\'not in n and all(v not in ('','.','..')for v in n.split('/')) and n.casefold() not in {k.casefold()for k in files},'ordinary canonical safe package member')
   b=t.extractfile(x).read();need(len(b)==x.size,'actual complete package member');files[n]=b
 need(len(files)==70 and report['archiveSha256']==H(tar) and report['archiveBytes']==len(tar) and report['files']==[dict(path=n,**M(b))for n,b in sorted(files.items())],'actual canonical package all70')
 need(len([n for n in report if n.endswith('Witness')])==56 and len([v for n,v in report.items()if n.endswith('Witness')and 'types'in v])==47,'complete current witness/type totals')
 for n,b in files.items():
  if n.startswith('dist/'):need(em['outputHashes'][n]==H(b),'actual emitted package output '+n)
  else:need((w/'packages/tria-web'/n).read_bytes()==b,'current literal package source/compiled output '+n)
 tsc=w/'packages/tria-web/node_modules/typescript/bin/tsc'
 rc,b,s=capture(e,'typescript-version',['node',tsc,'--version'],w);need(rc==0 and b==b'Version 6.0.2\n'and not s,'same actual producer locked compiler')
 scopes={}
 for mode,res in [('ESNext','Bundler'),('NodeNext','NodeNext')]:
  n='source-type-'+res;cfg=dict(compilerOptions=dict(target='ES2022',module=mode,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=['ES2022','DOM'],allowImportingTsExtensions=True,paths={'@tria-rs/web/gpu':[str(w/'packages/tria-web/src/gpu.ts')],'@tria-rs/web':[str(w/'packages/tria-web/src/index.ts')]}),files=[str(w/TYPES)])
  f=e/(n+'.json');dump(f,cfg);rc,b,s=capture(e,n,['node',tsc,'--project',f,'--pretty','false'],w);row=g['types'](b.decode(),s.decode(),rc,'corrected')
  scopes[res]=dict(**row,stdout=M(b),stderr=M(s),exitFile=M((e/(n+'.exit')).read_bytes()));dump(e/(n+'.receipt.json'),scopes[res])
 dump(e/'obj-export-join.json',dict(allExact=True,all8Cases=True,priorExactControls=True,canonicalWitness=witness,sourceMarkers=sourceMarkers,installedMarkers=packedRow['markers'],strictModes=['Bundler','NodeNext'],sourceStrict=scopes,installedStrict=witness['types'],oldActualReceipt=m['origin']['independentFullReceipt'],**{k:M(p.read_bytes())for k,p in paths.items()},canonicalInstalledTap=M(tap.encode()),oneSharedProducer=True,packageMembers=70))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('repo','out','shared'):p.add_argument('--'+n,type=Path,required=n!='shared')
 p.add_argument('--lane',choices=('native','web'),required=True);a=p.parse_args()
 for n in ('repo','out','shared'):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists() and (a.lane=='web' or not a.out.is_relative_to(a.repo)),'new scoped output only')
 a.out.mkdir(parents=True);rc=1
 try:
  source(a,a.out);g={'__name__':'pure'};exec(compile((a.repo/GUARD).read_bytes(),GUARD,'exec'),g);ret,m=old(a.out,g)
  globals()[a.lane](a,a.out,g,ret,m)
  dump(a.out/'summary.json',dict(classification='no_gap_observed',lane=a.lane,failedGuards=[]));rc=0
 except Exception as ex:dump(a.out/'summary.json',dict(classification='inconclusive',lane=a.lane,errorType=type(ex).__name__,error=str(ex)))
 finally:dump(a.out/'manifest.json',dict(scope='R84 current corrected bounded OBJ actual, prior complete raw replay',files={q.relative_to(a.out).as_posix():M(q.read_bytes())for q in sorted(a.out.rglob('*'))if q.is_file() and not q.is_symlink()}))
 print((a.out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
