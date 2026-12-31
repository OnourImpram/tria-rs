#!/usr/bin/env python3
"""Validate exact accepted B Pages TAR and same-job Studio binding, no build."""
import argparse,hashlib,io,json,os,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,"literal regular "+str(p));return p.read_bytes()
def pairs(items):
    d={}
    for k,v in items:need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
J=lambda b:json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def main():
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('tar',type=Path);p.add_argument('pages',type=Path);a=p.parse_args()
    r=a.base.resolve();tarpath=a.tar.resolve();pages=a.pages.resolve();s=Path(__file__).resolve().parent
    def git(*xs):return subprocess.check_output(['git','-C',str(r),*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
    origin_bytes=read(s/'accepted-origin.json');origin=J(origin_bytes)
    need(H(origin_bytes)=='0ca8aaed979a0a320f6ae63e8862247cff84fb16315da9da1ffcf61f301b1e30','exact accepted main build origin')
    need(origin['source']==dict(commit='af32491d0322505f51a4ea17528c97a077cb59b8',tree='c2e4fdb7c212944e47befcc3dabb931e480b8f4a'),'canonical B')
    need(git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[origin['source']['commit'],origin['source']['tree']] and git('rev-list','--parents','-n','1','HEAD').decode().split()==[origin['source']['commit'],*origin['parents']] and not git('status','--porcelain','--untracked-files=no'),'exact clean source B and parents')
    for n,v in origin['sourceFiles'].items():
        b=read(r/n);need(M(b)==v and b==git('show','HEAD:'+n),'literal accepted B tool/source '+n)
    binding_bytes=read(s/'accepted-binding.json');binding=J(binding_bytes)
    mapbytes=read(s/'accepted-pages-map.json');files=J(mapbytes)
    need(M(binding_bytes)==origin['studio']['binding'] and M(mapbytes)==origin['previewMap'] and H(json.dumps(files,sort_keys=True,separators=(',',':')).encode())==origin['previewMapCanonicalSha256'],'exact prior same-job binding and 37-map')
    payload=read(tarpath)
    need(M(payload)=={k:origin['tar'][k]for k in ('bytes','sha256')},'exact main deployment TAR')
    need(not pages.exists()and not pages.is_relative_to(r),'isolated Pages materialization')
    parsed={};dirs=set();cursor=0
    with tarfile.open(fileobj=io.BytesIO(payload),mode='r:')as t:
        for i in t:
            need(not i.pax_headers and not i.linkname and i.offset==cursor and i.offset_data==cursor+512 and i.type in(tarfile.REGTYPE,tarfile.DIRTYPE),'contiguous ordinary TAR member')
            n=i.name.removeprefix('./');parts=n.split('/')
            need(n=='.' or (n and not n.startswith('/')and '\\' not in n and ':' not in n and all(x not in ('','.','..')for x in parts)and PurePosixPath(n).as_posix()==n),'safe member')
            need(n not in parsed and n not in dirs,'unique member')
            cursor=i.offset_data+((i.size+511)//512)*512
            if i.isdir():need(i.size==0,'ordinary directory');dirs.add(n);continue
            need(n in files and 0<=i.size<=8*1024*1024,'expected regular file')
            f=t.extractfile(i);need(f is not None,'literal file')
            with f:b=f.read(i.size+1)
            need(len(b)==i.size and M(b)==files[n],'literal retained accepted page '+n)
            parsed[n]=b
    need(sorted(dirs)==origin['tar']['directories'] and set(parsed)==set(files) and len(parsed)==37 and len(payload)-cursor>=1024 and not any(payload[cursor:]),'exact TAR inventory and zero-only padding')
    pages.mkdir(parents=True)
    for n,b in parsed.items():
        q=pages/n;q.parent.mkdir(parents=True,exist_ok=True)
        with q.open('xb')as f:f.write(b)
    sys.path.insert(0,str(r/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(r)}
    need(names==set(git('ls-files','-z').decode().rstrip('\0').split('\0'))-{'BUNDLE.json','SHA256SUMS'},'tracked project closure')
    static=collect_pages_static(r,names);expected=validate_landing(static);verify_output(static,pages,expected)
    need(len(static)==35 and len(expected)==37,'exact Pages inventory')
    verify_binding(r,names,'studio',binding,{STUDIO:pages/'studio/index.html'})
    need(binding['inputs']==input_snapshot(r,names,'studio')and len(binding['inputs']['files'])==342,'exact accepted compiler inputs')
    for n,h in binding['inputs']['files'].items():
        b=read(r/n);need(H(b)==h and b==git('show','HEAD:'+n),'literal current input '+n)
    need(M(parsed['studio/index.html'])=={k:origin['studio'][k]for k in ('bytes','sha256')}and validate_studio(pages/'studio/index.html')==origin['studio']['embeddedWasmSha256'],'literal retained Studio and embedded output')
    result={'schema':'tria-r104-studio-old-prepared-pages-v1','source':origin['source'],'acceptedOrigin':M(origin_bytes),'acceptedCompileOrigin':origin['compileOrigin'],'tar':M(payload),'files':files,'pagesFiles':len(parsed),'studio':origin['studio'],'priorBuildReused':True,'scope':'actual accepted old B output verified and materialized; no compiler or browser execution'}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__':main()
