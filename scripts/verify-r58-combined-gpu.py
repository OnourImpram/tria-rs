#!/usr/bin/env python3
"""Combined native GPU receipts. No rendering, no timing, no historical cross-driver byte gate."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fields(line):
    return dict(re.findall(r'(\w+)=((?:\[[^]]*\])|(?:[^\s]+))', line))


def pix(data, x, y):
    i = (y * 129 + x) * 4
    return list(data[i:i+4])


def rgba(d, k):
    return json.loads(d[k])


def fnv(data):
    h = 0xcbf29ce484222325
    for v in data:
        h = ((h ^ v) * 0x100000001b3) & 0xffffffffffffffff
    return f'{h:016x}'


class Lane:
    def __init__(self, root, name, tests, raw_count=0):
        self.root, self.name = root, name
        self.log = (root/f'{name}.log').read_text()
        need((root/f'{name}.exit').read_text().strip() == '0', name+' actual exit')
        need(len(re.findall(r'(?m)^test result: ok\. '+str(tests)+r' passed; 0 failed;',self.log))==1,name+' selected count')
        self.lines = [re.sub(r'^test [^ ]+ \.\.\. ', '', t) for t in self.log.splitlines()]
        self.raw = root/f'{name}-raw'; self.names=set();self.count=raw_count
        if raw_count:
            fs=list(self.raw.iterdir())
            need(len(fs)==raw_count and all(p.is_file() and not p.is_symlink() for p in fs), name+' raw inventory count')

    def rows(self, marker, count):
        lines=[line for line in self.lines if line.startswith(marker+' ')]
        need(len(lines)==count, self.name+' marker '+marker)
        return [fields(line) for line in lines]

    def named(self, marker, expected):
        data=self.rows(marker,len(expected)); result={d['name']:d for d in data}
        need(len(result)==len(expected) and set(result)==set(expected), self.name+' exact case names '+marker)
        return result

    def adapters(self, marker, expected):
        rows=[line for line in self.lines if line.startswith(marker+' ')]
        need(len(rows)==len(expected), self.name+' adapter count')
        actual=[]
        for line in rows:
            need('device_type: Cpu' in line and 'backend: Vulkan' in line and re.search(r'name: "[^"]*llvmpipe[^"]*"',line,re.I),self.name+' actual native software Vulkan')
            m=re.search(r'(?:tier=)?(WebGpuFull|WebGl2Downlevel) samples=(\d+)',line)
            need(m is not None,self.name+' adapter tier/sample')
            actual.append((m[1],int(m[2])))
        need(sorted(actual)==sorted(expected), self.name+' adapter tiers/sample inventory')

    def read(self, name, h=97, digest=None):
        p=name+'.rgba';need(p not in self.names, self.name+' duplicate raw use '+p);self.names.add(p)
        data=(self.raw/p).read_bytes();need(len(data)==129*h*4,self.name+' extent '+p)
        if digest is not None:need(fnv(data)==digest,self.name+' raw FNV '+p)
        return data

    def finish(self):
        if self.count:
            need(self.names=={p.name for p in self.raw.iterdir()},self.name+' exact raw names')
        return {'testsVerified':True,'rawFiles':self.count,'logSha256':sha(self.log.encode()),'raw':{n:{'bytes':(self.raw/n).stat().st_size,'sha256':sha((self.raw/n).read_bytes())} for n in sorted(self.names)}}


FULL1=('WebGpuFull',1);FULL4=('WebGpuFull',4);LOW=('WebGl2Downlevel',1)
BLACK=[0,0,0,255]
R55_CASES='ortho_bend ortho_reverse ortho_swap ortho_ior_one ortho_thin ortho_exit_blocked ortho_offscreen ortho_center_blocked perspective_bend perspective_reverse perspective_ior_one perspective_thin'.split()
R55_FALLBACKS='no_target nan_length negative_length infinite_length combined_only jitter default_reinhard selected_outline fxaa authored_blend explicit_mask_zero rough metal double_sided legacy_ior two_glass mixed_blend unsorted transparent_clear Samples Tier'.split()
R56_SKY='plus-x plus-z minus-x minus-z zenith ground diagonal half-intensity seam-negative seam-positive top bottom translated raw-resolution hdr-before-scale independent-ibl'.split()
R57_POLES='north-rolled-negative-x south-rolled-negative-x north-rolled-positive-x south-rolled-positive-x north-ordinary south-ordinary equator-nonpole'.split()
R57_TONES=[f'{m}-{e}' for m in ('linear','reinhard','aces','cineon','neutral') for e in ('half','unit','double')]+['agx-unit']+[f'{m}-{e}' for m in ('reinhard','aces') for e in ('opaque','mask','blend')]
R57_GUARDS='reinhard-near-below reinhard-near-above before-exposure-overflow after-exposure-overflow second-half-bound'.split()
R58_GUARDS=R57_GUARDS+'invalid-intensity malformed jitter combined ortho bloom'.split()
R56_GUARD_REASONS=dict(zip('bad-intensity bad-shape huge-shape nonfinite-source scaled-overflow procedural jitter orthographic combined post clear-alpha'.split(),'InvalidIntensity UnsupportedSource SourceBudget RadianceRange RadianceRange UnsupportedSource UnsupportedCamera UnsupportedCamera UnsupportedCamera UnsupportedPost UnsupportedPost'.split()))
R57_GUARD_REASONS=dict(zip(R57_GUARDS,['UnsupportedPost']*2+['RadianceRange']*3))
R58_GUARD_REASONS=R57_GUARD_REASONS|dict(zip(R58_GUARDS[5:],['InvalidIntensity','UnsupportedSource','UnsupportedCamera','UnsupportedCamera','UnsupportedCamera','UnsupportedPost']))


def r55(root):
    a=Lane(root,'r55',2,72);a.adapters('R55_ADAPTER',[FULL1,FULL4,LOW,FULL1])
    for n,d in a.named('R55_GLASS',R55_CASES).items():
        h=129 if n.startswith('perspective_') else 97
        b=a.read(n+'-source',h,d['bg']);old=a.read(n+'-old',h,d['old_hash']);new=a.read(n+'-actual',h,d['actual_hash']);y=h//2
        need(pix(b,int(d['x']),y)==rgba(d,'source')==rgba(d,'expected')==pix(new,64,y)==rgba(d,'actual') and pix(old,64,y)==rgba(d,'old') and d['stats_exact']=='true','R55 glass raw control '+n)
    for marker,expected,refkey in [('R55_REFLECT',['direct','ibl'],'opaque'),('R55_ENERGY',['partial_tint','ibl_through','fresnel'],'reference')]:
        for n,d in a.named(marker,expected).items():
            b=a.read(n+'-reference',97,d[refkey]);old=a.read(n+'-old',97,d['old_hash']);new=a.read(n+'-actual',97,d['actual_hash'])
            need(pix(b,64,48)==rgba(d,'expected')==pix(new,64,48)==rgba(d,'actual') and pix(old,64,48)==rgba(d,'old') and d['stats_exact']=='true','R55 actual raw reference '+n)
            if marker=='R55_REFLECT':need(new==b and d['diff']=='0','R55 reflected full equality')
    for n,d in a.named('R55_FALLBACK',R55_FALLBACKS).items():
        need(d['exact']=='true','R55 fallback exact '+n);a.read('fallback-'+n,97,d['digest'])
    need(a.rows('R55_RESULT',1)==[dict(scene='12',reflection='2',energy='3',failures='0')],'R55 terminal');return a.finish()


def r56(root):
    a=Lane(root,'r56',2,61);a.adapters('R56_ADAPTER',[FULL1,FULL1,FULL4,LOW]);
    for n,d in a.named('R56_GPU_SKY',R56_SKY).items():
        old=a.read(n+'-old');ref=a.read(n+'-reference');new=a.read(n);x,y=64,0 if n=='top' else 96 if n=='bottom' else 48
        need(old==bytes(BLACK)*(129*97) and ref==bytes(rgba(d,'expected'))*(129*97) and pix(new,x,y)==rgba(d,'actual')==rgba(d,'expected') and rgba(d,'old')==BLACK and d['stats_exact']=='true','R56 sky raw '+n)
        ideal=rgba(d,'ideal');actual=rgba(d,'actual');need(all(abs(x-y)<=1 and (x not in (0,255) or x==y) for x,y in zip(ideal,actual)),'R56 transfer control '+n)
    for n,d in a.named('R56_GPU_FOREGROUND',['opaque','mask','blend']).items():
        old=a.read(n+'-old');ref=a.read(n+'-reference');new=a.read(n)
        need(old!=ref and new==ref and d['diff']=='0' and pix(ref,64,48)==rgba(d,'center')==rgba(d,'reference') and d['stats_exact']=='true','R56 foreground full exact '+n)
    for n,d in a.named('R56_GPU_GLASS',['glass-straight','glass-bent']).items():
        b=a.read(n+'-background',129);new=a.read(n,129);sx=64 if n=='glass-straight' else 59;expected=[0,0,255,255] if n=='glass-straight' else [255,0,0,255]
        need(pix(b,sx,64)==rgba(d,'background_sample')==expected==rgba(d,'expected')==pix(new,64,64)==rgba(d,'actual'),'R56 independent glass '+n)
    fallback=a.named('R56_GPU_FALLBACK',R56_GUARD_REASONS);need(all(r['exact']=='true' and r['reason']==R56_GUARD_REASONS[n] for n,r in fallback.items()),'R56 fallback markers')
    need(a.rows('R56_GPU_INDEPENDENT_STATUS',1)==[dict(background_fallback_exact='true',glass_fallback_exact='true',zero_intensity_exact='true',limit_fallback_exact='true')],'R56 independent status')
    need(a.rows('R56_GPU_MODE_FALLBACK',2)==[dict(tier='WebGpuFull',samples='4',reason='Profile(InvalidIntensity)',exact='true'),dict(tier='WebGl2Downlevel',samples='1',reason='UnsupportedTier',exact='true')],'R56 mode fallback');return a.finish()


def r57(root):
    a=Lane(root,'r57',3,87);a.adapters('R56_ADAPTER',[FULL1]*3)
    for n,d in a.named('R57_GPU_POLE',R57_POLES).items():
        old=a.read('pole-'+n+'-old');ref=a.read('pole-'+n+'-reference');new=a.read('pole-'+n+'-target')
        need(old==bytes(BLACK)*(129*97) and ref==bytes(rgba(d,'expected'))*(129*97) and pix(new,64,48)==rgba(d,'expected')==rgba(d,'actual') and d['stats_exact']=='true','R57 pole raw '+n)
    for n,d in a.named('R57_GPU_TONE',R57_TONES).items():
        old=a.read('tone-'+n+'-old');ref=a.read('tone-'+n+'-reference');new=a.read('tone-'+n+'-target')
        need(old!=ref and new==ref and d['applied']=='true' and d['diff']=='0' and pix(ref,0,0)==rgba(d,'corner')==rgba(d,'reference') and pix(ref,64,48)==rgba(d,'center')==rgba(d,'center_reference') and d['stats_exact']=='true','R57 exact tone full raw '+n)
    need(all(d['exact']=='true' and d['reason']==R57_GUARD_REASONS[n] for n,d in a.named('R57_GPU_GUARD',R57_GUARDS).items()),'R57 guarded fallback');need(a.rows('R57_GPU_INDEPENDENT',1)==[dict(zero_hdr_exact='true',background_applied='true',glass_unsupported_post_exact='true')],'R57 independent status');return a.finish()


def yes_fields(row,keys):
    need(all(row.get(k)=='true' for k in keys.split()),'private lifecycle '+keys)


def other(root):
    out={}
    b=Lane(root,'r58-hdr-fallback',1);b.adapters('R56_ADAPTER',[FULL4]);need(all(d['exact']=='true' and d['samples']=='4' and d['reason']==R58_GUARD_REASONS[n] for n,d in b.named('R58_GPU_GUARD',R58_GUARDS).items()),'R58 guards');need(b.rows('R58_GPU_GUARD_ZERO',1)==[dict(applied='true',exact='true',samples='4')],'R58 zero fallback');out[b.name]=b.finish()
    b=Lane(root,'private-r55',3);r=b.rows('R55_LIFECYCLE',1)[0];yes_fields(r,'ordinary_exact resize_exact fault_recreated clear_recreated extreme_ray_exact');need(int(r['nonclear'])>0 and int(r['changed_pixels'])>0 and r['old_bundle']!=r['new_bundle'] and r['copies']=='2' and r['glass_draws']=='1','R55 lifecycle counters');r=b.rows('R55_SHADOW',1)[0];need(r['full_rgba_exact']=='true' and int(r['shadow_draws'])>0,'R55 shadow');need(all(r['copies']==r['glass']==r['snapshot_resources']=='0' and r['legacy_exact']=='true' for r in b.rows('R55_ZERO_ALLOC',2)),'R55 fallback allocation');out[b.name]=b.finish()
    b=Lane(root,'private-r56',2);r=b.rows('R56_GPU_LIFECYCLE',1)[0];yes_fields(r,'reuse_and_resize_exact fault_recreated clear_recreated ordinary_bundle_retired_recreated depth_exact');need(r['source_sequence_uploads']=='3' and r['old_bundle']!=r['new_bundle'] and int(r['nonclear'])>0 and r['glass_copies']=='2' and r['sky_draws']=='1','R56 lifecycle');need(all(r['uploads']==r['draws']=='0' and r['pipeline']=='false' and r['exact']=='true' for r in b.rows('R56_GPU_ZERO_ALLOC',2)),'R56 zero allocation');out[b.name]=b.finish()
    b=Lane(root,'private-r57',1);r=b.rows('R57_GPU_TONE_LIFECYCLE',1)[0];yes_fields(r,'repeated_linear_exact unsupported_retires background_exact');need(r['uploads']=='1,0,0,0' and r['reapply_upload']=='1' and r['non_linear_glass_copies']==r['glass_draws']==r['snapshot_resources']=='0','R57 tone lifecycle');out[b.name]=b.finish()
    b=Lane(root,'private-r58',1);r=b.rows('R58_GPU_FULL4_LIFECYCLE',1)[0];yes_fields(r,'graph_exact source_identity_exact tone_reuse resize_reuse invalid_retires fault_recreated clear_recreated bundle_retired_recreated rgba_exact');need(r['source_uploads']=='1,0,0,1,1' and (r['source_samples'],r['scene_samples'],r['resolved_samples'])==('1','4','1') and r['glass_copies']==r['glass_draws']==r['snapshot_resources']=='0' and r['old_bundle']!=r['new_bundle'],'R58 Full4 lifecycle');out[b.name]=b.finish()
    b=Lane(root,'temporal',1);need('temporal owner mask: portable rejection retained valid TAA/froxel read views; successful masked submission advanced both' in b.log,'temporal actual marker');out[b.name]=b.finish()
    b=Lane(root,'wave-b3',1);r=b.rows('[WAVE_B3_GPU_PROOF]',1)[0];need(float(r['ssr_delta'].removesuffix(','))>0.25 and float(r['vol_t0_delta'].removesuffix(','))>0 and float(r['vol_t1_fallback_delta'].removesuffix(','))>0,'wave B3 actual positive proof');out[b.name]=b.finish()
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();root=a.root
    try:
        regular=(root/'regular-gpu.log').read_text()
        need((root/'regular-gpu.exit').read_text().strip()=='0','regular GPU exit')
        counts=[tuple(map(int,m)) for m in re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',regular)]
        need(len(counts)==63 and tuple(map(sum,zip(*counts)))==(97,0,144),'exact combined regular GPU (lib and integration, no doctests) inventory')
        for name in ('orthographic_ssr_analytic_target_and_shifted_radial_miss','scene::tests::orthographic_ssr_view_flag_is_canonical_and_only_on_the_supported_pass','gpu_types_v6::tests::v6_uniform_struct_satisfies_wgsl_alignment_and_shader_validates','wave_a_all_tier1_composed_shaders_lower_to_es300_and_meet_webgl2_budgets','gpu::r59_custom_pipeline_retention_tests::r59_literal_colors_are_unique_and_nonzero','orthographic_froxel_parallel_geometry_and_optical_oracle','scene::tests::orthographic_froxel_view_flag_is_independent_and_only_on_the_supported_pass','taa_previous_clip_depth_and_projected_stripe_oracle','r64_ssao_absent_depth_analytic','r65_cluster_jitter_analytic','scene::tests::r65_stable_cluster_query_admission_and_reset','cache::buffer_growth_tests::r65_cluster_query_rows_append_exactly_in_both_data_tiers','r66_finite_punctual_range_analytic','r66_cpu_finite_punctual_range'):
            need(re.search(r'(?m)^test '+re.escape(name)+r' \.\.\. ok$',regular),'regular GPU exact control '+name)
        for name in ('fetch','gpu-fmt','gpu-clippy'):
            need((root/(name+'.exit')).read_text().strip()=='0',name+' strict exit')
        result={'regularGpu':{'passed':97,'ignored':144,'testBinaries':63},'r55':r55(root),'r56':r56(root),'r57':r57(root),**other(root)}
        for name in ('r58-hdr','r58-ssr','hiz'):
            b=Lane(root,name,1);result[name]=b.finish();need((root/(name+'-guard.exit')).read_text().strip()=='0',name+' strict independent guard exit')
        hdr=json.loads((root/'r58-hdr-verified.json').read_text());need(hdr['classification']=='confirmed_green' and (hdr['rows'],hdr['raw_files'],hdr['healthy_full1'])==(40,240,40) and hdr['controls_complete'] and hdr['mixed_edge_rows']==2,'R58 HDR actual strict receipt')
        ssr=json.loads((root/'r58-ssr-verified.json').read_text());need(ssr['verified'] and ssr['expected']=='green' and (ssr['rows'],ssr['actualRed'])==(108,0) and len(ssr['raw'])==108,'R58 SSR actual strict receipt')
        hiz=json.loads((root/'hiz-verified.json').read_text());need(hiz['classificationVerified'] and hiz['targetPass'] and (hiz['cases'],hiz['mips'],hiz['rawFiles'],hiz['conservativeMismatches'],hiz['fineCenterViolations'])==(9,32,32,0,0),'R42 actual strict receipt')
        result.update(verified=True,nativeActualRawFiles={'r55':72,'r56':61,'r57':87,'r58-hdr':240,'r58-ssr':108,'hiz':32},scope='same-run actual native software Vulkan, not physical GPU, browser or timing')
    except Exception as e:
        a.out.write_text(json.dumps({'verified':False,'error':str(e)},indent=2)+'\n');raise SystemExit(str(e))
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('R58_COMBINED_GPU_VERIFIED',sum(result['nativeActualRawFiles'].values()))

if __name__=='__main__':main()
