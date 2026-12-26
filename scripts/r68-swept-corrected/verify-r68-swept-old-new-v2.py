#!/usr/bin/env python3
"""Replay actual old/corrected R68 swept-sphere evidence; never rerun native tests."""
import argparse, hashlib, json, pathlib, runpy, subprocess

H = lambda b: hashlib.sha256(b).hexdigest()
OLD_PIN_SHA = '328c2cb8c30d7d5c60425f231cee35ff14ffb8dd93698bbacd7c2d40eef1b407'
GUARD_SHA = '3eb94155f1b93d99454c3cd14ebc0c335fe2ad7625f92fb3c113b620022765b8'
REFERENCE_SHA = '989d2e6ad8105affcfaeedb53dd9e234dc769adf9bad403e81a73dd0b7d96a0d'
OLD_FIXTURE_SHA = 'f62653f8104047b221bad6021b4423fa64c0944ae4a281eba84a84c4f22e8e72'
NEW_FIXTURE_SHA = '42e6313814790ef5a996c0acad59ad3508f310d62a9192d0afd742250d124a07'
OLD_MARKERS = 'dd8ae8f468824d20d744a4625ef8d045726e8a96769506fa2161d3ce1ad20708'
NEW_MARKERS = '151e5425491017b364c333cd58fdb0bd3adacc4c4d77ea083bb4a7eb8e8590ac'
FIELDS = ('tests', 'markers', 'named_rows', 'marker_sha256_sorted_no_terminal_lf')


def replay(guard, directory, phase, fixture, reference, dst):
    p = subprocess.run(['python3', '-B', str(guard), '--mode', phase, '--dir', str(directory),
                        '--fixture', str(fixture), '--reference', str(reference), '--out', str(dst)],
                       capture_output=True)
    assert p.returncode == 0 and p.stdout + p.stderr == (directory / 'guard.log').read_bytes()
    assert (directory / 'guard.exit').read_bytes() == b'0\n'
    actual = (directory / 'guard.json').read_bytes()
    assert dst.read_bytes() == actual
    return json.loads(actual), H(actual)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--old-dir', required=True, type=pathlib.Path)
    p.add_argument('--new-dir', required=True, type=pathlib.Path)
    p.add_argument('--old-pins', required=True, type=pathlib.Path)
    p.add_argument('--old-fixture', required=True, type=pathlib.Path)
    p.add_argument('--new-fixture', required=True, type=pathlib.Path)
    p.add_argument('--reference', required=True, type=pathlib.Path)
    p.add_argument('--guard', required=True, type=pathlib.Path)
    p.add_argument('--out', required=True, type=pathlib.Path)
    a = p.parse_args()
    assert H(a.old_pins.read_bytes()) == OLD_PIN_SHA
    assert H(a.guard.read_bytes()) == GUARD_SHA and H(a.reference.read_bytes()) == REFERENCE_SHA
    assert H(a.old_fixture.read_bytes()) == OLD_FIXTURE_SHA
    assert H(a.new_fixture.read_bytes()) == NEW_FIXTURE_SHA
    method = '.overlap_swept_sphere_primitives_filtered('
    assert [i for i, line in enumerate(a.old_fixture.read_text().splitlines(), 1) if method in line] == [10]
    assert [i for i, line in enumerate(a.new_fixture.read_text().splitlines(), 1) if method in line] == [16]
    pins = json.loads(a.old_pins.read_bytes())
    assert pins['schema'] == 'tria-r68-swept-sphere-old-immutable-pins-v1'
    assert (pins['run'], pins['job'], pins['artifact']) == (51937541650, 160580439028, 17907288670)
    assert pins['archive'] == {'bytes':8297,'crc_members':13,'sha256':'811367a0dbb5a8b3bfcbb2ed587b7bb5bffaf17806ee98ae7e79729839be4f0f'}
    old_names = set(pins['raw_members'])
    assert len(old_names) == 13 and {f.name for f in a.old_dir.iterdir()} == old_names
    for name, pin in pins['raw_members'].items():
        f = a.old_dir / name
        assert f.is_file() and not f.is_symlink()
        b = f.read_bytes()
        assert len(b) == pin['bytes'] and H(b) == pin['sha256']
    new_names = {'guard.exit','guard.log','guard.json'} | {f'{kind}-{prof}.{suffix}' for prof in ('debug','release') for kind in ('legacy','desired') for suffix in ('log','exit')}
    assert {f.name for f in a.new_dir.iterdir()} == new_names and all(f.is_file() and not f.is_symlink() for f in a.new_dir.iterdir())
    # A temporary receipt directory avoids creating derived files inside
    # either immutable actual evidence inventory.
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        old, old_sha = replay(a.guard,a.old_dir,'baseline',a.old_fixture,a.reference,pathlib.Path(t)/'old.json')
        new, new_sha = replay(a.guard,a.new_dir,'corrected',a.new_fixture,a.reference,pathlib.Path(t)/'new.json')
    assert old_sha == pins['guard_sha256'] and old['profiles'] == pins['old_profiles']
    assert old['classification'] == 'guarded_missing_additive_swept_sphere_query' and old['mode'] == 'baseline'
    assert new['classification'] == 'swept_sphere_primitive_occupancy_controls_pass' and new['mode'] == 'corrected'
    profiles = {}
    for profile in ('debug','release'):
        before, after = old['profiles'][profile],new['profiles'][profile]
        assert before['missing']['exit'] == 101 and before['missing']['diagnostic'] == 'E0599' and before['missing']['line'] == 10
        assert all(before['legacy'][key] == after['legacy'][key] for key in FIELDS)
        assert (after['legacy']['tests'],after['legacy']['markers'],after['legacy'][FIELDS[-1]]) == (2,29,OLD_MARKERS)
        assert (after['desired']['tests'],after['desired']['markers'],after['desired'][FIELDS[-1]]) == (4,29,NEW_MARKERS)
        assert after['desired']['named_rows'] == {'r68_swept_sphere_closed_geometry_reversal_and_split':25,'r68_swept_sphere_invalid_and_stepped_state':1,'r68_swept_sphere_roles_order_filter_current_poses':2,'r68_swept_sphere_zero_segment_retains_exact_static_wide':1}
        profiles[profile] = {'old_legacy':before['legacy'],'old_missing':before['missing'],'corrected_legacy':after['legacy'],'corrected_desired':after['desired'],'legacy_named_and_marker_fields_exact':True}
    result = {'schema':'tria-r68-swept-sphere-old-new-actual-v1','classification':'swept_sphere_old_new_exact_actual_controls','old_run':pins['run'],'old_job':pins['job'],'old_artifact':pins['artifact'],'old_archive':pins['archive'],'old_raw_members_exact':len(old_names),'old_guard_replay_sha256':old_sha,'new_guard_replay_sha256':new_sha,'reference_sha256':REFERENCE_SHA,'old_fixture_sha256':OLD_FIXTURE_SHA,'new_fixture_sha256':H(a.new_fixture.read_bytes()),'actual_retained_legacy_tests_both':4,'actual_corrected_desired_tests_both':8,'actual_retained_legacy_markers_both':58,'actual_corrected_desired_markers_both':58,'profiles':profiles,'scope':'Original guarded missing additive API and healthy old controls retained, current corrected actual scoped native both profiles, no timing comparison or CCD/TOI/general exact claim.'}
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')

if __name__ == '__main__':main()
