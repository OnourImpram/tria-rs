#!/usr/bin/env python3
"""R62 actual full native retained raw, compatible merge and focused-owner binding."""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H('\n'.join(sorted(rows)).encode())
SUM=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
MARK=r'R62[_ /][^\r\n]+'
p=argparse.ArgumentParser()
p.add_argument('--root',type=P,required=True)
p.add_argument('--prior-map',type=P,required=True)
p.add_argument('--merge-map',type=P,required=True)
a=p.parse_args()
root=a.root
prior=json.loads(a.prior_map.read_bytes())
merge=json.loads(a.merge_map.read_bytes())
assert prior['original_sha256']=='9c28df28a441b3d8cc96d440d1ab34edc0ce957f2b9441b3084ae7a522270396'
assert merge['original_sha256']=='b758e164db991550999f2ddb63ddbfa773f03f0038cb277bb0e555a8f413a7da'
assert len(prior['members'])==598 and len(merge['members'])==16 and len(merge['official'])==2
def check(directory,name,expected):
    q=directory/name
    assert q.is_file() and not q.is_symlink(),name
    b=q.read_bytes()
    assert {'bytes':len(b),'sha256':H(b)}==expected,name
    return b
for name,expected in prior['members'].items():
    check(root,name,expected)
m=root/'r62-merge'
for name,expected in merge['members'].items():
    old=check(m,name,expected)
    desired=check(m,name.replace('legacy-','desired-'),expected)
    assert old==desired,name
for name,expected in merge['official'].items():
    old=check(m,name,expected)
    desired=check(m,name.replace('legacy-','desired-'),expected)
    assert old==desired,name
guard=json.loads((m/'guard.json').read_bytes())
assert guard['classification']=='additive_controls_pass' and guard['mode']=='corrected'
for mode in ('debug','release'):
    actual=guard['profiles'][mode]; old=merge['actual_guard']['profiles'][mode]
    assert actual['geometry-legacy']['marker_sha256']==old['geometry-legacy']['marker_sha256']
    assert actual['render-legacy']['states']==actual['render-desired']['states']==old['render-legacy']['states']
def need_exit(path):
    assert path.read_bytes()==b'0\n',path
def whole_path(mode):
    return root/('actual.log' if mode=='debug' else 'release-six.log')
def whole_exit(mode):
    return root/('actual.exit' if mode=='debug' else 'release-six.exit')
def full_target(mode,name):
    whole=whole_path(mode)
    need_exit(whole_exit(mode))
    block=root/'targets'/f'{mode}-{name}.log'
    data=block.read_bytes()
    assert whole.read_bytes().count(data)==1,(mode,name)
    return block,data
bindings={}
for mode in ('debug','release'):
    for lane in ('geometry','render'):
        for phase in ('legacy','desired'):
            t=f'{lane}-{phase}-{mode}';block,raw=full_target(mode,f'r62-merge-{lane}-{phase}')
            assert (m/f'{t}.log').read_bytes()==raw
            need_exit(m/f'{t}.exit')
            assert H(raw)==guard['profiles'][mode][f'{lane}-{phase}']['log_sha256']
            bindings[t]={'full_log_sha256':H(whole_path(mode).read_bytes()),'target_sha256':H(raw),'bytes':len(raw),'guarded':True}
def focus_bind(mode,name,focus,count,markers):
    _,raw=full_target(mode,name)
    need_exit(focus.with_suffix('.exit'))
    other=focus.read_bytes()
    for b in (raw,other):
        assert re.findall(SUM,b.decode())==[('ok',str(count),'0','0','0','0')],(mode,name,count)
    rows=re.findall(MARK,raw.decode());frows=re.findall(MARK,other.decode())
    assert len(rows)==len(frows)==markers and sorted(rows)==sorted(frows),(mode,name,len(rows),D(rows),D(frows))
    bindings[f'{name}-{mode}']={'full_log_sha256':H(whole_path(mode).read_bytes()),'target_sha256':H(raw),'focus_sha256':H(other),'markers':len(rows),'marker_sha256':D(rows)}
# Nearest mip actual independent focused guards prove whole images, same old raw and exact changed inventory.
for mode in ('debug','release'):
    e=root/'render-r62'/mode
    for label in ('legacy','desired','private-unit','prior-gradient','prior-r43','legacy-guard','desired-guard','parity'):
        need_exit(e/f'{label}.exit')
    assert (e/'terminal.txt').read_text().strip()==f'R62_RENDER_CORRECTED profile={mode} exits=8 raw_legacy=146 raw_desired=146'
    for phase,num in [('legacy',20),('desired',21)]:
        focus_bind(mode,f'r62-nearest-{phase}',e/f'{phase}.log',1,num)
# OBJ actual focused independent guards prove old structural receipts and exact corrected marker inventory.
e=root/'assets-r62'
for mode in ('debug','release'):
    for lane in ('geometry','facade'):
        need_exit(e/f'{lane}-{mode}.exit')
        need_exit(e/f'{lane}-{mode}-guard.exit')
        if mode=='debug' or lane=='geometry':
            focus_bind(mode,f'r62-obj-{lane}',e/f'{lane}-{mode}.log',5,10 if lane=='geometry' else 22)
need_exit(e/'preflight.exit');need_exit(e/'packaging.exit')
print(json.dumps({'retained_R61_exact_raw_and_official_files':598,'guarded_R62_old_full_raw_files':16,'R62_desired_full_raw_files_equal_old':16,'R62_official_receipts_exact':4,'R62_full_target_and_owner_focus_bindings':bindings,'prior_map_sha256':H(a.prior_map.read_bytes()),'merge_map_sha256':H(a.merge_map.read_bytes())},indent=2,sort_keys=True))
