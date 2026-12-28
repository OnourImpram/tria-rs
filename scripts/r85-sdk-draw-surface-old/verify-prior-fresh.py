#!/usr/bin/env python3
"""Replay exact admitted R84 raw Web artifact; downloaded extraction only, no build/pack/runtime."""
import hashlib,io,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
BASE='457442ffcc8a72b912d4af3f8e7e06dae65bce15';TREE='1655d5948d62fb8326de259f311009637efb0588'
FRESH='c0dccc1fa7ba3e7aec3c07df7d7d055b0777c830a3fb6cd8f0ba41c0cc64c685'
PR='e096d5ce5ec967bb6259dbfbe4a8e1167eaa1acf8148ce7d56688ed2ebe69456'
MAIN='7f87fb7761c8d3cd6dcc38fa1e338425c5874dc682cdd1b0e8449dc525d0949e'
ORIGIN=dict(run=52250456216,job=161580292585,artifact=18030239516,artifactName='r84-combined-fresh-web',originalBytes=6232606,originalSha256='2cfe0b681d1ea136f647bd16e559c75b621c26b9fdcdaa4ce9c8d6c849f26905',wholeProviderConclusion='success',scopedProducerConclusion='success',actualPriorWasmCompile=True,acceptedMainQualityRun=52258403371,acceptedMainSource=BASE,acceptedMainTree=TREE,acceptedMainIndependentReceiptSha256=MAIN,acceptedOrdinaryPrQualityRun=52252500194,acceptedOrdinaryPrIndependentReceiptSha256=PR)
def need(ok,msg):
 if not ok:raise ValueError(msg)
def pairs(xs):
 d={}
 for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
 return d
L=lambda b:json.loads(b,object_pairs_hook=pairs)
def git(repo,rev,n):return subprocess.check_output(['git','-C',str(repo),'show',rev+':'+n])
def read(repo,name,sha):
 b=(repo/'scripts/r85-sdk-draw-surface-old'/name).read_bytes();need(H(b)==sha,'independent admitted receipt '+name);return L(b)
def verify(repo,prior_dir):
 repo,prior_dir=Path(repo).resolve(),Path(prior_dir).resolve();need(re.fullmatch('[0-9a-f]{64}',MAIN) is not None,'exact prior main independent receipt must be bound')
 need(not prior_dir.is_relative_to(repo),'separate downloaded prior evidence')
 d=read(repo,'prior-fresh-actual.json',FRESH);pr=read(repo,'prior-practual.json',PR);main=read(repo,'prior-main-actual.json',MAIN)
 need(d['allExact'] and d['provider']==dict(artifact=18030239516,conclusion='success',job=161580292585,run=52250456216) and d['actualArchive']==dict(bytes=6232606,sha256=ORIGIN['originalSha256']) and d['source']=='482d53d408cb14264d4c13002472ff3fbb190a06' and d['sourceTree']=='e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3','exact actual admitted fresh R84 source and origin')
 need(pr['allExact'] and pr['source']=='cf21268dcb7795dc030c13966c9914de27421905' and pr['tree']==TREE and pr['run']==52252500194 and main['allExact'] and main['source']==BASE and main['tree']==TREE and main['run']==52258403371 and main['acceptedPrIndependentReceipt']==M((repo/'scripts/r85-sdk-draw-surface-old/prior-practual.json').read_bytes()),'exact separately admitted same tree PR and current main')
 need(all(main[k]==pr[k]==v for k,v in [('sdkTests',777),('installedTests',409),('installedTapBlocks',54),('strictTypeFixtures',47),('boundInputs',336),('boundOutputs',11),('stampRows',347),('all70Exact',True),('all56WitnessesExact',True)]) and main['markerGroups']==pr['markerGroups'] and len(main['markerGroups'])==42 and main['lessons']==pr['lessons'] and len(main['lessons'])==9,'actual main+PR same SDK/raw/lessons')
 for k,k2 in [('canonicalArchive','actualCanonicalArchive'),('canonicalReport','actualCanonicalReport'),('canonicalEmission','actualEmission')]:need(main[k]==pr[k]==d[k2],'canonical actual '+k)
 actual={}
 for f in sorted(prior_dir.rglob('*')):
  need(not f.is_symlink(),'unexpected downloaded symlink')
  if f.is_dir():continue
  need(f.is_file(),'nonregular downloaded artifact')
  n=f.relative_to(prior_dir).as_posix();actual[n]=M(f.read_bytes())
 need(actual==d['allArchiveMembers'] and len(actual)==121,'all121 extracted prior artifact raw names/bytes exact to original independently admitted outer ZIP')
 p=prior_dir/'dist/r84-combined-fresh-web';s=L((p/'strict-receipt.json').read_bytes());need(s==d['strict'] and M((p/'strict-receipt.json').read_bytes())==d['actualStrict'] and all(s[k]==v for k,v in [('sdkTests',777),('installedTests',409),('installedTapBlocks',54),('installedTypeFixtures',47),('all56Witnesses',True),('allNinePriorLessonSemanticsExact',True),('retainedWitnesses',54),('retainedRawMarkerGroups',40),('inputCount',336),('outputCount',11),('allExact',True),('priorHistoricalWholeProviderFailureRetained',True),('priorR83V1FailedRetained',True)]),'exact actual strict receipt, historical R83 failure remains')
 report=L((p/'npm/web-package-report.json').read_bytes());archive=(p/'npm/tria-rs-web-1.0.0.tgz').read_bytes();em=L((p/'sdk-emission.json').read_bytes());need(M(archive)==d['actualCanonicalArchive'] and M((p/'npm/web-package-report.json').read_bytes())==d['actualCanonicalReport'] and M((p/'sdk-emission.json').read_bytes())==d['actualEmission'],'exact canonical prior actual package/report/emission')
 files={}
 with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz')as t:
  for x in t:
   n=x.name.removeprefix('package/');name=PurePosixPath(x.name);need(x.isfile() and x.name.startswith('package/') and not name.is_absolute() and all(y not in ('','.','..')for y in n.split('/')) and '\\' not in n and n not in files,'exact safe prior tar');b=t.extractfile(x).read();need(len(b)==x.size,'exact full member');files[n]=b
 need(len(files)==len({n.casefold()for n in files})==70 and {n:M(b)for n,b in files.items()}==d['packageMembers'] and report['files']==[dict(path=n,**M(b))for n,b in sorted(files.items())] and report['unpackedBytes']==sum(map(len,files.values()))==9630858,'all70 prior canonical package raw exact')
 need(H(json.dumps([[n,H(b)]for n,b in sorted(files.items())],sort_keys=True,separators=(',',':')).encode())=='f924b0b20300d6bad507e54994d95e77a91e8bdc888601f9c937512918649f6b','exact inventory hash')
 for n,b in files.items():
  if n.startswith('dist/'):need(H(b)==em['outputHashes'][n],'actual emitted '+n)
  else:need(b==git(repo,BASE,'packages/tria-web/'+n)==(repo/'packages/tria-web'/n).read_bytes(),'direct accepted package '+n)
 binding=L(files['wasm/BUILD_BINDING.json']);need(binding['inputs']['files']==d['allCompilerInputs'] and binding['outputs']==d['allBoundOutputs'] and binding['inputs']['sha256']=='5068374a97374c2fb6fa096444780d454ac68ce522ea4f34698e9df79caa16ef' and len(binding['inputs']['files'])==336 and len(binding['outputs'])==11,'exact prior compiler input+output bound')
 for n,h in {**d['allCompilerInputs'],**d['allBoundOutputs']}.items():need(H(git(repo,BASE,n))==h,'direct accepted source '+n)
 need(files['wasm/SOURCES.sha256']==''.join(f'{h}  {n}\n'for n,h in sorted({**d['allCompilerInputs'],**d['allBoundOutputs']}.items())).encode(),'exact complete source stamp')
 return dict(allExact=True,acceptedMainCanonicalIdentityExact=True,priorRawMembers=121,priorHistoricalWholeProviderFailureRetained=True,origin=ORIGIN,compilerInputs=336,boundOutputs=11,sdkTests=777,installedTests=409,installedTapBlocks=54,installedTypeFixtures=47,canonicalWitnesses=56,rawMarkerGroups=42,lessons=9,packageMembers=70,priorFreshIndependentReceipt=M((repo/'scripts/r85-sdk-draw-surface-old/prior-fresh-actual.json').read_bytes()),priorMainIndependentReceipt=M((repo/'scripts/r85-sdk-draw-surface-old/prior-main-actual.json').read_bytes()),priorPrIndependentReceipt=M((repo/'scripts/r85-sdk-draw-surface-old/prior-practual.json').read_bytes()),artifactMembers=actual,newWasmCompile=False,newPackageBuild=False)
if __name__=='__main__':print(json.dumps(verify(*sys.argv[1:]),sort_keys=True,indent=2))
