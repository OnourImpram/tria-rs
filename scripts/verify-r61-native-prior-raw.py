#!/usr/bin/env python3
"""Independent retained full raw and affine morph baseline byte bindings."""
import argparse
import hashlib
import json
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('--root',type=Path,required=True)
p.add_argument('--r60-map',type=Path,required=True)
p.add_argument('--morph-map',type=Path,required=True)
a=p.parse_args()
H=lambda b:hashlib.sha256(b).hexdigest()
r60=json.loads(a.r60_map.read_bytes())
morph=json.loads(a.morph_map.read_bytes())
assert r60['original_sha256']=='1c34e8f209f80f085c9357c94f3bec850266327d4356d3ee1dba756a56753923'
assert morph['original_sha256']=='da07400ad7cf83bd1d388b86ea59ca4a360661023d98c7843039cd537a6b1482'
def check_file(root,name,expected):
    file=root/name
    assert file.is_file() and not file.is_symlink(),name
    raw=file.read_bytes()
    assert {'bytes':len(raw),'sha256':H(raw)}==expected,name
    return raw
assert len(r60['members'])==174
for name,expected in r60['members'].items():
    check_file(a.root,name,expected)
assert len(morph['members'])==16 and len(morph['official'])==2
mr=a.root/'r61-morph-bake'
for name,expected in morph['members'].items():
    old=check_file(mr,name,expected)
    desired=check_file(mr,name.replace('legacy-','desired-'),expected)
    assert old==desired,name
for name,expected in morph['official'].items():
    check_file(mr,name,expected)
    check_file(mr,name.replace('legacy-','desired-'),expected)
guard=json.loads((mr/'guard.json').read_bytes())
assert guard['classification']=='additive_controls_pass'
bindings={}
for mode,whole in [('debug','actual'),('release','release-six')]:
    source=(a.root/f'{whole}.log').read_bytes()
    assert (a.root/f'{whole}.exit').read_bytes()==b'0\n'
    for lane in ['geometry','render']:
        for phase in ['legacy','desired']:
            target=f'{lane}-{phase}-{mode}'
            block=(mr/f'{target}.log').read_bytes()
            extracted=(a.root/f'targets/{mode}-r61-morph-{lane}-{phase}.log').read_bytes()
            assert extracted==block and source.count(block)==1,target
            assert (mr/f'{target}.exit').read_bytes()==b'0\n'
            assert H(block)==guard['profiles'][mode][f'{lane}-{phase}']['log_sha256']
            bindings[target]={'source_log':f'{whole}.log','source_sha256':H(source),'target_block_sha256':H(block),'target_bytes':len(block),'whole_command_exit':0}
hd=a.root/'r61-hdr-debug-raw'
hr=a.root/'r61-hdr-release-raw'
names={p.name for p in hd.iterdir()}
assert len(names)==194 and names=={p.name for p in hr.iterdir()}
for n in names:
    assert (hd/n).is_file() and (hr/n).is_file() and not (hd/n).is_symlink() and not (hr/n).is_symlink()
    assert (hd/n).read_bytes()==(hr/n).read_bytes(),n
print(json.dumps({'retained_R60_exact_raw_files':174,'actual_R61_old_morph_exact_raw_files':16,'actual_R61_desired_equals_old_files':16,'actual_R61_official_old_and_desired_exact_receipts':4,'actual_R61_HDR_debug_release_exact_files':194,'morph_target_full_log_bindings':bindings,'r60_map_sha256':H(a.r60_map.read_bytes()),'morph_map_sha256':H(a.morph_map.read_bytes())},indent=2,sort_keys=True))
