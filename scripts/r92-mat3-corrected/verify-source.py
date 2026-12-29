#!/usr/bin/env python3
"""Fail closed on complete current normalized focus and exact V1/V2 old source carryforward."""
import importlib.util,json,os,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/'current-pins.json').read_bytes())
ORIGIN=json.loads((HERE/'prior-origin.json').read_bytes())
spec=importlib.util.spec_from_file_location('r92_old_source',HERE/'old/verify-source.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
git,commit,snap,info=old.git,old.commit,old.snap,old.info
def verify(repo):
    assert PINS['status']=='bound_exact_normalized_current'
    base,v1,canon,pre,norm=(PINS[k]for k in ('base','canonicalV1','canonical','preformat','normalized'))
    for name in ('base','canonicalV1','canonical','preformat','normalized'):
        assert re.fullmatch('[0-9a-f]{40}',PINS[name])and re.fullmatch('[0-9a-f]{40}',PINS[name+'Tree'])
    commit(repo,base,PINS['baseTree']);commit(repo,v1,PINS['canonicalV1Tree'],base);commit(repo,canon,PINS['canonicalTree'],base)
    commit(repo,pre,PINS['preformatTree'],canon);commit(repo,norm,PINS['normalizedTree'],pre)
    head=git(repo,'rev-parse','HEAD').decode().strip();ht=git(repo,'rev-parse','HEAD^{tree}').decode().strip()
    assert head==os.environ['GITHUB_SHA'];commit(repo,head,ht,norm)
    assert not git(repo,'status','--porcelain','--untracked-files=no')
    assert (base,PINS['baseTree'])==(ORIGIN['acceptedBase'],ORIGIN['acceptedBaseTree'])
    assert (v1,PINS['canonicalV1Tree'])==(ORIGIN['canonicalV1'],ORIGIN['canonicalV1Tree'])
    assert (canon,PINS['canonicalTree'])==(ORIGIN['effectiveV2'],ORIGIN['effectiveV2Tree'])
    assert old.preflight(repo)==old.project()
    assert snap(repo,base)==dict(closure=old.PINS['baseClosure'],files=old.PINS['baseFiles'])
    assert snap(repo,v1)==snap(repo,canon)==old.project() and old.project()['closure']==ORIGIN['focusedClosure']
    assert commit(repo,ORIGIN['helper'],ORIGIN['helperTree'],v1)==[v1]
    assert snap(repo,ORIGIN['helper'])==old.project()
    for n,pin in ORIGIN['oldOwnerFiles'].items():
        b=git(repo,'show',ORIGIN['helper']+':scripts/r92-mat3-old/'+n)
        assert info(b)==pin and b==(HERE/'old'/n).read_bytes()
    changes=dict((n,s)for s,n in (l.split('\t')for l in git(repo,'diff','--name-status','--no-renames',v1,canon).decode().splitlines()))
    assert changes==dict.fromkeys(('crates/tria-geometry/tests/r92_stl_magics_export_controls.rs','crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs','packages/tria-web/test/r92-stl-magics-export.test.mjs','scripts/r92-studio-hierarchy-disclosure/browser.cjs','scripts/r92-studio-hierarchy-disclosure/verify.py','scripts/verify-r92-stl-magics-export.py'),'M')
    assert not set(changes)&set(old.project()['files'])
    before=snap(repo,pre);after=snap(repo,norm);current=snap(repo,head)
    assert before==PINS['preformatFocused']and after==PINS['normalizedFocused']==current
    assert set(before['files'])==set(after['files'])==set(old.project()['files']) and len(after['files'])==60
    canonical=old.project()['files'];expected=PINS['expectedOwnProduct']
    assert before['files'][expected['path']]=={k:v for k,v in expected.items()if k!='path'}
    products=sorted(n for n,p in before['files'].items()if p!=canonical[n]);formats=sorted(n for n,p in after['files'].items()if p!=before['files'][n])
    assert products==PINS['focusedProductPaths']and set(products)<=set(PINS['focusedAllowedProductPaths'])and expected['path']in products
    assert formats==PINS['focusedFormatterPaths']
    f=PINS['formatterReceipt'];rows=PINS['formatterRows']
    assert type(f['run'])is int and type(f['artifact'])is int and re.fullmatch('[0-9a-f]{64}',f['sha256'])
    receipt=HERE/'formatter-receipt.json';assert receipt.is_file()and not receipt.is_symlink()and info(receipt.read_bytes())==f['receipt']
    root_rows=repo/'scripts/r92-corrected-root/formatter-rows.json';assert root_rows.is_file()and not root_rows.is_symlink()and info(root_rows.read_bytes())==f['rows']
    actual_rows=json.loads(root_rows.read_bytes())
    assert len(actual_rows)==f['sourceRows'] and len({r['path']for r in actual_rows})==len(actual_rows) and sum(x['changed']for x in actual_rows)==f['changed']
    focused=[x for x in actual_rows if x['path']in after['files']];assert focused==PINS['formatterFocusedRows']
    assert sorted(x['path']for x in focused if x['changed'])==formats
    for x in focused:
        n=x['path']
        for side,table in (('before',before),('after',after)):
            assert x[side]==table['files'][n]['sha256']and x[side+'_bytes']==table['files'][n]['bytes']and x[side+'_blob']==table['files'][n]['blob']
    assert {x['path']for x in rows}==set(formats)and len(rows)==len(formats)
    for x in rows:assert x['before']==before['files'][x['path']]and x['after']==after['files'][x['path']]
    for n,p in after['files'].items():
        b=(repo/n).read_bytes();assert not (repo/n).is_symlink() and info(b)=={k:p[k]for k in ('bytes','sha256')}
        assert b==git(repo,'show',norm+':'+n)==git(repo,'show',head+':'+n)
    print(json.dumps(dict(classification='actual_corrected_exact_normalized_focused_source',actualHostedSource=True,helper=head,helperTree=ht,current=PINS,focusedClosure=after['closure'],focusedFiles=after['files'],historicalOldHelper=ORIGIN['helper'],historicalOldHelperTree=ORIGIN['helperTree'],historicalV1ActualScopeCarriedToV2SourceOnly=True,historicalNativeRerun=False),sort_keys=True,indent=2))
if __name__=='__main__':verify(Path.cwd().resolve())
