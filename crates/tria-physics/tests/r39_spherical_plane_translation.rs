//! Guarded spherical-plane overlap under an exact tangent translation.
//!
//! The represented plane equation is unchanged by (T, -T, 0). This
//! tests only discrete sphere/exact-zero-height capsule contact and
//! trigger eligibility; it does not prescribe arbitrary plane precision.

use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const RADIUS: f32 = 0.125;
const DT: f32 = 1.0 / 64.0;
const N_DIAGONAL: f32 = f32::from_bits(0x3f35_04f3);
const TERMINAL: &str = "R39 spherical plane overlap changed under exact tangent translation";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Case {
    NearMiss,
    NearHit,
    ClearMiss,
    ClearHit,
    AxisTangent,
    AxisHit,
    AxisMiss,
    AxisBack,
    StaticFiltered,
    DoubleSensorFiltered,
}

const CASES: [Case; 8] = [
    Case::NearMiss,
    Case::NearHit,
    Case::ClearMiss,
    Case::ClearHit,
    Case::AxisTangent,
    Case::AxisHit,
    Case::AxisMiss,
    Case::AxisBack,
];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::NearMiss => "near_miss",
            Self::NearHit => "near_hit",
            Self::ClearMiss => "clear_miss",
            Self::ClearHit => "clear_hit",
            Self::AxisTangent => "axis_tangent",
            Self::AxisHit => "axis_hit",
            Self::AxisMiss => "axis_miss",
            Self::AxisBack => "axis_back",
            Self::StaticFiltered => "static_filtered",
            Self::DoubleSensorFiltered => "double_sensor_filtered",
        }
    }

    fn diagonal(self) -> bool {
        matches!(
            self,
            Self::NearMiss | Self::NearHit | Self::ClearMiss | Self::ClearHit
        )
    }

    fn filtered(self) -> bool {
        matches!(self, Self::StaticFiltered | Self::DoubleSensorFiltered)
    }

    fn geometry(self) -> (f32, f32) {
        match self {
            Self::NearMiss => (51.0 / 64.0, 897.0 / 2048.0),
            Self::NearHit => (59.0 / 32.0, 2415.0 / 2048.0),
            Self::ClearMiss => (51.0 / 64.0, 889.0 / 2048.0),
            Self::ClearHit => (59.0 / 32.0, 2423.0 / 2048.0),
            Self::AxisTangent => (RADIUS, 0.0),
            Self::AxisHit => (RADIUS - 1.0 / 256.0, 0.0),
            Self::AxisMiss => (RADIUS + 1.0 / 256.0, 0.0),
            Self::AxisBack => (-0.25, 0.0),
            Self::StaticFiltered | Self::DoubleSensorFiltered => (0.0, 0.0),
        }
    }

    fn shape_overlap(self) -> bool {
        matches!(
            self,
            Self::NearHit
                | Self::ClearHit
                | Self::AxisHit
                | Self::AxisBack
                | Self::StaticFiltered
                | Self::DoubleSensorFiltered
        )
    }

    fn candidate(self, t: f32) -> bool {
        matches!(self, Self::NearMiss | Self::NearHit) && t != 0.0
    }
}

#[derive(Clone, Copy)]
enum Shape {
    Sphere,
    Capsule0,
}

impl Shape {
    fn label(self) -> &'static str {
        match self {
            Self::Sphere => "sphere",
            Self::Capsule0 => "capsule0",
        }
    }

    fn collider(self) -> ColliderShape {
        match self {
            Self::Sphere => ColliderShape::Sphere { radius: RADIUS },
            Self::Capsule0 => ColliderShape::Capsule {
                radius: RADIUS,
                half_height: 0.0,
            },
        }
    }
}

const SHAPES: [Shape; 2] = [Shape::Sphere, Shape::Capsule0];
const PLACEMENTS: [(&str, f32); 3] = [
    ("origin", 0.0),
    ("positive", 32768.0),
    ("negative", -32768.0),
];

fn add_pair(
    world: &mut PhysicsWorld,
    actor: RigidBody,
    plane: RigidBody,
    reverse: bool,
) -> (BodyId, BodyId) {
    if reverse {
        let actor_id = world.add_body(actor);
        (actor_id, world.add_body(plane))
    } else {
        let plane_id = world.add_body(plane);
        (world.add_body(actor), plane_id)
    }
}

fn run_case(
    case: Case,
    shape: Shape,
    placement: (&str, f32),
    plane_sensor: bool,
    reverse: bool,
) -> Option<String> {
    let (placement_name, t) = placement;
    let (delta, offset) = case.geometry();
    let label = format!(
        "{}/{}/{placement_name}/{plane_sensor}/{reverse}",
        case.label(),
        shape.label()
    );
    assert!(!case.filtered() || plane_sensor, "{label}");
    let (normal_input, want_normal, center) = if case.diagonal() {
        (
            Vec3::new(1.0, 1.0, 0.0),
            Vec3::new(N_DIAGONAL, N_DIAGONAL, 0.0),
            Vec3::new(t, -t + delta, 0.0),
        )
    } else {
        (Vec3::Y, Vec3::Y, Vec3::new(t, delta, 0.0))
    };
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    let mass = if case == Case::StaticFiltered {
        0.0
    } else {
        1.0
    };
    let actor_sensor = case == Case::DoubleSensorFiltered;
    let mut actor = RigidBody::try_dynamic(center, shape.collider(), mass)
        .expect("finite ordinary spherical primitive");
    actor = actor.with_sensor(actor_sensor);
    actor.linear_damping = 0.0;
    actor.angular_damping = 0.0;
    let plane = RigidBody::static_plane(normal_input, offset).with_sensor(plane_sensor);
    let (actor_id, plane_id) = add_pair(&mut world, actor, plane, reverse);
    assert_eq!(world.bodies().len(), 2);
    assert_eq!(world.body(actor_id), Some(&actor));
    assert_eq!(world.body(plane_id), Some(&plane));
    assert_eq!(actor.shape, shape.collider());
    assert_eq!(actor.position, center);
    assert_eq!(actor.inv_mass, mass);
    assert_eq!(actor.rotation, Quat::IDENTITY);
    assert!(!actor.is_sleeping && !actor.is_kinematic);
    assert!(actor.inv_inertia_local.is_finite());
    assert_eq!(actor.is_sensor, actor_sensor);
    assert_eq!(plane.inv_mass, 0.0);
    assert!(!plane.is_kinematic && !plane.is_sleeping);
    assert_eq!(plane.is_sensor, plane_sensor);
    let ColliderShape::Plane {
        normal,
        offset: represented_offset,
    } = plane.shape
    else {
        panic!("{label}: actual plane shape");
    };
    assert_eq!(normal, want_normal);
    assert_eq!(represented_offset, offset);
    assert!(normal.is_finite() && center.is_finite());
    let p = actor.position.to_array().map(f64::from);
    let n = normal.to_array().map(f64::from);
    let radius = match actor.shape {
        ColliderShape::Sphere { radius } => radius,
        ColliderShape::Capsule {
            radius,
            half_height,
        } => {
            assert_eq!(half_height, 0.0);
            radius
        }
        _ => panic!("{label}: actual spherical shape"),
    };
    assert_eq!(radius, RADIUS);
    let projected = p[0] * n[0] + p[1] * n[1] + p[2] * n[2] - f64::from(offset);
    let normal_length = (n[0] * n[0] + n[1] * n[1] + n[2] * n[2]).sqrt();
    let distance = projected / normal_length;
    let analytic = if case.diagonal() {
        f64::from(delta) * n[1] - f64::from(offset)
    } else {
        f64::from(delta)
    };
    // Exact tangent translation; the independent relative expression
    // agrees before any final f32 signed-distance rounding.
    assert_eq!(projected, analytic, "{label}: represented invariant");
    assert!(projected.is_finite() && distance.is_finite());
    let overlap = distance < f64::from(radius);
    assert_eq!(
        overlap,
        projected < f64::from(radius),
        "{label}: normal length rounding"
    );
    assert_eq!(
        overlap,
        case.shape_overlap(),
        "{label}: independent overlap"
    );
    if case == Case::AxisTangent {
        assert_eq!(distance, f64::from(radius));
    } else {
        assert!(
            (distance - f64::from(radius)).abs() > 0.0004,
            "{label}: guarded non-boundary"
        );
    }
    let candidate = case.candidate(t);
    let expected = overlap && !case.filtered();
    let legacy = actor.position.dot(normal) - offset;
    let legacy_overlap = legacy < radius;
    assert_eq!(legacy_overlap, overlap ^ candidate, "{label}: legacy trace");
    let legacy_expected = legacy_overlap && !case.filtered();
    world.step(DT);
    assert_eq!(world.bodies().len(), 2);
    assert_eq!(world.body(plane_id), Some(&plane));
    let contacts = world.last_contacts();
    let triggers = world.trigger_overlaps();
    let pair = (actor_id, plane_id);
    assert!(
        contacts.len() <= 1 && triggers.len() <= 1,
        "{label}: duplicate"
    );
    let actual = if plane_sensor {
        assert!(
            contacts.is_empty(),
            "{label}: trigger cannot have a solid contact"
        );
        if !triggers.is_empty() {
            assert_eq!(triggers, &[pair], "{label}: exact trigger role order");
        }
        !triggers.is_empty()
    } else {
        assert!(triggers.is_empty(), "{label}: solid cannot emit trigger");
        !contacts.is_empty()
    };
    let observed = if actual == expected {
        "matched"
    } else {
        assert!(
            candidate && actual == legacy_expected,
            "{label}: unexpected mismatch"
        );
        "legacy_fault"
    };
    let (depth, point, contact_normal) = if let Some(c) = contacts.first() {
        assert_eq!(
            (c.body_a, c.body_b),
            pair,
            "{label}: exact contact role order"
        );
        assert_eq!(c.normal, -normal);
        assert!(c.penetration.is_finite() && c.penetration > 0.0 && c.point.is_finite());
        if legacy_overlap {
            assert_eq!(
                c.penetration,
                radius - legacy,
                "{label}: retained legacy depth"
            );
            assert_eq!(
                c.point,
                center - normal * legacy,
                "{label}: retained legacy point"
            );
        } else {
            // Positive widened witness may reconstruct only a rounded
            // world-space point; do not demand unrepresentable coordinates.
            let want_depth = (f64::from(radius) - projected) as f32;
            let want_point = Vec3::new(
                (p[0] - n[0] * projected) as f32,
                (p[1] - n[1] * projected) as f32,
                (p[2] - n[2] * projected) as f32,
            );
            assert!(
                (c.penetration - want_depth).abs() < 1e-7,
                "{label}: recovered depth"
            );
            assert_eq!(c.point, want_point, "{label}: recovered projected point");
        }
        (c.penetration, c.point, c.normal)
    } else {
        (0.0, Vec3::ZERO, Vec3::ZERO)
    };
    let mut want_actor = actor;
    if case == Case::AxisBack && !plane_sensor {
        let depth = (radius - delta - 0.005).max(0.0) * 0.2;
        want_actor.position.y += depth;
    }
    let after = world.body(actor_id).expect("retained actor");
    assert_eq!(
        *after, want_actor,
        "{label}: exact pose and zero response controls"
    );
    println!(
        "R39_PLANE_ROW case={} shape={} placement={placement_name} plane_sensor={plane_sensor} reverse={reverse} actor_sensor={actor_sensor} inv_mass={} actor_id={} plane_id={} radius={radius:.9e} center={:?} normal={:?} offset={offset:.9e} projected={projected:.17e} distance={distance:.17e} legacy={legacy:.9e} overlap={overlap} expected={expected} legacy_expected={legacy_expected} candidate={candidate} actual={actual} observed={observed} contacts={} triggers={} depth={depth:.9e} point={:?} contact_normal={:?} end={:?} velocity={:?} omega={:?} exact_state=true",
        case.label(),
        shape.label(),
        actor.inv_mass,
        actor_id.0,
        plane_id.0,
        center.to_array(),
        normal.to_array(),
        contacts.len(),
        triggers.len(),
        point.to_array(),
        contact_normal.to_array(),
        after.position.to_array(),
        after.velocity.to_array(),
        after.angular_velocity.to_array(),
    );
    (actual != expected).then_some(label)
}

#[test]
fn spherical_plane_overlap_is_invariant_under_exact_tangent_translation() {
    let mut faults = Vec::new();
    let mut rows = 0usize;
    for case in CASES {
        for shape in SHAPES {
            for placement in PLACEMENTS {
                for plane_sensor in [false, true] {
                    for reverse in [false, true] {
                        faults.extend(run_case(case, shape, placement, plane_sensor, reverse));
                        rows += 1;
                    }
                }
            }
        }
    }
    for case in [Case::StaticFiltered, Case::DoubleSensorFiltered] {
        for shape in SHAPES {
            for placement in PLACEMENTS {
                for reverse in [false, true] {
                    faults.extend(run_case(case, shape, placement, true, reverse));
                    rows += 1;
                }
            }
        }
    }
    assert_eq!(rows, 216);
    println!(
        "R39_PLANE_SUMMARY rows={rows} controls=184 candidates=32 faults={}",
        faults.len()
    );
    assert_eq!(faults, Vec::<String>::new(), "{TERMINAL}");
}
