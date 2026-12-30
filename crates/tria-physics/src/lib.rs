//! Deterministic, `unsafe`-free 6-DOF 3D rigid-body physics, tree broadphase,
//! narrowphase contact manifolds (Sphere, OBB, Capsule, Plane with OBB-OBB SAT),
//! accumulated sequential impulse resolution with angular impulses, raycasting,
//! static triangle meshes, ball, hinge and distance joints, fixed-timestep stepping,
//! and [`tria_scene::Scene`] synchronization.
//!
//! # Simulation limits
//!
//! Deterministic stepping means replaying the same initial world and ordered
//! operations with the same build and platform. Contacts and joint solving are
//! iterative and may change with body or joint insertion order. Bitwise replay
//! across platforms or builds is not guaranteed.
//!
//! Most contacts and sensors are discrete. The additional translation sweep is
//! limited to free dynamic spheres and exact zero-height capsules against
//! fixed, solid mesh fronts (including exposed edges and corners), and center
//! paths for boxes and positive-height capsules. It does not provide general
//! swept-volume CCD, rotation-only CCD, or moving-mesh CCD.
//! See [`PhysicsWorld::add_static_mesh`] for the threshold and impact behavior.
//!
//! This is a low-level simulation API, not a validator of untrusted scenes.
//! Keep geometry, poses, physical parameters and resulting f32 state finite
//! and representable. Application code accepting untrusted input should validate
//! it and constrain elapsed time, solver iterations, substep count, body,
//! joint and triangle counts; a densely overlapping scene can require quadratic work.

mod bridge;
mod collision;
mod contact_impulse;
mod friction;
mod joint;
mod mesh;
mod normal;
mod precision;
mod primitive_overlap;

// Test-only algorithmic work counts, not wall-time estimates.
#[cfg(test)]
#[derive(Clone, Copy, Debug, Default)]
struct CcdWork {
    builds: usize,
    nodes: usize,
    path_bounds: usize,
    common_checks: usize,
    bounds_checks: usize,
    surface_probes: usize,
}
#[cfg(test)]
thread_local! {
    static CCD_WORK: std::cell::Cell<CcdWork> = const {
        std::cell::Cell::new(CcdWork { builds: 0, nodes: 0, path_bounds: 0, common_checks: 0, bounds_checks: 0, surface_probes: 0 })
    };
}
#[cfg(test)]
fn count_ccd_work(update: impl FnOnce(&mut CcdWork)) {
    CCD_WORK.with(|count| {
        let mut work = count.get();
        update(&mut work);
        count.set(work);
    });
}

use std::sync::Arc;

use tria_geometry::{Aabb, BoundsBvh, MeshData, MeshError, Topology};
use tria_math::{Mat3, Quat, Vec3};

use precision::Wide;

pub use bridge::{BridgeSyncError, PhysicsBridge};
pub use joint::{Joint, JointError, JointId, JointKind};

/// World-local index of a [`RigidBody`] in a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct BodyId(pub usize);

/// World-local index of the triangles of a [`ColliderShape::Mesh`].
/// Not a globally unique handle: the same index in another world may name a
/// different mesh.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct MeshId(pub usize);

/// Result of a raycast query against a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RaycastHit {
    /// Body struck by the ray.
    pub body: BodyId,
    /// Distance along the unit ray direction from `origin`, rounded to f32
    /// after nearest-hit selection and the maximum-distance check.
    pub distance: f32,
    /// World-space hit position, computed before rounding the public distance.
    pub point: Vec3,
    /// Outward unit normal for a sphere, box or capsule. If the ray starts
    /// inside, this is a representative outward direction, not an exit-surface
    /// normal. For planes and triangle meshes, the normal faces against the ray.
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
    /// The normal and offset are in world space; a body's position and
    /// rotation do not transform the plane.
    Plane {
        /// Outward unit normal.
        normal: Vec3,
        /// Signed offset along `normal`.
        offset: f32,
    },
    /// Triangles that were added with [`PhysicsWorld::add_static_mesh`] (static or kinematic
    /// only). The ID is an index into that world's mesh storage, not a portable
    /// asset identifier. Add the mesh separately in each independent world.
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

/// Why a checked primitive body could not be constructed.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BodyError {
    /// The initial position contains a nonfinite coordinate.
    InvalidPosition,
    /// The shape is not a supported primitive or its dimensions are invalid.
    InvalidShape,
    /// Mass is negative or nonfinite.
    InvalidMass,
    /// Positive mass has a nonfinite inverse mass in f32.
    UnrepresentableInverseMass,
    /// The primitive's mass properties cannot be computed as finite f32 values.
    UnrepresentableInertia,
}

impl std::fmt::Display for BodyError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::InvalidPosition => "body position must be finite",
            Self::InvalidShape => "expected a sphere, box or capsule with finite valid dimensions",
            Self::InvalidMass => "body mass must be finite and nonnegative",
            Self::UnrepresentableInverseMass => "body mass has a nonfinite inverse mass in f32",
            Self::UnrepresentableInertia => "body mass and shape produce nonfinite inertia in f32",
        })
    }
}

impl std::error::Error for BodyError {}

/// Rigid body state inside a [`PhysicsWorld`].
///
/// Fields are public for direct simulation control, not individually validated.
/// Changes must preserve valid dimensions, a normalized rotation, finite state,
/// and consistent mass, inverse inertia and body-type flags. Constructors clamp
/// sphere/capsule radii and box half-extents to at least 0.001, and capsule
/// half-height to at least zero. A nonpositive or nonfinite mass creates zero
/// inverse mass; a positive dynamic mass must have a representable reciprocal.
/// Use [`Self::try_dynamic`] to check primitive mass properties before adding
/// a body from external input. The infallible constructors remain unchecked.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RigidBody {
    /// World-space center of mass.
    pub position: Vec3,
    /// Orientation quaternion (scalar-first unit quaternion).
    pub rotation: Quat,
    /// Linear velocity in world units per second. Fixed non-kinematic bodies
    /// retain this field but do not use it as motion in the solver.
    pub velocity: Vec3,
    /// Angular velocity in world radians per second. Fixed non-kinematic bodies
    /// retain this field but do not use it as motion in the solver.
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

// Preserve the existing f32 formulas and small-moment rotation-lock policy.
// The checked constructor can inspect the moments *before* a nonfinite one
// would be converted to zero inverse inertia by the legacy constructors.
fn box_moments(half: Vec3, mass: f32) -> Vec3 {
    let hx2 = half.x * half.x;
    let hy2 = half.y * half.y;
    let hz2 = half.z * half.z;
    let k = mass / 3.0;
    Vec3::new(k * (hy2 + hz2), k * (hx2 + hz2), k * (hx2 + hy2))
}

fn sphere_moments(radius: f32, mass: f32) -> Vec3 {
    let i = 0.4 * mass * radius * radius;
    Vec3::new(i, i, i)
}

fn capsule_moments(radius: f32, half_height: f32, mass: f32) -> Vec3 {
    let h = half_height.max(0.0);
    let r = radius.max(1e-3);
    // The degenerate capsule is a solid sphere, including its inertia.
    if h == 0.0 {
        return sphere_moments(r, mass);
    }
    let vol_cyl = core::f32::consts::PI * r * r * (2.0 * h);
    let vol_sph = (4.0 / 3.0) * core::f32::consts::PI * r * r * r;
    let total = (vol_cyl + vol_sph).max(1e-8);
    let m_cyl = mass * (vol_cyl / total);
    let m_sph = mass - m_cyl;
    let i_y = 0.5 * m_cyl * r * r + 0.4 * m_sph * r * r;
    // Each solid hemisphere has transverse moment 2/5 m r² about
    // its sphere center, not its centroid. Translating that center by
    // h adds m(h² + 2h*3r/8). Adding (h+3r/8)² to the sphere-center
    // moment instead counts the hemisphere's centroid shift twice.
    let i_xz = m_cyl * (h * h / 3.0 + 0.25 * r * r) + m_sph * (0.4 * r * r + h * h + 0.75 * h * r);
    Vec3::new(i_xz, i_y, i_xz)
}

fn inverse_moments(moments: Vec3) -> Vec3 {
    let [x, y, z] = moments.to_array().map(|i| {
        if i > 1e-8 && i.is_finite() {
            1.0 / i
        } else {
            0.0
        }
    });
    Vec3::new(x, y, z)
}

fn primitive_moments(shape: ColliderShape, mass: f32) -> Option<Vec3> {
    Some(match shape {
        ColliderShape::Sphere { radius } => sphere_moments(radius, mass),
        ColliderShape::Box { half_extents } => box_moments(half_extents, mass),
        ColliderShape::Capsule {
            radius,
            half_height,
        } => capsule_moments(radius, half_height, mass),
        ColliderShape::Plane { .. } | ColliderShape::Mesh(_) => return None,
    })
}

fn primitive_inv_inertia(shape: ColliderShape, mass: f32) -> Vec3 {
    if mass > 0.0 && mass.is_finite() {
        primitive_moments(shape, mass).map_or(Vec3::ZERO, inverse_moments)
    } else {
        Vec3::ZERO
    }
}

impl RigidBody {
    /// Constructs a checked sphere, oriented box or capsule body.
    ///
    /// The position and dimensions must be finite, radii/half-extents must
    /// be positive, capsule half-height must be nonnegative, and mass must
    /// be finite and nonnegative. Mass zero creates an immovable body as
    /// in the infallible constructors. Positive mass must have a finite f32
    /// reciprocal and finite computed principal moments. An unrepresentable
    /// combination is an error rather than a silently changed mass or
    /// nonfinite state.
    ///
    /// Admitted shapes retain the existing minimum dimension (0.001 for
    /// radius and box half-extents) and rotation-lock policy for moments at
    /// or below 1e-8. This checks construction only, not the safety of every
    /// later force, time step, pose or public field edit.
    ///
    /// ```
    /// use tria_math::Vec3;
    /// use tria_physics::{BodyError, ColliderShape, RigidBody};
    /// let shape = ColliderShape::Sphere { radius: 0.25 };
    /// assert!(RigidBody::try_dynamic(Vec3::ZERO, shape, 1.0).is_ok());
    /// assert_eq!(
    ///     RigidBody::try_dynamic(Vec3::ZERO, shape, f32::from_bits(1)),
    ///     Err(BodyError::UnrepresentableInverseMass)
    /// );
    /// ```
    pub fn try_dynamic(position: Vec3, shape: ColliderShape, mass: f32) -> Result<Self, BodyError> {
        if !position.is_finite() {
            return Err(BodyError::InvalidPosition);
        }
        if !mass.is_finite() || mass < 0.0 {
            return Err(BodyError::InvalidMass);
        }
        if mass > 0.0 && !(1.0 / mass).is_finite() {
            return Err(BodyError::UnrepresentableInverseMass);
        }
        let positive = |v: f32| v.is_finite() && v > 0.0;
        let body = match shape {
            ColliderShape::Sphere { radius } if positive(radius) => {
                Self::dynamic_sphere(position, radius, mass)
            }
            ColliderShape::Box { half_extents }
                if half_extents.to_array().into_iter().all(positive) =>
            {
                Self::dynamic_box(position, half_extents, mass)
            }
            ColliderShape::Capsule {
                radius,
                half_height,
            } if positive(radius) && half_height.is_finite() && half_height >= 0.0 => {
                Self::dynamic_capsule(position, radius, half_height, mass)
            }
            _ => return Err(BodyError::InvalidShape),
        };
        if mass > 0.0 {
            let moments = primitive_moments(body.shape, mass).ok_or(BodyError::InvalidShape)?;
            if !moments.is_finite()
                || moments.to_array().into_iter().any(|m| m < 0.0)
                || !body.inv_inertia_local.is_finite()
            {
                return Err(BodyError::UnrepresentableInertia);
            }
        }
        Ok(body)
    }

    /// Creates a dynamic sphere body using unchecked low-level parameters.
    /// Use [`Self::try_dynamic`] for checked construction.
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
            inv_inertia_local: primitive_inv_inertia(ColliderShape::Sphere { radius: r }, mass),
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

    /// Creates a dynamic oriented box body using unchecked low-level parameters.
    /// Use [`Self::try_dynamic`] for checked construction.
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
            inv_inertia_local: primitive_inv_inertia(ColliderShape::Box { half_extents: h }, mass),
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

    /// Creates a dynamic capsule body aligned along local `+Y` using unchecked
    /// low-level parameters. Use [`Self::try_dynamic`] for checked construction.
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
            inv_inertia_local: primitive_inv_inertia(
                ColliderShape::Capsule {
                    radius: r,
                    half_height: hh,
                },
                mass,
            ),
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

    /// Changes the kinematic flag.
    ///
    /// Passing `true` sets inverse mass and inverse inertia to zero; the
    /// body advances from its scripted velocities. Passing `false` clears
    /// only the flag. A formerly kinematic body stays zero-inverse-mass
    /// rather than regaining its previous dynamic mass or inertia. It stops
    /// advancing and transferring scripted motion through contacts or joints.
    /// Its velocity fields are retained for re-enabling kinematic motion.
    /// Construct a new dynamic body to recover its mass and inertia.
    ///
    /// ```
    /// use tria_math::Vec3;
    /// use tria_physics::RigidBody;
    /// let body = RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 2.0);
    /// assert_eq!(body.inv_mass, 0.5);
    /// let static_body = body.with_kinematic(true).with_kinematic(false);
    /// assert!(!static_body.is_kinematic);
    /// assert_eq!(static_body.inv_mass, 0.0);
    /// assert_eq!(static_body.inv_inertia_local, Vec3::ZERO);
    /// ```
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
    ///
    /// Only a finite proposed accumulator on a body with positive finite
    /// inverse mass is committed and wakes the body.
    pub fn apply_force(&mut self, force: Vec3) {
        if self.inv_mass > 0.0
            && self.inv_mass.is_finite()
            && force.is_finite()
            && self.force.is_finite()
        {
            let next = self.force + force;
            if next.is_finite() {
                self.force = next;
                self.wake();
            }
        }
    }

    /// Accumulates a world-space force applied at `world_point`, generating torque `r x F`.
    ///
    /// Ordinary finite accumulator components retain their f32 operation
    /// order. A nonfinite torque component can be retried using a certified
    /// widened sum of the represented inputs. Commit both finite accumulators
    /// and wake together, or leave the body unchanged. This is not a general
    /// guarantee of exact arithmetic or finite simulation at extreme scales.
    pub fn apply_force_at_point(&mut self, force: Vec3, world_point: Vec3) {
        if !(self.inv_mass > 0.0
            && self.inv_mass.is_finite()
            && force.is_finite()
            && world_point.is_finite()
            && self.position.is_finite()
            && self.force.is_finite()
            && self.torque.is_finite())
        {
            return;
        }

        let r = world_point - self.position;
        let next_force = self.force + force;
        if !next_force.is_finite() {
            return;
        }
        let mut next_torque = self.torque + r.cross(force);
        if !next_torque.is_finite() {
            // Do not round the arm, which may overflow or lose a small term
            // even when the complete torque component can be represented.
            let position = self.position.to_array().map(f64::from);
            let point = world_point.to_array().map(f64::from);
            let force = force.to_array().map(f64::from);
            let prior = self.torque.to_array().map(f64::from);
            let mut lanes = next_torque.to_array();
            for (i, lane) in lanes.iter_mut().enumerate() {
                if lane.is_finite() {
                    continue;
                }
                let j = (i + 1) % 3;
                let k = (i + 2) % 3;
                let Some(recovered) = Self::certified_force_torque_lane([
                    prior[i],
                    point[j] * force[k],
                    -(position[j] * force[k]),
                    -(point[k] * force[j]),
                    position[k] * force[j],
                ]) else {
                    return;
                };
                *lane = recovered;
            }
            next_torque = Vec3::from_array(lanes);
        }

        self.force = next_force;
        self.torque = next_torque;
        self.wake();
    }

    /// Accumulates a world-space torque.
    ///
    /// Only a finite proposed accumulator on a body with positive finite
    /// inverse mass is committed and wakes the body.
    pub fn apply_torque(&mut self, torque: Vec3) {
        if self.inv_mass > 0.0
            && self.inv_mass.is_finite()
            && torque.is_finite()
            && self.torque.is_finite()
        {
            let next = self.torque + torque;
            if next.is_finite() {
                self.torque = next;
                self.wake();
            }
        }
    }

    // Each product of two represented finite f32 inputs is exact in f64.
    // These five terms and their residuals are far inside its exponent range.
    // Reject if a secondary residual cannot be retained or the exact final
    // sum cannot be represented by one f64; narrow only a certified sum.
    fn certified_force_torque_lane(terms: [f64; 5]) -> Option<f32> {
        let two_sum = |a: f64, b: f64| {
            let sum = a + b;
            let virtual_b = sum - a;
            let residual = (a - (sum - virtual_b)) + (b - virtual_b);
            (sum, residual)
        };
        let (mut high, mut low) = (0.0, 0.0);
        for term in terms {
            let (sum, error) = two_sum(high, term);
            let (residual, secondary) = two_sum(low, error);
            if secondary != 0.0 {
                return None;
            }
            high = sum;
            low = residual;
        }
        let (sum, remainder) = two_sum(high, low);
        let narrowed = sum as f32;
        (remainder == 0.0 && narrowed.is_finite()).then_some(narrowed)
    }

    /// Applies an instantaneous linear impulse at the center of mass.
    ///
    /// Ordinary finite velocity components keep their f32 operation order.
    /// A nonfinite component can be retried using a certified widened sum
    /// of the represented inputs. Commit the complete finite velocity and
    /// wake together, or leave the body unchanged.
    pub fn apply_impulse(&mut self, impulse: Vec3) {
        if !(self.inv_mass > 0.0
            && self.inv_mass.is_finite()
            && impulse.is_finite()
            && self.velocity.is_finite())
        {
            return;
        }

        let mut velocity = self.velocity;
        velocity += impulse * self.inv_mass;
        if !velocity.is_finite() {
            let prior = self.velocity.to_array().map(f64::from);
            let impulse = impulse.to_array().map(f64::from);
            let inv_mass = f64::from(self.inv_mass);
            let mut lanes = velocity.to_array();
            for (i, lane) in lanes.iter_mut().enumerate() {
                if lane.is_finite() {
                    continue;
                }
                // A product of two finite represented f32 inputs is exact
                // in f64. TwoSum certifies the addition without discarding
                // a small residual near the f32 overflow boundary.
                let kick = impulse[i] * inv_mass;
                let sum = prior[i] + kick;
                let virtual_kick = sum - prior[i];
                let residual = (prior[i] - (sum - virtual_kick)) + (kick - virtual_kick);
                let narrowed = sum as f32;
                if residual != 0.0 || !narrowed.is_finite() {
                    return;
                }
                *lane = narrowed;
            }
            velocity = Vec3::from_array(lanes);
        }

        self.velocity = velocity;
        self.wake();
    }

    /// Applies an instantaneous impulse at `world_point`, affecting linear and angular velocity.
    ///
    /// Ordinary finite operations retain their f32 order. A nonfinite intermediate
    /// or a vanished torque component with a nonzero widened represented residual
    /// can be recovered in f64 before narrowing the final velocities. Commit both
    /// finite velocities together and wake only on success; otherwise leave the
    /// body unchanged. This is not a general exact-arithmetic guarantee.
    pub fn apply_impulse_at_point(&mut self, impulse: Vec3, world_point: Vec3) {
        if !(self.inv_mass > 0.0
            && self.inv_mass.is_finite()
            && impulse.is_finite()
            && world_point.is_finite()
            && self.position.is_finite()
            && self.velocity.is_finite()
            && self.angular_velocity.is_finite())
        {
            return;
        }
        let inv_i = self.world_inv_inertia();
        if !inv_i.is_finite() {
            return;
        }

        // Stage the original f32 operations; do not commit a partial linear
        // kick if the angular response is unrepresentable (or conversely).
        let r = world_point - self.position;
        let torque = r.cross(impulse);
        let mut velocity = self.velocity + impulse * self.inv_mass;
        let mut angular = self.angular_velocity + inv_i.mul_vec3(torque);
        if !velocity.is_finite() {
            velocity = (Wide::from(self.velocity) + Wide::from(impulse) * f64::from(self.inv_mass))
                .narrow();
        }

        let needs_wide = !r.is_finite() || !torque.is_finite() || !angular.is_finite();
        if needs_wide || torque.to_array().contains(&0.0) {
            // Promote the original coordinates before subtracting: even a
            // finite endpoint pair can have an unrepresentable f32 lever.
            let wide_torque =
                (Wide::from(world_point) - Wide::from(self.position)).cross(Wide::from(impulse));
            let vanished = torque
                .to_array()
                .into_iter()
                .zip(wide_torque.0)
                .any(|(t, wide)| t == 0.0 && wide != 0.0);
            if needs_wide || vanished {
                // Carry the represented inverse inertia response and final
                // sum in f64. A locked (zero) tensor can safely multiply a
                // torque too large for f32 without creating a NaN.
                let response = Wide::from(inv_i.col(0)) * wide_torque.0[0]
                    + Wide::from(inv_i.col(1)) * wide_torque.0[1]
                    + Wide::from(inv_i.col(2)) * wide_torque.0[2];
                angular = (Wide::from(self.angular_velocity) + response).narrow();
            }
        }

        if velocity.is_finite() && angular.is_finite() {
            self.velocity = velocity;
            self.angular_velocity = angular;
            self.wake();
        }
    }

    /// Whether the immovable body has no prescribed motion. Sleeping
    /// dynamics remain dynamic roles, and kinematics retain their script.
    fn fixed_pose(&self) -> bool {
        self.inv_mass == 0.0 && !self.is_kinematic
    }

    /// Actual solver motion without overwriting the public velocity fields.
    fn solver_motion(&self) -> (Vec3, Vec3) {
        if self.fixed_pose() {
            (Vec3::ZERO, Vec3::ZERO)
        } else {
            (self.velocity, self.angular_velocity)
        }
    }

    fn solver_velocity_at(&self, arm: Vec3) -> Vec3 {
        let (velocity, turning) = self.solver_motion();
        velocity + turning.cross(arm)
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
/// The tree avoids testing every possible pair in spatially sparse worlds,
/// but the output itself can be quadratic when many bounds overlap. Insert
/// each body ID once per query. The public query returns all overlapping
/// bounds; [`PhysicsWorld`] additionally filters ineligible simulation pairs.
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

    /// End-pose bounded pairs that the ordinary pass omitted because one
    /// body slept and the other was a fixed solid. Query only the newly
    /// woken bodies, not all active/dormant pairs a second time.
    fn woken_static_pairs(
        &self,
        bodies: &[RigidBody],
        awakened: &[BodyId],
    ) -> Vec<(BodyId, BodyId)> {
        const WOKEN: u64 = 1;
        const FIXED: u64 = 2;
        let entries: Vec<_> = self
            .boxes
            .iter()
            .filter_map(|&(id, aabb)| {
                let body = &bodies[id.0];
                let role = if !body.is_sensor
                    && body.inv_mass > 0.0
                    && awakened.binary_search(&id).is_ok()
                {
                    WOKEN
                } else if fixed_solid(body) {
                    FIXED
                } else {
                    return None;
                };
                Some((id, aabb, role))
            })
            .collect();
        if entries.iter().fold(0, |mask, entry| mask | entry.2) != (WOKEN | FIXED) {
            return Vec::new();
        }
        let tree = BoundsBvh::new(entries.iter().enumerate().map(|(i, entry)| (i, entry.1)));
        let mut pairs = Vec::new();
        tree.pairs_with_groups(
            |i| {
                let role = entries[i].2;
                (role, if role == WOKEN { FIXED } else { 0 })
            },
            |i, j| {
                let ((a, one, _), (b, two, _)) = (entries[i], entries[j]);
                if one.touches(two) {
                    pairs.push((a.min(b), a.max(b)));
                }
            },
        );
        pairs.sort_unstable();
        pairs.dedup();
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

fn fixed_solid(body: &RigidBody) -> bool {
    body.inv_mass == 0.0 && !body.is_kinematic && !body.is_sensor
}

fn kinematic_driving(body: &RigidBody) -> bool {
    body.is_kinematic
        && ((body.velocity.is_finite() && body.velocity != Vec3::ZERO)
            || (body.angular_velocity.is_finite() && body.angular_velocity != Vec3::ZERO))
}

/// An awake solid dynamic can participate in the narrow tangential transport
/// sleep rule. Fixed geometry, sensors and dormant bodies are not partners.
fn transport_dynamic(body: &RigidBody) -> bool {
    body.inv_mass > 0.0
        && body.inv_mass.is_finite()
        && !body.is_sleeping
        && !body.is_sensor
        && !body.is_kinematic
        && body.velocity.is_finite()
        && body.angular_velocity.is_finite()
}

/// Evidence of the same nonzero represented tangential motion, not merely
/// intersecting bounds or a nonzero normal impulse in one solver step.
fn matching_transport_tangents(a: Wide, b: Wide, normal: Wide) -> Option<f64> {
    let tangent = |v: Wide| v - normal * v.dot(normal);
    let (a, b) = (tangent(a), tangent(b));
    let scale = a.length().max(b.length());
    if !(a.finite() && b.finite() && scale > 0.0 && scale.is_finite() && a.dot(b) > 0.0) {
        return None;
    }
    // A tight relative f32 rounding allowance, not the much larger sleep
    // speed threshold. Sliding contacts are intentionally not equivalent.
    let tolerance = scale * 64.0 * f64::from(f32::EPSILON);
    ((a - b).length() <= tolerance).then_some(tolerance)
}

/// A conservative indication of sticking translation across a current
/// solid frictional contact. Check both center and surface motion so equal
/// center velocities with different rotating/sliding surfaces do not count.
fn sticking_transport_contact(contact: &ContactManifold, bodies: &[RigidBody]) -> bool {
    let (a, b) = (&bodies[contact.body_a.0], &bodies[contact.body_b.0]);
    let friction =
        |body: &RigidBody| body.material.friction > 0.0 && body.material.friction.is_finite();
    if !(transport_dynamic(a) && transport_dynamic(b) && friction(a) && friction(b)) {
        return false;
    }
    let Some(normal) = Wide::from(contact.normal).unit() else {
        return false;
    };
    let (va, vb) = (Wide::from(a.velocity), Wide::from(b.velocity));
    if matching_transport_tangents(va, vb, normal).is_none() {
        return false;
    }
    let (ra, rb) = collision::contact_arms(contact, bodies);
    let va = va + Wide::from(a.angular_velocity).cross(Wide::from(ra));
    let vb = vb + Wide::from(b.angular_velocity).cross(Wide::from(rb));
    let Some(tolerance) = matching_transport_tangents(va, vb, normal) else {
        return false;
    };
    // A separating contact is not present support, even when its tangent
    // velocities match. A small solver approach residual is permitted.
    (vb - va).dot(normal) <= tolerance
}

/// These are *candidate-only* bounds for the existing CCD path, not extra
/// collision shapes. Expand for roundoff in the f32 relative origin,
/// normalized quaternion/vector transforms and the reconstructed swept path.
/// If finite outward-rounded bounds cannot be represented, use the original
/// unfiltered scan rather than dropping the potentially valid surface.
fn ccd_padded_bounds(low: Wide, high: Wide, scale: f64) -> Option<Aabb> {
    let margin = 128.0 * f64::from(f32::EPSILON) * scale.max(1.0);
    if !low.finite() || !high.finite() || !margin.is_finite() {
        return None;
    }
    let low = low.0.map(|v| ((v - margin) as f32).next_down());
    let high = high.0.map(|v| ((v + margin) as f32).next_up());
    Aabb::new(
        Vec3::new(low[0], low[1], low[2]),
        Vec3::new(high[0], high[1], high[2]),
    )
}

fn ccd_mesh_bounds(body: &RigidBody, mesh: &mesh::TriangleMesh) -> Option<Aabb> {
    let low = Wide::from(mesh.bounds.min());
    let high = Wide::from(mesh.bounds.max());
    let origin = Wide::from(body.position);
    let center = origin + ((low + high) * 0.5).rotate(body.rotation)?;
    let half = (high - low) * 0.5;
    let [x, y, z] = [Vec3::X, Vec3::Y, Vec3::Z].map(|axis| Wide::from(axis).rotate(body.rotation));
    let axes = [x?, y?, z?];
    let extent = Wide(core::array::from_fn(|i| {
        (0..3).map(|j| axes[j].0[i].abs() * half.0[j]).sum()
    }));
    let scale = low.length().max(high.length()) + origin.length();
    ccd_padded_bounds(center - extent, center + extent, scale)
}

fn ccd_path_bounds(body: &RigidBody, start: Vec3) -> Option<Aabb> {
    #[cfg(test)]
    count_ccd_work(|work| work.path_bounds += 1);
    let start = Wide::from(start);
    let end = Wide::from(body.position);
    // An exact zero-height capsule is spherical and uses the existing
    // sphere sweep. Boxes and positive-height capsules still test only
    // their center path. Use the same geometry for the candidate bounds.
    let reach = match collision::spherical_geometry(body.shape) {
        ColliderShape::Sphere { radius } if radius.is_finite() && radius > 0.0 => f64::from(radius),
        ColliderShape::Sphere { .. } => return None,
        _ => 0.0,
    };
    let low = Wide(core::array::from_fn(|i| start.0[i].min(end.0[i]) - reach));
    let high = Wide(core::array::from_fn(|i| start.0[i].max(end.0[i]) + reach));
    let scale = start.length().max(end.length()) + (end - start).length() + reach;
    ccd_padded_bounds(low, high, scale)
}

struct MeshSweepIndex {
    bounds: Vec<Option<Aabb>>,
    tree: BoundsBvh,
    unbounded: Vec<usize>,
}

impl MeshSweepIndex {
    fn new(bounds: Vec<Option<Aabb>>) -> Self {
        let tree = BoundsBvh::new(
            bounds
                .iter()
                .enumerate()
                .filter_map(|(i, b)| b.map(|a| (i, a))),
        );
        let unbounded = bounds
            .iter()
            .enumerate()
            .filter_map(|(i, b)| b.is_none().then_some(i))
            .collect();
        #[cfg(test)]
        count_ccd_work(|work| work.nodes += tree.node_count());
        Self {
            bounds,
            tree,
            unbounded,
        }
    }

    fn candidates(&self, path: Aabb, out: &mut Vec<usize>) {
        out.clear();
        self.tree.search(
            |bounds| {
                #[cfg(test)]
                count_ccd_work(|work| work.bounds_checks += 1);
                bounds.touches(path)
            },
            |i| {
                #[cfg(test)]
                count_ccd_work(|work| work.bounds_checks += 1);
                if self.bounds[i].is_some_and(|b| b.touches(path)) {
                    out.push(i);
                }
                true
            },
        );
        // Invalid/unrepresentable surface bounds always use the old scan.
        out.extend_from_slice(&self.unbounded);
        // The original surface order is ascending BodyId. Preserve it
        // exactly, including simultaneous impact tie selection.
        out.sort_unstable();
    }
}

/// Deterministic 6-DOF 3D rigid-body physics world.
#[derive(Clone, Debug)]
pub struct PhysicsWorld {
    /// Constant gravity acceleration (default `(0, -9.81, 0)`).
    pub gravity: Vec3,
    /// Solver velocity iterations per step. Application code should bound
    /// this if a setting can be supplied by an untrusted caller.
    pub solver_iterations: usize,
    /// Enable velocity/angular sleeping for resting bodies. Dynamic bodies
    /// touching moving solid kinematics stay awake while driven. Imminent
    /// sleep of a co-moving dynamic load is also deferred along a sticking
    /// frictional contact path from a driven body, including the explicit
    /// dynamic endpoint of a commanded kinematic joint. An existing
    /// contact with a moving bounded solid kinematic also wakes a sleeping
    /// dynamic body before the support advances, even if their end poses no
    /// longer touch. A joint-connected dynamic island wakes together before
    /// solving constraints when a member wakes or a kinematic joint drives it.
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

    /// Adds a body and returns its [`BodyId`] without validating its public fields.
    /// Use [`RigidBody::try_dynamic`] to check primitive construction from
    /// external inputs before adding it.
    pub fn add_body(&mut self, body: RigidBody) -> BodyId {
        let id = BodyId(self.bodies.len());
        self.bodies.push(body);
        id
    }

    /// Adds a triangle mesh as fixed ground or walls for spheres, boxes and capsules.
    ///
    /// Only the front of the triangles is solid, where they turn counter-clockwise. Bodies
    /// slide over edges between faces that share their corner positions. If an awake, free,
    /// non-sensor dynamic body's center travels at least its radius (sphere/capsule)
    /// or smallest half-extent (box), the step also tests
    /// fast translation against fixed, solid mesh fronts: spheres and exact
    /// zero-height capsules sweep their full radius (including exposed edges
    /// and corners); boxes and positive-height capsules test their center path.
    /// It stops at the first crossing and hands contact response to the usual
    /// solver. Spherical impacts retain the analytic finite-feature contact
    /// even if the rounded end pose misses it; approaching front-side initial
    /// overlaps can be resolved at time zero. Rotation-only hits, jointed bodies,
    /// moving meshes, other collider pairings and sensors still use discrete
    /// detection. Use shorter fixed steps for those cases. The step does not
    /// repeatedly advance the remainder of the time after each swept impact.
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
    ///
    /// Direct edits are the caller's responsibility. In particular, wake a
    /// sleeping body when manually changing its pose, velocity or forces.
    /// The edit is not a swept movement or a contact validation.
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

    /// World bounds used by both the end-pose broadphase and the restricted
    /// old-pose support query.
    fn collider_bounds(&self, body: &RigidBody) -> Option<Aabb> {
        let mesh = match body.shape {
            ColliderShape::Mesh(id) => self.meshes.get(id.0),
            _ => None,
        };
        mesh.map_or_else(
            || body.world_aabb(),
            |mesh| collision::mesh_aabb(body, mesh),
        )
    }

    /// Wake dormant loads before a commanded solid support moves away.
    /// Examining only the end-pose contacts would miss a former overlap
    /// that the kinematic motion opened, leaving the load suspended.
    ///
    /// This is strictly an old-pose contact check, not swept collision
    /// detection. No old contact is added to the step's contact snapshot.
    fn wake_prior_kinematic_contacts(
        &mut self,
        held: &[(BodyId, BodyId)],
        groups: &mut Vec<usize>,
    ) {
        const SLEEPER: u64 = 1;
        const DRIVER: u64 = 2;
        const BOTH: u64 = SLEEPER | DRIVER;
        let role = |body: &RigidBody| {
            if body.is_sensor {
                0
            } else if body.inv_mass > 0.0 && body.is_sleeping {
                SLEEPER
            } else if kinematic_driving(body) && !matches!(body.shape, ColliderShape::Plane { .. })
            {
                // A plane's world equation does not follow its body pose.
                DRIVER
            } else {
                0
            }
        };
        // No allocations for a world lacking either role. Body fields are
        // public and can be edited between steps, so inspect current roles.
        let mut present = 0;
        for body in &self.bodies {
            present |= role(body);
            if present == BOTH {
                break;
            }
        }
        if present != BOTH {
            return;
        }
        let entries: Vec<_> = self
            .bodies
            .iter()
            .enumerate()
            .filter_map(|(i, body)| {
                let mask = role(body);
                if mask == 0 {
                    return None;
                }
                Some((BodyId(i), self.collider_bounds(body)?, mask))
            })
            .collect();
        if entries.iter().fold(0, |roles, entry| roles | entry.2) != BOTH {
            return;
        }

        // Only driver/sleeper pairs, not a Cartesian scan or materialized
        // all-pairs vector. The exact old-pose narrowphase excludes touching
        // bounds whose shapes miss. Joined pairs retain their collision filter.
        let tree = BoundsBvh::new(entries.iter().enumerate().map(|(i, entry)| (i, entry.1)));
        let mut waking = Vec::<bool>::new();
        let mut probe = Vec::new();
        tree.pairs_with_groups(
            |i| {
                let mask = entries[i].2;
                (mask, if mask == DRIVER { SLEEPER } else { 0 })
            },
            |i, j| {
                let ((a, aabb, mask), (b, bb, _)) = (entries[i], entries[j]);
                let target = if mask == SLEEPER { a } else { b };
                if waking.get(target.0).copied().unwrap_or(false) || !aabb.touches(bb) {
                    return;
                }
                let (a, b) = (a.min(b), a.max(b));
                if held.binary_search(&(a, b)).is_ok() {
                    return;
                }
                probe.clear();
                collision::collide_pair(
                    a,
                    &self.bodies[a.0],
                    b,
                    &self.bodies[b.0],
                    &self.meshes,
                    &mut probe,
                );
                if !probe.is_empty() {
                    if waking.is_empty() {
                        waking.resize(self.bodies.len(), false);
                    }
                    waking[target.0] = true;
                }
            },
        );
        if waking.is_empty() {
            return;
        }

        // Joint-connected dynamic bodies answer together in the first
        // integrated substep. Reuse this map in the later joint solver.
        if !held.is_empty() {
            *groups = self.joined_groups();
            let mut waking_groups = vec![false; self.bodies.len()];
            for (i, &wake) in waking.iter().enumerate() {
                waking_groups[groups[i]] |= wake;
            }
            for (i, &group) in groups.iter().enumerate() {
                if waking_groups[group] && self.bodies[i].inv_mass > 0.0 {
                    waking[i] = true;
                }
            }
        }
        // Marking and committing in BodyId order keeps traversal order out of
        // the simulation state.
        for (body, wake) in self.bodies.iter_mut().zip(waking) {
            if wake {
                body.wake();
            }
        }
    }

    /// A joint is an explicit constraint, so a commanded kinematic end
    /// wakes a sleeping dynamic load even without a solid contact.
    /// Collect actual explicit endpoints for the sleep-stage sticking rule,
    /// separately from the end-pose solid-contact wake seeds.
    fn wake_kinematic_joint_loads(&mut self, collect_transport_seeds: bool) -> Vec<BodyId> {
        let mut driven = Vec::new();
        for (joint, _) in self.joints.iter().flatten() {
            let (a, b) = (joint.body_a.0, joint.body_b.0);
            for (driver, load) in [(a, b), (b, a)] {
                if kinematic_driving(&self.bodies[driver]) && self.bodies[load].inv_mass > 0.0 {
                    if self.bodies[load].is_sleeping {
                        self.bodies[load].wake();
                    }
                    if collect_transport_seeds {
                        driven.push(BodyId(load));
                    }
                }
            }
        }
        driven
    }

    /// Wake dynamic joint peers before a constraint sees them as fixed.
    /// Each group representative is itself a dynamic body when the group
    /// joins multiple bodies. First signal its awake state, then wake the
    /// other dormant members. No allocation, no reset of already-awake
    /// timers, and no merging of separate loads through an immovable anchor.
    fn wake_active_joint_groups(&mut self, groups: &[usize], mut record: impl FnMut(BodyId)) {
        for (i, &root) in groups.iter().enumerate() {
            if i != root
                && self.bodies[i].inv_mass > 0.0
                && !self.bodies[i].is_sleeping
                && self.bodies[root].is_sleeping
            {
                self.bodies[root].wake();
                record(BodyId(root));
            }
        }
        for (i, &root) in groups.iter().enumerate() {
            if i != root
                && self.bodies[i].inv_mass > 0.0
                && self.bodies[i].is_sleeping
                && !self.bodies[root].is_sleeping
            {
                self.bodies[i].wake();
                record(BodyId(i));
            }
        }
    }

    /// Wake the previously dormant dynamic contact component reached by an
    /// energetic dynamic impact or an actual moving kinematic contact.
    /// Sensors and fixed solids are not spatial wake partners.
    ///
    /// End poses are unchanged. The bounded tree contains formerly dormant
    /// dynamics and actual driven seeds, not arbitrary active bodies.
    /// Existing exact contact edges may connect through awake intermediaries
    /// without another spatial query. Omitted dormant pairs still require
    /// exact narrowphase; directly connected joint members wake with them.
    /// Return original dynamic wake targets with restored contacts and the
    /// reached component labels for selective fixed-support timer handling.
    fn restore_woken_dynamic_contacts(
        &mut self,
        awakened: &mut Vec<BodyId>,
        wake_sources: &[(BodyId, BodyId)],
        kinematic_driven: &[bool],
        held: &[(BodyId, BodyId)],
        groups: &[usize],
    ) -> (Vec<BodyId>, Vec<usize>) {
        if wake_sources.is_empty() && kinematic_driven.is_empty() {
            return (Vec::new(), Vec::new());
        }
        let spatial_dynamic =
            |body: &RigidBody| body.inv_mass > 0.0 && !body.is_sensor && !body.is_kinematic;
        if awakened.is_empty()
            && !self
                .bodies
                .iter()
                .any(|body| body.is_sleeping && spatial_dynamic(body))
        {
            return (Vec::new(), Vec::new());
        }
        awakened.sort_unstable();
        awakened.dedup();
        let root = |id: BodyId| groups.get(id.0).copied().unwrap_or(id.0);
        let mut seed_groups: Vec<_> = wake_sources
            .iter()
            .map(|&(_, target)| root(target))
            .collect();
        seed_groups.sort_unstable();
        seed_groups.dedup();

        // Snapshot which dynamics slept when the ordinary candidate pass
        // ran. Actual end-pose driven bodies may already be awake (e.g. the
        // old-pose kinematic support check). Do not seed departed supports.
        let was_dormant = |id: BodyId, body: &RigidBody| {
            body.inv_mass > 0.0 && (body.is_sleeping || awakened.binary_search(&id).is_ok())
        };
        let driven = |id: BodyId| kinematic_driven.get(id.0).copied().unwrap_or(false);
        let mut seeds: Vec<_> = awakened
            .iter()
            .copied()
            .filter(|&id| {
                spatial_dynamic(&self.bodies[id.0]) && seed_groups.binary_search(&root(id)).is_ok()
            })
            .collect();
        seeds.extend(
            kinematic_driven
                .iter()
                .enumerate()
                .filter_map(|(i, &is_driven)| {
                    (is_driven && spatial_dynamic(&self.bodies[i])).then_some(BodyId(i))
                }),
        );
        seeds.sort_unstable();
        seeds.dedup();
        if seeds.is_empty() {
            return (Vec::new(), Vec::new());
        }
        let mut entries: Vec<_> = self
            .broadphase
            .boxes
            .iter()
            .filter_map(|&(id, aabb)| {
                let body = &self.bodies[id.0];
                let dormant = was_dormant(id, body);
                (spatial_dynamic(body) && (dormant || driven(id))).then_some((id, aabb, dormant))
            })
            .collect();
        if entries.len() < 2 || !entries.iter().any(|entry| entry.2) {
            return (Vec::new(), Vec::new());
        }
        entries.sort_unstable_by_key(|entry| entry.0);
        let tree = BoundsBvh::new(entries.iter().enumerate().map(|(i, entry)| (i, entry.1)));

        // Joint membership is indexed once, only on this actual wake path.
        // The root map joins dynamic bodies, never separate fixed anchors.
        let mut members: Vec<_> = if groups.is_empty() {
            Vec::new()
        } else {
            self.bodies
                .iter()
                .enumerate()
                .filter_map(|(i, body)| {
                    let id = BodyId(i);
                    (was_dormant(id, body) || driven(id)).then_some((groups[i], id))
                })
                .collect()
        };
        members.sort_unstable();
        let mut expanded_groups = if members.is_empty() {
            Vec::new()
        } else {
            vec![false; self.bodies.len()]
        };
        let mut present: Vec<_> = self
            .last_contacts
            .iter()
            .map(|c| (c.body_a.min(c.body_b), c.body_a.max(c.body_b)))
            .collect();
        present.sort_unstable();
        present.dedup();
        // Traverse ordinary awake intermediaries only along contacts
        // already proven by narrowphase. No new spatial query on them.
        // Fixed, kinematic and sensor bodies cannot bridge dynamic islands.
        let mut adjacent: Vec<_> = present
            .iter()
            .copied()
            .filter(|&(a, b)| {
                spatial_dynamic(&self.bodies[a.0])
                    && spatial_dynamic(&self.bodies[b.0])
                    && held.binary_search(&(a, b)).is_err()
            })
            .flat_map(|(a, b)| [(a, b), (b, a)])
            .collect();
        adjacent.sort_unstable();

        const UNASSIGNED: usize = usize::MAX;
        let mut labels = vec![UNASSIGNED; self.bodies.len()];
        let mut processed = vec![false; self.bodies.len()];
        let mut queue = Vec::new();
        let mut candidates = Vec::new();
        let mut restored = Vec::new();
        let mut added_by_component = Vec::new();
        // Label on enqueue, wake only a body that is still dormant, and
        // keep the awakened list for the existing fixed-support restore.
        let enqueue = |id: BodyId,
                       component: usize,
                       labels: &mut [usize],
                       queue: &mut Vec<BodyId>,
                       bodies: &mut [RigidBody],
                       awakened: &mut Vec<BodyId>| {
            if labels[id.0] == UNASSIGNED {
                labels[id.0] = component;
                if bodies[id.0].is_sleeping {
                    bodies[id.0].wake();
                    awakened.push(id);
                }
                queue.push(id);
            }
        };
        for seed in seeds {
            if labels[seed.0] != UNASSIGNED {
                continue;
            }
            let component = added_by_component.len();
            let before = restored.len();
            queue.clear();
            enqueue(
                seed,
                component,
                &mut labels,
                &mut queue,
                &mut self.bodies,
                awakened,
            );
            let mut cursor = 0;
            while let Some(&id) = queue.get(cursor) {
                cursor += 1;
                // A joint-linked member may have no bounded solid itself;
                // still expand its explicit dynamic island once.
                if !expanded_groups.is_empty() {
                    let group = root(id);
                    if !expanded_groups[group] {
                        expanded_groups[group] = true;
                        let start = members.partition_point(|m| m.0 < group);
                        let end = members.partition_point(|m| m.0 <= group);
                        for &(_, peer) in &members[start..end] {
                            enqueue(
                                peer,
                                component,
                                &mut labels,
                                &mut queue,
                                &mut self.bodies,
                                awakened,
                            );
                        }
                    }
                }

                let start = adjacent.partition_point(|edge| edge.0 < id);
                let end = adjacent.partition_point(|edge| edge.0 <= id);
                for &(_, peer) in &adjacent[start..end] {
                    enqueue(
                        peer,
                        component,
                        &mut labels,
                        &mut queue,
                        &mut self.bodies,
                        awakened,
                    );
                }

                processed[id.0] = true;
                let Ok(index) = entries.binary_search_by_key(&id, |entry| entry.0) else {
                    continue;
                };
                let (_, bounds, dormant) = entries[index];
                candidates.clear();
                tree.search(
                    |node| node.touches(bounds),
                    |other| {
                        candidates.push(other);
                        true
                    },
                );
                candidates.sort_unstable();
                candidates.dedup();
                for &other_index in &candidates {
                    let (other, other_bounds, other_dormant) = entries[other_index];
                    if processed[other.0]
                        || !(dormant || other_dormant)
                        || !bounds.touches(other_bounds)
                    {
                        continue;
                    }
                    let (a, b) = (id.min(other), id.max(other));
                    if held.binary_search(&(a, b)).is_ok() || present.binary_search(&(a, b)).is_ok()
                    {
                        continue;
                    }
                    let first = restored.len();
                    collision::collide_pair(
                        a,
                        &self.bodies[a.0],
                        b,
                        &self.bodies[b.0],
                        &self.meshes,
                        &mut restored,
                    );
                    if restored.len() > first {
                        enqueue(
                            other,
                            component,
                            &mut labels,
                            &mut queue,
                            &mut self.bodies,
                            awakened,
                        );
                    }
                }
            }
            added_by_component.push(restored.len() > before);
        }

        // Only actual restored dormant contacts synchronize their original
        // dynamic wake source's rest timer. Unrelated seeds stay untouched.
        let mut supported: Vec<_> = wake_sources
            .iter()
            .filter_map(|&(_, target)| {
                added_by_component
                    .get(labels[target.0])
                    .copied()
                    .unwrap_or(false)
                    .then_some(target)
            })
            .collect();
        supported.sort_unstable();
        supported.dedup();
        // Stable sort keeps each narrowphase manifold's internal order.
        restored.sort_by_key(|c| (c.body_a.min(c.body_b), c.body_a.max(c.body_b)));
        self.merge_restored_contacts(restored);
        (supported, labels)
    }

    /// Restore fixed-solid contacts that were deliberately pruned while a
    /// dynamic body was asleep, but became eligible with a contact wake.
    /// Poses are unchanged since the first narrowphase. This is neither a
    /// second integration nor a new swept/contact-wake chain.
    fn restore_woken_static_contacts(
        &mut self,
        awakened: &mut Vec<BodyId>,
        held: &[(BodyId, BodyId)],
        planes: &[BodyId],
    ) -> Vec<BodyId> {
        if awakened.is_empty() {
            return Vec::new();
        }
        awakened.sort_unstable();
        awakened.dedup();
        // Bounded pairs are unique and planes have no bounded tree entry.
        // Keeping the IDs unique also makes the plane candidates unique.
        let mut pairs = self.broadphase.woken_static_pairs(&self.bodies, awakened);
        for &plane in planes {
            if !fixed_solid(&self.bodies[plane.0]) {
                continue;
            }
            for &id in awakened.iter() {
                let body = &self.bodies[id.0];
                if !body.is_sensor && body.inv_mass > 0.0 {
                    pairs.push((id, plane));
                }
            }
        }
        if pairs.is_empty() {
            return Vec::new();
        }
        // Retain the original directly-jointed exclusions and defend
        // against duplicate manifold groups (including swept contacts).
        let mut present: Vec<_> = self
            .last_contacts
            .iter()
            .map(|c| (c.body_a.min(c.body_b), c.body_a.max(c.body_b)))
            .collect();
        present.sort_unstable();
        present.dedup();
        let mut restored = Vec::new();
        let mut supported = Vec::new();
        for (a, b) in pairs {
            let key = (a.min(b), a.max(b));
            if held.binary_search(&key).is_ok() {
                continue;
            }
            if present.binary_search(&key).is_ok() {
                continue;
            }
            let before = restored.len();
            collision::collide_pair(
                a,
                &self.bodies[a.0],
                b,
                &self.bodies[b.0],
                &self.meshes,
                &mut restored,
            );
            if restored.len() > before {
                supported.push(if self.bodies[a.0].inv_mass > 0.0 {
                    a
                } else {
                    b
                });
            }
        }
        self.merge_restored_contacts(restored);
        supported
    }

    fn merge_restored_contacts(&mut self, restored: Vec<ContactManifold>) {
        if restored.is_empty() {
            return;
        }
        // The ordinary bounded candidates are sorted by canonical BodyId
        // pair; planes follow by plane ID then dynamic body ID. Insert the
        // recovered groups in that order without ever reordering existing
        // contacts (including their swept-feature replacement order).
        let bodies = &self.bodies;
        let order = |c: &ContactManifold| {
            if matches!(bodies[c.body_b.0].shape, ColliderShape::Plane { .. }) {
                (1, c.body_b, c.body_a)
            } else if matches!(bodies[c.body_a.0].shape, ColliderShape::Plane { .. }) {
                (1, c.body_a, c.body_b)
            } else {
                (0, c.body_a.min(c.body_b), c.body_a.max(c.body_b))
            }
        };
        let mut merged = Vec::with_capacity(self.last_contacts.len() + restored.len());
        let mut restored = restored.into_iter().peekable();
        for contact in self.last_contacts.drain(..) {
            while restored
                .peek()
                .is_some_and(|new| order(new) < order(&contact))
            {
                merged.push(restored.next().unwrap());
            }
            merged.push(contact);
        }
        merged.extend(restored);
        self.last_contacts = merged;
    }

    /// Defer imminent sleep of sticking, co-moving dynamic loads on the
    /// exact current contact paths reached by a solid-contact-driven body
    /// or an explicit commanded kinematic joint endpoint. Ordinary awake
    /// timers otherwise continue to accumulate as before.
    ///
    /// A low-speed transported body that sleeps loses a tangential advance
    /// before its next contact wake, and can lose another advance while
    /// friction restores velocity. Never change an already sleeping body or
    /// a contact-solver input here. No new spatial query, no general
    /// all-contact island wake, and no work in worlds without actual drive.
    fn defer_sticking_transport_sleep(
        &mut self,
        kinematic_driven: &[bool],
        joint_driven: &[BodyId],
    ) {
        if kinematic_driven.is_empty() && joint_driven.is_empty() {
            return;
        }
        let threshold = self.sleep_time_threshold;
        let pending = |body: &RigidBody| {
            transport_dynamic(body)
                && body.velocity != Vec3::ZERO
                && body.sleep_timer > 0.0
                && body.sleep_timer >= threshold
        };
        if !self.bodies.iter().any(pending) {
            return;
        }

        // Component labels are required only for a step that could actually
        // put an indirectly moving dynamic to sleep. Use the existing exact
        // manifold set (already filtered for held pairs and sensors).
        let mut groups: Vec<_> = (0..self.bodies.len()).collect();
        fn root(groups: &mut [usize], mut i: usize) -> usize {
            while groups[i] != i {
                groups[i] = groups[groups[i]];
                i = groups[i];
            }
            i
        }
        for contact in &self.last_contacts {
            if sticking_transport_contact(contact, &self.bodies) {
                let a = root(&mut groups, contact.body_a.0);
                let b = root(&mut groups, contact.body_b.0);
                groups[a.max(b)] = a.min(b);
            }
        }
        let mut driven = vec![false; self.bodies.len()];
        for (i, &is_driven) in kinematic_driven.iter().enumerate() {
            if is_driven && transport_dynamic(&self.bodies[i]) {
                driven[root(&mut groups, i)] = true;
            }
        }
        // An explicit kinematic joint can drive its dynamic endpoint without
        // any geometric contact with the kinematic. Seed only that endpoint,
        // not arbitrary joint peers or the spatial contact-wake restoration.
        // Duplicate endpoints from multiple joints are harmless.
        for &id in joint_driven {
            if transport_dynamic(&self.bodies[id.0]) {
                driven[root(&mut groups, id.0)] = true;
            }
        }
        for (i, body) in self.bodies.iter_mut().enumerate() {
            if pending(body) && driven[root(&mut groups, i)] {
                body.sleep_timer = 0.0;
            }
        }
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

    /// Solid contacts generated during the most recent valid [`Self::step`].
    /// These are solver inputs (including recovered swept sphere contacts),
    /// not a fresh query of the final corrected poses. Inactive/sleeping
    /// pairs may be omitted. Fixed-solid contacts of dynamics woken by the
    /// contact pass are restored from the same end poses before solving.
    /// Energetic dynamic impacts and actual moving kinematic contacts also
    /// wake and restore the contacting formerly dormant dynamic component,
    /// including via existing exact contacts through awake intermediaries.
    /// Ordinary active-active pairs are not regenerated.
    #[must_use]
    pub fn last_contacts(&self) -> &[ContactManifold] {
        &self.last_contacts
    }

    /// Detected sensor/trigger pairs during the most recent valid [`Self::step`].
    /// A sensor tests a movable solid, including a sleeping dynamic body,
    /// subject to the supported shape pair and joint filters. Sensor-sensor
    /// and sensor-static-solid pairs are omitted. This is a discrete overlap
    /// snapshot, not a swept event history or a set of enter/exit callbacks.
    #[must_use]
    pub fn trigger_overlaps(&self) -> &[(BodyId, BodyId)] {
        &self.trigger_overlaps
    }

    /// Remaining sub-frame time held by the fixed-timestep accumulator,
    /// rounded to f32 for the public API.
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
    /// Nonfinite or nonpositive intervals and a zero cap leave the world and
    /// accumulator unchanged. Choose a bounded cap for external frame times.
    ///
    /// ```
    /// use tria_physics::PhysicsWorld;
    /// let mut world = PhysicsWorld::default();
    /// let dt = 1.0 / 64.0; // exactly representable
    /// assert_eq!(world.step_fixed(dt / 2.0, dt, 4), 0);
    /// assert_eq!(world.accumulator(), dt / 2.0);
    /// assert_eq!(world.step_fixed(dt / 2.0, dt, 4), 1);
    /// assert_eq!(world.step_fixed(1.0, dt, 4), 4); // cap discards excess
    /// assert_eq!(world.accumulator(), 0.0);
    /// ```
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

    /// Casts a ray against all non-sensor colliders, returning the closest hit.
    /// A finite, nonzero direction is normalized internally; `max_dist` is an
    /// inclusive, finite, nonnegative distance in world units. Invalid query
    /// input or no hit returns `None`. Equal internal hit distances select the
    /// lower [`BodyId`], before the public distance is rounded to f32.
    ///
    /// A sphere, box or capsule containing the origin reports distance zero,
    /// the origin as the point, and a representative outward direction.
    /// Meshes and planes are two-sided surface queries, regardless of their
    /// one-sided contact behavior: their normals face against the ray.
    ///
    /// ```
    /// use tria_math::Vec3;
    /// use tria_physics::{PhysicsWorld, RigidBody};
    /// let mut world = PhysicsWorld::default();
    /// let plane = world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
    /// let hit = world.raycast(-Vec3::Y, Vec3::Y * 7.0, 1.0).unwrap();
    /// assert_eq!((hit.body, hit.distance, hit.point, hit.normal),
    ///            (plane, 1.0, Vec3::ZERO, -Vec3::Y));
    /// assert!(world.raycast(-Vec3::Y, Vec3::Y, 0.99).is_none());
    /// let ball = world.add_body(RigidBody::static_sphere(Vec3::X, 0.5));
    /// let inside = world.raycast(Vec3::X, Vec3::Z, 0.0).unwrap();
    /// assert_eq!((inside.body, inside.distance, inside.point),
    ///            (ball, 0.0, Vec3::X));
    /// ```
    #[must_use]
    pub fn raycast(&self, origin: Vec3, dir: Vec3, max_dist: f32) -> Option<RaycastHit> {
        self.raycast_filtered(origin, dir, max_dist, |_, _| true)
    }

    /// Casts a ray against included non-sensor colliders, returning the closest hit.
    ///
    /// The predicate receives a world-local body ID and a shared reference to
    /// the body. Returning `true` includes that collider in this query.
    /// Sensors are excluded before the predicate is called. Invalid ray
    /// inputs return `None` without invoking the predicate. A predicate should
    /// not depend on how many times it is evaluated.
    ///
    /// Direction normalization, the inclusive maximum distance, precise
    /// nearest-hit ordering (lower included ID on exact ties), inside-solid
    /// hits and surface normals have the same contract as [`Self::raycast`].
    /// Filtering affects only this query, not contacts, triggers or body state.
    ///
    /// ```
    /// use tria_math::Vec3;
    /// use tria_physics::{PhysicsWorld, RigidBody};
    /// let mut world = PhysicsWorld::default();
    /// let controller = world.add_body(RigidBody::dynamic_capsule(Vec3::Y, 0.25, 0.5, 1.0));
    /// let ground = world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
    /// let hit = world
    ///     .raycast_filtered(Vec3::Y, -Vec3::Y * 7.0, 1.0, |id, _| id != controller)
    ///     .unwrap();
    /// assert_eq!((hit.body, hit.distance, hit.point), (ground, 1.0, Vec3::ZERO));
    /// ```
    #[must_use]
    pub fn raycast_filtered(
        &self,
        origin: Vec3,
        dir: Vec3,
        max_dist: f32,
        mut include: impl FnMut(BodyId, &RigidBody) -> bool,
    ) -> Option<RaycastHit> {
        if !origin.is_finite() || !max_dist.is_finite() || max_dist < 0.0 {
            return None;
        }
        let origin = Wide::from(origin);
        let raw_dir = Wide::from(dir);
        let unit_dir = raw_dir.unit()?;
        let mut best: Option<(f64, RaycastHit)> = None;
        for (i, body) in self.bodies.iter().enumerate() {
            let id = BodyId(i);
            if body.is_sensor || !include(id, body) {
                continue;
            }
            let limit = best.map_or(f64::from(max_dist), |h| h.0);
            if let Some(hit) =
                collision::raycast_body(id, body, &self.meshes, origin, unit_dir, raw_dir, limit)
                && best.is_none_or(|b| hit.0 < b.0)
            {
                best = Some(hit);
            }
        }
        best.map(|(_, hit)| hit)
    }

    /// Casts a ray against included non-sensor colliders, returning each
    /// body's nearest entry along the ray.
    ///
    /// Returns at most one hit per original body ID (including only the
    /// nearest triangle of each mesh collider), ordered by ascending internal
    /// hit distance, then ascending [`BodyId`] on exact numeric ties.
    /// Sorting and the inclusive cutoff use the existing widened ray distance,
    /// not the rounded public `f32` distance. Signed zeros compare equal,
    /// while each returned hit retains its ordinary distance and point bits.
    ///
    /// Direction normalization, inside-solid hits, two-sided surface normals,
    /// sensor exclusion before the predicate, and inclusion semantics match
    /// [`Self::raycast_filtered`]. Invalid inputs return an empty vector
    /// without calling the predicate. The query reads current body poses,
    /// without changing contacts, triggers, body state or accumulated time.
    /// It is not an all-surface, exit-hit or swept-volume query.
    #[must_use]
    pub fn raycast_all_filtered(
        &self,
        origin: Vec3,
        dir: Vec3,
        max_dist: f32,
        mut include: impl FnMut(BodyId, &RigidBody) -> bool,
    ) -> Vec<RaycastHit> {
        if !origin.is_finite() || !max_dist.is_finite() || max_dist < 0.0 {
            return Vec::new();
        }
        let origin = Wide::from(origin);
        let raw_dir = Wide::from(dir);
        let Some(unit_dir) = raw_dir.unit() else {
            return Vec::new();
        };
        let limit = f64::from(max_dist);
        let mut hits = Vec::new();
        for (i, body) in self.bodies.iter().enumerate() {
            let id = BodyId(i);
            if body.is_sensor || !include(id, body) {
                continue;
            }
            if let Some(hit) =
                collision::raycast_body(id, body, &self.meshes, origin, unit_dir, raw_dir, limit)
            {
                hits.push(hit);
            }
        }
        // raycast_body admits only finite distances. Numeric equality must
        // precede total_cmp so +0 and -0 tie as in the scalar nearest query.
        hits.sort_unstable_by(|a, b| {
            if a.0 == b.0 {
                a.1.body.cmp(&b.1.body)
            } else {
                a.0.total_cmp(&b.0)
            }
        });
        hits.into_iter().map(|(_, hit)| hit).collect()
    }

    /// Finds original body IDs whose closed sphere, box or capsule volume
    /// intersects a world-space query sphere. The query reads current poses,
    /// including sleeping, static, kinematic and sensor bodies.
    ///
    /// The predicate receives an overlapping supported primitive and its ID;
    /// return true to include it. Results are unique and in ascending ID order.
    /// The finite nonnegative radius is inclusive; zero is a point query.
    /// Invalid query inputs return an empty list without invoking the predicate.
    /// Unusable primitive geometry, planes and triangle meshes are skipped.
    ///
    /// Spherical boundaries use the sign of the exact represented-input
    /// polynomial when the widened ordinary calculation is uncertain.
    /// Oriented boxes and positive-height capsules use widened local distance
    /// arithmetic with the represented normalized quaternion, not exact
    /// arithmetic for arbitrary ill-conditioned transforms. This is a static
    /// read-only query, not a contact pass, broadphase cache, or shape cast.
    /// Body state, existing contacts and trigger snapshots are unchanged.
    #[must_use]
    pub fn overlap_sphere_primitives_filtered(
        &self,
        center: Vec3,
        radius: f32,
        mut include: impl FnMut(BodyId, &RigidBody) -> bool,
    ) -> Vec<BodyId> {
        if !center.is_finite() || !radius.is_finite() || radius < 0.0 {
            return Vec::new();
        }
        let center = Wide::from(center);
        let radius = f64::from(radius);
        self.bodies
            .iter()
            .enumerate()
            .filter_map(|(index, body)| {
                let id = BodyId(index);
                (primitive_overlap::overlaps(body, center, radius) && include(id, body))
                    .then_some(id)
            })
            .collect()
    }

    /// Finds the original body IDs whose closed sphere, box or capsule
    /// volume intersects a sphere swept along the closed straight segment
    /// from `start` to `end`, using current body poses only.
    ///
    /// The finite nonnegative radius is inclusive; zero sweeps a point.
    /// A zero-length segment uses [`Self::overlap_sphere_primitives_filtered`]
    /// exactly. Results are unique in ascending ID order. The predicate is
    /// invoked only on overlapping usable supported primitives, including
    /// sensors, sleeping, static and kinematic bodies. Invalid query values
    /// return an empty vector without invoking the predicate. Unusable
    /// geometry, planes and triangle meshes are skipped.
    ///
    /// Endpoint tests retain the static query's semantics. Interior
    /// comparisons use widened local geometry and conservative rational
    /// candidate certificates, with no expanded radius. Ill-conditioned
    /// or unrepresentable boundary comparisons can be rejected. This is
    /// an occupancy query, not a time-of-impact or contact query, a solver
    /// step, or an event stream. No state or snapshots are changed.
    #[must_use]
    pub fn overlap_swept_sphere_primitives_filtered(
        &self,
        start: Vec3,
        end: Vec3,
        radius: f32,
        mut include: impl FnMut(BodyId, &RigidBody) -> bool,
    ) -> Vec<BodyId> {
        if !start.is_finite() || !end.is_finite() || !radius.is_finite() || radius < 0.0 {
            return Vec::new();
        }
        if start == end {
            return self.overlap_sphere_primitives_filtered(start, radius, include);
        }
        // Finite lexicographic ordering makes reversed paths use the same
        // represented arithmetic (including equal signed-zero coordinates).
        let (start, end) = if start.to_array() > end.to_array() {
            (end, start)
        } else {
            (start, end)
        };
        let start = Wide::from(start);
        let end = Wide::from(end);
        let radius = f64::from(radius);
        self.bodies
            .iter()
            .enumerate()
            .filter_map(|(index, body)| {
                let id = BodyId(index);
                (primitive_overlap::swept_overlaps(body, start, end, radius) && include(id, body))
                    .then_some(id)
            })
            .collect()
    }

    /// Finds original body IDs whose admitted closed triangle mesh surface
    /// intersects a world-space query sphere, using the current body pose.
    ///
    /// Both windings and closed faces, edges and vertices are included.
    /// This is a surface query, not an inside test for a closed mesh shell.
    /// The finite nonnegative radius is inclusive; zero queries a point.
    /// Results are unique in ascending ID order. The predicate is invoked
    /// once per overlapping usable mesh body, including sensors and sleeping,
    /// fixed or kinematic bodies. Invalid queries return an empty vector
    /// without invoking the predicate. Other collider shapes, missing meshes
    /// and unusable mesh poses are skipped.
    ///
    /// Only triangles admitted by the physics mesh constructor participate.
    /// The prepared local BVH is reused and distance candidates use widened
    /// represented normalized poses and conservative rational certificates,
    /// without expanding the radius. Ill-conditioned or unrepresentable
    /// candidates may be rejected. This does not change collision winding,
    /// contact resolution, body state, trigger snapshots or accumulated time.
    #[must_use]
    pub fn overlap_sphere_mesh_surfaces_filtered(
        &self,
        center: Vec3,
        radius: f32,
        mut include: impl FnMut(BodyId, &RigidBody) -> bool,
    ) -> Vec<BodyId> {
        if !center.is_finite() || !radius.is_finite() || radius < 0.0 {
            return Vec::new();
        }
        let center = Wide::from(center);
        let radius = f64::from(radius);
        self.bodies
            .iter()
            .enumerate()
            .filter_map(|(index, body)| {
                let ColliderShape::Mesh(mesh_id) = body.shape else {
                    return None;
                };
                let mesh = self.meshes.get(mesh_id.0)?;
                let query = primitive_overlap::MeshSphereQuery::new(body, center, radius)?;
                let id = BodyId(index);
                (mesh.overlaps_sphere_surface(&query) && include(id, body)).then_some(id)
            })
            .collect()
    }

    /// Finds original body IDs whose admitted closed triangle surfaces
    /// intersect a sphere swept along the closed straight segment from
    /// `start` to `end`, using current body poses only.
    ///
    /// Both windings and closed faces, edges and vertices participate. The
    /// finite nonnegative radius is inclusive; zero sweeps a point, and a
    /// zero-length segment uses [`Self::overlap_sphere_mesh_surfaces_filtered`]
    /// exactly. A closed shell is a surface, not a filled solid. Results
    /// are unique and in ascending original ID order. The predicate is
    /// invoked once per overlapping usable mesh, including sensors and
    /// sleeping, fixed or kinematic bodies. Invalid query values return an
    /// empty vector without invoking the predicate. Other collider shapes,
    /// missing meshes and unusable mesh poses are skipped.
    ///
    /// Only triangles admitted by the physics mesh constructor participate.
    /// The prepared local BVH is reused. Endpoint tests use the existing
    /// static surface query; interior candidates use conservative rational
    /// distance certificates in widened represented normalized poses, with
    /// no expanded radius. Ill-conditioned or unrepresentable comparisons
    /// may be rejected. This occupancy query is not time of impact, a shape
    /// cast, continuous collision detection or a contact/solver step. No
    /// body state, joints, contact/trigger snapshots or accumulated time
    /// are changed.
    #[must_use]
    pub fn overlap_swept_sphere_mesh_surfaces_filtered(
        &self,
        start: Vec3,
        end: Vec3,
        radius: f32,
        mut include: impl FnMut(BodyId, &RigidBody) -> bool,
    ) -> Vec<BodyId> {
        if !start.is_finite() || !end.is_finite() || !radius.is_finite() || radius < 0.0 {
            return Vec::new();
        }
        if start == end {
            return self.overlap_sphere_mesh_surfaces_filtered(start, radius, include);
        }
        // Same finite lexicographic endpoint policy as the primitive sweep.
        let (start, end) = if start.to_array() > end.to_array() {
            (end, start)
        } else {
            (start, end)
        };
        let start = Wide::from(start);
        let end = Wide::from(end);
        let radius = f64::from(radius);
        self.bodies
            .iter()
            .enumerate()
            .filter_map(|(index, body)| {
                let ColliderShape::Mesh(mesh_id) = body.shape else {
                    return None;
                };
                let mesh = self.meshes.get(mesh_id.0)?;
                let query = primitive_overlap::MeshSweptSphereQuery::new(body, start, end, radius)?;
                let id = BodyId(index);
                (mesh.overlaps_swept_sphere_surface(&query) && include(id, body)).then_some(id)
            })
            .collect()
    }

    /// Recover crossings that an end-pose AABB would miss. Only gather static mesh
    /// transforms if a dynamic body actually traveled far enough to need the test.
    fn stop_mesh_crossings(&mut self, moving: &[(usize, Vec3)]) -> Vec<ContactManifold> {
        self.stop_mesh_crossings_mode(moving, true)
    }

    fn stop_mesh_crossings_mode(
        &mut self,
        moving: &[(usize, Vec3)],
        allow_index: bool,
    ) -> Vec<ContactManifold> {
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
        // For a handful of sweeps or meshes, the linear walk is cheaper
        // than preparing a tree. Require enough sweeps to amortize the
        // O(surfaces * log surfaces) median-split construction, even in a
        // large mostly-static scene. Build just once for a larger mixed world.
        let index = if allow_index
            && surfaces.len() >= 32
            && moving.len() >= 2 * surfaces.len().ilog2() as usize
            && surfaces.len().saturating_mul(moving.len()) >= 4096
        {
            let bounds: Vec<_> = surfaces
                .iter()
                .map(|(id, mesh, ..)| {
                    #[cfg(test)]
                    count_ccd_work(|work| work.builds += 1);
                    ccd_mesh_bounds(&self.bodies[id.0], mesh)
                })
                .collect();
            let mut finite = bounds.iter().filter_map(|b| *b);
            let first = finite.next();
            let common = first.and_then(|b| {
                finite.try_fold(b, |a, b| {
                    #[cfg(test)]
                    count_ccd_work(|work| work.common_checks += 1);
                    Aabb::new(a.min().max(b.min()), a.max().min(b.max()))
                })
            });
            // If every path reaches the common intersection of *all*
            // bounded surfaces, none can possibly be culled. In that case
            // avoid building/traversing a useless tree.
            let no_culling = common.is_some_and(|common| {
                moving.iter().all(|&(i, start)| {
                    #[cfg(test)]
                    count_ccd_work(|work| work.bounds_checks += 1);
                    ccd_path_bounds(&self.bodies[i], start).is_none_or(|path| path.touches(common))
                })
            });
            if first.is_none() || no_culling {
                None
            } else {
                Some(MeshSweepIndex::new(bounds))
            }
        } else {
            None
        };
        let mut candidates = Vec::new();
        let mut contacts = Vec::new();
        for &(i, start) in moving {
            let body = &mut self.bodies[i];
            let delta = Wide::from(body.position) - Wide::from(start);
            let length = delta.length();
            let Some(direction) = delta.unit().map(Wide::narrow) else {
                continue;
            };
            let mut limit = length;
            let radius = match collision::spherical_geometry(body.shape) {
                ColliderShape::Sphere { radius } => Some(radius),
                _ => None,
            };
            let mut hit = None;
            let filtered = if let Some(index) = &index
                && let Some(path) = ccd_path_bounds(body, start)
            {
                index.candidates(path, &mut candidates);
                true
            } else {
                false
            };
            let selected = if filtered { candidates.as_slice() } else { &[] };
            let direct_count = if filtered { 0 } else { surfaces.len() };
            for si in selected.iter().copied().chain(0..direct_count) {
                let (id, mesh, origin, rotation, inverse) = surfaces[si];
                #[cfg(test)]
                count_ccd_work(|work| work.surface_probes += 1);
                let Some(from) = inverse.rotate_vec3(start - origin) else {
                    continue;
                };
                let Some(along) = inverse.rotate_vec3(direction) else {
                    continue;
                };
                // For boxes/positive-height capsules, or as overlap
                // recovery when spherical geometry has no volume hit,
                // retain the documented center-ray fallback.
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

    /// Advances the simulation by `dt` seconds using the world's ordered
    /// bodies and joints. A nonfinite or nonpositive `dt` leaves the world
    /// unchanged. Use a small, fixed `dt` within the application's validated
    /// simulation range; this method does not subdivide arbitrary frame times
    /// or guarantee finite results for arbitrary input magnitudes.
    pub fn step(&mut self, dt: f32) {
        if !dt.is_finite() || dt <= 0.0 {
            return;
        }

        // 1. Integrate forces, torques, linear/angular velocities, positions, and quaternions.
        // Joined bodies take smaller steps together with their joints.
        let joined = self.joined_bodies();
        let is_joined = |i: usize| joined.get(i).copied().unwrap_or(false);
        let mut held: Vec<(BodyId, BodyId)> = if joined.is_empty() {
            Vec::new()
        } else {
            self.joints
                .iter()
                .flatten()
                .map(|(j, _)| (j.body_a.min(j.body_b), j.body_a.max(j.body_b)))
                .collect()
        };
        held.sort_unstable();
        let mut groups = Vec::new();
        self.wake_prior_kinematic_contacts(&held, &mut groups);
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
        let joint_driven = if !joined.is_empty() {
            if groups.is_empty() {
                groups = self.joined_groups();
            }
            // An applied force/impulse wakes just the body receiving it.
            // Propagate that wake, and explicit kinematic joint drives,
            // before any joint substep can absorb momentum into a sleeper.
            let driven = self.wake_kinematic_joint_loads(self.sleep_enabled);
            self.wake_active_joint_groups(&groups, |_| {});
            driven
        } else {
            Vec::new()
        };
        let joints: Vec<&Joint> = self.joints.iter().flatten().map(|(j, _)| j).collect();
        let ease = joint::ease(&self.bodies, &joints);
        if !joined.is_empty() {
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
            if let Some(aabb) = self.collider_bounds(b) {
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
            let sensor = self.bodies[plane_id.0].is_sensor;
            for (i, body) in self.bodies.iter().enumerate() {
                let id = BodyId(i);
                // Planes bypass the finite bounds tree. A sensor plane must
                // still be able to see zero-inverse-mass kinematic solids,
                // just as a bounded trigger can. Keep solid-plane candidate
                // behavior and the existing downstream pair/joint filters.
                let kinematic_target = sensor && body.is_kinematic && !body.is_sensor;
                if id != plane_id && (body.inv_mass > 0.0 || kinematic_target) {
                    pairs.push((id, plane_id));
                }
            }
        }

        if !held.is_empty() {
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
        // Allocate drive flags only if there actually is moving kinematic
        // contact with a dynamic body in this step.
        let mut kinematic_driven = Vec::new();
        let mut awakened = Vec::new();
        let mut wake_sources = Vec::new();
        // Collect all direct causes before mutating any sleeping flag.
        // A kinematic pair sorted first must not suppress a simultaneous
        // energetic dynamic source on the same originally dormant target.
        for c in &self.last_contacts {
            let (a, b) = (c.body_a.0, c.body_b.0);
            let active = [energetic(&self.bodies[a]), energetic(&self.bodies[b])];
            let driving = [
                kinematic_driving(&self.bodies[a]),
                kinematic_driving(&self.bodies[b]),
            ];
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
                        if self.bodies[target].is_sleeping {
                            awakened.push(BodyId(target));
                        }
                    }
                } else if active[i] && self.bodies[target].is_sleeping {
                    awakened.push(BodyId(target));
                    let source = [a, b][i];
                    if self.bodies[source].inv_mass > 0.0 {
                        wake_sources.push((BodyId(source), BodyId(target)));
                    }
                }
            }
        }
        awakened.sort_unstable();
        awakened.dedup();
        wake_sources.sort_unstable();
        wake_sources.dedup();
        for &id in &awakened {
            self.bodies[id.0].wake();
        }
        // Keep direct scripted contacts' existing timer-reset behavior,
        // including already-awake loads. Joint expansion below is unchanged.
        for (i, &driven) in kinematic_driven.iter().enumerate() {
            if driven {
                self.bodies[i].wake();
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
                    if self.bodies[i].is_sleeping {
                        awakened.push(BodyId(i));
                    }
                    self.bodies[i].wake();
                }
            }
        }

        // An energetic solid contact may have woken one formerly dormant
        // member after the joint substeps. Its peers must answer in the same
        // contact/joint rounds rather than absorb the impulse as fixed bodies.
        if !groups.is_empty() {
            self.wake_active_joint_groups(&groups, |id| awakened.push(id));
        }
        let (dynamic_supported, wake_components) = self.restore_woken_dynamic_contacts(
            &mut awakened,
            &wake_sources,
            &kinematic_driven,
            &held,
            &groups,
        );
        let supported = self.restore_woken_static_contacts(&mut awakened, &held, &planes);
        // Restoring a fixed support can leave both sides of the waking
        // impact almost stationary after solving. Restart the actual
        // dynamic wake source's rest timer along with its supported target
        // (or its reached contact component or joint island). Otherwise staggered timers can
        // make a resting stack alternate sleeping and waking indefinitely.
        // Neither fixed support nor a restored dormant component means
        // no additional timer changes.
        if self.sleep_enabled
            && (!supported.is_empty() || !dynamic_supported.is_empty())
            && !wake_sources.is_empty()
        {
            let root = |id: BodyId| groups.get(id.0).copied().unwrap_or(id.0);
            let component = |id: BodyId| {
                wake_components
                    .get(id.0)
                    .copied()
                    .filter(|&label| label != usize::MAX)
            };
            let mut supported_components: Vec<_> =
                supported.iter().copied().filter_map(component).collect();
            supported_components.sort_unstable();
            supported_components.dedup();
            let mut supported_groups: Vec<_> = supported.into_iter().map(root).collect();
            supported_groups.sort_unstable();
            supported_groups.dedup();
            for (source, target) in wake_sources {
                let component_supported = component(target)
                    .is_some_and(|label| supported_components.binary_search(&label).is_ok());
                if supported_groups.binary_search(&root(target)).is_ok()
                    || dynamic_supported.binary_search(&target).is_ok()
                    || component_supported
                {
                    self.bodies[source.0].sleep_timer = 0.0;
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
                let va = self.bodies[ia].solver_velocity_at(ra);
                let vb = self.bodies[ib].solver_velocity_at(rb);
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
                if !(inv_ma >= 0.0 && inv_ma.is_finite() && inv_mb >= 0.0 && inv_mb.is_finite())
                    || (inv_ma == 0.0 && inv_mb == 0.0)
                {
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
                let va = self.bodies[ia].solver_velocity_at(ra);
                let vb = self.bodies[ib].solver_velocity_at(rb);
                let rv = vb - va;

                let vel_n = rv.dot(c.normal);
                let rn_a = ra.cross(c.normal);
                let rn_b = rb.cross(c.normal);
                let k_n = inv_ma
                    + inv_mb
                    + inv_ia.mul_vec3(rn_a).cross(ra).dot(c.normal)
                    + inv_ib.mul_vec3(rn_b).cross(rb).dot(c.normal);
                if let Some(new_j) =
                    normal::accumulate(accum_normal[ci], rest_bias[ci], vel_n, k_n, || {
                        normal::effective_mass(
                            [inv_ma, inv_mb],
                            [inv_ia, inv_ib],
                            [ra, rb],
                            c.normal,
                        )
                    })
                {
                    let old_j = accum_normal[ci];
                    let applied_j = new_j - old_j;
                    let impulse = c.normal * applied_j;
                    // Only a committed finite velocity response contributes
                    // to the accumulated normal impulse and its friction cap.
                    if contact_impulse::apply(
                        &mut self.bodies,
                        [ia, ib],
                        [inv_ma, inv_mb],
                        [inv_ia, inv_ib],
                        [ra, rb],
                        impulse,
                        || Wide::from(c.normal) * (f64::from(new_j) - f64::from(old_j)),
                    ) {
                        accum_normal[ci] = new_j;
                    }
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
                let va_f = self.bodies[ia].solver_velocity_at(ra);
                let vb_f = self.bodies[ib].solver_velocity_at(rb);
                let rv_f = vb_f - va_f;
                let next =
                    friction::update_prepared(mass, [rv_f.dot(t1), rv_f.dot(t2)], old, max_f);
                let f_imp = t1 * (next[0] - old[0]) + t2 * (next[1] - old[1]);
                // R24 admits wider normal loads, which also admit wider
                // tangential impulses. Stage both tangential accumulator
                // components with the same finite response guard.
                if next.iter().all(|v| v.is_finite())
                    && contact_impulse::apply(
                        &mut self.bodies,
                        [ia, ib],
                        [inv_ma, inv_mb],
                        [inv_ia, inv_ib],
                        [ra, rb],
                        f_imp,
                        || {
                            Wide::from(t1) * (f64::from(next[0]) - f64::from(old[0]))
                                + Wide::from(t2) * (f64::from(next[1]) - f64::from(old[1]))
                        },
                    )
                {
                    accum_t1[ci] = next[0];
                    accum_t2[ci] = next[1];
                }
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
        // Preserve the existing pair and manifold order. Fixed box-plane
        // corners form one contiguous depth-descending group. Bound only
        // that group's own normal displacement; earlier unrelated contact
        // corrections remain part of the group starting pose.
        for contacts in self
            .last_contacts
            .chunk_by(|a, b| (a.body_a, a.body_b) == (b.body_a, b.body_b))
        {
            let first = &contacts[0];
            let [a, b] = [first.body_a.0, first.body_b.0];
            let thickness = self.bodies[a].thickness().min(self.bodies[b].thickness());
            let plane_budget = if thickness >= SMALL
                && contacts.len() > 1
                && matches!(self.bodies[a].shape, ColliderShape::Box { .. })
                && matches!(self.bodies[b].shape, ColliderShape::Plane { .. })
                && self.bodies[a].inv_mass > 0.0
                && self.bodies[b].inv_mass == 0.0
                && !self.bodies[a].is_kinematic
                && !self.bodies[b].is_kinematic
                && !self.bodies[a].is_sensor
                && !self.bodies[b].is_sensor
            {
                Some((self.bodies[a].position, first.penetration))
            } else {
                None
            };
            for c in contacts {
                let inv_a = if self.bodies[a].is_sleeping {
                    0.0
                } else {
                    self.bodies[a].inv_mass * ease[a].mass
                };
                let inv_b = if self.bodies[b].is_sleeping {
                    0.0
                } else {
                    self.bodies[b].inv_mass * ease[b].mass
                };
                if inv_a == 0.0 && inv_b == 0.0 {
                    continue;
                }
                let depth = if thickness < SMALL {
                    let moved = |i: usize| self.bodies[i].position - start[i];
                    let left = c.penetration - (moved(b) - moved(a)).dot(c.normal);
                    (left - thickness * SMALL_SLOP).max(0.0)
                } else {
                    (c.penetration - SLOP).max(0.0) * PERCENT
                };
                if let Some(budget) = plane_budget.filter(|_| inv_a > 0.0 && inv_b == 0.0) {
                    contact_impulse::correct_fixed_box_plane_position(
                        &mut self.bodies,
                        [a, b],
                        inv_a,
                        c.normal,
                        depth,
                        budget,
                        SLOP,
                    );
                } else {
                    contact_impulse::correct_positions(
                        &mut self.bodies,
                        [a, b],
                        [inv_a, inv_b],
                        c.normal,
                        depth,
                    );
                }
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
            self.defer_sticking_transport_sleep(&kinematic_driven, &joint_driven);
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
    fn ccd_disjoint_static_tiles_do_not_require_cartesian_surface_probes() {
        let tile = MeshData::from_positions(
            vec![
                Vec3::new(-1., 0., -1.),
                Vec3::new(-1., 0., 1.),
                Vec3::new(1., 0., -1.),
                Vec3::new(1., 0., 1.),
            ],
            vec![0, 1, 2, 2, 1, 3],
        )
        .unwrap();
        let mut observations = Vec::new();
        for (side, movers) in [(8, 8), (16, 32), (32, 4), (32, 128)] {
            let tiles = side * side;
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let center = |i: usize| Vec3::new((i % side) as f32 * 4., 0., (i / side) as f32 * 4.);
            for i in 0..tiles {
                w.add_static_mesh(&tile, center(i), Quat::IDENTITY).unwrap();
            }
            // Each projectile traverses just one isolated mesh tile.
            let mut ids = Vec::new();
            for i in 0..movers {
                let mut body = RigidBody::dynamic_sphere(center(i * 8) + Vec3::Y, 0.1, 1.);
                body.velocity = -Vec3::Y * 128.0_f32;
                body.linear_damping = 0.;
                body.material.restitution = 0.;
                ids.push(w.add_body(body));
            }
            CCD_WORK.with(|n| n.set(CcdWork::default()));
            w.step(1. / 60.);
            let work = CCD_WORK.with(|n| n.get());
            assert_eq!(w.last_contacts().len(), movers);
            for id in ids {
                let b = w.body(id).unwrap();
                assert!((b.position.y - 0.1).abs() < 0.005 && b.velocity.y.abs() < 0.001);
            }
            println!("static tiles={tiles}, movers={movers}, work={work:?}, actual hits={movers}");
            observations.push((tiles, movers, work));
        }
        let (tiles, movers, work) = observations[3];
        assert!(
            work.surface_probes <= movers * 2,
            "Cartesian CCD work {work:?} for {tiles} tiles/{movers} hits"
        );
        assert_eq!(observations[0].2.nodes, 0, "small scans must stay linear");
        assert_eq!(observations[0].2.builds, 0);
        assert_eq!(
            observations[2].2.builds, 0,
            "too few sweeps to amortize a large build"
        );
        assert_eq!(observations[2].2.surface_probes, 4096);
        assert!(
            work.bounds_checks
                + work.nodes
                + work.builds
                + work.path_bounds
                + work.common_checks
                + work.surface_probes
                < tiles * movers / 8
        );
    }

    #[test]
    fn ccd_all_overlap_keeps_direct_scan_without_tree_traversal() {
        let tile = MeshData::from_positions(
            vec![
                Vec3::new(-1., 0., -1.),
                Vec3::new(-1., 0., 1.),
                Vec3::new(1., 0., -1.),
                Vec3::new(1., 0., 1.),
            ],
            vec![0, 1, 2, 2, 1, 3],
        )
        .unwrap();
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        for _ in 0..256 {
            w.add_static_mesh(&tile, Vec3::ZERO, Quat::IDENTITY)
                .unwrap();
        }
        let mut moving = Vec::new();
        for i in 0..32 {
            let start = Vec3::new((i % 8) as f32 * 0.2 - 0.7, 1., (i / 8) as f32 * 0.3 - 0.45);
            let end = Vec3::new(start.x, -1., start.z);
            let id = w.add_body(RigidBody::dynamic_sphere(end, 0.05, 1.));
            moving.push((id.0, start));
        }
        let mut reference = w.clone();
        CCD_WORK.with(|n| n.set(CcdWork::default()));
        let expected = reference.stop_mesh_crossings_mode(&moving, false);
        let baseline = CCD_WORK.with(|n| n.get());
        CCD_WORK.with(|n| n.set(CcdWork::default()));
        let actual = w.stop_mesh_crossings_mode(&moving, true);
        let work = CCD_WORK.with(|n| n.get());
        println!("all overlap baseline {baseline:?}, candidate {work:?}");
        assert_eq!(actual, expected);
        assert_eq!(w.bodies(), reference.bodies());
        assert_eq!(actual.len(), moving.len());
        assert!(
            actual.iter().all(|c| c.body_a == BodyId(0)),
            "equal-time lower BodyId must win"
        );
        assert_eq!(work.nodes, 0, "no index can cull a common overlap");
        assert_eq!(work.builds, 256);
        assert_eq!(work.bounds_checks, moving.len());
        assert_eq!(work.path_bounds, moving.len());
        assert_eq!(work.common_checks, 255);
        assert_eq!(work.surface_probes, baseline.surface_probes);
    }

    #[test]
    fn ccd_index_matches_unfiltered_rotated_translated_and_mixed_sweeps_bitwise() {
        let tile = MeshData::from_positions(
            vec![
                Vec3::new(-1., 0., -1.),
                Vec3::new(-1., 0., 1.),
                Vec3::new(1., 0., -1.),
                Vec3::new(1., 0., 1.),
            ],
            vec![0, 1, 2, 2, 1, 3],
        )
        .unwrap();
        for seed in [13_u32, 71, 0x5eed] {
            let mut rng = seed;
            let mut random = || {
                rng = rng.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                (rng >> 8) as f32 / (1_u32 << 24) as f32
            };
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let mut poses = Vec::new();
            let mut fixed = 0;
            for i in 0..128 {
                let base = [
                    Vec3::ZERO,
                    Vec3::new(2048., 4., -4096.),
                    Vec3::new(-32768., 8., 16384.),
                ][i % 3];
                let center =
                    base + Vec3::new((i % 16) as f32 * 8., random() * 3., (i / 16) as f32 * 8.);
                let turn =
                    Quat::from_axis_angle(Vec3::new(1. + random(), 2., 3.), random() * 2. - 1.)
                        .unwrap();
                let up = turn.rotate_vec3(Vec3::Y).unwrap();
                if i % 7 == 0 {
                    let sensor = w.add_static_mesh(&tile, center + up * 0.4, turn).unwrap();
                    w.body_mut(sensor).unwrap().is_sensor = true;
                    let kin = w.add_static_mesh(&tile, center + up * 0.2, turn).unwrap();
                    w.body_mut(kin).unwrap().is_kinematic = true;
                }
                w.add_static_mesh(&tile, center, turn).unwrap();
                fixed += 1;
                if i % 8 == 0 {
                    w.add_static_mesh(&tile, center, turn).unwrap();
                    fixed += 1;
                }
                poses.push((center, turn));
            }
            // These bounds cannot be indexed; both versions must retain the
            // same original fallback visits, without inventing an impact.
            let far = w
                .add_static_mesh(&tile, Vec3::new(f32::MAX, 0., 0.), Quat::IDENTITY)
                .unwrap();
            let invalid = w
                .add_static_mesh(
                    &tile,
                    Vec3::ZERO,
                    Quat {
                        w: f32::NAN,
                        x: 0.,
                        y: 0.,
                        z: 0.,
                    },
                )
                .unwrap();
            for id in [far, invalid] {
                let body = w.body(id).unwrap();
                let ColliderShape::Mesh(mesh_id) = body.shape else {
                    panic!("mesh")
                };
                assert!(ccd_mesh_bounds(body, &w.meshes[mesh_id.0]).is_none());
            }
            fixed += 2;
            let mut moving = Vec::new();
            for (i, &(center, turn)) in poses.iter().enumerate() {
                let (start, end) = match i % 7 {
                    0 => (Vec3::new(0.2, 1., 0.3), Vec3::new(0.2, -1., 0.3)),
                    1 => (Vec3::new(-2., 0.06, 0.3), Vec3::new(2., 0.06, 0.3)),
                    2 => (Vec3::new(-2., 0.03, 1.08), Vec3::new(2., 0.03, 1.08)),
                    3 => (Vec3::new(2.5, 1., 0.1), Vec3::new(2.5, -1., 0.1)),
                    4 => (Vec3::new(0.1, -1., 0.1), Vec3::new(0.1, 1., 0.1)),
                    5 => (Vec3::new(0.1, 2048., 0.2), Vec3::new(0.1, -2048., 0.2)),
                    _ => (Vec3::new(0.2, 1., -0.3), Vec3::new(0.2, -1., -0.3)),
                };
                let world = |v| center + turn.rotate_vec3(v).unwrap();
                let (start, end) = (world(start), world(end));
                let body = match i % 7 {
                    5 => RigidBody::dynamic_sphere(end, 0.001, 1.),
                    6 => RigidBody::dynamic_capsule(end, 0.1, 0.2, 1.),
                    0 if i % 2 == 0 => RigidBody::dynamic_box(end, Vec3::splat(0.1), 1.),
                    _ => RigidBody::dynamic_sphere(end, 0.1, 1.),
                };
                let id = w.add_body(body);
                moving.push((id.0, start));
            }
            // The world endpoint itself is representable but conservative
            // padding exceeds f32::MAX, so its path must use a full scan.
            let start = Vec3::new(f32::MAX, 0., 0.);
            let end = Vec3::new(f32::MAX.next_down(), 0., 0.);
            let body = RigidBody::dynamic_sphere(end, 0.1, 1.);
            assert!(ccd_path_bounds(&body, start).is_none());
            let id = w.add_body(body);
            moving.push((id.0, start));
            let mut reference = w.clone();
            CCD_WORK.with(|n| n.set(CcdWork::default()));
            let expected = reference.stop_mesh_crossings_mode(&moving, false);
            let baseline = CCD_WORK.with(|n| n.get());
            CCD_WORK.with(|n| n.set(CcdWork::default()));
            let actual = w.stop_mesh_crossings_mode(&moving, true);
            let work = CCD_WORK.with(|n| n.get());
            assert_eq!(expected, actual, "seed {seed}, contact divergence");
            // Invalid rotation is a deliberate NaN fixture, so compare
            // poses and velocities of the moving bodies (not the NaN body).
            for &(id, _) in &moving {
                assert_eq!(w.bodies[id], reference.bodies[id], "seed {seed}, body {id}");
            }
            assert_eq!(baseline.surface_probes, moving.len() * fixed);
            assert_eq!(work.builds, fixed);
            assert!(work.nodes > 0 && work.surface_probes < baseline.surface_probes / 3);
            println!(
                "seed={seed}, impacts={}, baseline={baseline:?}, indexed={work:?}",
                actual.len()
            );
        }
    }

    /// Synthetic post-narrowphase snapshot: exactly one driven component,
    /// many disconnected mixed awake/dormant components, and an omitted
    /// dormant edge in every component. This checks output cardinality and
    /// exact graph membership; it does not instrument traversal work.
    fn r31_disconnected_wake_fixture(
        background: usize,
        reverse: bool,
    ) -> (PhysicsWorld, Vec<[BodyId; 5]>, Vec<ContactManifold>) {
        let count = background + 1;
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut ids = vec![[BodyId(0); 5]; count];
        for n in 0..count {
            let group = if reverse { count - 1 - n } else { n };
            let center = Vec3::new(0., (group % 32) as f32 * 4., (group / 32) as f32 * 4.);
            for i in 0..5 {
                let role = if reverse { 4 - i } else { i };
                let mut body =
                    RigidBody::dynamic_sphere(center + Vec3::X * (role as f32 * 0.395), 0.2, 1.);
                body.is_sleeping = matches!(role, 1 | 2) || (group == 0 && role == 4);
                body.sleep_timer = if body.is_sleeping { 0.5 } else { 0.125 };
                ids[group][role] = w.add_body(body);
            }
        }
        let mut present = Vec::new();
        for group in &ids {
            for i in [0, 2, 3] {
                let (a, b) = (group[i].min(group[i + 1]), group[i].max(group[i + 1]));
                let before = present.len();
                collision::collide_pair(
                    a,
                    &w.bodies[a.0],
                    b,
                    &w.bodies[b.0],
                    &w.meshes,
                    &mut present,
                );
                assert_eq!(present.len(), before + 1);
            }
        }
        present.sort_by_key(|c| (c.body_a, c.body_b));
        assert_eq!(present.len(), count * 3);
        let mut expected = present.clone();
        // The only omitted pair reachable from the actual driven seed is B-C.
        let (a, b) = (ids[0][1].min(ids[0][2]), ids[0][1].max(ids[0][2]));
        collision::collide_pair(
            a,
            &w.bodies[a.0],
            b,
            &w.bodies[b.0],
            &w.meshes,
            &mut expected,
        );
        expected.sort_by_key(|c| (c.body_a, c.body_b));
        assert_eq!(expected.len(), count * 3 + 1);
        w.last_contacts = present;
        for (i, body) in w.bodies.iter().enumerate() {
            if let Some(bounds) = body.world_aabb() {
                w.broadphase.insert(BodyId(i), bounds);
            }
        }
        (w, ids, expected)
    }

    // Separate reference-index measurement through the public BoundsBvh
    // callbacks. It measures these four explicit queries, not hidden work
    // inside restore_woken_dynamic_contacts.
    fn r31_reference_wake_index(w: &PhysicsWorld, ids: &[[BodyId; 5]]) -> (usize, usize, usize) {
        let mut indexed = vec![ids[0][0], ids[0][1], ids[0][2], ids[0][4]];
        for group in &ids[1..] {
            indexed.extend([group[1], group[2]]);
        }
        indexed.sort_unstable();
        let tree = BoundsBvh::new(
            indexed
                .iter()
                .map(|id| (id.0, w.bodies[id.0].world_aabb().unwrap())),
        );
        let box_tests = std::cell::Cell::new(0);
        let mut leaf_visits = 0;
        for (role, mut expected) in [
            (0, vec![ids[0][0], ids[0][1]]),
            (1, vec![ids[0][0], ids[0][1], ids[0][2]]),
            (2, vec![ids[0][1], ids[0][2]]),
            (4, vec![ids[0][4]]),
        ] {
            let id = ids[0][role];
            let bounds = w.bodies[id.0].world_aabb().unwrap();
            let mut exact = Vec::new();
            tree.search(
                |node| {
                    box_tests.set(box_tests.get() + 1);
                    node.touches(bounds)
                },
                |other| {
                    leaf_visits += 1;
                    if w.bodies[other].world_aabb().unwrap().touches(bounds) {
                        exact.push(BodyId(other));
                    }
                    true
                },
            );
            expected.sort_unstable();
            exact.sort_unstable();
            assert_eq!(exact, expected);
        }
        (tree.node_count(), box_tests.get(), leaf_visits)
    }

    #[test]
    fn one_driven_wake_component_ignores_disconnected_mixed_contact_groups() {
        for (background, node_count) in [(0, 1), (16, 23), (128, 135), (512, 519)] {
            for reverse in [false, true] {
                let (mut w, ids, expected) = r31_disconnected_wake_fixture(background, reverse);
                let index_work = r31_reference_wake_index(&w, &ids);
                assert_eq!(index_work.0, node_count);
                let mut driven = vec![false; w.bodies.len()];
                driven[ids[0][0].0] = true;
                let mut expected_bodies = w.bodies.clone();
                let mut expected_wake = vec![ids[0][1], ids[0][2], ids[0][4]];
                for &id in &expected_wake {
                    expected_bodies[id.0].wake();
                }
                expected_wake.sort_unstable();

                // Independent repeated calls on the exact in-memory snapshot.
                let mut repeat = w.clone();
                let mut awakened = Vec::new();
                let mut awakened_repeat = Vec::new();
                let (supported, labels) =
                    w.restore_woken_dynamic_contacts(&mut awakened, &[], &driven, &[], &[]);
                let (supported_repeat, labels_repeat) = repeat.restore_woken_dynamic_contacts(
                    &mut awakened_repeat,
                    &[],
                    &driven,
                    &[],
                    &[],
                );
                assert_eq!(awakened, awakened_repeat);
                assert_eq!(labels, labels_repeat);
                assert_eq!(supported, supported_repeat);
                assert!(supported.is_empty());
                awakened.sort_unstable();
                assert_eq!(awakened, expected_wake);
                assert_eq!(w.bodies, expected_bodies);
                assert_eq!(repeat.bodies, expected_bodies);
                assert_eq!(w.last_contacts, expected);
                assert_eq!(repeat.last_contacts, expected);
                let label = labels[ids[0][0].0];
                assert_ne!(label, usize::MAX);
                for id in ids[0] {
                    assert_eq!(labels[id.0], label);
                }
                for group in &ids[1..] {
                    for id in group {
                        assert_eq!(labels[id.0], usize::MAX);
                    }
                }
                assert_eq!(labels.iter().filter(|&&x| x != usize::MAX).count(), 5);
                println!(
                    "R31 synthetic background={background} reverse={reverse}: bodies={} present={} reached=5 woken=3 restored=1 reference_index={index_work:?}",
                    w.bodies.len(),
                    expected.len() - 1,
                );
            }
        }
    }

    #[test]
    fn sticking_transport_requires_matching_finite_center_and_surface_motion() {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut a = RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 1.);
        let mut b = RigidBody::dynamic_sphere(Vec3::Y * 0.9, 0.5, 1.);
        a.velocity = Vec3::X * 0.04;
        b.velocity = a.velocity;
        let a_id = w.add_body(a);
        let b_id = w.add_body(b);
        let mut contact = Vec::new();
        collision::collide_pair(a_id, &a, b_id, &b, &w.meshes, &mut contact);
        assert_eq!(contact.len(), 1);
        let c = &contact[0];
        // Exact co-motion, despite no solver step/normal impulse.
        assert!(sticking_transport_contact(c, &w.bodies));
        w.bodies[b_id.0].material.friction = 0.;
        assert!(!sticking_transport_contact(c, &w.bodies));
        w.bodies[b_id.0] = b;
        w.bodies[b_id.0].velocity = Vec3::X * 0.02;
        assert!(!sticking_transport_contact(c, &w.bodies));
        w.bodies[b_id.0].velocity = Vec3::ZERO;
        assert!(!sticking_transport_contact(c, &w.bodies));
        w.bodies[b_id.0] = b;
        w.bodies[b_id.0].velocity += Vec3::Y * 0.01;
        assert!(!sticking_transport_contact(c, &w.bodies));
        w.bodies[b_id.0] = b;
        w.bodies[b_id.0].angular_velocity = Vec3::Z * 0.1;
        assert!(!sticking_transport_contact(c, &w.bodies));
        w.bodies[b_id.0] = b;
        w.bodies[b_id.0].is_sensor = true;
        assert!(!sticking_transport_contact(c, &w.bodies));
    }

    #[test]
    fn sticking_transport_sleep_only_defers_imminent_reached_movers() {
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let mut ids = [BodyId(0); 5];
            let positions = [
                Vec3::ZERO,
                Vec3::Y * 0.9,
                Vec3::Y * 1.8,
                Vec3::X * 10.,
                Vec3::new(10., 0.9, 0.),
            ];
            for i in 0..ids.len() {
                let role = if reverse { ids.len() - 1 - i } else { i };
                let mut body = RigidBody::dynamic_sphere(positions[role], 0.5, 1.);
                body.velocity = Vec3::X * 0.04;
                body.sleep_timer = [0., 0.25, 0.5, 0.5, 0.5][role];
                ids[role] = w.add_body(body);
            }
            for (a, b) in [(ids[0], ids[1]), (ids[1], ids[2]), (ids[3], ids[4])] {
                let (a, b) = (a.min(b), a.max(b));
                collision::collide_pair(
                    a,
                    &w.bodies[a.0],
                    b,
                    &w.bodies[b.0],
                    &w.meshes,
                    &mut w.last_contacts,
                );
            }
            assert_eq!(w.last_contacts.len(), 3);
            let mut driven = vec![false; w.bodies.len()];
            driven[ids[0].0] = true;
            let before = w.bodies.clone();
            let mut expected = before.clone();
            expected[ids[2].0].sleep_timer = 0.;
            w.defer_sticking_transport_sleep(&[], &[]);
            assert_eq!(w.bodies, before);
            w.defer_sticking_transport_sleep(&driven, &[]);
            assert_eq!(w.bodies, expected);
            w.bodies = before.clone();
            w.defer_sticking_transport_sleep(&[], &[ids[0], ids[0]]);
            assert_eq!(w.bodies, expected);
            // The ordinary intermediary timer and unrelated timers stay
            // untouched; only the imminent sleeper reachable through it
            // changes. Breaking co-motion leaves the threatened timer alone.
            w.bodies[ids[2].0].sleep_timer = 0.5;
            w.bodies[ids[1].0].velocity = Vec3::X * 0.02;
            let before = w.bodies.clone();
            w.defer_sticking_transport_sleep(&driven, &[]);
            assert_eq!(w.bodies, before);
            w.defer_sticking_transport_sleep(&[], &[ids[0]]);
            assert_eq!(w.bodies, before);
        }
    }

    #[test]
    fn explicit_kinematic_joint_sleep_seeds_are_only_commanded_endpoints() {
        let mut w = PhysicsWorld::new(Vec3::ZERO);
        let mut driver = RigidBody::kinematic_box(Vec3::ZERO, Vec3::splat(0.1));
        driver.velocity = Vec3::X * 0.04;
        let moving = w.add_body(driver);
        let stationary = w.add_body(RigidBody::kinematic_box(Vec3::X * 10., Vec3::splat(0.1)));
        let awake = w.add_body(RigidBody::dynamic_sphere(Vec3::Y, 0.1, 1.));
        let dormant = w.add_body(RigidBody::dynamic_sphere(Vec3::Y * 2., 0.1, 1.));
        let quiet = w.add_body(RigidBody::dynamic_sphere(Vec3::new(10., 1., 0.), 0.1, 1.));
        let peer = w.add_body(RigidBody::dynamic_sphere(Vec3::Y * 3., 0.1, 1.));
        w.join_ball(moving, awake, Vec3::Y).unwrap();
        w.join_ball(moving, dormant, Vec3::Y * 2.).unwrap();
        w.join_ball(stationary, quiet, Vec3::new(10., 1., 0.))
            .unwrap();
        w.join_ball(awake, peer, Vec3::Y * 3.).unwrap();
        w.bodies[awake.0].sleep_timer = 0.25;
        for id in [dormant, quiet, peer] {
            w.bodies[id.0].is_sleeping = true;
            w.bodies[id.0].sleep_timer = 1.;
        }
        let before = w.bodies.clone();
        let seeds = w.wake_kinematic_joint_loads(true);
        assert_eq!(seeds, [awake, dormant]);
        let mut expected = before.clone();
        expected[dormant.0].wake();
        // Preserve existing direct wake semantics. An awake endpoint is a
        // seed without resetting it here; stationary/indirect peers do not
        // become explicit seeds (ordinary joint-group handling is separate).
        assert_eq!(w.bodies, expected);
        w.bodies = before.clone();
        assert!(w.wake_kinematic_joint_loads(false).is_empty());
        assert_eq!(w.bodies, expected);
        w.bodies = before;
        w.bodies[moving.0].velocity = Vec3::ZERO;
        let stopped = w.bodies.clone();
        assert!(w.wake_kinematic_joint_loads(true).is_empty());
        assert_eq!(w.bodies, stopped);
        w.bodies[moving.0].velocity = Vec3::new(f32::NAN, 0., 0.);
        assert!(w.wake_kinematic_joint_loads(true).is_empty());
        assert!(w.bodies[dormant.0].is_sleeping);
    }

    #[test]
    fn dormant_contact_closure_matches_exhaustive_contact_component() {
        for reverse in [false, true] {
            for dense in [false, true] {
                let mut w = PhysicsWorld::new(Vec3::ZERO);
                let mut dormant = Vec::new();
                let n = 24;
                for i in 0..n {
                    let role = if reverse { n - 1 - i } else { i };
                    let position = if role < 16 {
                        if dense {
                            Vec3::ZERO
                        } else {
                            Vec3::new((role % 4) as f32 * 0.8, 0., (role / 4) as f32 * 0.8)
                        }
                    } else {
                        Vec3::new(10. + (role - 16) as f32 * 0.8, 0., 0.)
                    };
                    let mut body = RigidBody::dynamic_sphere(position, 0.5, 1.);
                    body.is_sleeping = true;
                    dormant.push((role, w.add_body(body)));
                }
                dormant.sort_unstable_by_key(|entry| entry.0);
                let seed = dormant[0].1;
                let source = w.add_body(RigidBody::dynamic_sphere(-Vec3::X, 0.5, 1.));
                w.add_body(RigidBody::static_box(Vec3::ZERO, Vec3::ONE));
                w.add_body(RigidBody::kinematic_box(Vec3::ZERO, Vec3::ONE));
                w.add_body(RigidBody::sensor_box(Vec3::ZERO, Vec3::ONE));
                let other_awake = w.add_body(RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 1.));
                w.body_mut(seed).unwrap().wake();
                let mut awakened = vec![seed];
                let held_pair = (seed.min(dormant[1].1), seed.max(dormant[1].1));
                let held = [held_pair];
                // Exhaustive contact graph oracle independent of BVH.
                let mut all = Vec::new();
                for i in 0..dormant.len() {
                    for j in i + 1..dormant.len() {
                        let a = dormant[i].1.min(dormant[j].1);
                        let b = dormant[i].1.max(dormant[j].1);
                        if (a, b) != held_pair {
                            collision::collide_pair(
                                a,
                                &w.bodies[a.0],
                                b,
                                &w.bodies[b.0],
                                &w.meshes,
                                &mut all,
                            );
                        }
                    }
                }
                let mut reached = vec![false; w.bodies.len()];
                reached[seed.0] = true;
                loop {
                    let mut changed = false;
                    for c in &all {
                        let (a, b) = (c.body_a.0, c.body_b.0);
                        if reached[a] != reached[b] {
                            reached[a] = true;
                            reached[b] = true;
                            changed = true;
                        }
                    }
                    if !changed {
                        break;
                    }
                }
                all.retain(|c| reached[c.body_a.0] && reached[c.body_b.0]);
                all.sort_by_key(|c| (c.body_a, c.body_b));
                for (i, body) in w.bodies.iter().enumerate() {
                    if let Some(bounds) = body.world_aabb() {
                        w.broadphase.insert(BodyId(i), bounds);
                    }
                }
                let (restored, _) = w.restore_woken_dynamic_contacts(
                    &mut awakened,
                    &[(source, seed)],
                    &[],
                    &held,
                    &[],
                );
                assert_eq!(restored, vec![seed]);
                assert_eq!(w.last_contacts, all);
                for &(_, id) in &dormant {
                    assert_eq!(!w.bodies[id.0].is_sleeping, reached[id.0]);
                }
                assert!(!w.bodies[other_awake.0].is_sleeping);
                assert_eq!(awakened.len(), 16);
                assert_eq!(all.len(), if dense { 119 } else { 23 });
            }
        }
    }

    #[test]
    fn driven_seed_traverses_exact_present_edges_without_regenerating_active_pairs() {
        for reverse in [false, true] {
            let mut w = PhysicsWorld::new(Vec3::ZERO);
            let mut ids = [BodyId(0); 9];
            // A is driven, B/C were dormant, O is ordinary awake, D is
            // dormant beyond O, E is another driven seed. F/G are a
            // disconnected awake/dormant exact contact; H touches O but
            // is held. A-B, C-O, O-D and A-E are already present; B-C
            // was omitted. R30 must reach D through O's actual contacts
            // while not generating any new active spatial pairs.
            let positions = [
                Vec3::ZERO,
                Vec3::X * 0.395,
                Vec3::X * 0.79,
                Vec3::X * 1.185,
                Vec3::X * 1.58,
                -Vec3::X * 0.395,
                Vec3::Y * 10.,
                Vec3::new(0.395, 10., 0.),
                Vec3::new(1.185, 0.395, 0.),
            ];
            for i in 0..ids.len() {
                let role = if reverse { ids.len() - 1 - i } else { i };
                let mut body = RigidBody::dynamic_sphere(positions[role], 0.2, 1.);
                body.is_sleeping = matches!(role, 1 | 2 | 4 | 7 | 8);
                ids[role] = w.add_body(body);
            }
            let [a, b, c, ordinary, d, e, f, g, h] = ids;
            let held = [(ordinary.min(h), ordinary.max(h))];
            let mut present = Vec::new();
            for (one, two) in [(a, b), (c, ordinary), (ordinary, d), (a, e), (f, g)] {
                let (first, second) = (one.min(two), one.max(two));
                collision::collide_pair(
                    first,
                    &w.bodies[first.0],
                    second,
                    &w.bodies[second.0],
                    &w.meshes,
                    &mut present,
                );
            }
            assert_eq!(present.len(), 5);
            present.sort_by_key(|m| (m.body_a, m.body_b));
            let mut expected = present.clone();
            let (first, second) = (b.min(c), b.max(c));
            collision::collide_pair(
                first,
                &w.bodies[first.0],
                second,
                &w.bodies[second.0],
                &w.meshes,
                &mut expected,
            );
            expected.sort_by_key(|m| (m.body_a, m.body_b));
            assert_eq!(expected.len(), 6);
            w.last_contacts = present;
            for (i, body) in w.bodies.iter().enumerate() {
                if let Some(bounds) = body.world_aabb() {
                    w.broadphase.insert(BodyId(i), bounds);
                }
            }
            let mut driven = vec![false; w.bodies.len()];
            driven[a.0] = true;
            driven[e.0] = true;
            let mut awakened = Vec::new();
            let (supported, labels) =
                w.restore_woken_dynamic_contacts(&mut awakened, &[], &driven, &held, &[]);
            assert!(supported.is_empty());
            awakened.sort_unstable();
            let mut expected_wake = vec![b, c, d];
            expected_wake.sort_unstable();
            assert_eq!(awakened, expected_wake);
            assert_eq!(w.last_contacts, expected);
            assert!(!w.bodies[b.0].is_sleeping && !w.bodies[c.0].is_sleeping);
            assert!(!w.bodies[d.0].is_sleeping);
            for id in [b, c, ordinary, d, e] {
                assert_eq!(labels[a.0], labels[id.0]);
            }
            for id in [f, g, h] {
                assert_eq!(labels[id.0], usize::MAX);
            }
            assert!(w.bodies[g.0].is_sleeping && w.bodies[h.0].is_sleeping);
            assert!(!w.bodies[ordinary.0].is_sleeping && !w.bodies[f.0].is_sleeping);
        }
    }

    #[test]
    fn woken_static_candidates_match_only_exact_fixed_cross_role_pairs() {
        for spread in [0., 2., 20.] {
            let mut seed = 0x27ab_u32;
            let mut broadphase = Broadphase::default();
            let mut bodies = Vec::new();
            let mut woken = Vec::new();
            let mut fixed = Vec::new();
            for i in 0..120 {
                let p = Vec3::new(noise(&mut seed), noise(&mut seed), noise(&mut seed)) * spread;
                let mut body = match i % 6 {
                    0 | 2 | 3 => RigidBody::dynamic_sphere(p, 0.5, 1.),
                    1 => RigidBody::static_box(p, Vec3::splat(0.5)),
                    4 => RigidBody::kinematic_box(p, Vec3::splat(0.5)),
                    _ => RigidBody::sensor_sphere(p, 0.5),
                };
                let id = BodyId(i);
                match i % 6 {
                    0 => woken.push(id),
                    1 => fixed.push(id),
                    2 => body.is_sleeping = true,
                    _ => {}
                }
                broadphase.insert(id, body.world_aabb().unwrap());
                bodies.push(body);
            }
            let mut expected = Vec::new();
            for &a in &woken {
                for &b in &fixed {
                    if bodies[a.0]
                        .world_aabb()
                        .unwrap()
                        .touches(bodies[b.0].world_aabb().unwrap())
                    {
                        expected.push((a.min(b), a.max(b)));
                    }
                }
            }
            expected.sort_unstable();
            assert_eq!(broadphase.woken_static_pairs(&bodies, &woken), expected);
            assert!(broadphase.woken_static_pairs(&bodies, &[]).is_empty());
            if spread == 0. {
                assert_eq!(expected.len(), 400);
            }
        }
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
