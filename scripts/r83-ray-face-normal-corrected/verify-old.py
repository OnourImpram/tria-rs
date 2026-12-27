#!/usr/bin/env python3
"""Replay exact already-admitted old ZIP member bytes only; no native/official rerun."""
import argparse,hashlib,json,subprocess
from pathlib import Path
if not __debug__:raise RuntimeError('strict assertions required')
HERE=Path(__file__).resolve().parent
def R(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();r=a.root.resolve();origin=json.loads((HERE/'old-origin.json').read_bytes())
 assert origin['provider']=={'run':52172146735,'job':161329622611,'artifact':17999399971,'conclusion':'success','archive':{'bytes':92709,'sha256':'dc972ccd37b08555ac1bcf8c18a16db0cf55fed0be185bb64dc37b81e7fbf846'},'log':{'bytes':669667,'sha256':'e75e263bfe670a462739b6903eba5657c2da7755ea436fbe435ec650c240ce15'}}
 rows=sorted(r.iterdir());assert len(rows)==85 and all(x.is_file() and not x.is_symlink() for x in rows)
 assert {x.name:R(x.read_bytes()) for x in rows}==origin['all_members']
 assert (r/'runner.exit').read_bytes()==b'0\n'
 assert json.loads((r/'lineage.json').read_bytes())==origin['source']
 replay=subprocess.check_output(['python3','-I',str(HERE/'verify-raw.py'),'--phase','old','--root',str(r)])
 assert replay==(r/'joined.log').read_bytes()==(r/'verified.json').read_bytes() and R(replay)==origin['frozen_raw_replay']
 assert (r/'oracle.json').read_bytes()==(HERE/'oracle.json').read_bytes()
 print(json.dumps({'classification':'exact_independently_admitted_old_artifact_member_replay','provider':origin['provider'],'replayed':R(replay),'member_count':85,'old_original_crcs_verified_by_prior_independent_audit':True,'old_engine_not_rerun':True},sort_keys=True,indent=2))
if __name__=='__main__':main()
