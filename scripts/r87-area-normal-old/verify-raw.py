#!/usr/bin/env python3
"""Strict raw classifier for actual old/corrected R87 test-only lane.
Caller separately pins exact source/helper lineage, toolchain and archive.
"""
import collections
import json
import pathlib
import re
import sys

HEADER=re.compile(r'(?m)^running (\d+) tests?\s*$')
SUMMARY=re.compile(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$')
RAW=re.compile(r'R87_AREA_NORMAL_RAW case=(\S+) mode=(\S+) words=(\[[0-9, ]*\])$')
CENTER=re.compile(r'R87_AREA_NORMAL_RESULT case=(\S+) constructor_center=(\[[0-9, ]*\]) recomputed_center=(\[[0-9, ]*\])$')
DENIAL=re.compile(r'R87_AREA_NORMAL_DENIAL case=(\S+) error=Some\((\w+)\)$')
KNOWN_RAW=('R87_AREA_NORMAL_RAW ','R87_AREA_NORMAL_RESULT ','R87_AREA_NORMAL_DENIAL ')
DENY_TEST='r87_prior_dependent_stream_and_nontriangle_denials'
EMPTY_TEST='r87_prior_empty_and_constructor_denials'
RETAINED={
 'r60_base_normals': {
 'checked_normal_rebuild_preserves_rich_authored_streams_and_queries',
 'checked_normal_rebuild_respects_independent_expanded_face_corners',
 'cancellation_degenerate_unused_and_empty_retain_authored_normals',
 'binary64_checked_normal_rebuild_is_scale_invariant_for_dyadic_fixture',
 'dependent_streams_and_nontriangles_reject_without_source_changes'},
 'r60_base_normals_legacy': {
 'legacy_base_only_rebuild_and_explicit_rich_manual_copy_are_valid',
 'legacy_corner_expansion_and_manual_face_normals_are_valid',
 'existing_binary64_position_constructor_matches_analytic_used_normals'},
}

def runlog(root,profile,name):
    return (root/f'{profile}-{name}.log').read_text(),int((root/f'{profile}-{name}.exit').read_text())

def outcome(t,names,exit,red=False,filtered=None):
    assert len(names)>=1 and (not red or len(names)==1)
    assert exit==(101 if red else 0)
    assert HEADER.findall(t)==[str(len(names))]
    totals=SUMMARY.findall(t)
    assert len(totals)==1
    status,p,f,i,m,k=totals[0]
    assert (status,int(p),int(f),int(i),int(m))==(('FAILED',0,1,0,0) if red else ('ok',len(names),0,0,0))
    if filtered is not None:
        assert int(k)==filtered
    seen=re.findall(r'(?m)^test (\w+) \.\.\.',t)
    assert collections.Counter(seen)==collections.Counter(names)
    if red:
        assert t.count('panicked at ')==1 and ': indexed incident residual' in t
        assert t.count('error: test failed, to rerun pass')==1
    else:
        assert 'panicked at ' not in t and not re.search(r'(?m)^error[:\[]',t)
    assert not re.search(r'(?m)^error\[E\d+\]',t)
    # With --nocapture and --test-threads=1 the first marker may share a test
    # prefix; the eventual status appears on the same or its own line.
    if red:
        assert re.search(r'(?m)^FAILED\s*$|^test \w+ \.\.\. FAILED\s*$',t)
    else:
        completed=re.findall(r'(?m)^(?:test \w+ \.\.\. )?ok\s*$',t)
        assert len(completed)==len(names),completed

def records(t):
    raw={};centers={};denials={}
    for line in t.splitlines():
        seen=[x for x in KNOWN_RAW if x in line]
        if not seen:
            continue
        assert len(seen)==1
        marker=line[line.index(seen[0]):]
        if m:=RAW.fullmatch(marker):
            key=(m[1],m[2]); assert key not in raw
            words=json.loads(m[3]);assert all(type(x) is int and 0<=x<=0xffffffff for x in words)
            raw[key]=words
        elif m:=CENTER.fullmatch(marker):
            assert m[1] not in centers
            centers[m[1]]={'constructor':json.loads(m[2]),'recomputed':json.loads(m[3])}
        elif m:=DENIAL.fullmatch(marker):
            assert m[1] not in denials
            denials[m[1]]=m[2]
        else:
            raise AssertionError(('malformed raw marker',marker))
    return raw,centers,denials

def expected_records(expected,test,phase):
    raw={};centers={};denials={}
    for case,row in expected['cases'].items():
        if row['test']==test:
            raw.update({(case,mode):words for mode,words in row['expected_'+phase].items()})
            centers[case]=row['centers_'+phase]
    if test==DENY_TEST:
        selected=[c for c,r in expected['denials'].items() if 'denial_source' in r['raw']]
    elif test==EMPTY_TEST:
        selected=[c for c,r in expected['denials'].items() if 'constructor_denial_input' in r['raw']]
        raw.update({('empty',k):v for k,v in expected['empty'].items()})
    else:
        selected=[]
    for c in selected:
        r=expected['denials'][c]
        raw.update({(c,k):v for k,v in r['raw'].items()})
        denials[c]=r['error']
    return raw,centers,denials

def retained_markers():
    # R60 literals and dyadic area-weighted normal words, independently
    # recomputed from the frozen source controls. No missing-marker tolerance.
    import math,struct
    word=lambda x:struct.unpack('>I',struct.pack('>f',x))[0]
    smooth=[0,word(2/math.sqrt(5)),word(1/math.sqrt(5))]
    second=[0,word(4/math.sqrt(17)),word(1/math.sqrt(17))]
    z=[0,0,word(1.)]
    used=f'R60_NORMAL_WORDS {[smooth,smooth,z,second]}'
    flat=f'R60_NORMAL_FLAT_WORDS {[z,z,z,second,second,second]}'
    scale=[f'R60_NORMAL_SCALE scale_bits={word(2.**n):08x} normal_bits_exact=true authored_unused=true' for n in (-60,0,60)]
    legacy_scale=[f'R60_LEGACY_SCALE scale_bits={word(2.**n):08x} generated_exact=true unused_zero=true' for n in (-60,0,60)]
    denial=['R60_NORMAL_REJECT case=nontriangle error=InvalidIndexCount source_exact=true']*2
    denial += [f'R60_NORMAL_REJECT case={c} error=InvalidPrimitive source_exact=true' for c in ('tangent','normal_morph','tangent_morph','empty_tangent_stream')]
    return {
      'r60_base_normals':[used,flat,
       'R60_BASE_NORMALS area_weight_exact=true rich_streams_exact=true metadata_exact=true source_exact=true queries_exact=true',
       'R60_NORMAL_UNPAIRED joints=true weights=false exact=true',
       'R60_NORMAL_UNPAIRED joints=false weights=true exact=true',
       'R60_NORMAL_CORNERS independent_faces=true index_order=true attributes_exact=true source_exact=true',
       'R60_NORMAL_FALLBACK canceled_vertices=3 degenerate_vertices=2 unused_vertices=1 empty=true authored_bits_exact=true',
       *scale,*denial],
      'r60_base_normals_legacy':[used,flat,
       'R60_LEGACY_BASE base_only_documented=true manual_rich_copy=true source_exact=true queries_exact=true',
       'R60_LEGACY_CORNERS expansion=true independent_faces=true attributes_exact=true',
       *legacy_scale],
    }

def verify(root,expected,phase):
    assert phase in ('old','corrected')
    profiles={}
    for profile in ('debug','release'):
        stats={'intended_runtime_red':0,'healthy_or_corrected_passing':0,'raw_rows':0,'center_rows':0,'denials':0,'retained_pass':0,'retained_marker_rows':0}
        for test,old_exit in expected['tests'].items():
            t,exit=runlog(root,profile,test)
            red=phase=='old' and old_exit==101
            outcome(t,{test},exit,red,filtered=8)
            actual=records(t)
            assert actual==expected_records(expected,test,phase),(profile,test,'exact raw/certified/denial result mismatch')
            if red:
                cases=[c for c,r in expected['cases'].items() if r['test']==test]
                assert len(cases)==1 and cases[0]+': indexed incident residual' in t
            stats['intended_runtime_red']+=int(red)
            stats['healthy_or_corrected_passing']+=int(not red)
            for k,row in zip(('raw_rows','center_rows','denials'),actual):
                stats[k]+=len(row)
        for target,names in RETAINED.items():
            t,exit=runlog(root,profile,target)
            outcome(t,names,exit,filtered=0)
            marks=[line[line.index('R60_'):] for line in t.splitlines() if 'R60_' in line]
            assert collections.Counter(marks)==collections.Counter(retained_markers()[target]),(profile,target,marks)
            stats['retained_pass']+=len(names)
            stats['retained_marker_rows']+=len(marks)
        assert stats==dict(intended_runtime_red=5 if phase=='old' else 0,
          healthy_or_corrected_passing=4 if phase=='old' else 9,raw_rows=67,center_rows=12,
          denials=9,retained_pass=8,retained_marker_rows=23),stats
        profiles[profile]=stats
    assert (root/'official.exit').read_bytes()==b'0\n'
    data=json.loads((root/'official.json').read_bytes())
    assert set(data)=={'revision','version','rows'} and data['revision']=='188' and data['version']=='0.188.0'
    rows=data['rows'];assert len(rows)==len(expected['official'])==8
    assert len({d['name'] for d in rows})==8
    assert {d['name']:{k:v for k,v in d.items() if k!='name'} for d in rows}==expected['official']
    return dict(classification='R87_'+phase+'_actual_runtime_raw_scope_verified',profiles=profiles,official_cases=8)

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('strict assertions required')
    assert len(sys.argv)==4
    root=pathlib.Path(sys.argv[1]);expected=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
    print(json.dumps(verify(root,expected,sys.argv[3]),sort_keys=True,indent=2))
