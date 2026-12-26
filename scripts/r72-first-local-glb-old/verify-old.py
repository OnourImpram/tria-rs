"""R72 immutable actual old package clean-room host wrapper and strict join.
Expected runtime red RC1 plus full healthy generic reference; setup failure is
not admission. No build, repack, npm registry or provider re-download here.
"""
from pathlib import Path
from hashlib import sha256
import argparse,json,os,re,stat,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def read(path):
    def pairs(xs):
        d={}
        for k,v in xs:assert k not in d;d[k]=v
        return d
    return json.loads(path.read_bytes(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def G(root,*a):
    return subprocess.check_output(['git','-C',str(root),*a])
def write(path,b):
    assert not path.exists(),path
    path.write_bytes(b)
def jsonwrite(path,obj):
    write(path,(json.dumps(obj,indent=2)+'\n').encode())
def files(root):
    d={}
    for p in root.rglob('*'):
        q=p.lstat()
        assert not stat.S_ISLNK(q.st_mode),p
        if stat.S_ISDIR(q.st_mode):continue
        assert stat.S_ISREG(q.st_mode),p
        d[p.relative_to(root).as_posix()]=pair(p.read_bytes())
    return d
def source_pin(root,test,orig):
    a,t,b,bt=(orig[k] for k in ('acceptedCommit','acceptedTree','testCommit','testTree'))
    assert all(re.fullmatch('[a-f0-9]{40}',x) for x in (a,t,b,bt)), 'unbound source'
    for q in (root,test):
        assert not G(q,'status','--porcelain','--untracked-files=no')
    helper,tree=G(root,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    h=G(root,'cat-file','commit',helper).split(b'\n\n',1)[0].splitlines();assert h[0]==b'tree '+tree.encode() and [x for x in h if x.startswith(b'parent ')]==[b'parent '+b.encode()]
    assert G(root,'rev-parse',a+'^{tree}',b+'^{tree}').decode().splitlines()==[t,bt]
    h=G(root,'cat-file','commit',b).split(b'\n\n',1)[0].splitlines();assert h[0]==b'tree '+bt.encode() and [x for x in h if x.startswith(b'parent ')]==[b'parent '+a.encode()]
    assert G(test,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[b,bt]
    for n,p in orig['fixtures'].items():
        assert pair(G(test,'show',b+':'+n))==pair((test/n).read_bytes())==p,n
    for n in ('README.md','scripts/three-glb-bridge/bridge-import.mjs','docs/evidence/three-glb-bridge/bridge.glb'):
        assert G(test,'show',a+':'+n)==G(test,'show',b+':'+n)==(test/n).read_bytes(),n
    # Test fixtures deliberately do not change accepted product.
    for n in ('apps/site/index.html','docs/THREEJS_REFERENCE.md'):
        assert G(test,'show',a+':'+n)==G(test,'show',b+':'+n),n
    return {'helper':helper,'helperTree':tree,'accepted':a,'acceptedTree':t,'test':b,'testTree':bt}
def producer_pin(root,p,orig):
    producer=orig['producer'];expected=producer['zipInventory'];assert len(expected)==77
    assert files(p)==expected,'original provider artifact extraction inventory mismatch'
    base=p/'dist/r71-combined-fresh-web';tar=base/'npm/tria-rs-web-1.0.0.tgz';report=base/'npm/web-package-report.json'
    assert pair(tar.read_bytes())==producer['archive'] and pair(report.read_bytes())==producer['report']
    assert pair((p/'packages/tria-web/wasm/BUILD_BINDING.json').read_bytes())==producer['binding']
    generated=[n for n in expected if n.startswith('packages/tria-web/wasm/')]
    assert len(generated)==10
    for n in generated:assert (p/n).read_bytes()==G(root,'show',orig['acceptedCommit']+':'+n),n
    assert (base/'npm-consumer.exit').read_bytes()==b'0\n' and (base/'sdk.exit').read_bytes()==b'0\n'
    return tar,report
def call(cmd,cwd,out,stem,expect):
    q=subprocess.run(cmd,cwd=cwd,capture_output=True,timeout=600)
    for n,b in [('stdout',q.stdout),('stderr',q.stderr),('exit',f'{q.returncode}\n'.encode())]:write(out/f'{stem}.{n}',b)
    assert q.returncode==expect and not q.stderr,(stem,q.returncode,q.stderr.decode(errors='replace'))
    return q.stdout
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('helper','test','producer','origin','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();root,test,producer,origin,out=(getattr(a,n).resolve() for n in ('helper','test','producer','origin','out'))
    assert not out.exists();out.mkdir(parents=True)
    try:
        orig=read(origin);assert orig['schema']=='tria-r72-first-local-glb-old-origin-v1'
        assert origin==root/'scripts/r72-first-local-glb-old/origin.json'
        assert origin.read_bytes()==G(root,'show','HEAD:scripts/r72-first-local-glb-old/origin.json')
        source=source_pin(root,test,orig);tar,report=producer_pin(root,producer,orig)
        actual_node=subprocess.check_output(['node','--version']).decode().strip();assert actual_node==orig['node']
        host={'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB'],'node':actual_node,'npm':subprocess.check_output(['npm','--version']).decode().strip()}
        assert host['runId']!=orig['producer']['run'] and host['job']=='first-local-glb-old'
        jsonwrite(out/'source-pin.json',source);jsonwrite(out/'host.json',host)
        write(out/'origin.json',origin.read_bytes())
        py=[sys.executable,'-B',str(test/'scripts/r72-first-local-glb/cleanroom.py')]
        call(py+['--self-test'],test,out,'pure-python',0)
        call(['node',str(test/'scripts/r72-first-local-glb/native-reference.mjs'),'--self-test'],test,out,'pure-node',0)
        core=['--expect','old','--repo',str(test)]
        pure=call(py+core+['--source-only'],test,out,'source-only',1)
        q=json.loads(pure); assert not q['targetPassed'] and all(q[n] is False for n in ('readmeRunItLink','compactGuide','completeGenericPreview'))
        args=py+core+['--archive',str(tar),'--report',str(report),'--archive-sha',orig['producer']['archive']['sha256'],'--report-sha',orig['producer']['report']['sha256'],'--source-commit',orig['testCommit'],'--source-tree',orig['testTree'],'--out',str(out/'cleanroom')]
        result=call(args,test,out,'actual',1)
        run=out/'cleanroom';assert not (run/'failure.json').exists() and result==(run/'receipt.json').read_bytes()
        r=read(run/'receipt.json');assert r['classification']=='confirmed_guarded_old_local_glb_route_absence' and r['targetPassed'] is False and r['healthyStrictRejectedDifferentFixture'] is True
        assert r['source']=={'commit':orig['testCommit'],'tree':orig['testTree']} and r['archive']==orig['producer']['archive'] and r['report']==orig['producer']['report']
        assert r['installedMembers']==70 and r['inventoryBefore']==r['inventoryAfter'] and r['previewSuccess']==r['denials']==[]
        assert r['sourceDiscovery']['targetPassed'] is False and all(r['sourceDiscovery'][n] is False for n in ('readmeRunItLink','compactGuide','completeGenericPreview'))
        native=read(run/'reference/reference.json');assert native==r['nativeReference'] and native['backend']=='cpu' and native['viewport']==[192,144]
        assert len(native['rows'])==4 and {x['name'] for x in native['rows']}=={'bridge','own'}
        raw=[]
        for name,center in [('bridge',[0,0,255,255]),('own',[255,0,0,255])]:
            rows=[x for x in native['rows'] if x['name']==name];assert len(rows)==2 and rows[0]['run']==1 and rows[1]['run']==2 and {**rows[0],'run':2}==rows[1] and rows[0]['center']==center
            for ext in ('rgba','png'):
                x=(run/f'reference/{name}-1.{ext}').read_bytes();y=(run/f'reference/{name}-2.{ext}').read_bytes();assert x==y and pair(x)==rows[0][ext]
                raw.append({'fixture':name,'format':ext,'directRepeatExact':True,**pair(x)})
        assert r['knownStrictBridge']['pixelRgba']==[0,0,255,255]
        assert files(producer)==orig['producer']['zipInventory'],'producer mutated after cleanroom'
        assert source_pin(root,test,orig)==source
        jsonwrite(out/'old-joined.json',{'classification':'confirmed_guarded_old_local_glb_route_absence','allExact':True,'scope':'Actual installed CPU local GLB old route red; unchanged strict historical bridge and independent generic quad healthy. No GPU/remote registry claim.','source':source,'host':host,'origin':pair(origin.read_bytes()),'actualRunnerExit':1,'sourceOnlyExit':1,'producer':{'run':orig['producer']['run'],'job':orig['producer']['job'],'artifact':orig['producer']['artifact'],'archive':orig['producer']['archive'],'report':orig['producer']['report'],'all77SourceArtifactsExactBeforeAfter':True},'receipt':pair(result),'actualNativeRepeatFiles':raw,'installedMembers':70,'inventoryBefore':r['inventoryBefore'],'inventoryAfter':r['inventoryAfter'],'missingRoutes':3})
        print('R72 genuine old exact guard admitted: 3 missing routes, existing actual blue bridge and independent red generic quad; complete repeated PNG/RGBA; 70 immutable package; no build.')
    except BaseException as exc:
        jsonwrite(out/'host-failure.json',{'classification':'rejected_setup_or_guard_failure','type':type(exc).__name__,'message':str(exc)})
        raise
    finally:
        jsonwrite(out/'manifest.json',{'files':files(out)})
if __name__=='__main__':main()
