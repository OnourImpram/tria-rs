#!/usr/bin/env python3
"""Carry unchanged V1 BMP source pins, not a V2 BMP runtime acceptance."""
from pathlib import Path
import hashlib,json,subprocess,sys
L=Path(sys.argv[1]).resolve();H=lambda b:hashlib.sha256(b).hexdigest();pins={
'crates/tria-assets/src/image_decoders.rs':'09f9d3ce07ccd0002e8822a8461e71a371bd821d552abcda466e56032083e020',
'crates/tria-assets/src/model.rs':'d0b4a99dd2c1d51c9342260cb348f18a26e2ec15d63d19d0cf863ef840c66905',
'crates/tria/tests/r109-bmp32-bgrx.tsv':'e033bceda63f7a7411d476398c90603b1f4214c529a9fd17629e3c9b624652ef',
'packages/tria-web/test/r109-bmp32-bgrx.test.mjs':'a2840e8423cacbeb6bda60b11f200d69586865f94a8ade83254f738a009aa0da',
'scripts/verify-r109-bmp32-bgrx.py':'9310ceeb12934d19d716d14d19b167c5e4945b9bbcfc4a9b86df4e321160a28e',
'scripts/r109-bmp32-bgrx-reference.mjs':'25d9bac21c156b05377f763a739f2a3741e8cbec4c9c9303501f4012ad09ba8d',
'crates/tria/tests/r87_bmp24.rs':'091ffefd6f688f318d56224f26119048ded09ad0c19ec54466ee9c31caad389d'}
for n,h in pins.items():
 b=(L/n).read_bytes();assert H(b)==h and b==subprocess.check_output(['git','-C',str(L),'show','HEAD:'+n]),n
print(json.dumps({'status':'V1_BMP_SOURCE_INVARIANTS_RETAINED','sourcePins':pins,'priorActualV1Artifact':18398485052,'priorActualV1CanonicalSHA256':'fd82fddbb2cf360824642aa28bd5fb0cea757990ab718eeea0094c86faf4510e','priorIndependentCanonicalReceiptSHA256':'391bf66c74f58032882ae08890bb065d4808f37ae09e6fda37f84e5026ece95e','V2BMPRuntimeClaim':False,'ordinaryFinalBMPRerunRequired':True},sort_keys=True))
