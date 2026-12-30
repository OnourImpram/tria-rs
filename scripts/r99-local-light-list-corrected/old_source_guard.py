#!/usr/bin/env python3
"""Bound source-only old CPU gate; unbound definitions fail closed."""
import hashlib,json,os,pathlib,re,subprocess
from pathlib import Path
R=Path.cwd();HERE=Path(__file__).resolve().parent
P=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
B=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def need(ok,label):
    if not ok:raise ValueError(label)
def git(*a):return subprocess.check_output(['git',*a],cwd=R,env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
    b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode()and [p[7:].decode()for p in h if p.startswith(b'parent ')]==parents,'exact raw Git commit/tree/ordered parents '+c)
    return {'commit':c,'tree':t,'parents':parents,'raw':P(b)}
def scope(c):
    names=git('ls-tree','-r','--name-only','-z',c).decode().rstrip('\0').split('\0')
    return {n for n in names if n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.endswith('/Cargo.toml')or n.startswith(tuple('crates/'+k+'/'for k in ('tria-camera','tria-geometry','tria-math','tria-render','tria-scene')))}
def rows(p):
    b=p.read_bytes();out={}
    for l in b.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  (.+)',l);need(m is not None and m[2]not in out,'exact unique sha row')
        n=pathlib.PurePosixPath(m[2]);need(not n.is_absolute()and n.as_posix()==m[2]and '..'not in n.parts,'safe path')
        out[m[2]]=m[1]
    need(b==''.join(f'{v}  {k}\n'for k,v in sorted(out.items())).encode(),'canonical ordered source map')
    return b,out
def raster_after(v):
    for slot,indent,anchor in [(0,b'        ',b'let to_l = pt.position - pos;'),(1,b'        ',b'let prepared = if OPT_LOCAL {'),(2,b'                ',b'let to_frag = pos - sp.position;')]:
        old=indent+anchor+b'\n';need(v.count(old)==1,'only exact approved old hook anchor')
        ins=indent+b'#[cfg(test)]\n'+indent+b'if TRACK_LOCAL {\n'+indent+b'    r99_local_light_list_tests::visit('+str(slot).encode()+b');\n'+indent+b'}\n'
        v=v.replace(old,ins+old)
    return v+b'\n#[cfg(test)]\n#[path = "r99_local_light_list_tests.rs"]\nmod r99_local_light_list_tests;\n'
BASE='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6'
TREE='acf18318eb029c753c62fce635bb7348dee7d4f6'
BASE_PARENTS=['461e4883af1b18bb211d16abf94818899ffabd11','098b16a45be88902898a82ba35cb9a5962af7d13']
def build_manifest(c,paths):
    return ''.join(f"{P(git('show',c+':'+n))['sha256']}  {n}\n"for n in sorted(paths)).encode()
def check_binding(x,canonical,helper=None,disk=True):
    need(x['acceptedMain']=={'commit':BASE,'tree':TREE,'parents':BASE_PARENTS,'raw':{'bytes':1359,'sha256':'0077870c7e3d6cd7a2449c46fed012385a8bba692f7e5de4cb09426c8ed6cd0a'}},'exact accepted main pin')
    base_id=ident(BASE,TREE,BASE_PARENTS)
    need(base_id==x['acceptedMain'],'actual main identity')
    ct=x['canonical'];need(ct['commit']==canonical,'exact canonical identity')
    ct_id=ident(canonical,ct['tree'],[BASE])
    baseb,old=rows(HERE/'base-source.sha256')
    need(P(baseb)==x['baseManifest']=={'bytes':46424,'sha256':'463388a3645b5a0627e51e1606a3aa0a9da1ba1f62f4e6152ec188eb8141596a'}and len(old)==410 and set(old)==scope(BASE),'exact complete accepted 410 source closure')
    fixture=json.loads((HERE/'fixture-pins.json').read_bytes());need(len(fixture)==6 and sum(v['status']=='A'for v in fixture.values())==5 and fixture['crates/tria-render/src/raster.rs']['status']=='M','exact five additions and test-only raster hooks')
    cross=x['crossOwner'];need(type(cross)is dict and cross and not set(cross)&set(fixture),'exact root approved cross pin map, never wildcard')
    own_a={n for n,v in fixture.items()if v['status']=='A'}
    cross_a={n for n,v in cross.items()if v['status']=='A'}
    cross_m={n for n,v in cross.items()if v['status']=='M'}
    need(set(cross)==cross_a|cross_m and cross_m<=set(old)and not (own_a|cross_a)&set(old),'exact explicit cross source status')
    curset=scope(canonical);need(curset==set(old)|own_a|cross_a,'all focused canonical sources, only explicit additions')
    for n,h in old.items():
        v=git('show',BASE+':'+n);w=git('show',canonical+':'+n)
        need(P(v)['sha256']==h,'literal accepted focused source '+n)
        if n=='crates/tria-render/src/raster.rs':
            q=fixture[n];need(P(v)==q['before']and P(w)==q['after']and w==raster_after(v),'only exact three cfg(test) hook blocks and registration suffix')
        elif n in cross_m:
            q=cross[n];need(P(v)==q['before']and P(w)==q['after'] and v!=w,'exact explicit root approved cross M '+n)
        else:need(v==w,'all other focused source literal '+n)
    for n,q in {**fixture,**cross}.items():
        v=git('show',canonical+':'+n);need(P(v)==q['after'] and B(v)==q['blob'],'exact direct fixture blob '+n)
    current=build_manifest(canonical,curset)
    if helper is not None:
        need(scope(helper)==curset,'exact helper focused path set')
        for n in curset:
            v=git('show',canonical+':'+n);need(v==git('show',helper+':'+n)==(R/n).read_bytes(),'literal helper/canonical/disk source '+n)
    if disk:
        b,cr=rows(HERE/'canonical-source.sha256')
        need(b==current and P(b)==x['canonicalManifest']and set(cr)==curset,'exact bound canonical manifest')
    return {'base':base_id,'canonical':ct_id,'baseRows':len(old),'currentRows':len(curset),'baseManifest':P(baseb),'currentManifest':P(current),'crossOwner':cross,'allCurrentGitAndDiskLiteral':helper is not None},current
def main():
    x=json.loads((HERE/'source-pins.json').read_bytes());need(x['status']=='BOUND','unbound owner source may not run')
    head=git('rev-parse','HEAD').decode().strip()
    need(head==os.environ['GITHUB_SHA']and not git('status','--porcelain','--untracked-files=no'),'exact clean actual checkout')
    c=x['canonical']['commit'];ht=git('rev-parse','HEAD^{tree}').decode().strip()
    h=ident(head,ht,[c]);out,_=check_binding(x,c,head)
    hist=json.loads((HERE/'prior-r98-identity.json').read_bytes())
    need(hist['independentReceipt']=={'bytes':514371,'sha256':'89ce1316d34505eba0d5a43248ab455c81f1f59a2c1fb9f12a598c584214af1f'}and hist['original']['run']==52686842094 and hist['original']['job']==163054156007 and hist['original']['artifact']==18213962341 and hist['original']['terminal']=='SUCCESS','exact prior admitted scoped actual')
    print(json.dumps({'schema':'r99-old-cpu-source-v1',**out,'helper':h,'previousAdmittedActual':hist},sort_keys=True,indent=2))
if __name__=='__main__':main()
