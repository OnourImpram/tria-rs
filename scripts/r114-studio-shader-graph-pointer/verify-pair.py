#!/usr/bin/env python3
"""Independent OLD/current NEW pair. Never invokes a browser or build."""
import hashlib,json,pathlib,sys
pin,source,raw=map(pathlib.Path,sys.argv[1:])
H=lambda b:hashlib.sha256(b).hexdigest()
P=lambda b:{'bytes':len(b),'sha256':H(b)}
j=json.loads(pin.read_bytes())
assert j['schema']=='tria-r114-studio-graph-pointer-old-pair-v1'
assert j['oldOriginal']=={'bytes':3814800,'sha256':'4743bf8ae5bb1146055329891aefc6681e0acedfce66a0e28980467b72bfc9c7'}
assert j['oldBrowserReceipt']=={'bytes':181763,'sha256':'a6d5b019832272efae5a922577bfe1290438bddfefc58a60933efb7bec062553'}
assert j['oldSourceStdout']=={'bytes':8536,'sha256':'c95ae70cf0dae7072786fc0e3ea0bd5bf21377c6a8d0907e8321f24c7d8a87f2'}
rows=[json.loads(l.split('R114_GRAPH_ROW ',1)[1]) for l in source.read_text().splitlines() if l.startswith('# R114_GRAPH_ROW ')]
old=j['sourceRows'];labels=['foreign','cancel','reset-active','load-active','ordinary','idle-reset-load']
assert [x['label'] for x in rows]==[x['label'] for x in old]==labels
# Ownership listener count is intentionally different while active. Compare
# exact healthy layout and graph-edit state, and separately require retirement.
def stable(row):
    return {k:({n:v for n,v in x.items() if n!='listeners'} if k!='label' else x) for k,x in row.items()}
assert [stable(x) for x in rows[4:]]==[stable(x) for x in old[4:]]
assert rows[4]['released']['listeners']==rows[4]['later']['listeners']==rows[5]['reset']['listeners']==rows[5]['loaded']['listeners']==0
for oldrow,newrow in zip(old[:4],rows[:4]):
    for label in ('initial','owner','before'):
        if label in oldrow:assert stable({label:oldrow[label]})==stable({label:newrow[label]})
r=json.loads((raw/'receipt.json').read_bytes());assert r['phase']=='new' and r['passed'] is True
assert [c['kind'] for c in r['cases']]==[c['kind'] for c in j['cases']]==['cancel','ordinary']
assert j['cases'][0]['caps']['before']['shapes'][0]==['0','translate(16,16)']
assert j['cases'][0]['caps']['cancelled']['shapes'][0]==['0','translate(16,16)']
assert j['cases'][0]['caps']['later']['shapes'][0]==['0','translate(42,28)']
pairs=0;layout_pairs=0
for oldcase,newcase in zip(j['cases'],r['cases']):
    kind=oldcase['kind'];assert oldcase['hit']==newcase['hit'],'exact actual visible target and endpoints'
    assert list(oldcase['caps'])==list(newcase['caps'])==(['before','cancelled','later'] if kind=='cancel' else ['before','moved','released','later','reset','changed','restored'])
    for name,past in oldcase['caps'].items():
        current=newcase['caps'][name]
        now=[[x['nodeIndex'],x['transform']] for x in current['state']['boxes']]
        ref=oldcase['caps']['before'] if kind=='cancel' and name=='later' else past
        assert now==ref['shapes'] and current['viewBox']==ref['viewBox'],(kind,name,'old healthy or corrected baseline layout')
        layout_pairs+=1
        for ext,meta in past['files'].items():
            assert current['files'][ext]==meta,(kind,name,ext,'literal prior native graph/WGSL/RGBA bytes')
            assert P((raw/meta['file']).read_bytes())=={k:meta[k] for k in ('bytes','sha256')}
            pairs+=1
assert pairs==30 and layout_pairs==10
print(json.dumps({'schema':'tria-r114-studio-graph-pointer-pair-v1','oldOriginal':j['oldOriginal'],'oldReceipt':j['oldBrowserReceipt'],'newReceipt':P((raw/'receipt.json').read_bytes()),'stableControlledRows':2,'nativeRawPairs':pairs,'layoutPairs':layout_pairs,'oldCancelledNodeChanged':True,'newCancelledNodeChanged':False,'scope':'exact graph/WGSL/RGBA and matched layout controls; active listener count intentionally excluded'},sort_keys=True))
