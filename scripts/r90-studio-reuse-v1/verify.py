#!/usr/bin/env python3
"""R90 V2 exact reuse of the successful actual V1 Studio scope, never a new observation."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1,file_digest
import argparse,base64,gzip,io,json,os,re,subprocess,sys
D='scripts/r90-studio-reuse-v1'
RECEIPT=D+'/prior-studio-independent.actual.json'
PINS=D+'/source-pins.json'
SHARED='scripts/r90-fresh-host/prior-r90-fresh-v1-independent.json'
V1='76c710779c18ab2c6422e6368e3d9e380597da2f'
V1T='01f1acd021a6e6d751300c27456b980d553e7eff'
V2='b921fd80078fe1f8eb82c0196ef716a29b90aa92'
V2T='443f71d2e42a141b226c91870d873a9508d6c25c'
PRIOR_HELPER='8cb423456eae79362e814c782fbbfd5aeda883d3'
PRIOR_TREE='7af8ff428871af5f905c388bb1c5259cc269c326'
PRIOR_ORIGINAL={'bytes':7988090,'sha256':'7e8c72293620246b05f3d40923d4a63f89345da5a5384437d3510502f37fca9f'}
PRIOR_INDEPENDENT={'bytes':192036,'sha256':'126b9b15cd0c649443a515228e03a49915e2b3b565fe802c21bfc017691d4de3'}
PRIOR_LOG={'bytes':2661171,'sha256':'91be8142dfcd424d1df8561f0a7ad3b3944014e55a2937e68554eb2b3fa717cd'}
STRICT_NAMES={'studio-check-commands.txt'}|{n+s for n in ('studio-fmt','studio-clippy','studio-wasm-clippy')for s in ('.log','.exit','-tee.exit')}
assert len(STRICT_NAMES)==10
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
J=lambda d:(json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1'}
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def g(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env=ENV)
def read(p):
 assert p.is_file()and not p.is_symlink()and p.resolve()==p,p
 return p.read_bytes()
def fpair(p):
 assert p.is_file()and not p.is_symlink()and p.resolve()==p and p.stat().st_size<=64*1024*1024,p
 with p.open('rb')as f:return {'bytes':p.stat().st_size,'sha256':file_digest(f,'sha256').hexdigest()}
def identity(r,c,t,parents):
 assert re.fullmatch('[a-f0-9]{40}',c)and re.fullmatch('[a-f0-9]{40}',t)
 b=g(r,'cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 assert h[0]==b'tree '+t.encode()and [x.decode()[7:]for x in h if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
def read_prior(root):
 raw=read(root/RECEIPT);assert pair(raw)==PRIOR_INDEPENDENT and raw==g(root,'show','HEAD:'+RECEIPT)
 q=strict(raw);assert q['schema']=='tria-r90-independent-corrected-studio-actual-v1' and q['status']=='ACTUAL_CURRENT_SCOPED_AND_TERMINAL_JOIN_PASS'
 p=q['provider'];t=p['terminal'];assert {k:p[k]for k in ('run','job','artifact','original')}=={'run':52436246849,'job':162207927040,'artifact':18109711871,'original':PRIOR_ORIGINAL}
 assert t['providerReportedWholeConclusion']=='failure' and t['scopedStudioHardJoin']=='success' and t['log']==PRIOR_LOG and t['rootRun']==p['run']and t['rootJob']==p['job']
 assert t['exactArtifactUploadLine']==2703 and t['firstManifestLine']==11791 and t['lastManifestLine']==12280 and t['hardPassLine']==12281 and t['manifestLines']==490 and t['manifestRowsSha256']=='25215aad1e9a402355db47fd322c685a3e2f00d95e932b9792ffccfb9836e849'
 assert len(t['wholeErrors'])==4 and [v['line']for v in t['wholeErrors']]==[4803,11710,11769,12301] and all('##[error]Process completed with exit code 1.' in v['text']for v in t['wholeErrors'])
 assert q['source']['host']=={'commit':PRIOR_HELPER,'tree':PRIOR_TREE,'buildCommit':PRIOR_HELPER,'buildTree':PRIOR_TREE,'runId':52436246849,'attempt':1,'job':'fresh-web'} and q['source']['normalized']=={'commit':V1,'tree':V1T}
 assert q['source']['sourceInputCount']==282 and q['source']['sourceInputSha']=='a8394d2cb3482f717e98c56975e8914c1e4ec7be46995f0d8e8396c965dae8d7'
 assert q['currentCrc']==491 and q['currentManifest']==490 and q['currentRawCount']==461 and q['nativeRawCount']==35 and q['browserRawCount']==426 and q['all219OldLiteral'] is True and q['additional242BrowserRaw'] is True and q['scopedHardGuardReplayed'] is True and q['frozenDesiredGuardReplayedByteExact'] is True and q['oldHostedHardJoinFailedAndIndependentPureRecoveryPreserved'] is True
 assert q['terminalJoinOnlyNoRepeatedArchiveReplay'] is True and q['independentPreliminaryReceipt']=={'bytes':190705,'sha256':'046770c78c72cbbf96b1761e36f2dfca58dff54712e42d03554619fcd10880a5'}
 return q
def source(root,p,q,binding,e):
 h,t=g(root,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert h==os.environ['GITHUB_SHA'];identity(root,h,t,[V2]);identity(root,V2,V2T,[V1]);identity(root,V1,V1T,['3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2']);identity(root,PRIOR_HELPER,PRIOR_TREE,[V1])
 assert p['normalizedV1']=={'commit':V1,'tree':V1T} and p['normalizedV2']=={'commit':V2,'tree':V2T}
 doc=p['docPath'];assert PurePosixPath(doc).as_posix()==doc and not PurePosixPath(doc).is_absolute() and doc.endswith('README.md') and '..'not in PurePosixPath(doc).parts
 assert g(root,'diff','--name-status','--no-renames',V1,V2).decode().splitlines()==['M\t'+doc]
 old=g(root,'show',V1+':'+doc);now=g(root,'show',V2+':'+doc);assert pair(old)==p['docBefore']and pair(now)==p['docAfter']and old!=now and now==g(root,'show','HEAD:'+doc)==read(root/doc)
 for n,digest in q['source']['pins'].items():assert H(g(root,'show',PRIOR_HELPER+':'+n))==digest,n
 sys.path.insert(0,str(root/'scripts'));from artifact_inputs import input_snapshot,WEB_REBUILD_FILES,verify_binding
 from package import project,validate_studio,STUDIO
 from build_pages import collect_pages_static,validate_landing
 names=set(g(root,'ls-files','-z').decode().rstrip('\0').split('\0'));inp=input_snapshot(root,names,'studio')
 assert inp==binding['inputs'] and inp==p['studioInputs'] and len(inp['files'])==282 and inp['sha256']==q['source']['sourceInputSha']
 assert all(H(read(root/n))==d and read(root/n)==g(root,'show',V1+':'+n)==g(root,'show',V2+':'+n)==g(root,'show',PRIOR_HELPER+':'+n)==g(root,'show','HEAD:'+n)for n,d in inp['files'].items())
 changed=set(g(root,'diff','--name-only','-z','HEAD').decode().rstrip('\0').split('\0'))-{''};assert changed<=WEB_REBUILD_FILES and all(n.startswith('packages/tria-web/wasm/')for n in changed)
 assert not g(root,'ls-files','--others','--exclude-standard')
 static=collect_pages_static(root,{n for n,_ in project(root,rebuilding_web=True)});assert len(static)==35 and validate_landing(static)==set(q['all37Pages'])
 assert all(pair(v)==q['all37Pages'][n]for n,v in static.items()) and q['all37Pages']['.nojekyll']==pair(b'')
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>52436246849 and attempt>0 and job=='fresh-web'
 return {'commit':h,'tree':t,'runId':run,'attempt':attempt,'job':job,'normalized':V2,'normalizedTree':V2T},inp
def prior_archive(prior,q):
 mapped={};total=0
 for path in sorted(prior.rglob('*')):
  assert not path.is_symlink() and path.resolve()==path
  if path.is_dir():continue
  n=path.relative_to(prior).as_posix();assert re.fullmatch(r'[A-Za-z0-9_./-]+',n)and '..'not in PurePosixPath(n).parts and n not in mapped
  mapped[n]=fpair(path);total+=mapped[n]['bytes'];assert total<256*1024*1024
 assert mapped==q['allCurrentMembers'] and len(mapped)==491
 keys={}
 for line in read(prior/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_./-]+)',line);assert m and m[2]not in keys and mapped[m[2]]['sha256']==m[1]
  keys[m[2]]=m[1]
 assert list(keys)==sorted(set(mapped)-{'SHA256SUMS'}) and len(keys)==490 and H(('\n'.join('./'+n+': OK'for n in keys)+'\n').encode())==q['provider']['terminal']['manifestRowsSha256']
 raw={n:v for n,v in mapped.items()if n.startswith(('native/','raw/'))}
 assert len(raw)==461 and len([x for x in raw if x.startswith('native/')])==35 and len([x for x in raw if x.startswith('raw/')])==426
 assert set(raw)==set(q['retainedRaw'])|set(q['newRaw']) and raw=={**q['retainedRaw'],**q['newRaw']}and len(q['retainedRaw'])==219 and len(q['newRaw'])==242
 assert all(read(prior/n)==b'0\n'for n in ('pages.build.exit','native.exit','actual.exit','guard.exit','runner.exit')) and read(prior/'actual.stderr')==read(prior/'guard.stderr')==b''
 receipt=strict(read(prior/'receipt.json'));assert pair(read(prior/'receipt.json'))==q['originalGuardReceipt']and receipt==q['guardReceipt'] and receipt['classification']=='observed_precise_parent_local_rotation'and receipt['actualTargetLanes']==2 and receipt['allExact']is True and receipt['browserEvidenceFiles']==426 and receipt['native']['files']==35 and receipt['noJs']==2
 assert all(v['typedDenials']==30 and v['completeRows']==73 and v['actualTarget']is True for v in receipt['views'])
 assert [v['view']for v in receipt['views']]==['desktop','mobile'] and receipt['raw']==mapped['actual.json']
 binding=strict(read(prior/'studio-pages.build.json'));assert mapped['studio-pages.build.json']==q['freshStudioBinding'] and binding['mode']=='fresh_build'and binding['kind']=='studio'
 page=strict(read(prior/'pages-files.json'));origin=strict(read(prior/'origin.json'));host=strict(read(prior/'expected-host.json'));assert host==q['source']['host']==page['host'] and page['files']==q['all37Pages'] and page['oneFreshBuild']is True
 assert origin['mode']=='fresh_for_observation'and origin['source']=={'commit':PRIOR_HELPER,'tree':PRIOR_TREE}and origin['compileOrigin']=={'runId':52436246849,'attempt':1,'job':'fresh-web'} and origin['studio']==page['studio']==receipt['studio']
 sb=read(prior/'Tria-Studio.html');m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",sb);assert m
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as w:wasm=w.read(64*1024*1024+1)
 assert len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'and pair(wasm)==q['embeddedWasm']and H(wasm)==binding['embedded_wasm_sha256']
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)} and pair(sb)==q['all37Pages']['studio/index.html']
 return binding,receipt['studio'],mapped
def strict_reused(root,e,p):
 b=read(root/SHARED);assert pair(b)==p['priorSharedStrictReceipt'] and b==g(root,'show','HEAD:'+SHARED)
 d=strict(b);membermap=d[p['sharedMembersKey']];assert len(membermap)==62
 assert d['schema']=='tria-r90-sdk-v1-failed-shared-independent-actual-v1' and d['actual']=={'archive':{'bytes':6460641,'sha256':'9a06c892e8244a98dd70b4a25bdb44036b17eb6f5bc66cf45ffb3f2c8bfc015d'},'artifact':18108979582,'conclusion':'failure','helper':PRIOR_HELPER,'helperTree':PRIOR_TREE,'job':162207927040,'log':PRIOR_LOG,'run':52436246849}
 assert d['result']['studioStrictExecutedSuccessfully'] is True and d['result']['sourceSdkExecutedUnsuccessfully'] is True and d['result']['sdkFail']==1 and d['result']['sdkPass']==836 and d['result']['sdkTests']==837
 want={n:membermap['dist/r90-combined-fresh-web/'+n]for n in STRICT_NAMES};assert want==p['studioStrictFiles']
 got={n:fpair(e/n)for n in sorted(STRICT_NAMES)};assert got==want
 assert read(e/'studio-check-commands.txt').decode().splitlines()==['cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check','cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings','cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings']
 for n in STRICT_NAMES:
  if n.endswith('.exit'):assert read(e/n)==b'0\n'
 return got
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','hard'])
 for k in ('root','prior','evidence'):a.add_argument('--'+k,type=Path,required=True)
 x=a.parse_args();root,prior,e=(v.resolve()for v in (x.root,x.prior,x.evidence))
 pin=read(root/PINS);assert pin==g(root,'show','HEAD:'+PINS);p=strict(pin)
 assert p['schema']=='tria-r90-studio-reuse-v1-source-pins-v1' and p['status']=='BOUND_SOURCE_NO_NEW_STUDIO'
 q=read_prior(root);binding,studio,mapped=prior_archive(prior,q)
 host,inp=source(root,p,q,binding,e)
 from artifact_inputs import verify_binding
 from package import project,validate_studio,STUDIO
 names={n for n,_ in project(root,rebuilding_web=True)}
 verify_binding(root,names,'studio',binding,{STUDIO:prior/'Tria-Studio.html'})
 assert validate_studio(prior/'Tria-Studio.html')==binding['embedded_wasm_sha256']
 strict_files=strict_reused(root,e,p)
 priorOrigin={'run':52436246849,'job':162207927040,'artifact':18109711871,'original':PRIOR_ORIGINAL,'independentReceipt':PRIOR_INDEPENDENT,'wholeConclusion':'failure','actualStudioHardJoin':'success'}
 out={'schema':'tria-r90-studio-reused-v1-v2-source-join','priorOrigin':priorOrigin,'priorTerminal':q['provider']['terminal'],'currentSource':host,'previousNormalized':{'commit':V1,'tree':V1T},'studioInputCount':282,'studioInputSha256':inp['sha256'],'studio':studio,'sourcePin':pair(pin),'priorSharedStrictReceipt':p['priorSharedStrictReceipt'],'priorStudioStrictFiles':strict_files,'priorMemberMapSha256':H(J(mapped)),'all491PriorMembersExact':True,'all490PriorManifestRowsExact':True,'all461PriorRawExact':True,'all282StudioInputsLiteralV1V2Current':True,'all10PriorStudioStrictFilesExact':True,'sourceOnlyReuseOfActualPriorScope':True,'actualPriorCompressedOuterPinNotReread':True,'newStudioBuild':False,'newNativeObservation':False,'newBrowserObservation':False,'newStudioStrictRun':False}
 dest=e/'studio-reused-v1.json';blob=J(out)
 if x.mode=='pre':
  with dest.open('xb')as f:f.write(blob)
 else:assert read(dest)==blob
 print('R90_STUDIO_PRIOR_V1_REUSE_EXACT',x.mode,'source282 prior491 manifest490 raw461 strict10 newStudio0')
if __name__=='__main__':main()
