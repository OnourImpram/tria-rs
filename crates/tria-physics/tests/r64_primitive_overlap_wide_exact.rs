//! Separate exact represented spherical boundary controls. Original R64 fixtures unchanged.
use tria_math::Vec3;
use tria_physics::{BodyId, PhysicsWorld, RigidBody};

fn sphere(center: Vec3, radius: f32, capsule: bool) -> RigidBody {
    if capsule {
        RigidBody::dynamic_capsule(center, radius, 0.0, 0.0)
    } else {
        RigidBody::static_sphere(center, radius)
    }
}

fn check(world: &PhysicsWorld, body: BodyId, center: Vec3, radius: f32, expected: bool) {
    let prior = world.bodies().to_vec();
    let hits = world.overlap_sphere_primitives_filtered(center, radius, |_, _| true);
    assert_eq!(hits, if expected { vec![body] } else { vec![] });
    assert_eq!(world.bodies(), prior.as_slice());
    assert!(world.last_contacts().is_empty() && world.trigger_overlaps().is_empty());
}

#[test]
fn r64_primitive_overlap_wide_spherical_exact_orthogonal_and_axial_boundary() {
    let h = 2.0_f32.powi(80);
    let r = h * 0.5;
    // The naive widened equality erases both a unit axial excess and an
    // orthogonal square. The represented geometry is not tangent there.
    let hf = f64::from(h);
    assert_eq!(hf + 1.0, hf);
    assert_eq!(hf * hf + 1.0, hf * hf);
    for capsule in [false, true] {
        for sign in [-1.0, 1.0] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let id = world.add_body(sphere(Vec3::X * (sign * h), r, capsule));
            check(&world, id, Vec3::ZERO, r, true);
            check(&world, id, Vec3::X * sign, r, true);
            check(&world, id, -Vec3::X * sign, r, false);
            check(&world, id, Vec3::Y, r, false);
            check(&world, id, -Vec3::Y, r, false);
        }
    }
    println!(
        "R64_PRIMITIVE_OVERLAP_EXACT_WIDE axial_and_orthogonal shapes=2 mirrored=2 rows=20 true_tangent=true true_inside=true axial_outside=false orthogonal_outside=false"
    );
}

#[test]
fn r64_primitive_overlap_wide_spherical_exact_combined_radius_residual() {
    let h = 2.0_f32.powi(80);
    assert_eq!(f64::from(h) + 1.0, f64::from(h));
    for capsule in [false, true] {
        for sign in [-1.0, 1.0] {
            let mut world = PhysicsWorld::new(Vec3::ZERO);
            let id = world.add_body(sphere(Vec3::X * (sign * h), h, capsule));
            // Radius sum is H+1, not rounded H. Exactly represented query
            // centers at -1/-2 distinguish tangent from outside.
            check(&world, id, -Vec3::X * sign, 1.0, true);
            check(&world, id, -Vec3::X * (sign * 2.0), 1.0, false);
            check(&world, id, Vec3::ZERO, 1.0, true);
            check(&world, id, -Vec3::X * sign + Vec3::Y, 1.0, false);
        }
    }
    println!(
        "R64_PRIMITIVE_OVERLAP_EXACT_WIDE radius_residual shapes=2 mirrored=2 rows=16 true_tangent=true true_inside=true excess_outside=false orthogonal_outside=false"
    );
}
