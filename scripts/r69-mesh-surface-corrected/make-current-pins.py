#!/usr/bin/env python3
"""Bind the actual formatted R69 physics source from an immutable product commit."""
import argparse,hashlib,json,pathlib,subprocess
PATHS=(
 'crates/tria-physics/src/lib.rs','crates/tria-physics/src/mesh.rs','crates/tria-physics/src/primitive_overlap.rs','docs/PHYSICS_MESH_SURFACE_OCCUPANCY.md',
 'crates/tria-physics/tests/r69_mesh_surface_desired.rs','crates/tria-physics/tests/r69_mesh_surface_legacy.rs','crates/tria-physics/tests/r69_mesh_surface_scaled_pose.rs','crates/tria-physics/tests/r69_mesh_surface_support/mod.rs')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--product',required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 git=lambda *args:subprocess.check_output(['git','-C',str(a.repo),*args])
 assert git('rev-parse',a.product).decode().strip()==a.product
 source={}
 for path in PATHS:
  raw=git('show',a.product+':'+path)
  source[path]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git':git('rev-parse',a.product+':'+path).decode().strip()}
 a.out.write_text(json.dumps({'schema':'r69_mesh_surface_actual_formatted_product_pins_v1','product':a.product,'tree':git('rev-parse',a.product+'^{tree}').decode().strip(),'paths':source},indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
