#!/usr/bin/env python3
"""R95 prospective source and exact historical archive proof; unbound actual denied."""
import argparse,hashlib,json,os,re,subprocess,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'source-pins.json').read_bytes())
PR=json.loads((HERE/'prior-r94.json').read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def text(repo,*args):return git(repo,*args).decode().strip()
def commit(repo,c,t,parents=None):
    assert re.fullmatch('[0-9a-f]{40}',c)and re.fullmatch('[0-9a-f]{40}',t)
    b=git(repo,'cat-file','commit',c);assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
    h=b.split(b'\n\n',1)[0].splitlines();assert h[0]==b'tree '+t.encode()
    q=[r[7:].decode()for r in h if r.startswith(b'parent ')]
    if parents is not None:assert q==parents
    return dict(commit=c,tree=t,parents=q)
def snap(repo,ref):
    raw=git(repo,'ls-tree','-r','-z',ref,'--',*P['focus']);rows={}
    for r in raw.rstrip(b'\0').split(b'\0'):
        a,n=r.split(b'\t');mode,kind,id=a.decode().split();path=n.decode();assert mode=='100644'and kind=='blob'and path not in rows
        b=git(repo,'show',ref+':'+path);assert blob(b)==id;rows[path]=dict(mode=mode,blob=id,**info(b))
    return dict(closure=dict(entries=len(rows),**info(raw)),files=rows)
def projected():
    old=P['baseScope'];assert len(old['files'])==78 and len(PR['normalizedScope']['files'])==76
    assert all(old['files'][n]==v for n,v in PR['normalizedScope']['files'].items())
    f=P['fixture'];assert f['path']not in old['files'];rows={**old['files'],f['path']:{k:v for k,v in f.items()if k!='path'}}
    raw=b''.join(f'{v["mode"]} blob {v["blob"]}\t{k}'.encode()+b'\0'for k,v in sorted(rows.items()))
    result=dict(closure=dict(entries=len(rows),**info(raw)),files=rows)
    assert result['closure']==P['projectedCanonicalClosure']and len(rows)==79
    return old,result
def preflight(repo):
    old,wanted=projected()
    base=commit(repo,P['base'],P['baseTree'],P['baseParents'])
    n=PR['original'];normal=commit(repo,n['normalized'],n['normalizedTree'],P['priorR94Normalized']['parents']);helper=commit(repo,n['helper'],n['helperTree'],[n['normalized']])
    effective=commit(repo,'aa3764b2e4edfe97101aaeddc032ad12443b7c0e','4ededecd8fa3e056465ec9056ee8e883754f4792',['9fb36aa71b0a03410a38946e3b7bee393108e24b'])
    assert snap(repo,base['commit'])==snap(repo,normal['commit'])==snap(repo,helper['commit'])==snap(repo,effective['commit'])==old
    return wanted,[base,normal,helper,effective]
def prior_archive(root):
    old=PR['original'];assert old['scopeProviderSuccess'] and old['wholeOriginalRunFailureSeparate'] and old['archive']=={'bytes':136114,'sha256':'7a24abc7160a1f15e828ec6953f55777c496d4433c58602f3a3b62cda42b6cde'}
    files=list(root.iterdir());assert all(p.is_file()and not p.is_symlink()for p in files)and len(files)==129
    assert {p.name for p in files}==set(old['members'])
    for p in files:
        b=p.read_bytes();assert {**info(b),'crc32':f'{zlib.crc32(b):08x}'}==old['members'][p.name],p.name
    rows={}
    for l in (root/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==128 and rows=={n:v['sha256']for n,v in old['members'].items()if n!='SHA256SUMS'}
    assert (root/'runner.exit').read_bytes()==(root/'verify.exit').read_bytes()==(root/'verify.tee.exit').read_bytes()==b'0\n'
    raw=(root/'verify.log').read_bytes();assert info(raw)==PR['ownerReceipt']
    r=json.loads(raw);assert r['actualNativeRuntime']is True and r['actualRuntimePass']==28 and r['actualRuntimeFail']==0 and r['rawRows']==94 and r['retainedNamed']==272 and r['retainedRaw']==404
    s=json.loads((root/'source.log').read_bytes());assert s==r['source']and s['scope']==PR['normalizedScope']and any(v['commit']==old['helper']and v['tree']==old['helperTree']for v in s['chain'])
    for profile,e in r['profiles'].items():
        groups={'plane':e['plane'],**e['retained']};assert len(groups)==17 and set(groups)==set(PR['profiles'][profile])
        for k,g in groups.items():
            assert {a:g[a]for a in ('summary','raw','log')}==PR['profiles'][profile][k]
            assert info((root/f'{profile}-{k}.log').read_bytes())==g['log']and (root/f'{profile}-{k}.exit').read_bytes()==(root/f'{profile}-{k}.tee.exit').read_bytes()==b'0\n'
        assert sum(v['summary']['passed']for v in groups.values())==150 and sum(len(v['raw'])for v in groups.values())==249
    return dict(classification='downloaded_exact_admitted_r94_archive_members_no_historical_runtime',run=old['run'],job=old['job'],artifact=old['artifact'],historicalOuterArchive=old['archive'],independentReceipt=PR['independentReceipt'],ownerReceipt=info(raw),members=129,manifestRows=128,retainedNamedPerProfile=150,retainedRawPerProfile=249,originalScopeProviderSuccess=True,originalWholeRunFailureSeparate=True)
def verify(repo,root):
    assert P['status']=='bound_exact_accepted_main_and_canonical','unbound cannot claim actual'
    wanted,chain=preflight(repo)
    can=P['canonical'];chain.append(commit(repo,can,P['canonicalTree'],[P['base']]))
    head=text(repo,'rev-parse','HEAD');assert head==os.environ['GITHUB_SHA'];chain.append(commit(repo,head,text(repo,'rev-parse','HEAD^{tree}'),[can]))
    assert not git(repo,'status','--porcelain','--untracked-files=no')and snap(repo,can)==snap(repo,head)==wanted
    assert git(repo,'diff','--name-status',P['base'],can,'--',*P['focus']).decode().splitlines()==['A\t'+P['fixture']['path']]
    for n,v in wanted['files'].items():
        b=git(repo,'show',can+':'+n);p=repo/n;assert p.is_file()and not p.is_symlink()and p.read_bytes()==b==git(repo,'show',head+':'+n);assert dict(**info(b),blob=blob(b),mode=v['mode'])==v
    return dict(classification='actual_r95_old_exact_focused_source',chain=chain,scope=wanted,prior=prior_archive(root),historicalNativeRerun=False)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('prior',type=Path,nargs='?');a.add_argument('--predict',action='store_true');a.add_argument('--repo',type=Path,default=Path.cwd());p=a.parse_args()
    if p.predict:
        assert p.prior is None;old,wanted=projected();print(json.dumps(dict(classification='PREDICTION_ONLY_NOT_ACTUAL',base=old['closure'],canonical=wanted['closure']),sort_keys=True,indent=2))
    else:
        assert p.prior and p.prior.is_dir();print(json.dumps(verify(p.repo.resolve(),p.prior),sort_keys=True,indent=2))
