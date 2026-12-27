//! All-hit traversal must not impose a stricter distance cap than triangles.
mod r76_all_ray_midpoint_support;
use r76_all_ray_midpoint_support::{cases, emit, old_controls};
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray};

fn mesh_hits(mesh: &MeshData, ray: Ray) -> Vec<MeshHit> {
    mesh.intersect_all(ray)
}
fn bvh_hits(bvh: &MeshBvh<'_>, ray: Ray) -> Vec<MeshHit> {
    bvh.intersect_all(ray)
}

#[test]
fn r76_desired_all_hit_weighted_midpoint_rounds_finite() {
    for c in cases() {
        let original = c.mesh.clone();
        let wanted = old_controls(&c);
        let results = [
            mesh_hits(&c.mesh, c.ray),
            bvh_hits(&MeshBvh::new(&c.mesh), c.ray),
            bvh_hits(&MeshBvh::from_owned(c.mesh.clone()), c.ray),
        ];
        for result in &results {
            assert_eq!(result.as_slice(), &[wanted]);
            assert_eq!(result[0].distance.to_bits(), f32::MAX.to_bits());
            assert_eq!(
                result[0].position.to_array().map(f32::to_bits),
                wanted.position.to_array().map(f32::to_bits)
            );
            assert_eq!(result[0].barycentric.map(f32::to_bits), c.bary_words);
        }
        assert_eq!(c.mesh, original);
        emit("desired", &c, &results[0][0]);
    }
    println!(
        "R76_ALL_RAY_MIDPOINT_TERMINAL phase=desired cases=2 all_brute_borrowed_owned=exact prior_nearest_and_slab=exact"
    );
}
