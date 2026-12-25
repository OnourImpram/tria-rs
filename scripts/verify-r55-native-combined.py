#!/usr/bin/env python3
"""Strict actual native R55 CPU marker verifier. CLI LOG EXIT_FILE. Linux actual runtime only."""
import hashlib,json,re,sys
from pathlib import Path
raw=Path(sys.argv[1]).read_bytes()
s=raw.decode()
rc=int(Path(sys.argv[2]).read_text())
assert rc==0, f"actual native exit {rc}"
results=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)
assert results and all(row[0]=='ok' for row in results),results
counts=[sum(int(row[i]) for row in results) for i in range(1,6)]
assert counts[1]==0 and counts[3:]==[0,0],counts
digest=lambda rows:hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest()
old=[m for m in re.findall(r'R(?:[1-5]\d|[1-9])[_ /][^\n]+',s) if not m.startswith(('R54_', 'R55'))]
new=re.findall(r'R54_[^\n]+',s)
r55=re.findall(r'R55[_ /][^\n]+',s)
assert counts[0]>1220 and counts[2]==13,counts
assert r55, 'Missing R55 markers'
assert any('R55_REMAP_RAW tracks=9 sample_channels=378' in m for m in r55),r55
for name in ('raw_keys_and_samples_are_identical_for_all_channel_modes','duplicated_hierarchy_can_play_independently_direct_override_and_additive','malformed_variant_metadata_is_rejected_before_any_resource_resolution','selected_ordinals_match_baked_render_pick_and_primary_uv_with_shared_geometry'):
    assert name in s, name
sub=[m for m in new if m.startswith(('R54_STAGE_', 'R54_SCENE_', 'R54_LEGACY_COPY '))]
glass=[m for m in new if m not in sub]
assert len(old)==5182 and digest(old)=='04e31c5a676bfda9feace5afcd9a785c480be1a9513858dd6a0799f8fe96156b',(len(old),digest(old))
assert len(new)==len(set(new))==48 and digest(new)=='9a58204dce895298220de771ea304d7842bca06988c50a32e046914796fabe47',(len(new),digest(new))
assert len(sub)==7 and digest(sub)=='6a5b5be1cd6fb00346b1bc2b18b55fe8654df38e84b93a93710a807bc25f7f14'
assert len(glass)==41 and digest(glass)=='9b6daf284af5e7889f015e5ce09d7a119726c128a4856cf3cb6766105782ddaa'
for name in ('id_ranges_reserve_atomically_with_single_insert_and_exhaustion_controls','duplicate_unskinned_subtree_preserves_private_state_on_failure_and_resource_revisions','checked_snapshot_budget_never_needs_an_extreme_allocation'):
    assert name+' ... ok' in s, name
ignores=[line for line in s.splitlines() if ' ... ignored,' in line]
assert len(ignores)==counts[2] and all(any(x in line for x in ('timing','performance','work-count')) for line in ignores),ignores
print(json.dumps({'raw_bytes':len(raw),'raw_sha256':hashlib.sha256(raw).hexdigest(),'actual_exit':rc,'groups':len(results),'passed':counts[0],'failed':counts[1],'ignored':counts[2],'measured':counts[3],'filtered':counts[4],'retained_markers':len(old),'retained_sha256':digest(old),'new_markers':len(new),'new_sha256':digest(new),'subtree_markers':len(sub),'subtree_sha256':digest(sub),'refraction_markers':len(glass),'refraction_sha256':digest(glass),'ignored_tests':ignores,'r55_markers':len(r55),'r55_sha256':digest(r55)},sort_keys=True,indent=2))
