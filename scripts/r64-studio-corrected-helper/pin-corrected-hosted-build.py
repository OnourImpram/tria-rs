"""R64 corrected helper-only pin. Exact approved source and delta, fresh build.
No providerArtifact until upload; record actual hosted run/job/attempt."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--source',required=True,type=Path);p.add_argument('--preview',required=True,type=Path)
p.add_argument('--binding',required=True,type=Path);p.add_argument('--approved',required=True,type=Path)
p.add_argument('--approved-sha256',required=True);p.add_argument('--head',required=True);p.add_argument('--tree',required=True)
a=p.parse_args();source=a.source.resolve();preview=a.preview.resolve()
H=lambda b:hashlib.sha256(b).hexdigest()
C=lambda o:json.dumps(o,sort_keys=True,separators=(',',':')).encode()
G=lambda *x:subprocess.check_output(['git','-C',str(source),*x])
A='0ee78676809bbe507e9ff48d6924e01a017a0df1';AT='f948f958f91e5d276e5efb52dd2dd5108f98a4da'
OLD='c9f4c1351e01835b0ff21afa6cfebe2c9ea3f231ac85fa5e36bd523749828b61'
TEMPLATE='9c0de6bf75005602086768fc8b7fd4347271686d263a77344dd22b72e7e8de1a'
assert re.fullmatch('[0-9a-f]{64}',a.approved_sha256) and H(a.approved.read_bytes())==a.approved_sha256
q=json.loads(a.approved.read_bytes())
assert set(q)=={'schema','acceptedMain','acceptedTree','productCommit','productTree','studioInputCount','studioInputSha256','templateSha256','delta','acceptedInputs','productInputs','deltaSha256'}
assert q['schema']=='tria-r64-hierarchy-corrected-approval-v1' and q['acceptedMain']==A and q['acceptedTree']==AT
P,PT=q['productCommit'],q['productTree']
assert all(isinstance(x,str) and re.fullmatch('[0-9a-f]{40}',x) for x in (P,PT,a.head,a.tree))
assert G('rev-parse','HEAD').decode().strip()==a.head==os.environ['GITHUB_SHA']
assert G('rev-parse','HEAD^{tree}').decode().strip()==a.tree
assert G('rev-parse','HEAD^').decode().strip()==P and G('rev-parse',P+'^{tree}').decode().strip()==PT
assert G('rev-parse',A+'^{tree}').decode().strip()==AT and G('status','--porcelain','--untracked-files=no')==b''
assert q['templateSha256']==TEMPLATE
old,new=q['acceptedInputs'],q['productInputs']
assert len(old['files'])==213 and old['sha256']==H(C(old['files']))==OLD
assert len(new['files'])==q['studioInputCount'] and new['sha256']==H(C(new['files']))==q['studioInputSha256']
assert new['files']['apps/studio/index.html']==TEMPLATE
delta={'added':sorted(set(new['files'])-set(old['files'])),'removed':sorted(set(old['files'])-set(new['files'])),
 'changed':sorted(n for n in set(old['files'])&set(new['files']) if old['files'][n]!=new['files'][n])}
assert delta==q['delta'] and H(C(delta))==q['deltaSha256'] and 'apps/studio/index.html' in delta['changed']
for n,h in old['files'].items():assert H(G('show',A+':'+n))==h
for n,h in new['files'].items():
 b=G('show',P+':'+n);assert b==G('show',a.head+':'+n)==(source/n).read_bytes() and H(b)==h
names=set(G('ls-tree','-r','--name-only',a.head).decode().splitlines());sys.path.insert(0,str(source/'scripts'))
from artifact_inputs import input_snapshot,verify_binding
from build_pages import validate_studio,STUDIO
assert input_snapshot(source,names,'studio')==new and STUDIO=='dist/Tria-Studio.html'
assert not a.preview.is_symlink() and not a.binding.is_symlink()
built=preview/'studio/index.html';assert built.is_file() and not built.is_symlink() and built.resolve()==built
binding_bytes=a.binding.read_bytes();binding=json.loads(binding_bytes)
verify_binding(source,names,'studio',binding,{STUDIO:built})
assert binding['inputs']==new and binding['mode']=='fresh_build'
embedded=validate_studio(built);assert embedded==binding['embedded_wasm_sha256']
b=built.read_bytes();assert 0<len(b)<=8*1024*1024 and binding['outputs']=={STUDIO:H(b)}
run=int(os.environ['GITHUB_RUN_ID']);attempt=int(os.environ['GITHUB_RUN_ATTEMPT']);job=os.environ['GITHUB_JOB']
assert run>0 and attempt>0 and re.fullmatch('[A-Za-z0-9_-]+',job)
print(json.dumps({'mode':'hosted-corrected-build','sourceCommit':a.head,'sourceTree':a.tree,'productCommit':P,'productTree':PT,
 'acceptedMain':A,'acceptedTree':AT,'approvedSha256':a.approved_sha256,'studioDeltaSha256':q['deltaSha256'],
 'templateSha256':TEMPLATE,'studioSha256':H(b),'studioBytes':len(b),'studioInputCount':q['studioInputCount'],
 'studioInputSha256':q['studioInputSha256'],'studioBindingSha256':H(binding_bytes),'embeddedWasmSha256':embedded,
 'buildRunId':run,'buildRunAttempt':attempt,'buildJobName':job},indent=2))
