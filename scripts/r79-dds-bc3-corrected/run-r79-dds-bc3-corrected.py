#!/usr/bin/env python3
"""One exact hosted R79 corrected DDS native proof, no independent official runtime replay."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path

def req(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=sha(b))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def capture(out,n,args,r,env=None):
    args=list(map(str,args));p=subprocess.run(args,cwd=r,env=env,capture_output=True,check=False)
    (out/(n+'.stdout')).write_bytes(p.stdout);(out/(n+'.stderr')).write_bytes(p.stderr);(out/(n+'.exit')).write_text(f'{p.returncode}\n')
    dump(out/(n+'.command.json'),dict(argv=args,cwd=str(r),exit=p.returncode,rawDirectory=None if env is None else env.get('TRIA_R79_DDS_RAW')))
    return p.returncode,p.stdout,p.stderr

def replay(out,n,h,r,fixture,raw=None):
    if n=='old-official':
        src=h;prefix=n;kind='official';prior=None
    else:
        src=out;prefix=n;kind='corrected';prior=h/('old-'+n+'.receipt.json')
    cmd=[sys.executable,'-B',h/'verify-r79-dds-bc3.py','--kind',kind,'--stdout',src/(prefix+'.stdout'),'--stderr',src/(prefix+'.stderr'),'--exit',src/(prefix+'.exit'),'--oracle',h/'wire-oracle.json','--fixture-dir',fixture,'--out',out/(n+'.receipt.json')]
    if raw is not None:cmd+=['--raw',raw,'--prior',prior]
    rc,_,err=capture(out,n+'.guard',cmd,r);req(rc==0,'actual '+n+' strict guard: '+err.decode(errors='replace'))
    return json.loads((out/(n+'.receipt.json')).read_bytes())

CONTROL={
 'r68-asset':('tria-assets','r68_mtl_normal_map',[],['r68_prior_diffuse_emissive_and_height_omission','r68_desired_independent_normal_slot_and_complete_uv','r68_desired_last_accepted_and_unresolved_literal','r68_desired_malformed_prefix_and_resource_bounds'],'R68_NORM_',27),
 'r68-facade':('tria','r68_mtl_normal_map',[],['r68_prior_plain_cpu_and_independent_normal_axes','r68_desired_normal_cpu_and_glb_exchange','r68_desired_stage_byte_cap_and_unresolved_error'],'R68_NORM_',7),
 'r71-ktx2':('tria-assets','r71_ktx2_orientation',['--features','ktx2'],['r71_prior_ktx2_default_and_explicit_rd','r71_prior_ktx2_orientation_bounds','r71_desired_ktx2_explicit_logical_orientation','r71_desired_ktx2_invalid_explicit_orientation'],'R71_KTX_ORIENTATION_',17),
 'r72-tga':('tria-assets','r72_indexed_tga',[],['r72_prior_nonindexed_tga_exact','r72_prior_tga_limits_and_short_payload','r72_desired_indexed_tga_all_origins_raw_rle','r72_desired_indexed_tga_content_and_bounds','r72_domain_indexed_tga_invalid_or_unsupported_headers','r72_desired_mtl_indexed_tga_image_decode'],'R72_TGA_',47),
}

def retained_control(out,r,profile,label):
    pkg,test,features,names,prefix,count=CONTROL[label];n=profile+'-'+label;cmd=['cargo','test','--locked','-p',pkg]+(['--release'] if profile=='release' else [])+features+['--test',test,'--','--show-output','--test-threads=1'];rc,stdout,stderr=capture(out,n,cmd,r)
    req(rc==0,'actual retained '+n+' cargo exit');s=stdout.decode();e=stderr.decode();req(not re.search(r'(?m)^error(?:\[|:)',e),'no unrelated retained '+n+' native error')
    req(re.findall(r'(?m)^running (\d+) tests?$',s)==[str(len(names))],'exact retained harness count '+n)
    req(sorted(re.findall(r'(?m)^test (\S+) \.\.\. ok$',s))==sorted(names),'exact retained native test names '+n)
    req(len(re.findall(r'(?m)^test result: ok\. '+str(len(names))+r' passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;',s))==1,'complete retained terminal '+n)
    rows=sorted(re.findall(r'(?m)^'+prefix+r'[^\n]+$',s));req(len(rows)==count,'exact retained native marker count '+n)
    req(not any(re.search(r'\b(?:old|old_admitted)=true\b|\b(?:selected|rejected|typed)=false\b',row) for row in rows),'retained desired controls stay corrected '+n)
    if label=='r72-tga':
        # Existing domain fixture deliberately permits an old error shape; preserve
        # the selected actual R72 source's stricter precise diagnostic here.
        domain={'no_map':'Invalid("TGA indexed color map")','empty_map':'Invalid("TGA indexed color map")','range_overflow':'Invalid("TGA indexed color map")','palette16':'Unsupported("TGA image type 1 with 8 bpp")','index16':'Unsupported("TGA image type 1 with 16 bpp")','interleaved':'Decode("invalid TGA header flags")','alpha_descriptor':'Invalid("TGA indexed color map")','map_type2':'Decode("invalid TGA header flags")'}
        actual={}
        for row in rows:
            m=re.fullmatch(r'R72_TGA_DOMAIN case=(\w+) direct=([0-9a-f]+) detected=([0-9a-f]+) wire=[0-9a-f]+',row)
            if m:actual[m[1]]=bytes.fromhex(m[2]).decode();req(bytes.fromhex(m[3]).decode()=='Unsupported("unrecognized image encoding (expected PNG, JPEG, WebP or TGA)")','retained exact legacy unknown encoding diagnostic')
        req(actual==domain,'retained exact R72 selected domain diagnostic meanings')
    return dict(package=pkg,target=test,names=sorted(names),tests=len(names),markerCount=len(rows),markerSha256=sha('\n'.join(rows).encode()),rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();h=r/'scripts/r79-dds-bc3-corrected';fixture=r/'crates/tria/fixtures/r79-dds-bc3';req(not out.exists(),'fresh output');out.mkdir(parents=True);rc=1
    try:
        pin=json.loads((h/'source-pins.json').read_bytes());old=json.loads((h/'old-proof.json').read_bytes());head,tree,parent=git(r,'show','-s','--format=%H %T %P','HEAD').decode().strip().split()
        req(head==os.environ.get('GITHUB_SHA') and parent==pin['normalized'],'exact actual corrected helper parent')
        req(pin['lineage'][0]['commit']==parent and pin['lineage'][0]['tree']==pin['normalizedTree'] and pin['lineage'][-1]['commit']==pin['canonical'] and pin['lineage'][-1]['parents']==[pin['base']],'exact bounded accepted lineage endpoints')
        for i,entry in enumerate(pin['lineage']):
            req(git(r,'show','-s','--format=%H %T %P',entry['commit']).decode().strip()==' '.join([entry['commit'],entry['tree'],*entry['parents']]),'exact direct normalized ancestry '+entry['commit'])
            if i+1<len(pin['lineage']):req(entry['parents']==[pin['lineage'][i+1]['commit']],'exact sole source parent chain')
        req(git(r,'rev-parse',pin['base']+'^{tree}').decode().strip()==pin['baseTree'],'exact accepted main tree')
        req(not git(r,'status','--porcelain') and not git(r,'diff','--name-only',parent,head,'--','crates','packages','docs','Cargo.toml','Cargo.lock'),'clean helper-only source checkout')
        req(set(pin['fixtureCurrent'])==set(pin['oldSourcePins']['files']),'same eleven owner fixture paths')
        req(pin['canonical']=='6bbf90e7daf049aaf6722d65b7e3dce1604c5016' and pin['canonicalTree']=='358bb8515c16cc569a09e4571076655c2748f73f','exact V2 current canonical parent')
        old_pin=pin['oldSourcePins'];req(old_pin['canonical']=='bad67c049cb410f9e84fe28713bdc5720d327a2b' and old_pin['canonicalTree']=='95a4e49365125a8198078a88fdc2fed7487d740e' and old_pin['base']==pin['base'] and old_pin['baseTree']==pin['baseTree'],'exact V1 independently admitted old sibling')
        req(json.loads((h/'old-source-pin.json').read_bytes())==dict(helper='bf9dbb260d6d93987e2654d3785a1cd0148fe686',helperTree='5858cf242206ce90b121dcd021622c9c41e4caa4',**old_pin),'exact immutable actual old source receipt')
        format_pin=pin['formatReceipt'];req(format_pin['allTenFormatterExitsZero'] is True and format_pin['scope']==21 and format_pin['changed']==16 and len(format_pin['ownerRust'])==3,'exact actual formatter receipt and manual review')
        pre=pin['lineage'][1]['commit']
        for n,m in format_pin['ownerRust'].items():
            req(m['formatOnly'] is True and meta(git(r,'show',pre+':'+n))==m['before'] and meta(git(r,'show',parent+':'+n))==m['after'],'independently pinned exact normalized DDS Rust '+n)
        req(len(pin['productCurrent'])==4 and len(pin['retained'])==13,'exact product/retained source scope')
        for n,m in {**pin['fixtureCurrent'],**pin['productCurrent'],**pin['retained']}.items():req(meta((r/n).read_bytes())==m and git(r,'show',parent+':'+n)==git(r,'show',head+':'+n)==(r/n).read_bytes(),'exact normalized source '+n)
        for n,m in pin['oldSourcePins']['files'].items():
            req(meta(git(r,'show',pin['canonical']+':'+n))==m,'exact immutable original old fixture '+n)
            if not n.endswith('.rs'):req(pin['fixtureCurrent'][n]==m,'exact unchanged original binary DDS/RGBA bytes '+n)
        for n,m in pin['retained'].items():req(meta(git(r,'show',pin['base']+':'+n))==m and meta(git(r,'show',pin['canonical']+':'+n))==m,'exact previous decoder/integration/control source '+n)
        for n,m in old['oldFiles'].items():req(meta((h/n).read_bytes())==m,'immutable actual old receipt/output '+n)
        req(old['oldMarkerSha256']=='49051cee63cd05877ac9988ac5214ff60573f0296f574ab8640ac98ed05ff122','exact independent admitted old marker digest')
        for n in ('debug','release'):
            d=json.loads((h/('old-'+n+'.receipt.json')).read_bytes());req(d['classification']=='confirmed_gap' and d['markerSha256']==old['oldMarkerSha256'] and len(d['rawInventory'])==38,'exact old actual per-profile receipt '+n)
        dump(out/'source-pin.json',dict(helper=head,helperTree=tree,**pin));dump(out/'old-proof.json',old)
        for n,args,prefix in [('rustc',['rustc','-Vv'],b'rustc 1.101.0 '),('cargo',['cargo','-V'],b'cargo 1.101.0 ')]:
            e,b,err=capture(out,n,args,r);req(e==0 and not err and b.startswith(prefix),'actual pinned '+n)
        ref=replay(out,'old-official',h,r,fixture);req((out/'old-official.receipt.json').read_bytes()==(h/'old-official.receipt.json').read_bytes(),'genuine prior official valid compressed-block output exact retained')
        profiles={};prior={}
        for profile in ('debug','release'):
            raw=out/(profile+'-raw');raw.mkdir();env=os.environ.copy();env['TRIA_R79_DDS_RAW']=str(raw)
            cargo=['cargo','test','--locked','-p','tria']+(['--release'] if profile=='release' else [])+['--test','r79_dds_bc3','--','--show-output','--test-threads=1']
            capture(out,profile,cargo,r,env);d=replay(out,profile,h,r,fixture,raw);req(d['classification']=='no_gap_observed' and d['actualPassed']==4 and d['actualFailed']==0 and len(d['rawInventory'])==47,'exact corrected native result '+profile)
            req(d['markerSha256']==old['expectedCorrectedMarkerSha256'],'exact source-predicted corrected marker rows '+profile)
            kinds={re.fullmatch(r'R79_DDS_DENY case=(\S+) kind=(\S+) wire=\d+ rejected=true',line)[1]:re.fullmatch(r'R79_DDS_DENY case=(\S+) kind=(\S+) wire=\d+ rejected=true',line)[2] for line in d['denialRows']};req(kinds==old['expectedCorrectedDenialKinds'],'exact corrected denial kinds '+profile);profiles[profile]=d
            prior[profile]={n:retained_control(out,r,profile,n) for n in CONTROL}
        x,y=profiles['debug'],profiles['release'];req(x['targetRows']==y['targetRows'] and x['rawInventory']==y['rawInventory'] and x['markerSha256']==y['markerSha256'],'complete current debug/release exact native evidence')
        req(prior['debug']==prior['release'],'retained native control test names/marker bytes exact across both actual current profiles')
        strict={}
        for n,cmd in [('asset-default',['cargo','clippy','--locked','-p','tria-assets','--all-targets']),('asset-minimal',['cargo','clippy','--locked','-p','tria-assets','--all-targets','--no-default-features']),('asset-ktx2',['cargo','clippy','--locked','-p','tria-assets','--all-targets','--all-features']),('dds-facade',['cargo','clippy','--locked','-p','tria','--test','r79_dds_bc3'])]:
            e,b,err=capture(out,'strict-'+n,[*cmd,'--','-D','warnings'],r);req(e==0 and not re.search(rb'(?m)^error(?:\[|:)',err),'actual strict '+n);strict[n]={'exit':e,'stdout':meta(b),'stderr':meta(err)}
        req(not git(r,'status','--porcelain'),'clean source remains exact')
        summary=dict(classification='no_gap_observed',correctedTests=8,validDdsCases=10,invalidDenials=54,retainedOldRawFiles=76,currentRawFiles=94,officialRows=5,retainedTests=34,retainedMarkerRows=196,strictChecks=4)
        dump(out/'join.json',dict(allExact=True,oldReceiptExact=True,priorOfficialOriginalExact=True,profiles=profiles,retainedCurrent=prior,strict=strict,official=ref,**summary));dump(out/'summary.json',summary);rc=0
    except Exception as e:dump(out/'summary.json',dict(classification='inconclusive',type=type(e).__name__,error=str(e)))
    finally:dump(out/'manifest.json',dict(scope='R79 actual corrected DDS native proof complete or inconclusive',files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file() and not p.is_symlink()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
