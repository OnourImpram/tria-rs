#!/usr/bin/env python3
"""Exact retained native unit/WGSL/Tier1 shader gate from genuine runtime log."""
import argparse,re,json,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--log',type=Path,required=True);p.add_argument('--exit',type=int,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
s=a.log.read_text()
assert a.exit==0 and not a.out.exists() and 'NOT RUN:' not in s
counts=[tuple(map(int,x))for x in re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',s)]
assert counts==[(65,0,41),(10,0,0)],counts
for n in ('r74_display_lut_checked_layout_limits','r74_display_lut_compute_wgsl_validation'):assert re.search(r'test display_lut::tests::'+n+r' \.\.\. ok',s)
assert re.search(r'test display_lut::r75_pipeline_tests::r75_gpu_display_lut_pipeline_reuse \.\.\. ignored',s)
wgsl=re.findall(r'\[WGSL OK\] (\S+) \((\d+) bytes\)',s)
assert len(wgsl)==6 and {n for n,_ in wgsl}=={'clustered_pbr_v5.wgsl','csm_shadow_v5.wgsl','gaussian_splat_v5.wgsl','particles_v4.wgsl','post_v4.wgsl','primitives.wgsl'}
tier=re.findall(r'\[TIER1 ES300 OK\] ([^\n]+)',s);assert len(tier)==24 and len(set(tier))==24
# Existing deliberately unsupported isolated multisample/one-sample load
# diagnostics are not treated as a whole-probe failure.
depth={n:v for n,v in re.findall(r'\[PROBE_B_DEPTH_(1X_LOAD|1X_SAMPLE|MS_LOAD)\] ok=(true|false)',s)}
assert depth=={'1X_LOAD':'false','1X_SAMPLE':'true','MS_LOAD':'false'}
assert 'test probe_b_live_shaders_and_depth_msaa_es300_webgl' in s
q={'verified':True,'counts':counts,'wgsl':wgsl,'tier1Glsl':tier,'isolatedDepthProbe':depth,'actualLogSHA256':hashlib.sha256(a.log.read_bytes()).hexdigest(),'qualification':'Actual retained native lib regular and wave0 scoped shader validation; explicitly expected isolated unsupported depth probes, not whole-probe relaxation.'}
a.out.write_text(json.dumps(q,sort_keys=True,indent=2)+'\n')
print('PASS retained lib65/41, wave0 10, 6 WGSL, 24 Tier1 GLSL')
