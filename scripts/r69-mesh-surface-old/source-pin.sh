#!/usr/bin/env bash
set -euo pipefail
H=${1:?helper directory}
: "${ACCEPTED:?exact accepted commit}" "${ACCEPTED_TREE:?exact accepted tree}" "${TEST_SOURCE:?immutable combined test-only commit}" "${TEST_TREE:?immutable test-only tree}" "${GITHUB_SHA:?actual helper checkout}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$TEST_SOURCE"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TEST_TREE"
test "$(git rev-parse HEAD~2)" = "$ACCEPTED"
test "$(git rev-parse 'HEAD~2^{tree}')" = "$ACCEPTED_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
# Only the four frozen physics fixture additions may affect this crate.
python3 -B - <<'PY'
import os,subprocess
a=os.environ['ACCEPTED'];t=os.environ['TEST_SOURCE']
expected={f'A\tcrates/tria-physics/tests/{name}' for name in ('r69_mesh_surface_desired.rs','r69_mesh_surface_legacy.rs','r69_mesh_surface_support/mod.rs','r69_mesh_surface_scaled_pose.rs')}
def git(*args):return subprocess.check_output(['git',*args]).decode()
assert set(git('diff','--name-status',a,t,'--','crates/tria-physics').splitlines())==expected
assert not git('diff','--name-status',t,'HEAD','--','crates/tria-physics','crates/tria-geometry')
anchors={'crates/tria-physics/src/lib.rs':'e6ebf23b61c7d14d8f14bca4e8b13d3219dbb1c9','crates/tria-physics/src/primitive_overlap.rs':'c2446b67e422eef5720f8ab5d6198653c8b74e8c','crates/tria-physics/src/mesh.rs':'744eeabfe132e74a313b880cef4dd078fae7e8e5','crates/tria-physics/src/precision.rs':'700eb8fff176dbf03730e5c7a39879dfee89d218','crates/tria-physics/src/collision.rs':'6d0194a0fad9f7ffbc26c0a9d03eebbe120f271a','crates/tria-geometry/src/bvh.rs':'6e20b1ccb85c216959cd3d7fbc8e0ec8f706636c','crates/tria-geometry/src/bvh/closest_surface.rs':'2c42e05016ed9dd7893a1c9766f81fa0b014a47b'}
for path,blob in anchors.items():
 assert all(git('rev-parse',ref+':'+path).strip()==blob for ref in (a,t,'HEAD')),(path,blob)
assert 'overlap_sphere_mesh_surfaces_filtered' not in git('show',a+':crates/tria-physics/src/lib.rs')
print('R69 physics exact source anchors and additive four-file test-only diff verified')
PY
sha256sum -c "$H/source-and-helper.sha256"
git log -3 --format='%H %T %P'
