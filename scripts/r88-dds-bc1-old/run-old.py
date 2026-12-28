#!/usr/bin/env python3
"""R88 exact old DDS BC1 native runtime evidence and retained prior source groups. No source changes."""
import argparse,hashlib,importlib.util,json,os,re,subprocess
from pathlib import Path
ROOT=Path.cwd().resolve();OWN=ROOT/'scripts/r88-dds-bc1-old'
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
    need(p['schema']=='r88-dds-bc1-old-source-v1-bound','must bind canonical first')
    head=tx('rev-parse','HEAD');base=p['base'];can=p['canonical'];candidate=p['candidate'];actual=p['acceptedMainActual']
    for ref in (base,can,candidate):
        need(re.fullmatch('[0-9a-f]{40}',ref['commit'])and re.fullmatch('[0-9a-f]{40}',ref['tree'])and tx('rev-parse',ref['commit']+'^{tree}')==ref['tree'],'exact bound direct tree')
    need(base['tree']==candidate['tree']==p['candidateTree']and not git('diff',base['commit'],candidate['commit']),'accepted same promoted tree')
    need(os.environ.get('GITHUB_SHA')==head and tx('show','-s','--format=%P',head)==can['commit']and tx('show','-s','--format=%P',can['commit'])==base['commit']and not tx('status','--porcelain','--untracked-files=no'),'exact sole parent/helper/canonical/accepted and clean hosted checkout')
    need(actual=={'run':'52353874944','receiptSha256':'ad09e979fb63f38154a62b0b7fd36bd542c96961b220403e9e2deb67b330d66e'},'exact accepted main physical receipt pin')
    hist=p['priorFiles'];own=p['ownFiles'];need(len(hist)==p['priorCount']==210 and set(own)=={'crates/tria/tests/r88_dds_bc1.rs','scripts/verify-r88-dds-bc1.py'}and not set(hist)&set(own),'complete exact prior and own scopes')
    for n,v in hist.items():
        exact_file(base['commit'],n,v);need(git('show',can['commit']+':'+n)==git('show',base['commit']+':'+n),'canonical prior retained '+n)
    for n,v in own.items():
        exact_file(can['commit'],n,v);need(not git('ls-tree',base['commit'],'--',n),'new own frozen test only '+n)
    old_raw=(OWN/'prior-retained.json').read_bytes();need(M(old_raw)==p['priorRetained'],'exact independently replayed prior actual origin')
    prev=L(old_raw);need(prev['schema']=='r88-dds-bc1-prior-r87-retained-v1'and prev['status']=='PASS'and prev['acceptedR87']==base and prev['acceptedMainActual']==actual,'prior admission joined')
    prior=prev['correctedNative'];need(prior['run']=='52336749458'and prior['job']=='161869411204'and prior['artifact']=='18067323303'and prior['zip']=={'bytes':260711,'sha256':'fb00d9b828626238fba1b32617e1c63960297a2d377d11b7077ec022a7fccac6'}and prior['memberCount']==len(prior['members'])==171 and prior['manifestCount']==170 and prior['allPriorRawReceiptsReplayed']is True,'literal independently replayed complete prior native actual')
    need(set(prev['profiles'])=={'debug','release'}and prev['correctedOfficial']['allFourMembersExact']is True,'prior actual both-profile and separate source-only official')
    src=dict(checkout=head,checkoutTree=tx('rev-parse','HEAD^{tree}'),base=base,canonical=can,candidate=candidate,acceptedMainActual=actual,sourcePins=M(raw),priorOrigin=M(old_raw),priorCorrectedNative={k:v for k,v in prior.items()if k!='members'},priorCount=len(hist),ownCount=len(own),run=os.environ.get('GITHUB_RUN_ID'),attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),job=os.environ.get('GITHUB_JOB'))
    return src,prev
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
def replay_profile(d,profile,prev,gs,write_receipts=False):
    bc1,bmp,tga,kept=gs
    def raw(label):return (d.joinpath(label+'.stdout').read_bytes(),d.joinpath(label+'.stderr').read_bytes(),int(d.joinpath(label+'.exit').read_text()))
    expected=set()
    for label,pkg,test,name,feat in specs(kept):
        need(L(d.joinpath(label+'.argv.json').read_bytes())==command(profile,pkg,test,name,feat),'exact actual native command '+profile+'/'+label)
        expected|={label+s for s in ('.argv.json','.stdout','.stderr','.exit')}
    a,b,rc=raw('r88');r88=bc1.native(a.decode(),b.decode(),rc,'old',ROOT)
    a,b,rc=raw('r87');r87=bmp.native(a.decode(),b.decode(),rc,'corrected')
    a,b,rc=raw('r86');r86=tga.native(a.decode(),b.decode(),rc,'corrected')
    r72=kept.prior_r72(*raw('r72'));r79=kept.prior_r79(ROOT,*raw('r79'),d/'r79-raw')
    ext={n:kept.extension(*raw(n),n)for n in kept.EXT_NAMES}
    rec={'r88':r88,'r87':r87,'r86':r86,'r72':r72,'r79':r79}
    need(r88['namedResult']['passed']==1 and r88['namedResult']['failed']==3 and r88['oldMissing']==21 and r88['legacy']==9 and r88['legacyForgery']==1 and r88['valid']==8 and r88['denials']==31 and r88['facade']==4,'actual sole intended R88 runtime 1/3 and all53 rows')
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
    row={'ownPass':1,'ownFail':3,'validMissing':8,'denialMissing':11,'facadeMissing':2,'oldMissing':21,'validRows':8,'denialRows':31,'facadeRows':4,'legacyRows':9,'legacyForgery':1,'priorR87Pass':r87['namedResult']['passed'],'priorR86Pass':r86['namedResult']['passed'],'retainedR72Pass':r72['passed'],'retainedR72Rows':r72['rowCount'],'retainedR79Pass':r79['passed'],'retainedR79Rows':r79['rowCount'],'retainedR79Raw':len(r79['rawFiles']),'retainedNamedExtensions':sorted(ext)}
    return rec,ext,row
def cross_profile(records):
    a,b=records['debug'][0],records['release'][0]
    need(all(a[k]['rows']==b[k]['rows']for k in ('r88','r87','r86','r72','r79'))and a['r79']['rawFiles']==b['r79']['rawFiles'],'all complete both-profile actual raw rows and R79 file map literal exact')
def manifest(out):
    entries=list(out.rglob('*'));need(all(not q.is_symlink()for q in entries),'regular raw evidence only')
    save(out/'manifest.json',{q.relative_to(out).as_posix():M(q.read_bytes())for q in sorted(entries)if q.is_file()})
def native(out,src,prev):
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
        rec[profile]=replay_profile(d,profile,prev['profiles'][profile],gs,True)
    cross_profile(rec)
    save(out/'summary.json',dict(status='confirmed_guarded_red',source=src,versions=versions,allOldRuntimeNamedRedExact=True,allPriorR87RawExact=True,allPreviouslyAdmittedR86RawExact=True,allPriorR72R79RawExact=True,bothProfilesExact=True,optionalCorpusNotRun=True,profiles={p:v[2]for p,v in rec.items()}))
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('native','official-source'));p.add_argument('--out',required=True,type=Path);p.add_argument('--official-tar',type=Path);a=p.parse_args();out=a.out.resolve()
    need(out.is_relative_to(ROOT/'dist')and not out.exists(),'fresh isolated owner evidence output');out.mkdir(parents=True)
    try:
        s,prev=verify_source();save(out/'source.json',s)
        if a.mode=='native':native(out,s,prev)
        else:
            need(a.official_tar is not None,'single existing exact shared official tar')
            r=guards()[0].official_source(a.official_tar.read_bytes());save(out/'official-source.json',r)
            save(out/'summary.json',dict(status='official_source_only',source=s,reference=r,nativeCodecOrPixelParityClaim=False))
    finally:manifest(out)
if __name__=='__main__':main()
