//! Checked primitive construction rejects unrepresentable f32 mass properties
//! before a caller can insert/link an invalid body.
use tria_math::Vec3;
use tria_physics::{BodyError, ColliderShape, PhysicsWorld, RigidBody};

const SHAPES: [ColliderShape; 3] = [
    ColliderShape::Sphere { radius: 0.25 },
    ColliderShape::Box {
        half_extents: Vec3::new(0.25, 0.5, 0.75),
    },
    ColliderShape::Capsule {
        radius: 0.25,
        half_height: 0.5,
    },
];

fn raw(shape: ColliderShape, mass: f32) -> RigidBody {
    match shape {
        ColliderShape::Sphere { radius } => RigidBody::dynamic_sphere(Vec3::Y, radius, mass),
        ColliderShape::Box { half_extents } => RigidBody::dynamic_box(Vec3::Y, half_extents, mass),
        ColliderShape::Capsule {
            radius,
            half_height,
        } => RigidBody::dynamic_capsule(Vec3::Y, radius, half_height, mass),
        _ => unreachable!(),
    }
}

#[test]
fn checked_constructor_rejects_nonfinite_inverse_mass_before_world_mutation() {
    let mut world = PhysicsWorld::default();
    let control = world.add_body(raw(SHAPES[0], 1.));
    let before = world.bodies().to_vec();
    // Smallest positive subnormal and the exact boundary 2^-128 both
    // produce infinity in the native f32 reciprocal.
    let reciprocal_boundary = f32::MIN_POSITIVE / 4.;
    for shape in SHAPES {
        for mass in [f32::from_bits(1), reciprocal_boundary] {
            assert!(mass > 0. && mass.is_finite() && (1. / mass).is_infinite());
            let insert =
                RigidBody::try_dynamic(Vec3::Y, shape, mass).map(|body| world.add_body(body));
            assert_eq!(insert, Err(BodyError::UnrepresentableInverseMass));
            assert_eq!(world.bodies(), before);
        }
    }
    world.step(1. / 60.);
    assert!(world.body(control).unwrap().position.is_finite());
}

#[test]
fn checked_constructor_preserves_valid_legacy_values_and_zero_static_mass() {
    let boundary = (f32::MIN_POSITIVE / 4.).next_up();
    assert!((1. / boundary).is_finite());
    for shape in SHAPES {
        for mass in [0., boundary, 1e-38, 1e-18, 1., 1e18] {
            let body = RigidBody::try_dynamic(Vec3::Y, shape, mass).unwrap();
            // Existing small-moment rotation locks and ordinary inertias are
            // deliberately unchanged, including R8's finite extreme masses.
            assert_eq!(body, raw(shape, mass));
            assert!(body.inv_mass.is_finite() && body.inv_inertia_local.is_finite());
            let mut world = PhysicsWorld::default();
            let id = world.add_body(body);
            for _ in 0..60 {
                world.step(1. / 60.);
                let b = world.body(id).unwrap();
                assert!(b.position.is_finite() && b.velocity.is_finite(), "{b:?}");
            }
            let b = world.body(id).unwrap();
            if mass == 0. {
                assert_eq!(b.position, Vec3::Y);
                assert_eq!(b.inv_mass, 0.);
                assert_eq!(b.inv_inertia_local, Vec3::ZERO);
            } else {
                assert_eq!(b.inv_mass, 1. / mass);
                assert!(b.position.y < 0., "{b:?}");
            }
        }
    }
}

#[test]
fn checked_constructor_distinguishes_bad_dimensions_mass_and_inertia() {
    for shape in SHAPES {
        for mass in [-1., f32::NAN, f32::INFINITY] {
            assert_eq!(
                RigidBody::try_dynamic(Vec3::Y, shape, mass),
                Err(BodyError::InvalidMass)
            );
        }
        assert_eq!(
            RigidBody::try_dynamic(Vec3::new(f32::NAN, 0., 0.), shape, 1.),
            Err(BodyError::InvalidPosition)
        );
    }
    for shape in [
        ColliderShape::Sphere { radius: f32::NAN },
        ColliderShape::Sphere { radius: 0. },
        ColliderShape::Box {
            half_extents: Vec3::new(1., -1., 1.),
        },
        ColliderShape::Capsule {
            radius: 1.,
            half_height: f32::INFINITY,
        },
        ColliderShape::Capsule {
            radius: 1.,
            half_height: -1.,
        },
        ColliderShape::Plane {
            normal: Vec3::Y,
            offset: 0.,
        },
    ] {
        assert_eq!(
            RigidBody::try_dynamic(Vec3::Y, shape, 1.),
            Err(BodyError::InvalidShape)
        );
    }

    // These dimensions and masses are finite, but the legacy f32 moment
    // calculations lose valid inertia. Reject instead of silently locking
    // rotation through a nonfinite intermediate result.
    for shape in [
        ColliderShape::Sphere { radius: 1e20 },
        ColliderShape::Box {
            half_extents: Vec3::splat(1e20),
        },
        ColliderShape::Capsule {
            radius: 1e15,
            half_height: 1e15,
        },
    ] {
        assert_eq!(
            RigidBody::try_dynamic(Vec3::Y, shape, 1.),
            Err(BodyError::UnrepresentableInertia),
            "{shape:?}"
        );
    }
}

#[test]
fn checked_constructor_retains_legacy_minimum_extents_and_spherical_capsule() {
    for shape in [
        ColliderShape::Sphere { radius: 1e-4 },
        ColliderShape::Box {
            half_extents: Vec3::new(1e-4, 1e-3, 1.),
        },
        ColliderShape::Capsule {
            radius: 1e-4,
            half_height: 0.,
        },
    ] {
        assert_eq!(
            RigidBody::try_dynamic(Vec3::Y, shape, 1.),
            Ok(raw(shape, 1.)),
        );
    }
}
