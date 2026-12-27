//! New additive static object-space all-triangle query.
mod r76_all_ray_support;
use r76_all_ray_support::{cases, check_payload, emit, old_controls};
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray};

// Exactly two additive method sites are absent from the old source.
fn mesh_hits(mesh: &MeshData, ray: Ray) -> Vec<MeshHit> {
    mesh.intersect_all(ray)
}
fn bvh_hits(bvh: &MeshBvh<'_>, ray: Ray) -> Vec<MeshHit> {
    bvh.intersect_all(ray)
}

#[test]
fn r76_desired_ordered_all_triangle_contacts() {
    let mut count = 0;
    let mut hits = 0;
    for c in cases() {
        let before = c.mesh.clone();
        let actual = [
            mesh_hits(&c.mesh, c.ray),
            bvh_hits(&MeshBvh::new(&c.mesh), c.ray),
            bvh_hits(&MeshBvh::from_owned(c.mesh.clone()), c.ray),
        ];
        let old = old_controls(&c);
        for list in &actual {
            assert_eq!(list.len(), c.expected.len());
            for (h, e) in list.iter().zip(&c.expected) {
                check_payload(h, e);
            }
            for (h, e) in list.iter().zip(&old) {
                check_payload(h, e);
            }
        }
        assert_eq!(c.mesh, before);
        emit("desired", c.name, &actual[0]);
        count += 1;
        hits += actual[0].len();
    }
    assert_eq!((count, hits), (11, 18));
    println!(
        "R76_ALL_RAY_TERMINAL phase=desired cases={count} hits={hits} brute_borrowed_owned=exact unchanged=exact nearest=exact"
    );
}
