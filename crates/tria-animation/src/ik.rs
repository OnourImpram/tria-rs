//! Inverse Kinematics (Two-Bone Analytical IK & FABRIK), 1D Blend Trees,
//! and Spring-Damper secondary motion for Tria.rs animation rigs.

use tria_math::Vec3;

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

/// Solves multi-joint inverse kinematics in place using FABRIK (Forward And Backward Reaching IK).
///
/// `joints[0]` stays anchored at its initial root position; `joints.last()` reaches toward `target`.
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
    for _ in 0..iterations.max(1) {
        if (joints[n - 1] - target).length() <= tol {
            break;
        }
        // Forward reaching (from effector back to root)
        joints[n - 1] = target;
        for i in (0..n - 1).rev() {
            let dir = (joints[i] - joints[i + 1]).try_normalize().unwrap_or(Vec3::Y);
            joints[i] = joints[i + 1] + dir * lengths[i];
        }
        // Backward reaching (re-anchor root)
        joints[0] = root;
        for i in 0..n - 1 {
            let dir = (joints[i + 1] - joints[i]).try_normalize().unwrap_or(Vec3::Y);
            joints[i + 1] = joints[i] + dir * lengths[i];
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
                let span = (t1 - t0).max(1e-6);
                let w1 = ((parameter - t0) / span).clamp(0.0, 1.0);
                return vec![(c0, 1.0 - w1), (c1, w1)];
            }
        }
        vec![(self.entries[last].1, 1.0)]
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
}

#[cfg(test)]
mod tests {
    use super::*;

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
}
