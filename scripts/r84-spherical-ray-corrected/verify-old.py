#!/usr/bin/env python3
"""Exact original old artifact member replay, no old runtime."""
import argparse,hashlib,json,subprocess
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
H=Path(__file__).resolve().parent
P=json.loads((H/"old-origin.json").read_bytes())
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def main():
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);a=p.parse_args()
 assert P["classification"]=="independently_admitted_actual_old_immutable"
 assert P["run"]==52246424708 and P["physics_artifact"]==18030717114
 assert P["physics_original"]=={"bytes":177519,"sha256":"0588750b1d2124bd28f728d62999c28c279f33747861367c14ebb4a4174dd143"}
 assert P["old_receipt"]=={"bytes":53068,"sha256":"d9c8beb19b834f5fba4e2108aad7b005f6ac9fe72cd75049230cdb55698c5231"}
 assert rec((H/"old-source-pins.json").read_bytes())==P["source_pins"]
 rows=sorted(a.root.iterdir());assert len(rows)==181 and all(x.is_file() and not x.is_symlink() for x in rows)
 actual={x.name:rec(x.read_bytes()) for x in rows}
 assert actual==P["archive_manifest"]["member_pins"]
 assert P["archive_manifest"]["crc_all_pass"] and P["archive_manifest"]["manifest_entries"]==179
 q=json.loads((a.root/"manifest.json").read_bytes())
 assert q=={k:v for k,v in actual.items() if k not in ("manifest.json","MANIFEST.sha256")}
 assert (a.root/"MANIFEST.sha256").read_bytes()=="".join(f"{actual[k]['sha256']}  {k}\n" for k in sorted(actual) if k!="MANIFEST.sha256").encode()
 source=json.loads((a.root/"lineage.json").read_bytes())
 assert source["actual_helper"]==P["actual_source"]["actual_helper"] and source["canonical"]==P["actual_source"]["canonical"]
 original=json.loads((H/"old-source-pins.json").read_bytes())
 assert all(source[k]==v for k,v in original.items())
 assert (a.root/"oracle.json").read_bytes()==(H/"oracle.json").read_bytes()
 r=subprocess.check_output(["python3","-I",str(H/"verify-raw.py"),"--phase","old","--root",str(a.root)])
 assert r==(a.root/"verified.json").read_bytes()==(a.root/"verified.log").read_bytes()
 assert rec(r)==P["actual_receipt_replay"] and json.loads(r)["per_profile"]==P["per_profile"]
 assert rec((a.root/"official.json").read_bytes())==P["official_reference"]
 print(json.dumps({"status":"exact_old_immutable_raw_replay","run":P["run"],"artifact":P["physics_artifact"],"original_outer":P["physics_original"],"original_crc_prior_independent":True,"actual_extracted_members":len(rows),"all_original_member_pins_exact":True,"frozen_old_receipt":rec(r),"old_runtime_reexecuted":False,"original_outer_zip_read_here":False},sort_keys=True,indent=2))
if __name__=="__main__":main()
