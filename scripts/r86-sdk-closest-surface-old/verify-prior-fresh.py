#!/usr/bin/env python3
"""Replay exact admitted R85 scoped actual raw Web artifact (whole job failure retained); downloaded extraction only, no build/pack/runtime."""
import hashlib,io,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
BASE='3f928c115d7b200ce60cceada805025ab216a18b';TREE='e3b972e1166dc280f12ffde8afb1cb370a3fd9de'
FRESH='7f9043b6f1191fa41489e22ec8811abf18aeed8610b895bbdabeb94225b684d6'
PR='55698d193ff250740b5712b4826e2799bb9f08787e32f8cb03d00f391ba7695f'
MAIN='1ae3079d465a110c4b05547a0bcbe5c21b54422493a613201486a56b3eecd4d2'
ORIGIN={'run': 52274251819, 'job': 161658476092, 'artifact': 18042885744, 'artifactName': 'r85-combined-fresh-web', 'originalBytes': 6294623, 'originalSha256': '92768d820ffc379932cb152c5bc427364f47e6143117c70ce10dcb1a446a431c', 'wholeProviderConclusion': 'failure', 'scopedProducerConclusion': 'success', 'actualPriorWasmCompile': True, 'separateStudioRecoveryRun': 52276922499, 'separateStudioRecoveryConclusion': 'success', 'separateStudioRecoveryJob': 161667353278, 'separateStudioRecoveryArtifact': 18043136314, 'separateStudioRecoveryOriginal': {'bytes': 3201340, 'sha256': '20babf9c935634eb402fc164420bb6022a70aad62149f3d534fdab52b31eafea'}, 'separateStudioRecoveryIndependentReceipt': {'bytes': 128514, 'sha256': '06439b90415157e5f143dd37b07a975c438237bfdfe55e88166ea1013c6b2961'}, 'acceptedMainQualityRun': '52285089901', 'acceptedMainSource': '3f928c115d7b200ce60cceada805025ab216a18b', 'acceptedMainTree': 'e3b972e1166dc280f12ffde8afb1cb370a3fd9de', 'acceptedMainIndependentReceiptSha256': '1ae3079d465a110c4b05547a0bcbe5c21b54422493a613201486a56b3eecd4d2', 'acceptedMainCrossOwnerReceiptSha256': 'bbbfaac107e1f01c863c5394fd7c01e9b5fb17f8084bcf9f5fdfcd733559bc92', 'acceptedOrdinaryPrQualityRun': 52278945998, 'acceptedOrdinaryPrIndependentReceiptSha256': '55698d193ff250740b5712b4826e2799bb9f08787e32f8cb03d00f391ba7695f', 'strictHostedReceiptSha256': '36fc9338baec7f5d14059b365e955688648ba9a10ee666b992b855acd05e8e3e'}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def pairs(xs):
 d={}
 for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
 return d
L=lambda b:json.loads(b,object_pairs_hook=pairs)
def git(repo,rev,n):return subprocess.check_output(['git','-C',str(repo),'show',rev+':'+n])
def read(repo,name,sha):
 b=(repo/'scripts/r86-sdk-closest-surface-old'/name).read_bytes();need(H(b)==sha,'independent admitted receipt '+name);return L(b)
def verify(repo,prior_dir):
 repo,prior_dir=Path(repo).resolve(),Path(prior_dir).resolve();need(re.fullmatch('[0-9a-f]{64}',MAIN) is not None,'exact prior main independent receipt must be bound')
 need(not prior_dir.is_relative_to(repo),'separate downloaded prior evidence')
 d=read(repo,'prior-fresh-actual.json',FRESH);pr=read(repo,'prior-practual.json',PR);main=read(repo,'prior-main-actual.json',MAIN)
 need(d['allExact'] and d['provider']==dict(artifact=18042885744,conclusion='failure',job=161658476092,run=52274251819,scopedWebConclusion='success') and d['originalProviderFailureRetained'] and d['scopedProducerOnly'] and d['originalFailure']['studioHardJoinConclusion']=='failure' and d['actualArchive']==dict(bytes=6294623,sha256=ORIGIN['originalSha256']) and d['source']=='80863cc3e589a73a95315fab0b5e708a4095ed23' and d['sourceTree']=='a7bc42b0de77e129a7faee25ae201b96f87d50ab','exact scoped actual R85 producer and originally failed shared job')
 need(pr['allExact'] and pr['source']=='7bb7f0535e18b1023f9f2ed49dee47d66310aed5' and pr['tree']==TREE and pr['run']==52278945998 and main['allExact'] and main['source']==BASE and main['tree']==TREE and main['run']==int(ORIGIN['acceptedMainQualityRun']) and main['acceptedPrIndependentReceipt']==M((repo/'scripts/r86-sdk-closest-surface-old/prior-practual.json').read_bytes()),'exact separately admitted same tree PR and current main')
 need(all(main[k]==pr[k]==v for k,v in [('sdkTests',789),('installedTests',421),('installedTapBlocks',56),('strictTypeFixtures',48),('boundInputs',344),('boundOutputs',11),('stampRows',355),('all70Exact',True),('all58WitnessesExact',True)]) and main['markerGroups']==pr['markerGroups'] and len(main['markerGroups'])==44 and main['newCanonicalMarkerGroups']==pr['newCanonicalMarkerGroups'] and len(main['newCanonicalMarkerGroups'])==2 and main['lessons']==pr['lessons'] and len(main['lessons'])==9,'actual main+PR same SDK/raw/lessons')
 studio=read(repo,'prior-studio-recovery-actual.json',ORIGIN['separateStudioRecoveryIndependentReceipt']['sha256'])
 q=studio['actualProvider'];need(len((repo/'scripts/r86-sdk-closest-surface-old/prior-studio-recovery-actual.json').read_bytes())==ORIGIN['separateStudioRecoveryIndependentReceipt']['bytes'] and all(studio[k] for k in ('all276OriginalCrc','all275ManifestRowsExact','all247CurrentCompleteRaw','soleHelperEnvironmentRepairExactInverse')) and q['run']==ORIGIN['separateStudioRecoveryRun'] and q['job']==ORIGIN['separateStudioRecoveryJob'] and q['artifact']==ORIGIN['separateStudioRecoveryArtifact'] and q['original']==ORIGIN['separateStudioRecoveryOriginal'] and q['terminalStatus']==q['studioHardJoinStatus']=='success' and q['terminalLogVerified'] and studio['lineage'][1]==dict(commit=d['source'],tree=d['sourceTree']),'separate actual Studio-only recovery success, not prior failed shared job')
 for n,h in studio['exactCurrentStudioInputClosure']['files'].items():need(H(git(repo,BASE,n))==h,'prior accepted Studio input '+n)
 cross=read(repo,'prior-main-cross-owner-join.json',ORIGIN['acceptedMainCrossOwnerReceiptSha256'])
 need(cross['allExact'] and cross['allRawMapsExact'] and cross['noDuplicateRepack'] and cross['source']==BASE and cross['tree']==TREE and cross['independentSdkMainReceipt']==M((repo/'scripts/r86-sdk-closest-surface-old/prior-main-actual.json').read_bytes()) and cross['independentNoRepackReceipt']==main['independentDistributionReceipt'] and cross['separateRepackActual']['byteIdentical'] and cross['separateRepackActual']['newRepackExecuted'] and {k:cross['separateRepackActual'][k] for k in ('bytes','sha256')}==cross['inner']=={k:main['distribution'][k] for k in ('bytes','sha256')},'separate actual current main physical gitless repack cross-owner join and exact SDK/distribution map')
 need(main['originalSharedFailureRetained'] and pr['originalSharedFailureRetained'] and main['priorScopedProviderConclusion']==pr['priorScopedProviderConclusion']==d['provider'],'actual ordinary and prior scoped failure provenance exact')
 for k,k2 in [('canonicalArchive','actualCanonicalArchive'),('canonicalReport','actualCanonicalReport'),('canonicalEmission','actualEmission')]:need(main[k]==pr[k]==d[k2],'canonical actual '+k)
 actual={}
 for f in sorted(prior_dir.rglob('*')):
  need(not f.is_symlink(),'unexpected downloaded symlink')
  if f.is_dir():continue
  need(f.is_file(),'nonregular downloaded artifact')
  n=f.relative_to(prior_dir).as_posix();actual[n]=M(f.read_bytes())
 need(actual==d['allArchiveMembers'] and len(actual)==108,'all108 extracted prior artifact raw names/bytes exact to original independently admitted outer ZIP')
 p=prior_dir/'dist/r85-combined-fresh-web';s=L((p/'strict-receipt.json').read_bytes());need(s==d['strict'] and M((p/'strict-receipt.json').read_bytes())==d['actualStrict'] and all(s[k]==v for k,v in [('sdkTests',789),('installedTests',421),('installedTapBlocks',56),('installedTypeFixtures',48),('all58Witnesses',True),('allNinePriorLessonSemanticsExact',True),('retainedWitnesses',56),('retainedRawMarkerGroups',42),('inputCount',344),('outputCount',11),('allExact',True),('priorHistoricalWholeProviderFailureRetained',True),('priorR83V1FailedRetained',True),('originalR85V1NativeFailureRetained',True)]),'exact actual strict receipt, historical R83 failure remains')
 report=L((p/'npm/web-package-report.json').read_bytes());archive=(p/'npm/tria-rs-web-1.0.0.tgz').read_bytes();em=L((p/'sdk-emission.json').read_bytes());need(M(archive)==d['actualCanonicalArchive'] and M((p/'npm/web-package-report.json').read_bytes())==d['actualCanonicalReport'] and M((p/'sdk-emission.json').read_bytes())==d['actualEmission'],'exact canonical prior actual package/report/emission')
 files={}
 with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz')as t:
  for x in t:
   n=x.name.removeprefix('package/');name=PurePosixPath(x.name);need(x.isfile() and x.name.startswith('package/') and not name.is_absolute() and all(y not in ('','.','..')for y in n.split('/')) and '\\' not in n and n not in files,'exact safe prior tar');b=t.extractfile(x).read();need(len(b)==x.size,'exact full member');files[n]=b
 need(len(files)==len({n.casefold()for n in files})==70 and {n:M(b)for n,b in files.items()}==d['packageMembers'] and report['files']==[dict(path=n,**M(b))for n,b in sorted(files.items())] and report['unpackedBytes']==sum(map(len,files.values()))==9710782,'all70 prior canonical package raw exact')
 need(H(json.dumps([[n,H(b)]for n,b in sorted(files.items())],sort_keys=True,separators=(',',':')).encode())=='909080ad9ded240fa35b0c761af9dd403bffea74be51b8b377b17fc6dcc400fe','exact inventory hash')
 for n,b in files.items():
  if n.startswith('dist/'):need(H(b)==em['outputHashes'][n],'actual emitted '+n)
  else:need(b==git(repo,BASE,'packages/tria-web/'+n)==(repo/'packages/tria-web'/n).read_bytes(),'direct accepted package '+n)
 binding=L(files['wasm/BUILD_BINDING.json']);need(binding['inputs']['files']==d['allCompilerInputs'] and binding['outputs']==d['allBoundOutputs'] and binding['inputs']['sha256']=='d266c78e02fd6ff5f965b132080ef231f98dad0f5253193cef1e53419fec855f' and len(binding['inputs']['files'])==344 and len(binding['outputs'])==11,'exact prior compiler input+output bound')
 for n,h in {**d['allCompilerInputs'],**d['allBoundOutputs']}.items():need(H(git(repo,BASE,n))==h,'direct accepted source '+n)
 need(files['wasm/SOURCES.sha256']==''.join(f'{h}  {n}\n'for n,h in sorted({**d['allCompilerInputs'],**d['allBoundOutputs']}.items())).encode(),'exact complete source stamp')
 return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,acceptedMainPhysicalRepackExact=True,priorRawMembers=108,priorHistoricalWholeProviderFailureRetained=True,priorOriginalSharedFailureRetained=True,separateStudioRecoverySuccess=True,origin=ORIGIN,compilerInputs=344,boundOutputs=11,sdkTests=789,installedTests=421,installedTapBlocks=56,installedTypeFixtures=48,canonicalWitnesses=58,rawMarkerGroups=44,lessons=9,packageMembers=70,priorFreshIndependentReceipt=M((repo/'scripts/r86-sdk-closest-surface-old/prior-fresh-actual.json').read_bytes()),priorMainIndependentReceipt=M((repo/'scripts/r86-sdk-closest-surface-old/prior-main-actual.json').read_bytes()),priorPrIndependentReceipt=M((repo/'scripts/r86-sdk-closest-surface-old/prior-practual.json').read_bytes()),priorStudioRecoveryReceipt=M((repo/'scripts/r86-sdk-closest-surface-old/prior-studio-recovery-actual.json').read_bytes()),artifactMembers=actual,newWasmCompile=False,newPackageBuild=False)
if __name__=='__main__':print(json.dumps(verify(*sys.argv[1:]),sort_keys=True,indent=2))
