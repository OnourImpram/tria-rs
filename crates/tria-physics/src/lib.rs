//! Deterministic, `unsafe`-free 3D rigid-body physics, spatial hash broadphase,
//! narrowphase contact manifolds, and impulse-based collision resolution for Tria.rs.

use std::collections::{BTreeMap, BTreeSet};

use tria_geometry::Aabb;
use tria_math::{Quat, Vec3};

/// Unique identifier for a [`RigidBody`] in a [`PhysicsWorld`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct BodyId(pub usize);

/// Collision primitive attached to a [`RigidBody`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ColliderShape {
    /// Sphere with radius `r`.
    Sphere {
        /// Sphere radius.
        radius: f32,
    },
    /// Axis-aligned box with half-extents.
    Box {
        /// Half-extents along X, Y, Z.
        half_extents: Vec3,
    },
    /// Infinite half-space plane `dot(normal, x) = d` (static only).
    Plane {
        /// Outward unit normal.
        normal: Vec3,
        /// Signed offset along `normal`.
        offset: f32,
    },
}

/// Physical material parameters for contact resolution.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PhysicsMaterial {
    /// Coefficient of restitution (`0.0` = inelastic, `1.0` = bouncy).
    pub restitution: f32,
    /// Coulomb kinetic friction coefficient.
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
    /// Orientation quaternion.
    pub rotation: Quat,
    /// Linear velocity in world units per second.
    pub velocity: Vec3,
    /// Inverse mass (`0.0` = static / immovable body).
    pub inv_mass: f32,
    /// Linear damping factor in `[0, 1]`.
    pub linear_damping: f32,
    /// Collision shape.
    pub shape: ColliderShape,
    /// Surface restitution and friction.
    pub material: PhysicsMaterial,
}

impl RigidBody {
    /// Creates a dynamic sphere body.
    #[must_use]
    pub fn dynamic_sphere(position: Vec3, radius: f32, mass: f32) -> Self {
        Self {
            position,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            inv_mass: if mass > 0.0 && mass.is_finite() {
                1.0 / mass
            } else {
                0.0
            },
            linear_damping: 0.02,
            shape: ColliderShape::Sphere {
                radius: radius.max(1e-3),
            },
            material: PhysicsMaterial::default(),
        }
    }

    /// Creates a dynamic box body.
    #[must_use]
    pub fn dynamic_box(position: Vec3, half_extents: Vec3, mass: f32) -> Self {
        Self {
            position,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            inv_mass: if mass > 0.0 && mass.is_finite() {
                1.0 / mass
            } else {
                0.0
            },
            linear_damping: 0.02,
            shape: ColliderShape::Box { half_extents },
            material: PhysicsMaterial::default(),
        }
    }

    /// Creates an immovable static ground plane.
    #[must_use]
    pub fn static_plane(normal: Vec3, offset: f32) -> Self {
        Self {
            position: Vec3::ZERO,
            rotation: Quat::IDENTITY,
            velocity: Vec3::ZERO,
            inv_mass: 0.0,
            linear_damping: 0.0,
            shape: ColliderShape::Plane {
                normal: normal.try_normalize().unwrap_or(Vec3::Y),
                offset,
            },
            material: PhysicsMaterial::default(),
        }
    }

    /// Computes a conservative world-space AABB for finite colliders (`None` for infinite planes).
    #[must_use]
    pub fn world_aabb(&self) -> Option<Aabb> {
        match self.shape {
            ColliderShape::Sphere { radius } => {
                let r = Vec3::new(radius, radius, radius);
                Aabb::new(self.position - r, self.position + r)
            }
            ColliderShape::Box { half_extents } => {
                Aabb::new(self.position - half_extents, self.position + half_extents)
            }
            ColliderShape::Plane { .. } => None,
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

/// Deterministic 3D spatial hash grid for O(N) broadphase pair generation.
#[derive(Clone, Debug)]
pub struct SpatialHash3D {
    cell_size: f32,
    cells: BTreeMap<(i32, i32, i32), Vec<BodyId>>,
}

impl SpatialHash3D {
    /// Creates a spatial hash grid with uniform `cell_size`.
    #[must_use]
    pub fn new(cell_size: f32) -> Self {
        Self {
            cell_size: cell_size.max(0.1),
            cells: BTreeMap::new(),
        }
    }

    /// Clears all cells.
    pub fn clear(&mut self) {
        self.cells.clear();
    }

    /// Inserts a body's AABB into overlapping grid cells.
    pub fn insert(&mut self, id: BodyId, bounds: Aabb) {
        let inv = 1.0 / self.cell_size;
        let min_c = (
            (bounds.min().x * inv).floor() as i32,
            (bounds.min().y * inv).floor() as i32,
            (bounds.min().z * inv).floor() as i32,
        );
        let max_c = (
            (bounds.max().x * inv).floor() as i32,
            (bounds.max().y * inv).floor() as i32,
            (bounds.max().z * inv).floor() as i32,
        );
        for x in min_c.0..=max_c.0 {
            for y in min_c.1..=max_c.1 {
                for z in min_c.2..=max_c.2 {
                    self.cells.entry((x, y, z)).or_default().push(id);
                }
            }
        }
    }

    /// Returns deduplicated, deterministically ordered candidate pairs.
    #[must_use]
    pub fn candidate_pairs(&self) -> Vec<(BodyId, BodyId)> {
        let mut pairs = BTreeSet::new();
        for bucket in self.cells.values() {
            for i in 0..bucket.len() {
                for j in (i + 1)..bucket.len() {
                    let a = bucket[i];
                    let b = bucket[j];
                    if a < b {
                        pairs.insert((a, b));
                    } else if b < a {
                        pairs.insert((b, a));
                    }
                }
            }
        }
        pairs.into_iter().collect()
    }
}

/// Deterministic 3D rigid-body physics world.
#[derive(Clone, Debug)]
pub struct PhysicsWorld {
    /// Constant gravity acceleration (default `(0, -9.81, 0)`).
    pub gravity: Vec3,
    /// Solver velocity iterations per step.
    pub solver_iterations: usize,
    bodies: Vec<RigidBody>,
    broadphase: SpatialHash3D,
    last_contacts: Vec<ContactManifold>,
}

impl Default for PhysicsWorld {
    fn default() -> Self {
        Self::new(Vec3::new(0.0, -9.81, 0.0), 2.0)
    }
}

impl PhysicsWorld {
    /// Creates a new physics world with `gravity` and spatial hash `cell_size`.
    #[must_use]
    pub fn new(gravity: Vec3, cell_size: f32) -> Self {
        Self {
            gravity,
            solver_iterations: 6,
            bodies: Vec::new(),
            broadphase: SpatialHash3D::new(cell_size),
            last_contacts: Vec::new(),
        }
    }

    /// Adds a body and returns its [`BodyId`].
    pub fn add_body(&mut self, body: RigidBody) -> BodyId {
        let id = BodyId(self.bodies.len());
        self.bodies.push(body);
        id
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

    /// Contacts generated during the most recent [`Self::step`].
    #[must_use]
    pub fn last_contacts(&self) -> &[ContactManifold] {
        &self.last_contacts
    }

    /// Advances the simulation deterministically by `dt` seconds.
    pub fn step(&mut self, dt: f32) {
        if !dt.is_finite() || dt <= 0.0 {
            return;
        }

        // 1. Integrate forces & velocities (semi-implicit Euler)
        for b in &mut self.bodies {
            if b.inv_mass > 0.0 {
                b.velocity += self.gravity * dt;
                let damp = (1.0 - b.linear_damping * dt).clamp(0.0, 1.0);
                b.velocity = b.velocity * damp;
                b.position += b.velocity * dt;
            }
        }

        // 2. Broadphase
        self.broadphase.clear();
        let mut planes = Vec::new();
        for (i, b) in self.bodies.iter().enumerate() {
            let id = BodyId(i);
            if let Some(aabb) = b.world_aabb() {
                self.broadphase.insert(id, aabb);
            } else if matches!(b.shape, ColliderShape::Plane { .. }) {
                planes.push(id);
            }
        }

        let mut pairs = self.broadphase.candidate_pairs();
        for &plane_id in &planes {
            for i in 0..self.bodies.len() {
                let id = BodyId(i);
                if id != plane_id && self.bodies[i].inv_mass > 0.0 {
                    pairs.push((id, plane_id));
                }
            }
        }

        // 3. Narrowphase
        self.last_contacts.clear();
        for (a, b) in pairs {
            if self.bodies[a.0].inv_mass == 0.0 && self.bodies[b.0].inv_mass == 0.0 {
                continue;
            }
            if let Some(manifold) = collide_pair(a, &self.bodies[a.0], b, &self.bodies[b.0]) {
                self.last_contacts.push(manifold);
            }
        }

        // 4. Iterative sequential impulse solver
        for _ in 0..self.solver_iterations.max(1) {
            for c in &self.last_contacts {
                let ba = self.bodies[c.body_a.0];
                let bb = self.bodies[c.body_b.0];
                let inv_mass_sum = ba.inv_mass + bb.inv_mass;
                if inv_mass_sum <= 0.0 {
                    continue;
                }

                let rv = bb.velocity - ba.velocity;
                let vel_along_normal = rv.dot(c.normal);
                if vel_along_normal > 0.0 {
                    continue;
                }

                let e = ba.material.restitution.min(bb.material.restitution);
                let j = -(1.0 + e) * vel_along_normal / inv_mass_sum;
                let impulse = c.normal * j;

                if ba.inv_mass > 0.0 {
                    self.bodies[c.body_a.0].velocity -= impulse * ba.inv_mass;
                }
                if bb.inv_mass > 0.0 {
                    self.bodies[c.body_b.0].velocity += impulse * bb.inv_mass;
                }

                // Coulomb friction impulse
                let rv2 = self.bodies[c.body_b.0].velocity - self.bodies[c.body_a.0].velocity;
                let tangent_raw = rv2 - c.normal * rv2.dot(c.normal);
                if let Some(tangent) = tangent_raw.try_normalize() {
                    let mu = (ba.material.friction * bb.material.friction).sqrt();
                    let jt = (-rv2.dot(tangent) / inv_mass_sum).clamp(-j * mu, j * mu);
                    let f_imp = tangent * jt;
                    if ba.inv_mass > 0.0 {
                        self.bodies[c.body_a.0].velocity -= f_imp * ba.inv_mass;
                    }
                    if bb.inv_mass > 0.0 {
                        self.bodies[c.body_b.0].velocity += f_imp * bb.inv_mass;
                    }
                }
            }
        }

        // 5. Baumgarte positional correction (prevents sinking)
        const SLOP: f32 = 0.002;
        const PERCENT: f32 = 0.6;
        for c in &self.last_contacts {
            let inv_a = self.bodies[c.body_a.0].inv_mass;
            let inv_b = self.bodies[c.body_b.0].inv_mass;
            let inv_sum = inv_a + inv_b;
            if inv_sum <= 0.0 {
                continue;
            }
            let corr = c.normal * (((c.penetration - SLOP).max(0.0) / inv_sum) * PERCENT);
            if inv_a > 0.0 {
                self.bodies[c.body_a.0].position -= corr * inv_a;
            }
            if inv_b > 0.0 {
                self.bodies[c.body_b.0].position += corr * inv_b;
            }
        }
    }
}

fn collide_pair(a: BodyId, ba: &RigidBody, b: BodyId, bb: &RigidBody) -> Option<ContactManifold> {
    match (ba.shape, bb.shape) {
        (ColliderShape::Sphere { radius: ra }, ColliderShape::Sphere { radius: rb }) => {
            let delta = bb.position - ba.position;
            let dist = delta.length();
            let min_d = ra + rb;
            if dist < min_d {
                let normal = delta.try_normalize().unwrap_or(Vec3::Y);
                Some(ContactManifold {
                    body_a: a,
                    body_b: b,
                    normal,
                    penetration: min_d - dist,
                    point: ba.position + normal * ra,
                })
            } else {
                None
            }
        }
        (ColliderShape::Sphere { radius }, ColliderShape::Plane { normal, offset }) => {
            let dist = ba.position.dot(normal) - offset;
            if dist < radius {
                Some(ContactManifold {
                    body_a: a,
                    body_b: b,
                    normal: -normal,
                    penetration: radius - dist,
                    point: ba.position - normal * dist,
                })
            } else {
                None
            }
        }
        (ColliderShape::Box { half_extents }, ColliderShape::Plane { normal, offset }) => {
            let proj_r = half_extents.x * normal.x.abs()
                + half_extents.y * normal.y.abs()
                + half_extents.z * normal.z.abs();
            let dist = ba.position.dot(normal) - offset;
            if dist < proj_r {
                Some(ContactManifold {
                    body_a: a,
                    body_b: b,
                    normal: -normal,
                    penetration: proj_r - dist,
                    point: ba.position - normal * dist,
                })
            } else {
                None
            }
        }
        (ColliderShape::Sphere { radius }, ColliderShape::Box { half_extents }) => {
            let rel = ba.position - bb.position;
            let closest = Vec3::new(
                rel.x.clamp(-half_extents.x, half_extents.x),
                rel.y.clamp(-half_extents.y, half_extents.y),
                rel.z.clamp(-half_extents.z, half_extents.z),
            );
            let diff = rel - closest;
            let dist = diff.length();
            if dist < radius {
                let normal = (-diff).try_normalize().unwrap_or(-Vec3::Y);
                Some(ContactManifold {
                    body_a: a,
                    body_b: b,
                    normal,
                    penetration: radius - dist,
                    point: bb.position + closest,
                })
            } else {
                None
            }
        }
        (ColliderShape::Box { half_extents: ha }, ColliderShape::Box { half_extents: hb }) => {
            let d = bb.position - ba.position;
            let ox = (ha.x + hb.x) - d.x.abs();
            let oy = (ha.y + hb.y) - d.y.abs();
            let oz = (ha.z + hb.z) - d.z.abs();
            if ox > 0.0 && oy > 0.0 && oz > 0.0 {
                let (normal, penetration) = if ox <= oy && ox <= oz {
                    (Vec3::new(if d.x < 0.0 { -1.0 } else { 1.0 }, 0.0, 0.0), ox)
                } else if oy <= oz {
                    (Vec3::new(0.0, if d.y < 0.0 { -1.0 } else { 1.0 }, 0.0), oy)
                } else {
                    (Vec3::new(0.0, 0.0, if d.z < 0.0 { -1.0 } else { 1.0 }), oz)
                };
                Some(ContactManifold {
                    body_a: a,
                    body_b: b,
                    normal,
                    penetration,
                    point: (ba.position + bb.position) * 0.5,
                })
            } else {
                None
            }
        }
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn falling_sphere_bounces_and_settles_on_ground_plane() {
        let mut world = PhysicsWorld::default();
        let _ground = world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        let ball = world.add_body(RigidBody::dynamic_sphere(Vec3::new(0.0, 3.0, 0.0), 0.5, 1.0));

        for _ in 0..240 {
            world.step(1.0 / 60.0);
        }
        let pos = world.body(ball).unwrap().position;
        assert!(pos.y >= 0.45 && pos.y <= 0.65, "ball settled at y={}", pos.y);
    }

    #[test]
    fn elastic_sphere_collision_conserves_momentum() {
        let mut world = PhysicsWorld::new(Vec3::ZERO, 2.0);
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
}
