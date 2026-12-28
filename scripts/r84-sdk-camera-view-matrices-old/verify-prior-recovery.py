#!/usr/bin/env python3
"""R84 exact shared R83 prior V2 recovery source, accepted main canonical join; no compiler."""
from pathlib import Path,PurePosixPath
import hashlib,json,subprocess,sys
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
 if not v:raise ValueError(m)
def unique(pairs):
 d={}
 for k,v in pairs:need(k not in d,'duplicate JSON '+k);d[k]=v
 return d
L=lambda b:json.loads(b,object_pairs_hook=unique)
def verify(repo,prior):
 repo=Path(repo).resolve();prior=Path(prior).resolve();here=repo/'scripts/r84-sdk-camera-view-matrices-old'
 need(prior.is_dir() and not prior.is_relative_to(repo),'external exact shared prior download')
 p0=(here/'prior-recovery-pins.json').read_bytes();m0=(here/'prior-main-actual.json').read_bytes()
 need(M(p0)==dict(bytes=81456,sha256='d11a2cd974c6816dd479e432e6be2471b6680273f112a9c2674b581894662403') and M(m0)==dict(bytes=23232,sha256='f94d50e7bf6176c1fabd52bf49170c88fae232c853ce29482ff8f283447e1b24'),'immutable prior full producer/main raw pins')
 p=L(p0);m=L(m0)
 need(p['origin']==dict(run=52179638493,job=161353756426,artifact=18004735103,name='r83-combined-fresh-web-v2-recovery',conclusion='success',original=dict(bytes=6174165,sha256='478eb10169b800826d47a4e7554b047c23495283b69f7b6dc63feffe6b984c5b'),independent=dict(bytes=138610,sha256='9bcda96a56c02d5791e4c61ebe05bcabe570291af2c3881d40079c0d6f6a5cef')),'exact admitted R83 V2 scoped recovery original')
 need(m['allExact'] and m['source']==p['acceptedMain']['source']=='d47f6d9bacf63c297c522d0e72d538dd67d7a82f' and m['tree']==p['acceptedMain']['tree']=='3275c691c041c48e3860846cf98175831ffd4ded' and m['run']==p['acceptedMain']['qualityRun']==52228767930 and m['job']==p['acceptedMain']['job']==161511495070 and m['artifact']==p['acceptedMain']['artifact']==18025415201 and p['acceptedMain']['receipt']==M(m0) and m['acceptedPrActualNotTransferred'] and m['all54WitnessesExact'] and m['all70Exact'] and m['originalV1FailureRetained'] and m['actualV2WasmCompile'] is False,'exact admitted independent accepted main actual')
 need(m['canonicalArchive']==p['canonicalPackage'] and m['canonicalReport']==p['canonicalReport'] and m['canonicalEmission']==p['canonicalEmission'] and m['actualFreshIndependentReceipt']==p['origin']['independent'],'actual main canonical same prior V2; no main artifact download repeated')
 d={}
 for x in sorted(prior.rglob('*')):
  need(not x.is_symlink(),'no prior symlink')
  if x.is_file():
   n=x.relative_to(prior).as_posix();need(PurePosixPath(n).as_posix()==n and n.casefold() not in {k.casefold() for k in d},'no path collision')
   d[n]=M(x.read_bytes())
 need(len(d)==110 and d==p['all110Members'],'all110 exact original extracted prior files')
 e='dist/r83-combined-fresh-web/'
 for k,n in (('canonicalPackage','npm/tria-rs-web-1.0.0.tgz'),('canonicalReport','npm/web-package-report.json'),('canonicalEmission','sdk-emission.json'),('strictReceipt','strict-receipt.json')):
  need(d[e+n]==p[k],'exact immutable prior '+n)
 s=L((prior/(e+'strict-receipt.json')).read_bytes());need(s==p['strict'] and s['allExact'] and s['all54Witnesses'] and s['newWasmCompile'] is False and s['priorR83V1FailedRetained'] and s['priorR83V1StrictNotRun'] and s['priorR83V1OwnerFocusedNotRun'] and s['allCurrentPackageExceptReadmeExactV1'],'exact prior V2 success; original V1 failure, no new compile retained')
 w=L((prior/(e+'wasm-reused-v1.json')).read_bytes());need(w==p['originalCompiledScope'] and w['allExact'] and w['newWasmCompile'] is False and w['priorV1JobFailed'] and w['priorV1SdkFailed'] and w['priorV1StrictNotRun'] and w['priorV1FocusedOwnersNotRun'],'exact actual compiled byte provenance')
 bound=L((prior/'packages/tria-web/wasm/BUILD_BINDING.json').read_bytes());need(bound['inputs']['files']==p['bindingInputs'] and bound['outputs']==p['bindingOutputs'] and len(p['bindingInputs'])==330 and len(p['bindingOutputs'])==11,'exact 330+11 previous actual bound compiler maps')
 for n,h in {**p['bindingInputs'],**p['bindingOutputs']}.items():
  b=subprocess.check_output(['git','-C',str(repo),'show',m['source']+':'+n]);need(H(b)==h,'exact accepted main bound input/output '+n)
 return dict(allExact=True,priorV2Origin=p['origin'],priorRawMembers=110,acceptedMain=p['acceptedMain'],acceptedPr=p['acceptedPr'],priorV1FailureRetained=True,newWasmCompile=False,priorInputCount=330,priorOutputCount=11,canonicalPackage=p['canonicalPackage'],canonicalReport=p['canonicalReport'],canonicalEmission=p['canonicalEmission'],strictReceipt=p['strictReceipt'],fullMemberMapSha256=H(json.dumps(d,sort_keys=True,separators=(',',':')).encode()),acceptedMainCanonicalIdentityExact=True)
if __name__=='__main__':
 if len(sys.argv)!=3:raise ValueError('repo and prior exact downloaded directory required')
 print(json.dumps(verify(sys.argv[1],sys.argv[2]),sort_keys=True,indent=2))
