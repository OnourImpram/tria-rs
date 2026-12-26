#!/usr/bin/env python3
"""Genuine same-host retained R69 GPU paired exact complete buffers; historical anchors separate."""
import argparse,hashlib,json,os,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent;P=runpy.run_path(str(H/'verify-r69-gpu-baked-lightmap.py'));need=P['need'];sha=P['sha'];byte_row=P['byte_row']
ANCHOR_SHA='a9c1e6ab087ebe3ec706f798c222245afbe71265cbcbd21a8f88a66d61cfff38'
SOURCE_SHA='34be4f0747d2589017ffafe282004573cfe72f769151f20dac3d2f45f75625a6'
GUARD_SHA='0c27f39644db5c3164001335eff16902cf0c0d04bc0312267a66c7fc140acb23'
def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+'\n').encode()
def git(source,*a):return subprocess.check_output(['git','-C',str(source),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def sources(source):
    p=(H/'source-pins.json').read_bytes();need(sha(p)==SOURCE_SHA and sha((H/'verify-r69-gpu-baked-lightmap.py').read_bytes())==GUARD_SHA,'exact accepted source and frozen guard pins');s=json.loads(p);need(set(s)=={'old','current'} and s['old']['files']==s['current']['files'],'same exact native lock and R69 fixture bytes')
    for r in s.values():
        c=r['commit'];need(git(source,'rev-parse',c,c+'^{tree}').decode().splitlines()==[c,r['tree']],'exact direct product Git commit/tree');v=git(source,'ls-tree','-r',c);need(dict(bytes=len(v),sha256=sha(v),rows=len(v.splitlines()))==r['gitInventory'],'complete direct Git source inventory')
        for n,b in r['files'].items():need(byte_row(git(source,'show',c+':'+n))==b,'exact fixture/lock '+n)
    need(git(source,'diff','--name-only',s['old']['commit'],s['current']['commit'],'--','crates/tria-wgpu/shaders')==b'','whole relevant shader directory unchanged')
    # V1 historical current artifact was actual native. V2 changes only a
    # cfg(test) dependency unit-call; direct V1/V2 delta proved before launch.
    alias=s['current']['priorV1TestOnlyAlias'];b=git(source,'show',s['current']['commit']+':'+alias['soleChangedPath']);marker=b'#[cfg(test)]\nmod tests {';need(b.count(marker)==1 and sha(b)==alias['currentFileSha256'],'exact V2 frame source');prefix=b.split(marker,1)[0];need(len(prefix)==alias['nonTestPrefixBytes'] and sha(prefix)==alias['unchangedNonTestPrefixSha256'],'unchanged V1/V2 non-test renderer prefix')
    return s

def anchors(raw):
    b=(H/'anchor-map.json').read_bytes();need(sha(b)==ANCHOR_SHA,'literal admitted historical and failed wrapper anchors');a=json.loads(b);need(a['priorOriginal']=='d4435c864fab8c4fb54d32ea160c6f6317302e4b8e626f39393ddaca09a6d38a' and a['currentOriginal']=='bca32c21ca244fd8f0c051f8089bbfca21973a9cb4768f12bbb1766b08d49962' and a['originalWrapperFailed'] is True and a['changed']==18 and a['rawCount']==273,'exact original anchor identities');m={n:byte_row(x) for n,x in sorted(raw.items())};old=a['priorMap'];new=a['currentMap'];changes=a['changes'];templates=a['templates'];need(set(m)==set(old)==set(new) and set(changes)=={n for n in old if old[n]!=new[n]} and len(changes)==18 and sum(len(templates[k]) for k in changes.values())==7260,'exact immutable difference inventory')
    for t in templates.values():need(len({x[0] for x in t})==len(t) and all(i//4%96==x and i//4//96==y and i%4==c and c!=3 and abs(v-w)==1 for i,x,y,c,v,w in t),'exact prior recorded coordinate and byte domain')
    anchor='prior' if m==old else 'current' if m==new else 'neither';bridge=False
    if anchor!='neither':
        before,after=(old,new) if anchor=='prior' else (new,old)
        need(m==before,'literal full matched anchor')
        for n,x in raw.items():
            v=bytearray(x)
            if n in changes:
                for i,_,__,___,o,c in templates[changes[n]]:
                    fv,tv=(o,c) if anchor=='prior' else (c,o);need(v[i]==fv,'literal anchor original byte value');v[i]=tv
            need(byte_row(v)==after[n],'exact full opposite historical digest reconstruction')
        bridge=True
    return dict(historicalAnchor=anchor,exactAnchorBridge=bridge,priorWholeMatches=sum(old[n]==m[n] for n in m),currentWholeMatches=sum(new[n]==m[n] for n in m),priorMismatchPaths=sorted(n for n in m if old[n]!=m[n]),currentMismatchPaths=sorted(n for n in m if new[n]!=m[n]),historicalChanged=18,historicalOneCodeOccurrences=7260,priorOriginal=a['priorOriginal'],currentOriginal=a['currentOriginal'],originalFailedWrapperRemainsFailed=True,qualification='Historical anchor linkage is separate from within-run causal parity; an unmatched anchor does not prove an external cause.')

def verify(root,source):
    s=sources(source);identity=(root/'source-identity.txt').read_text();need(identity==(root/'expected-source.txt').read_text(),'literal actual helper identity');v=dict(x.split('=',1) for x in identity.splitlines());need(set(v)=={'helper','helperTree','product','productTree'} and v['product']==s['current']['commit'] and v['productTree']==s['current']['tree'],'exact current product parent');need(git(source,'rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}').decode().splitlines()==[v['helper'],v['helperTree'],v['product'],v['productTree']],'exact direct helper ancestry')
    need((root/'source-pins.json').read_bytes()==(H/'source-pins.json').read_bytes() and (root/'anchor-map.sha256').read_text()==ANCHOR_SHA+'\n','actual immutable source and anchor pins')
    for arm,row in s.items():
        need((root/(arm+'-source.txt')).read_text()==row['commit']+'\n'+row['tree']+'\n','actual detached checkout source '+arm);b=(root/(arm+'-inventory.txt')).read_bytes();need(dict(bytes=len(b),sha256=sha(b),rows=len(b.splitlines()))==row['gitInventory'],'actual complete source inventory '+arm)
        need((root/(arm+'-status.txt')).read_bytes()==b'' and (root/(arm+'-status-after.txt')).read_bytes()==b'','actual clean checkout before/after '+arm)
    need((root/'rustc.txt').read_text().startswith('rustc 1.101.0 ') and (root/'cargo.txt').read_text().startswith('cargo 1.101.0 '),'actual pinned native toolchain');icd=(root/'icd-path.txt').read_text().strip();need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==sha((root/'icd.json').read_bytes())+'  '+icd+'\n','actual one LVP ICD');need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual software provider packages');need((root/'cpu.txt').stat().st_size>0,'actual same-run CPU inventory')
    _,gp=P['path_inventory']();arrays={};proofs={}
    for arm in ('old','current'):
        need((root/(arm+'.exit')).read_bytes()==b'0\n','actual selected process zero '+arm);raw=P['read_raw'](root/(arm+'-raw'),gp);proof=P['gpu_verify']((root/(arm+'.log')).read_text(),0,raw,'corrected');need(proof['oldRed']==0 and proof['rgba']==273,'all independent current R69 semantics '+arm);arrays[arm]=raw;proofs[arm]=proof
    need(proofs['old']['adapters']==proofs['current']['adapters'],'same actual adapter per mode in one runner');need(arrays['old']==arrays['current'],'ALL273 complete paired old/current RGBA exact, no tolerance');historical=anchors(arrays['old']);return dict(verified=True,withinPairExact=True,rawCountEach=273,totalRaw=546,source=s,helper=v,oldIndependent=proofs['old'],currentIndependent=proofs['current'],raw={n:byte_row(x) for n,x in sorted(arrays['old'].items())},historical=historical,qualification='Same native software Vulkan runner and exact retained R69 current oracle. Original earlier failed wrapper is separately retained; no general external-cause, speed or physical-device claim.')

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--source',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();need(not a.out.exists(),'fresh paired receipt');r=verify(a.root,a.source);a.out.write_bytes(dump(r));print('R70_R69_PAIRED_PASS 273 273 historical='+r['historical']['historicalAnchor'])
if __name__=='__main__':main()
