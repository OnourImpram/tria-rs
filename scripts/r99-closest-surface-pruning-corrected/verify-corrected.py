#!/usr/bin/env python3
"""Exact archived old native proof + newly observed corrected target and retained controls."""
import argparse,ast,hashlib,json,os,pathlib,re,subprocess,sys,types,zipfile
P=pathlib.Path(__file__).resolve().parent
F=pathlib.Path('scripts/r99-closest-surface-pruning')
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:dict(bytes=len(b),sha256=H(b))
def need(c,m):
    if not c:raise AssertionError(m)
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def dump(v):return (json.dumps(v,indent=2,sort_keys=True)+'\n').encode()
def git(*a):return subprocess.check_output(['git',*a],env=os.environ|dict(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0'))
origin=strict((P/'prior-origin.json').read_bytes())
expected=strict((F/'expected.json').read_bytes())
adjacent=strict((P/'retained.json').read_bytes())
prefix='bvh::closest_surface::r99_closest_surface_pruning_tests::'
groups={prefix+g['name']:g for g in expected['groups']}
red={n:g for n,g in groups.items()if g['oldStatus']=='red'}
need(len(groups)==17 and len(red)==10 and sum(len(g['rows'])for g in groups.values())==89 and sum(r['old']!=r['required']for g in groups.values()for r in g['rows'])==16,'exact frozen case inventory')
need(len(adjacent)==6 and sum(x['expectedTestCount']for x in adjacent)==23 and sum(x['expectedMarkerCount']for x in adjacent)==373,'exact retained selected inventory')
class MemoryPath:
    def __init__(self,files,name=None):self.files=files;self.name=name
    def __truediv__(self,n):return MemoryPath(self.files,n)
    def iterdir(self):return [MemoryPath(self.files,n)for n in self.files]
    def read_bytes(self):return self.files[self.name]
    def read_text(self):return self.read_bytes().decode()
def old_parser():
    # Execute only the exact archived parser's function definitions. Its old
    # source coordinates and source pins are supplied by exact prior Git bytes,
    # not current formatter coordinates or any rerun of old native commands.
    v=(P/'prior-verify.py').read_bytes()
    m=(P/'prior-source-pins.json').read_bytes()
    e=(F/'expected.json').read_bytes();t=(P/'retained.json').read_bytes()
    need(pin(v)==origin['verifier'] and pin(m)==origin['sourcePin'] and pin(e)==origin['expected'] and pin(t)==origin['retained'],'literal frozen old verifier/oracles/source pins')
    canon=origin['canonical']['commit'];fixture='crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs'
    old_fixture=git('show',canon+':'+fixture)
    need(git('show',canon+':scripts/r99-closest-surface-pruning/expected.json')==e,'literal original exact expected JSON')
    oldpins=strict(m);frozen=[r for r in oldpins['currentRows']if r['path']==fixture]
    need(len(frozen)==1 and pin(old_fixture)=={k:frozen[0][k]for k in ('bytes','sha256')},'literal old panic-coordinate fixture bytes')
    pp=MemoryPath({'source-pins.json':m})
    pl=types.SimpleNamespace(Path=lambda n:MemoryPath({fixture:old_fixture},n))
    tree=ast.parse(v);defs=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
    ns=dict(P=pp,F=None,h=H,pin=pin,json=json,re=re,pathlib=pl,subprocess=subprocess,sys=sys,expected=expected,adjacent=adjacent,prefix=prefix,groups=groups,red=red)
    exec(compile(ast.Module(body=defs,type_ignores=[]),'<exact archived old frozen parser>','exec'),ns)
    return ns
def prior(zip_path):
    b=zip_path.read_bytes()
    need(origin['schema']=='r99-closest-surface-original-actual-origin-v1' and (origin['run'],origin['job'],origin['artifact'],origin['conclusion'])==(52723094718,163173538819,18229686218,'success')and origin['outer']=={'bytes':43396,'sha256':'dbb33b84251e0e952cf54d1dc2d46325bbdb9555e91e56c8345c69637e6c66b2'}and pin(b)==origin['outer'],'one exact independently admitted original old ZIP')
    with zipfile.ZipFile(zip_path)as z:
        infos=z.infolist();need(len(infos)==60 and z.testzip()is None,'old original complete CRC')
        data={}
        for i in infos:
            n=i.filename;need(re.fullmatch(r'[A-Za-z0-9_.-]+',n)is not None and n not in data and not i.is_dir(),'safe unique archived original member')
            v=z.read(i);need(origin['members'][n]==dict(**pin(v),crc32=f'{i.CRC:08x}',compressed=i.compress_size),'every prior actual original member '+n);data[n]=v
    need(set(data)==set(origin['members']) and len(data)==60,'full archived original scope')
    man=data['manifest.sha256'];need(dict(rows=59,**pin(man))==origin['manifest'],'literal admitted original manifest')
    rows={}
    for l in man.decode().splitlines():
        h,n=l.split('  ');need(re.fullmatch('[0-9a-f]{64}',h)and n not in rows and H(data[n])==h,'exact old original manifest raw '+n);rows[n]=h
    need(len(rows)==59 and set(rows)==set(data)-{'manifest.sha256'} and man==''.join(h+'  '+n+'\n'for n,h in sorted(rows.items())).encode(),'full old manifest closure')
    source=strict(data['source.actual.json'])
    need(pin(data['source.actual.json'])==origin['source']and source['helper']==origin['oldHelper']['commit'] and source['canonical']==origin['canonical']['commit'] and source['canonicalTree']==origin['canonical']['tree'] and source['sourcePinSHA']==origin['sourcePin']['sha256'] and source['baseRows']==114 and source['currentRows']==117,'exact old hosted source provenance')
    ns=old_parser();view=MemoryPath(data)
    result=ns['verify'](view)
    need(dump(result)==data['verify.actual.json'] and pin(data['verify.actual.json'])==origin['proof'] and ns['manifest'](view)==man,'pure literal original old archived guard replay')
    for q in ('debug','release'):
        x=result['profiles'][q];need(x['target']['exit']==101 and len(x['target']['panics'])==10 and len(x['target']['records'])==17 and len(x['retained'])==6,'literal old observed red and healthy retained')
    need(result['profiles']['debug']['target']['records']==result['profiles']['release']['target']['records'] and all(x['records']==y['records']for x,y in zip(result['profiles']['debug']['retained'],result['profiles']['release']['retained'],strict=True)),'exact literal old debug/release actual rows')
    rec=dict(schema='r99-closest-surface-original-old-archived-replay-v1',run=origin['run'],job=origin['job'],artifact=origin['artifact'],conclusion='success',outer=pin(b),originalCRC=60,originalManifest=origin['manifest'],originalSource=origin['source'],originalProof=origin['proof'],originalProviderLog=origin['providerLog'],originalIndependent=origin['independent'],oldHelper=origin['oldHelper'],canonical=origin['canonical'],actual=origin['actual'],pureOriginalGuardLiteral=True,noOldRuntimeRerun=True)
    return result,ns,rec
def corrected_target(ns,old,stdout,stderr,rc):
    need(rc==0,'new actual corrected native target exit')
    now=ns['harness'](stdout,stderr,groups,[],None)
    changed=0;literal=0
    for n,g in groups.items():
        x=now['records'][n]['rows'];prior_rows=old['records'][n]['rows']
        want=g['boundRows']+[ns['marker'](r,'corrected')for r in g['rows']]
        need(x==want and len(x)==len(prior_rows),'all newly observed target rows and frozen desired words '+n)
        i=len(g['boundRows'])
        need(x[:i]==prior_rows[:i]==g['boundRows'],'exact strict private bound raw rows')
        for got,before,r in zip(x[i:],prior_rows[i:],g['rows'],strict=True):
            ap=got.split(' ',3);bp=before.split(' ',3)
            need(ap[:2]==bp[:2] and ap[3]==bp[3]==r['wire'] and int(ap[2])==r['required'] and int(bp[2])==r['old'],'only authorized work count may differ, complete raw public result literal')
            if ap[2]==bp[2]:literal+=1
            else:changed+=1
    need(changed==16 and literal==73,'exact sixteen changed work counts and 73 unchanged')
    return dict(**now,exit=rc,changedWorkOnly=changed,literalWorkRows=literal,publicResultRows=89,boundRows=2,allPublicWordsLiteralOld=True)
def names():
    out=['oracle','retained-oracle','fetch']
    for q in ('debug','release'):out += [q+'.compile',q+'.target']+[q+'.retained'+str(i)for i in range(6)]
    need(len(out)==19,'same nineteen selected command captures')
    return out
def raw_files():
    return {n+'.'+k for n in names()for k in ('stdout','stderr','status')}|{'source.actual.json','prior-old.zip','prior.actual.json'}
def manifest(out):
    return ''.join(H((out/n).read_bytes())+'  '+n+'\n'for n in sorted(raw_files()|{'verify.actual.json'})).encode()
def corrected(out):
    need({p.name for p in out.iterdir()}in (raw_files(),raw_files()|{'verify.actual.json','manifest.sha256'}),'exact complete current captured evidence')
    prev,ns,pr=prior(out/'prior-old.zip')
    need((out/'prior.actual.json').read_bytes()==dump(pr),'literal original pre-run pure prior archive verification')
    sr=(out/'source.actual.json').read_bytes()
    need(sr==subprocess.check_output([sys.executable,'-B',str(P/'verify-source.py')]),'exact direct normalized source hard replay')
    a=ns['capture'](out,'oracle');b=ns['capture'](out,'retained-oracle');f=ns['capture'](out,'fetch')
    need(a[:3]==('R99_ORACLE_PURE_PASS 17 89 16 73\n','',0)and b[:3]==('R99_RETAINED_SOURCE_MODEL_PASS 6 23 373\n','',0)and f[2]==0,'exact pure models and actual locked fetch')
    source=strict(sr)
    result=dict(schema='r99-closest-surface-corrected-actual-v1',source=source,prior=pr,oracle=a[3],retainedOracle=b[3],fetch=f[3],profiles={})
    for q in ('debug','release'):
        c=ns['capture'](out,q+'.compile');t=ns['capture'](out,q+'.target')
        need(c[2]==0 and 'Finished 'in c[1]and 'Executable 'in c[1]and 'test result:'not in c[0],'compile only then genuine corrected actual')
        t2=corrected_target(ns,prev['profiles'][q]['target'],*t[:3]);t2['captures']=t[3]
        row=dict(compile=c[3],target=t2,retained=[])
        for i,control in enumerate(adjacent):
            raw=ns['capture'](out,q+'.retained'+str(i));need(raw[2]==0,'retained actual exit')
            ob=ns['harness'](raw[0],raw[1],control['markers'],[],0)
            before=prev['profiles'][q]['retained'][i]
            need(before['test']==control['test'] and ob['records']==before['records'],'every complete selected prior actual raw marker literal, including actual NaN words')
            need(len(ob['records'])==control['expectedTestCount'] and sum(len(v['rows'])for v in ob['records'].values())==control['expectedMarkerCount'],'exact complete retained names and raw')
            row['retained'].append(dict(test=control['test'],**ob,captures=raw[3]))
        result['profiles'][q]=row
    p=result['profiles'];need(p['debug']['target']['records']==p['release']['target']['records'] and all(x['records']==y['records']for x,y in zip(p['debug']['retained'],p['release']['retained'],strict=True)),'literal corrected two-profile target/retained actual raw')
    return result
def main():
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['prior','corrected']);a.add_argument('path',type=pathlib.Path);a.add_argument('--hard',action='store_true');n=a.parse_args()
    if n.mode=='prior':
        need(not n.hard,'prior-only pure replay');print(dump(prior(n.path)[2]).decode(),end='');return
    v=corrected(n.path);b=dump(v)
    if n.hard:
        need(b==(n.path/'verify.actual.json').read_bytes() and manifest(n.path)==(n.path/'manifest.sha256').read_bytes() and {x.name for x in n.path.iterdir()}==raw_files()|{'verify.actual.json','manifest.sha256'},'literal corrected hard replay and complete archive')
    else:
        (n.path/'verify.actual.json').write_bytes(b);(n.path/'manifest.sha256').write_bytes(manifest(n.path))
    print('R99_CLOSEST_CORRECTED_PROOF_PASS 2 17 16 73 89 2 23 373',len(raw_files())+2)
if __name__=='__main__':main()
