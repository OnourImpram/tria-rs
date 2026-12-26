"""Independent small KTX2 wire oracle, no codec, no runtime claims."""
import hashlib, json, struct
from pathlib import Path
P=bytes((255,0,0,255, 0,128,255,64, 13,51,77,127, 0,255,0,0, 201,7,100,255, 80,102,44,200))
rows=(P[0:12],P[12:24])
def rowflip(row):
    return b''.join(row[i:i+4] for i in (8,4,0))
def kv(key,val):
    raw=key.encode()+b'\0'+val
    return struct.pack('<I',len(raw))+raw+bytes((-len(raw))%4)
def metadata(val):
    return kv('KTXorientation',val)
def wire(data,kvd):
    dfd=struct.pack('<IIHH4B4B8B',92,0,2,88,1,1,1,0,0,0,0,0,4,0,0,0,0,0,0,0)
    for i,channel in enumerate((0,1,2,15)):
        dfd+=struct.pack('<HBB4BII',8*i,7,channel,0,0,0,0,0,255)
    assert len(dfd)==92
    level=196+len(kvd)
    hdr=b'\xabKTX 20\xbb\r\n\x1a\n'+struct.pack('<13I2Q',37,1,3,2,0,0,1,1,0,104,92,196 if kvd else 0,len(kvd),0,0)
    assert len(hdr)==80
    out=hdr+struct.pack('<3Q',level,24,24)+dfd+kvd+data
    assert level%4==0 and out[level:]==data
    return out
cases={
 'omitted':(P,b''),
 'rd':(P,metadata(b'rd\0')),
 'rd_with_unknown':(P,metadata(b'rd\0')+kv('probe',b'metadata ignored\0')),
 'ru':(rows[1]+rows[0],metadata(b'ru\0')),
 'ld':(rowflip(rows[0])+rowflip(rows[1]),metadata(b'ld\0')),
 'lu':(rowflip(rows[1])+rowflip(rows[0]),metadata(b'lu\0')),
 'invalid_symbol':(P,metadata(b'rx\0')),
 'too_short_2d':(P,metadata(b'r\0')),
 'too_long_2d':(P,metadata(b'rdi\0')),
 'unterminated':(P,metadata(b'rd')),
 'duplicate':(P,metadata(b'rd\0')+metadata(b'ru\0')),
}
out={}
for k,(raw,kvd) in cases.items():
    data=wire(raw,kvd)
    out[k]={'wire_bytes':len(data),'wire_sha256':hashlib.sha256(data).hexdigest(),'decoded_physical_hex':raw.hex(),'logical_top_left_hex':P.hex(),'kvd_hex':kvd.hex()}
assert len({out[k]['decoded_physical_hex'] for k in ('rd','ru','ld','lu')})==4
print(json.dumps({'classification':'pure_test_fixture_wire_calculation_only','ktx2_2d_rgba8':out},sort_keys=True,indent=2))
