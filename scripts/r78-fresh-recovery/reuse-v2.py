#!/usr/bin/env python3
"""R78 V3 fixture-only actual compiled output reuse, no new Rust or Studio build."""
import argparse, hashlib, io, json, os, re, subprocess, sys, tarfile
from pathlib import Path
V2='ca01ede01161b7949b21c2042e667687a916ae67'
V2_TREE='9a8198cc405fcd0783657d3a115e530511329fdd'
V2_HELPER='f7d8d49d930fbd56e7eb9216ba2d67159b0fe676'
V2_HELPER_TREE='fc499a185738780f96ed420789b214adc968fc45'
V3='35034aeed9ebe88c396dc40a7f95110522b4b03b'
V3_TREE='9a4acaa8221c3abd5204d3f3c2e78b62ca0c62c3'
F='packages/tria-web/test/r78-raw-point-pixel.test.mjs'
C='scripts/npm_consumer.py'
OLD_F=(11201,'83cd4a50fa1640475d0713af8418d470fbcb76e078d7e64b98ed65a76102b1d2')
NEW_F=(11269,'dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48')
OLD_I='94d9367119816697fed773d23e25254903c425248fb2fcde4bb94dcbc7e0cf8b'
NEW_I='8bea424d1cd2a5af9ec6a79ddc09459bcb36f87b01c25ce218dec2a56ae580d9'
OLD_C=(127760,'8c3bbae80b7952ac79df4d5df85c3d7be1e401f8c8dac8e3ec8c2573eaf6ec59')
NEW_C=(127760,'0b11e6e4657cf2347147e42cdc5cba762d93b9e6e00ebde3c3d54abe216e4a4e')
PUBLIC='scripts/r78-fresh-recovery/producer-v2.json'
PUBLIC_SHA='7e667ea1ae131f5b7135b5452fed1668dca9a2d3dfefa920de02160fcc5edb61'
PREFIX='dist/r78-combined-fresh-web/'
CLOSURES={
 'web':(302,'4b84e19a46aeab4cd04269c95411e00978516b84895c31d61d1e884b92384900'),
 'studio':(239,'2a3f91fa508828e9684e10d0de589dc1a9cc462dc62c36dbaa6524711cc2135a'),
 'crates':(809,'cc5a1caa7af9ba34632481af70755430b2eb741c1b335941e2c0174df22dfb97')}
SUBS=(
 (b'return {...f,b,gold};',b'return {...f,baselineRgba:b,gold};',1),
 (b'const {e,b,gold}=f,types=',b'const {e,baselineRgba,gold}=f,types=',1),
 (b'assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),b);',b'assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),baselineRgba);',1),
 (b'assert.deepEqual(buffer(e),f.b);',b'assert.deepEqual(buffer(e),f.baselineRgba);',3))
def need(ok,msg):
 if not ok:raise ValueError(msg)
def h(b):return hashlib.sha256(b).hexdigest()
def m(b):return {'bytes':len(b),'sha256':h(b)}
def exact(b,p):return (len(b),h(b))==tuple(p)
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def dump(v):return (json.dumps(v,indent=2,sort_keys=True)+'\n').encode()
def unique(xs):
 d={}
 for k,v in xs:
  need(k not in d,'duplicate key '+k);d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def inventory(root):
 rows={}
 for p in sorted(root.rglob('*')):
  need(not p.is_symlink(),'unsafe path '+str(p))
  if p.is_dir():continue
  need(p.is_file(),'unsafe regular member');rows[p.relative_to(root).as_posix()]=m(p.read_bytes())
 return rows
def package(raw):
 rows={}
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
  for i in t:
   n=i.name.removeprefix('package/')
   need(i.isfile() and i.name.startswith('package/') and all(k not in ('','.','..') for k in n.split('/')) and '\\' not in n and n not in rows,'safe package member')
   rows[n]=t.extractfile(i).read()
 need(len(rows)==len(set(n.casefold() for n in rows))==70,'exact all70 regular members')
 return rows
def validate(repo,prior,out,mode):
 repo,prior,out=repo.resolve(),prior.resolve(),out.resolve()
 g=lambda *a:subprocess.check_output(['git','-C',str(repo),*a])
 show=lambda c,p:g('show',c+':'+p)
 head,ht,parent,pt=g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD^^{tree}').decode().splitlines()
 need(head==os.environ['GITHUB_SHA'] and (parent,pt)==(V3,V3_TREE),'exact current V3 helper parent')
 need(g('show','-s','--format=%H %T %P',V3).decode().strip()==' '.join((V3,V3_TREE,V2)) and g('rev-parse',V2+'^{tree}').decode().strip()==V2_TREE,'exact V3 fixture-only direct child')
 need(g('show','-s','--format=%H %T %P',V2_HELPER).decode().strip()==' '.join((V2_HELPER,V2_HELPER_TREE,V2)),'exact actual prior producer helper object')
 need(g('diff','--name-status','--no-renames',V2,V3).decode().splitlines()==['M\t'+F,'M\t'+C],'only known fixture and SHA pin changes')
 old,new=show(V2,F),show(V3,F)
 need(exact(old,OLD_F) and exact(new,NEW_F) and new==show(head,F)==(repo/F).read_bytes(),'exact prior/current fixture')
 restored=new
 for x,y,n in reversed(SUBS):
  need(restored.count(y)==n,'exact fixture repair occurrence');restored=restored.replace(y,x)
 need(restored==old and new.count(b'hit(e[API](48,36),f.b,')==1 and new.count(b'setVisible(f.b,')==2,'fixture identity references and all original literal assertions preserved')
 old,new=show(V2,C),show(V3,C)
 need(exact(old,OLD_C) and exact(new,NEW_C) and new==show(head,C)==(repo/C).read_bytes(),'exact prior/current whole witness script')
 need(new.count(NEW_F[1].encode())==new.count(NEW_I.encode())==1 and new.replace(NEW_F[1].encode(),OLD_F[1].encode()).replace(NEW_I.encode(),OLD_I.encode())==old,'exact two pinned fixture SHA literals inverse')
 public=(repo/PUBLIC).read_bytes();need(h(public)==PUBLIC_SHA and public==show(head,PUBLIC),'exact public provider-derived V2 receipt')
 rec=load(public);need(rec['schema']=='tria-r78-actual-v2-web-producer' and rec['source']=={'commit':V2,'tree':V2_TREE} and rec['helper']=={'commit':V2_HELPER,'tree':V2_HELPER_TREE},'exact actual V2 source/helper')
 need(rec['provider']['jobConclusion']=='failure' and rec['provider']['sdkExit']==rec['provider']['npmConsumerExit']==1 and rec['actualPartialPackage']['reportProduced'] is False,'prior V2 failed; no fabricated report or successful evidence')
 need(len(rec['archiveMembers'])==41 and inventory(prior)==rec['archiveMembers'],'all41 actual prior extracted members exact')
 E=prior/PREFIX
 need((E/'checkout.txt').read_bytes()==(V2_HELPER+'\n').encode() and (E/'sdk.exit').read_bytes()==(E/'npm-consumer.exit').read_bytes()==b'1\n','actual failed producer identity')
 need(all((E/(n+'.exit')).read_bytes()==b'0\n' for n in ('sdk-tee','npm-consumer-tee','gpu-clippy','gpu-clippy-tee','dependency-fetch','dependency-fetch-tee','dependency-cpu-tree','dependency-cpu-tree-tee','dependency-gpu-tree','dependency-gpu-tree-tee','notices','notices-tee')),'actual V2 non-test gates success')
 need((E/'source-pin.txt').read_text().splitlines().count('helper='+V2_HELPER)==1 and (E/'source-pin.txt').read_text().splitlines().count('helper_tree='+V2_HELPER_TREE)==1 and (E/'source-pin.txt').read_text().splitlines().count('product='+V2)==1 and (E/'source-pin.txt').read_text().splitlines().count('product_tree='+V2_TREE)==1,'actual V2 source pin')
 sdk=(E/'sdk.log').read_text();npm=(E/'npm-consumer.log').read_text()
 for k,n in {'tests':697,'suites':0,'pass':695,'fail':2,'cancelled':0,'skipped':0,'todo':0}.items():need(re.findall(r'^ℹ '+k+r' (\d+)$',sdk,re.M)==[str(n)],'actual V2 partial source counts')
 failed=rec['actualSdk']['failedTitles']
 need(re.findall(r'^✖ ([^\n]+) \([\d.]+ms\)$',sdk,re.M)==failed*2 and re.findall(r'^not ok (?:3|7) - (.*)$',npm,re.M)==failed and len(re.findall(r'^not ok ',npm,re.M))==2,'actual two V2 ordering failures only')
 need(sdk.count('r78-raw-point-pixel.test.mjs:130:35')==npm.count('r78-raw-point-pixel.test.mjs:130:35')==2 and sdk.count('actual: { nodeId: 1, occurrence: 1, vertex: 2, depth: 0.34375, position: [ 0.015625, -0.015625, 2 ], uv: [ 0.375, 0.625 ] }')==2 and sdk.count('expected: { nodeId: <Buffer ')==2,'actual prior fixture-only numeric/Buffer collision')
 a=[load(x) for x in re.findall(r'^R78_RAW_POINT_PIXEL (.*)$',sdk,re.M)]
 b=[load(x) for x in re.findall(r'^# R78_RAW_POINT_PIXEL (.*)$',npm,re.M)]
 need(a==b==rec['actualSdk']['retainedRawRows'] and len(a)==6,'exact partial actual six rows, no ordering synthetic claims')
 sys.path.insert(0,str(repo/'scripts'))
 from package import project
 from artifact_inputs import input_snapshot,verify_binding
 names={n for n,_ in project(repo,rebuilding_web=True)}
 snapshots={}
 for kind,(count,digest) in CLOSURES.items():
  snap=input_snapshot(repo,names,kind);fs=snap['files']
  need(len(fs)==count and h(canon(fs))==snap['sha256']==digest and all(h(show(V2,n))==h(show(V2_HELPER,n))==h(show(V3,n))==h(show(head,n))==h((repo/n).read_bytes())==d for n,d in fs.items()),'all direct and working '+kind+' inputs unchanged')
  snapshots[kind]={'count':count,'sha256':digest,'namesSha256':h(canon(sorted(fs)))}
 binding=(prior/'packages/tria-web/wasm/BUILD_BINDING.json').read_bytes();bind=load(binding)
 need(m(binding)==rec['binding'] and bind['mode']=='fresh_build' and bind['kind']=='web' and bind['inputs']==input_snapshot(repo,names,'web') and bind['outputs']==rec['outputs'] and len(bind['outputs'])==11,'exact unchanged original binding, no reseal')
 for n,d in bind['outputs'].items():
  data=(prior/n).read_bytes() if n in rec['generated'] else show(V3,n)
  need(h(data)==d,'exact output '+n)
  if n not in rec['generated']:need(data==show(V2,n)==(repo/n).read_bytes(),'unchanged notice output')
 need(len(rec['generated'])==10 and {n for n in rec['archiveMembers'] if n.startswith('packages/tria-web/wasm/')}==set(rec['generated']),'exact ten generated')
 stamp=(prior/'packages/tria-web/wasm/SOURCES.sha256').read_bytes()
 need(stamp==''.join(f'{d}  {n}\n' for n,d in sorted({**bind['inputs']['files'],**bind['outputs']}.items())).encode(),'exact unchanged stamp313')
 ar=(E/'npm/tria-rs-web-1.0.0.tgz').read_bytes();oldpkg=package(ar)
 need(m(ar)==rec['actualPartialPackage']['archive'] and {n:m(b) for n,b in oldpkg.items()}==rec['actualPartialPackage']['members'],'actual prior partial tar exact all70')
 emraw=(E/'sdk-emission.json').read_bytes();em=load(emraw)
 need(m(emraw)==rec['sdkEmission'] and len(em['sourceHashes'])==10 and len(em['outputHashes'])==30 and em['compiler']=='Version 6.0.2','actual prior TS emission')
 for n,b in oldpkg.items():
  if n.startswith('dist/'):need(h(b)==em['outputHashes'][n],'prior actual TS emitted '+n)
  elif n.startswith('wasm/'):need(b==(prior/'packages/tria-web'/n).read_bytes(),'prior actual generated '+n)
  else:need(b==show(V2,'packages/tria-web/'+n)==show(V3,'packages/tria-web/'+n)==show(head,'packages/tria-web/'+n),'unchanged direct prior package source '+n)
 need(all(h(show(V3,'packages/tria-web/'+n))==d for n,d in em['sourceHashes'].items()),'unchanged entire TS inputs')
 raw_names=sorted(n.removeprefix(PREFIX) for n in rec['archiveMembers'] if n.startswith(PREFIX) and not n.endswith('.tgz'))
 origin={'schema':'tria-r78-web-reuse-origin-v3','scope':'actual V2 compiled Web bytes reused; V2 SDK/installed failed, no report or final join; new V3 full SDK and canonical package mandatory','current':{'source':V3,'tree':V3_TREE,'helper':head,'helperTree':ht,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']},'actualProducer':{'source':rec['source'],'helper':rec['helper'],'provider':rec['provider'],'publicReceipt':m(public)},'closures':snapshots,'generated':rec['generated'],'binding':rec['binding'],'freshRustRebuild':False,'fixtureOnlyWithWitnessPins':True,'priorFailedSdk':rec['actualSdk'],'priorPartialPackage':rec['actualPartialPackage']['archive']}
 need(origin['current']['runId']>0 and origin['current']['runId']!=rec['provider']['run'] and origin['current']['attempt']>0 and origin['current']['job']=='fresh-web','distinct actual recovery host')
 if mode=='adopt':
  need(not g('status','--porcelain','--untracked-files=all'),'current tracked source clean before generated adoption')
  for n,pin in rec['generated'].items():
   dest=repo/n;data=(prior/n).read_bytes();need(dest.is_file() and not dest.is_symlink() and m(data)==pin,'safe exact original compiled output');dest.write_bytes(data)
  d=out/'producer-v2';d.mkdir(parents=True,exist_ok=False)
  for n in raw_names:
   dest=d/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((E/n).read_bytes())
  (out/'build-origin.json').write_bytes(dump(origin))
 else:
  need((out/'build-origin.json').read_bytes()==dump(origin) and inventory(out/'producer-v2')=={n:rec['archiveMembers'][PREFIX+n] for n in raw_names},'exact retained V2 raw logs and explicit origin')
  curar=(out/'npm/tria-rs-web-1.0.0.tgz').read_bytes();curpkg=package(curar)
  report=load((out/'npm/web-package-report.json').read_bytes())
  need(curpkg==oldpkg and report['archiveBytes']==len(curar) and report['archiveSha256']==h(curar) and report['files']==[{'path':n,**m(v)} for n,v in sorted(curpkg.items())],'new actual canonical report and all70 package bytes exactly equal prior partial tar')
  need((out/'sdk-emission.json').read_bytes()==emraw,'current actual TS emission identical to producer')
  need(all((out/(n+'.exit')).read_bytes()==b'0\n' for n in ('sdk','sdk-tee','npm-consumer','npm-consumer-tee')),'new actual source and installed exits')
  need(len({n for n in report if n.endswith('Witness')})==46 and report['rawPointPixelWitness']['sourceFixtureSha256']==NEW_F[1] and report['rawPointPixelWitness']['installedFixtureSha256']==NEW_I,'new actual 46 canonical witnesses including corrected exact fixture pins')
  receipt={'allExact':True,'origin':m((out/'build-origin.json').read_bytes()),'priorArchive':rec['actualPartialPackage']['archive'],'currentArchive':m(curar),'currentReport':m((out/'npm/web-package-report.json').read_bytes()),'sameAll70PackageMembers':True,'sameActualEmission':True,'sameCompiledWebBytes':True,'freshRustRebuild':False,'priorWholeJobRemainsFailed':True,'currentWitnesses':46}
  need(not (out/'reuse-verified.json').exists(),'no replacement of reuse receipt')
  (out/'reuse-verified.json').write_bytes(dump(receipt))
 wasm=repo/'packages/tria-web/wasm';need({p.relative_to(repo).as_posix():m(p.read_bytes()) for p in wasm.iterdir()}==rec['generated'],'complete identical current generated output directory')
 verify_binding(repo,{n for n,_ in project(repo)},'web',bind,{n:repo/n for n in bind['outputs']})
 print('R78 exact prior V2 compiled Web '+mode+' PASS; V2 whole job remains failed; no new Rust compilation')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--repo',required=True,type=Path);p.add_argument('--prior',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--mode',required=True,choices=('adopt','verify'));a=p.parse_args();validate(a.repo,a.prior,a.out,a.mode)
