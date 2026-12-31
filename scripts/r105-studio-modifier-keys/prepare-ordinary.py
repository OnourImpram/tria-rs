#!/usr/bin/env python3
"""Bind the existing same-job ordinary Pages output to its actual current Git source."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='e962137a1b61ae4a4b923966d8e082dcef0f54ac';BT='5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0'
HANDLER='d7b203c1a0f61829e16e1614fc8ba4cdd9d9dec220f896835988e52ace5d23bd'
OLD_HTML='6ccfa2942f7ca6fb7d642448c4f1f5cac4552dbe28e85d4fd863729bcd516954'
OLD='b0f3fb42513ada4198027f0f919535e5fafe38c5d7912d71ff9f333bb6e67d5e'
def need(v,m):
 if not v:raise ValueError(m)
def read(p):
 need(p.is_file()and not p.is_symlink()and p.resolve()==p,'literal regular '+str(p));return p.read_bytes()
def pairs(items):
 d={}
 for k,v in items:need(k not in d,'duplicate JSON key '+k);d[k]=v
 return d
J=lambda b:json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(not git(r,'status','--porcelain','--untracked-files=no'),'clean exact source');return dict(commit=c,tree=t)
def main():
 p=argparse.ArgumentParser()
 for n in ('host','source','pages','binding'):p.add_argument(n,type=Path)
 a=p.parse_args();t,r,pages,bp=map(lambda x:x.resolve(),(a.host,a.source,a.pages,a.binding));s=Path(__file__).resolve().parent
 host,source=ct(t),ct(r);runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
 need(host['commit']==os.environ['GITHUB_SHA']and runner['runId']>0 and runner['attempt']>0 and runner['job']=='build','actual ordinary hosted Pages build')
 need(t==r and host==source and source['commit']!=B,'ordinary current source and host same exact checkout')
 origin=read(s/'accepted-origin.json');o=J(origin);old=read(s/'accepted-old.json');prior=J(old)
 for q in (s/'accepted-origin.json',s/'accepted-old.json'):
  need(read(q)==git(t,'show','HEAD:'+q.relative_to(t).as_posix()),'literal current tracked proof input '+q.name)
 need(H(origin)=='eaddf95a583c752f354d3aad14263b1733a5b3632aff65287616e0e7c37c9862'and H(old)==OLD and o['source']==prior['source']==dict(commit=B,tree=BT),'literal independently admitted prior R104 origin and R105 OLD')
 need(prior['runId']==53043830464 and prior['jobId']==164249512802 and prior['artifactId']==18363025572 and runner['runId']not in (prior['runId'],o['compileOrigin']['runId'],53045439159),'actual ordinary current run, not prior old or isolated new')
 template=read(r/'apps/studio/index.html')
 need(template==git(r,'show','HEAD:apps/studio/index.html')and H(template)!=OLD_HTML,'literal current corrected Studio template, not OLD')
 start=b'// Keyboard shortcuts (1-9, 0 switch scenes;';end=b'new ResizeObserver('
 need(template.count(start)==template.count(end)==1 and template.index(start)<template.index(end)and H(template[template.index(start):template.index(end)])==HANDLER,'literal exact admitted modifier ownership block')
 frozen={}
 for n,q in o['sourceFiles'].items():
  if n=='apps/studio/index.html':continue
  data=read(r/n);need(M(data)==q and data==git(r,'show','HEAD:'+n),'literal retained prior fixture/browser input '+n);frozen[n]=q
 bb=read(bp);binding=J(bb)
 need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build')and M(bb)!=o['studio']['binding'],'actual fresh ordinary compiler binding, not accepted old binary')
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot,verify_binding
 from package import project,validate_studio,STUDIO
 from build_pages import collect_pages_static,validate_landing,verify_output
 names={n for n,_ in project(r)}
 need(names==set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'))-{'BUNDLE.json','SHA256SUMS'},'exact tracked ordinary source')
 static=collect_pages_static(r,names);expected=validate_landing(static);verify_output(static,pages,expected)
 verify_binding(r,names,'studio',binding,{STUDIO:pages/'studio/index.html'})
 need(binding['inputs']==input_snapshot(r,names,'studio'),'exact current compiler closure from actual same-job build')
 for n,h in binding['inputs']['files'].items():
  data=read(r/n);need(H(data)==h and data==git(r,'show','HEAD:'+n),'literal current input '+n)
 html=read(pages/'studio/index.html');m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
 need(m and len(html)<=8*1024*1024 and H(html)!=o['studio']['sha256']and html.count(start)==html.count(end)==1 and html[html.index(start):html.index(end)]==template[template.index(start):template.index(end)],'literal current corrected handler in actual built standalone')
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
 need(len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html'),'literal ordinary current embedded WASM')
 studio={**M(html),'binding':M(bb),'embeddedWasmSha256':H(wasm),'embeddedWasmBytes':len(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
 files={n:M(read(pages/n))for n in sorted(expected)}
 need(len(files)==37 and read(pages/'.nojekyll')==b'','exact current full 37 Pages output including hidden marker')
 print(json.dumps({'schema':'tria-r105-modifier-ordinary-prepared-v1','host':host,'source':source,'base':dict(commit=B,tree=BT),'runner':runner,'compileOrigin':runner,'studio':studio,'acceptedOrigin':M(origin),'acceptedOld':M(old),'template':M(template),'handlerBlockSha256':HANDLER,'files':files,'unchangedSourcePins':frozen,'reusedAcceptedMain':False,'reusedCurrentPagesBuild':True,'scope':'same-job ordinary fresh Pages output and complete compiler binding verified; no browser or extra compiler execution here'},sort_keys=True,indent=2))
if __name__=='__main__':main()
