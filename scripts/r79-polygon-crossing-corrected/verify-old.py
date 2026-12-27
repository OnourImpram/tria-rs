#!/usr/bin/env python3
"""Validate and replay the exact already admitted V2 old runtime artifact, not V1 failure."""
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--old',type=Path,required=True);p.add_argument('--helper',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();old=a.old.resolve();helper=a.helper.resolve();out=a.out.resolve();manifest=(old/'SHA256SUMS').read_bytes();assert H(manifest)=='ac85dfb11c17b47dfbda412ef75ffbf499b88069e7ee8ad5b22c1a5e462c88a5';digests={}
 for l in manifest.decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  \./(.+)',l);assert m,l;sha,n=m.groups();assert n not in digests and '..' not in n.split('/') and not n.startswith('/') and (old/n).is_file() and not (old/n).is_symlink() and H((old/n).read_bytes())==sha;digests[n]=sha
 assert len(digests)==37 and {x.relative_to(old).as_posix() for x in old.rglob('*') if x.is_file()}==set(digests)|{'SHA256SUMS'} and all(not x.is_symlink() for x in old.rglob('*'))
 assert (old/'source-before.json').read_bytes()==(old/'source-after.json').read_bytes() and digests['source-before.json']=='f863d8c756078f91cf22e824dcd4795f3e81caef119f5d20252ab8ac7846fef1'
 assert digests['joined.json']=='f642234ddc30c2980457a6de7e9f067bad79ff011ba5b0f079bbc06a104b4274' and (old/'wrapper.exit').read_bytes()==(old/'guard.exit').read_bytes()==b'0\n'
 assert (old/'oracle.actual.json').read_bytes()==(helper/'oracle.expected.json').read_bytes() and (old/'official.actual.json').read_bytes()==(helper/'official.expected.json').read_bytes()
 source=json.loads((old/'source-before.json').read_bytes());assert source['head']==['717f720e85c1464a51f995a26f35aeed5f4cc044','e7bfbec28feeaadde069407e8efddf79de6fa821','6bbf90e7daf049aaf6722d65b7e3dce1604c5016'] and source['test']==['6bbf90e7daf049aaf6722d65b7e3dce1604c5016','358bb8515c16cc569a09e4571076655c2748f73f','8fd6b8092151333c07eede2b0e9185e54edaaa2d'] and source['nativeCount']==592
 replay=out/'old-joined.replay.json';subprocess.run([sys.executable,'-B',str(helper/'verify-r79-polygon.py'),'--oracle',str(helper/'oracle.expected.json'),'--root',str(old),'--mode','old','--out',str(replay)],check=True);assert replay.read_bytes()==(old/'joined.json').read_bytes()
 j=json.loads(replay.read_bytes());assert j['classification']=='actual_old_polygon_crossing_admission' and j['exactCrossProfileRaw'] is True
 for p0 in ('debug','release'):
  p1=j['profiles'][p0];assert (p1['prior']['passed'],p1['desired']['failed'],p1['polygon']['passed'],p1['extrude']['passed'])==(3,7,5,5) and p1['prior']['markerSHA256']=='36ea8b163200ac591cad1c18bbf28fdcd3a3dc1cb056ea940f35854a90aabe4e' and p1['desired']['markerSHA256']=='ed2cc904a2075b4b7e7841ee05becbb237eb5b04fe23cf71e67238f8670030a3'
 receipt={'classification':'exact admitted V2 original extracted proof replay','providerRun':52085761702,'providerJob':161052718459,'providerArtifact':17966442921,'providerOuterBytes':51546,'providerOuterSHA256':'6ac6b67c31ec7a032c2f51cdacbc490ad27d153c8742c9a3370a6a8f8e7efe44','actualDecodedLogBytes':86349,'actualDecodedLogSHA256':'854954d6b52547d4bd621d0811c280937bf3cbb89a21001d0a00325da848a707','manifestSHA256':H(manifest),'verifiedExtractedFiles':38,'oldJoinedSHA256':H(replay.read_bytes()),'independentActualReceiptSHA256':'11e1468001e02ad83314a8d79b8cd4b2b5ee4559a02008b34c6afc4aa3bc30d7','historicalV1FailureReceiptSHA256':'d5f4433dbfcb3bd77b32eb23e6af981a1f7ad917a5c4b8184fd520bd5bc83088','historicalV1StillFailed':True}
 (out/'old-artifact.replay.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(receipt['classification'])
if __name__=='__main__':main()
