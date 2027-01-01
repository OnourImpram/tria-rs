#!/usr/bin/env python3
"""Independent verification of R109 actual browser raw captures and native oracle."""
import argparse, hashlib, json, pathlib, struct
H=lambda b:hashlib.sha256(b).hexdigest()
def pair(b):return {'bytes':len(b),'sha256':H(b)}
def glb_json(b):
    magic,version,total,n,kind=struct.unpack_from('<4s4I',b)
    assert (magic,version,total,kind)==(b'glTF',2,len(b),0x4e4f534a)
    assert n%4==0 and 20+n<=len(b)
    return json.loads(b[20:20+n])
def factor(d,name):
    node=next(n for n in d['nodes'] if n['name']==name)
    return d['materials'][d['meshes'][node['mesh']]['primitives'][0]['material']]['pbrMetallicRoughness']['metallicFactor']
def material(d,name):
    node=next(n for n in d['nodes'] if n['name']==name)
    return d['materials'][node['material']]
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--raw',type=pathlib.Path,required=True);p.add_argument('--pages',type=pathlib.Path,required=True)
    p.add_argument('--fixture-dir',type=pathlib.Path,required=True);p.add_argument('--native',type=pathlib.Path,required=True)
    p.add_argument('--expect',choices=['old','desired'],required=True);p.add_argument('--runner-exit',type=int,required=True)
    a=p.parse_args();r=json.loads((a.raw/'receipt.json').read_bytes())
    assert r['mode']==a.expect and r['schema']=='tria-r109-authored-metallic-browser-v1'
    assert r['browser']=='151.0.7922.34' and r['playwright']=='1.62.1'
    assert r['studio']==pair((a.pages/'studio/index.html').read_bytes())
    assert r['fixtures']=={name:pair((a.fixture_dir/(name+'.glb')).read_bytes()) for name in ['static','animated']}
    assert r['errors']==r['http']==r['external']==[]
    assert (a.runner_exit,r['targetPassed'])==((1,False) if a.expect=='old' else (0,True))
    seen={'receipt.json'};c={}
    for label,q in r['captures'].items():
        row={}
        for key,ext in [('pixels','rgba'),('doc','json'),('glb','glb')]:
            m=q[key]
            if m is None:assert label=='animated' and key=='glb';continue
            assert m['file']==label+'.'+ext and m['file'] not in seen
            f=a.raw/m['file'];assert f.is_file() and not f.is_symlink()
            b=f.read_bytes();assert {k:m[k] for k in ['bytes','sha256']}==pair(b)
            seen.add(m['file']);row[key]=b
        assert len(row['pixels'])==4*q['dimensions'][0]*q['dimensions'][1] and q['serial']>0
        doc=json.loads(row['doc'])
        expected_sample={'serial':q['serial'],'time':doc['time'],'camera':doc['camera']}
        assert q['stableSamples']==[expected_sample]*3
        c[label]=row
    common={'animated','shared','before','temporary','reset'}
    desired={'draft','edited','undone','redone','denied-wrong-id','denied-rounded-stale','denied-rounded-noop','denied-outside','denied-negative-tiny'}
    assert set(c)==common|(desired if a.expect=='desired' else set())
    assert r['captures']['animated']['native'] is None and not r['captures']['animated']['eligible']
    assert r['captures']['shared']['native'] is None and r['captures']['shared']['eligible']
    def exact(label,v):
        d=json.loads(c[label]['doc']);g=glb_json(c[label]['glb'])
        for name,n in [('Unique',v),('Shared A',.5),('Shared B',.5)]:
            assert material(d,name)['metallic']==factor(g,name)==n
    for n in set(c)-{'animated','edited','redone'}:exact(n,.125)
    base=c['before'];temp=c['temporary'];reset=c['reset']
    assert base==reset and base['doc']==temp['doc'] and base['glb']==temp['glb'] and base['pixels']!=temp['pixels']
    history=lambda n:r['captures'][n]['history']
    assert history('before')==history('temporary')==history('reset')
    assert history('before')['undoCount']==history('before')['redoCount']==0
    assert json.loads(c['before']['doc'])['time']==0
    for key,id,typ in [('pause','play','click'),('override','mat-enable','click'),('slider','mat-metal','keydown'),('reset','mat-reset','click')]:
        assert any(e['id']==id and e['type']==typ and e['trusted'] for e in r['actions'][key])
    for name in ['static','animated']:
        assert any(e['id']=='file' and e['type']=='change' and e['trusted'] and e['files']==[{'name':name+'.glb','bytes':r['fixtures'][name]['bytes']}] for e in r['actions'][name])
    # Separate native direct SetMaterial oracle: validate raw absence of render
    # equality during edits and exact committed scene export, not new UI methods.
    native={}
    for n in ['before','temporary','edited','undone','redone']:
        native[n]={k:(a.native/(n+'.'+ext)).read_bytes() for k,ext in [('pixels','rgba'),('doc','json'),('glb','glb')]}
        assert len(native[n]['pixels'])==128*96*4
        v=.875 if n in ['edited','redone'] else .125
        assert factor(glb_json(native[n]['glb']),'Unique')==v
        assert material(json.loads(native[n]['doc']),'Unique')['metallic']==v
    assert native['before']==native['undone'] and native['edited']==native['redone']
    assert native['before']['pixels']!=native['edited']['pixels'] and native['before']['pixels']!=native['temporary']['pixels']
    assert native['before']['doc']==native['temporary']['doc'] and native['before']['glb']==native['temporary']['glb']
    if a.expect=='old':
        assert r['captures']['before']['methods']==['undefined','undefined'] and not r['captures']['before']['control']
    else:
        for n in ['edited','redone']:exact(n,.875)
        assert c['draft']==base and c['undone']==base and c['redone']==c['edited']
        assert c['edited']['pixels']!=base['pixels']
        before_doc=json.loads(base['doc']);after_doc=json.loads(c['edited']['doc']);material(after_doc,'Unique')['metallic']=.125;assert before_doc==after_doc
        be=glb_json(base['glb']);af=glb_json(c['edited']['glb']);node=next(n for n in af['nodes'] if n['name']=='Unique');af['materials'][af['meshes'][node['mesh']]['primitives'][0]['material']]['pbrMetallicRoughness']['metallicFactor']=.125;assert be==af
        assert (history('edited')['undoCount'],history('edited')['redoCount'])==(1,0)
        assert (history('undone')['undoCount'],history('undone')['redoCount'])==(0,1)
        assert (history('redone')['undoCount'],history('redone')['redoCount'])==(1,0)
        for n in desired:
            if n.startswith('denied-'):assert c[n]==base and history(n)==history('undone')
        assert all(any(e['id']==id and e['type']=='click' and e['trusted'] for e in r['actions'][key]) for key,id in [('apply','apply-authored-metallic'),('undo','undo-edit'),('redo','redo-edit'),('download','export-glb')])
        b=(a.raw/'download.glb').read_bytes();assert b==c['redone']['glb'] and r['download']=={'file':'download.glb',**pair(b)};seen.add('download.glb')
    assert {p.name for p in a.raw.iterdir()}==seen
    print(json.dumps({'schema':'tria-r109-metallic-independent-v1','mode':a.expect,'targetPassed':r['targetPassed'],'healthy':r['healthy'],'rawFiles':len(seen),'nativeRows':len(native),'receipt':pair((a.raw/'receipt.json').read_bytes())},sort_keys=True))
if __name__=='__main__':main()
