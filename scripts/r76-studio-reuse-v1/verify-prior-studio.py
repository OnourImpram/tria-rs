"""R76 derivative source recovery: verify exact prior V1 Studio actual, never rebuild or relabel."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,subprocess,os,sys,re
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
PIN='1ecb94057d1ba10444b96cbfc7337c52ba0df6590d11cc12b1fcf68320dd9113'
P='a5deffb5e4ad1ce30b02f61d3c11fc280b8462b8'; PT='70779d7cb054744ccf9e22df76123a0d575a5d99'
OLD_HELPER='94aec799cdba6c8443311d88a5e900873ea32835'; OLD_HELPER_TREE='e096c0e2e74fdb0bce56e8d1f40eac6ff9182802'
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def verify(a):
 repo=a.repo.resolve();actual=a.actual.resolve();proof_raw=a.prior_receipt.resolve().read_bytes();assert H(proof_raw)==PIN
 pr=strict(proof_raw);G=lambda *xs:subprocess.check_output(['git','-C',str(repo),*xs])
 source,tree=a.source,a.source_tree
 assert (source,tree)==('2ead4d226bcc9eb415795bbceb3924bd03ffd0e5','3b602f13b79bcbd39344283eb0e6a81f3b66b46d')
 hc,ht=G('rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert hc==os.environ['GITHUB_SHA']
 def commit(c,t,p):
  b=G('cat-file','commit',c);assert b.splitlines()[:2]==[b'tree '+t.encode(),b'parent '+p.encode()] and not b.splitlines()[2].startswith(b'parent ')
  assert sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
 commit(hc,ht,source)
 commit(source,tree,P)
 types='packages/tria-web/src/types.ts'
 assert G('diff','--name-status',P,source).decode().splitlines()==['M\t'+types]
 old_types=G('show',P+':'+types);new_types=G('show',source+':'+types)
 assert H(old_types)=='8b3b4f2f596451a4dae1ac9a96ef1440e37f7e79b14cc6122085fe769b0e64d4' and H(new_types)=='f5580adfd6398e0f91f1aa02232b6eeaadb3d437faf06d099d7f8a2afe51ff95'
 comments=(b'  /** Number of Gaussian splats in the successfully decoded cloud. */\n',b'  /** Version of the admitted standalone SPZ file, always 3. */\n')
 assert all(new_types.count(c)==1 and c not in old_types for c in comments)
 assert new_types.replace(comments[0],b'').replace(comments[1],b'')==old_types
 assert pr['schema']=='tria-r76-reused-studio-v1-origin-v1' and pr['source']['commit']==P and pr['source']['tree']==PT and pr['source']['helper']==OLD_HELPER and pr['source']['helperTree']==OLD_HELPER_TREE
 # V1 helper itself is a sibling branch, not an ancestor of V2. Its prior
 # direct proof and exact archived source-pin retain its identity. The V1
 # normalized product and every older ancestor are directly rechecked here.
 assert len(pr['source']['lineage'])==7 and pr['source']['lineage'][0]=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE,'parent':P}
 for x in pr['source']['lineage'][1:]:commit(x['commit'],x['tree'],x['parent'])
 assert pr['provider']=={'repository':'OnourImpram/tria-rs','run':52040882814,'job':160909076701,'jobName':'fresh-web','attempt':1,'jobConclusion':'failure','studioObserverStep':{'number':11,'conclusion':'success'},'studioArtifactUploadStep':{'number':12,'conclusion':'success'},'studioHardJoinStep':{'number':23,'conclusion':'success'},'webStrictSourceStep':{'number':16,'conclusion':'failure'},'artifact':17947768388,'artifactName':'r76-studio-clip-timeline-corrected','original':{'bytes':2470707,'sha256':'3f4ab3122517bdca163ba049b01651fdb8d1fdfdca4a395e133acceaadbb1309'}}
 assert pr['independent']=={'bytes':33302,'sha256':'d9a8fc6cc41c6f9fb92638564acdfb0017bec56f16de2e3121d6d2b834b74e54'} and pr['completeFrozenGuardReplay'] and pr['fullDirectOldRetained35']
 assert pr['counts']=={'originalMembers':77,'manifestFiles':76,'nativeFiles':15,'nativeMarkers':9,'browserRawFiles':32,'actualDesiredViews':2,'retainedSingleNoClip':4,'noJsControls':2,'completeRgba':16,'sceneDocuments':16,'exactOldNative':15,'exactOldBrowserRetained':20,'oldChangedTargetFilesObserved':12,'allFiveExitsZero':True}
 # Exact current and prior direct source inputs: V2 may change Web TS only.
 sys.path.insert(0,str(repo/'scripts'))
 from artifact_inputs import input_snapshot,verify_binding
 from package import validate_studio,STUDIO
 names=lambda c:set(G('ls-tree','-r','--name-only',c).decode().splitlines())
 cur=input_snapshot(repo,names(source),'studio');prior=input_snapshot(repo,names(P),'studio');helper=input_snapshot(repo,names(hc),'studio')
 assert cur==prior==helper==pr['studioInputs'] and len(cur['files'])==231 and cur['sha256']=='0d2bf5d4879875ff72a8f8acc2d486d6000a3530c5a3e5a58e72a860d1c9d225'
 for n,h in cur['files'].items():assert H((repo/n).read_bytes())==H(G('show',source+':'+n))==H(G('show',P+':'+n))==H(G('show',hc+':'+n))==h,n
 # Read-only exact extracted original provider artifact, no compile/browser.
 rows={}
 for p in sorted(actual.rglob('*')):
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file();n=p.relative_to(actual).as_posix();q=PurePosixPath(n);assert not q.is_absolute() and '..' not in q.parts and n not in rows
  rows[n]=pair(p.read_bytes())
 assert rows==pr['allFiles'] and len(rows)==77
 get=lambda n:(actual/n).read_bytes()
 man=strict(get('manifest.json'));assert pair(get('manifest.json'))==pr['manifest']
 assert man=={'schema':'tria-r76-corrected-clip-timeline-evidence-v1','files':{n:h for n,h in rows.items() if n!='manifest.json'}} and len(man['files'])==76
 assert all(get(n)==b'0\n' for n in ('native.exit','build.exit','actual.exit','guard.exit','wrapper.exit')) and get('actual.stderr')==get('guard.stderr')==b''
 assert pr['nativeFiles']=={n.removeprefix('native/'):v for n,v in rows.items() if n.startswith('native/')} and pr['browserFiles']=={n.removeprefix('raw/'):v for n,v in rows.items() if n.startswith('raw/')}
 binding=strict(get('studio-pages.build.json'));assert binding['inputs']==cur and pair(get('studio-pages.build.json'))==pr['binding']
 verify_binding(repo,names(source),'studio',binding,{STUDIO:actual/'studio-index.html'})
 emb=validate_studio(actual/'studio-index.html')
 built={**pair(get('studio-index.html')),'bindingSha256':H(get('studio-pages.build.json')),'bindingBytes':len(get('studio-pages.build.json')),'embeddedWasmSha256':emb,'inputCount':231,'inputSha256':cur['sha256']}
 assert built==pr['studio'] and binding['embedded_wasm_sha256']==emb and binding['mode']=='fresh_build'
 origin=strict(get('origin.json'));host=strict(get('expected-host.json'));sp=strict(get('source-pin.json'));native=strict(get('native-origin.json'))
 assert pair(get('origin.json'))==pr['origin'] and pair(get('expected-host.json'))==pr['host'] and pair(get('source-pin.json'))==pr['sourcePin'] and pair(get('native-origin.json'))==pr['nativeOrigin']
 assert origin=={'schema':'tria-r76-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':P,'tree':PT},'compileOrigin':pr['compileOrigin'],'studio':built}
 assert pr['compileOrigin']=={'runId':52040882814,'attempt':1,'job':'fresh-web'} and host==pr['expectedHostValue']=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE,'buildCommit':P,'buildTree':PT,'runId':52040882814,'attempt':1,'job':'fresh-web'}
 assert sp['host']==host and sp['studioInputs']==cur and sp['lineage']==pr['source']['lineage']
 assert native['source']=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE} and native['nativeExit']==0 and native['files']==pr['nativeFiles']
 observed=strict(get('actual.json'));receipt=strict(get('receipt.json'));join=strict(get('corrected-joined.json'))
 assert pair(get('actual.json'))==pr['actual'] and pair(get('receipt.json'))==pr['guardReceipt'] and pair(get('corrected-joined.json'))==pr['joined']
 assert observed['targetPassed'] and observed['signals']==pr['actualSignals']=={'errors':[],'external':[],'http':[]}
 assert receipt['classification']==pr['guardClassification']=='observed_selected_clip_cycle' and receipt['allExact'] and receipt['raw']==pr['actual']
 assert receipt['source']==observed['source'] and receipt['source']['commit']==OLD_HELPER and receipt['source']['tree']==OLD_HELPER_TREE and receipt['source']['buildCommit']==P and receipt['source']['buildTree']==PT and receipt['source']['runId']==52040882814
 assert join['allExact'] and join['host']==host and join['actual']==pr['actual'] and join['receipt']==pr['guardReceipt'] and join['targetChanges']==pr['actualTargetChanges']
 assert (join['nativeFiles'],join['browserRawFiles'],join['exactOldNative'],join['exactOldBrowserRetained'],join['oldChangedTargetFilesObserved'],join['retainedSingleNoClip'],join['completeRgba'],join['sceneDocuments'],join['noJsControls'])==(15,32,15,20,12,4,16,16,2)
 assert pair(get('pages-members.json'))==pr['pagesMembers']
 run=int(os.environ['GITHUB_RUN_ID']);attempt=int(os.environ['GITHUB_RUN_ATTEMPT']);job=os.environ['GITHUB_JOB'];assert run!=52040882814 and run>0 and attempt>0
 return {'allExact':True,'scope':'Reuse exact prior V1 successful Studio scoped actual for V2 TS-only source recovery; complete current 231 Studio closure identical. No new Studio build or browser/native observation and prior V1 whole job remains failure.','current':{'source':source,'tree':tree,'helper':hc,'helperTree':ht,'host':{'runId':run,'attempt':attempt,'job':job}},'priorProvider':pr['provider'],'priorReceipt':pair(proof_raw),'independentPriorReceipt':pr['independent'],'priorSource':pr['source'],'priorHelperDirectPreviouslyIndependentlyVerified':True,'currentDirectPriorProductAndAncestors':True,'sourceDelta':{'path':types,'v1Sha256':H(old_types),'v2Sha256':H(new_types),'exactTwoCommentsOnly':True},'priorHost':host,'priorCompileOrigin':pr['compileOrigin'],'allStudioInputBytesIdentical231':True,'studioInputSha256':cur['sha256'],'studio':built,'exactAllOriginalMembers':77,'manifest':pr['manifest'],'actual':pr['actual'],'guardReceipt':pr['guardReceipt'],'priorGuardReplayAlreadyIndependentlyVerified':True,'priorJoined':pr['joined'],'counts':pr['counts'],'newStudioCompile':False,'newBrowserOrNativeObservation':False}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,required=True);p.add_argument('--source',required=True);p.add_argument('--source-tree',required=True);p.add_argument('--prior-receipt',type=Path,required=True);p.add_argument('--actual',type=Path,required=True);a=p.parse_args();print(json.dumps(verify(a),sort_keys=True,indent=2))
if __name__=='__main__':main()
