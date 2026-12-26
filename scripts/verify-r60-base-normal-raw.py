#!/usr/bin/env python3
"""Independent exact corrected normals raw output guard, pinned to actual R60 V2 manual CPU reference."""
import hashlib,json,math,pathlib,re,struct,sys
log,exit_file,raw_dir=map(pathlib.Path,sys.argv[1:])
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H('\n'.join(sorted(rows)).encode())
assert exit_file.read_text().strip()=='0'
s=log.read_text()
assert re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok','1','0','0','0','0')]
markers=re.findall(r'R60_[^\r\n]+',s)
assert len(markers)==2 and D(markers)=='079b182c537254153e02b48da3c4f65fc5086a238a11b4c48100bdd1e9233913'
assert sorted(p.name for p in raw_dir.iterdir())==['r60-smooth-normal.depth-f32le','r60-smooth-normal.rgba']
rgba=(raw_dir/'r60-smooth-normal.rgba').read_bytes();depth=(raw_dir/'r60-smooth-normal.depth-f32le').read_bytes()
assert len(rgba)==len(depth)==129*97*4
assert H(rgba)=='1e7758a663724399ebb5a036bf9177377f9acfee0141c1979f23ea42209fd955'
assert H(depth)=='d3a02dc9ca0c0be5d5845924d6c3a4dde4cc1c0e7edb9b2a4aeb5696344c349d'
assert rgba[3::4]==bytes([255])*(129*97)
d=struct.unpack('<'+'f'*(129*97),depth)
assert all(math.isfinite(v) and 0<=v<=1 for v in d)
assert sum(v<1 for v in d)==395
assert all(rgba[i*4:i*4+4]==bytes([0,0,0,255]) for i,v in enumerate(d) if v==1)
print(json.dumps({'actual_exit':0,'actual_log_sha256':H(log.read_bytes()),'passed':1,'markers':len(markers),'marker_sha_no_lf':D(markers),'actual_rgba_sha256':H(rgba),'actual_depth_sha256':H(depth),'actual_raw_bytes_each':len(rgba),'covered':395,'authored_changed':395,'same_as_actual_v2_manual_reference':True,'scope':'CPU normal shading and whole same-node pick test; native new checked base mesh operation only'},indent=2,sort_keys=True))
