"""Exact R78 SDK fixture-only derivative: verify immutable prior actual Studio, never rebuild or relabel."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,subprocess,os,sys,re
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
PIN='79bbba9ef32a65078f5bd9595605d7f87a8b409c6158b66c7742b923c36a326c'
P='ca01ede01161b7949b21c2042e667687a916ae67'; PT='9a8198cc405fcd0783657d3a115e530511329fdd'
OLD_HELPER='f7d8d49d930fbd56e7eb9216ba2d67159b0fe676'; OLD_HELPER_TREE='fc499a185738780f96ed420789b214adc968fc45'
EXACT_V3={
 'packages/tria-web/test/r78-raw-point-pixel.test.mjs':(11269,'dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48'),
 'scripts/npm_consumer.py':(127760,'0b11e6e4657cf2347147e42cdc5cba762d93b9e6e00ebde3c3d54abe216e4a4e')
}
STUDIO_SHA='2a3f91fa508828e9684e10d0de589dc1a9cc462dc62c36dbaa6524711cc2135a'
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def verify(a):
 repo=a.repo.resolve();actual=a.actual.resolve();proof_raw=a.prior_receipt.resolve().read_bytes();assert H(proof_raw)==PIN
 pr=strict(proof_raw);G=lambda *xs:subprocess.check_output(['git','-C',str(repo),*xs])
 source,tree=a.source,a.source_tree
 assert all(re.fullmatch('[0-9a-f]{40}',v) for v in (source,tree)) and source!=P
 hc,ht=G('rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert hc==os.environ['GITHUB_SHA']
 def commit(c,t,p):
  b=G('cat-file','commit',c);assert b.splitlines()[:2]==[b'tree '+t.encode(),b'parent '+p.encode()] and not b.splitlines()[2].startswith(b'parent ')
  assert sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
  assert G('rev-parse',c+'^{tree}').decode().strip()==t
 commit(hc,ht,source);commit(source,tree,P)
 assert G('diff','--name-status',P,source).decode().splitlines()==['M\t'+n for n in sorted(EXACT_V3)]
 assert not G('status','--porcelain','--untracked-files=no')
 for n,pin in EXACT_V3.items():
  b=G('show',source+':'+n);assert (len(b),H(b))==pin and b==G('show',hc+':'+n)==(repo/n).read_bytes()
 assert pr['schema']=='tria-r78-reused-studio-v2-origin-v1' and pr['source']['commit']==P and pr['source']['tree']==PT and pr['source']['helper']==OLD_HELPER and pr['source']['helperTree']==OLD_HELPER_TREE
 for x in pr['source']['lineage']:commit(x['commit'],x['tree'],x['parent'])
 assert len(pr['source']['lineage'])==5 and pr['source']['lineage'][0]=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE,'parent':P}
 assert pr['provider']=={'repository':'OnourImpram/tria-rs','run':52071481577,'job':161007102019,'jobName':'fresh-web','attempt':1,'jobConclusion':'failure','studioObserverStep':{'number':12,'conclusion':'success'},'studioArtifactUploadStep':{'number':13,'conclusion':'success'},'studioHardJoinStep':{'number':23,'conclusion':'success'},'artifact':17961390221,'artifactName':'r78-studio-gizmo-corrected','original':{'bytes':2996892,'sha256':'d481f1788cebc3d1c428250966997ced60370fc12a9baf47878be361110f6f55'},'fullDecodedJobLogVerified':False}
 assert pr['independent']=={'bytes':74363,'sha256':'8d0326b5e37a257ff47adf129f2ed21c206eaf3510f4a7fc2fbbd2308cbf554c'} and pr['completeFrozenGuardReplay'] is True and pr['completeWrapperReadbackReplay'] is True
 assert pr['counts']=={'originalMembers':128,'manifestFiles':127,'nativeFiles':23,'nativeLines':10,'browserRawFiles':72,'actualDesiredViews':2,'noJsControls':2,'completeRgba':46,'completeBrowserDocuments':36,'exactOldNativeRaw':22,'oldNativeOracleFullExact':True,'exactOldBrowserRaw':48,'allSixExitsZero':True}
 # All actual Studio build inputs, including native selected test, unchanged.
 sys.path.insert(0,str(repo/'scripts'))
 from artifact_inputs import input_snapshot,verify_binding
 from package import validate_studio,STUDIO
 names=lambda c:set(G('ls-tree','-r','--name-only',c).decode().splitlines())
 cur=input_snapshot(repo,names(source),'studio');prior=input_snapshot(repo,names(P),'studio');helper=input_snapshot(repo,names(hc),'studio')
 assert cur==prior==helper==pr['studioInputs'] and len(cur['files'])==239 and cur['sha256']==STUDIO_SHA
 assert not(set(EXACT_V3)&set(cur['files']))
 for n,h in cur['files'].items():assert H((repo/n).read_bytes())==H(G('show',source+':'+n))==H(G('show',P+':'+n))==H(G('show',hc+':'+n))==H(G('show',OLD_HELPER+':'+n))==h,n
 for n,h in pr['fixtureHashes'].items():assert H((repo/n).read_bytes())==H(G('show',source+':'+n))==H(G('show',OLD_HELPER+':'+n))==H(G('show',hc+':'+n))==h,n
 # Historical provider's extracted original, pinned by full independent byte map.
 rows={}
 for p in sorted(actual.rglob('*')):
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file();n=p.relative_to(actual).as_posix();q=PurePosixPath(n);assert not q.is_absolute() and '..' not in q.parts and n not in rows
  rows[n]=pair(p.read_bytes())
 assert rows==pr['allFiles'] and len(rows)==128
 get=lambda n:(actual/n).read_bytes()
 man=strict(get('manifest.json'));assert pair(get('manifest.json'))==pr['manifest']
 assert man=={'schema':'tria-r78-corrected-gizmo-evidence-v1','files':{n:h for n,h in rows.items() if n!='manifest.json'}} and len(man['files'])==127
 assert all(get(n)==b'0\n' for n in ('native.exit','studio-clippy.exit','build.exit','actual.exit','guard.exit','wrapper.exit')) and get('actual.stderr')==get('guard.stderr')==get('studio-clippy.stdout')==b''
 assert len([n for n in rows if n.startswith('native/')])==23 and len([n for n in rows if n.startswith('raw/')])==72
 assert len([n for n in rows if n.endswith('.rgba')])==46 and len([n for n in rows if n.endswith('.lines')])==10 and len([n for n in rows if n.startswith('raw/') and n.endswith('.json')])==36
 binding=strict(get('studio-pages.build.json'));assert binding['inputs']==cur and pair(get('studio-pages.build.json'))==rows['studio-pages.build.json']
 verify_binding(repo,names(source),'studio',binding,{STUDIO:actual/'studio-index.html'})
 emb=validate_studio(actual/'studio-index.html')
 built={**pair(get('studio-index.html')),'bindingSha256':H(get('studio-pages.build.json')),'bindingBytes':len(get('studio-pages.build.json')),'embeddedWasmSha256':emb,'inputCount':239,'inputSha256':cur['sha256']}
 assert built==pr['studio'] and binding['embedded_wasm_sha256']==emb and binding['mode']=='fresh_build'
 origin=strict(get('origin.json'));host=strict(get('expected-host.json'));sp=strict(get('source-pin.json'));native=strict(get('native-origin.json'))
 assert origin=={'schema':'tria-r78-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':P,'tree':PT},'compileOrigin':pr['compileOrigin'],'studio':built}
 assert pr['compileOrigin']=={'runId':52071481577,'attempt':1,'job':'fresh-web'} and host==pr['expectedHostValue']=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE,'buildCommit':P,'buildTree':PT,'runId':52071481577,'attempt':1,'job':'fresh-web'}
 assert sp['host']==host and sp['studioInputs']==cur and sp['lineage']==pr['source']['lineage'] and sp['fixtures']==pr['fixtureHashes']
 assert native['source']=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE} and native['nativeExit']==0 and native['host']=={'checkout':OLD_HELPER,'tree':OLD_HELPER_TREE,**pr['compileOrigin']}
 assert native['files']=={n.removeprefix('native/'):v for n,v in rows.items() if n.startswith('native/')} and native['oracle']==rows['native/oracle.json']
 observed=strict(get('actual.json'));receipt=strict(get('receipt.json'));join=strict(get('corrected-joined.json'))
 assert pair(get('actual.json'))==pr['actual'] and pair(get('receipt.json'))==pr['guardReceipt'] and pair(get('corrected-joined.json'))==pr['joined']
 assert observed['targetPassed'] is True and observed['signals']=={'errors':[],'external':[],'http':[]}
 assert receipt['classification']=='observed_native_gizmo_controls' and receipt['allExact'] is True and receipt['raw']==pr['actual']
 assert receipt['source']==observed['source'] and receipt['source']['commit']==OLD_HELPER and receipt['source']['tree']==OLD_HELPER_TREE and receipt['source']['buildCommit']==P and receipt['source']['buildTree']==PT and receipt['source']['runId']==52071481577
 assert join['allExact'] is True and join['host']==host and join['actual']==pr['actual'] and join['receipt']==pr['guardReceipt']
 assert (join['nativeFiles'],join['browserRawFiles'],join['exactOldNativeRaw'],join['exactOldBrowserRetained'],join['noJsControls'],join['nativeClippyExit'])==(23,72,22,48,2,0)
 assert join['nativeOracleFullByteExact'] is join['priorFixtureFailureRetained'] is True
 assert join['actualNativeIds']==join['priorNativeIds']==[1,3]
 assert receipt['nativeDenials']==['hidden','no-target','invalid-target']
 assert len(join['views'])==len(receipt['views'])==2
 for v,w in zip(join['views'],receipt['views'],strict=True):
  assert v['view']==w['view'] and v['actualNodeIds']==w['actualNodeIds']==[13,15] and v['actualGuiChanges']==w['guiChanges']==6 and v['nativeKeyboardModes']==w['retainedNativeKeyboardModes']==7
  assert v['effectiveScaleLocal'] is v['noDownloadOrMutation'] is w['nativeState'] is w['requestedWorldScaleActuallyLocal'] is w['scaleRequestedToggleFullFrameExact'] is w['translateWorldLocalDistinct'] is w['freshTranslateWorldControlExact'] is True and w['downloadCount']==0
 run=int(os.environ['GITHUB_RUN_ID']);attempt=int(os.environ['GITHUB_RUN_ATTEMPT']);job=os.environ['GITHUB_JOB'];assert run!=52071481577 and run>0 and attempt>0
 return {'allExact':True,'scope':'Reuse exact prior V2 successful Studio scoped actual for V3 SDK fixture-only source recovery; complete current 239 Studio closure identical. No new Studio build or browser/native observation, prior V2 whole job remains failure and whole decoded log unavailable.','current':{'source':source,'tree':tree,'helper':hc,'helperTree':ht,'host':{'runId':run,'attempt':attempt,'job':job}},'priorProvider':pr['provider'],'priorReceipt':pair(proof_raw),'independentPriorReceipt':pr['independent'],'priorSource':pr['source'],'priorHost':host,'priorCompileOrigin':pr['compileOrigin'],'allStudioInputBytesIdentical239':True,'studioInputSha256':cur['sha256'],'studio':built,'exactAllOriginalMembers':128,'manifest':pr['manifest'],'actual':pr['actual'],'guardReceipt':pr['guardReceipt'],'priorGuardReplayAlreadyIndependentlyVerified':True,'priorWrapperReplayAlreadyIndependentlyVerified':True,'priorJoined':pr['joined'],'counts':pr['counts'],'newStudioCompile':False,'newBrowserOrNativeObservation':False}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,required=True);p.add_argument('--source',required=True);p.add_argument('--source-tree',required=True);p.add_argument('--prior-receipt',type=Path,required=True);p.add_argument('--actual',type=Path,required=True);a=p.parse_args();print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=='__main__':main()
