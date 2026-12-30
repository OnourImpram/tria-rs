"""Frozen R99 actual old proof parser. No invented native output or prior runtime."""
import argparse,collections,hashlib,json,pathlib,re,subprocess,sys
P=pathlib.Path(__file__).resolve().parent
F=pathlib.Path('scripts/r99-closest-surface-pruning')
h=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:dict(bytes=len(b),sha256=h(b))
def require(ok,context):
    if not ok:raise AssertionError(context)
def load(p):return json.loads(p.read_bytes())
expected=load(F/'expected.json')
adjacent=load(P/'retained.json')
prefix='bvh::closest_surface::r99_closest_surface_pruning_tests::'
groups={prefix+g['name']:g for g in expected['groups']}
red={n:g for n,g in groups.items()if g['oldStatus']=='red'}
require(len(groups)==17 and len(red)==10 and sum(len(g['rows'])for g in groups.values())==89,'frozen target inventory')
require(len(adjacent)==6 and sum(x['expectedTestCount']for x in adjacent)==23 and sum(x['expectedMarkerCount']for x in adjacent)==373,'frozen retained inventory')
def textrows(stdout):
    """No-capture test output may append a marker to the named harness lead."""
    records={}
    current=None
    for line in stdout.splitlines():
        m=re.fullmatch(r'test ([A-Za-z0-9_:]+) \.\.\. (.*)',line)
        if m:
            require(current is None and m[1]not in records,('named test lead',line))
            current=m[1];records[current]=dict(rows=[],status=None)
            line=m[2]
        if current is not None:
            if line in ('ok','FAILED'):
                records[current]['status']=line;current=None
            elif line.startswith(('R99_SURFACE ','R99_BOUND ','R63_SURFACE_','R71_WORLD_','R86_CLOSEST ','R86_SOURCE ','R86_WORLD_SOURCE ')):
                records[current]['rows'].append(line)
            elif line:
                raise AssertionError(('unexpected body line',current,line))
        elif line.startswith(('R99_SURFACE ','R99_BOUND ','R63_SURFACE_','R71_WORLD_','R86_CLOSEST ','R86_SOURCE ','R86_WORLD_SOURCE ')):
            raise AssertionError(('unowned raw row',line))
    require(current is None and all(v['status']in ('ok','FAILED')for v in records.values()),'complete named result statuses')
    return records
def harness(stdout,stderr,names,failed,filtered):
    n=len(names); require(stdout.count(f'running {n} tests')==1,'actual named selected count')
    records=textrows(stdout);require(set(records)==set(names) and len(records)==n,('exact selected names',list(records)))
    require({k for k,v in records.items()if v['status']=='FAILED'}==set(failed),'exact actual per-test status')
    summaries=re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$',stdout)
    require(len(summaries)==1,'one actual libtest summary')
    s=summaries[0];require(s[:5]==('FAILED'if failed else'ok',str(n-len(failed)),str(len(failed)),'0','0'),'actual summary exact statuses')
    require(int(s[5])==filtered if filtered is not None else int(s[5])>0,'actual filtering; no workspace total claim')
    if failed:
        final=re.findall(r'(?m)^failures:\n((?:    [A-Za-z0-9_:]+\n)+)',stdout)
        require(len(final)==1 and sorted(x.strip()for x in final[0].splitlines())==sorted(failed),'actual final named red set')
    else:require('panicked at'not in stderr and 'failures:'not in stdout,'unexpected retained failure')
    require(not re.search(r'(?m)^error(?:\[E\d+\])?: (?!test failed, to rerun pass)',stderr),'unexpected compiler/process diagnostic')
    return dict(records=records,summary=list(s))
def marker(row,mode):
    key='old'if mode=='old'else'required'
    return f"R99_SURFACE {row['label']} {row[key]} {row['wire']}"
def target(stdout,stderr,rc):
    require(rc==101,'old target actual exit')
    result=harness(stdout,stderr,groups,red,None)
    for name,g in groups.items():
        rows=g['boundRows']+[marker(r,'old')for r in g['rows']]
        require(result['records'][name]['rows']==rows,('literal old public result and observed callee work',name,result['records'][name]['rows'],rows))
    panic=re.findall(r"(?m)^thread '([A-Za-z0-9_:]+)'(?: \([0-9]+\))? panicked at ([^\n]+):([0-9]+):([0-9]+):\nassertion \x60left == right\x60 failed: R99_REQUIRED_PROJECTION_COUNTS\n  left: (\[[0-9, ]+\])\n right: (\[[0-9, ]+\])$",stderr)
    require(len(panic)==len(red)==stderr.count('panicked at'),'exact ten final work assertion panics')
    seen=set()
    # Source row is immutable, and is the *only* allowed intentional old panic.
    source=(pathlib.Path('crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs')).read_text().splitlines()
    site=[i+1 for i,x in enumerate(source)if 'assert_eq!(actual, expected, "R99_REQUIRED_PROJECTION_COUNTS");'in x]
    require(site==[111],'exact frozen final count assertion source coordinate')
    for name,path,line,col,left,right in panic:
        require(name in red and name not in seen,'exact named final red panic');seen.add(name)
        require(path.replace('\\','/').endswith('crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs')and line==str(site[0])and col=='5','exact frozen final count assertion site')
        require(json.loads(left)==red[name]['oldCounts'] and json.loads(right)==red[name]['requiredCounts'],'exact old actual versus new work counts in failure')
    require(seen==set(red),'ten genuine red terminal assertions')
    return dict(**result,panics=[list(x)for x in panic],exit=rc)
def retained_row(actual,model):
    if 'NAN32'not in model:
        require(actual==model,('literal retained raw row',actual,model));return
    # Only source-declared NaN query.x/cutoff fields may have an unspecified
    # NaN payload/sign. Actual archived strings remain exact and will be
    # joined literally to corrected same-host rows, without a broad waiver.
    require(model.count('NAN32')==1 and ('case=invalid_nan_point'in model or 'case=invalid_cutoffs'in model),'specific source Nan field')
    p=re.fullmatch(re.escape(model).replace('NAN32','([0-9a-f]{8})'),actual)
    require(p is not None,('retained specific NaN field shape',actual,model))
    value=int(p[1],16);require(value&0x7f800000==0x7f800000 and value&0x007fffff!=0,'actual represented NaN classification')
def capture(out,base):
    raw=[(out/(base+'.'+kind)).read_bytes()for kind in ('stdout','stderr','status')]
    require(re.fullmatch(rb'(?:0|[1-9][0-9]*)\n',raw[2])is not None,'real process exit form')
    return raw[0].decode(),raw[1].decode(),int(raw[2]),dict(zip(('stdout','stderr','status'),map(pin,raw)))
def expected_files():
    names=['oracle','retained-oracle','fetch']
    for profile in ('debug','release'):
        names += [profile+'.compile',profile+'.target']+[profile+'.retained'+str(i)for i in range(6)]
    return {n+'.'+kind for n in names for kind in ('stdout','stderr','status')}|{'source.actual.json'}
def verify(out):
    require({p.name for p in out.iterdir()}in (expected_files(),expected_files()|{'verify.actual.json','manifest.sha256'}),'complete capture inventory')
    s=load(out/'source.actual.json');m=load(P/'source-pins.json')
    require(s['canonical']==m['canonical']and s['sourcePinSHA']==h((P/'source-pins.json').read_bytes()),'exact actual source proof')
    a=capture(out,'oracle');b=capture(out,'retained-oracle');f=capture(out,'fetch')
    require(a[:3]==('R99_ORACLE_PURE_PASS 17 89 16 73\n','',0),'exact pure independent oracle')
    require(b[:3]==('R99_RETAINED_SOURCE_MODEL_PASS 6 23 373\n','',0),'exact retained source model')
    require(f[2]==0,'actual locked fetch')
    result=dict(mode='old',source=s,oracle=a[3],retainedOracle=b[3],fetch=f[3],profiles={})
    for profile in ('debug','release'):
        c=capture(out,profile+'.compile')
        require(c[2]==0 and 'Finished 'in c[1] and 'Executable 'in c[1] and 'test result:'not in c[0],'compile only then actual real runtime')
        t=capture(out,profile+'.target')
        live=target(*t[:3]);live['captures']=t[3]
        row=dict(compile=c[3],target=live,retained=[])
        for i,control in enumerate(adjacent):
            x=capture(out,profile+'.retained'+str(i));require(x[2]==0,'retained process rc')
            actual=harness(x[0],x[1],control['markers'],[],0)
            require(len(actual['records'])==control['expectedTestCount'],'retained named controls')
            require(sum(len(a['rows'])for a in actual['records'].values())==control['expectedMarkerCount'],'complete retained marker rows')
            for name,old_rows in control['markers'].items():
                observed=actual['records'][name]['rows']
                require(len(observed)==len(old_rows),'retained rows per test')
                for got,want in zip(observed,old_rows,strict=True):retained_row(got,want)
            row['retained'].append(dict(test=control['test'],**actual,captures=x[3]))
        result['profiles'][profile]=row
    return result
def manifest(out):
    paths=sorted(expected_files()|{'verify.actual.json'})
    return ''.join(h((out/n).read_bytes())+'  '+n+'\n'for n in paths).encode()
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['old']);p.add_argument('out',type=pathlib.Path);p.add_argument('--hard',action='store_true');n=p.parse_args()
    result=verify(n.out);raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    if n.hard:
        require(subprocess.check_output([sys.executable,'-B',str(P/'verify-source.py')])==(n.out/'source.actual.json').read_bytes(),'actual source literal hard replay')
        require(raw==(n.out/'verify.actual.json').read_bytes(),'actual proof literal hard replay')
        require(manifest(n.out)==(n.out/'manifest.sha256').read_bytes(),'complete hard manifest')
        require({p.name for p in n.out.iterdir()}==expected_files()|{'verify.actual.json','manifest.sha256'},'hard complete actual inventory')
    else:
        (n.out/'verify.actual.json').write_bytes(raw)
        (n.out/'manifest.sha256').write_bytes(manifest(n.out))
    print('R99_CLOSEST_OLD_PROOF_PASS 2 17 10 7 89 16 73 2 23 373',len(expected_files())+2)
if __name__=='__main__':main()
