#!/usr/bin/env python3
"""R88 corrected DDS BC1 native runtime evidence and retained prior source groups. No source changes."""
import argparse,hashlib,importlib.util,json,os,re,subprocess
from pathlib import Path
ROOT=Path.cwd().resolve();OWN=ROOT/'scripts/r88-dds-bc1-corrected'
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def need(ok,why):
    if not ok:raise RuntimeError(why)
def L(raw):
    def unique(ps):
        d=dict(ps);need(len(d)==len(ps),'duplicate JSON field');return d
    return json.loads(raw,object_pairs_hook=unique)
def load(p,name):
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def save_bytes(p,b):
    need(not p.exists(),'never overwrite raw evidence '+str(p));p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
def save(p,obj):save_bytes(p,(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode())
def git(*a):return subprocess.check_output(['git',*a],cwd=ROOT,env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def tx(*a):return git(*a).decode().strip()
def exact_file(ref,p,rec):
    f=ROOT/p;need(f.is_file()and not f.is_symlink(),'exact regular source '+p);b=f.read_bytes()
    need(M(b)=={k:rec[k]for k in ('bytes','sha256')}and tx('rev-parse',ref+':'+p)==rec['blob']and git('show',ref+':'+p)==b and git('show','HEAD:'+p)==b,'exact direct source bytes '+p)
def verify_source():
    raw=(OWN/'source-pins.json').read_bytes();p=L(raw)
    need(p['schema']=='r88-dds-bc1-corrected-source-v1-bound','must bind actual normalized source first')
    head=tx('rev-parse','HEAD');base=p['base'];can=p['canonical'];candidate=p['candidate'];old_can=p['oldCanonical'];old_helper=p['oldHelper'];pre=p['preformat'];norm=p['normalized'];actual=p['acceptedMainActual']
    for ref in (base,can,candidate,old_can,old_helper,pre,norm):
        need(re.fullmatch('[0-9a-f]{40}',ref['commit'])and re.fullmatch('[0-9a-f]{40}',ref['tree'])and tx('rev-parse',ref['commit']+'^{tree}')==ref['tree'],'exact bound direct tree')
    need(base['tree']==candidate['tree']==p['candidateTree']and not git('diff',base['commit'],candidate['commit']),'accepted same-tree prior promotion')
    need(os.environ.get('GITHUB_SHA')==head and tx('show','-s','--format=%P',head)==norm['commit']and tx('show','-s','--format=%P',norm['commit'])==pre['commit']and tx('show','-s','--format=%P',pre['commit'])==can['commit']and tx('show','-s','--format=%P',can['commit'])==old_can['commit']and tx('show','-s','--format=%P',old_can['commit'])==base['commit']and tx('show','-s','--format=%P',old_helper['commit'])==old_can['commit']and not tx('status','--porcelain','--untracked-files=no'),'exact current helper/normalized/preformat/canonical and preserved exact V1 and V2 child ancestry')
    need(can=={'commit':'8973931060e66f2ab0b95d0a00552d02863a542f','tree':'8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396'}and sorted(git('diff','--name-only','-z',old_can['commit'],can['commit']).decode().strip('\0').split('\0'))==p['canonicalV2Delta']==['crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs','scripts/r88-gpu-depth-resolve/verify.py'],'exact actual V2 child two GPU-only calibration fixture changes')
    for n,v in p['canonicalV2Files'].items():
        bb=git('show',can['commit']+':'+n);need(M(bb)==v and git('show',pre['commit']+':'+n)==bb,'exact V2 corrected GPU-only frozen fixture '+n)
    need(set(p['canonicalV2Files'])==set(p['canonicalV2Delta']),'all two exact V2 fixture file pins')
    need(actual=={'run':'52353874944','receiptSha256':'ad09e979fb63f38154a62b0b7fd36bd542c96961b220403e9e2deb67b330d66e'},'exact accepted main physical receipt')
    for n,v in p['priorFiles'].items():
        b=git('show',base['commit']+':'+n);need(M(b)=={k:v[k]for k in ('bytes','sha256')}and tx('rev-parse',base['commit']+':'+n)==v['blob']and git('show',old_can['commit']+':'+n)==b,'exact prior direct accepted source '+n)
    for n,v in p['ownFiles'].items():
        b=git('show',old_can['commit']+':'+n);need(M(b)=={k:v[k]for k in ('bytes','sha256')}and tx('rev-parse',old_can['commit']+':'+n)==v['blob']and git('show',can['commit']+':'+n)==b and git('show',pre['commit']+':'+n)==b,'exact old and current preformat frozen own test '+n)
    for n,v in p['preformatProduct'].items():need(M(git('show',pre['commit']+':'+n))==v,'exact owner preformat approved product '+n)
    hist=p['priorFiles'];own=p['ownFiles'];current=p['currentFiles']
    need(len(hist)==p['priorCount']==210 and set(own)=={'crates/tria/tests/r88_dds_bc1.rs','scripts/verify-r88-dds-bc1.py'}and not set(hist)&set(own)and set(current)==set(hist)|set(own)|set(p['preformatProduct']),'complete old and current owned closure')
    for n,v in current.items():exact_file(norm['commit'],n,v)
    need(git('show',norm['commit']+':scripts/verify-r88-dds-bc1.py')==git('show',old_can['commit']+':scripts/verify-r88-dds-bc1.py'),'frozen actual guard byte exact after formatting')
    need(M(git('show',old_helper['commit']+':scripts/r88-dds-bc1-old/source-pins.json'))==p['oldSourcePins'],'exact remote old helper source closure')
    earlier=(OWN/'prior-retained.json').read_bytes();need(M(earlier)==p['oldPriorRetained']and earlier==git('show',old_helper['commit']+':scripts/r88-dds-bc1-old/prior-retained.json'),'old helper exact prior retained raw origin')
    prev=L(earlier);need(prev['schema']=='r88-dds-bc1-prior-r87-retained-v1'and prev['status']=='PASS'and prev['acceptedR87']==base and prev['acceptedMainActual']==actual,'prior R87 independent admission')
    prior=prev['correctedNative'];need(prior['run']=='52336749458'and prior['job']=='161869411204'and prior['artifact']=='18067323303'and prior['zip']=={'bytes':260711,'sha256':'fb00d9b828626238fba1b32617e1c63960297a2d377d11b7077ec022a7fccac6'}and prior['memberCount']==len(prior['members'])==171 and prior['manifestCount']==170 and prior['allPriorRawReceiptsReplayed']is True,'all prior R87 actual171')
    old_raw=(OWN/'prior-old.json').read_bytes();need(M(old_raw)==p['oldPrior'],'exact independently admitted old current owner origin')
    old=L(old_raw)
    need(old['schema']=='r88-dds-bc1-old-actual-compact-v1'and old['status']=='PASS'and old['oldHelper']==old_helper and old['oldCanonical']==old_can and old['oldRun']=='52366770775'and old['independentReceipt']==p['oldIndependentReceipt']=={'bytes':349285,'sha256':'7d6963080feeb74181fabd2a969c24a416afc31d77b656428fc92dc8ee376cfc'},'exact independently admitted real old red receipt')
    need(old['provider']['native']['artifact']==18080301338 and old['provider']['native']['job']==161972336644 and old['provider']['native']['original']=={'bytes':314545,'sha256':'8391c06fe30debefaf48a3f181dc9054b80e19d554f18cb5ce38049e19e9a739'}and old['provider']['official']['artifact']==18080651338 and old['provider']['official']['job']==161972336484 and old['provider']['official']['original']=={'bytes':6790,'sha256':'344483cca14c76367a96b98b4034bbc69e3ac165b9fc2d13d35be321b86cb926'}and old['provider']['shared']['artifact']==18079064226 and old['provider']['shared']['job']==161972336484 and old['provider']['shared']['original']=={'bytes':4489862,'sha256':'d7c5d2628912bc1bf9842d792885a92c76f9c2c6ca873f557685920c1a1f7688'}and all(v['terminal']=='success'for v in old['provider'].values()),'exact old provider originals and successful guarded old')
    need({n:len(v)for n,v in old['oldAllRawMembers'].items()}=={'native':181,'official':4,'shared':1}and old['allOldActual181Native4Official1Shared'] and old['priorR87All171Literal'] and old['all94OldR79FilesLiteral'] and not old['decodedParityClaim'],'complete preserved old actual inventory and scope')
    need(old['oldNativeSource']['checkout']==old_helper['commit']and old['oldOfficialSource']['checkout']==old_helper['commit']and old['oldNativeSource']['canonical']==old_can and old['oldOfficialSource']['canonical']==old_can and all(old[k]['checkoutTree']==old_helper['tree']and old[k]['sourcePins']==p['oldSourcePins']and old[k]['priorOrigin']==p['oldPriorRetained']and old[k]['run']=='52366770775'for k in ('oldNativeSource','oldOfficialSource'))and set(old['profiles'])==set(prev['profiles'])=={'debug','release'}and all(q['oldMissing']==[8,11,2]and q['oldPass']==1 and q['oldFail']==3 for q in old['profiles'].values()),'genuine old runtime red and source scope')
    need(isinstance(p['formatter'],dict)and p['formatter'].get('allExact')is True,'independent actual format receipt bound')
    src=dict(checkout=head,checkoutTree=tx('rev-parse','HEAD^{tree}'),base=base,canonical=can,preformat=pre,normalized=norm,oldCanonical=old_can,oldHelper=old_helper,candidate=candidate,acceptedMainActual=actual,sourcePins=M(raw),priorOrigin=M(earlier),oldActualOrigin=M(old_raw),oldActualIndependentReceipt=old['independentReceipt'],priorCorrectedNative={k:v for k,v in prior.items()if k!='members'},priorCount=len(hist),ownCount=len(own),currentCount=len(current),formatter=p['formatter'],run=os.environ.get('GITHUB_RUN_ID'),attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),job=os.environ.get('GITHUB_JOB'))
    return src,prev,old
def own_comparison(rec):
    rows=rec['rows'];denials=rows['denials'];facade=rows['facade']
    changed={'zero-width','zero-height','huge-width','huge-height','linear-size-short','linear-size-long','truncated-block','extra-payload','dimension-cap','pixel-cap','huge-grid-pixel-cap'}
    need(len(denials)==31 and changed<=set(denials),'exact 11 changed content and 20 retained denial groups')
    def project(group,keys):return {n:{k:v[k]for k in keys}for n,v in group.items()}
    return {k:M(C(v))for k,v in dict(legacy=rows['legacy'],legacyForgery=rows['legacyForgery'],validInputs=project(rows['valid'],('width','height','wire')),denialInputs=project(denials,('bytes_cap','dimension_cap','pixels_cap','wire')),retainedDenials={n:v for n,v in denials.items()if n not in changed},healthyFacade={n:v for n,v in facade.items()if n.startswith('healthy-')},facadeInputs=project(facade,('source','mtl','wire')),healthyFacadeFingerprints=rec['healthyFacade']).items()}
def semantic(label,r):
    keys={'r87':('rows','healthyFacade','namedResult','legacy','legacyDenials','valid','denials','facade','oldMissing'),'r86':('rows','healthyFacade','namedResult','legacy','valid','unselected','content','oldMissing'),'r72':('rows','names','passed','rowCount','exit'),'r79':('rows','names','passed','rowCount','exit','rawFiles','terminal')}[label]
    return M(C({k:r[k]for k in keys}))
def observe(d,label,cmd,env):
    save(d/(label+'.argv.json'),cmd)
    p=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True)
    for suf,b in (('.stdout',p.stdout),('.stderr',p.stderr),('.exit',(str(p.returncode)+'\n').encode())):save_bytes(d/(label+suf),b)
def command(profile,pkg,test,name=None,features=None):
    flags=[]if profile=='debug'else['--release'];need(profile in ('debug','release'),'exact profile')
    c=['cargo','+1.101.0','test','--locked','-p',pkg,*flags,'--test',test]
    if features:c+=['--features',features]
    if name:c.append(name)
    c+=['--','--test-threads=1','--nocapture']
    if name:c.append('--exact')
    return c
def specs(kept):
    return [('r88','tria','r88_dds_bc1',None,None),('r87','tria','r87_bmp24',None,None),('r86','tria','r86_tga_gray_alpha',None,None),('r72','tria-assets','r72_indexed_tga',None,None),('r79','tria','r79_dds_bc3',None,None)]+[(n,'tria-assets','v1_extensions',n,'ktx2'if n.startswith('ktx2_')else None)for n in kept.EXT_NAMES]
def guards():
    return (load(ROOT/'scripts/verify-r88-dds-bc1.py','r88bc1'),load(ROOT/'scripts/verify-r87-bmp24.py','r87bmp'),load(ROOT/'scripts/verify-r86-tga-gray-alpha.py','r86tga'),load(OWN/'verify-retained.py','retained'))
def replay_profile(d,profile,prev,old,gs,write_receipts=False):
    bc1,bmp,tga,kept=gs
    def raw(label):return (d.joinpath(label+'.stdout').read_bytes(),d.joinpath(label+'.stderr').read_bytes(),int(d.joinpath(label+'.exit').read_text()))
    expected=set()
    for label,pkg,test,name,feat in specs(kept):
        need(L(d.joinpath(label+'.argv.json').read_bytes())==command(profile,pkg,test,name,feat),'exact actual native command '+profile+'/'+label)
        expected|={label+s for s in ('.argv.json','.stdout','.stderr','.exit')}
    a,b,rc=raw('r88');r88=bc1.native(a.decode(),b.decode(),rc,'corrected',ROOT)
    a,b,rc=raw('r87');r87=bmp.native(a.decode(),b.decode(),rc,'corrected')
    a,b,rc=raw('r86');r86=tga.native(a.decode(),b.decode(),rc,'corrected')
    r72=kept.prior_r72(*raw('r72'));r79=kept.prior_r79(ROOT,*raw('r79'),d/'r79-raw')
    ext={n:kept.extension(*raw(n),n)for n in kept.EXT_NAMES}
    rec={'r88':r88,'r87':r87,'r86':r86,'r72':r72,'r79':r79}
    need(r88['namedResult']['passed']==4 and r88['namedResult']['failed']==0 and r88['oldMissing']==0 and r88['legacy']==9 and r88['legacyForgery']==1 and r88['valid']==8 and r88['denials']==31 and r88['facade']==4,'actual corrected R88 4/0 and all53 exact raw rows')
    need(own_comparison(r88)==old['comparison'],'all genuine old raw input bytes, 9 legacy, 1 forgery, 20 retained denials, both healthy complete CPU/GLB/depth frames and all selected inputs exact')
    for n in ('r87','r86','r72','r79'):
        need(semantic(n,rec[n])==prev[n],'all prior actual complete retained semantic raw rows '+profile+'/'+n)
    need(r79['rawFiles']==prev['r79RawFiles'],'all prior 47 complete R79 raw files literal SHA exact; forged DXT1 typed denial unchanged')
    need({k:{t:v[t]for t in ('names','passed','exit')}for k,v in ext.items()}==prev['extensions'],'all previously admitted named extension controls')
    for n,v in rec.items():
        q=d/(n+'-receipt.json');expected.add(q.name)
        if write_receipts:save(q,v)
        else:need(L(q.read_bytes())==v,'all actual guard receipt replay exact '+profile+'/'+n)
    q=d/'extensions-receipt.json';expected.add(q.name)
    if write_receipts:save(q,ext)
    else:need(L(q.read_bytes())==ext,'all exact extension guard replay')
    expected|={'r79-raw/'+n for n in r79['rawFiles']}
    need({p.relative_to(d).as_posix()for p in d.rglob('*')if p.is_file()}==expected,'complete isolated exact native profile raw inventory')
    row={'ownPass':4,'ownFail':0,'validMissing':0,'denialMissing':0,'facadeMissing':0,'oldMissing':0,'genuineOldRawRetained':True,'validRows':8,'denialRows':31,'facadeRows':4,'legacyRows':9,'legacyForgery':1,'priorR87Pass':r87['namedResult']['passed'],'priorR86Pass':r86['namedResult']['passed'],'retainedR72Pass':r72['passed'],'retainedR72Rows':r72['rowCount'],'retainedR79Pass':r79['passed'],'retainedR79Rows':r79['rowCount'],'retainedR79Raw':len(r79['rawFiles']),'retainedNamedExtensions':sorted(ext)}
    return rec,ext,row
def cross_profile(records):
    a,b=records['debug'][0],records['release'][0]
    need(all(a[k]['rows']==b[k]['rows']for k in ('r88','r87','r86','r72','r79'))and a['r79']['rawFiles']==b['r79']['rawFiles'],'all complete both-profile actual raw rows and R79 file map literal exact')
def manifest(out):
    entries=list(out.rglob('*'));need(all(not q.is_symlink()for q in entries),'regular raw evidence only')
    save(out/'manifest.json',{q.relative_to(out).as_posix():M(q.read_bytes())for q in sorted(entries)if q.is_file()})
def native(out,src,prev,old):
    gs=guards();kept=gs[3];env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',CARGO_TERM_COLOR='never',RUSTUP_TOOLCHAIN='1.101.0');env.pop('TRIA_ASSET_CORPUS_DIR',None)
    need(not Path(env['CARGO_TARGET_DIR']).resolve().exists(),'fresh exact owner target directory')
    versions={}
    for label,cmd in [('rust',['rustc','+1.101.0','-Vv']),('cargo',['cargo','+1.101.0','-Vv'])]:
        observe(out,label,cmd,env);raw=(out/(label+'.stdout')).read_bytes()
        need((out/(label+'.exit')).read_bytes()==b'0\n'and not(out/(label+'.stderr')).read_bytes()and b'1.101.0'in raw,'exact pinned current toolchain');versions[label]=M(raw)
    rec={}
    for profile in ('debug','release'):
        d=out/profile;d.mkdir();rawdir=d/'r79-raw';rawdir.mkdir()
        for label,pkg,test,name,feat in specs(kept):
            observe(d,label,command(profile,pkg,test,name,feat),{**env,**({'TRIA_R79_DDS_RAW':str(rawdir.resolve())}if label=='r79'else{})})
        rec[profile]=replay_profile(d,profile,prev['profiles'][profile],old['profiles'][profile],gs,True)
    cross_profile(rec)
    save(out/'summary.json',dict(status='corrected',source=src,versions=versions,allCorrectedFourPassExact=True,allOldRawRetained=True,allPriorR87RawExact=True,allPreviouslyAdmittedR86RawExact=True,allPriorR72R79RawExact=True,bothProfilesExact=True,optionalCorpusNotRun=True,profiles={p:v[2]for p,v in rec.items()}))
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('native','official-source'));p.add_argument('--out',required=True,type=Path);p.add_argument('--official-tar',type=Path);a=p.parse_args();out=a.out.resolve()
    need(out.is_relative_to(ROOT/'dist')and not out.exists(),'fresh isolated owner evidence output');out.mkdir(parents=True)
    try:
        s,prev,old=verify_source();save(out/'source.json',s)
        if a.mode=='native':native(out,s,prev,old)
        else:
            need(a.official_tar is not None,'single existing exact shared official tar')
            r=guards()[0].official_source(a.official_tar.read_bytes());need(r==old['oldOfficialReference'],'same genuine official source-only actual old reference');save(out/'official-source.json',r)
            save(out/'summary.json',dict(status='official_source_only',source=s,reference=r,oldActualReferenceExact=True,nativeCodecOrPixelParityClaim=False))
    finally:manifest(out)
if __name__=='__main__':main()
