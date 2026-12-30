"""Independent actual-runtime guard. No renderer/browser is launched here."""
import argparse,base64,gzip,hashlib,json,re,struct,subprocess,sys,zlib
from pathlib import Path

ROOT,CHILD,PEER='R100Branch','R100Child','R100Peer'
WIRE='396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17'
VIEWS=(('desktop',1440,900),('mobile',390,844))
ROWS=('local selected-root gizmo-shown selected-override-on direct-hide-on direct-hide-off direct-override-restored direct-peer-selected direct-clear root-undo root-reselected root-redo root-clear child-undo child-reselected child-redo child-clear peer-undo peer-reselected peer-redo visibility-undo-delete visibility-override-off visibility-child visibility-hidden visibility-undo visibility-redo').split()
KEYS=('rgba','png','json','glb','tree.json')
TEST=('scripts/r100-studio-redo-selection/fixture.glb','scripts/r100-studio-redo-selection/fixture.sha256','scripts/r100-studio-redo-selection/write_fixture.py','scripts/r100-studio-redo-selection/browser.cjs','scripts/r100-studio-redo-selection/verify.py','apps/studio/src/r100_redo_selection_tests.rs')
BUILD=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria-extras/src/history.rs','crates/tria-extras/src/gizmo.rs')
BASE='cbb08792f5fd235deb08765d616d39da9b6d7da5'
BASE_TREE='17cec5b0d434d328a4d15879d3483603a9ee7715'
NATIVE=TEST[-1];LIB='apps/studio/src/lib.rs'
REGISTRATION=b'\n#[cfg(test)]\nmod r100_redo_selection_tests;\n'

H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
def strict(b):
    def dup(rows):
        d={}
        for k,v in rows:
            assert k not in d,k
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=dup,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def safe(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def g(root,*args):return subprocess.check_output(['git','-C',str(root),*args])
def need(x,msg):
    if not x:raise AssertionError(msg)
def decode_png(raw,expected):
    need(raw.startswith(b'\x89PNG\r\n\x1a\n'),'not actual PNG')
    pos=8;data=[];shape=None;ended=False
    while pos<len(raw):
        need(pos+12<=len(raw),'truncated PNG chunk')
        n=struct.unpack_from('>I',raw,pos)[0];kind=raw[pos+4:pos+8];start=pos+8;end=start+n
        need(end+4<=len(raw),'PNG chunk length')
        chunk=raw[start:end];crc=struct.unpack_from('>I',raw,end)[0]
        need(zlib.crc32(kind+chunk)&0xffffffff==crc,'PNG CRC');pos=end+4
        if kind==b'IHDR':
            need(shape is None and len(chunk)==13,'PNG IHDR')
            w,h,bits,typ,comp,filt,inter=struct.unpack('>IIBBBBB',chunk)
            need((w,h)==expected and bits==8 and typ in (2,6) and (comp,filt,inter)==(0,0,0),'unsupported or unsafe screenshot encoding');shape=w,h,3 if typ==2 else 4
        elif kind==b'IDAT':
            need(shape is not None and not ended,'PNG IDAT order');data.append(chunk)
        elif kind==b'IEND':
            need(n==0 and pos==len(raw) and data and not ended,'PNG IEND');ended=True;break
        else:need(kind[0]&32,'unexpected critical PNG chunk')
    need(shape is not None and ended,'incomplete PNG')
    w,h,bpp=shape;stride=w*bpp;maxdata=(stride+1)*h
    dz=zlib.decompressobj();plain=dz.decompress(b''.join(data),maxdata+1)
    need(len(plain)==maxdata and dz.eof and not dz.unused_data and not dz.unconsumed_tail,'PNG inflate length')
    previous=bytearray(stride);pixels=bytearray()
    def paeth(a,b,c):
        p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        start=y*(stride+1);kind=plain[start];row=bytearray(plain[start+1:start+1+stride]);need(kind<=4,'unknown PNG filter')
        for x in range(stride):
            a=row[x-bpp] if x>=bpp else 0;b=previous[x];c=previous[x-bpp] if x>=bpp else 0
            delta=0 if kind==0 else a if kind==1 else b if kind==2 else (a+b)//2 if kind==3 else paeth(a,b,c);row[x]=(row[x]+delta)&255
        if bpp==4:pixels.extend(row)
        else:
            for i in range(0,stride,3):pixels.extend(row[i:i+3]);pixels.append(255)
        previous=row
    return w,h,bytes(pixels)
def frame(x):
    assert len(x)>=28 and x[:4]==b'glTF'
    version,total,jlen,jtype=struct.unpack_from('<IIII',x,4)
    assert version==2 and total==len(x) and jtype==0x4e4f534a
    assert 20+jlen<=len(x)
    return strict(x[20:20+jlen])
def meshed_names(x):
    return [n['name'] for n in frame(x)['nodes'] if 'mesh'in n]
def provenance(a,d):
    s=d['source'];t,b,p,bind,o,host=[x.resolve()for x in (a.test_source,a.build_source,a.pages,a.binding,a.origin,a.expected_host)]
    h=(a.host_source or a.test_source).resolve()
    assert strict(safe(host))=={k:s[k]for k in ('commit','tree','buildCommit','buildTree','hostCommit','hostTree','runId','attempt','job')}
    assert [s['hostCommit'],s['hostTree']]==g(h,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert not g(t,'status','--porcelain','--untracked-files=no')
    assert [s['commit'],s['tree']]==g(t,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert [s['buildCommit'],s['buildTree']]==g(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    wanted={}
    for root,names in ((h,TEST),(b,BUILD)):
        assert not g(root,'status','--porcelain','--untracked-files=no')
        for n in names:
            x=safe(root/n);assert x==g(root,'show','HEAD:'+n);wanted[n]=pair(x)
    assert s['files']==wanted
    x=safe(t/TEST[0]);assert len(x)==1328 and H(x)==WIRE and pair(x)==d['wire']
    html=safe(p/'studio/index.html');bb=safe(bind);r=strict(bb)
    assert r['schema']=='tria-build-input-binding-v1' and r['kind']=='studio' and r['mode']=='fresh_build'
    assert r['outputs']=={'dist/Tria-Studio.html':H(html)} and len(html)<=8*1024*1024 and b'__WASM__'not in html
    inputs=r['inputs']['files'];assert H(json.dumps(inputs,sort_keys=True,separators=(',',':')).encode())==r['inputs']['sha256']
    for name,digest in inputs.items():assert H(g(b,'show','HEAD:'+name))==digest,name
    # Recompute the full declared source closure independently from the exact
    # build checkout; stale bindings or an omitted tracked input cannot pass.
    sys.path.insert(0,str(b/'scripts'));import artifact_inputs
    names={n.decode()for n in g(b,'ls-tree','-r','--name-only','-z','HEAD').split(b'\0')if n}
    assert artifact_inputs.input_snapshot(b,names,'studio')==r['inputs']
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);assert m
    w=gzip.decompress(base64.b64decode(m[1],validate=True));assert w[:8]==b'\0asm\1\0\0\0' and H(w)==r['embedded_wasm_sha256']
    built={**pair(html),'binding':pair(bb),'embeddedWasm':pair(w),'inputCount':len(inputs),'inputSha256':r['inputs']['sha256']}
    assert s['built']==built
    origin=safe(o);assert H(origin)==a.expected_origin_sha and pair(origin)==s['origin'];z=strict(origin)
    assert z['schema']=='tria-r100-studio-redo-selection-origin-v1' and z['source']=={'commit':s['buildCommit'],'tree':s['buildTree']} and z['studio']==built
    if z['mode']=='fresh_for_observation':
        assert z['compileOrigin']=={k:s[k]for k in ('runId','attempt','job')}
        assert (s['commit'],s['tree'])==(s['buildCommit'],s['buildTree'])==(s['hostCommit'],s['hostTree']) and s['testOnly'] is None
    else:
        assert z['mode']=='reused_verified_main_diagnostics' and z['compileOrigin']['runId']!=s['runId']
        assert (s['buildCommit'],s['buildTree'])==(BASE,BASE_TREE) and z['compileOrigin']==dict(runId=52824997757,attempt=1,job='graphics-linux')
        assert z['transport']==dict(runId=52830746115,jobId=163539555638,artifactId=18273224053,bytes=11483058,sha256='66e192d3ef4009fe5609bef1ffbb486b306f6a7b4d49aa7d78aa9512b29d1d59',originalArtifactId=18274120084,originalArtifactSha256='fd0b9fd8146493a5c1bd34b2d0300f06b3d6dde403755dd9cbc778790930faae')
        assert built['sha256']=='f044dda37d0d9699ee9bc114350d9f73b828c65f8d901d692a82387db2024af2'
        assert built['binding']['sha256']=='21484141d16fd9af3813bc648ad8b972db01a4c30581c647f87106485d93b586'
        assert g(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[BASE]
        diff=sorted(g(t,'diff','--name-status','--no-renames',BASE,'HEAD').decode().strip().splitlines())
        assert diff==sorted(['A\t'+NATIVE,'A\t'+TEST[0],'M\t'+LIB])
        for n in (NATIVE,TEST[0]):assert g(t,'show','HEAD:'+n)==g(h,'show','HEAD:'+n)
        reg=g(t,'show','HEAD:'+LIB);assert reg==g(b,'show','HEAD:'+LIB)+REGISTRATION
        assert s['testOnly']==dict(diff=diff,registration=pair(reg),native=pair(g(t,'show','HEAD:'+NATIVE)),fixture=pair(g(t,'show','HEAD:'+TEST[0])))
    return built
def raw(e,row,stem,seen):
    assert set(row)=={'state','files'} and set(row['files'])==set(KEYS)
    result={}
    for k in KEYS:
        ref=row['files'][k];name=stem+'.'+k
        assert ref['file']==name and set(ref)=={'file','bytes','sha256'} and name not in seen
        x=safe(e/name);assert pair(x)=={v:ref[v]for v in ('bytes','sha256')}
        seen.add(name);result[k]=x
    s=row['state'];w,h=s['physical'];assert 0<w<=4096 and 0<h<=4096 and len(result['rgba'])==4*w*h and any(x!=result['rgba'][i%4]for i,x in enumerate(result['rgba']))
    assert decode_png(result['png'],(w,h))[2]==result['rgba']
    assert strict(result['tree.json'])=={'tree':s['tree'],'parents':s['parents']}
    assert strict(result['json'])['version']=='1.0.0';frame(result['glb'])
    return result
def equal(a,b,names=('rgba','json','glb','tree.json')):
    for k in names:assert a[k]==b[k],k
def stack(s,u,r,nu,nr):
    assert s['preview']==dict(undoCount=u,redoCount=r,nextUndo=nu,nextRedo=nr)
    assert (s['undo'],s['redo'])==(u>0,r>0)
def none(s):
    return s['nativeName']=='' and s['nativeId']==0 and s['picked']=='—' and all(not n['selected']for n in s['tree']) and not s['gizmo']['hasTarget'] and s['branch']['nodeId']is None
def selected(s,ids,name):
    assert s['nativeName']==s['picked']==name and s['nativeId']==ids[name]
    assert [n['id']for n in s['tree']if n['selected']]==[ids[name]]
def onepeer(s,ids):
    assert [n['name']for n in s['tree']]==[PEER] and s['tree'][0]['visible']
    assert s['parents']==[dict(nodeId=str(ids[PEER]),parentId=None)]
def lane(l,want,view,w,h,e,seen):
    assert (l['view'],l['w'],l['h'])==(view,w,h)
    assert list(l['caps'])==ROWS and set(l['actions'])==(set(ROWS)-{'local'})|{'load'}
    a={n:raw(e,l['caps'][n],view+'-'+n,seen)for n in ROWS}
    s={n:l['caps'][n]['state']for n in ROWS};ids=l['ids']
    assert set(ids)=={ROOT,CHILD,PEER} and len(set(ids.values()))==3 and all(type(v)is int and v>0 for v in ids.values())
    for n,z in s.items():
        assert z['scene']==10 and z['backend']=='CPU · Rust/WASM' and z['engine']=='cpu' and not z['busy'] and not z['dragging'] and z['staticExport']
        assert z['scopeRole']=='status' and z['address']==s['local']['address'] and z['layout']['document']<=w+1
        assert [z[k]for k in ('t','yaw','pitch','zoom','playing','physical')]==[s['local'][k]for k in ('t','yaw','pitch','zoom','playing','physical')]
        assert [r['nodeId']for r in z['rows']]==[r['id']for r in z['tree']]
        assert all(row['selected']==str(node['selected']).lower()for row,node in zip(z['rows'],z['tree'],strict=True))
    assert all(s[b]['serial']>s[a]['serial']for a,b in zip(ROWS,ROWS[1:]))
    for n,act in l['actions'].items():
        assert act['activation']==('keyboard'if view=='desktop'else'touch')
        assert any(x['trusted']and x['type']in ('click','input')for x in act['events']),n
        assert act['box']['width']>0 and act['box']['height']>0
    assert none(s['local'])
    assert [n['name']for n in s['local']['tree']]==[ROOT,CHILD,PEER]
    assert s['local']['parents']==[dict(nodeId=str(ids[ROOT]),parentId=None),dict(nodeId=str(ids[CHILD]),parentId=str(ids[ROOT])),dict(nodeId=str(ids[PEER]),parentId=None)]
    direct=a['direct-hide-on'];off=a['direct-hide-off']
    onepeer(s['direct-hide-on'],ids);assert none(s['direct-hide-on']) and s['direct-hide-on']['override'] and s['direct-hide-on']['gizmo']['visible']
    assert meshed_names(direct['glb'])==[PEER]
    equal(direct,off,('json','glb','tree.json'));assert direct['rgba']!=off['rgba'] and not s['direct-hide-off']['override']
    equal(direct,a['direct-override-restored']);equal(direct,a['direct-clear'])
    for tag,name in (('root',ROOT),('child',CHILD)):
        stack(s[tag+'-undo'],0,1,None,'hide_subtree');assert none(s[tag+'-undo']);selected(s[tag+'-reselected'],ids,name)
        z=s[tag+'-redo'];onepeer(z,ids);stack(z,1,0,'hide_subtree',None);assert z['override']and z['gizmo']['visible']and not z['gizmo']['hasTarget'] and z['branch']['nodeId']is None
        assert z['scope'].startswith('No selection: all eligible shaded scene draws.')
        if want:assert none(z);equal(direct,a[tag+'-redo'])
        else:
            assert z['nativeName']==z['picked']==name and z['nativeId']==ids[name]and all(not n['selected']for n in z['tree'])
            assert ids[name]not in [n['id']for n in z['tree']];equal(off,a[tag+'-redo'])
        assert none(s[tag+'-clear']);equal(direct,a[tag+'-clear']);stack(s[tag+'-clear'],1,0,'hide_subtree',None)
    assert l['results']==[dict(target='root',clean=want),dict(target='child',clean=want)]
    selected(s['peer-redo'],ids,PEER);assert s['peer-redo']['gizmo']['hasTarget'];stack(s['peer-redo'],1,0,'hide_subtree',None);equal(a['direct-peer-selected'],a['peer-redo'])
    v=s['visibility-redo'];selected(v,ids,CHILD);assert v['visibility']==dict(nodeId=str(ids[CHILD]),localVisible=False,effectiveVisible=False)and not v['gizmo']['hasTarget'] and not v['override']
    stack(v,1,0,'visibility',None);assert [n['name']for n in v['tree']]==[ROOT,CHILD,PEER];equal(a['visibility-hidden'],a['visibility-redo'])
    return dict(view=view,rows=len(ROWS),rawFiles=len(ROWS)*len(KEYS),rootAndChildCleared=want,survivingPeerOverride=want,unaffectedSiblingPreserved=True,authoredVisibilityPreserved=True)
def native(a,want):
    if not a.native_evidence:return None
    assert all(getattr(a,x)for x in ('native_reference_log','native_desired_log','native_desired_exit','native_retained_log'))
    e=a.native_evidence.resolve()
    expected={'authored.glb'}|{f'{tag}-{phase}.{ext}'for tag in ('root','child')for phase in ('direct-on','direct-off','redo','cleared')for ext in ('rgba','json','glb','tree.json')}
    assert {p.name for p in e.iterdir()}==expected and len(expected)==33
    assert H(safe(e/'authored.glb'))==WIRE
    for tag in ('root','child'):
        phase={p:{ext:safe(e/f'{tag}-{p}.{ext}')for ext in ('rgba','json','glb','tree.json')}for p in ('direct-on','direct-off','redo','cleared')}
        for p in phase.values():assert len(p['rgba'])==128*96*4 and meshed_names(p['glb'])==[PEER]
        equal(phase['direct-on'],phase['direct-off'],('json','glb','tree.json'))
        assert phase['direct-on']['rgba']!=phase['direct-off']['rgba']
        equal(phase['direct-on'if want else'direct-off'],phase['redo'])
        equal(phase['direct-on'],phase['cleared'])
    ref=safe(a.native_reference_log.resolve()).decode();ret=safe(a.native_retained_log.resolve()).decode();de=safe(a.native_desired_log.resolve()).decode();token=str(want).lower();not_token=str(not want).lower()
    for tag in ('root','child'):
        mark=f'R100_REDO_OBS target={tag} selection_cleared={token} override_on_pixels={token} override_off_pixels={not_token}'
        assert ref.count(mark)==1 and de.count(mark)==1
    assert f'R100_REDO_REFERENCE root={token} child={token}'in ref and 'test result: ok. 1 passed; 0 failed;'in ref
    assert 'R100_REDO_RETAINED sibling=1 authored_visibility=1'in ret and 'test result: ok. 1 passed; 0 failed;'in ret
    assert safe(a.native_desired_exit.resolve())==(b'0\n'if want else b'101\n')
    if want:assert 'test result: ok. 1 passed; 0 failed;'in de
    else:assert 'R100_REDO_STALE_SELECTION:'in de and 'test result: FAILED. 0 passed; 1 failed;'in de
    return dict(rawFiles=33,referencePass=True,desiredPass=want,retainedSiblingAndVisibility=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--expect',choices=('old','desired'))
    for k in ('raw','runner-exit','test-source','build-source','host-source','pages','binding','origin','expected-host','evidence','native-evidence','native-reference-log','native-desired-log','native-desired-exit','native-retained-log'):p.add_argument('--'+k,type=Path)
    p.add_argument('--expected-origin-sha');a=p.parse_args()
    if a.self_test:
        assert len(ROWS)==26 and len(KEYS)==5
        x=(Path(__file__).resolve().parent/'fixture.glb').read_bytes();assert len(x)==1328 and H(x)==WIRE and meshed_names(x)==[CHILD,PEER]
        print('R100 parser/fixture only: 26 browser rows per lane; no runtime claim.')
        return
    assert a.expect and all(getattr(a,k)for k in ('raw','runner_exit','test_source','build_source','pages','binding','origin','expected_host','expected_origin_sha','evidence'))
    want=a.expect=='desired';d=strict(safe(a.raw.resolve()));assert d['schema']=='tria-r100-studio-redo-selection-v1'and d['playwright']=='1.62.1'and d['targetPassed']is want
    assert safe(a.runner_exit.resolve())==(b'0\n'if want else b'1\n') and d['signals']==dict(errors=[],external=[],http=[])
    built=provenance(a,d);seen=set();e=a.evidence.resolve()
    lanes=[lane(l,want,v,w,h,e,seen)for l,(v,w,h)in zip(d['lanes'],VIEWS,strict=True)]
    assert len(seen)==260 and {p.name for p in e.iterdir()}==seen
    nr=native(a,want)
    print(json.dumps(dict(schema='tria-r100-studio-redo-selection-independent-v1',result=a.expect,actualTargetPassed=want,source=d['source'],built=built,lanes=lanes,native=nr,rawBrowserFiles=len(seen)),sort_keys=True,indent=2))
if __name__=='__main__':main()
