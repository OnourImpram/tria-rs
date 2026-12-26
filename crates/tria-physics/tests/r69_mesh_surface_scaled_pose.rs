//! Separate R69 normalized, represented non-unit mesh-pose controls.
mod r69_mesh_surface_support;
use r69_mesh_surface_support::*;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, PhysicsWorld, RigidBody};

fn observe(
    world: &PhysicsWorld,
    center: Vec3,
    radius: f32,
    include: impl FnMut(BodyId, &RigidBody) -> bool,
) -> Vec<BodyId> {
    // Deliberate missing additive API on the accepted old product.
    world.overlap_sphere_mesh_surfaces_filtered(center, radius, include)
}

#[test]
fn r69_mesh_surface_scaled_pose_equivalence() {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let position = Vec3::new(8., -16., 32.);
    let id = add(
        &mut world,
        [4., 3.],
        false,
        true,
        position,
        Quat::new(0.5, 0.5, 0.5, 0.5),
    );
    let rows = [
        ([1., 1., 1.], 1., true),
        ([1., 1., -1.], 1., true),
        ([3., 2., 0.], 1., true),
        ([3., 2., 0.], 0.5, false),
        ([-0.75, -1., 0.], 1.25, true),
        ([1., 1., 0.], 0., true),
    ];
    // Independent cyclic permutation: local (x,y,z) maps to world (z,x,y).
    let at = |[x, y, z]: [f32; 3]| position + Vec3::new(z, x, y);
    let expected = |hit| if hit { vec![id] } else { vec![] };
    let before = snapshot(&world);
    let canonical = rows.map(|(p, r, hit)| {
        let mut calls = Vec::new();
        let actual = observe(&world, at(p), r, |b, _| {
            calls.push(b);
            true
        });
        assert_eq!(actual, expected(hit));
        assert_eq!(calls, actual);
        actual
    });
    let ray_start = at([1., 1., 1.]);
    let canonical_ray = world.raycast(ray_start, -Vec3::X, 1.).unwrap();
    assert_eq!(
        (
            canonical_ray.body,
            canonical_ray.distance,
            canonical_ray.point
        ),
        (id, 1., at([1., 1., 0.]))
    );
    assert_eq!(snapshot(&world), before);

    // Each finite nonunit pose is exactly the same signed cyclic unit
    // quaternion after normalization. No enormous/near-underflow stress.
    for exponent in [-16, 1, 16] {
        for negative in [false, true] {
            let component = 2.0_f32.powi(exponent) * if negative { -1. } else { 1. };
            world.body_mut(id).unwrap().rotation =
                Quat::new(component, component, component, component);
            let before = snapshot(&world);
            for (i, (p, r, hit)) in rows.into_iter().enumerate() {
                let mut calls = Vec::new();
                let actual = observe(&world, at(p), r, |b, body| {
                    assert_eq!(Some(body), world.body(b));
                    calls.push(b);
                    true
                });
                assert_eq!(actual, expected(hit));
                assert_eq!(actual, canonical[i]);
                assert_eq!(calls, actual);
            }
            assert_eq!(world.raycast(ray_start, -Vec3::X, 1.), Some(canonical_ray));
            assert_eq!(snapshot(&world), before);
            println!(
                "R69_MESH_SCALE exponent={exponent} quaternion_negative={negative} rows=6 unit_exact=true analytic_exact=true ray_exact=true callbacks_exact=true state_exact=true"
            );
        }
    }
    println!("R69_MESH_SCALE_SUMMARY variants=6 rows=36 canonical_rows=6 bounded_scales=true");
}
