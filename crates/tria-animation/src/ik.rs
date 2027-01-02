//! Inverse Kinematics (Two-Bone Analytical IK & FABRIK), 1D Blend Trees,
//! and Spring-Damper secondary motion for Tria.rs animation rigs.

use std::collections::HashMap;
use tria_math::{Mat4, Quat, Vec3};
use tria_scene::{NodeId, Scene, Transform};

use crate::{AnimationError, Clip, Layer, Mixer, Playback};

/// Result of an analytical two-bone IK solve (`root -> mid -> end`).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TwoBoneIkResult {
    /// Solved world position of the middle joint (elbow / knee).
    pub mid_pos: Vec3,
    /// Solved world position of the end effector (hand / foot).
    pub end_pos: Vec3,
    /// Whether the target was within reachable chain length.
    pub reached: bool,
}

/// Solves analytical two-bone inverse kinematics using the law of cosines and a pole vector.
#[must_use]
pub fn solve_two_bone_ik(
    root: Vec3,
    len_upper: f32,
    len_lower: f32,
    target: Vec3,
    pole: Vec3,
) -> TwoBoneIkResult {
    let a = len_upper.max(1e-4);
    let b = len_lower.max(1e-4);
    let to_target = target - root;
    let raw_dist = to_target.length();
    let dir = to_target.try_normalize().unwrap_or(Vec3::Y);
    let max_reach = (a + b) - 1e-4;
    let min_reach = (a - b).abs() + 1e-4;
    let dist = raw_dist.clamp(min_reach, max_reach);
    let reached = raw_dist <= a + b + 1e-3 && raw_dist >= (a - b).abs() - 1e-3;

    // Law of cosines for angle at root
    let cos_angle = ((a * a + dist * dist - b * b) / (2.0 * a * dist)).clamp(-1.0, 1.0);
    let sin_angle = (1.0 - cos_angle * cos_angle).max(0.0).sqrt();

    // Bend direction orthogonal to dir toward pole
    let to_pole = pole - root;
    let ortho_pole = to_pole - dir * to_pole.dot(dir);
    let bend_dir = ortho_pole.try_normalize().unwrap_or_else(|| {
        let fallback = if dir.y.abs() < 0.99 { Vec3::Y } else { Vec3::X };
        dir.cross(fallback).try_normalize().unwrap_or(Vec3::X)
    });

    let mid_pos = root + dir * (a * cos_angle) + bend_dir * (a * sin_angle);
    let end_pos = root + dir * dist;
    TwoBoneIkResult {
        mid_pos,
        end_pos,
        reached,
    }
}

/// Applies analytical two-bone IK directly to three scene nodes (`root -> mid -> end`).
///
/// Updates each node's local rotation (for parent-child bone chains) or local translation
/// (for unparented joint rigs) so the world positions of `mid` and `end` match the solved chain.
/// Signed local scales and reflected parents with a uniformly scaled orthogonal
/// world basis retain the authored scale and are rotated in the parent frame.
/// Arbitrary nonuniform/sheared parent constraints and degenerate scales are
/// outside that hierarchical IK guarantee.
pub fn apply_two_bone_ik_to_scene(
    scene: &mut Scene,
    root: NodeId,
    mid: NodeId,
    end: NodeId,
    target: Vec3,
    pole: Vec3,
) -> Result<TwoBoneIkResult, AnimationError> {
    let world = scene.world_nodes().map_err(AnimationError::Scene)?;
    let map: HashMap<NodeId, Mat4> = world.into_iter().map(|w| (w.id, w.world)).collect();
    let get_pos = |id: NodeId| -> Result<Vec3, AnimationError> {
        map.get(&id)
            .ok_or(AnimationError::MissingTarget(id))?
            .transform_point(Vec3::ZERO)
            .ok_or(AnimationError::InvalidPose)
    };
    let p_root = get_pos(root)?;
    let p_mid = get_pos(mid)?;
    let p_end = get_pos(end)?;
    let res = solve_two_bone_ik(
        p_root,
        (p_mid - p_root).length(),
        (p_end - p_mid).length(),
        target,
        pole,
    );
    apply_solved_chain(
        scene,
        &[root, mid, end],
        &[p_root, res.mid_pos, res.end_pos],
    )?;
    Ok(res)
}

/// Solves multi-joint FABRIK directly on a sequence of scene nodes (`chain[0]` is anchored).
/// Hierarchical rotations have the same signed-scale similarity-parent scope
/// as [`apply_two_bone_ik_to_scene`], not a general sheared-chain solver.
pub fn apply_fabrik_to_scene(
    scene: &mut Scene,
    chain: &[NodeId],
    target: Vec3,
    iterations: usize,
    tolerance: f32,
) -> Result<Vec<Vec3>, AnimationError> {
    if chain.len() < 2 {
        return Err(AnimationError::InvalidSkin);
    }
    let world = scene.world_nodes().map_err(AnimationError::Scene)?;
    let map: HashMap<NodeId, Mat4> = world.into_iter().map(|w| (w.id, w.world)).collect();
    let mut positions = Vec::with_capacity(chain.len());
    for &id in chain {
        let pos = map
            .get(&id)
            .ok_or(AnimationError::MissingTarget(id))?
            .transform_point(Vec3::ZERO)
            .ok_or(AnimationError::InvalidPose)?;
        positions.push(pos);
    }
    solve_fabrik(&mut positions, target, iterations, tolerance);
    apply_solved_chain(scene, chain, &positions)?;
    Ok(positions)
}

// The f32 dot can round to +/-1 even for distinct represented directions.
// Resolve only the exceptional near-parallel/near-opposite branches in f64,
// using the original vectors so a small nonzero cross product is retained.
// Exact collinearity returns None and keeps the historical identity/half-turn
// choice, including the arbitrary axis of an exact half-turn.
fn near_collinear_delta(from: Vec3, to: Vec3) -> Option<Quat> {
    if !from.is_finite() || !to.is_finite() {
        return None;
    }
    let a = from.to_array().map(f64::from);
    let b = to.to_array().map(f64::from);
    let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let cross = [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ];
    let cross_length = dot(cross, cross).sqrt();
    let length_product = dot(a, a).sqrt() * dot(b, b).sqrt();
    if cross_length == 0.0
        || !cross_length.is_finite()
        || length_product == 0.0
        || !length_product.is_finite()
    {
        return None;
    }
    let cosine = (dot(a, b) / length_product).clamp(-1.0, 1.0);
    let sine = cross_length / length_product;
    // Use the well-conditioned half-angle component on each side. The
    // other component follows from sin(angle) = 2*sin(half)*cos(half), so
    // a rounded cosine of +/-1 cannot discard a nonzero cross product.
    let (w, s) = if cosine >= 0.0 {
        let w = ((1.0 + cosine) * 0.5).sqrt();
        (w, sine / (2.0 * w))
    } else {
        let s = ((1.0 - cosine) * 0.5).sqrt();
        (sine / (2.0 * s), s)
    };
    let [x, y, z] = cross.map(|v| (v / cross_length * s) as f32);
    Quat::new(w as f32, x, y, z).try_normalize()
}

fn quat_from_to(from: Vec3, to: Vec3) -> Quat {
    let f = from.try_normalize().unwrap_or(Vec3::Y);
    let t = to.try_normalize().unwrap_or(Vec3::Y);
    let dot = f.dot(t).clamp(-1.0, 1.0);
    if dot > 0.999_999 {
        return near_collinear_delta(from, to).unwrap_or(Quat::IDENTITY);
    }
    if dot < -0.999_999 {
        if let Some(delta) = near_collinear_delta(from, to) {
            return delta;
        }
        let ortho = if f.x.abs() < 0.9 { Vec3::X } else { Vec3::Z };
        let axis = f.cross(ortho).try_normalize().unwrap_or(Vec3::X);
        return Quat::from_axis_angle(axis, std::f32::consts::PI).unwrap_or(Quat::IDENTITY);
    }
    let axis = f.cross(t);
    Quat::new(1.0 + dot, axis.x, axis.y, axis.z)
        .try_normalize()
        .unwrap_or(Quat::IDENTITY)
}

// A TRS decomposition may move an authored reflection to negative X and
// compensate it with a rotation. Writing only that rotation back while
// retaining the original signed scale can flip an otherwise valid bone.
// For a reflected similarity parent or nondegenerate signed bone under a
// similarity parent, rotate the actual scaled child direction in parent
// coordinates. Decline the correction when a rigid local rotation cannot
// represent the desired segment, rather than widening this to arbitrary
// nonuniform/sheared parent IK.
fn signed_similarity_rotation(
    parent_world: Mat4,
    local: Transform,
    child_translation: Vec3,
    desired_world: Vec3,
) -> Option<Quat> {
    let scale = local.scale();
    if !parent_world.is_affine()
        || !scale.is_finite()
        || scale.to_array().contains(&0.0)
        || !child_translation.is_finite()
        || !desired_world.is_finite()
    {
        return None;
    }
    let e = parent_world.elements;
    let columns =
        [[e[0], e[1], e[2]], [e[4], e[5], e[6]], [e[8], e[9], e[10]]].map(|c| c.map(f64::from));
    let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let cross = |a: [f64; 3], b: [f64; 3]| {
        [
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        ]
    };
    // Permit only the small rounding of a represented similarity, with
    // a relative Gram check independent of the world translation.
    let [x, y, z] = columns;
    let squared = columns.map(|c| dot(c, c));
    let largest = squared.into_iter().fold(0.0_f64, f64::max);
    let relative_tolerance = 64.0 * f64::from(f32::EPSILON);
    if !largest.is_finite()
        || largest <= 0.0
        || squared
            .into_iter()
            .any(|n| (n - largest).abs() > relative_tolerance * largest)
        || [dot(x, y), dot(y, z), dot(z, x)]
            .into_iter()
            .any(|v| v.abs() > relative_tolerance * largest)
    {
        return None;
    }
    let yz = cross(y, z);
    let determinant = dot(x, yz);
    if !determinant.is_finite()
        || determinant == 0.0
        || (determinant > 0.0 && !scale.to_array().into_iter().any(|s| s < 0.0))
    {
        return None;
    }
    // Inverse of the represented parent's linear part in f64; no inverse
    // translation or decomposition of the reflected bone world matrix.
    let target = desired_world.to_array().map(f64::from);
    let desired = Vec3::from_array(
        [yz, cross(z, x), cross(x, y)].map(|c| (dot(c, target) / determinant) as f32),
    );
    let local_rot = local.rotation().try_normalize()?;
    let current = local_rot.rotate_vec3(child_translation.component_mul(scale))?;
    if !current.is_finite() || !desired.is_finite() {
        return None;
    }
    let len = |v: Vec3| dot(v.to_array().map(f64::from), v.to_array().map(f64::from)).sqrt();
    let (old_length, new_length) = (len(current), len(desired));
    if old_length <= 0.0
        || new_length <= 0.0
        || (old_length - new_length).abs() > relative_tolerance * old_length.max(new_length)
    {
        return None;
    }
    let delta = quat_from_to(current, desired);
    (delta * local_rot).try_normalize()
}

fn apply_solved_chain(
    scene: &mut Scene,
    chain: &[NodeId],
    solved: &[Vec3],
) -> Result<(), AnimationError> {
    for i in 0..chain.len() {
        let id = chain[i];
        let parent = scene
            .node(id)
            .ok_or(AnimationError::MissingTarget(id))?
            .parent();
        let is_hierarchical_next = chain
            .get(i + 1)
            .and_then(|&next| scene.node(next)?.parent())
            == Some(id);

        if is_hierarchical_next {
            let next_id = chain[i + 1];
            let world = scene.world_nodes().map_err(AnimationError::Scene)?;
            let map: HashMap<NodeId, Mat4> = world.into_iter().map(|w| (w.id, w.world)).collect();
            let cur_pos = map[&id]
                .transform_point(Vec3::ZERO)
                .ok_or(AnimationError::InvalidPose)?;
            let cur_next = map[&next_id]
                .transform_point(Vec3::ZERO)
                .ok_or(AnimationError::InvalidPose)?;
            let cur_dir = cur_next - cur_pos;
            let des_dir = solved[i + 1] - solved[i];
            if cur_dir.length() > 1e-6 && des_dir.length() > 1e-6 {
                let parent_world = parent
                    .and_then(|p| map.get(&p).copied())
                    .unwrap_or(Mat4::IDENTITY);
                let parent_trs = Transform::from_matrix(parent_world);
                let local = *scene
                    .node(id)
                    .ok_or(AnimationError::MissingTarget(id))?
                    .transform();
                let signed_case = parent_trs.is_some_and(|t| t.scale().x < 0.0)
                    || local.scale().to_array().into_iter().any(|s| s < 0.0);
                let signed_rotation = if signed_case && parent_trs.is_some() {
                    let child = scene
                        .node(next_id)
                        .ok_or(AnimationError::MissingTarget(next_id))?;
                    signed_similarity_rotation(
                        parent_world,
                        local,
                        child.transform().translation(),
                        des_dir,
                    )
                } else {
                    None
                };
                let new_local_rot = if let Some(rotation) = signed_rotation {
                    rotation
                } else {
                    // Preserve the existing ordinary and unsupported paths.
                    let delta_world = quat_from_to(cur_dir, des_dir);
                    let parent_rot = parent_trs.map(|t| t.rotation()).unwrap_or(Quat::IDENTITY);
                    let node_world_rot = Transform::from_matrix(map[&id])
                        .map(|t| t.rotation())
                        .unwrap_or(Quat::IDENTITY);
                    let new_world_rot = delta_world * node_world_rot;
                    let parent_conj =
                        Quat::new(parent_rot.w, -parent_rot.x, -parent_rot.y, -parent_rot.z);
                    (parent_conj * new_world_rot)
                        .try_normalize()
                        .ok_or(AnimationError::InvalidPose)?
                };
                scene
                    .node_mut(id)
                    .ok_or(AnimationError::MissingTarget(id))?
                    .transform_mut()
                    .set_rotation(new_local_rot);
            }
        } else if i > 0 {
            let is_hierarchical_prev = parent == Some(chain[i - 1]);
            if !is_hierarchical_prev {
                let world = scene.world_nodes().map_err(AnimationError::Scene)?;
                let map: HashMap<NodeId, Mat4> =
                    world.into_iter().map(|w| (w.id, w.world)).collect();
                let parent_inv = parent
                    .and_then(|p| map.get(&p).copied())
                    .unwrap_or(Mat4::IDENTITY)
                    .inverse()
                    .ok_or(AnimationError::SingularTransform)?;
                let local_pos = parent_inv
                    .transform_point(solved[i])
                    .ok_or(AnimationError::InvalidPose)?;
                scene
                    .node_mut(id)
                    .ok_or(AnimationError::MissingTarget(id))?
                    .transform_mut()
                    .set_translation(local_pos);
            }
        }
    }
    Ok(())
}

// The ordinary FABRIK sweeps can have an exact fixed point when a straight
// two-segment chain is dragged inward along its own axis. Recover only that
// case, using the circle of feasible intermediate joints. All vector
// collinearity tests use widened *represented solver deltas*, so their cross
// products are exact for finite f32 components. Validate the staged result
// against the widened original positions before exposing it to the caller.
fn straight_two_segment_bend(initial: [Vec3; 3], target: Vec3, tolerance: f32) -> Option<Vec3> {
    if !tolerance.is_finite()
        || tolerance <= 0.0
        || !initial.into_iter().chain([target]).all(Vec3::is_finite)
    {
        return None;
    }
    let wide = |v: Vec3| v.to_array().map(f64::from);
    let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let cross = |a: [f64; 3], b: [f64; 3]| {
        [
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        ]
    };
    let norm = |v: [f64; 3]| dot(v, v).sqrt();
    let relative = |to: Vec3, from: Vec3| -> [f64; 3] {
        let to = wide(to);
        let from = wide(from);
        std::array::from_fn(|i| to[i] - from[i])
    };
    let upper = initial[1] - initial[0];
    let lower = initial[2] - initial[1];
    let target_delta = target - initial[0];
    if ![upper, lower, target_delta]
        .into_iter()
        .all(Vec3::is_finite)
    {
        return None;
    }
    let axis = wide(upper);
    if cross(axis, wide(lower)) != [0.0; 3]
        || cross(axis, wide(target_delta)) != [0.0; 3]
        || dot(axis, wide(lower)) <= 0.0
        || dot(axis, wide(target_delta)) <= 0.0
    {
        return None;
    }
    let a = norm(relative(initial[1], initial[0]));
    let b = norm(relative(initial[2], initial[1]));
    let to_target = relative(target, initial[0]);
    let d = norm(to_target);
    // Retain the old tiny-link floor and exact folded/extended boundaries.
    if !(a > f64::from(1.0e-5_f32)
        && b > f64::from(1.0e-5_f32)
        && a + b <= f64::from(f32::MAX)
        && (a - b).abs() < d
        && d < a + b)
    {
        return None;
    }
    let projection = 0.5 * (d + (a - b) * (a + b) / d);
    let radial_squared = (a - projection) * (a + projection);
    if !radial_squared.is_finite() || radial_squared <= 0.0 {
        return None;
    }
    let direction = to_target.map(|x| x / d);
    // Least-aligned cardinal axis, resolving ties in X/Y/Z order. An exact
    // straight chain has no authored bend plane; choose one deterministically.
    let mut basis = [0.0; 3];
    let i = if direction[0].abs() <= direction[1].abs() && direction[0].abs() <= direction[2].abs()
    {
        0
    } else if direction[1].abs() <= direction[2].abs() {
        1
    } else {
        2
    };
    basis[i] = 1.0;
    let bend = cross(direction, basis);
    let bend_length = norm(bend);
    let radius = radial_squared.sqrt();
    let root = wide(initial[0]);
    let middle = Vec3::from_array(std::array::from_fn(|i| {
        (root[i] + direction[i] * projection + bend[i] * radius / bend_length) as f32
    }));
    if !middle.is_finite() {
        return None;
    }
    let actual_upper = relative(middle, initial[0]);
    let actual_lower = relative(target, middle);
    // Do not manufacture an unrepresentable bend or accept arbitrarily
    // distorted links when a caller supplies a large endpoint tolerance.
    // Cap the allowed length error by a small fraction of the shorter link.
    let allowed = f64::from(tolerance).min(1.0e-5 * a.min(b));
    if cross(to_target, actual_upper) == [0.0; 3]
        || (norm(actual_upper) - a).abs() > allowed
        || (norm(actual_lower) - b).abs() > allowed
    {
        return None;
    }
    Some(middle)
}

/// Solves multi-joint inverse kinematics in place using FABRIK (Forward And Backward Reaching IK).
///
/// `joints[0]` stays anchored at its initial root position; `joints.last()` reaches toward `target`.
/// For an exactly stalled straight two-segment chain and an axial interior
/// target, a representable analytical bend can resolve the otherwise fixed pose.
pub fn solve_fabrik(joints: &mut [Vec3], target: Vec3, iterations: usize, tolerance: f32) {
    if joints.len() < 2 {
        return;
    }
    let root = joints[0];
    let lengths: Vec<f32> = joints
        .windows(2)
        .map(|w| (w[1] - w[0]).length().max(1e-5))
        .collect();
    let total_len: f32 = lengths.iter().sum();

    if (target - root).length() >= total_len {
        let dir = (target - root).try_normalize().unwrap_or(Vec3::Y);
        for i in 0..lengths.len() {
            joints[i + 1] = joints[i] + dir * lengths[i];
        }
        return;
    }

    let n = joints.len();
    let tol = tolerance.max(1e-5);
    // Only a three-point chain can use the analytical stagnation recovery.
    // Take the original geometry once and attempt recovery at most once,
    // after a full pass that made exactly no represented progress.
    let mut initial_three: Option<[Vec3; 3]> = if total_len.is_finite() && tol.is_finite() {
        (&*joints).try_into().ok()
    } else {
        None
    };
    for _ in 0..iterations.max(1) {
        if (joints[n - 1] - target).length() <= tol {
            break;
        }
        let before = initial_three.map(|_| [joints[0], joints[1], joints[2]]);
        // Forward reaching (from effector back to root)
        joints[n - 1] = target;
        for i in (0..n - 1).rev() {
            let dir = (joints[i] - joints[i + 1])
                .try_normalize()
                .unwrap_or(Vec3::Y);
            joints[i] = joints[i + 1] + dir * lengths[i];
        }
        // Backward reaching (re-anchor root)
        joints[0] = root;
        for i in 0..n - 1 {
            let dir = (joints[i + 1] - joints[i])
                .try_normalize()
                .unwrap_or(Vec3::Y);
            joints[i + 1] = joints[i] + dir * lengths[i];
        }
        if let Some(before) = before
            && joints[..] == before[..]
            && let Some(initial) = initial_three.take()
            && let Some(middle) = straight_two_segment_bend(initial, target, tol)
        {
            joints[1] = middle;
            joints[2] = target;
            break;
        }
    }
}

/// 1D parameter-driven animation blend tree (e.g. idle -> walk -> run by speed).
#[derive(Clone, Debug)]
pub struct BlendTree1D {
    entries: Vec<(f32, usize)>,
}

impl BlendTree1D {
    /// Creates a 1D blend tree from `(threshold, clip_index)` pairs, sorted automatically.
    #[must_use]
    pub fn new(mut entries: Vec<(f32, usize)>) -> Self {
        entries.sort_by(|a, b| a.0.total_cmp(&b.0));
        Self { entries }
    }

    /// Evaluates normalized `(clip_index, weight)` pairs for `parameter`.
    #[must_use]
    pub fn evaluate(&self, parameter: f32) -> Vec<(usize, f32)> {
        if self.entries.is_empty() {
            return Vec::new();
        }
        if parameter <= self.entries[0].0 {
            return vec![(self.entries[0].1, 1.0)];
        }
        let last = self.entries.len() - 1;
        if parameter >= self.entries[last].0 {
            return vec![(self.entries[last].1, 1.0)];
        }
        for pair in self.entries.windows(2) {
            let (t0, c0) = pair[0];
            let (t1, c1) = pair[1];
            if parameter >= t0 && parameter <= t1 {
                let span = t1 - t0;
                // Small distinct thresholds must reach their authored key, and a
                // wide finite interval must not overflow before division.
                let w1 = if t0.is_finite()
                    && t1.is_finite()
                    && t0 < t1
                    && (span < 1e-6 || !span.is_finite())
                {
                    ((f64::from(parameter) - f64::from(t0)) / (f64::from(t1) - f64::from(t0)))
                        .clamp(0.0, 1.0) as f32
                } else {
                    ((parameter - t0) / span.max(1e-6)).clamp(0.0, 1.0)
                };
                return vec![(c0, 1.0 - w1), (c1, w1)];
            }
        }
        vec![(self.entries[last].1, 1.0)]
    }

    /// Evaluates the blend tree at `parameter` and applies the blended clips
    /// transactionally onto `scene` through `mixer`.
    pub fn sample_scene(
        &self,
        scene: &mut Scene,
        mixer: &Mixer,
        clips: &[&Clip],
        parameter: f32,
        time: f32,
        playback: Playback,
    ) -> Result<(), AnimationError> {
        let weights = self.evaluate(parameter);
        let mut layers = Vec::with_capacity(weights.len());
        for (clip_index, weight) in weights {
            let clip = clips.get(clip_index).ok_or(AnimationError::InvalidWeight)?;
            layers.push(Layer {
                clip,
                time,
                playback,
                weight,
            });
        }
        mixer.apply(scene, &layers)
    }
}

/// Critically-damped or underdamped 3D spring-damper for secondary motion (tails, capes, antennas).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SpringDamper3 {
    /// Current position.
    pub position: Vec3,
    /// Current velocity.
    pub velocity: Vec3,
    /// Spring stiffness `k`.
    pub stiffness: f32,
    /// Damping coefficient `c`.
    pub damping: f32,
}

impl SpringDamper3 {
    /// Creates a spring-damper resting at `initial_pos`.
    #[must_use]
    pub const fn new(initial_pos: Vec3, stiffness: f32, damping: f32) -> Self {
        Self {
            position: initial_pos,
            velocity: Vec3::ZERO,
            stiffness,
            damping,
        }
    }

    /// Steps the spring toward `target` over `dt` seconds.
    pub fn step(&mut self, target: Vec3, dt: f32) -> Vec3 {
        if !dt.is_finite() || dt <= 0.0 {
            return self.position;
        }
        let accel = (target - self.position) * self.stiffness - self.velocity * self.damping;
        self.velocity += accel * dt;
        self.position += self.velocity * dt;
        self.position
    }

    /// Steps the spring toward `target_world` over `dt` seconds and writes the
    /// resulting position into `node`'s local translation (accounting for its parent transform).
    pub fn step_node(
        &mut self,
        scene: &mut Scene,
        node: NodeId,
        target_world: Vec3,
        dt: f32,
    ) -> Result<Vec3, AnimationError> {
        let parent = scene
            .node(node)
            .ok_or(AnimationError::MissingTarget(node))?
            .parent();
        let next_world = self.step(target_world, dt);
        let local_pos = if let Some(parent_id) = parent {
            let parent_inv = scene
                .world_matrix(parent_id)
                .map_err(AnimationError::Scene)?
                .inverse()
                .ok_or(AnimationError::SingularTransform)?;
            parent_inv
                .transform_point(next_world)
                .ok_or(AnimationError::InvalidPose)?
        } else {
            next_world
        };
        scene
            .node_mut(node)
            .ok_or(AnimationError::MissingTarget(node))?
            .transform_mut()
            .set_translation(local_pos);
        Ok(next_world)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signed_similarity_rotation_rejects_unsupported_and_degenerate_frames() {
        let signed = Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(1.0, -1.0, 1.0));
        assert!(signed_similarity_rotation(Mat4::IDENTITY, signed, Vec3::X, Vec3::Y).is_some());
        assert!(
            signed_similarity_rotation(Mat4::IDENTITY, Transform::IDENTITY, Vec3::X, Vec3::Y)
                .is_none()
        );
        let irregular = Mat4::from_scale(Vec3::new(2.0, 1.0, 1.0));
        let collapsed = Mat4::from_scale(Vec3::new(1.0, 0.0, 1.0));
        let mut shear = Mat4::IDENTITY;
        shear.elements[4] = 0.25;
        for parent in [irregular, collapsed, shear] {
            assert!(signed_similarity_rotation(parent, signed, Vec3::X, Vec3::Y).is_none());
        }
        let zero_scale = Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::new(-1.0, 0.0, 1.0));
        assert!(signed_similarity_rotation(Mat4::IDENTITY, zero_scale, Vec3::X, Vec3::Y).is_none());
        for (child, target) in [
            (Vec3::ZERO, Vec3::Y),
            (Vec3::X, Vec3::ZERO),
            (Vec3::X, Vec3::Y * 2.0),
            (Vec3::X, Vec3::splat(f32::NAN)),
        ] {
            assert!(signed_similarity_rotation(Mat4::IDENTITY, signed, child, target).is_none());
        }
    }

    #[test]
    fn near_collinear_delta_keeps_nonzero_cross_even_when_dot_rounds_to_unit() {
        let tiny = 2.0_f32.powi(-40);
        for sign in [-1.0_f32, 1.0] {
            for forward in [-1.0_f32, 1.0] {
                let to = Vec3::new(forward, sign * tiny, 0.0);
                let q = quat_from_to(Vec3::X, to);
                let rotated = q.rotate_vec3(Vec3::X).unwrap();
                assert_eq!(rotated.x, forward);
                assert_eq!(rotated.y, sign * tiny);
                assert_eq!(rotated.z, 0.0);
            }
        }
        // Distinct represented near-collinear directions that are not axis
        // aligned, and an anisotropic finite magnitude, retain their turn.
        let a = Vec3::new(1.0, 1.0, 1.0);
        let b = Vec3::new(1.0, 1.000_1, 1.0);
        let q = quat_from_to(a, b);
        assert_ne!(q, Quat::IDENTITY);
        assert!(
            (q.rotate_vec3(a.try_normalize().unwrap()).unwrap() - b.try_normalize().unwrap())
                .length()
                < 1e-6
        );
        let large = Vec3::new(-f32::MAX, f32::MAX * 0.000_1, 0.0);
        let rotated = quat_from_to(Vec3::X * f32::MAX, large)
            .rotate_vec3(Vec3::X)
            .unwrap();
        assert!((rotated - large.try_normalize().unwrap()).length() < 1e-6);

        // Preserve the exact parallel and antiparallel legacy choices, not
        // just approximate equivalence of their resulting view directions.
        assert_eq!(quat_from_to(Vec3::X, Vec3::X * 2.0), Quat::IDENTITY);
        assert_eq!(
            quat_from_to(Vec3::X, -Vec3::X),
            Quat::from_axis_angle(-Vec3::Y, std::f32::consts::PI).unwrap(),
        );
        assert!(near_collinear_delta(Vec3::ZERO, Vec3::X).is_none());
        assert!(near_collinear_delta(Vec3::X, Vec3::splat(f32::NAN)).is_none());
    }

    #[test]
    fn two_bone_ik_preserves_bone_lengths_and_reaches_target() {
        let root = Vec3::ZERO;
        let target = Vec3::new(1.2, 0.8, 0.0);
        let res = solve_two_bone_ik(root, 1.0, 1.0, target, Vec3::new(0.0, 2.0, 0.0));
        assert!(res.reached);
        assert!(((res.mid_pos - root).length() - 1.0).abs() < 1e-4);
        assert!(((res.end_pos - res.mid_pos).length() - 1.0).abs() < 1e-4);
        assert!((res.end_pos - target).length() < 1e-4);
    }

    #[test]
    fn straight_chain_bend_rejects_unsupported_or_unrepresentable_geometry() {
        let straight = [Vec3::ZERO, Vec3::X, Vec3::X * 2.0];
        let inward = Vec3::X * 1.5;
        let solved = straight_two_segment_bend(straight, inward, 1e-5).unwrap();
        assert_eq!(
            straight_two_segment_bend(straight, inward, 1e-5),
            Some(solved)
        );
        assert!((solved.length() - 1.0).abs() <= 1e-5);
        assert!(((inward - solved).length() - 1.0).abs() <= 1e-5);
        for target in [Vec3::ZERO, -inward, straight[2], inward + Vec3::Y * 1e-7] {
            assert_eq!(straight_two_segment_bend(straight, target, 1e-5), None);
        }
        assert_eq!(
            straight_two_segment_bend(
                [straight[0], straight[1] + Vec3::Y * 1e-7, straight[2]],
                inward,
                1e-5,
            ),
            None
        );
        assert_eq!(
            straight_two_segment_bend(
                [Vec3::ZERO, Vec3::X * 1e-6, Vec3::X * 2e-6],
                Vec3::X * 1.5e-6,
                1e-5,
            ),
            None
        );
        assert_eq!(
            straight_two_segment_bend([Vec3::ZERO, Vec3::X * 2.0, Vec3::X * 3.0], Vec3::X, 1e-5,),
            None
        );
        assert_eq!(
            straight_two_segment_bend(straight, Vec3::splat(f32::NAN), 1e-5),
            None
        );
        assert_eq!(
            straight_two_segment_bend(straight, inward, f32::INFINITY),
            None
        );
        // The analytically feasible elbow cannot be represented without
        // distorting a link at this large translation. Even a large caller
        // tolerance must not bypass the relative length guard.
        let root = Vec3::splat(2.0_f32.powi(30));
        let translated = [root, root + Vec3::X * 256.0, root + Vec3::X * 512.0];
        assert_eq!(
            straight_two_segment_bend(translated, root + Vec3::X * 384.0, 100.0),
            None
        );
    }

    #[test]
    fn fabrik_converges_and_preserves_root() {
        let mut joints = vec![
            Vec3::new(0.0, 0.0, 0.0),
            Vec3::new(0.0, 1.0, 0.0),
            Vec3::new(0.0, 2.0, 0.0),
            Vec3::new(0.0, 3.0, 0.0),
        ];
        let target = Vec3::new(1.5, 1.5, 0.5);
        solve_fabrik(&mut joints, target, 16, 1e-3);
        assert_eq!(joints[0], Vec3::ZERO);
        assert!((joints[3] - target).length() < 1e-2);
    }

    #[test]
    fn blend_tree_and_spring_work() {
        let tree = BlendTree1D::new(vec![(0.0, 0), (2.0, 1), (6.0, 2)]);
        let weights = tree.evaluate(1.0);
        assert_eq!(weights.len(), 2);
        assert!((weights[0].1 - 0.5).abs() < 1e-5);

        let mut sp = SpringDamper3::new(Vec3::ZERO, 40.0, 12.0);
        for _ in 0..120 {
            sp.step(Vec3::new(2.0, 0.0, 0.0), 1.0 / 60.0);
        }
        assert!((sp.position.x - 2.0).abs() < 0.05);
    }

    #[test]
    fn scene_wired_ik_fabrik_blend_tree_and_spring_work() {
        use crate::{Interpolation, Track};
        use tria_scene::Node;

        // Hierarchical 2-bone arm (shoulder -> elbow -> hand).
        let mut scene = Scene::new();
        let root = scene.add_root(Node::new("shoulder")).unwrap();
        let mut elbow_node = Node::new("elbow");
        elbow_node.transform_mut().set_translation(Vec3::Y);
        let elbow = scene.add_child(root, elbow_node).unwrap();
        let mut hand_node = Node::new("hand");
        hand_node.transform_mut().set_translation(Vec3::Y);
        let hand = scene.add_child(elbow, hand_node).unwrap();

        let target = Vec3::new(1.0, 1.0, 0.0);
        let res = apply_two_bone_ik_to_scene(
            &mut scene,
            root,
            elbow,
            hand,
            target,
            Vec3::new(2.0, 0.0, 0.0),
        )
        .unwrap();
        assert!(res.reached);
        let hand_world = scene
            .world_matrix(hand)
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap();
        assert!(
            (hand_world - target).length() < 0.05,
            "hand_world={hand_world:?}"
        );

        // 4-joint unparented FABRIK chain.
        let mut fscene = Scene::new();
        let mut chain = Vec::new();
        for i in 0..4 {
            let mut n = Node::new(format!("j{i}"));
            n.transform_mut()
                .set_translation(Vec3::new(0.0, i as f32, 0.0));
            chain.push(fscene.add_root(n).unwrap());
        }
        let ftarget = Vec3::new(1.5, 1.5, 0.5);
        apply_fabrik_to_scene(&mut fscene, &chain, ftarget, 16, 1e-3).unwrap();
        let tip = fscene
            .world_matrix(chain[3])
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap();
        assert!((tip - ftarget).length() < 0.02);

        // BlendTree1D driving Mixer on a scene node.
        let mut bscene = Scene::new();
        let mover = bscene.add_root(Node::new("mover")).unwrap();
        let c0 = Clip::new(
            "idle",
            vec![
                Track::translation(mover, vec![0.0], vec![Vec3::ZERO], Interpolation::Linear)
                    .unwrap(),
            ],
        )
        .unwrap();
        let c1 = Clip::new(
            "run",
            vec![
                Track::translation(
                    mover,
                    vec![0.0],
                    vec![Vec3::new(4.0, 0.0, 0.0)],
                    Interpolation::Linear,
                )
                .unwrap(),
            ],
        )
        .unwrap();
        let mixer = Mixer::new(&bscene, &[&c0, &c1]).unwrap();
        let tree = BlendTree1D::new(vec![(0.0, 0), (2.0, 1)]);
        tree.sample_scene(&mut bscene, &mixer, &[&c0, &c1], 1.0, 0.0, Playback::Once)
            .unwrap();
        assert!((bscene.node(mover).unwrap().transform().translation().x - 2.0).abs() < 1e-4);

        // SpringDamper3 attached beneath a translated parent.
        let mut sscene = Scene::new();
        let mut pnode = Node::new("parent");
        pnode
            .transform_mut()
            .set_translation(Vec3::new(10.0, 0.0, 0.0));
        let pid = sscene.add_root(pnode).unwrap();
        let child = sscene.add_child(pid, Node::new("tail")).unwrap();
        let mut spring = SpringDamper3::new(Vec3::new(10.0, 0.0, 0.0), 40.0, 12.0);
        for _ in 0..120 {
            spring
                .step_node(&mut sscene, child, Vec3::new(12.0, 0.0, 0.0), 1.0 / 60.0)
                .unwrap();
        }
        assert!((sscene.node(child).unwrap().transform().translation().x - 2.0).abs() < 0.05);
    }
}
