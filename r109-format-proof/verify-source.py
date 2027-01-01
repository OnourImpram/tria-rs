#!/usr/bin/env python3
"""Exact ordinary source, formatter-only scope and tracked Web outputs."""
import argparse,hashlib,json,pathlib,subprocess,sys,re,shutil
p=argparse.ArgumentParser();p.add_argument('phase',choices=['before','format','after']);p.add_argument('--lane',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--pins',type=pathlib.Path,required=True);a=p.parse_args()
L=a.lane.resolve();O=a.out.resolve();P=json.loads(a.pins.read_bytes())
B='d2ce05970fe1e72fd85031e0190c756adf1bfb98';T='e558ea18ddccfb6cb8e3fa29df5b65c1bbb7c07c'
H=lambda b:hashlib.sha256(b).hexdigest()
git=lambda *x:subprocess.check_output(['git','-C',str(L),*x])
def write(name,data):
    target=O/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
def emit(name,data):write(name,(json.dumps(data,sort_keys=True,indent=2)+'\n').encode())
def snapshot():
    sys.path.insert(0,str(L/'scripts'))
    from artifact_inputs import input_snapshot
    names=set(git('ls-files').decode().splitlines());assert len(names)==6266
    return {k:input_snapshot(L,names,k) for k in ('web','studio')}
def status_paths():
    rows=[x for x in git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0') if x]
    assert all(x.startswith(' M ') for x in rows),rows
    return {x[3:] for x in rows}
assert P['base']==B and P['tree']==T and len(P['rustSourceSHA256'])==23
assert git('rev-parse','HEAD^{tree}').decode().strip()==T if a.phase in ('before','format') else True
if a.phase=='before':
    assert git('rev-parse','HEAD^').decode().strip()==B and not status_paths()
    for n,h in P['rustSourceSHA256'].items():
        b=(L/n).read_bytes();assert H(b)==h and b==git('show','HEAD:'+n);write('before/'+n,b)
    ss=snapshot()
    assert all({'count':len(x['files']),'sha256':x['sha256']}==P['compilerInputs'][k] for k,x in ss.items())
    emit('preformat-inputs.json',ss)
elif a.phase=='format':
    changed=status_paths();assert changed<=set(P['rustSourceSHA256']),changed
    pre={};post={}
    for n,h in P['rustSourceSHA256'].items():
        b=(O/'before'/n).read_bytes();v=(L/n).read_bytes()
        assert H(b)==h and b==git('show','HEAD:'+n);pre[n]=h;post[n]=H(v);write('formatted/'+n,v)
    assert changed=={n for n in pre if pre[n]!=post[n]}
    # Only bridge-source formatting may move the current source digest. The
    # historical frozen R87 source and guards remain literal and unchanged.
    bridge='crates/tria/tests/r87_bmp24.rs';guard='scripts/verify-r109-bmp32-bgrx-ordinary.py'
    pin_before='745bd239a2fe735c27fd3e7847392b82d1418a28e0bfd7346c836dbb7f090904'
    assert pre[bridge]==pin_before
    g=(L/guard).read_bytes();assert H(g)=='b7ecb2ab500d8f7561a19f0c59001b7fb769ed9be42de73427dcc9cc774d19b0' and g.count(pin_before.encode())==1
    write('format-only.patch',git('diff','--binary','--full-index'))
    # Conservative exact whitespace-only R87 comparison including literal
    # text: ordinary strings, bytes, raw strings, and chars kept literal.
    prior=(O/'before'/bridge).read_bytes();current=(L/bridge).read_bytes()
    if prior!=current:
        literal=re.compile(rb'(?:b?r(\#{0,255})".*?"\1|b?"(?:\\.|[^"\\])*"|b?\'(?:\\.|[^\'\\])\')',re.S)
        assert re.sub(rb'\s+',b'',prior)==re.sub(rb'\s+',b'',current)
        assert [m.group() for m in literal.finditer(prior)]==[m.group() for m in literal.finditer(current)]
        (L/guard).write_bytes(g.replace(pin_before.encode(),post[bridge].encode(),1))
    emit('format-receipt.json',{'before':pre,'after':post,'changedRust':sorted(changed),'bridgeRepinOnly':prior!=current,'guardBefore':H(g),'guardAfter':H((L/guard).read_bytes())})
    write('format-plus-bridge.patch',git('diff','--binary','--full-index'))
    assert status_paths()==changed|({guard} if prior!=current else set())
    emit('postformat-inputs.json',snapshot())
else:
    from importlib import import_module
    sys.path.insert(0,str(L/'scripts'))
    from artifact_inputs import WEB_REBUILD_FILES,WEB_REPORT,WEB_STAMP
    from web_sources import verify_current
    dirty=status_paths();assert dirty<=WEB_REBUILD_FILES
    fmt=json.loads((O/'format-receipt.json').read_bytes())
    assert all(H((L/n).read_bytes())==h for n,h in fmt['after'].items())
    assert H((L/'scripts/verify-r109-bmp32-bgrx-ordinary.py').read_bytes())==fmt['guardAfter']
    names=set(git('ls-files').decode().splitlines())
    ss=snapshot();assert ss==json.loads((O/'postformat-inputs.json').read_bytes())
    binding=verify_current(L,names,require_tracked=True);assert binding['mode']=='fresh_build' and binding['inputs']==ss['web'] and len(binding['outputs'])==11
    assert len(WEB_REBUILD_FILES)==13
    output={}
    for n in sorted(WEB_REBUILD_FILES):
        b=(L/n).read_bytes();write('generated/'+n,b);output[n]=H(b)
    assert all(output[n]==h for n,h in binding['outputs'].items())
    emit('producer-receipt.json',{'base':B,'preformatTree':T,'formattedSource':git('rev-parse','HEAD').decode().strip(),'formattedTree':git('rev-parse','HEAD^{tree}').decode().strip(),'closure':{k:{'count':len(x['files']),'sha256':x['sha256']} for k,x in ss.items()},'generated':output,'dirtyGenerated':sorted(dirty),'freshOutputs':11,'studioBuildDeferredToMandatoryOrdinaryPages':True,'runtimeClaim':False})
