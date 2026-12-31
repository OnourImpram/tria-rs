#!/usr/bin/env python3
"""Bind actual accepted R104 main deploy bytes, never a new compiler run."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='e962137a1b61ae4a4b923966d8e082dcef0f54ac';BT='5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0'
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
 need(host['commit']==os.environ['GITHUB_SHA']and runner['runId']>0 and runner['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',runner['job'])and git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B],'actual old test host direct B')
 need(source==dict(commit=B,tree=BT)and host!=source,'exact accepted R104 source')
 origin=read(s/'accepted-origin.json');o=J(origin);need(H(origin)=='eaddf95a583c752f354d3aad14263b1733a5b3632aff65287616e0e7c37c9862'and origin==git(t,'show','HEAD:'+(s/'accepted-origin.json').relative_to(t).as_posix()),'literal accepted origin')
 need(o['source']==source and o['compileOrigin']==dict(runId=53035158966,attempt=1,job='build')and runner['runId']!=o['compileOrigin']['runId'],'actual distinct accepted main build, not new build')
 for n,q in o['sourceFiles'].items():
  b=read(r/n);need(M(b)==q and b==git(r,'show','HEAD:'+n)and b==git(t,'show','HEAD:'+n),'literal accepted source, test host does not edit '+n)
 template=read(r/'apps/studio/index.html')
 start=b'// Keyboard shortcuts (1-9, 0 switch scenes;';end=b'new ResizeObserver('
 need(template.count(start)==template.count(end)==1 and H(template[template.index(start):template.index(end)])=='40bf0914361ed0cf0bdd7cd1f5da52f7443792fbf1d55c09aeeded4dac0dc319','exact old keyboard handler')
 bb=read(bp);binding=J(bb);need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build')and M(bb)==o['studio']['binding'],'exact prior actual main compiler binding')
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot,verify_binding
 from package import project,validate_studio,STUDIO
 from build_pages import collect_pages_static,validate_landing,verify_output
 names={n for n,_ in project(r)}
 need(names==set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'))-{'BUNDLE.json','SHA256SUMS'},'exact tracked source project')
 static=collect_pages_static(r,names);expected=validate_landing(static);verify_output(static,pages,expected)
 verify_binding(r,names,'studio',binding,{STUDIO:pages/'studio/index.html'})
 need(binding['inputs']==input_snapshot(r,names,'studio')and len(binding['inputs']['files'])==345 and binding['inputs']['sha256']=='fcbdddc33ab113886a0f292e758d97778f02bf5f029552d3d2de34c1826b6179','exact accepted main input closure')
 for n,h in binding['inputs']['files'].items():
  b=read(r/n);need(H(b)==h and b==git(r,'show','HEAD:'+n),'literal input '+n)
 html=read(pages/'studio/index.html');m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
 need(m and len(html)<=8*1024*1024 and html.count(start)==html.count(end)==1 and html[html.index(start):html.index(end)]==template[template.index(start):template.index(end)],'literal old handler in exact actual built HTML')
 with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
 need(len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html'),'literal actual accepted embedded WASM')
 studio={**M(html),'binding':M(bb),'embeddedWasmSha256':H(wasm),'embeddedWasmBytes':len(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
 need(studio==o['studio'],'exact accepted main emitted Studio only')
 files={n:M(read(pages/n))for n in sorted(expected)};need(files==o['pagesFiles']and len(files)==37 and read(pages/'.nojekyll')==b'','all 37 accepted deploy files literal')
 print(json.dumps({'schema':'tria-r105-modifier-old-prepared-v1','host':host,'source':source,'runner':runner,'compileOrigin':o['compileOrigin'],'studio':studio,'acceptedOrigin':M(origin),'files':files,'reusedAcceptedMain':True,'scope':'literal already-accepted R104 main deploy and compiler binding, no browser or extra compilation'},sort_keys=True,indent=2))
if __name__=='__main__':main()
