#!/usr/bin/env python3
"""Exact R114 preformat source, actual formatter-only scope and tracked Web outputs."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

p=argparse.ArgumentParser()
p.add_argument('phase',choices=['before','format','after'])
p.add_argument('--lane',type=pathlib.Path,required=True)
p.add_argument('--out',type=pathlib.Path,required=True)
p.add_argument('--pins',type=pathlib.Path,required=True)
a=p.parse_args()
L=a.lane.resolve()
O=a.out.resolve()
P=json.loads(a.pins.read_bytes())
B='216041ab156f258a369b1abb935aad893f6b170b'
T='9374c01b7231f9e8f816e9260d2a9f1841492c88'
H=lambda b:hashlib.sha256(b).hexdigest()
git=lambda *x:subprocess.check_output(['git','-C',str(L),*x])


def write(name,data):
    target=O/name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(data)


def emit(name,data):
    write(name,(json.dumps(data,sort_keys=True,indent=2)+'\n').encode())


def snapshot():
    sys.path.insert(0,str(L/'scripts'))
    from artifact_inputs import input_snapshot
    names=set(git('ls-files').decode().splitlines())
    assert len(names)==P['trackedCount']
    return {k:input_snapshot(L,names,k) for k in ('web','studio')}


def status_paths():
    rows=[x for x in git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0') if x]
    assert all(x.startswith(' M ') for x in rows),rows
    return {x[3:] for x in rows}


assert P['base']==B and P['tree']==T and len(P['rustSourceSHA256'])==14
if a.phase in ('before','format'):
    assert git('rev-parse','HEAD^{tree}').decode().strip()==T
    assert git('rev-parse','HEAD^').decode().strip()==B
if a.phase=='before':
    assert not status_paths()
    changed=set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').decode().splitlines())
    assert changed==set(P['sourceSHA256'])
    for n,h in P['sourceSHA256'].items():
        b=(L/n).read_bytes()
        assert H(b)==h and b==git('show','HEAD:'+n)
        if n in P['rustSourceSHA256']:
            assert h==P['rustSourceSHA256'][n]
            write('before/'+n,b)
    ss=snapshot()
    assert all({'count':len(x['files']),'sha256':x['sha256']}==P['compilerInputs'][k] for k,x in ss.items())
    emit('preformat-inputs.json',ss)
elif a.phase=='format':
    changed=status_paths()
    assert changed<=set(P['rustSourceSHA256']),changed
    pre={}
    post={}
    for n,h in P['rustSourceSHA256'].items():
        b=(O/'before'/n).read_bytes()
        v=(L/n).read_bytes()
        assert H(b)==h and b==git('show','HEAD:'+n)
        pre[n]=h
        post[n]=H(v)
        write('formatted/'+n,v)
    assert changed=={n for n in pre if pre[n]!=post[n]}
    # Current fixture guard pins must remain frozen here. Root independently
    # reviews actual formatting and re-pins only the current source if needed;
    # those observer scripts are excluded from the compiler closure.
    for n,h in P['sourceSHA256'].items():
        if n not in pre:
            assert H((L/n).read_bytes())==h
    write('format-only.patch',git('diff','--binary','--full-index'))
    emit('format-receipt.json',{'before':pre,'after':post,'changedRust':sorted(changed),
         'observerRepinDeferredToRoot':True,'runtimeClaim':False})
    emit('postformat-inputs.json',snapshot())
else:
    sys.path.insert(0,str(L/'scripts'))
    from artifact_inputs import WEB_REBUILD_FILES
    from web_sources import verify_current
    dirty=status_paths()
    assert dirty<=WEB_REBUILD_FILES
    fmt=json.loads((O/'format-receipt.json').read_bytes())
    assert all(H((L/n).read_bytes())==h for n,h in fmt['after'].items())
    assert all(H((L/n).read_bytes())==h for n,h in P['sourceSHA256'].items()
               if n not in fmt['after'] and n not in WEB_REBUILD_FILES)
    names=set(git('ls-files').decode().splitlines())
    ss=snapshot()
    assert ss==json.loads((O/'postformat-inputs.json').read_bytes())
    binding=verify_current(L,names,require_tracked=True)
    assert binding['mode']=='fresh_build' and binding['inputs']==ss['web'] and len(binding['outputs'])==11
    assert len(WEB_REBUILD_FILES)==13
    output={}
    for n in sorted(WEB_REBUILD_FILES):
        b=(L/n).read_bytes()
        write('generated/'+n,b)
        output[n]=H(b)
    assert all(output[n]==h for n,h in binding['outputs'].items())
    emit('producer-receipt.json',{'base':B,'preformatTree':T,
         'formattedSource':git('rev-parse','HEAD').decode().strip(),
         'formattedTree':git('rev-parse','HEAD^{tree}').decode().strip(),
         'closure':{k:{'count':len(x['files']),'sha256':x['sha256']} for k,x in ss.items()},
         'generated':output,'dirtyGenerated':sorted(dirty),'freshOutputs':11,
         'observerRepinDeferredToRoot':True,
         'studioBuildDeferredToMandatoryOrdinaryPages':True,'runtimeClaim':False})
