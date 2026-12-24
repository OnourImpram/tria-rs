//! Deterministic, `unsafe`-free 6-DOF 3D rigid-body physics, tree broadphase,
//! narrowphase contact manifolds (Sphere, OBB, Capsule, Plane with OBB-OBB SAT),
//! accumulated sequential impulse resolution with angular impulses, raycasting,
//! static triangle meshes, ball, hinge and distance joints, fixed-timestep stepping, and [`tria_scene::Scene`]
//! synchronization.

mod bridge;
mod collision;
mod friction;
mod joint;
mod mesh;
mod precision;

use std::sync::Arc;

use tria_geometry::{Aabb, BoundsBvh, MeshData, MeshError, Topology};
use tria_math::{Mat3, Quat, Vec3};

use precision::Wide;

pub use bridge::PhysicsBridge;
pub use joint::{Joint, JointError, JointId, JointKind};

/// Unique identifier for a [`RigidBody`] in a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct BodyId(pub usize);

/// Unique identifier for the triangles of a [`ColliderShape::Mesh`] in a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct MeshId(pub usize);

/// Result of a raycast query against a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RaycastHit {
    /// Body struck by the ray.
    pub body: BodyId,
    /// Distance along the unit ray direction from `origin`.
    pub distance: f32,
    /// World-space hit position.
    pub point: Vec3,
    /// Outward unit surface normal at the hit point.
    pub normal: Vec3,
}

/// Collision primitive attached to a [`RigidBody`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ColliderShape {
    /// Sphere with radius `r`.
    Sphere {
        /// Sphere radius.
        radius: f32,
    },
    /// Oriented box with local half-extents (rotated by `RigidBody::rotation`).
    Box {
        /// Half-extents along local X, Y, Z.
        half_extents: Vec3,
    },
    /// Capsule aligned along local `+Y` with hemisphere `radius` and cylinder `half_height`.
    Capsule {
        /// Hemisphere / cylinder radius.
        radius: f32,
        /// Half-length of the central cylindrical segment.
        half_height: f32,
    },
    /// Infinite half-space plane `dot(normal, x) = d` (static only).
    Plane {
        /// Outward unit normal.
        normal: Vec3,
        /// Signed offset along `normal`.
        offset: f32,
    },
    /// Triangles that were added with [`PhysicsWorld::add_static_mesh`] (static or kinematic
    /// only). Other worlds do not know the ID, and the body collides with nothing there.
    Mesh(MeshId),
}

/// Physical material parameters for contact resolution.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PhysicsMaterial {
    /// Coefficient of restitution (`0.0` = inelastic, `1.0` = bouncy).
    pub restitution: f32,
    /// Nonnegative Coulomb friction coefficient. The solver combines two
    /// surfaces geometrically and limits the accumulated tangential impulse to
    /// the resulting coefficient times the accumulated normal impulse.
    pub friction: f32,
}

impl Default for PhysicsMaterial {
    fn default() -> Self {
        Self {
            restitution: 0.35,
            friction: 0.5,
        }
    }
}

/// Rigid body state inside a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RigidBody {
    /// World-space center of mass.
    pub position: Vec3,
    /// Orientation quaternion (scalar-first unit quaternion).
    pub rotation: Quat,
    /// Linear velocity in world units per second.
    pub velocity: Vec3,
    /// Angular velocity in world radians per second.
    pub angular_velocity: Vec3,
    /// Accumulated external force cleared after each integration step.
    pub force: Vec3,
    /// Accumulated external torque cleared after each integration step.
    pub torque: Vec3,
    /// Inverse mass (`0.0` = static / immovable body).
    pub inv_mass: f32,
    /// Diagonal local-space inverse inertia tensor (`Vec3::ZERO` locks rotation).
    pub inv_inertia_local: Vec3,
    /// Linear damping factor in `[0, 1]`.
    pub linear_damping: f32,
    /// Angular damping factor in `[0, 1]`.
    pub angular_damping: f32,
    /// Whether the body is currently sleeping (skipped during integration).
    pub is_sleeping: bool,
    /// Accumulated seconds spent below linear and angular sleep thresholds.
    pub sleep_timer: f32,
    /// Whether this zero-inverse-mass body moves under scripted `velocity` / `angular_velocity`
    /// and transfers contact momentum to dynamic bodies without being pushed back.
    pub is_kinematic: bool,
    /// Whether this body acts as a non-solid trigger volume that records overlaps in
    /// [`PhysicsWorld::trigger_overlaps`] without impulse pushback or position separation.
    pub is_sensor: bool,
    /// Collision shape.
    pub shape: ColliderShape,
    /// Surface restitution and friction.
    pub material: PhysicsMaterial,
}

fn box_inv_inertia(half: Vec3, mass: f32) -> Vec3 {
    if !(mass > 0.0 && mass.is_finite()) {
        return Vec3::ZERO;
    }
    let hx2 = half.x * half.x;
    let hy2 = half.y * half.y;
    let hz2 = half.z * half.z;
    let k = mass / 3.0;
    let inv = |i: f32| {
        if i > 1e-8 && i.is_finite() {
            1.0 / i
        } else {
            0.0
        }
    };
    Vec3::new(
        inv(k * (hy2 + hz2)),
        inv(k * (hx2 + hz2)),
        inv(k * (hx2 + hy2)),
    )
}

fn sphere_inv_inertia(radius: f32, mass: f32) -> Vec3 {
    if !(mass > 0.0 && mass.is_finite()) {
        return Vec3::ZERO;
    }
    let i = 0.4 * mass * radius * radius;
    let inv = if i > 1e-8 && i.is_finite() {
        1.0 / i
    } else {
        0.0
    };
    Vec3::new(inv, inv, inv)
}

fn capsule_inv_inertia(radius: f32, half_height: f32, mass: f32) -> Vec3 {
    if !(mass > 0.0 && mass.is_finite()) {
        return Vec3::ZERO;
    }
    let h = half_height.max(0.0);
    let r = radius.max(1e-3);
    let vol_cyl = core::f32::consts::PI * r * r * (2.0 * h);
    let vol_sph = (4.0 / 3.0) * core::f32::consts::PI * r * r * r;
    let total = (vol_cyl + vol_sph).max(1e-8);
    let m_cyl = mass * (vol_cyl / total);
    let m_sph = mass - m_cyl;
    let i_y = 0.5 * m_cyl * r * r + 0.4 * m_sph * r * r;
    let offset = h + 0.375 * r;
    let i_xz = m_cyl * (h * h / 3.0 + 0.25 * r * r) + m_sph * (0.4 * r * r + offset * offset);
    let inv = |i: f32| {
        if i > 1e-8 && i.is_finite() {
            1.0 / i
        } else {
            0.0
        }
    };
    Vec3::new(inv(i_xz), inv(i_y), inv(i_xz))
}

impl RigidBody {
    /// Creates a dynamic sphere body.
    #[must_use]
    pub fn dynamic_sphere(position: Vec3, radius: f32, mass: f32) -> Self {
        let r = radius.max(1e-3);
        let inv_mass = if mass > 0.0 && mass.is_finite() {
            1.0 / mass
        } else {
            0.0
        };
        Self {
            position,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            angular_velocity: Vec3::ZERO,
            force: Vec3::ZERO,
            torque: Vec3::ZERO,
            inv_mass,
            inv_inertia_local: sphere_inv_inertia(r, mass),
            linear_damping: 0.02,
            angular_damping: 0.05,
            is_sleeping: false,
            sleep_timer: 0.0,
            is_kinematic: false,
            is_sensor: false,
            shape: ColliderShape::Sphere { radius: r },
            material: PhysicsMaterial::default(),
        }
    }

    /// Creates a dynamic oriented box body.
    #[must_use]
    pub fn dynamic_box(position: Vec3, half_extents: Vec3, mass: f32) -> Self {
        let h = Vec3::new(
            half_extents.x.max(1e-3),
            half_extents.y.max(1e-3),
            half_extents.z.max(1e-3),
        );
        let inv_mass = if mass > 0.0 && mass.is_finite() {
            1.0 / mass
        } else {
            0.0
        };
        Self {
            position,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            angular_velocity: Vec3::ZERO,
            force: Vec3::ZERO,
            torque: Vec3::ZERO,
            inv_mass,
            inv_inertia_local: box_inv_inertia(h, mass),
            linear_damping: 0.02,
            angular_damping: 0.05,
            is_sleeping: false,
            sleep_timer: 0.0,
            is_kinematic: false,
            is_sensor: false,
            shape: ColliderShape::Box { half_extents: h },
            material: PhysicsMaterial::default(),
        }
    }

    /// Creates a dynamic capsule body aligned along local `+Y`.
    #[must_use]
    pub fn dynamic_capsule(position: Vec3, radius: f32, half_height: f32, mass: f32) -> Self {
        let r = radius.max(1e-3);
        let hh = half_height.max(0.0);
        let inv_mass = if mass > 0.0 && mass.is_finite() {
            1.0 / mass
        } else {
            0.0
        };
        Self {
            position,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            angular_velocity: Vec3::ZERO,
            force: Vec3::ZERO,
            torque: Vec3::ZERO,
            inv_mass,
            inv_inertia_local: capsule_inv_inertia(r, hh, mass),
            linear_damping: 0.02,
            angular_damping: 0.05,
            is_sleeping: false,
            sleep_timer: 0.0,
            is_kinematic: false,
            is_sensor: false,
            shape: ColliderShape::Capsule {
                radius: r,
                half_height: hh,
            },
            material: PhysicsMaterial::default(),
        }
    }

    /// Creates a static (immovable) oriented box collider.
    #[must_use]
    pub fn static_box(position: Vec3, half_extents: Vec3) -> Self {
        let mut b = Self::dynamic_box(position, half_extents, 0.0);
        b.linear_damping = 0.0;
        b.angular_damping = 0.0;
        b
    }

    /// Creates a static (immovable) sphere collider.
    #[must_use]
    pub fn static_sphere(position: Vec3, radius: f32) -> Self {
        let mut b = Self::dynamic_sphere(position, radius, 0.0);
        b.linear_damping = 0.0;
        b.angular_damping = 0.0;
        b
    }

    /// Creates an immovable static ground plane.
    #[must_use]
    pub fn static_plane(normal: Vec3, offset: f32) -> Self {
        Self {
            position: Vec3::ZERO,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            angular_velocity: Vec3::ZERO,
            force: Vec3::ZERO,
            torque: Vec3::ZERO,
            inv_mass: 0.0,
            inv_inertia_local: Vec3::ZERO,
            linear_damping: 0.0,
            angular_damping: 0.0,
            is_sleeping: false,
            sleep_timer: 0.0,
            is_kinematic: false,
            is_sensor: false,
            shape: ColliderShape::Plane {
                normal: normal.try_normalize().unwrap_or(Vec3::Y),
                offset,
            },
            material: PhysicsMaterial::default(),
        }
    }

    /// Creates a kinematic (scripted-velocity, infinite-mass) oriented box body
    /// suitable for moving platforms, elevators, and sweeping obstacles.
    #[must_use]
    pub fn kinematic_box(position: Vec3, half_extents: Vec3) -> Self {
        let mut b = Self::static_box(position, half_extents);
        b.is_kinematic = true;
        b
    }

    /// Creates a kinematic (scripted-velocity, infinite-mass) capsule body.
    #[must_use]
    pub fn kinematic_capsule(position: Vec3, radius: f32, half_height: f32) -> Self {
        let mut b = Self::dynamic_capsule(position, radius, half_height, 0.0);
        b.linear_damping = 0.0;
        b.angular_damping = 0.0;
        b.is_kinematic = true;
        b
    }

    /// Creates a non-solid spherical trigger/sensor volume.
    #[must_use]
    pub fn sensor_sphere(position: Vec3, radius: f32) -> Self {
        let mut b = Self::static_sphere(position, radius);
        b.is_sensor = true;
        b
    }

    /// Creates a non-solid oriented box trigger/sensor volume.
    #[must_use]
    pub fn sensor_box(position: Vec3, half_extents: Vec3) -> Self {
        let mut b = Self::static_box(position, half_extents);
        b.is_sensor = true;
        b
    }

    /// Marks this body as kinematic (`inv_mass = 0`, integrated from scripted velocity).
    #[must_use]
    pub const fn with_kinematic(mut self, kinematic: bool) -> Self {
        self.is_kinematic = kinematic;
        if kinematic {
            self.inv_mass = 0.0;
            self.inv_inertia_local = Vec3::ZERO;
        }
        self
    }

    /// Marks this body as a non-solid overlap sensor/trigger.
    #[must_use]
    pub const fn with_sensor(mut self, sensor: bool) -> Self {
        self.is_sensor = sensor;
        self
    }

    /// Wakes a sleeping dynamic body.
    pub fn wake(&mut self) {
        self.is_sleeping = false;
        self.sleep_timer = 0.0;
    }

    /// Accumulates a world-space force at the center of mass.
    pub fn apply_force(&mut self, force: Vec3) {
        if self.inv_mass > 0.0 && force.is_finite() {
            self.force += force;
            self.wake();
        }
    }

    /// Accumulates a world-space force applied at `world_point`, generating torque `r x F`.
    pub fn apply_force_at_point(&mut self, force: Vec3, world_point: Vec3) {
        if self.inv_mass > 0.0 && force.is_finite() && world_point.is_finite() {
            let r = world_point - self.position;
            self.force += force;
            self.torque += r.cross(force);
            self.wake();
        }
    }

    /// Accumulates a world-space torque.
    pub fn apply_torque(&mut self, torque: Vec3) {
        if self.inv_mass > 0.0 && torque.is_finite() {
            self.torque += torque;
            self.wake();
        }
    }

    /// Applies an instantaneous linear impulse at the center of mass.
    pub fn apply_impulse(&mut self, impulse: Vec3) {
        if self.inv_mass > 0.0 && impulse.is_finite() {
            self.velocity += impulse * self.inv_mass;
            self.wake();
        }
    }

    /// Applies an instantaneous impulse at `world_point`, affecting linear and angular velocity.
    pub fn apply_impulse_at_point(&mut self, impulse: Vec3, world_point: Vec3) {
        if self.inv_mass > 0.0 && impulse.is_finite() && world_point.is_finite() {
            let r = world_point - self.position;
            self.velocity += impulse * self.inv_mass;
            let inv_i = self.world_inv_inertia();
            self.angular_velocity += inv_i.mul_vec3(r.cross(impulse));
            self.wake();
        }
    }

    /// Adds gravity, forces and damping of `dt` seconds to the velocity.
    fn accelerate(&mut self, gravity: Vec3, dt: f32) {
        if self.is_kinematic || self.inv_mass <= 0.0 || self.is_sleeping {
            return;
        }
        let linear = gravity + self.force * self.inv_mass;
        let angular = self.world_inv_inertia().mul_vec3(self.torque);
        self.velocity += linear * dt;
        self.angular_velocity += angular * dt;
        self.velocity *= (1.0 - self.linear_damping * dt).clamp(0.0, 1.0);
        self.angular_velocity *= (1.0 - self.angular_damping * dt).clamp(0.0, 1.0);
    }

    /// Moves and turns the body for `dt` seconds.
    fn advance(&mut self, dt: f32) {
        if self.is_kinematic {
            if self.velocity.is_finite() {
                self.position += self.velocity * dt;
            }
        } else if self.inv_mass <= 0.0 || self.is_sleeping {
            return;
        } else {
            self.position += self.velocity * dt;
        }
        self.turn(self.angular_velocity, dt);
    }

    /// Smallest distance from the middle to the surface. Planes and meshes have none.
    fn thickness(&self) -> f32 {
        match self.shape {
            ColliderShape::Sphere { radius } | ColliderShape::Capsule { radius, .. } => radius,
            ColliderShape::Box { half_extents: h } => h.x.min(h.y).min(h.z),
            ColliderShape::Plane { .. } | ColliderShape::Mesh(_) => f32::INFINITY,
        }
    }

    /// Turns the body with an angular velocity for `dt` seconds.
    fn turn(&mut self, velocity: Vec3, dt: f32) {
        if !(velocity.length_squared() > 1e-12 && velocity.is_finite()) {
            return;
        }
        let q = self.rotation;
        let dq = Quat::new(0.0, velocity.x, velocity.y, velocity.z) * q;
        let half_dt = 0.5 * dt;
        let next = Quat::new(
            q.w + dq.w * half_dt,
            q.x + dq.x * half_dt,
            q.y + dq.y * half_dt,
            q.z + dq.z * half_dt,
        );
        if let Some(unit) = next.try_normalize() {
            self.rotation = unit;
        }
    }

    /// Computes the world-space inverse inertia tensor `R * diag(inv_inertia_local) * R^T`.
    #[must_use]
    pub fn world_inv_inertia(&self) -> Mat3 {
        if self.inv_mass == 0.0 {
            return Mat3::ZERO;
        }
        let r = Mat3::from_quat(self.rotation).unwrap_or(Mat3::IDENTITY);
        let d = Mat3::from_scale(
            self.inv_inertia_local.x,
            self.inv_inertia_local.y,
            self.inv_inertia_local.z,
        );
        r.mul_mat3(&d).mul_mat3(&r.transpose())
    }

    /// Computes a tight world-space AABB for finite colliders (`None` for infinite planes, and
    /// for meshes, whose triangles only the world knows).
    #[must_use]
    pub fn world_aabb(&self) -> Option<Aabb> {
        match self.shape {
            ColliderShape::Sphere { radius } => {
                let r = Vec3::new(radius, radius, radius);
                Aabb::new(self.position - r, self.position + r)
            }
            ColliderShape::Box { half_extents } => {
                let axes = collision::body_axes(self);
                let ex = axes[0].x.abs() * half_extents.x
                    + axes[1].x.abs() * half_extents.y
                    + axes[2].x.abs() * half_extents.z;
                let ey = axes[0].y.abs() * half_extents.x
                    + axes[1].y.abs() * half_extents.y
                    + axes[2].y.abs() * half_extents.z;
                let ez = axes[0].z.abs() * half_extents.x
                    + axes[1].z.abs() * half_extents.y
                    + axes[2].z.abs() * half_extents.z;
                let e = Vec3::new(ex, ey, ez);
                Aabb::new(self.position - e, self.position + e)
            }
            ColliderShape::Capsule {
                radius,
                half_height,
            } => {
                let (p0, p1) = collision::capsule_segment(self, half_height);
                let r = Vec3::new(radius, radius, radius);
                Aabb::new(p0.min(p1) - r, p0.max(p1) + r)
            }
            ColliderShape::Plane { .. } | ColliderShape::Mesh(_) => None,
        }
    }
}

/// Narrowphase contact manifold between two bodies (`a` and `b`).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ContactManifold {
    /// First body index.
    pub body_a: BodyId,
    /// Second body index.
    pub body_b: BodyId,
    /// Unit contact normal pointing from `body_a` toward `body_b`.
    pub normal: Vec3,
    /// Positive penetration depth.
    pub penetration: f32,
    /// World-space contact point.
    pub point: Vec3,
}

/// Finds pairs of bodies whose boxes overlap, with a tree that is built for each query.
///
/// The cost grows with the number of bodies and overlaps. How large the bodies are, how far
/// apart they lie and whether they form clusters matters little.
#[derive(Clone, Debug, Default)]
pub struct Broadphase {
    boxes: Vec<(BodyId, Aabb)>,
}

impl Broadphase {
    /// Removes all bodies.
    pub fn clear(&mut self) {
        self.boxes.clear();
    }

    /// Adds a body with its world bounds.
    pub fn insert(&mut self, id: BodyId, bounds: Aabb) {
        self.boxes.push((id, bounds));
    }

    /// Returns every overlapping pair once, ordered by ID with the smaller one first.
    #[must_use]
    pub fn candidate_pairs(&self) -> Vec<(BodyId, BodyId)> {
        let tree = BoundsBvh::new(self.boxes.iter().map(|b| b.1).enumerate());
        let mut pairs = Vec::new();
        tree.pairs(|i, j| {
            let ((a, one), (b, two)) = (self.boxes[i], self.boxes[j]);
            if one.touches(two) {
                pairs.push((a.min(b), a.max(b)));
            }
        });
        pairs.sort_unstable();
        pairs
    }

    /// Same ordered pairs as the public query, but only those eligible for the
    /// world's solid-contact / sensor narrowphase. Group masks prune dormant
    /// and static-static subtrees before pair enumeration.
    fn world_pairs(&self, bodies: &[RigidBody]) -> Vec<(BodyId, BodyId)> {
        const SOLID: u64 = 1;
        const MOVABLE: u64 = 2;
        const SENSOR: u64 = 4;
        let tree = BoundsBvh::new(self.boxes.iter().map(|b| b.1).enumerate());
        let mut pairs = Vec::new();
        tree.pairs_with_groups(
            |index| {
                let body = &bodies[self.boxes[index].0.0];
                if body.is_sensor {
                    // A sensor may trigger only a movable *solid*, even a sleeping one.
                    return (SENSOR, MOVABLE);
                }
                let movable = if body.inv_mass > 0.0 || body.is_kinematic {
                    MOVABLE
                } else {
                    0
                };
                // An active solid accepts all solids; inactive ones accept
                // none here, but can be accepted by an active partner.
                (SOLID | movable, if solid_active(body) { SOLID } else { 0 })
            },
            |i, j| {
                let ((a, one), (b, two)) = (self.boxes[i], self.boxes[j]);
                if one.touches(two) {
                    pairs.push((a.min(b), a.max(b)));
                }
            },
        );
        pairs.sort_unstable();
        pairs
    }
}

fn solid_active(body: &RigidBody) -> bool {
    (body.inv_mass != 0.0 || body.is_kinematic) && !body.is_sleeping
}

/// Deterministic 6-DOF 3D rigid-body physics world.
#[derive(Clone, Debug)]
pub struct PhysicsWorld {
    /// Constant gravity acceleration (default `(0, -9.81, 0)`).
    pub gravity: Vec3,
    /// Solver velocity iterations per step.
    pub solver_iterations: usize,
    /// Enable velocity/angular sleeping for resting bodies. Dynamic bodies
    /// touching moving solid kinematics stay awake while driven.
    pub sleep_enabled: bool,
    /// Linear speed threshold below which a body accumulates sleep time.
    pub sleep_linear_threshold: f32,
    /// Angular speed threshold below which a body accumulates sleep time.
    pub sleep_angular_threshold: f32,
    /// Seconds spent below thresholds before entering sleep.
    pub sleep_time_threshold: f32,
    accumulator: f64,
    bodies: Vec<RigidBody>,
    joints: Vec<Option<(Joint, joint::Impulse)>>,
    meshes: Vec<Arc<mesh::TriangleMesh>>,
    broadphase: Broadphase,
    last_contacts: Vec<ContactManifold>,
    trigger_overlaps: Vec<(BodyId, BodyId)>,
}

impl Default for PhysicsWorld {
    fn default() -> Self {
        Self::new(Vec3::new(0.0, -9.81, 0.0))
    }
}

impl PhysicsWorld {
    /// Creates a new physics world with `gravity`.
    #[must_use]
    pub fn new(gravity: Vec3) -> Self {
        Self {
            gravity,
            solver_iterations: 10,
            sleep_enabled: true,
            sleep_linear_threshold: 0.08,
            sleep_angular_threshold: 0.12,
            sleep_time_threshold: 0.5,
            accumulator: 0.0,
            bodies: Vec::new(),
            joints: Vec::new(),
            meshes: Vec::new(),
            broadphase: Broadphase::default(),
            last_contacts: Vec::new(),
            trigger_overlaps: Vec::new(),
        }
    }

    /// Adds a body and returns its [`BodyId`].
    pub fn add_body(&mut self, body: RigidBody) -> BodyId {
        let id = BodyId(self.bodies.len());
        self.bodies.push(body);
        id
    }

    /// Adds a triangle mesh as fixed ground or walls for spheres, boxes and capsules.
    ///
    /// Only the front of the triangles is solid, where they turn counter-clockwise. Bodies
    /// slide over edges between faces that share their corner positions. If a free dynamic
    /// body's center travels at least its smallest half-extent, the step also tests
    /// fast translation against fixed, solid mesh fronts: spheres sweep their full
    /// radius (including exposed edges and corners); boxes and capsules test their
    /// center path. It stops at the first crossing and hands contact response to
    /// the usual solver. Sphere impacts retain the analytic finite-feature contact
    /// even if the rounded end pose misses it; approaching front-side initial
    /// overlaps can be resolved at time zero. Rotation-only hits, jointed bodies and moving meshes still
    /// use discrete contacts. Use shorter fixed steps for those cases and for
    /// accurate motion during the remainder of an impact step.
    /// Lines, points and meshes without area are errors.
    ///
    /// ```
    /// use tria_geometry::MeshData;
    /// use tria_math::{Quat, Vec3};
    /// use tria_physics::{PhysicsWorld, RigidBody};
    /// let mut world = PhysicsWorld::default();
    /// let crate_mesh = MeshData::cuboid(2.0, 1.0, 2.0)?;
    /// world.add_static_mesh(&crate_mesh, Vec3::ZERO, Quat::IDENTITY)?;
    /// let ball = world.add_body(RigidBody::dynamic_sphere(Vec3::Y * 2.0, 0.25, 1.0));
    /// for _ in 0..300 {
    ///     world.step(1.0 / 60.0);
    /// }
    /// assert!((world.body(ball).unwrap().position.y - 0.75).abs() < 0.02);
    /// # Ok::<(), tria_geometry::MeshError>(())
    /// ```
    pub fn add_static_mesh(
        &mut self,
        mesh: &MeshData,
        position: Vec3,
        rotation: Quat,
    ) -> Result<BodyId, MeshError> {
        if mesh.topology() != Topology::TriangleList {
            return Err(MeshError::InvalidIndexCount);
        }
        let mesh = mesh::TriangleMesh::new(mesh).ok_or(MeshError::InvalidPrimitive)?;
        self.meshes.push(Arc::new(mesh));
        let mut body = RigidBody::static_sphere(position, 1.0);
        body.rotation = rotation;
        body.shape = ColliderShape::Mesh(MeshId(self.meshes.len() - 1));
        Ok(self.add_body(body))
    }

    /// Returns a reference to a body by ID.
    #[must_use]
    pub fn body(&self, id: BodyId) -> Option<&RigidBody> {
        self.bodies.get(id.0)
    }

    /// Returns a mutable reference to a body by ID.
    pub fn body_mut(&mut self, id: BodyId) -> Option<&mut RigidBody> {
        self.bodies.get_mut(id.0)
    }

    /// Returns all bodies in the world.
    #[must_use]
    pub fn bodies(&self) -> &[RigidBody] {
        &self.bodies
    }

    /// Adds a joint. Joined bodies do not collide with each other.
    ///
    /// The shorthands [`Self::join_ball`], [`Self::join_hinge`] and [`Self::join_distance`]
    /// take points and axes in world space.
    pub fn add_joint(&mut self, joint: Joint) -> Result<JointId, JointError> {
        joint.validate(self.bodies.len())?;
        self.joints.push(Some((joint, joint::Impulse::default())));
        for id in [joint.body_a, joint.body_b] {
            self.bodies[id.0].wake();
        }
        Ok(JointId(self.joints.len() - 1))
    }

    /// Joins two bodies in their present pose with a ball joint at a world-space point.
    ///
    /// ```
    /// use tria_math::Vec3;
    /// use tria_physics::{PhysicsWorld, RigidBody};
    /// let mut world = PhysicsWorld::default();
    /// let hook = world.add_body(RigidBody::static_sphere(Vec3::ZERO, 0.1));
    /// let bob = world.add_body(RigidBody::dynamic_sphere(Vec3::X, 0.1, 1.0));
    /// world.join_ball(hook, bob, Vec3::ZERO)?;
    /// for _ in 0..600 {
    ///     world.step(1.0 / 60.0);
    ///     assert!((world.body(bob).unwrap().position.length() - 1.0).abs() < 1e-3);
    /// }
    /// # Ok::<(), tria_physics::JointError>(())
    /// ```
    pub fn join_ball(&mut self, a: BodyId, b: BodyId, at: Vec3) -> Result<JointId, JointError> {
        self.add_joint(Joint {
            body_a: a,
            body_b: b,
            kind: JointKind::Ball {
                anchor_a: self.local(a, at)?,
                anchor_b: self.local(b, at)?,
            },
        })
    }

    /// Joins two bodies in their present pose with a hinge through a world-space point. They
    /// turn against each other around `axis` only.
    pub fn join_hinge(
        &mut self,
        a: BodyId,
        b: BodyId,
        at: Vec3,
        axis: Vec3,
    ) -> Result<JointId, JointError> {
        let (anchor_a, anchor_b) = (self.local(a, at)?, self.local(b, at)?);
        let axis = axis.try_normalize().ok_or(JointError::InvalidFrame)?;
        let direction = |id: BodyId| {
            let body = self.body(id).ok_or(JointError::MissingBody(id))?;
            // A direction is independent of translation. Adding it to a
            // distant world-space point can round it away entirely.
            collision::unturned(body)
                .rotate_vec3(axis)
                .and_then(Vec3::try_normalize)
                .ok_or(JointError::InvalidFrame)
        };
        self.add_joint(Joint {
            body_a: a,
            body_b: b,
            kind: JointKind::Hinge {
                anchor_a,
                anchor_b,
                axis_a: direction(a)?,
                axis_b: direction(b)?,
            },
        })
    }

    /// Keeps the present distance between a world-space point on each body, like a rod.
    pub fn join_distance(
        &mut self,
        a: BodyId,
        b: BodyId,
        at_a: Vec3,
        at_b: Vec3,
    ) -> Result<JointId, JointError> {
        self.add_joint(Joint {
            body_a: a,
            body_b: b,
            kind: JointKind::Distance {
                anchor_a: self.local(a, at_a)?,
                anchor_b: self.local(b, at_b)?,
                length: at_a.distance(at_b),
            },
        })
    }

    /// Returns a joint by ID, or `None` after it was removed.
    #[must_use]
    pub fn joint(&self, id: JointId) -> Option<&Joint> {
        self.joints.get(id.0)?.as_ref().map(|(joint, _)| joint)
    }

    /// Removes a joint and wakes its bodies. Other IDs stay valid.
    pub fn remove_joint(&mut self, id: JointId) -> Option<Joint> {
        let (joint, _) = self.joints.get_mut(id.0)?.take()?;
        for id in [joint.body_a, joint.body_b] {
            self.bodies[id.0].wake();
        }
        Some(joint)
    }

    /// A world-space point in the space of a body.
    fn local(&self, id: BodyId, at: Vec3) -> Result<Vec3, JointError> {
        let body = self.body(id).ok_or(JointError::MissingBody(id))?;
        collision::unturned(body)
            .rotate_vec3(at - body.position)
            .ok_or(JointError::InvalidFrame)
    }

    /// Whether each body has a joint, or nothing in a world without joints.
    fn joined_bodies(&self) -> Vec<bool> {
        let mut joined = Vec::new();
        for (joint, _) in self.joints.iter().flatten() {
            joined.resize(self.bodies.len(), false);
            joined[joint.body_a.0] = true;
            joined[joint.body_b.0] = true;
        }
        joined
    }

    /// The first body of the group that joints hold together, for each body. A body that does
    /// not move joins nothing.
    fn joined_groups(&self) -> Vec<usize> {
        let mut group: Vec<usize> = (0..self.bodies.len()).collect();
        fn root(group: &mut [usize], mut i: usize) -> usize {
            while group[i] != i {
                group[i] = group[group[i]];
                i = group[i];
            }
            i
        }
        for (joint, _) in self.joints.iter().flatten() {
            let (a, b) = (joint.body_a.0, joint.body_b.0);
            if self.bodies[a].inv_mass > 0.0 && self.bodies[b].inv_mass > 0.0 {
                let (a, b) = (root(&mut group, a), root(&mut group, b));
                group[a.max(b)] = a.min(b);
            }
        }
        (0..group.len()).map(|i| root(&mut group, i)).collect()
    }

    /// Lets joined bodies fall asleep together only, since a sleeping one would hold the rest.
    fn share_sleep_timers(&mut self, group: &[usize]) {
        let moves = |body: &RigidBody| body.inv_mass > 0.0;
        let pulls = |body: &RigidBody| {
            body.is_kinematic && (body.velocity, body.angular_velocity) != (Vec3::ZERO, Vec3::ZERO)
        };
        for (joint, _) in self.joints.iter().flatten() {
            let (a, b) = (joint.body_a.0, joint.body_b.0);
            if pulls(&self.bodies[a]) || pulls(&self.bodies[b]) {
                self.bodies[a].wake();
                self.bodies[b].wake();
            }
        }
        let mut least = vec![f32::INFINITY; self.bodies.len()];
        for (i, body) in self.bodies.iter().enumerate().filter(|(_, b)| moves(b)) {
            let r = group[i];
            least[r] = least[r].min(body.sleep_timer);
        }
        for i in 0..self.bodies.len() {
            let shared = least[group[i]];
            let body = &mut self.bodies[i];
            if moves(body) && shared < body.sleep_timer {
                body.sleep_timer = shared;
                body.is_sleeping &= shared >= self.sleep_time_threshold;
            }
        }
    }

    /// Contacts generated during the most recent [`Self::step`].
    #[must_use]
    pub fn last_contacts(&self) -> &[ContactManifold] {
        &self.last_contacts
    }

    /// Non-solid sensor/trigger body pairs overlapping during the most recent [`Self::step`].
    #[must_use]
    pub fn trigger_overlaps(&self) -> &[(BodyId, BodyId)] {
        &self.trigger_overlaps
    }

    /// Remaining sub-frame time held by the fixed-timestep accumulator.
    #[must_use]
    pub const fn accumulator(&self) -> f32 {
        self.accumulator as f32
    }

    /// Advances the simulation using a deterministic fixed-timestep accumulator.
    ///
    /// The supplied f32 time intervals are interpreted as their represented
    /// values and accumulated in f64. A substep is taken only when a full
    /// interval is available. Excess time beyond the substep cap is discarded.
    ///
    /// Returns the number of fixed substeps executed (bounded by `max_substeps`).
    pub fn step_fixed(&mut self, frame_dt: f32, fixed_dt: f32, max_substeps: usize) -> usize {
        if !frame_dt.is_finite()
            || !fixed_dt.is_finite()
            || frame_dt <= 0.0
            || fixed_dt <= 0.0
            || max_substeps == 0
        {
            return 0;
        }
        let interval = f64::from(fixed_dt);
        let max_accum = interval * max_substeps as f64;
        self.accumulator = (self.accumulator + f64::from(frame_dt)).min(max_accum);
        let mut steps = 0;
        while self.accumulator >= interval && steps < max_substeps {
            self.step(fixed_dt);
            self.accumulator -= interval;
            steps += 1;
        }
        steps
    }

    /// Casts a ray against all non-sensor colliders in deterministic [`BodyId`] order,
    /// returning the closest hit. For a volumetric shape containing the origin,
    /// the distance is zero and the normal is a representative outward direction.
    /// Meshes and planes report surface intersection from either side.
    #[must_use]
    pub fn raycast(&self, origin: Vec3, dir: Vec3, max_dist: f32) -> Option<RaycastHit> {
        if !origin.is_finite() || !max_dist.is_finite() || max_dist < 0.0 {
            return None;
        }
        let unit_dir = dir.try_normalize()?;
        let mut best: Option<RaycastHit> = None;
        for (i, body) in self.bodies.iter().enumerate() {
            if body.is_sensor {
                continue;
            }
            let limit = best.map_or(max_dist, |h| h.distance);
            if let Some(hit) =
                collision::raycast_body(BodyId(i), body, &self.meshes, origin, unit_dir, limit)
                && best.is_none_or(|b| hit.distance < b.distance)
            {
                best = Some(hit);
            }
        }
        best
    }

    /// Recover crossings that an end-pose AABB would miss. Only gather static mesh
    /// transforms if a dynamic body actually traveled far enough to need the test.
    fn stop_mesh_crossings(&mut self, moving: &[(usize, Vec3)]) -> Vec<ContactManifold> {
        if moving.is_empty() {
            return Vec::new();
        }
        let surfaces: Vec<_> = self
            .bodies
            .iter()
            .enumerate()
            .filter_map(|(i, floor)| {
                let ColliderShape::Mesh(id) = floor.shape else {
                    return None;
                };
                if floor.is_sensor || floor.is_kinematic || floor.inv_mass != 0.0 {
                    return None;
                }
                Some((
                    BodyId(i),
                    self.meshes.get(id.0)?,
                    floor.position,
                    floor.rotation,
                    collision::unturned(floor),
                ))
            })
            .collect();
        let mut contacts = Vec::new();
        for &(i, start) in moving {
            let body = &mut self.bodies[i];
            let delta = Wide::from(body.position) - Wide::from(start);
            let length = delta.length();
            let Some(direction) = delta.unit().map(Wide::narrow) else {
                continue;
            };
            let mut limit = length;
            let radius = match body.shape {
                ColliderShape::Sphere { radius } => Some(radius),
                _ => None,
            };
            let mut hit = None;
            for &(id, mesh, origin, rotation, inverse) in &surfaces {
                let Some(from) = inverse.rotate_vec3(start - origin) else {
                    continue;
                };
                let Some(along) = inverse.rotate_vec3(direction) else {
                    continue;
                };
                // For boxes/capsules, or as overlap recovery when a sphere
                // has no volume hit, retain the documented center-ray fallback.
                if let Some(sweep) = radius.and_then(|r| mesh.sphere_hit(from, along, limit, r)) {
                    if (hit.is_none() || sweep.distance < limit)
                        && let Some(normal) = rotation.rotate_vec3(sweep.touch.normal)
                        && let Some(point) = rotation.rotate_vec3(sweep.touch.point)
                    {
                        limit = sweep.distance;
                        hit = Some((id, normal, Some((origin + point, sweep.touch.depth))));
                    }
                } else if let Some((distance, normal)) = mesh.front_hit(from, along, limit as f32)
                    && (hit.is_none() || f64::from(distance) < limit)
                    && let Some(normal) = rotation.rotate_vec3(normal)
                {
                    limit = f64::from(distance);
                    hit = Some((id, normal, None));
                }
            }
            if let Some((solid, normal, touch)) = hit {
                let offset = if let Some((point, depth)) = touch {
                    // Resolve a starting overlap to a shallow contact; for an
                    // entry retain the analytic feature even when the world
                    // pose rounds *outside* a millimetre-sized contact.
                    let pad = (body.thickness() * 0.05).min(0.002);
                    let dynamic = BodyId(i);
                    contacts.push(ContactManifold {
                        body_a: solid.min(dynamic),
                        body_b: solid.max(dynamic),
                        normal: if solid < dynamic { normal } else { -normal },
                        penetration: pad,
                        point,
                    });
                    depth - pad
                } else {
                    body.thickness() * 0.5
                };
                body.position = (Wide::from(start)
                    + Wide::from(direction) * limit
                    + Wide::from(normal) * f64::from(offset))
                .narrow();
            }
        }
        contacts
    }

    /// Advances the simulation deterministically by `dt` seconds.
    pub fn step(&mut self, dt: f32) {
        if !dt.is_finite() || dt <= 0.0 {
            return;
        }

        // 1. Integrate forces, torques, linear/angular velocities, positions, and quaternions.
        // Joined bodies take smaller steps together with their joints.
        let joined = self.joined_bodies();
        let is_joined = |i: usize| joined.get(i).copied().unwrap_or(false);
        let mut moving = Vec::new();
        for (i, b) in self.bodies.iter_mut().enumerate() {
            if !is_joined(i) {
                let start = b.position;
                b.accelerate(self.gravity, dt);
                b.advance(dt);
                if !self.meshes.is_empty()
                    && b.inv_mass > 0.0
                    && !b.is_sleeping
                    && !b.is_sensor
                    && !b.is_kinematic
                {
                    let radius = b.thickness();
                    if radius > 0.0 && (b.position - start).length_squared() >= radius * radius {
                        moving.push((i, start));
                    }
                }
            }
        }
        let swept_contacts = self.stop_mesh_crossings(&moving);
        let joints: Vec<&Joint> = self.joints.iter().flatten().map(|(j, _)| j).collect();
        let ease = joint::ease(&self.bodies, &joints);
        let mut groups = Vec::new();
        if !joined.is_empty() {
            groups = self.joined_groups();
            let mut brake = joint::Brake::new(&self.bodies, &joints, &groups, &ease);
            let part = dt / joint::SUBSTEPS as f32;
            for _ in 0..joint::SUBSTEPS {
                let each = |bodies: &mut [RigidBody], run: &dyn Fn(&mut RigidBody)| {
                    let own = bodies.iter_mut().enumerate().filter(|(i, _)| is_joined(*i));
                    own.for_each(|(_, b)| run(b));
                };
                each(&mut self.bodies, &|b| b.accelerate(self.gravity, part));
                brake.start(&self.bodies);
                for (joint, impulse) in self.joints.iter_mut().flatten() {
                    joint::warm_start(&mut self.bodies, joint, &ease, impulse);
                }
                for (joint, impulse) in self.joints.iter_mut().flatten() {
                    joint::solve_velocity(&mut self.bodies, joint, &ease, impulse);
                }
                brake.stop(&mut self.bodies);
                each(&mut self.bodies, &|b| b.advance(part));
                for (joint, _) in self.joints.iter().flatten() {
                    joint::solve_position(&mut self.bodies, joint, &ease);
                }
            }
        }
        for b in &mut self.bodies {
            b.force = Vec3::ZERO;
            b.torque = Vec3::ZERO;
        }

        // 2. Broadphase.
        self.broadphase.clear();
        let mut all_active_solids = true;
        let mut planes = Vec::new();
        for (i, b) in self.bodies.iter().enumerate() {
            let id = BodyId(i);
            let mesh = match b.shape {
                ColliderShape::Mesh(id) => self.meshes.get(id.0),
                _ => None,
            };
            let bounds = mesh.map_or_else(|| b.world_aabb(), |mesh| collision::mesh_aabb(b, mesh));
            if let Some(aabb) = bounds {
                self.broadphase.insert(id, aabb);
                all_active_solids &= !b.is_sensor && solid_active(b);
            } else if matches!(b.shape, ColliderShape::Plane { .. }) {
                planes.push(id);
            }
        }

        // No role-mask overhead in an entirely active solid scene, and no
        // extra body-array scan to decide this.
        let mut pairs = if all_active_solids {
            self.broadphase.candidate_pairs()
        } else {
            self.broadphase.world_pairs(&self.bodies)
        };
        for &plane_id in &planes {
            for (i, body) in self.bodies.iter().enumerate() {
                let id = BodyId(i);
                if id != plane_id && body.inv_mass > 0.0 {
                    pairs.push((id, plane_id));
                }
            }
        }

        if !joined.is_empty() {
            let mut held: Vec<(BodyId, BodyId)> = self
                .joints
                .iter()
                .flatten()
                .map(|(j, _)| (j.body_a.min(j.body_b), j.body_a.max(j.body_b)))
                .collect();
            held.sort_unstable();
            pairs.retain(|&(a, b)| held.binary_search(&(a.min(b), a.max(b))).is_err());
        }

        // 3. Narrowphase (separate sensor triggers from solid contacts; keep kinematic pairs active).
        self.last_contacts.clear();
        self.trigger_overlaps.clear();
        let mut sensor_probe = Vec::new();
        for (a, b) in pairs {
            let ba = &self.bodies[a.0];
            let bb = &self.bodies[b.0];
            if ba.is_sensor || bb.is_sensor {
                if ba.is_sensor && bb.is_sensor {
                    continue;
                }
                let other_movable = if ba.is_sensor {
                    bb.inv_mass > 0.0 || bb.is_kinematic
                } else {
                    ba.inv_mass > 0.0 || ba.is_kinematic
                };
                if !other_movable {
                    continue;
                }
                sensor_probe.clear();
                collision::collide_pair(a, ba, b, bb, &self.meshes, &mut sensor_probe);
                if !sensor_probe.is_empty() {
                    self.trigger_overlaps.push((a, b));
                }
                continue;
            }
            if !solid_active(ba) && !solid_active(bb) {
                continue;
            }
            collision::collide_pair(a, ba, b, bb, &self.meshes, &mut self.last_contacts);
        }

        // Replace a redundant discrete approximation of the same swept feature,
        // or preserve the analytic contact if the end-pose broadphase/narrowphase
        // missed it. Other manifold directions remain active.
        for swept in swept_contacts {
            let same = |c: &ContactManifold| {
                (c.body_a, c.body_b) == (swept.body_a, swept.body_b)
                    && c.normal.dot(swept.normal) > 0.999
            };
            let mut placed = false;
            self.last_contacts.retain_mut(|contact| {
                if !same(contact) {
                    return true;
                }
                if placed {
                    return false;
                }
                *contact = swept;
                placed = true;
                true
            });
            if !placed {
                let index = self
                    .last_contacts
                    .iter()
                    .position(|c| (c.body_a, c.body_b) > (swept.body_a, swept.body_b))
                    .unwrap_or(self.last_contacts.len());
                self.last_contacts.insert(index, swept);
            }
        }

        // Wake sleeping dynamic bodies hit by energetic awake bodies. A
        // commanded kinematic motion is different: even an arbitrarily slow
        // lift, conveyor or rotating platform must be able to move its load.
        // Sensors are absent from this contact list.
        let wake_lin_sq = self.sleep_linear_threshold * self.sleep_linear_threshold * 4.0;
        let wake_ang_sq = self.sleep_angular_threshold * self.sleep_angular_threshold * 4.0;
        let energetic = |body: &RigidBody| {
            (body.inv_mass > 0.0 || body.is_kinematic)
                && !body.is_sleeping
                && (body.velocity.length_squared() > wake_lin_sq
                    || body.angular_velocity.length_squared() > wake_ang_sq)
        };
        let driven = |body: &RigidBody| {
            body.is_kinematic
                && ((body.velocity.is_finite() && body.velocity != Vec3::ZERO)
                    || (body.angular_velocity.is_finite() && body.angular_velocity != Vec3::ZERO))
        };
        // Allocate drive flags only if there actually is moving kinematic
        // contact with a dynamic body in this step.
        let mut kinematic_driven = Vec::new();
        for c in &self.last_contacts {
            let (a, b) = (c.body_a.0, c.body_b.0);
            let active = [energetic(&self.bodies[a]), energetic(&self.bodies[b])];
            let driving = [driven(&self.bodies[a]), driven(&self.bodies[b])];
            for (i, target) in [b, a].into_iter().enumerate() {
                let dynamic = self.bodies[target].inv_mass > 0.0;
                if !dynamic {
                    continue;
                }
                if driving[i] {
                    if kinematic_driven.is_empty() {
                        kinematic_driven.resize(self.bodies.len(), false);
                    }
                    if !kinematic_driven[target] {
                        kinematic_driven[target] = true;
                        self.bodies[target].wake();
                    }
                } else if active[i] && self.bodies[target].is_sleeping {
                    self.bodies[target].wake();
                }
            }
        }
        // A joint-connected dynamic island must answer the first driven
        // contact together, not leave sleeping links immovable until the next
        // step. The existing group map excludes unrelated fixed anchors.
        if !kinematic_driven.is_empty() && !groups.is_empty() {
            let mut driven_groups = vec![false; self.bodies.len()];
            for (i, &driven) in kinematic_driven.iter().enumerate() {
                driven_groups[groups[i]] |= driven;
            }
            for (i, &group) in groups.iter().enumerate() {
                if driven_groups[group] && self.bodies[i].inv_mass > 0.0 && !kinematic_driven[i] {
                    kinematic_driven[i] = true;
                    self.bodies[i].wake();
                }
            }
        }

        // Precompute inverse inertia tensors, tangent bases, and restitution biases per contact
        // (Box2D sequential-impulse rule: evaluate restitution target velocity once before iterating).
        let inv_inertias: Vec<Mat3> = self
            .bodies
            .iter()
            .zip(&ease)
            .map(|(body, ease)| ease.inv_inertia(body))
            .collect();
        let mut accum_normal = vec![0.0_f32; self.last_contacts.len()];
        let mut accum_t1 = vec![0.0_f32; self.last_contacts.len()];
        let mut accum_t2 = vec![0.0_f32; self.last_contacts.len()];
        let tangents: Vec<(Vec3, Vec3)> = self
            .last_contacts
            .iter()
            .map(|c| orthonormal_basis(c.normal))
            .collect();
        let friction_data: Vec<_> = self
            .last_contacts
            .iter()
            .zip(&tangents)
            .map(|(c, &(t1, t2))| {
                let (ia, ib) = (c.body_a.0, c.body_b.0);
                let fa = self.bodies[ia].material.friction;
                let fb = self.bodies[ib].material.friction;
                let mu = if fa.is_finite() && fb.is_finite() && fa >= 0.0 && fb >= 0.0 {
                    (f64::from(fa) * f64::from(fb)).sqrt()
                } else {
                    0.0
                };
                if mu == 0.0 {
                    return (None, mu);
                }
                let (ra, rb) = collision::contact_arms(c, &self.bodies);
                let inv_mass = |i: usize| {
                    if self.bodies[i].is_sleeping {
                        0.0
                    } else {
                        self.bodies[i].inv_mass * ease[i].mass
                    }
                };
                let inv_i = |i: usize| {
                    if self.bodies[i].is_sleeping {
                        Mat3::ZERO
                    } else {
                        inv_inertias[i]
                    }
                };
                let (ma, mb) = (inv_mass(ia), inv_mass(ib));
                let (inertia_a, inertia_b) = (inv_i(ia), inv_i(ib));
                let response = |t: Vec3| {
                    t * (ma + mb)
                        + inertia_a.mul_vec3(ra.cross(t)).cross(ra)
                        + inertia_b.mul_vec3(rb.cross(t)).cross(rb)
                };
                let (r1, r2) = (response(t1), response(t2));
                let mass = [r1.dot(t1), (r1.dot(t2) + r2.dot(t1)) * 0.5, r2.dot(t2)];
                (friction::TangentialMass::new(mass), mu)
            })
            .collect();
        let rest_bias: Vec<f32> = self
            .last_contacts
            .iter()
            .map(|c| {
                let ia = c.body_a.0;
                let ib = c.body_b.0;
                let (ra, rb) = collision::contact_arms(c, &self.bodies);
                let va = self.bodies[ia].velocity + self.bodies[ia].angular_velocity.cross(ra);
                let vb = self.bodies[ib].velocity + self.bodies[ib].angular_velocity.cross(rb);
                let vn = (vb - va).dot(c.normal);
                if -vn > 1.0 {
                    let e = self.bodies[ia]
                        .material
                        .restitution
                        .min(self.bodies[ib].material.restitution);
                    -e * vn
                } else {
                    0.0
                }
            })
            .collect();

        // 4. Accumulated sequential impulse solver with angular impulses (r x J).
        for _ in 0..self.solver_iterations.max(1) {
            for (ci, c) in self.last_contacts.iter().enumerate() {
                let ia = c.body_a.0;
                let ib = c.body_b.0;
                let inv_ma = if self.bodies[ia].is_sleeping {
                    0.0
                } else {
                    self.bodies[ia].inv_mass * ease[ia].mass
                };
                let inv_mb = if self.bodies[ib].is_sleeping {
                    0.0
                } else {
                    self.bodies[ib].inv_mass * ease[ib].mass
                };
                if inv_ma + inv_mb <= 0.0 {
                    continue;
                }
                let inv_ia = if self.bodies[ia].is_sleeping {
                    Mat3::ZERO
                } else {
                    inv_inertias[ia]
                };
                let inv_ib = if self.bodies[ib].is_sleeping {
                    Mat3::ZERO
                } else {
                    inv_inertias[ib]
                };

                let (ra, rb) = collision::contact_arms(c, &self.bodies);
                let va = self.bodies[ia].velocity + self.bodies[ia].angular_velocity.cross(ra);
                let vb = self.bodies[ib].velocity + self.bodies[ib].angular_velocity.cross(rb);
                let rv = vb - va;

                let vel_n = rv.dot(c.normal);
                let rn_a = ra.cross(c.normal);
                let rn_b = rb.cross(c.normal);
                let k_n = inv_ma
                    + inv_mb
                    + inv_ia.mul_vec3(rn_a).cross(ra).dot(c.normal)
                    + inv_ib.mul_vec3(rn_b).cross(rb).dot(c.normal);
                if k_n > 1e-8 {
                    let delta_j = (rest_bias[ci] - vel_n) / k_n;
                    let new_j = (accum_normal[ci] + delta_j).max(0.0);
                    let applied_j = new_j - accum_normal[ci];
                    accum_normal[ci] = new_j;
                    let impulse = c.normal * applied_j;

                    self.bodies[ia].velocity -= impulse * inv_ma;
                    self.bodies[ia].angular_velocity -= inv_ia.mul_vec3(ra.cross(impulse));
                    self.bodies[ib].velocity += impulse * inv_mb;
                    self.bodies[ib].angular_velocity += inv_ib.mul_vec3(rb.cross(impulse));
                }

                // Coupled tangential impulse with a circular Coulomb bound.
                // A square made from two independent clamps permits up to
                // sqrt(2) times too much friction in a diagonal direction.
                let (mass, mu) = friction_data[ci];
                let max_f = f64::from(accum_normal[ci]) * mu;
                let old = [accum_t1[ci], accum_t2[ci]];
                if max_f == 0.0 && old == [0.0; 2] {
                    continue;
                }
                let (t1, t2) = tangents[ci];
                let va_f = self.bodies[ia].velocity + self.bodies[ia].angular_velocity.cross(ra);
                let vb_f = self.bodies[ib].velocity + self.bodies[ib].angular_velocity.cross(rb);
                let rv_f = vb_f - va_f;
                let next =
                    friction::update_prepared(mass, [rv_f.dot(t1), rv_f.dot(t2)], old, max_f);
                accum_t1[ci] = next[0];
                accum_t2[ci] = next[1];
                let f_imp = t1 * (next[0] - old[0]) + t2 * (next[1] - old[1]);

                self.bodies[ia].velocity -= f_imp * inv_ma;
                self.bodies[ia].angular_velocity -= inv_ia.mul_vec3(ra.cross(f_imp));
                self.bodies[ib].velocity += f_imp * inv_mb;
                self.bodies[ib].angular_velocity += inv_ib.mul_vec3(rb.cross(f_imp));
            }
            // Contacts push joined bodies apart, so the joints answer in the same round.
            for (joint, _) in self.joints.iter().flatten() {
                joint::solve_velocity(
                    &mut self.bodies,
                    joint,
                    &ease,
                    &mut joint::Impulse::default(),
                );
            }
        }

        // 5. Baumgarte positional correction (gentle relaxation avoids stack ejection jitter).
        const SLOP: f32 = 0.005;
        const PERCENT: f32 = 0.2;
        // A resting body sinks by a step of its fall until the next one lifts it, about 2 cm in
        // all with 60 steps per second. Smaller bodies would be through the surface by then, so
        // they come back at once, up to a share of their size.
        const SMALL: f32 = 0.05;
        const SMALL_SLOP: f32 = 0.05;
        let start: Vec<Vec3> = self.bodies.iter().map(|b| b.position).collect();
        for c in &self.last_contacts {
            let inv_a = if self.bodies[c.body_a.0].is_sleeping {
                0.0
            } else {
                self.bodies[c.body_a.0].inv_mass * ease[c.body_a.0].mass
            };
            let inv_b = if self.bodies[c.body_b.0].is_sleeping {
                0.0
            } else {
                self.bodies[c.body_b.0].inv_mass * ease[c.body_b.0].mass
            };
            let inv_sum = inv_a + inv_b;
            if inv_sum <= 0.0 {
                continue;
            }
            let [a, b] = [c.body_a.0, c.body_b.0];
            let thickness = self.bodies[a].thickness().min(self.bodies[b].thickness());
            let depth = if thickness < SMALL {
                let moved = |i: usize| self.bodies[i].position - start[i];
                let left = c.penetration - (moved(b) - moved(a)).dot(c.normal);
                (left - thickness * SMALL_SLOP).max(0.0)
            } else {
                (c.penetration - SLOP).max(0.0) * PERCENT
            };
            let corr = c.normal * (depth / inv_sum);
            if inv_a > 0.0 {
                self.bodies[c.body_a.0].position -= corr * inv_a;
            }
            if inv_b > 0.0 {
                self.bodies[c.body_b.0].position += corr * inv_b;
            }
        }

        // 6. Sleep evaluation.
        if self.sleep_enabled {
            let lin_sq = self.sleep_linear_threshold * self.sleep_linear_threshold;
            let ang_sq = self.sleep_angular_threshold * self.sleep_angular_threshold;
            for (i, b) in self.bodies.iter_mut().enumerate() {
                if b.inv_mass <= 0.0 || b.is_sleeping {
                    continue;
                }
                if kinematic_driven.get(i).copied().unwrap_or(false) {
                    // Do not accumulate even one step of sleep time while the
                    // solid kinematic support (possibly via joints) is moving.
                    b.sleep_timer = 0.0;
                } else if b.velocity.length_squared() < lin_sq
                    && b.angular_velocity.length_squared() < ang_sq
                {
                    b.sleep_timer += dt;
                } else {
                    b.sleep_timer = 0.0;
                }
            }
            if !joined.is_empty() {
                self.share_sleep_timers(&groups);
            }
            for b in &mut self.bodies {
                let slow = b.sleep_timer > 0.0 && b.sleep_timer >= self.sleep_time_threshold;
                if slow && b.inv_mass > 0.0 && !b.is_sleeping {
                    b.is_sleeping = true;
                    b.velocity = Vec3::ZERO;
                    b.angular_velocity = Vec3::ZERO;
                }
            }
        }
    }
}

fn orthonormal_basis(normal: Vec3) -> (Vec3, Vec3) {
    let ref_v = if normal.x.abs() < 0.7 {
        Vec3::X
    } else {
        Vec3::Y
    };
    let t1 = normal.cross(ref_v).try_normalize().unwrap_or(Vec3::Z);
    let t2 = normal.cross(t1).try_normalize().unwrap_or(Vec3::X);
    (t1, t2)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_scene::{Node, Scene};

    /// Deterministic numbers in [0, 1).
    fn noise(seed: &mut u32) -> f32 {
        *seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (*seed >> 8) as f32 / (1 << 24) as f32
    }

    #[test]
    fn broadphase_matches_all_pairs_in_every_layout() {
        let mut seed = 1;
        for round in 0..240 {
            let mut broad = Broadphase::default();
            let mut all = Vec::new();
            for i in 0..(round % 8) * 40 {
                let mut n = || noise(&mut seed);
                let (mut at, mut half) = (Vec3::new(n(), n(), n()) * 20.0, Vec3::splat(n()));
                match round % 6 {
                    // Two far clusters.
                    0 => at.x = at.x * 0.1 + if i % 2 == 0 { -1e6 } else { 1e6 },
                    // One body spans more cells than any grid could hold, and one is far off.
                    1 if i == 7 => half = Vec3::splat(1e9),
                    1 if i == 8 => at = Vec3::splat(1e18),
                    // A tower of boxes that touch exactly.
                    2 => (at, half) = (Vec3::Y * i as f32, Vec3::splat(0.5)),
                    // Planks with one common center line.
                    3 => (at.x, half) = (0.0, Vec3::new(50.0, 0.05, 1.0)),
                    // Bodies in one place, and boxes without any size.
                    4 => (at, half) = (Vec3::splat((i % 9) as f32), Vec3::splat((i % 2) as f32)),
                    // Sizes over twelve orders of magnitude.
                    _ => half = Vec3::splat(10.0_f32.powf(n() * 12.0 - 10.0)),
                }
                let bounds = Aabb::new(at - half, at + half).unwrap();
                broad.insert(BodyId(i), bounds);
                all.push(bounds);
            }
            let mut expected = Vec::new();
            for a in 0..all.len() {
                for b in a + 1..all.len() {
                    let near = |x: Vec3, y: Vec3| x.x <= y.x && x.y <= y.y && x.z <= y.z;
                    if near(all[a].min(), all[b].max()) && near(all[b].min(), all[a].max()) {
                        expected.push((BodyId(a), BodyId(b)));
                    }
                }
            }
            assert_eq!(broad.candidate_pairs(), expected, "round {round}");
        }
    }

    #[test]
    fn clustered_bodies_cost_about_as_much_as_spread_ones() {
        // A sweep along the axis between two walls compared every pair within a wall.
        const COUNT: usize = 20_000;
        let time = |place: &mut dyn FnMut(usize) -> Vec3| {
            let mut broad = Broadphase::default();
            for i in 0..COUNT {
                let at = place(i);
                broad.insert(BodyId(i), Aabb::new(at, at + Vec3::ONE).unwrap());
            }
            let run = || {
                let start = std::time::Instant::now();
                assert!(broad.candidate_pairs().len() < COUNT * 2);
                start.elapsed()
            };
            (0..3).map(|_| run()).min().unwrap()
        };
        let mut seed = 3;
        let mut n = || noise(&mut seed) * 40.0;
        let spread = time(&mut |_| Vec3::new(n(), n(), n()));
        let walls = time(&mut |i| {
            let side = if i % 2 == 0 { -500.0 } else { 500.0 };
            Vec3::new(side, (i / 2 % 100) as f32 * 1.1, (i / 200) as f32 * 1.1)
        });
        // The walls took nine times as long as the spread bodies with the sweep, and a third
        // of their time with the tree.
        assert!(walls < spread * 3, "walls {walls:?}, spread {spread:?}");
    }

    #[test]
    fn falling_sphere_bounces_and_settles_on_ground_plane() {
        let mut world = PhysicsWorld::default();
        let _ground = world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        let ball = world.add_body(RigidBody::dynamic_sphere(
            Vec3::new(0.0, 3.0, 0.0),
            0.5,
            1.0,
        ));

        for _ in 0..240 {
            world.step(1.0 / 60.0);
        }
        let pos = world.body(ball).unwrap().position;
        assert!(
            pos.y >= 0.45 && pos.y <= 0.65,
            "ball settled at y={}",
            pos.y
        );
    }

    #[test]
    fn elastic_sphere_collision_conserves_momentum() {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world.sleep_enabled = false;
        let mut a = RigidBody::dynamic_sphere(Vec3::new(-1.0, 0.0, 0.0), 0.6, 1.0);
        a.velocity = Vec3::new(4.0, 0.0, 0.0);
        a.linear_damping = 0.0;
        a.material.restitution = 1.0;
        let mut b = RigidBody::dynamic_sphere(Vec3::new(1.0, 0.0, 0.0), 0.6, 1.0);
        b.linear_damping = 0.0;
        b.material.restitution = 1.0;
        let id_a = world.add_body(a);
        let id_b = world.add_body(b);

        for _ in 0..60 {
            world.step(1.0 / 60.0);
        }
        let va = world.body(id_a).unwrap().velocity.x;
        let vb = world.body(id_b).unwrap().velocity.x;
        assert!((va + vb - 4.0).abs() < 0.05);
        assert!(vb > 3.5);
    }

    #[test]
    fn bitwise_determinism_across_6dof_world() {
        let build = || {
            let mut w = PhysicsWorld::default();
            w.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
            let mut b1 =
                RigidBody::dynamic_box(Vec3::new(0.0, 1.5, 0.0), Vec3::new(0.5, 0.5, 0.5), 1.0);
            b1.rotation = Quat::from_axis_angle(Vec3::new(1.0, 0.5, 0.2), 0.6).unwrap();
            let b2 =
                RigidBody::dynamic_box(Vec3::new(0.15, 3.2, -0.05), Vec3::new(0.4, 0.4, 0.4), 1.5);
            let cap = RigidBody::dynamic_capsule(Vec3::new(1.2, 2.5, 0.0), 0.3, 0.6, 1.0);
            w.add_body(b1);
            w.add_body(b2);
            w.add_body(cap);
            w
        };
        let mut w1 = build();
        let mut w2 = build();
        for _ in 0..180 {
            w1.step_fixed(1.0 / 60.0, 1.0 / 120.0, 4);
            w2.step_fixed(1.0 / 60.0, 1.0 / 120.0, 4);
        }
        for (a, b) in w1.bodies().iter().zip(w2.bodies().iter()) {
            assert_eq!(a.position.x.to_bits(), b.position.x.to_bits());
            assert_eq!(a.position.y.to_bits(), b.position.y.to_bits());
            assert_eq!(a.position.z.to_bits(), b.position.z.to_bits());
            assert_eq!(a.rotation.w.to_bits(), b.rotation.w.to_bits());
            assert_eq!(a.rotation.x.to_bits(), b.rotation.x.to_bits());
            assert_eq!(a.rotation.y.to_bits(), b.rotation.y.to_bits());
            assert_eq!(a.rotation.z.to_bits(), b.rotation.z.to_bits());
        }
    }

    #[test]
    fn box_stack_rests_and_sleeps() {
        let mut world = PhysicsWorld::default();
        world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        let mut b0 =
            RigidBody::dynamic_box(Vec3::new(0.0, 0.5, 0.0), Vec3::new(0.5, 0.5, 0.5), 1.0);
        b0.material.restitution = 0.05;
        let mut b1 =
            RigidBody::dynamic_box(Vec3::new(0.0, 1.55, 0.0), Vec3::new(0.5, 0.5, 0.5), 1.0);
        b1.material.restitution = 0.05;
        let id0 = world.add_body(b0);
        let id1 = world.add_body(b1);

        for _ in 0..300 {
            world.step(1.0 / 60.0);
        }
        let p0 = world.body(id0).unwrap();
        let p1 = world.body(id1).unwrap();
        assert!((p0.position.y - 0.5).abs() < 0.08, "b0 y={}", p0.position.y);
        assert!((p1.position.y - 1.5).abs() < 0.12, "b1 y={}", p1.position.y);
        assert!(
            p0.is_sleeping && p1.is_sleeping,
            "expected stack to sleep: p0=(y={:.4}, v={:?}, w={:?}, sleep={}, t={:.3}) p1=(y={:.4}, v={:?}, w={:?}, sleep={}, t={:.3}) contacts={}",
            p0.position.y,
            p0.velocity,
            p0.angular_velocity,
            p0.is_sleeping,
            p0.sleep_timer,
            p1.position.y,
            p1.velocity,
            p1.angular_velocity,
            p1.is_sleeping,
            p1.sleep_timer,
            world.last_contacts().len()
        );
    }

    #[test]
    fn angular_spin_and_off_center_impulse() {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world.sleep_enabled = false;
        let b = RigidBody::dynamic_box(Vec3::ZERO, Vec3::new(1.0, 0.5, 0.5), 2.0);
        let id = world.add_body(b);
        world
            .body_mut(id)
            .unwrap()
            .apply_impulse_at_point(Vec3::new(0.0, 5.0, 0.0), Vec3::new(1.0, 0.0, 0.0));
        let start_q = world.body(id).unwrap().rotation;
        for _ in 0..30 {
            world.step(1.0 / 60.0);
        }
        let body = world.body(id).unwrap();
        assert!(body.angular_velocity.z.abs() > 0.5);
        assert_ne!(body.rotation, start_q);
    }

    #[test]
    fn obb_sat_rotated_collision_and_capsule_drop() {
        let mut world = PhysicsWorld::default();
        world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        let mut tilted =
            RigidBody::dynamic_box(Vec3::new(0.0, 1.5, 0.0), Vec3::new(0.6, 0.3, 0.4), 1.0);
        tilted.rotation = Quat::from_axis_angle(Vec3::Z, 0.7).unwrap();
        let tid = world.add_body(tilted);

        let mut upper =
            RigidBody::dynamic_box(Vec3::new(0.0, 2.6, 0.0), Vec3::new(0.4, 0.4, 0.4), 1.0);
        upper.rotation = Quat::from_axis_angle(Vec3::Y, 0.6).unwrap();
        let _uid = world.add_body(upper);

        let cap = RigidBody::dynamic_capsule(Vec3::new(3.0, 2.0, 0.0), 0.3, 0.5, 1.0);
        let cid = world.add_body(cap);

        for _ in 0..180 {
            world.step(1.0 / 60.0);
        }
        assert!(world.body(tid).unwrap().position.y > 0.25);
        let cap_y = world.body(cid).unwrap().position.y;
        assert!(cap_y > 0.25 && cap_y < 1.0, "capsule settled at y={cap_y}");
    }

    #[test]
    fn wake_on_collision_and_raycast_and_scene_bridge() {
        let mut world = PhysicsWorld::default();
        let _g = world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        let mut sleeping = RigidBody::dynamic_sphere(Vec3::new(0.0, 0.5, 0.0), 0.5, 1.0);
        sleeping.is_sleeping = true;
        let sid = world.add_body(sleeping);

        let mut hitter = RigidBody::dynamic_sphere(Vec3::new(-2.0, 0.5, 0.0), 0.5, 1.0);
        hitter.velocity = Vec3::new(6.0, 0.0, 0.0);
        let _hid = world.add_body(hitter);

        for _ in 0..25 {
            world.step(1.0 / 60.0);
        }
        assert!(!world.body(sid).unwrap().is_sleeping);
        assert!(world.body(sid).unwrap().position.x > 0.05);

        let hit_ground = world
            .raycast(Vec3::new(5.0, 5.0, 0.0), -Vec3::Y, 10.0)
            .unwrap();
        assert_eq!(hit_ground.body, BodyId(0));
        assert!((hit_ground.distance - 5.0).abs() < 1e-4);

        let sp = world.body(sid).unwrap().position;
        let hit_ball = world
            .raycast(Vec3::new(sp.x, 5.0, sp.z), -Vec3::Y, 10.0)
            .unwrap();
        assert_eq!(hit_ball.body, sid);

        let mut scene = Scene::new();
        let node = scene.add_root(Node::new("ball")).unwrap();
        scene
            .node_mut(node)
            .unwrap()
            .transform_mut()
            .set_scale(Vec3::new(2.0, 2.0, 2.0));
        let mut bridge = PhysicsBridge::new();
        bridge.bind(sid, node);
        assert_eq!(bridge.sync_to_scene(&world, &mut scene), 1);
        let tr = *scene.node(node).unwrap().transform();
        assert_eq!(tr.translation(), world.body(sid).unwrap().position);
        assert_eq!(tr.scale(), Vec3::new(2.0, 2.0, 2.0));
    }

    #[test]
    fn kinematic_moving_platform_carries_dynamic_sphere_without_deflecting() {
        let mut world = PhysicsWorld {
            sleep_enabled: false,
            ..Default::default()
        };
        let mut platform =
            RigidBody::kinematic_box(Vec3::new(0.0, 0.0, 0.0), Vec3::new(3.0, 0.5, 3.0));
        platform.velocity = Vec3::new(2.4, 0.0, 0.0);
        platform.material.friction = 0.85;
        let pid = world.add_body(platform);

        let mut ball = RigidBody::dynamic_sphere(Vec3::new(0.0, 1.05, 0.0), 0.5, 1.0);
        ball.material.friction = 0.85;
        ball.material.restitution = 0.0;
        let bid = world.add_body(ball);

        for _ in 0..90 {
            world.step(1.0 / 60.0);
        }
        let p = world.body(pid).unwrap();
        let b = world.body(bid).unwrap();
        assert!(
            (p.velocity.x - 2.4).abs() < 1e-5 && p.velocity.y.abs() < 1e-5,
            "kinematic platform velocity must remain unaffected: {:?}",
            p.velocity
        );
        assert!(
            (p.position.x - 3.6).abs() < 0.02,
            "kinematic platform advanced to x={}",
            p.position.x
        );
        // Analytical no-slip rolling of a solid sphere (I = 2/5 m R^2) on a platform moving
        // at v_p gives v_cm = (2/7) v_p (~1.03 m in 1.5 s) plus non-zero rolling spin omega_z!
        assert!(
            b.position.x > 0.85 && b.position.y > 0.7 && b.position.y < 1.3,
            "dynamic rolling sphere should ride moving kinematic platform: pos={:?}",
            b.position
        );
        assert!(
            b.angular_velocity.z.abs() > 1.0,
            "kinematic friction must induce rolling angular velocity: ang_vel={:?}",
            b.angular_velocity
        );
    }

    #[test]
    fn sensor_trigger_fires_overlap_without_impulse_pushback() {
        let mut world = PhysicsWorld::new(Vec3::ZERO);
        world.sleep_enabled = false;
        let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::new(2.0, 0.0, 0.0), 0.8));
        let mut ball = RigidBody::dynamic_sphere(Vec3::new(0.0, 0.0, 0.0), 0.4, 1.0);
        ball.velocity = Vec3::new(4.0, 0.0, 0.0);
        ball.linear_damping = 0.0;
        let bid = world.add_body(ball);

        // Sensor must not block solid raycasts.
        assert!(
            world
                .raycast(Vec3::new(-2.0, 0.0, 0.0), Vec3::X, 10.0)
                .is_some()
        );
        let ray_hit = world.raycast(Vec3::new(0.5, 0.0, 0.0), Vec3::X, 10.0);
        assert!(
            ray_hit.is_none(),
            "sensor volume must not block solid raycasts"
        );

        let mut triggered = false;
        for _ in 0..60 {
            world.step(1.0 / 60.0);
            if world
                .trigger_overlaps()
                .iter()
                .any(|&(a, b)| (a == sensor && b == bid) || (a == bid && b == sensor))
            {
                triggered = true;
            }
        }
        assert!(triggered, "ball passing through sensor must fire overlap");
        let b = world.body(bid).unwrap();
        assert!(
            (b.velocity.x - 4.0).abs() < 1e-4 && b.position.x > 3.8,
            "sensor must not push back dynamic body: pos={:?}, vel={:?}",
            b.position,
            b.velocity
        );
    }
}
