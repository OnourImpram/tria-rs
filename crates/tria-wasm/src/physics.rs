//! Physics world and stable JavaScript handles, on both CPU and GPU entry points.
use std::collections::HashSet;
use tria::math::{Quat, Vec3};
use tria::physics::{ColliderShape, RigidBody};
use tria::scene::Transform;
use wasm_bindgen::prelude::*;

use crate::{Failure, Result, TriaEngine, finite, nonnegative, positive};

fn vector(name: &str, values: &[f32]) -> Result<Vec3> {
    let &[x, y, z] = values else {
        return Err(Failure(format!("expected three `{name}` values")));
    };
    finite(name, values)?;
    Ok(Vec3::new(x, y, z))
}

#[wasm_bindgen]
impl TriaEngine {
    /// Adds a static horizontal ground plane at `y` to the physics world.
    pub fn add_physics_ground(&mut self, y: f32) -> Result<u32> {
        finite("ground height", &[y])?;
        let body = self.physics.add_body(RigidBody::static_plane(Vec3::Y, y));
        Ok(self.body_ids.insert(body))
    }

    /// Binds a dynamic sphere rigid body to an existing scene node. Mass 0 makes it immovable.
    pub fn add_physics_sphere(&mut self, node_idx: u32, radius: f32, mass: f32) -> Result<u32> {
        positive("radius", &[radius])?;
        nonnegative("mass", &[mass])?;
        self.add_body(node_idx, ColliderShape::Sphere { radius }, mass)
    }

    /// Binds a dynamic box rigid body to an existing scene node. Mass 0 makes it immovable.
    pub fn add_physics_box(
        &mut self,
        node_idx: u32,
        hx: f32,
        hy: f32,
        hz: f32,
        mass: f32,
    ) -> Result<u32> {
        positive("half extents", &[hx, hy, hz])?;
        nonnegative("mass", &[mass])?;
        let half = Vec3::new(hx, hy, hz);
        self.add_body(node_idx, ColliderShape::Box { half_extents: half }, mass)
    }

    /// Binds a capsule along the node's local +Y axis. Half height is half the cylinder length,
    /// excluding the hemispheres. Mass 0 makes it immovable.
    pub fn add_physics_capsule(
        &mut self,
        node_idx: u32,
        radius: f32,
        half_height: f32,
        mass: f32,
    ) -> Result<u32> {
        positive("radius", &[radius])?;
        nonnegative("halfHeight", &[half_height])?;
        nonnegative("mass", &[mass])?;
        self.add_body(
            node_idx,
            ColliderShape::Capsule {
                radius,
                half_height,
            },
            mass,
        )
    }

    /// Casts a world-space ray against the solid physics colliders, not the visible scene.
    /// Returns the stable body id, distance, hit point xyz and outward normal xyz (or no values).
    pub fn raycast_physics(
        &self,
        origin: &[f32],
        direction: &[f32],
        max_distance: f32,
    ) -> Result<Vec<f64>> {
        let origin = vector("origin", origin)?;
        let direction = vector("direction", direction)?;
        if direction == Vec3::ZERO {
            return Err("ray direction must not be zero".into());
        }
        nonnegative("maxDistance", &[max_distance])?;
        let Some(hit) = self.physics.raycast(origin, direction, max_distance) else {
            return Ok(Vec::new());
        };
        // The core query skips sensors, including sealed slots of removed bodies.
        // Its ids index internal reusable storage, never give them to JavaScript.
        let id = self
            .body_ids
            .find(|&body| body == hit.body)
            .ok_or("ray hit a retired physics body")?;
        let [x, y, z] = hit.point.to_array();
        let [nx, ny, nz] = hit.normal.to_array();
        finite("physics ray hit", &[hit.distance, x, y, z, nx, ny, nz])?;
        Ok(vec![
            id.into(),
            hit.distance.into(),
            x.into(),
            y.into(),
            z.into(),
            nx.into(),
            ny.into(),
            nz.into(),
        ])
    }

    /// Advances physics simulation by `dt` seconds and syncs body transforms to linked scene nodes.
    /// A nonsingular sheared parent still permits position synchronization, retaining the node's
    /// local rotation when a parent TRS cannot be recovered. Singular parents keep their pose.
    pub fn step_physics(&mut self, dt: f32) -> Result<u32> {
        nonnegative("dt", &[dt])?;
        self.physics.step(dt);
        // Parents must be synchronized before descendants, regardless of the order
        // in which their bodies were bound. Unbound intermediate nodes inherit
        // the updated world pose of their ancestors, too. Compute depth from the
        // current tree because nodes may have been reparented between steps.
        let mut ordered = Vec::with_capacity(self.physics_links.len());
        for &(_, body, node) in &self.physics_links {
            let mut depth = 0;
            let mut cursor = self.stage.scene.node(node).and_then(|n| n.parent());
            while let Some(parent) = cursor {
                depth += 1;
                cursor = self.stage.scene.node(parent).and_then(|n| n.parent());
            }
            ordered.push((depth, body, node));
        }
        ordered.sort_by_key(|(depth, _, _)| *depth);
        for (_, body, node) in ordered {
            let (Some(body), Some(at)) = (self.physics.body(body), self.stage.scene.node(node))
            else {
                continue;
            };
            let (mut position, body_rotation) = (body.position, body.rotation);
            let mut rotation = Some(body_rotation);
            // Bodies live in the world, nodes within their parent.
            if let Some(parent) = at.parent() {
                let parent = self.stage.scene.world_matrix(parent)?;
                let Some(local) = parent.inverse().and_then(|m| m.transform_point(position)) else {
                    continue;
                };
                position = local;
                // Invertible affine shear still has an exact position mapping.
                // A non-TRS parent has no decomposed rotation to undo, so keep
                // the existing local rotation instead of freezing translation.
                rotation = Transform::from_matrix(parent).map(|parent| {
                    let q = parent.rotation();
                    Quat::new(q.w, -q.x, -q.y, -q.z) * body_rotation
                });
            }
            if let Some(mut node) = self.stage.scene.node_mut(node) {
                node.transform_mut().set_translation(position);
                if let Some(rotation) = rotation {
                    node.transform_mut().set_rotation(rotation);
                }
            }
        }
        Ok(self.body_ids.len() as u32)
    }

    /// Takes a snapshot of a triangle geometry as one-sided, fixed world-space terrain.
    /// Rotation is an xyzw quaternion. The collider lasts until scene replacement or disposal.
    pub fn add_physics_mesh(
        &mut self,
        geometry: u32,
        position: &[f32],
        rotation: &[f32],
    ) -> Result<u32> {
        let pos = vector("position", position)?;
        let &[x, y, z, w] = rotation else {
            return Err("expected four xyzw rotation values".into());
        };
        let rot = Quat::new(w, x, y, z)
            .try_normalize()
            .ok_or("expected a finite, nonzero rotation quaternion")?;
        let handle = self.geometries.get(geometry)?.handle;
        let mesh = self.stage.meshes.get(handle).ok_or("missing geometry")?;
        let id = self.physics.add_static_mesh(mesh, pos, rot)?;
        Ok(self.body_ids.insert(id))
    }

    /// Holds two bodies together at a world-space anchor; they can rotate freely.
    pub fn join_physics_ball(&mut self, a: u32, b: u32, anchor: &[f32]) -> Result<u32> {
        let (a, b) = (*self.body_ids.get(a)?, *self.body_ids.get(b)?);
        let j = self.physics.join_ball(a, b, vector("anchor", anchor)?)?;
        Ok(self.joint_ids.insert(j))
    }

    /// Pins two bodies at the world-space anchor, permitting rotation around the given world axis.
    pub fn join_physics_hinge(
        &mut self,
        a: u32,
        b: u32,
        anchor: &[f32],
        axis: &[f32],
    ) -> Result<u32> {
        let (a, b) = (*self.body_ids.get(a)?, *self.body_ids.get(b)?);
        let axis = vector("axis", axis)?
            .try_normalize()
            .ok_or("hinge axis must not be zero")?;
        let j = self
            .physics
            .join_hinge(a, b, vector("anchor", anchor)?, axis)?;
        Ok(self.joint_ids.insert(j))
    }

    /// Holds the initial distance between two distinct world-space anchor points.
    pub fn join_physics_distance(
        &mut self,
        a: u32,
        b: u32,
        anchor_a: &[f32],
        anchor_b: &[f32],
    ) -> Result<u32> {
        let (a, b) = (*self.body_ids.get(a)?, *self.body_ids.get(b)?);
        let j = self.physics.join_distance(
            a,
            b,
            vector("anchorA", anchor_a)?,
            vector("anchorB", anchor_b)?,
        )?;
        Ok(self.joint_ids.insert(j))
    }

    /// Releases the joint and wakes both its bodies.
    pub fn remove_physics_joint(&mut self, joint: u32) -> Result<()> {
        let native = *self.joint_ids.get(joint)?;
        self.physics.remove_joint(native);
        self.joint_ids.remove(joint);
        Ok(())
    }
}

impl TriaEngine {
    /// Starts a body where the node is in the world.
    fn add_body(&mut self, id: u32, shape: ColliderShape, mass: f32) -> Result<u32> {
        let node = *self.nodes.get(id)?;
        let world = self.stage.scene.world_matrix(node)?;
        let at = world.transform_point(Vec3::ZERO).ok_or("no position")?;
        // Validate both reciprocal mass and primitive inertia before touching
        // a reusable world slot, the public handle table or the scene link.
        let mut body = RigidBody::try_dynamic(at, shape, mass)?;
        if let Some(world) = Transform::from_matrix(world) {
            body.rotation = world.rotation();
        }
        let free = self.free_bodies.pop();
        let id = match free.and_then(|id| Some((id, self.physics.body_mut(id)?))) {
            Some((id, place)) => {
                *place = body;
                id
            }
            None => self.physics.add_body(body),
        };
        let handle = self.body_ids.insert(id);
        self.physics_links.push((handle, id, node));
        Ok(handle)
    }

    /// Drop every dependent constraint before a vacated native body slot can be reused.
    pub(crate) fn drop_bodies(&mut self) {
        let mut removed = Vec::new();
        for (handle, body, _) in self.physics_links.extract_if(.., |&mut (_, _, node)| {
            self.stage.scene.node(node).is_none()
        }) {
            self.body_ids.remove(handle);
            removed.push(body);
        }
        if removed.is_empty() {
            return;
        }
        let removed_set: HashSet<_> = removed.iter().copied().collect();
        let dead: Vec<_> = self
            .joint_ids
            .iter()
            .filter_map(|(handle, &native)| {
                let j = self.physics.joint(native)?;
                (removed_set.contains(&j.body_a) || removed_set.contains(&j.body_b))
                    .then_some((handle, native))
            })
            .collect();
        for (handle, native) in dead {
            self.physics.remove_joint(native);
            self.joint_ids.remove(handle);
        }
        for body in removed {
            // This core world retains body slots; keep the vacated slot inert until reused.
            if let Some(place) = self.physics.body_mut(body) {
                *place = RigidBody::sensor_sphere(Vec3::ONE * 1e9, 1.);
                self.free_bodies.push(body);
            }
        }
    }
}
