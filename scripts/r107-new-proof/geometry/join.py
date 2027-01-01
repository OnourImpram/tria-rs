"""Join original admitted OLD and current native NEW without rerunning Three."""
import hashlib,json,sys
from pathlib import Path
old,new,ref=map(Path,sys.argv[1:])
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert h(old)=='110f2a9aa17e83b6659bf5df1489da950b161dcdc162d077adfad595495dea59'
assert h(ref)=='a27cacbfb3cfa27bd9c0f6ec30c1d2d68ca051fe32b54681f9fdeafaff2204d7'
a,b=(json.loads(p.read_text()) for p in (old,new))
assert a['mode']=='old' and b['mode']=='new'
assert a['referenceSha256']==b['referenceSha256']==h(ref)
for k,n in [('targetVectorRows',14),('targetAngleRows',2),('healthyRows',10),('invalidRows',9)]:
    assert a[k]==b[k]==n
assert set(a['records'])==set(b['records']) and len(a['records'])==33
assert set(a['angles'])==set(b['angles']) and len(a['angles'])==2
healthy=invalid=targets=angles=0
for k,o in a['records'].items():
    n=b['records'][k]
    if k.startswith('healthy_'):
        assert o==n,k
        healthy+=1
    elif k.startswith('invalid_'):
        assert o==n,k
        invalid+=1
    else:
        assert o[:2]==n[:2] and o[3:]!=n[3:] and n[3]=='OK' and n[4]==n[5],k
        targets+=1
for k,o in a['angles'].items():
    n=b['angles'][k]
    assert o[0]==n[0] and o!=n and n[1:]==['OK',0],k
    angles+=1
assert (healthy,invalid,targets,angles)==(10,9,14,2)
print(json.dumps({'status':'STRICT_GO','healthyBitwise':healthy,'invalidBitwise':invalid,'correctedVectorRows':targets,'correctedAngleRows':angles,'oldStrictSha256':h(old),'newStrictSha256':h(new),'priorOfficialSha256':h(ref),'officialReferenceReruns':0},sort_keys=True))
