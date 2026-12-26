#!/usr/bin/env python3
"""Exact R65 native MTL emissive-map old red or corrected green classifier."""
import argparse
import hashlib
import json
import re
from pathlib import Path

H = lambda b: hashlib.sha256(b).hexdigest()
SUMMARY = r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$'
TEST = r'(?m)^test (r65_[a-z0-9_]+) \.\.\. '
PANIC = r"(?m)^thread '(r65_[a-z0-9_]+)'(?: \([^\n]*\))? panicked at [^\n]+:\n"
PRIOR = 'r65_prior_diffuse_and_omitted_emissive_options'
SLOTS = 'r65_desired_independent_slots_and_literal_names'
XFORM = 'r65_desired_complete_triplet_transforms'
ZERO = 'r65_desired_unresolved_and_zero_factor'
REPLACE = 'r65_desired_replacement_is_slot_local'
MALFORM = 'r65_desired_malformed_triplets_reject_before_resolver'
LIMIT = 'r65_desired_mixed_map_resource_limits'
CPU_PRIOR = 'r65_prior_independent_baked_and_white_cpu_glb'
CPU_ZERO = 'r65_prior_zero_emission_is_not_promoted_by_map'
CPU_TARGET = 'r65_desired_emissive_cpu_and_glb_match_baked'
PANICS = {
    SLOTS: ('R65 explicit emissive map slots must retain literal names', None),
    XFORM: ('R65 complete emissive triplets must preserve the independent UV transform', 8),
    ZERO: ('R65 emissive selection must retain zero factor and unresolved literal resource', 3),
    REPLACE: ('R65 accepted emissive map replacement must be slot-local', 4),
    MALFORM: ('R65 malformed emissive triplets must fail before their resolver request', 7),
    LIMIT: ('R65 mixed emissive maps must charge both exact budgets', 4),
    CPU_TARGET: ('R65 authored emissive texture must render the independent baked reference', None),
}

def exact(value): return re.escape(value)

def asset_expected(green):
    old, selected = ('false', 'true') if green else ('true', 'false')
    state = f'old={old} selected={selected}'
    return {
        PRIOR: [exact(f'R65_MTL_PRIOR case={c} diffuse_exact=true omitted=true calls=2')
                for c in ('none', 'empty', 'short_scale', 'short_offset', 'unknown', 'prefix_unknown')],
        SLOTS: [exact(f'R65_MTL_SLOTS {state} diffuse_exact=true raw_uv_exact=true'),
                exact(f'R65_MTL_LITERAL {state} unchanged_geometry=true')],
        XFORM: [exact(f'R65_MTL_TRANSFORM case={c} {state} geometry_exact=true')
                for c in ('plain', 'combined', 'reversed', 'offset', 'scale', 'reflection', 'zero_scale', 'wide_cancel')],
        ZERO: [exact(f'R65_MTL_ZERO case={c} {state} factor_zero=true') for c in ('absent', 'zero')]
              + [exact(f'R65_MTL_EXTERNAL {state} geometry_exact=true')],
        REPLACE: [exact(f'R65_MTL_REPLACE case={c} {state} base_exact=true')
                  for c in ('reset', 'replace', 'unknown_after', 'short_after')],
        MALFORM: [exact(f'R65_MTL_MALFORMED case={c} old={old} typed_line5={selected} calls=2')
                  for c in ('duplicate_scale', 'duplicate_offset', 'nan_first', 'inf_second', 'overflow_third', 'missing_image', 'wide_overflow')],
        LIMIT: [exact(f'R65_MTL_LIMIT case={c} {state} calls={k}') for c, k in zip(
            ('exact', 'second_bytes', 'second_entry', 'batch_entry'), (3,3,2,3) if green else (2,2,2,2))]
            + [exact('R65_MTL_LIMIT case=library_bytes old=true selected=true calls=1')],
    }

def facade_expected(green):
    old, selected = ('false', 'true') if green else ('true', 'false')
    return {
        CPU_PRIOR: [r'R65_MTL_CPU_PRIOR coverage=([1-9]\d*) white_diff=([1-9]\d*) endpoints_exact=true workers_exact=true glb_exact=true'],
        CPU_ZERO: [r'R65_MTL_CPU_ZERO coverage=([1-9]\d*) no_factor_promotion=true rgba_depth_exact=true glb_exact=true'],
        CPU_TARGET: [rf'R65_MTL_CPU_TARGET old={old} selected={selected} coverage=([1-9]\d*) baked_diff=(\d+) plain_diff=(\d+) depth_exact=true']
        + ([r'R65_MTL_CPU_EXACT glb_bytes=([1-9]\d*) four_emissive_slots=true transform_exact=true workers_exact=true rgba_depth_exact=true'] if green else []),
    }

def classify(log, rc, lane):
    # Ignore cargo preamble only; require the actual libtest inventory, one
    # summary and all exact test/panic/marker blocks. Setup failures are not red.
    checks = asset_expected if lane == 'asset' else facade_expected
    names = set(checks(True))
    heads = list(re.finditer(TEST, log))
    observed = [m[1] for m in heads]
    if len(heads) != len(names) or set(observed) != names:
        return {'classification':'inconclusive', 'problem':'exact named test inventory', 'observed':observed}
    if re.search(r'(?m)^error(?:\[E\d+\])?: (?!test failed,)', log):
        return {'classification':'inconclusive','problem':'non-test compiler/setup error'}
    end = re.search(r'(?m)^(?:failures:|test result:)', log[heads[-1].end():])
    if not end:
        return {'classification':'inconclusive','problem':'missing actual test summary'}
    stop = heads[-1].end() + end.start()
    blocks = {}
    for i, head in enumerate(heads):
        body = log[head.end(): heads[i+1].start() if i+1<len(heads) else stop]
        rows = re.findall(r'R65_MTL_[^\r\n]+', body)
        statuses = re.findall(r'(?m)^(ok|FAILED)\s*$', body)
        if len(statuses) != 1:
            return {'classification':'inconclusive','problem':'ambiguous libtest status','test':head[1]}
        blocks[head[1]]=(rows,statuses[0],body)
    if sum(len(v[0]) for v in blocks.values()) != len(re.findall(r'R65_MTL_[^\r\n]+',log)):
        return {'classification':'inconclusive','problem':'marker outside exact test blocks'}
    def candidate(green):
        expected = checks(green)
        fails = set() if green else names & set(PANICS)
        if rc != (0 if green else 101): return None, 'wrong exit'
        summary = ('ok' if green else 'FAILED', str(len(names)-len(fails)),str(len(fails)),'0','0','0')
        if re.findall(SUMMARY,log,re.M) != [summary]: return None,'wrong summary'
        actual_panic_names=re.findall(PANIC,log)
        if sorted(actual_panic_names)!=sorted(fails): return None,'wrong global panic inventory'
        for n,(rows,status,body) in blocks.items():
            wanted=expected[n]
            if len(rows)!=len(wanted) or any(re.fullmatch(p,v) is None for p,v in zip(wanted,rows)):
                return None, 'wrong markers '+n
            if status!=('FAILED' if n in fails else 'ok'):
                return None,'wrong status '+n
            if n in fails:
                p=list(re.finditer(PANIC,body));message,left=PANICS[n]
                if len(p)!=1 or p[0][1]!=n:return None,'wrong panic block '+n
                lines=body[p[0].end():].splitlines()
                if not lines:return None,'missing panic message '+n
                if left is None:
                    if lines[0]!=message:return None,'wrong panic message '+n
                elif lines[0]!=f"assertion `left == right` failed: {message}" or len(lines)<3 or lines[1].strip()!=f'left: {left}' or lines[2].strip()!='right: 0':
                    return None,'wrong exact gap assertion '+n
        extra={}
        if lane=='facade':
            prior=re.fullmatch(expected[CPU_PRIOR][0],blocks[CPU_PRIOR][0][0]);zero=re.fullmatch(expected[CPU_ZERO][0],blocks[CPU_ZERO][0][0]);target=re.fullmatch(expected[CPU_TARGET][0],blocks[CPU_TARGET][0][0]);cov=int(prior[1]);plain=int(prior[2]);z=int(zero[1]);c,b,p=map(int,target.groups());
            if not 1800<cov<=101*81 or not cov==plain==z==c or (b,p)!=((0,cov) if green else (cov,0)):
                return None,'nonmatching or vacuous independent CPU controls'
            extra={'coverage':cov,'baked_diff':b,'plain_diff':p,'glb_bytes':int(re.fullmatch(expected[CPU_TARGET][1],blocks[CPU_TARGET][0][1])[1]) if green else None}
        rows={n:{'status':s,'markers':r} for n,(r,s,_) in blocks.items()}
        all_rows=[m for r in rows.values() for m in r['markers']]
        return {'classification':'confirmed_no_gap' if green else 'confirmed_guarded_red',
                'tests':len(names),'passed':len(names)-len(fails),'failed':len(fails),
                'markers':len(all_rows),'marker_sha_no_lf':H('\n'.join(sorted(all_rows)).encode()),
                'rows':rows,'cpu_reference':extra},None
    old, first = candidate(False)
    if old:return old
    new, second = candidate(True)
    if new:return new
    return {'classification':'inconclusive','old_problem':first,'corrected_problem':second}

def bind(result, prior, lane):
    if result.get('classification')!='confirmed_no_gap' or prior.get('classification')!='confirmed_guarded_red' or prior.get('lane')!=lane or prior.get('exit')!=101:
        return False
    good=(PRIOR,) if lane=='asset' else (CPU_PRIOR,CPU_ZERO)
    return all(result['rows'][n]==prior['rows'][n] for n in good)

def main():
    p=argparse.ArgumentParser();p.add_argument('lane',choices=('asset','facade'));p.add_argument('log',type=Path);p.add_argument('rc',type=int);p.add_argument('--baseline',type=Path);a=p.parse_args()
    raw=a.log.read_bytes();r=classify(raw.decode(),a.rc,a.lane)
    r.update(lane=a.lane,exit=a.rc,raw_bytes=len(raw),raw_sha256=H(raw))
    if a.baseline:
        b=a.baseline.read_bytes();ok=bind(r,json.loads(b),a.lane);r.update(baseline_prior_rows_exact=ok,baseline_receipt_sha256=H(b))
        if not ok:r['classification']='inconclusive'
    print(json.dumps(r,sort_keys=True,indent=2))
    raise SystemExit(int(r['classification']=='inconclusive'))

if __name__=='__main__': main()
