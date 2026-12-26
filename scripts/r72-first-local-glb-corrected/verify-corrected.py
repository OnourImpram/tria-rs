"""R72 corrected separate local GLB journey after the same fresh Web producer.
No second build/pack, no registry or provider retrieval. The frozen cleanroom
uses the actual current canonical package, a clean direct source checkout and
independent native controls. Historical green raw is a separate prior receipt.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from io import BytesIO
import argparse,copy,importlib.util,json,os,re,stat,subprocess,sys,tarfile
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
PINS={
 'scripts/r72-first-local-glb/cleanroom.py':{'bytes':16150,'sha256':'ac3b00b3563eff9af2a842f26911179b9d3383684cffe0be4d2aa1352bf153d0'},
 'scripts/r72-first-local-glb/native-reference.mjs':{'bytes':9924,'sha256':'094c422f6f402bd5c16351fe88817f2acb26d88e119a6ed5fe0e07e0519514b4'},
 'scripts/three-glb-bridge/bridge-import.mjs':{'bytes':4989,'sha256':'a9ca96415db4c9ab39c70efd697d716a4d39229374f506e07909a4d59e67d622'},
 'docs/evidence/three-glb-bridge/bridge.glb':{'bytes':1228,'sha256':'61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579'},
 'scripts/three-glb-bridge/preview-glb.mjs':{'bytes':9409,'sha256':'9fa000da126a6b6226f9dfc04a4bb2d7d578113d97b9a2d59407cadf6375c265'},
 'docs/FIRST_LOCAL_GLB.md':{'bytes':5576,'sha256':'db2771bfa8c2370f4f67f51ed9ea9fddf2da8a238d9c3a81423c2745cdb22247'}}
OLD={'bytes':8252,'sha256':'ea28e637becbbd4b9ad2a15543605068f717d7fe7b1f16736f1ca9de892c286a'}
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def G(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def write(p,b):
 assert not p.exists(),p;p.write_bytes(b)
def dump(p,o):write(p,(json.dumps(o,indent=2)+'\n').encode())
def files(root):
 d={}
 for p in root.rglob('*'):
  s=p.lstat();assert not stat.S_ISLNK(s.st_mode),p
  if stat.S_ISDIR(s.st_mode):continue
  assert stat.S_ISREG(s.st_mode),p;d[p.relative_to(root).as_posix()]=pair(p.read_bytes())
 return dict(sorted(d.items()))
def run(cmd,cwd,out,stem,expect):
 c=subprocess.run(cmd,cwd=cwd,capture_output=True,timeout=600)
 for n,b in [('stdout',c.stdout),('stderr',c.stderr),('exit',f'{c.returncode}\n'.encode())]:write(out/f'{stem}.{n}',b)
 assert c.returncode==expect and not c.stderr,(stem,c.returncode,c.stderr.decode(errors='replace'))
 return c.stdout
def source_proof(helper,source,B,T):
 assert all(re.fullmatch('[0-9a-f]{40}',x) for x in (B,T))
 assert G(source,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[B,T] and not G(source,'status','--porcelain')
 Hc,Ht=G(helper,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 header=G(helper,'cat-file','commit',Hc).split(b'\n\n',1)[0].splitlines()
 assert header[0]==b'tree '+Ht.encode() and [l for l in header if l.startswith(b'parent ')]==[b'parent '+B.encode()]
 for n,p in PINS.items():
  assert pair((source/n).read_bytes())==pair(G(source,'show',B+':'+n))==pair(G(helper,'show',Hc+':'+n))==p,n
 assert (source/'README.md').read_bytes()==G(source,'show',B+':README.md')==G(helper,'show',Hc+':README.md')
 for n in ('scripts/r72-first-local-glb-corrected/verify-corrected.py','scripts/r72-first-local-glb-corrected/old-receipt.json'):
  assert (helper/n).read_bytes()==G(helper,'show',Hc+':'+n),n
 return {'helper':Hc,'helperTree':Ht,'source':B,'sourceTree':T,'fixtures':PINS,'readme':pair((source/'README.md').read_bytes())}
def canonical(helper,source,prod,src):
 for n in ('sdk.exit','sdk-tee.exit','npm-consumer.exit','npm-consumer-tee.exit'):assert (prod/n).read_bytes()==b'0\n',n
 tar=prod/'npm/tria-rs-web-1.0.0.tgz';report=prod/'npm/web-package-report.json'
 archive_pin=pair(tar.read_bytes());report_pin=pair(report.read_bytes());r=strict(report.read_bytes())
 assert r['archive']==tar.name and r['name']=='@tria-rs/web' and r['archiveSha256']==archive_pin['sha256'] and r['archiveBytes']==archive_pin['bytes']
 expected={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in r['files']};assert len(expected)==len(r['files'])==70
 with tarfile.open(tar,mode='r:gz') as tf:
  actual={}
  for m in tf.getmembers():
   q=PurePosixPath(m.name);assert m.isfile() and not m.issym() and not m.islnk() and not q.is_absolute() and '..' not in q.parts and q.parts[0]=='package'
   n='/'.join(q.parts[1:]);assert n not in actual;actual[n]=pair(tf.extractfile(m).read())
 assert actual==expected and sum(v['bytes'] for v in actual.values())==r['unpackedBytes']
 binding_path=helper/'packages/tria-web/wasm/BUILD_BINDING.json';binding_raw=binding_path.read_bytes();binding=strict(binding_raw)
 assert binding['mode']=='fresh_build' and binding['kind']=='web' and len(binding['outputs'])==11
 sys.path.insert(0,str(source/'scripts'))
 from artifact_inputs import input_snapshot
 names=set(G(source,'ls-tree','-r','--name-only',src['sourceTree']).decode().splitlines())
 current=input_snapshot(source,names,'web')
 assert current==binding['inputs']
 for n,h in current['files'].items():assert H(G(source,'show',src['sourceTree']+':'+n))==H((source/n).read_bytes())==h,n
 for n,h in binding['outputs'].items():assert H((helper/n).read_bytes())==h,n
 wasm=actual['wasm/tria_wasm_gpu_bg.wasm'];assert wasm=={k:r['wasm']['gpu'][k] for k in ('bytes','sha256')}
 assert wasm==pair((helper/'packages/tria-web/wasm/tria_wasm_gpu_bg.wasm').read_bytes())
 strict_raw=(prod/'strict-receipt.json').read_bytes();strict_proof=strict(strict_raw)
 assert strict_proof['allExact'] and strict_proof['checkout']==src['helper']
 assert strict_proof['archiveSha256']==archive_pin['sha256'] and strict_proof['archiveBytes']==archive_pin['bytes'] and strict_proof['reportSha256']==report_pin['sha256'] and strict_proof['packageMembers']==70
 assert strict_proof['inputCount']==len(current['files']) and strict_proof['inputSha256']==current['sha256'] and strict_proof['outputCount']==11 and strict_proof['bindingSha256']==H(binding_raw) and len(strict_proof['lessons'])==9
 return tar,report,{'archive':archive_pin,'report':report_pin,'npmConsumerLog':pair((prod/'npm-consumer.log').read_bytes()),'strictReceipt':pair(strict_raw),'binding':pair(binding_raw),'inputs':len(current['files']),'inputSha256':current['sha256'],'outputs':11,'all70Exact':True,'wasm':wasm,'installedInventory':H(json.dumps(actual,sort_keys=True,separators=(',',':')).encode()),'ninePriorCanonicalScopes':len(strict_proof['lessons'])}
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('helper','test-source','producer','out'):p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--source',required=True);p.add_argument('--source-tree',required=True);a=p.parse_args()
 helper,test,prod,out=(getattr(a,k).resolve() for k in ('helper','test_source','producer','out'))
 assert not out.exists();out.mkdir(parents=True)
 try:
  src=source_proof(helper,test,a.source,a.source_tree);tar,report,package=canonical(helper,test,prod,src)
  old_raw=(helper/'scripts/r72-first-local-glb-corrected/old-receipt.json').read_bytes();assert pair(old_raw)==OLD
  old=strict(old_raw);assert old['classification']=='confirmed_guarded_old_local_glb_route_absence' and not old['targetPassed'] and old['healthyStrictRejectedDifferentFixture']
  host={'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB'],'node':subprocess.check_output(['node','--version']).decode().strip(),'npm':subprocess.check_output(['npm','--version']).decode().strip()}
  assert host['runId'] not in (51980650595,51986908931) and host['node']=='v24.22.3' and host['job']=='fresh-web'
  dump(out/'source-pin.json',src);dump(out/'host.json',host);dump(out/'current-package.json',package);write(out/'old-receipt.json',old_raw);write(out/'strict-consumer-receipt.json',(prod/'strict-receipt.json').read_bytes())
  py=[sys.executable,'-B',str(test/'scripts/r72-first-local-glb/cleanroom.py')]
  run(py+['--self-test'],test,out,'pure-python',0)
  run(['node',str(test/'scripts/r72-first-local-glb/native-reference.mjs'),'--self-test'],test,out,'pure-node',0)
  core=['--expect','desired','--repo',str(test)]
  source_only=strict(run(py+core+['--source-only'],test,out,'source-only',0));assert source_only['targetPassed'] and all(source_only[k] is True for k in ('readmeRunItLink','compactGuide','completeGenericPreview'))
  cmd=py+core+['--archive',str(tar),'--report',str(report),'--archive-sha',package['archive']['sha256'],'--report-sha',package['report']['sha256'],'--source-commit',a.source,'--source-tree',a.source_tree,'--out',str(out/'cleanroom')]
  actual=run(cmd,test,out,'actual',0);r=strict(actual);d=out/'cleanroom'
  assert actual==(d/'receipt.json').read_bytes() and not (d/'failure.json').exists()
  assert r['classification']=='observed_complete_local_glb_journey' and r['targetPassed'] and r['healthyStrictRejectedDifferentFixture'] and r['source']=={'commit':a.source,'tree':a.source_tree}
  assert r['archive']==package['archive'] and r['report']==package['report'] and r['installedMembers']==70 and r['inventoryBefore']==r['inventoryAfter']==package['installedInventory']
  previous=copy.deepcopy(old['nativeReference']);now=copy.deepcopy(r['nativeReference']);assert now.pop('wasm')==package['wasm'];previous.pop('wasm');assert previous==now
  p=copy.deepcopy(old['knownStrictBridge']);q=copy.deepcopy(r['knownStrictBridge']);assert q.pop('wasmSha256')==package['wasm']['sha256'];p.pop('wasmSha256');assert p==q
  assert len(r['previewSuccess'])==4 and all(x['fullIndependentBytesExact'] for x in r['previewSuccess'])
  assert [(x['name'],x['run']) for x in r['previewSuccess']]==[(x['name'],x['run']) for x in old['nativeReference']['rows']]
  for x,y in zip(r['previewSuccess'],old['nativeReference']['rows'],strict=True):assert x['png']==y['png'] and x['rgba']==y['rgba']
  assert [(x['case'],x['code'],x['exit']) for x in r['denials']]==[(n,c,1) for n,c in [('missing','GLB_READ'),('malformed','GLB_FORMAT'),('truncated','GLB_FORMAT'),('oversize','GLB_SIZE'),('external','GLB_IMPORT'),('empty','GLB_EMPTY'),('blank','GLB_BLANK'),('existing','OUTPUT_EXISTS')]]
  assert all(x['noOutput'] for x in r['denials'][:-1]) and r['denials'][-1]['sentinelsExact']
  assert canonical(helper,test,prod,src)[2]==package and source_proof(helper,test,a.source,a.source_tree)==src
  dump(out/'corrected-joined.json',{'classification':'observed_complete_local_glb_journey','scope':'Actual current fresh R72 packed CPU local GLB clean-room; historical exact native values apart from actual source-bound WASM. Separate from nine canonical learning scopes. No public registry/GPU claim.','allExact':True,'host':host,'source':src,'producer':package,'oldActualReceipt':OLD,'actualReceipt':pair(actual),'sameStrictAndNativeAllPriorSemanticValuesExceptCurrentWasm':True,'fourWholeNativeAndPreviewPngRgbaExact':True,'eightDenials':True,'noClobber':True,'installed70BeforeAfterSame':True})
  print('R72 exact actual desired local GLB clean-room: four full PNG/RGBA, eight denial controls, all70 immutable current canonical package; no second package build.')
 except BaseException as exc:
  dump(out/'host-failure.json',{'classification':'rejected_setup_or_guard_failure','type':type(exc).__name__,'message':str(exc)});raise
 finally:dump(out/'manifest.json',{'files':files(out)})
if __name__=='__main__':main()
