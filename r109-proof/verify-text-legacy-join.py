#!/usr/bin/env python3
"""Join current healthy text controls to immutable real OLD source marker receipts only."""
from pathlib import Path
import json,hashlib,sys
P,O=map(Path,sys.argv[1:]);H=lambda b:hashlib.sha256(b).hexdigest();result={}
for prior,file,prefix,pin,logsha in [('text','r109-text-geometry.test.mjs','R109_WEB_TEXT','39a85581a91c6e5684b339d8739c2dce548458b533b8f84401e669367b4e9f08','0a08dc42e430d9c6d4d03dd16a58e798f9cf938e4bed9bf7891d7580868e84ed'),('text-safety','r109-text-safety-supplement.test.mjs','R109_TEXT_SAFETY','30b8a458f8b6211f5a3ffe21dc731bc3ba0a3607cdc46091a85f485f96cb6dba','b5738ac9bf26bc57ea16a76ea3660ded65432db6c7f95536584e6476750c904a')]:
 old=(P/(prior+'-old-healthy.json')).read_bytes();assert H(old)==pin;rows=json.loads(old);assert len(rows)==4
 for mode in ('source','installed'):
  assert (O/file/(mode+'.exit')).read_bytes()==b'0\n' and not (O/file/(mode+'.stderr')).read_bytes();raw=(O/file/(mode+'.stdout')).read_bytes();actual=[json.loads(line.removeprefix('# '+prefix+' ')) for line in raw.decode().splitlines() if line.startswith('# '+prefix+' ')];healthy=[r for r in actual if r['case'].startswith('healthy-')];assert healthy==rows,(prior,mode);result[prior+'-'+mode]={'actualCurrentLogSHA256':H(raw),'priorActualOldLogSHA256':logsha,'healthyRowsLiteralValuesExact':len(healthy),'oldMarkerFileSHA256':pin}
assert sum(v['healthyRowsLiteralValuesExact'] for v in result.values())==16
print(json.dumps({'status':'PASS','priorActualOldArtifact':18393353823,'priorActualOldArtifactSHA256':'ddea54ab8991d0e1f5a39a57975f5d8937c2ee5ad7f9c00c9e2553f5ade6f3de','sourceInstalledHealthyRowsJoinedToOld':16,'scopes':result},sort_keys=True))
