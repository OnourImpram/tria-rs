//! Interactive 3D [`TransformGizmo`] (`Translate` / `Rotate` / `Scale`) operating directly
//! on authoritative [`tria_render::Stage`] transforms with frozen drag-start snapshots,
//! grazing-angle guards, orthonormalized shear-free parent bases, analytical capsule/ring
//! hit-testing, and physics pose-lock synchronization.

use core::f32::consts::{PI, TAU};

use tria_geometry::Ray;
use tria_math::{Mat4, Quat, Vec3};
use tria_physics::{PhysicsBridge, PhysicsWorld};
use tria_render::{DebugLineBatch, Stage};
use tria_scene::{NodeId, Transform};

/// Active manipulation mode of a [`TransformGizmo`].
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub enum GizmoMode {
    /// Translate along X, Y, or Z axis.
    #[default]
    Translate,
    /// Rotate around X, Y, or Z axis.
    Rotate,
    /// Scale along local X, Y, or Z axis (always operates in [`GizmoSpace::Local`]).
    Scale,
}

/// Coordinate space used by [`TransformGizmo`] axes.
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub enum GizmoSpace {
    /// World cardinal axes (`+X`, `+Y`, `+Z`).
    #[default]
    World,
    /// Orthonormalized local axes of the target node.
    Local,
}

/// Selectable principal axis handle.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub enum GizmoAxis {
    /// Positive X handle (red).
    X,
    /// Positive Y handle (green).
    Y,
    /// Positive Z handle (blue).
    Z,
}

impl GizmoAxis {
    /// All three principal axes in X, Y, Z order.
    pub const ALL: [Self; 3] = [Self::X, Self::Y, Self::Z];

    /// Zero-based index (`0=X, 1=Y, 2=Z`).
    #[must_use]
    pub const fn index(self) -> usize {
        match self {
            Self::X => 0,
            Self::Y => 1,
            Self::Z => 2,
        }
    }

    /// Cardinal unit direction vector.
    #[must_use]
    pub const fn unit_vec(self) -> Vec3 {
        match self {
            Self::X => Vec3::X,
            Self::Y => Vec3::Y,
            Self::Z => Vec3::Z,
        }
    }

    /// RGBA wireframe color (highlighted warm yellow when hovered or active).
    #[must_use]
    pub const fn color(self, highlighted: bool) -> [f32; 4] {
        if highlighted {
            return [1.0, 0.92, 0.22, 1.0];
        }
        match self {
            Self::X => [0.95, 0.22, 0.22, 1.0],
            Self::Y => [0.22, 0.92, 0.28, 1.0],
            Self::Z => [0.24, 0.52, 1.0, 1.0],
        }
    }
}

/// Evaluated world-space coordinate frame for rendering and picking a [`TransformGizmo`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GizmoBasis {
    /// Target node origin in world space.
    pub origin: Vec3,
    /// Orthonormal right-handed handle axes `[X, Y, Z]` in world space.
    pub axes: [Vec3; 3],
    /// Parent node world matrix (`Mat4::IDENTITY` for root nodes).
    pub parent_world: Mat4,
    /// Pure orthonormal rotation extracted from `parent_world` (immune to non-uniform parent scale).
    pub parent_rotation: Quat,
    /// Pure orthonormal rotation extracted from the target node's world matrix.
    pub world_rotation: Quat,
    /// Distance-scaled handle length in world units.
    pub handle_length: f32,
}

#[derive(Clone, Copy, Debug)]
struct DragSnapshot {
    node: NodeId,
    mode: GizmoMode,
    space: GizmoSpace,
    axis: GizmoAxis,
    world_origin: Vec3,
    world_axis: Vec3,
    start_local_transform: Transform,
    parent_world_inv: Mat4,
    parent_rotation: Quat,
    start_axis_param: f32,
    start_ring_vec: Option<Vec3>,
    screen_tangent_dir: Vec3,
    start_screen_param: f32,
    view_dir: Vec3,
    handle_length: f32,
}

/// Authoritative 3D scene transform manipulator with frozen drag-start state.
#[derive(Clone, Debug)]
pub struct TransformGizmo {
    /// Current manipulation mode (`Translate`, `Rotate`, or `Scale`).
    pub mode: GizmoMode,
    /// Requested coordinate space (`Scale` always enforces [`GizmoSpace::Local`]).
    pub space: GizmoSpace,
    /// Currently selected node, if any.
    pub target: Option<NodeId>,
    /// Visual handle scale relative to camera distance (default `0.18`).
    pub size_factor: f32,
    /// Axis currently highlighted under the pointer.
    pub hovered_axis: Option<GizmoAxis>,
    drag: Option<DragSnapshot>,
}

impl Default for TransformGizmo {
    fn default() -> Self {
        Self::new()
    }
}

impl TransformGizmo {
    /// Creates an idle gizmo in World Translate mode.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            mode: GizmoMode::Translate,
            space: GizmoSpace::World,
            target: None,
            size_factor: 0.18,
            hovered_axis: None,
            drag: None,
        }
    }

    /// Returns the effective coordinate space (`Scale` always resolves to [`GizmoSpace::Local`]
    /// so non-uniform parent/world rotations never inject shear into TRS).
    #[must_use]
    pub const fn effective_space(&self) -> GizmoSpace {
        match self.mode {
            GizmoMode::Scale => GizmoSpace::Local,
            GizmoMode::Translate | GizmoMode::Rotate => self.space,
        }
    }

    /// Returns `true` while an interactive pointer drag is active.
    #[must_use]
    pub const fn is_dragging(&self) -> bool {
        self.drag.is_some()
    }

    /// Returns the currently dragged axis, if any.
    #[must_use]
    pub fn active_axis(&self) -> Option<GizmoAxis> {
        self.drag.map(|d| d.axis)
    }

    /// Returns the node currently locked by an active drag, if any.
    #[must_use]
    pub fn dragged_node(&self) -> Option<NodeId> {
        self.drag.map(|d| d.node)
    }

    /// Returns the frozen local transform recorded at drag start, if dragging.
    #[must_use]
    pub fn drag_start_transform(&self) -> Option<Transform> {
        self.drag.map(|d| d.start_local_transform)
    }

    /// Evaluates the gizmo's orthonormal world-space basis for the current [`Self::target`].
    #[must_use]
    pub fn basis(&self, stage: &Stage, camera_eye: Vec3) -> Option<GizmoBasis> {
        let node_id = self.target?;
        let node = stage.scene.node(node_id)?;
        let parent_world = match node.parent() {
            Some(parent_id) => stage.scene.world_matrix(parent_id).ok()?,
            None => Mat4::IDENTITY,
        };
        let world = stage.scene.world_matrix(node_id).ok()?;
        let origin = Vec3::new(world.elements[12], world.elements[13], world.elements[14]);
        if !origin.is_finite() {
            return None;
        }
        let (_, _, _, parent_rotation) = orthonormal_basis_from_mat4(parent_world);
        let (wx, wy, wz, world_rotation) = orthonormal_basis_from_mat4(world);

        let axes = match self.effective_space() {
            GizmoSpace::World => [Vec3::X, Vec3::Y, Vec3::Z],
            GizmoSpace::Local => [wx, wy, wz],
        };
        let dist = if camera_eye.is_finite() {
            (camera_eye - origin).length()
        } else {
            4.0
        };
        let scale = if self.size_factor.is_finite() && self.size_factor > 0.0 {
            self.size_factor
        } else {
            0.18
        };
        let handle_length = (dist * scale).clamp(0.25, 10.0);

        Some(GizmoBasis {
            origin,
            axes,
            parent_world,
            parent_rotation,
            world_rotation,
            handle_length,
        })
    }

    /// Analytical ray hit-test against gizmo handles (capsules for `Translate`/`Scale`,
    /// 3D rings + edge-on chords for `Rotate`). Run before orbit-camera pointer capture.
    #[must_use]
    pub fn hit_test(&self, stage: &Stage, ray: Ray, camera_eye: Vec3) -> Option<GizmoAxis> {
        let basis = self.basis(stage, camera_eye)?;
        let len = basis.handle_length;
        let mut best: Option<(GizmoAxis, f32)> = None;

        match self.mode {
            GizmoMode::Translate | GizmoMode::Scale => {
                let pick_radius = len * 0.12;
                for axis in GizmoAxis::ALL {
                    let dir = basis.axes[axis.index()];
                    let a = basis.origin + dir * (len * 0.12);
                    let b = basis.origin + dir * (len * 1.05);
                    if let Some((ray_t, dist)) = ray_segment_distance(ray, a, b)
                        && dist <= pick_radius
                        && best.is_none_or(|(_, best_t)| ray_t < best_t)
                    {
                        best = Some((axis, ray_t));
                    }
                }
            }
            GizmoMode::Rotate => {
                let ring_radius = len * 0.85;
                let band = (ring_radius * 0.14).max(0.03);
                for axis in GizmoAxis::ALL {
                    let normal = basis.axes[axis.index()];
                    let mut hit_t: Option<f32> = None;
                    if ray.direction().dot(normal).abs() >= 0.08
                        && let Some((t, p)) = ray_plane_intersection(ray, basis.origin, normal)
                    {
                        let r = (p - basis.origin).length();
                        if (r - ring_radius).abs() <= band {
                            hit_t = Some(t);
                        }
                    }
                    // Edge-on ring chord fallback so grazing rings remain selectable
                    if hit_t.is_none() {
                        let (u, v) = plane_tangent_frame(normal);
                        const SEGS: usize = 32;
                        for i in 0..SEGS {
                            let a0 = (i as f32 / SEGS as f32) * TAU;
                            let a1 = ((i + 1) as f32 / SEGS as f32) * TAU;
                            let p0 = basis.origin + (u * a0.cos() + v * a0.sin()) * ring_radius;
                            let p1 = basis.origin + (u * a1.cos() + v * a1.sin()) * ring_radius;
                            if let Some((t, dist)) = ray_segment_distance(ray, p0, p1)
                                && dist <= band
                                && hit_t.is_none_or(|prev| t < prev)
                            {
                                hit_t = Some(t);
                            }
                        }
                    }
                    if let Some(t) = hit_t
                        && best.is_none_or(|(_, best_t)| t < best_t)
                    {
                        best = Some((axis, t));
                    }
                }
            }
        }
        best.map(|(axis, _)| axis)
    }

    /// Updates [`Self::hovered_axis`] from a pointer ray and returns the hovered handle.
    pub fn update_hover(&mut self, stage: &Stage, ray: Ray, camera_eye: Vec3) -> Option<GizmoAxis> {
        let hit = self.hit_test(stage, ray, camera_eye);
        self.hovered_axis = hit;
        hit
    }

    /// Begins dragging whichever handle is hit by `ray`, freezing the drag-start snapshot.
    pub fn begin_drag(&mut self, stage: &Stage, ray: Ray, camera_eye: Vec3) -> Option<GizmoAxis> {
        let axis = self.hit_test(stage, ray, camera_eye)?;
        if self.begin_drag_axis(stage, axis, ray, camera_eye) {
            Some(axis)
        } else {
            None
        }
    }

    /// Begins dragging an explicit `axis`, freezing the drag-start snapshot.
    pub fn begin_drag_axis(
        &mut self,
        stage: &Stage,
        axis: GizmoAxis,
        ray: Ray,
        camera_eye: Vec3,
    ) -> bool {
        let Some(node_id) = self.target else {
            return false;
        };
        let Some(node) = stage.scene.node(node_id) else {
            return false;
        };
        let Some(basis) = self.basis(stage, camera_eye) else {
            return false;
        };
        let Some(parent_world_inv) = basis.parent_world.inverse() else {
            return false;
        };

        let world_axis = basis.axes[axis.index()];
        let view_dir = (camera_eye - basis.origin)
            .try_normalize()
            .unwrap_or_else(|| -ray.direction());
        let start_axis_param = closest_param_on_axis(ray, basis.origin, world_axis).unwrap_or(0.0);

        let screen_tangent_dir = world_axis
            .cross(view_dir)
            .try_normalize()
            .unwrap_or_else(|| plane_tangent_frame(world_axis).0);
        let start_screen_param = ray_plane_intersection(ray, basis.origin, view_dir)
            .map_or(0.0, |(_, p)| (p - basis.origin).dot(screen_tangent_dir));

        let start_ring_vec = if world_axis.dot(view_dir).abs() >= 0.15 {
            ray_plane_intersection(ray, basis.origin, world_axis)
                .and_then(|(_, p)| (p - basis.origin).try_normalize())
        } else {
            None
        };

        self.hovered_axis = Some(axis);
        self.drag = Some(DragSnapshot {
            node: node_id,
            mode: self.mode,
            space: self.effective_space(),
            axis,
            world_origin: basis.origin,
            world_axis,
            start_local_transform: *node.transform(),
            parent_world_inv,
            parent_rotation: basis.parent_rotation,
            start_axis_param,
            start_ring_vec,
            screen_tangent_dir,
            start_screen_param,
            view_dir,
            handle_length: basis.handle_length,
        });
        true
    }

    /// Applies the frozen-origin pointer drag update directly to `stage.scene`.
    ///
    /// Returns `true` if the node's local transform was updated, or `false` when idle or
    /// locked by grazing-angle safety (`|dot(axis, view_dir)| > 0.99` on Translate/Scale).
    pub fn update_drag(&mut self, stage: &mut Stage, ray: Ray) -> bool {
        let Some(snap) = self.drag else {
            return false;
        };
        if stage.scene.node(snap.node).is_none() {
            self.drag = None;
            return false;
        }

        let mut next = snap.start_local_transform;
        match snap.mode {
            GizmoMode::Translate => {
                // Grazing view-angle lock prevents unbounded translation jumps along view ray.
                if snap.world_axis.dot(snap.view_dir).abs() > 0.99 {
                    return false;
                }
                let Some(cur_t) = closest_param_on_axis(ray, snap.world_origin, snap.world_axis)
                else {
                    return false;
                };
                let delta_t = cur_t - snap.start_axis_param;
                if !delta_t.is_finite() {
                    return false;
                }
                let new_world_pos = snap.world_origin + snap.world_axis * delta_t;
                let Some(new_local_pos) = snap.parent_world_inv.transform_point(new_world_pos)
                else {
                    return false;
                };
                if !new_local_pos.is_finite() {
                    return false;
                }
                next.set_translation(new_local_pos);
            }
            GizmoMode::Scale => {
                // Scale is strictly local-space and locks at grazing angles.
                if snap.world_axis.dot(snap.view_dir).abs() > 0.99 {
                    return false;
                }
                let Some(cur_t) = closest_param_on_axis(ray, snap.world_origin, snap.world_axis)
                else {
                    return false;
                };
                let delta_t = cur_t - snap.start_axis_param;
                if !delta_t.is_finite() {
                    return false;
                }
                let factor = (1.0 + delta_t / snap.handle_length.max(1e-3)).clamp(0.01, 100.0);
                let mut s = snap.start_local_transform.scale();
                match snap.axis {
                    GizmoAxis::X => s.x *= factor,
                    GizmoAxis::Y => s.y *= factor,
                    GizmoAxis::Z => s.z *= factor,
                }
                if !s.is_finite() {
                    return false;
                }
                next.set_scale(s);
            }
            GizmoMode::Rotate => {
                let angle = if let Some(start_v) = snap.start_ring_vec {
                    let Some((_, p)) =
                        ray_plane_intersection(ray, snap.world_origin, snap.world_axis)
                    else {
                        return false;
                    };
                    let Some(cur_v) = (p - snap.world_origin).try_normalize() else {
                        return false;
                    };
                    let sin_a = start_v.cross(cur_v).dot(snap.world_axis);
                    let cos_a = start_v.dot(cur_v);
                    sin_a.atan2(cos_a)
                } else {
                    // Grazing angle (`|dot(axis, view_dir)| < 0.15`): smooth screen-tangent mode!
                    let Some((_, p)) =
                        ray_plane_intersection(ray, snap.world_origin, snap.view_dir)
                    else {
                        return false;
                    };
                    let cur_param = (p - snap.world_origin).dot(snap.screen_tangent_dir);
                    ((cur_param - snap.start_screen_param) / snap.handle_length.max(1e-3)) * PI
                };
                if !angle.is_finite() {
                    return false;
                }
                let start_rot = snap.start_local_transform.rotation();
                let new_rot = match snap.space {
                    GizmoSpace::Local => {
                        let Some(delta_q) = Quat::from_axis_angle(snap.axis.unit_vec(), angle)
                        else {
                            return false;
                        };
                        (start_rot * delta_q).try_normalize()
                    }
                    GizmoSpace::World => {
                        // Convert world axis into parent's pure orthonormal rotation frame
                        // without ever calling Transform::from_matrix (avoids shear failure).
                        let inv_parent_rot = quat_conjugate(snap.parent_rotation);
                        let local_axis = inv_parent_rot
                            .rotate_vec3(snap.world_axis)
                            .and_then(Vec3::try_normalize)
                            .unwrap_or(snap.world_axis);
                        let Some(delta_q) = Quat::from_axis_angle(local_axis, angle) else {
                            return false;
                        };
                        (delta_q * start_rot).try_normalize()
                    }
                };
                let Some(q) = new_rot else {
                    return false;
                };
                next.set_rotation(q);
            }
        }

        if let Some(mut node_mut) = stage.scene.node_mut(snap.node) {
            *node_mut.transform_mut() = next;
            true
        } else {
            false
        }
    }

    /// Finishes the active drag and returns `(node, start_transform, end_transform)` for
    /// recording a single atomic undo/redo command in [`crate::EditHistory`].
    pub fn end_drag(&mut self, stage: &Stage) -> Option<(NodeId, Transform, Transform)> {
        let snap = self.drag.take()?;
        let end = *stage.scene.node(snap.node)?.transform();
        Some((snap.node, snap.start_local_transform, end))
    }

    /// Cancels the active drag and restores the frozen drag-start local transform.
    pub fn cancel_drag(&mut self, stage: &mut Stage) -> bool {
        let Some(snap) = self.drag.take() else {
            return false;
        };
        if let Some(mut node_mut) = stage.scene.node_mut(snap.node) {
            *node_mut.transform_mut() = snap.start_local_transform;
            true
        } else {
            false
        }
    }

    /// Generates a depth-free overlay [`DebugLineBatch`] visualizing the active gizmo handles.
    #[must_use]
    pub fn debug_batch(&self, stage: &Stage, camera_eye: Vec3) -> Option<DebugLineBatch> {
        let basis = self.basis(stage, camera_eye)?;
        let len = basis.handle_length;
        let active = self.drag.map(|d| d.axis).or(self.hovered_axis);
        let mut batch = DebugLineBatch {
            vertices: Vec::with_capacity(256),
            depth_test: false,
        };

        match self.mode {
            GizmoMode::Translate => {
                let tip_back = len * 0.82;
                let tip_r = len * 0.08;
                for axis in GizmoAxis::ALL {
                    let dir = basis.axes[axis.index()];
                    let (u, v) = plane_tangent_frame(dir);
                    let col = axis.color(active == Some(axis));
                    let tip = basis.origin + dir * len;
                    let base = basis.origin + dir * tip_back;
                    batch.push_line(basis.origin, tip, col);
                    for s in [u, -u, v, -v] {
                        batch.push_line(tip, base + s * tip_r, col);
                    }
                }
            }
            GizmoMode::Rotate => {
                let radius = len * 0.85;
                const SEGS: usize = 32;
                for axis in GizmoAxis::ALL {
                    let normal = basis.axes[axis.index()];
                    let (u, v) = plane_tangent_frame(normal);
                    let col = axis.color(active == Some(axis));
                    for i in 0..SEGS {
                        let a0 = (i as f32 / SEGS as f32) * TAU;
                        let a1 = ((i + 1) as f32 / SEGS as f32) * TAU;
                        let p0 = basis.origin + (u * a0.cos() + v * a0.sin()) * radius;
                        let p1 = basis.origin + (u * a1.cos() + v * a1.sin()) * radius;
                        batch.push_line(p0, p1, col);
                    }
                }
            }
            GizmoMode::Scale => {
                let half = len * 0.06;
                for axis in GizmoAxis::ALL {
                    let dir = basis.axes[axis.index()];
                    let (u, v) = plane_tangent_frame(dir);
                    let col = axis.color(active == Some(axis));
                    let tip = basis.origin + dir * len;
                    batch.push_line(basis.origin, tip, col);
                    // Wireframe end-cap diamond/square on the tip
                    let c0 = tip + u * half + v * half;
                    let c1 = tip - u * half + v * half;
                    let c2 = tip - u * half - v * half;
                    let c3 = tip + u * half - v * half;
                    batch.push_line(c0, c1, col);
                    batch.push_line(c1, c2, col);
                    batch.push_line(c2, c3, col);
                    batch.push_line(c3, c0, col);
                }
            }
        }
        Some(batch)
    }
}

/// Locks a physics body's pose to the node being actively dragged by `gizmo` (zeroing
/// linear/angular velocities so simulation does not fight manipulation) and wakes it so
/// contact/gravity resume cleanly when released.
pub fn sync_gizmo_to_physics(
    gizmo: &TransformGizmo,
    stage: &Stage,
    bridge: &PhysicsBridge,
    world: &mut PhysicsWorld,
) -> bool {
    let Some(node_id) = gizmo.dragged_node() else {
        return false;
    };
    let Some(body_id) = bridge.body_for(node_id) else {
        return false;
    };
    let Ok(world_mat) = stage.scene.world_matrix(node_id) else {
        return false;
    };
    let Some(body) = world.body_mut(body_id) else {
        return false;
    };
    let pos = Vec3::new(
        world_mat.elements[12],
        world_mat.elements[13],
        world_mat.elements[14],
    );
    let (_, _, _, rot) = orthonormal_basis_from_mat4(world_mat);
    body.position = pos;
    body.rotation = rot;
    body.velocity = Vec3::ZERO;
    body.angular_velocity = Vec3::ZERO;
    body.force = Vec3::ZERO;
    body.torque = Vec3::ZERO;
    body.is_sleeping = false;
    body.sleep_timer = 0.0;
    true
}

/// Extracts an orthonormal right-handed basis `(x, y, z)` and unit [`Quat`] from the
/// upper 3×3 columns of `m` via modified Gram-Schmidt without failing on non-uniform scale
/// or shear.
#[must_use]
pub fn orthonormal_basis_from_mat4(m: Mat4) -> (Vec3, Vec3, Vec3, Quat) {
    let e = m.elements;
    let c0 = Vec3::new(e[0], e[1], e[2]);
    let c1 = Vec3::new(e[4], e[5], e[6]);
    let c2 = Vec3::new(e[8], e[9], e[10]);

    let x = c0.try_normalize().unwrap_or(Vec3::X);
    let y_proj = c1 - x * c1.dot(x);
    let y = y_proj.try_normalize().unwrap_or_else(|| {
        let fallback = if x.x.abs() < 0.9 { Vec3::X } else { Vec3::Y };
        x.cross(fallback).try_normalize().unwrap_or(Vec3::Y)
    });
    let mut z = x.cross(y).try_normalize().unwrap_or(Vec3::Z);
    // Preserve right-handed frame while orienting close to c2 if non-degenerate.
    if c2.dot(z) < 0.0 {
        let x_flip = -x;
        z = x_flip.cross(y).try_normalize().unwrap_or(-z);
        let q = Quat::from_basis(x_flip, y, z).unwrap_or(Quat::IDENTITY);
        return (x_flip, y, z, q);
    }
    let q = Quat::from_basis(x, y, z).unwrap_or(Quat::IDENTITY);
    (x, y, z, q)
}

fn quat_conjugate(q: Quat) -> Quat {
    let u = q.try_normalize().unwrap_or(Quat::IDENTITY);
    Quat::new(u.w, -u.x, -u.y, -u.z)
}

fn plane_tangent_frame(normal: Vec3) -> (Vec3, Vec3) {
    let n = normal.try_normalize().unwrap_or(Vec3::Y);
    let ref_v = if n.x.abs() < 0.8 { Vec3::X } else { Vec3::Y };
    let u = n.cross(ref_v).try_normalize().unwrap_or(Vec3::Z);
    let v = n.cross(u).try_normalize().unwrap_or(Vec3::X);
    (u, v)
}

fn ray_plane_intersection(ray: Ray, plane_origin: Vec3, plane_normal: Vec3) -> Option<(f32, Vec3)> {
    let denom = ray.direction().dot(plane_normal);
    if denom.abs() < 1e-6 {
        return None;
    }
    let t = (plane_origin - ray.origin()).dot(plane_normal) / denom;
    if !t.is_finite() || t < 0.0 {
        return None;
    }
    Some((t, ray.at(t)))
}

fn closest_param_on_axis(ray: Ray, axis_origin: Vec3, axis_dir: Vec3) -> Option<f32> {
    let u = axis_dir;
    let v = ray.direction();
    let w0 = axis_origin - ray.origin();
    let b = u.dot(v);
    let d = u.dot(w0);
    let e = v.dot(w0);
    let denom = 1.0 - b * b;
    if denom < 1e-5 {
        return None;
    }
    let t = (b * e - d) / denom;
    t.is_finite().then_some(t)
}

fn ray_segment_distance(ray: Ray, seg_a: Vec3, seg_b: Vec3) -> Option<(f32, f32)> {
    let u = ray.direction();
    let v = seg_b - seg_a;
    let w = ray.origin() - seg_a;
    let a = u.dot(u); // 1.0
    let b = u.dot(v);
    let c = v.dot(v);
    let d = u.dot(w);
    let e = v.dot(w);
    let denom = a * c - b * b;

    let mut s_d = denom;
    let mut t_d = denom;
    let (mut s_n, mut t_n) = if denom < 1e-7 {
        s_d = 1.0;
        t_d = c;
        (0.0_f32, e)
    } else {
        let sn = b * e - c * d;
        if sn < 0.0 {
            t_d = c;
            (0.0_f32, e)
        } else {
            (sn, a * e - b * d)
        }
    };

    if t_n < 0.0 {
        t_n = 0.0;
        if -d < 0.0 {
            s_n = 0.0;
        } else {
            s_n = -d;
            s_d = a;
        }
    } else if t_n > t_d {
        t_n = t_d;
        if -d + b < 0.0 {
            s_n = 0.0;
        } else {
            s_n = -d + b;
            s_d = a;
        }
    }

    let ray_t = if s_n.abs() < 1e-7 { 0.0 } else { s_n / s_d };
    let seg_t = if t_n.abs() < 1e-7 || t_d.abs() < 1e-7 {
        0.0
    } else {
        (t_n / t_d).clamp(0.0, 1.0)
    };
    if !ray_t.is_finite() || ray_t < 0.0 {
        return None;
    }
    let closest_ray = ray.at(ray_t);
    let closest_seg = seg_a + v * seg_t;
    let dist = (closest_ray - closest_seg).length();
    dist.is_finite().then_some((ray_t, dist))
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_physics::RigidBody;
    use tria_scene::Node;

    #[test]
    fn translate_and_world_rotate_work_under_non_uniform_parent_scale_without_shear() {
        let mut stage = Stage::default();
        let parent = stage.scene.add_root(Node::new("parent")).unwrap();
        stage
            .scene
            .node_mut(parent)
            .unwrap()
            .transform_mut()
            .set_scale(Vec3::new(3.0, 0.5, 2.0));
        stage
            .scene
            .node_mut(parent)
            .unwrap()
            .transform_mut()
            .set_rotation(Quat::from_axis_angle(Vec3::Y, 0.4).unwrap());

        let child = stage.scene.add_child(parent, Node::new("child")).unwrap();
        stage
            .scene
            .node_mut(child)
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::new(1.0, 2.0, 0.5));
        stage
            .scene
            .node_mut(child)
            .unwrap()
            .transform_mut()
            .set_rotation(Quat::from_axis_angle(Vec3::Z, 0.3).unwrap());

        let eye = Vec3::new(0.0, 2.0, 10.0);
        let mut gizmo = TransformGizmo::new();
        gizmo.target = Some(child);
        gizmo.mode = GizmoMode::Translate;
        gizmo.space = GizmoSpace::World;

        let basis = gizmo.basis(&stage, eye).unwrap();
        let hit_ray = Ray::new(
            eye,
            (basis.origin + Vec3::X * (basis.handle_length * 0.6) - eye)
                .try_normalize()
                .unwrap(),
        )
        .unwrap();
        assert_eq!(gizmo.hit_test(&stage, hit_ray, eye), Some(GizmoAxis::X));
        assert_eq!(gizmo.begin_drag(&stage, hit_ray, eye), Some(GizmoAxis::X));

        let drag_ray = Ray::new(
            eye,
            (basis.origin + Vec3::X * (basis.handle_length * 0.6 + 1.5) - eye)
                .try_normalize()
                .unwrap(),
        )
        .unwrap();
        assert!(gizmo.update_drag(&mut stage, drag_ray));
        let (_, before, after) = gizmo.end_drag(&stage).unwrap();
        // Rotation and scale stay untouched (zero shear!).
        assert_eq!(before.rotation(), after.rotation());
        assert_eq!(before.scale(), after.scale());
        let moved_world = stage.scene.world_matrix(child).unwrap();
        let moved_origin = Vec3::new(
            moved_world.elements[12],
            moved_world.elements[13],
            moved_world.elements[14],
        );
        assert!(
            ((moved_origin.x - basis.origin.x) - 1.5).abs() < 1e-3,
            "expected +1.5 world X shift, got {}",
            moved_origin.x - basis.origin.x
        );

        // World-space Rotate under non-uniform parent scale still produces valid unit quaternion
        gizmo.mode = GizmoMode::Rotate;
        gizmo.space = GizmoSpace::World;
        let b2 = gizmo.basis(&stage, eye).unwrap();
        let ring_r = b2.handle_length * 0.85;
        let diag = core::f32::consts::FRAC_1_SQRT_2;
        // 45 deg point in XY plane lies exclusively on the Z ring (away from X/Y ring intersections).
        let r0 = Ray::new(
            eye,
            (b2.origin + Vec3::new(ring_r * diag, ring_r * diag, 0.0) - eye)
                .try_normalize()
                .unwrap(),
        )
        .unwrap();
        assert_eq!(gizmo.hit_test(&stage, r0, eye), Some(GizmoAxis::Z));
        assert!(gizmo.begin_drag_axis(&stage, GizmoAxis::Z, r0, eye));
        let r1 = Ray::new(
            eye,
            (b2.origin + Vec3::new(-ring_r * diag, ring_r * diag, 0.0) - eye)
                .try_normalize()
                .unwrap(),
        )
        .unwrap();
        assert!(gizmo.update_drag(&mut stage, r1));
        let (_, _, rot_after) = gizmo.end_drag(&stage).unwrap();
        assert!((rot_after.rotation().dot(rot_after.rotation()) - 1.0).abs() < 1e-4);
        assert!(rot_after.matrix().is_some());
    }

    #[test]
    fn grazing_angle_locks_translate_and_uses_screen_tangent_for_rotate_and_scale_is_local() {
        let mut stage = Stage::default();
        let node = stage.scene.add_root(Node::new("target")).unwrap();
        let mut gizmo = TransformGizmo::new();
        gizmo.target = Some(node);

        // Scale always forces Local space regardless of requested World space
        gizmo.space = GizmoSpace::World;
        gizmo.mode = GizmoMode::Scale;
        assert_eq!(gizmo.effective_space(), GizmoSpace::Local);

        // Looking directly down +Z axis locks Z translation (`|dot(Z, view_dir)| > 0.99`)
        gizmo.mode = GizmoMode::Translate;
        let eye_z = Vec3::new(0.0, 0.0, 5.0);
        let ray0 = Ray::new(eye_z, Vec3::new(0.01, 0.0, -1.0)).unwrap();
        assert!(gizmo.begin_drag_axis(&stage, GizmoAxis::Z, ray0, eye_z));
        let ray1 = Ray::new(eye_z, Vec3::new(0.25, 0.0, -1.0)).unwrap();
        assert!(!gizmo.update_drag(&mut stage, ray1));
        assert_eq!(
            stage.scene.node(node).unwrap().transform().translation(),
            Vec3::ZERO
        );
        gizmo.cancel_drag(&mut stage);

        // Grazing angle on Y rotate (`|dot(Y, view_dir)| = 0 < 0.15`) uses smooth screen-tangent mode
        gizmo.mode = GizmoMode::Rotate;
        let rot_ray0 = Ray::new(eye_z, Vec3::new(0.0, 0.0, -1.0)).unwrap();
        assert!(gizmo.begin_drag_axis(&stage, GizmoAxis::Y, rot_ray0, eye_z));
        let rot_ray1 = Ray::new(eye_z, Vec3::new(0.2, 0.0, -1.0)).unwrap();
        assert!(gizmo.update_drag(&mut stage, rot_ray1));
        let (_, before, after) = gizmo.end_drag(&stage).unwrap();
        assert_ne!(before.rotation(), after.rotation());
        assert!(after.rotation().w.is_finite());

        // Physics pose-lock + wake sync
        let mut world = PhysicsWorld::default();
        let mut body = RigidBody::dynamic_sphere(Vec3::ZERO, 0.5, 1.0);
        body.is_sleeping = true;
        body.velocity = Vec3::new(3.0, -2.0, 1.0);
        let body_id = world.add_body(body);
        let mut bridge = PhysicsBridge::new();
        bridge.bind(body_id, node);

        gizmo.mode = GizmoMode::Translate;
        let ray_x0 = Ray::new(eye_z, Vec3::new(0.1, 0.0, -1.0)).unwrap();
        assert!(gizmo.begin_drag_axis(&stage, GizmoAxis::X, ray_x0, eye_z));
        let ray_x1 = Ray::new(eye_z, Vec3::new(0.4, 0.0, -1.0)).unwrap();
        assert!(gizmo.update_drag(&mut stage, ray_x1));
        assert!(sync_gizmo_to_physics(&gizmo, &stage, &bridge, &mut world));
        let synced = world.body(body_id).unwrap();
        assert!(!synced.is_sleeping);
        assert_eq!(synced.velocity, Vec3::ZERO);
        assert!(synced.position.x > 0.5);
        assert!(gizmo.debug_batch(&stage, eye_z).is_some());
    }
}
