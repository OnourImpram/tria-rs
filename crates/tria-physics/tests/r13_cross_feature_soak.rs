//! Seeded cross-feature soak over independent collision islands.
//! Block permutation deliberately preserves each island's internal ordering;
//! this is not a claim that arbitrary iterative-solver insertion order is invariant.
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RigidBody};

const DT: f32 = 1.0 / 128.0;
const LIFT: usize = 0;
const FIXED: usize = 1;
const LOAD_A: usize = 2;
const LOAD_B: usize = 3;
const LOAD_SENSOR: usize = 4;
const FLOOR: usize = 5;
const IMPACT: usize = 6;
const RAY_SPHERE: usize = 7;
const RAY_SENSOR: usize = 8;
const RAY_MESH: usize = 9;
const ROLES: usize = 10;

#[derive(Clone)]
struct Fixture {
    world: PhysicsWorld,
    ids: [BodyId; ROLES],
}
impl Fixture {
    fn role(&self, id: BodyId) -> BodyId {
        BodyId(self.ids.iter().position(|&other| other == id).unwrap())
    }
    fn body(&self, role: usize) -> &RigidBody {
        self.world.body(self.ids[role]).unwrap()
    }
    fn body_mut(&mut self, role: usize) -> &mut RigidBody {
        self.world.body_mut(self.ids[role]).unwrap()
    }
    fn contacts(&self) -> Vec<ContactManifold> {
        let mut contacts: Vec<_> = self
            .world
            .last_contacts()
            .iter()
            .map(|c| {
                let mut c = *c;
                c.body_a = self.role(c.body_a);
                c.body_b = self.role(c.body_b);
                if c.body_a > c.body_b {
                    core::mem::swap(&mut c.body_a, &mut c.body_b);
                    c.normal = -c.normal;
                }
                c
            })
            .collect();
        contacts.sort_by_key(|c| (c.body_a, c.body_b));
        contacts
    }
    fn triggers(&self) -> Vec<(BodyId, BodyId)> {
        let mut result: Vec<_> = self
            .world
            .trigger_overlaps()
            .iter()
            .map(|&(a, b)| {
                let (a, b) = (self.role(a), self.role(b));
                (a.min(b), a.max(b))
            })
            .collect();
        result.sort_unstable();
        result
    }
}

fn build(permuted: bool) -> Fixture {
    let mut world = PhysicsWorld::default();
    let mut ids = [BodyId(usize::MAX); ROLES];
    let order = if permuted { [2, 0, 1] } else { [0, 1, 2] };
    for group in order {
        match group {
            0 => {
                let mut lift = RigidBody::kinematic_box(Vec3::new(-8., -0.5, 0.), Vec3::splat(0.5));
                lift.material.friction = 0.8;
                lift.material.restitution = 0.;
                ids[LIFT] = world.add_body(lift);
                ids[FIXED] = world.add_body(RigidBody::static_box(
                    Vec3::new(-6., -0.5, 0.),
                    Vec3::splat(0.5),
                ));
                for (role, x) in [(LOAD_A, -8.), (LOAD_B, -6.)] {
                    let mut body =
                        RigidBody::dynamic_box(Vec3::new(x, 0.2, 0.), Vec3::splat(0.2), 1.);
                    body.material.friction = 0.8;
                    body.material.restitution = 0.;
                    ids[role] = world.add_body(body);
                }
                world
                    .join_distance(
                        ids[LOAD_A],
                        ids[LOAD_B],
                        Vec3::new(-8., 0.2, 0.),
                        Vec3::new(-6., 0.2, 0.),
                    )
                    .unwrap();
                ids[LOAD_SENSOR] =
                    world.add_body(RigidBody::sensor_sphere(Vec3::new(-8., 0.3, 0.), 0.5));
            }
            1 => {
                let mesh = MeshData::from_positions(
                    vec![
                        Vec3::new(-1., 0., -1.),
                        Vec3::new(-1., 0., 1.),
                        Vec3::new(1., 0., -1.),
                        Vec3::new(1., 0., 1.),
                    ],
                    vec![0, 1, 2, 2, 1, 3],
                )
                .unwrap();
                ids[FLOOR] = world
                    .add_static_mesh(&mesh, Vec3::new(2048., 0., 10.), Quat::IDENTITY)
                    .unwrap();
                let mut ball = RigidBody::dynamic_sphere(Vec3::new(2048., 0.2, 10.), 0.1, 1.);
                ball.linear_damping = 0.;
                ball.angular_damping = 0.;
                ball.material.restitution = 0.;
                ids[IMPACT] = world.add_body(ball);
            }
            _ => {
                ids[RAY_SPHERE] =
                    world.add_body(RigidBody::static_sphere(Vec3::new(0., 50., -50.), 0.001));
                ids[RAY_SENSOR] =
                    world.add_body(RigidBody::sensor_sphere(Vec3::new(-0.04, 50., -50.), 0.001));
                let triangle = MeshData::from_positions(
                    vec![
                        Vec3::new(-0.02, -1., -1.),
                        Vec3::new(-0.02, 1., 0.),
                        Vec3::new(-0.02, -1., 1.),
                    ],
                    vec![0, 1, 2],
                )
                .unwrap();
                ids[RAY_MESH] = world
                    .add_static_mesh(&triangle, Vec3::new(0., 50., -50.), Quat::IDENTITY)
                    .unwrap();
            }
        }
    }
    Fixture { world, ids }
}
fn launch(f: &mut Fixture, case: u32) {
    let ball = f.body_mut(IMPACT);
    (ball.position, ball.velocity) = match case {
        0 => (Vec3::new(2048.2, 0.6, 10.2), -Vec3::Y * 256.),
        1 => (Vec3::new(2046., 0.06, 10.3), Vec3::X * 512.),
        _ => (Vec3::new(2046., 0.03, 11.08), Vec3::X * 512.),
    };
    ball.angular_velocity = Vec3::ZERO;
    ball.wake();
}
fn reset(f: &mut Fixture) {
    let ball = f.body_mut(IMPACT);
    ball.position = Vec3::new(2048., 0.2, 10.);
    ball.velocity = Vec3::ZERO;
    ball.angular_velocity = Vec3::ZERO;
    ball.wake();
}
fn script(f: &mut Fixture, step: usize, speed: f32, case: u32) {
    match step {
        0 => f.body_mut(LIFT).velocity = Vec3::Y * speed,
        180 => f.body_mut(LIFT).velocity = Vec3::ZERO,
        400 => f.body_mut(LIFT).angular_velocity = Vec3::Y * 0.025,
        650 => f.body_mut(LIFT).angular_velocity = Vec3::ZERO,
        _ => {}
    }
    match step % 32 {
        0 => launch(f, case),
        1 => reset(f),
        _ => {}
    }
}
fn same_roles(a: &Fixture, b: &Fixture) {
    // Mesh IDs are private to their own world and can move when the islands
    // are inserted in a different block order. Every other state is comparable.
    for role in [
        LIFT,
        FIXED,
        LOAD_A,
        LOAD_B,
        LOAD_SENSOR,
        IMPACT,
        RAY_SPHERE,
        RAY_SENSOR,
    ] {
        assert_eq!(a.body(role), b.body(role), "role {role}");
    }
    assert_eq!(a.contacts(), b.contacts());
    assert_eq!(a.triggers(), b.triggers());
}
fn far_query(f: &Fixture) {
    let h = f
        .world
        .raycast(Vec3::new(-1_000_000., 50., -50.), Vec3::X * 7., 1_000_000.)
        .unwrap();
    assert_eq!(f.role(h.body), BodyId(RAY_MESH));
    assert!(h.point.distance(Vec3::new(-0.02, 50., -50.)) < 1e-6);
    assert!(h.normal.distance(-Vec3::X) < 1e-6);
}

#[test]
fn cross_feature_seeded_soak_preserves_independent_islands_and_replay() {
    for seed in [3_u32, 71, 0x5eed] {
        let mut rng = seed;
        let speed = 0.015 + 0.02 * (seed % 100) as f32 / 100.;
        let mut direct = build(false);
        let mut permuted = build(true);
        // Establish the same dormant state in both island orders.
        for _ in 0..360 {
            direct.world.step(DT);
            permuted.world.step(DT);
        }
        same_roles(&direct, &permuted);
        assert!(direct.body(LOAD_A).is_sleeping && direct.body(LOAD_B).is_sleeping);
        let mut partitioned = direct.clone();
        let mut max_joint_error = 0.0_f32;
        let mut min_normal_speed = f32::INFINITY;
        let mut launch_kinds = [0; 3];
        let mut driven_frames = 0;
        for step in 0..800 {
            rng = rng.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            let case = (rng >> 16) % 3;
            script(&mut direct, step, speed, case);
            script(&mut partitioned, step, speed, case);
            script(&mut permuted, step, speed, case);
            assert_eq!(direct.world.step_fixed(DT, DT, 4), 1);
            assert_eq!(partitioned.world.step_fixed(DT * 0.25, DT, 4), 0);
            assert_eq!(partitioned.world.step_fixed(DT * 0.75, DT, 4), 1);
            assert_eq!(permuted.world.step_fixed(DT, DT, 4), 1);
            assert_eq!(direct.world.accumulator(), 0.);
            assert_eq!(partitioned.world.accumulator(), 0.);
            assert_eq!(permuted.world.accumulator(), 0.);
            same_roles(&direct, &partitioned);
            same_roles(&direct, &permuted);
            assert_eq!(
                direct.world.last_contacts(),
                partitioned.world.last_contacts()
            );
            assert_eq!(
                direct.world.trigger_overlaps(),
                partitioned.world.trigger_overlaps()
            );
            for role in [LIFT, LOAD_A, LOAD_B, IMPACT] {
                let b = direct.body(role);
                let q = b.rotation;
                let norm = q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z;
                assert!(
                    b.position.is_finite()
                        && b.velocity.is_finite()
                        && b.angular_velocity.is_finite()
                        && (norm - 1.).abs() < 1e-4,
                    "seed={seed} step={step} nonfinite body state, role {role}: {b:?}"
                );
            }
            let joint_error = (direct
                .body(LOAD_A)
                .position
                .distance(direct.body(LOAD_B).position)
                - 2.)
                .abs();
            max_joint_error = max_joint_error.max(joint_error);
            assert!(
                joint_error < 0.02,
                "seed={seed} step={step} joint error {joint_error}"
            );
            assert!(
                direct
                    .triggers()
                    .contains(&(BodyId(LOAD_A), BodyId(LOAD_SENSOR)))
            );
            for contact in direct.contacts() {
                assert!(
                    contact.normal.is_finite()
                        && contact.point.is_finite()
                        && contact.penetration.is_finite()
                        && contact.penetration >= 0.
                );
                assert!((contact.normal.length() - 1.).abs() < 1e-4);
                assert!(![LOAD_SENSOR, RAY_SENSOR].contains(&contact.body_a.0));
                assert!(![LOAD_SENSOR, RAY_SENSOR].contains(&contact.body_b.0));
            }
            if step < 180 || (400..650).contains(&step) {
                driven_frames += 1;
                assert!(
                    !direct.body(LOAD_A).is_sleeping && !direct.body(LOAD_B).is_sleeping,
                    "seed={seed} driven step={step} slept"
                );
            }
            if step == 399 || step == 799 {
                assert!(
                    direct.body(LOAD_A).is_sleeping && direct.body(LOAD_B).is_sleeping,
                    "seed={seed} idle step={step}: {:?} {:?}",
                    direct.body(LOAD_A),
                    direct.body(LOAD_B)
                );
            }
            if step % 32 == 0 {
                launch_kinds[case as usize] += 1;
                let c = direct
                    .contacts()
                    .into_iter()
                    .find(|c| (c.body_a, c.body_b) == (BodyId(FLOOR), BodyId(IMPACT)))
                    .unwrap_or_else(|| panic!("seed={seed} step={step}, missed case {case}"));
                let ball = direct.body(IMPACT);
                let normal_speed = ball.velocity.dot(c.normal);
                min_normal_speed = min_normal_speed.min(normal_speed);
                assert!(
                    normal_speed >= -0.05,
                    "seed={seed}, step={step}, contact={c:?}, body={ball:?}"
                );
                if case == 0 {
                    assert!(c.normal.y > 0.9 && ball.position.y > 0.05);
                } else {
                    assert!(c.normal.x < -0.1 && c.normal.y > 0. && ball.position.x < 2047.);
                }
                let ray = direct
                    .world
                    .raycast(ball.position + Vec3::Y * 0.4, -Vec3::Y * 9., 1.)
                    .unwrap();
                assert_eq!(direct.role(ray.body), BodyId(IMPACT));
                assert!((ray.distance - 0.3).abs() < 1e-4);
            }
            if step % 8 == 0 {
                far_query(&direct);
                far_query(&permuted);
                far_query(&partitioned);
            }
        }
        assert!(launch_kinds.into_iter().all(|n| n > 0));
        println!(
            "seed={seed} launch kinds={launch_kinds:?} max joint error={max_joint_error} min normal speed={min_normal_speed}, driven frames={driven_frames}"
        );
    }
}
