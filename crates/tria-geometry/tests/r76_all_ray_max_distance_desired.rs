//! New all-hit BVH admits finite public rounding independently of old nearest.
mod r76_all_ray_max_support;
use r76_all_ray_max_support::{cases, emit, exact, expected, old_controls};
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray};

fn mesh_hits(mesh: &MeshData, ray: Ray) -> Vec<MeshHit> {
    mesh.intersect_all(ray)
}
fn bvh_hits(bvh: &MeshBvh<'_>, ray: Ray) -> Vec<MeshHit> {
    bvh.intersect_all(ray)
}

#[test]
fn r76_desired_all_hit_representable_distance_rounding_boundary() {
    let mut count = 0;
    for c in cases() {
        let source = c.mesh.clone();
        old_controls(&c);
        let wanted = expected(&c);
        let actual = [
            mesh_hits(&c.mesh, c.ray),
            bvh_hits(&MeshBvh::new(&c.mesh), c.ray),
            bvh_hits(&MeshBvh::from_owned(c.mesh.clone()), c.ray),
        ];
        for hits in &actual {
            assert_eq!(hits.len(), wanted.len());
            for (h, w) in hits.iter().zip(&wanted) {
                exact(h, w);
            }
        }
        assert_eq!(c.mesh, source);
        emit("desired", &c, &actual[0]);
        count += 1;
    }
    assert_eq!(count, 12);
    println!(
        "R76_ALL_RAY_MAX_TERMINAL phase=desired cases={count} all_brute_borrowed_owned=exact prior_nearest_and_slab=exact"
    );
}
