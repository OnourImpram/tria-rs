#!/usr/bin/env python3
"""Source-bound V2-only shared VTK Web observation; original V1 native actual is carried."""
import argparse,hashlib,json,os,runpy,subprocess
from pathlib import Path
O='scripts/r96-vtk-import-corrected-v2'
OLD='scripts/r96-vtk-import-corrected'
ROOTOLD='scripts/r96-corrected-root'
ROOTV2='scripts/r96-corrected-web-v2-root'
V1HELPER='67e0e4b6fa0b278fb00df33acc692b84e36b669f'
V1TREE='2c345ea2a3f81cf00e3609936fe30a008aed2d7a'
NORMALIZED='b05e8f90a4636aa6d782eca81d97be64c9bf6cf1'
NORMTREE='34b96b47441748cd727ce4971a61f3b81d351295'
EFFECTIVE='dff4ae3c450fe720b00cd44704f75eb77713b121'
EFFECTIVETREE='8620ec05226c11c6ca722bcf8af1b8a7c0b1b76a'
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def identity(r,c,t,parent=None):
    b=git(r,'cat-file','commit',c);need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'exact direct commit')
    h=b.split(b'\n\n',1)[0].splitlines();need(h[0]==('tree '+t).encode()and git(r,'rev-parse',c+'^{tree}').decode().strip()==t,'exact direct tree')
    if parent is not None:need([l for l in h if l.startswith(b'parent ')]==[('parent '+parent).encode()],'exact sole parent')
PINS={
    'helper.sha256':dict(bytes=345,sha256='6d654d8be68cd873da3b5d6bcb7dc521c3569e4e8dd49aa7ee3fa906bef3e80b'),
    'prior-old-actual.json':dict(bytes=156150,sha256='0a90ce3888e1f3f5522afa00c346f96ea30ae1495d663be68c33aeef7e25c6d3'),
    'proof.py':dict(bytes=30003,sha256='55be7e25e39a9e741fb8ea60682584700e579f7a017846dd1d843ff2ea146558'),
    'source-pins.json':dict(bytes=173011,sha256='151512acdb19cc473ed3626a4a43f9f6246a990b0096c9408c663e70595c2084'),
}
ROOT_PINS={
    ROOTOLD+'/old-scoped-admission.json':dict(bytes=10478,sha256='7df2ace7ec31580836a67dceefe32f118aede6496bb9b5b7c0642e12bed85ab9'),
    ROOTOLD+'/formatter-rows.json':dict(bytes=12862,sha256='09e7fd3ceff8d01f69294d94f4aa4fbfce4a282297c0e53db9c221addb106a8b'),
    ROOTOLD+'/formatter-receipt.json':dict(bytes=12968,sha256='8c0ace839b9ae57f9b3fe9601152da98610ad492cc3d12966e9633c7832aaf7d'),
    ROOTV2+'/fixture-only.patch':dict(bytes=2617,sha256='bffe5b2c21f30bef8f172aba16d4113322724a71fdf7b5ea6ace05e7175a6ae3'),
    ROOTV2+'/fixture-only-map.json':dict(bytes=4283,sha256='96dffd87221c9a24fea0819ac11edd299b1b42264c72cb33779e43ad1fd75d4c'),
    ROOTV2+'/shared-v1.partial.actual.json':dict(bytes=6932,sha256='9c0f965fad9593ed3211c7cac59d03f4439c99a11a2967de5e39a747b2e0f602'),
}
FIXES={
    'crates/tria-geometry/tests/r96_vtk_import_support/mod.rs':(680,b'    for tri in m.indices().chunks_exact(3) {\n',b'    for tri in m.indices().as_chunks::<3>().0 {\n'),
    'crates/tria-render/tests/r96_flat_shading_support/mod.rs':(266,b'        for (tri, ids) in src.indices().chunks_exact(3).enumerate() {\n',b'        for (tri, ids) in src.indices().as_chunks::<3>().0.iter().enumerate() {\n'),
    'crates/tria-wasm/src/geometry/r96_vtk_import_controls.rs':(680,b'    for tri in m.indices().chunks_exact(3) {\n',b'    for tri in m.indices().as_chunks::<3>().0 {\n'),
    'crates/tria-wasm/src/graph/r96_resource_uses_controls.rs':(136,b'            .chunks_exact(4)\n',b'            .as_chunks::<4>().0\n'),
}
def source(r,web=False):
    p=load((r/O/'source-pins.json').read_bytes());need(p['bound'] is True,'bound V2 effective actual history mandatory')
    need(p['effective']==dict(commit=EFFECTIVE,tree=EFFECTIVETREE) and p['priorNormalized']==dict(commit=NORMALIZED,tree=NORMTREE) and p['priorActualHelper']==dict(commit=V1HELPER,tree=V1TREE) and p['originalOwnerPins']==PINS and p['rootEvidence']==ROOT_PINS,'exact original/actual/effective source pins')
    h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    identity(r,h,t,EFFECTIVE);identity(r,EFFECTIVE,EFFECTIVETREE,NORMALIZED);identity(r,V1HELPER,V1TREE,NORMALIZED)
    for n,v in PINS.items():
        path=OLD+'/'+n;b=direct(r,V1HELPER,path)
        need(M(b)==v and b==direct(r,h,path)==(r/path).read_bytes(),'exact original V1 owner module/pins literal '+n)
    for n,v in ROOT_PINS.items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,h,n),'exact V2 root historical evidence '+n)
        if n.startswith(ROOTOLD+'/'):need(b==direct(r,V1HELPER,n),'literal original formatter and old admission '+n)
    original=load(direct(r,V1HELPER,OLD+'/source-pins.json'))
    need(original['normalized']==p['priorNormalized'] and len(original['currentInputs'])==519 and len(original['oldFixtures'])==15 and len(original['oldRetained'])==498 and original['formatter']['rowCount']==30,'exact original bound native/current source closure')
    for k,parent in [('acceptedMain',None),('canonicalV1',original['acceptedMain']['commit']),('canonicalV3',original['acceptedMain']['commit']),('canonicalV4',original['acceptedMain']['commit']),('oldHelper',original['canonicalV1']['commit']),('preformat',original['canonicalV4']['commit']),('normalized',original['preformat']['commit'])]:
        q=original[k];identity(r,q['commit'],q['tree'],parent)
    old=load((r/OLD/'prior-old-actual.json').read_bytes())
    need(M((r/OLD/'prior-old-actual.json').read_bytes())==original['priorOldActual']and old['oldVtkScopedActualSuccess']and old['oldActualSharedNodeWholeSuccess']and old['originalOfficialHostedFailureRetained'],'original scoped actual old and hosted official failure retained')
    v1=original['canonicalV1']['commit'];v3=original['canonicalV3']['commit'];v4=original['canonicalV4']['commit'];base=original['acceptedMain']['commit'];pre=original['preformat']['commit'];oh=original['oldHelper']['commit']
    gpu=['crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs','scripts/r96-gpu-view-depth-fog/verify.py']
    for c in (v1,v3):need(git(r,'diff','--name-status','--no-renames',c,v4).decode().splitlines()==['M\t'+n for n in gpu],'exact unrelated old GPU-only sibling changes')
    oldsource=load(direct(r,oh,'scripts/r96-vtk-import-old/source-pins.json'))
    need(old['source']==dict(checkout=oh,checkoutTree=original['oldHelper']['tree'],**oldsource)and {k:oldsource[k]for k in ('fixtures','retained','projection')}==dict(fixtures=original['oldFixtures'],retained=original['oldRetained'],projection=original['oldProjection']),'literal old actual source pins')
    for n,v in (original['oldFixtures']|original['oldRetained']).items():
        b=direct(r,v1,n);need(M(b)==v and b==direct(r,v3,n)==direct(r,v4,n),'all original focused513 unchanged '+n)
        if n in original['oldRetained']:need(b==direct(r,base,n),'all retained accepted main bytes '+n)
    fmt=original['formatter'];fr={x['path']:x for x in load((r/fmt['rowsPath']).read_bytes())}
    need(len(fr)==fmt['rowCount'] and M((r/fmt['rowsPath']).read_bytes())==fmt['rows'] and M((r/fmt['receiptPath']).read_bytes())==fmt['receipt'],'original actual formatter identical')
    for n in original['oldFixtures']:
        if n in ('crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs'):continue
        a=direct(r,v4,n);b=direct(r,pre,n);c=direct(r,NORMALIZED,n);need(a==b,'original frozen fixture preformat literal '+n)
        if a!=c:
            z=fr[n];need(n.endswith('.rs') and z['changed'] and (z['before_bytes'],z['before'],z['after_bytes'],z['after'])==(len(a),H(a),len(c),H(c)),'original actual formatter exact frozen fixture '+n)
    for n,k in (('crates/tria-wasm/src/geometry.rs','geometrySuffix'),('crates/tria-wasm/src/graph.rs','graphSuffix')):
        suffix=oldsource['projection'][k].encode();need(direct(r,pre,n).endswith(suffix)and direct(r,NORMALIZED,n).endswith(suffix)and direct(r,EFFECTIVE,n)==direct(r,NORMALIZED,n),'both current frozen reciprocal cfg registrations exact '+n)
    need(sorted(git(r,'diff-tree','--no-commit-id','--name-only','-r',v4,pre).decode().splitlines())==original['productPaths'],'original combined product paths exact')
    lint=load((r/ROOTV2/'fixture-only-map.json').read_bytes())
    need(lint['base']==NORMALIZED and lint['baseTree']==NORMTREE and set(lint['files'])==set(FIXES) and lint['observedActualStandaloneClippyErrors']==2 and lint['prospectiveEquivalentLintControls']==2,'actual two and prospective two equivalent fixture lint changes')
    need(git(r,'diff','--name-status','--no-renames',NORMALIZED,EFFECTIVE).decode().splitlines()==['M\t'+n for n in sorted(FIXES)],'exact only four allowed test-only changes')
    for n,(l,x,y) in FIXES.items():
        b=direct(r,NORMALIZED,n);a=direct(r,EFFECTIVE,n);z=lint['files'][n]
        need(b.count(x)==a.count(y)==1 and b.splitlines(keepends=True)[l-1]==x and a.splitlines(keepends=True)[l-1]==y and a==b.replace(x,y,1)and b==a.replace(y,x,1),'unique full byte inverse no assertion/product/fixture other change '+n)
        need(M(b)==z['before'] and M(a)==z['after'] and blob(b)==z['beforeBlob'] and blob(a)==z['afterBlob'] and z['line']==l,'exact independent full fixture byte/blob pins '+n)
    need(set(original['currentInputs'])==set(original['oldFixtures'])|set(original['oldRetained'])|set(original['productPaths'])==set(p['currentInputs']) and set(FIXES)&set(p['currentInputs'])==set(p['affectedOwnerInputs']),'exact 519 source union, three affected focused fixtures')
    for n,v in original['currentInputs'].items():
        b=direct(r,NORMALIZED,n);a=direct(r,EFFECTIVE,n);need(M(b)==v and b==direct(r,V1HELPER,n) and M(a)==p['currentInputs'][n] and a==direct(r,h,n) and (a==b if n not in FIXES else a!=b),'original actual and effective V2 full focused source '+n)
        if not web or n not in original['webGeneratedPaths']:need(a==(r/n).read_bytes(),'current exact actual source disk '+n)
    f=load((r/ROOTV2/'shared-v1.partial.actual.json').read_bytes())
    need(f['wholeConclusion']=='failure'and f['helper']==V1HELPER and f['helperTree']==V1TREE and f['normalized']==NORMALIZED and f['run']==52626547572 and f['job']==162854000096 and f['artifact']==18189607672 and f['archiveMembers']==19 and f['actualStandaloneClippyExit']==101 and f['actualStandaloneFmtExit']==0 and f['actualGpuStrictExit']==0 and all(f[k]for k in ('allPartialExact','actualProducerSkipped','actualCanonicalPackSkipped','actualOwnerInstalledSkipped','actualOwnerSourceSkipped','noFreshGeneratedBytes','noInstalledRun','noNewTsRun','noSourceSdkRun','priorGeneratedAllTenLiteral')),'literal original actual Web whole failure, no previously executed Web producer')
    carry=p['priorCorrectedNativeActual']
    need(carry['receipt']==dict(bytes=1641360,sha256='82af4f13ccae16433fc7a827080d1138cd3db17d2dd9cb59dac898ebec5a760e') and carry['origin']['archive']==dict(bytes=327842,sha256='b866f8ed1e950e77f29225a62764fc9f20234c7e296ecdf923a67161ae054ea9') and carry['origin']['run']==52626547572 and carry['origin']['job']==162854268447 and carry['origin']['artifact']==18189363616 and carry['origin']['conclusion']=='success' and carry['origin']['allFiveActualHardOutcomes'] and carry['actualHead']==V1HELPER and carry['actualNormalized']==NORMALIZED and carry['counts']==dict(members=73,manifest=72,healthy=6,desired=18,failed=0,typed=59,caps=13) and carry['independentNativeProfilesLiteral'] and carry['originalOfficialHostedFailureRetained'] and carry['equivalentFixtureOnly'] and not carry['newNativeRuntime'],'exact previously admitted original corrected native actual source and static fixture semantic carry only')
    x=git(r,'status','--porcelain','--untracked-files=all').decode().splitlines()
    need(all(l.startswith(' M ')and l[3:]in original['webGeneratedPaths']for l in x)if web else not x,'only current generated Web overlay')
    return dict(head=h,tree=t,postWeb=web,checkoutStatus=x,**p)
def main():
    a=argparse.ArgumentParser();a.add_argument('mode',choices=('source','run-web','verify-web'))
    for n in ('repo','evidence','old-node','old-setup'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve()
    # The original observed V1 module is byte-literal. Only the new source
    # authority and explicit carry flags adapt its Web observer/hard replay.
    pre=source(r,v.mode!='source')
    if v.mode=='source':print(json.dumps(pre,sort_keys=True));return
    g=runpy.run_path(str(r/OLD/'proof.py'),run_name='r96_vtk_v2_original_literal')
    oldweb=g['current_web'];gg=g['run_web'].__globals__;gg['source']=source
    def current_web(*args):
        q,k=oldweb(*args)
        q.update(priorCorrectedNativeActualCarried=True,effectiveV2FixtureOnly=True,priorCorrectedNativeActual=pre['priorCorrectedNativeActual'],originalCorrectedSharedWebV1FailureRetained=True)
        return q,k
    gg['current_web']=current_web
    raise SystemExit(g['run_web'](r,v.evidence.resolve(),v.old_node.resolve(),v.old_setup.resolve(),v.mode=='verify-web'))
if __name__=='__main__':main()
