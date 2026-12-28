#!/usr/bin/env python3
"""Mandatory post-upload independent exact source/raw join, no native runtime."""
import argparse,importlib.util
from pathlib import Path
ROOT=Path.cwd().resolve();OWN=ROOT/'scripts/r88-dds-bc1-corrected'
spec=importlib.util.spec_from_file_location('r88_corrected_runner',OWN/'run-corrected.py');r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
need,L,M=r.need,r.L,r.M
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('native','official-source'));p.add_argument('--out',required=True,type=Path);p.add_argument('--artifact',required=True);p.add_argument('--official-tar',type=Path);a=p.parse_args()
    need(a.artifact.isascii()and a.artifact.isdecimal()and int(a.artifact)>0,'actual positive upload artifact ID');out=a.out.resolve();need(out.is_relative_to(ROOT/'dist')and out.is_dir(),'isolated actual raw output')
    entries=list(out.rglob('*'));need(all(not q.is_symlink()for q in entries),'regular evidence only')
    paths={q.relative_to(out).as_posix():M(q.read_bytes())for q in entries if q.is_file()}
    mf=L((out/'manifest.json').read_bytes());need(paths=={**mf,'manifest.json':M((out/'manifest.json').read_bytes())},'exact complete raw manifest')
    src,prev,old=r.verify_source();act=L((out/'summary.json').read_bytes());need(act['source']==src==L((out/'source.json').read_bytes()),'literal actual same helper/source binding')
    gs=r.guards()
    if a.mode=='native':
        need(act['status']=='corrected'and all(act[k]is True for k in ('allCorrectedFourPassExact','allOldRawRetained','allPriorR87RawExact','allPreviouslyAdmittedR86RawExact','allPriorR72R79RawExact','bothProfilesExact','optionalCorpusNotRun')),'all mandatory actual native gates')
        expected={'source.json','summary.json','manifest.json'}
        for label,cmd in [('rust',['rustc','+1.101.0','-Vv']),('cargo',['cargo','+1.101.0','-Vv'])]:
            expected|={label+s for s in ('.argv.json','.stdout','.stderr','.exit')}
            body=(out/(label+'.stdout')).read_bytes();need(L((out/(label+'.argv.json')).read_bytes())==cmd and M(body)==act['versions'][label]and b'1.101.0'in body and (out/(label+'.exit')).read_bytes()==b'0\n'and not(out/(label+'.stderr')).read_bytes(),'exact actual toolchain')
        rec={}
        for profile in ('debug','release'):
            d=out/profile;rec[profile]=r.replay_profile(d,profile,prev['profiles'][profile],old['profiles'][profile],gs,False);need(rec[profile][2]==act['profiles'][profile],'exact actual scoped summary')
            expected|={q.relative_to(out).as_posix()for q in d.rglob('*')if q.is_file()}
        r.cross_profile(rec)
        need(len(paths)==181 and set(paths)==expected,'complete exact 181 native raw evidence inventory')
        print('R88 DDS BC1 mandatory corrected actual native original joined',a.artifact,len(mf),'manifested members')
    else:
        need(a.official_tar is not None,'one existing shared pinned tar')
        exp=gs[0].official_source(a.official_tar.read_bytes());need(act['status']=='official_source_only'and act['nativeCodecOrPixelParityClaim']is False and act['oldActualReferenceExact'] is True and exp==old['oldOfficialReference']==act['reference']==L((out/'official-source.json').read_bytes()),'exact official source-only compressed RGB format/block-grid, not decoded parity')
        need(set(paths)=={'source.json','summary.json','official-source.json','manifest.json'},'complete four-member official source-only proof')
        print('R88 DDS BC1 mandatory official original joined',a.artifact,len(mf),'manifested members')
if __name__=='__main__':main()
