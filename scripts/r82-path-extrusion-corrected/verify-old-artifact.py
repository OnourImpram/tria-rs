#!/usr/bin/env python3
"""Revalidate all extracted immutable old producer members and replay frozen raw guard."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{'bytes':len(b),'sha256':H(b)}
MANIFEST='5943ad67a55695f086d4ed27fd7240f2a595cff3eb3d04583f121ab7586dfc3a'
RECEIPT='0e83fd1d7089e750635f9c135a1dbce23eb4d6f80a75bf5caf2d9bb76148e5c1'
LINEAGE='06c7d7e21b75210ab5923517f1a2c65d13fc1c580554c93d90e54d5d0335c8ca'
OFFICIAL='6aadc3a4ad2ea378f88fc869e25ce19ffc351aad016d7de984bd4afc0ccf351a'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--old',type=Path,required=True);p.add_argument('--helper',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();assert not a.out.exists()
 old=a.old.resolve();helper=a.helper.resolve();files={x.name:x for x in old.iterdir()};assert len(files)==52 and all(x.is_file() and not x.is_symlink() for x in files.values())
 m=files['manifest.json'].read_bytes();assert R(m)=={'bytes':6585,'sha256':MANIFEST}
 assert json.loads(m)=={k:R(v.read_bytes()) for k,v in files.items() if k!='manifest.json'}
 r=files['receipt.json'].read_bytes();assert R(r)=={'bytes':584491,'sha256':RECEIPT}
 l=files['lineage.json'].read_bytes();assert R(l)=={'bytes':3012,'sha256':LINEAGE}
 row=json.loads(l);assert row['accepted']=='a837d11f73cedea0d6efe2c257f95d4c05bf04f6' and row['canonical']=='55e59fff3ba7f4875c1a10048be969ee763255d1' and row['canonical_tree']=='89282801b5747fc7c334eddbef9bb63418647cf2'
 assert row['actual_helper']=='e49d646b7797657bd397899ef5e35d881ba13869' and row['actual_helper_tree']=='5bf42bca3b11ef7e508896df9b97107de969c5ea'
 assert R(files['official-reference.actual.json'].read_bytes())=={'bytes':16417,'sha256':OFFICIAL}
 subprocess.run([sys.executable,'-B',str(helper/'verify-raw.py'),'--phase','old','--evidence',str(old),'--oracle',str(helper/'oracle.json'),'--official',str(old/'official-reference.actual.json'),'--out',str(a.out)],check=True)
 assert a.out.read_bytes()==r
 print(json.dumps({'classification':'exact_admitted_old_producer_member_and_receipt_replay','old_run':52152602874,'old_job':161266885092,'old_artifact':17993004134,'admitted_provider_outer':{'bytes':106535,'sha256':'7897fb86b58dee752e4cc152bdd0211bb7d2bc77c85b47dbf40c99ada20da6bd'},'all_extracted_members':52,'old_manifest':R(m),'old_receipt':R(r),'replayed_receipt_byte_exact':True},sort_keys=True))
if __name__=='__main__':main()
