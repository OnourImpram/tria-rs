#!/usr/bin/env python3
"""Complete focused lineage and exact old helper/source bytes after formatter normalization."""
import hashlib,importlib.util,json,os,re,subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/'current-pins.json').read_bytes())
ORIGIN=json.loads((HERE/'prior-origin.json').read_bytes())
spec=importlib.util.spec_from_file_location('r91_old_source',HERE/'old/verify-source.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
git,commit,snap,info=old.git,old.commit,old.snap,old.info

def verify(repo):
    assert PINS['status']=='bound_exact_normalized_current'
    base,canon,pre,norm=(PINS[k]for k in ('base','canonical','preformat','normalized'))
    for name in ('base','canonical','preformat','normalized'):
        assert re.fullmatch('[0-9a-f]{40}',PINS[name])and re.fullmatch('[0-9a-f]{40}',PINS[name+'Tree'])
    commit(repo,base,PINS['baseTree'])
    commit(repo,canon,PINS['canonicalTree'],base)
    commit(repo,pre,PINS['preformatTree'],canon)
    commit(repo,norm,PINS['normalizedTree'],pre)
    head=git(repo,'rev-parse','HEAD').decode().strip();ht=git(repo,'rev-parse','HEAD^{tree}').decode().strip()
    assert head==os.environ['GITHUB_SHA'];commit(repo,head,ht,norm)
    assert not git(repo,'status','--porcelain','--untracked-files=no')
    assert canon==ORIGIN['canonical']and PINS['canonicalTree']==ORIGIN['canonicalTree']
    assert snap(repo,base)==dict(closure=old.PINS['baseClosure'],files=old.PINS['baseFiles'])
    assert snap(repo,canon)==old.project()
    assert commit(repo,ORIGIN['helper'],ORIGIN['helperTree'],canon)==[canon]
    for name,pin in ORIGIN['oldOwnerFiles'].items():
        raw=git(repo,'show',ORIGIN['helper']+':scripts/r91-look-at-old/'+name)
        assert info(raw)==pin and raw==(HERE/'old'/name).read_bytes()
    before=snap(repo,pre);after=snap(repo,norm);current=snap(repo,head)
    assert before==PINS['preformatFocused']and after==PINS['normalizedFocused']==current
    assert set(before['files'])==set(after['files'])==set(old.project()['files']) and len(after['files'])==58
    canonical=old.project()['files'];expected=PINS['expectedOwnProduct']
    assert {k:before['files'][expected['path']][k]for k in ('bytes','sha256','blob')}=={k:expected[k]for k in ('bytes','sha256','blob')}
    products=sorted(k for k,v in before['files'].items()if v!=canonical[k])
    formats=sorted(k for k,v in after['files'].items()if v!=before['files'][k])
    assert products==PINS['focusedProductPaths']and set(products)<=set(PINS['focusedAllowedProductPaths'])and expected['path']in products
    assert formats==PINS['focusedFormatterPaths']
    f=PINS['formatterReceipt'];rows=PINS['formatterRows']
    assert type(f['run'])is int and type(f['artifact'])is int and re.fullmatch('[0-9a-f]{64}',f['sha256'])
    receipt=HERE/'formatter-receipt.json'
    assert receipt.is_file()and not receipt.is_symlink()and info(receipt.read_bytes())==f['receipt']
    root_rows=repo/'scripts/r91-corrected-root/formatter-rows.json'
    assert root_rows.is_file()and not root_rows.is_symlink()and info(root_rows.read_bytes())==f['rows']
    actual_rows=json.loads(root_rows.read_bytes())
    assert len(actual_rows)==f['sourceRows']==25 and sum(x['changed']for x in actual_rows)==f['changed']==18
    focused=[x for x in actual_rows if x['path']in after['files']]
    assert focused==PINS['formatterFocusedRows']and len(focused)==4
    assert sorted(x['path']for x in focused if x['changed'])==formats
    for x in focused:
        n=x['path']
        for side,table in (('before',before),('after',after)):
            assert x[side]==table['files'][n]['sha256']and x[side+'_bytes']==table['files'][n]['bytes']and x[side+'_blob']==table['files'][n]['blob']
    assert {x['path']for x in rows}==set(formats)and len(rows)==len(formats)
    for x in rows:
        assert x['before']==before['files'][x['path']]and x['after']==after['files'][x['path']]
    for path,pin in after['files'].items():
        raw=(repo/path).read_bytes();assert info(raw)=={k:pin[k]for k in ('bytes','sha256')}
        assert raw==git(repo,'show',norm+':'+path)==git(repo,'show',head+':'+path)
    print(json.dumps(dict(classification='actual_corrected_exact_normalized_focused_source',actualHostedSource=True,helper=head,helperTree=ht,current=PINS,focusedClosure=after['closure'],focusedFiles=after['files'],historicalOldHelper=ORIGIN['helper'],historicalOldHelperTree=ORIGIN['helperTree'],historicalNativeRerun=False),sort_keys=True,indent=2))

if __name__=='__main__':verify(Path.cwd().resolve())
