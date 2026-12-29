#!/usr/bin/env python3
"""Exact R94 old canonical selected-source and existing R93 actual archive join."""
import argparse,hashlib,json,os,re,subprocess,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'source-pins.json').read_bytes())
PR=json.loads((HERE/'prior-r93-actual.json').read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def text(repo,*args):return git(repo,*args).decode().strip()
def commit(repo,c,t,parents=None):
    assert re.fullmatch('[0-9a-f]{40}',c)and re.fullmatch('[0-9a-f]{40}',t),'immutable source identity required'
    b=git(repo,'cat-file','commit',c);assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
    l=b.split(b'\n\n',1)[0].splitlines();assert l[0]==b'tree '+t.encode()
    p=[x[7:].decode()for x in l if x.startswith(b'parent ')]
    if parents is not None:assert p==parents
    return {'commit':c,'tree':t,'parents':p}
def snap(repo,ref):
    raw=git(repo,'ls-tree','-r','-z',ref,'--',*P['focus']);rows={}
    for r in raw.rstrip(b'\0').split(b'\0'):
        a,n=r.split(b'\t');mode,kind,id=a.decode().split();path=n.decode()
        assert mode=='100644'and kind=='blob'and path not in rows
        b=git(repo,'show',ref+':'+path);assert blob(b)==id
        rows[path]={'mode':mode,'blob':id,**info(b)}
    return {'closure':{**info(raw),'entries':len(rows)},'files':rows}
def projected():
    assert info((HERE/'prior-r93-actual.json').read_bytes())==P['priorCompact']
    prior={'closure':PR['focusedClosure'],'files':PR['focusedFiles']};assert prior['closure']==P['baseClosure'] and len(prior['files'])==75
    f=P['fixture'];assert f['path']not in prior['files']
    rows={**prior['files'],f['path']:{k:v for k,v in f.items()if k!='path'}}
    raw=b''.join(f'{v["mode"]} blob {v["blob"]}\t{k}'.encode()+b'\0'for k,v in sorted(rows.items()))
    result={'closure':{**info(raw),'entries':len(rows)},'files':rows};assert result['closure']==P['projectedCanonicalClosure'] and len(rows)==76
    return prior,result
def preflight(repo):
    prior,wanted=projected()
    b,t=P['acceptedBase'],P['acceptedBaseTree'];base=commit(repo,b,t,P['acceptedParents'])
    old=PR['original'];n=commit(repo,old['normalized'],old['normalizedTree']);h=commit(repo,old['helper'],old['helperTree'],[old['normalized']])
    assert snap(repo,b)==snap(repo,old['normalized'])==snap(repo,old['helper'])==prior
    return prior,wanted,[base,n,h]
def prior_archive(root):
    old=PR['original'];assert old['scopeProviderSuccess'] and len(old['members'])==123 and old['archive']=={'bytes':158158,'sha256':'f4004155f94f0d42bc0e38476b05bef3764751bbe8d95656354117cb6e1d0286'}
    files=list(root.iterdir());assert all(p.is_file()and not p.is_symlink()for p in files)
    assert {p.name for p in files}==set(old['members'])
    for p in files:
        b=p.read_bytes();assert {**info(b),'crc32':f'{zlib.crc32(b):08x}'}==old['members'][p.name],p.name
    rows={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  (?:\./)?([A-Za-z0-9_.-]+)',line);assert m and m[2]not in rows,m;rows[m[2]]=m[1]
    assert len(rows)==122 and rows=={n:v['sha256']for n,v in old['members'].items()if n!='SHA256SUMS'}
    assert (root/'runner.exit').read_bytes()==(root/'verify.exit').read_bytes()==(root/'verify.tee.exit').read_bytes()==b'0\n'
    raw=(root/'verify.log').read_bytes();assert info(raw)=={k:v for k,v in PR['ownerActualReceipt'].items()if k!='crc32'}
    r=json.loads(raw);assert r['classification']=='actual_r93_mat4_corrected_runtime_and_full_retained_complete'and r['actualNativeRuntime']is True and r['actualRuntimePass']==26 and r['actualRuntimeFail']==0 and r['actualRawRows']==44 and r['actualRetainedNamed']==246 and r['actualPriorNativeRawRows']==360
    s=json.loads((root/'source.log').read_bytes());assert s==r['source']and s['helper']==old['helper']and s['helperTree']==old['helperTree'] and s['focusedClosure']==PR['focusedClosure']and s['focusedFiles']==PR['focusedFiles']
    for p,v in r['profiles'].items():
        groups={'mat4':v['mat4'],**v['retained']};assert set(groups)==set(PR['profiles'][p])
        for k,g in groups.items():
            assert {x:g[x]for x in ('summary','raw','log','exit')}==PR['profiles'][p][k]
            assert info((root/f'{p}-{k}.log').read_bytes())==g['log'] and (root/f'{p}-{k}.exit').read_bytes()==(root/f'{p}-{k}.tee.exit').read_bytes()==b'0\n'
    return dict(classification='downloaded_exact_admitted_r93_archive_members_no_historical_runtime',run=old['run'],job=old['job'],artifact=old['artifact'],historicalOuterArchive=old['archive'],independentReceipt=PR['productionIndependentReceipt'],ownerReceipt=info(raw),members=123,manifestRows=122,retainedNamedPerProfile=136,retainedRawPerProfile=202,originalProviderSuccess=True)
def verify(repo,root):
    assert P['status']=='bound_exact_accepted_main_and_canonical','unbound helper cannot claim actual'
    prior,wanted,chain=preflight(repo)
    can,ct=P['canonical'],P['canonicalTree'];chain.append(commit(repo,can,ct,[P['acceptedBase']]))
    head=text(repo,'rev-parse','HEAD');ht=text(repo,'rev-parse','HEAD^{tree}');assert head==os.environ['GITHUB_SHA'];chain.append(commit(repo,head,ht,[can]))
    assert not git(repo,'status','--porcelain','--untracked-files=no')and snap(repo,can)==snap(repo,head)==wanted
    assert git(repo,'diff','--name-status',P['acceptedBase'],can,'--',*P['focus']).decode().splitlines()==['A\t'+P['fixture']['path']]
    for n,v in wanted['files'].items():
        b=git(repo,'show',can+':'+n);p=repo/n;assert p.is_file()and not p.is_symlink()and p.read_bytes()==b==git(repo,'show',head+':'+n);assert {**info(b),'blob':blob(b),'mode':v['mode']}==v
    return dict(classification='actual_r94_old_exact_focused_source',chain=chain,scope=wanted,prior=prior_archive(root),historicalNativeRerun=False)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('prior',type=Path,nargs='?');ap.add_argument('--predict',action='store_true');ap.add_argument('--repo',type=Path,default=Path.cwd());a=ap.parse_args();repo=a.repo.resolve()
    if a.predict:
        prior,wanted=projected()
        if (repo/'.git').exists():preflight(repo)
        print(json.dumps({'classification':'PREDICTION_ONLY_NOT_ACTUAL','base':prior['closure'],'canonical':wanted['closure']},sort_keys=True,indent=2));return
    assert a.prior and a.prior.is_dir();print(json.dumps(verify(repo,a.prior),sort_keys=True,indent=2))
if __name__=='__main__':main()
