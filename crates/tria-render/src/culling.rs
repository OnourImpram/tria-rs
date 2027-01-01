//! Camera and shadow visibility tests over oriented object bounds.
use tria_geometry::{Aabb, MeshData};
use tria_math::{Mat4, Vec3};

use crate::{CsmSettings, SkinPalette};

/// Half-space `normal . p + offset >= 0`. The normal is not unit length.
#[derive(Clone, Copy, Debug)]
struct Plane {
    normal: Vec3,
    offset: f32,
}

impl Plane {
    /// Largest value over the box. Negative when the box is fully outside.
    fn support(self, bounds: &WorldBounds) -> f32 {
        self.normal.dot(bounds.center)
            + self.offset
            + bounds
                .axes
                .iter()
                .map(|axis| self.normal.dot(*axis).abs())
                .sum::<f32>()
    }
}

/// Object bounds carried into world space without growing to an axis-aligned box.
#[derive(Clone, Copy, Debug)]
pub(crate) struct WorldBounds {
    center: Vec3,
    axes: [Vec3; 3],
    // Half size of the world-aligned box around them.
    reach: Vec3,
}

impl WorldBounds {
    pub(crate) fn new(local: Aabb, world: Mat4) -> Self {
        let c = local.center();
        let h = local.half_extents();
        let e = world.elements;
        let column = |i: usize| Vec3::new(e[i], e[i + 1], e[i + 2]);
        let axes = [column(0) * h.x, column(4) * h.y, column(8) * h.z];
        let [x, y, z] = axes;
        Self {
            center: column(0) * c.x + column(4) * c.y + column(8) * c.z + column(12),
            axes,
            reach: Vec3::new(
                x.x.abs() + y.x.abs() + z.x.abs(),
                x.y.abs() + y.y.abs() + z.y.abs(),
                x.z.abs() + y.z.abs() + z.z.abs(),
            ),
        }
    }

    /// Center of the transformed object (before any styling expansion).
    pub(crate) const fn center(&self) -> Vec3 {
        self.center
    }

    /// World-aligned box that is larger by `margin` on every side.
    pub(crate) fn grown(self, margin: f32) -> Self {
        let reach = self.reach + Vec3::ONE * margin;
        Self {
            center: self.center,
            axes: [Vec3::X * reach.x, Vec3::Y * reach.y, Vec3::Z * reach.z],
            reach,
        }
    }

    /// Exact support of a wide homogeneous row over the stored oriented box.
    fn support_wide(&self, [x, y, z, w]: [f64; 4]) -> f64 {
        let dot = |v: Vec3| x * f64::from(v.x) + y * f64::from(v.y) + z * f64::from(v.z);
        dot(self.center) + w + self.axes.iter().map(|&v| dot(v).abs()).sum::<f64>()
    }

    /// Bound the sum of the magnitudes of the terms in one f32 clip row
    /// transform, not just the possibly cancellation-dominated result.
    fn clip_magnitude(&self, row: [f32; 4]) -> f64 {
        let center = self.center.to_array().map(f64::from);
        let axes = self.axes.map(|v| v.to_array().map(f64::from));
        let max: [f64; 3] =
            std::array::from_fn(|i| center[i].abs() + axes.iter().map(|a| a[i].abs()).sum::<f64>());
        f64::from(row[3]).abs()
            + (0..3)
                .map(|i| f64::from(row[i]).abs() * max[i])
                .sum::<f64>()
    }

    /// Conservative upper support of an actual raster clip inequality.
    /// Combine the original VP rows in f64, never a pre-rounded f32 plane
    /// (W +/- X can lose W entirely under a large camera translation).
    ///
    /// A row transform has four f32 products and three additions. Use
    /// 64*f32::EPSILON times the total absolute term magnitude as an
    /// outward allowance covering both row transforms, the inequality
    /// sum, and the additional style expansion operations. Include an
    /// underflow allowance. If intermediates could approach f32 overflow
    /// the footprint is unknown, and the caller must retain the style.
    fn upper_clip_support(&self, a: [f32; 4], b: [f32; 4], sign: f64, margin: f64) -> Option<f64> {
        let magnitude = self.clip_magnitude(a) + self.clip_magnitude(b) + margin;
        if !magnitude.is_finite() || magnitude >= f64::from(f32::MAX) * 0.5 {
            return None;
        }
        let combined = std::array::from_fn(|i| f64::from(a[i]) + sign * f64::from(b[i]));
        let allowance = magnitude * (64.0 * f64::from(f32::EPSILON)) + f64::from(f32::MIN_POSITIVE);
        let upper = self.support_wide(combined) + margin + allowance;
        upper.is_finite().then_some(upper)
    }

    /// Maximum world size of a one-pixel floor for a conventional camera
    /// whose viewport aspect agrees with its projection. Stage does not know
    /// output dimensions, so bound even a viewport of one row. The returned
    /// scales convert world reach to clip-space X and Y reach.
    ///
    /// A skew/asymmetric perspective projection or unrepresentable bound is unknown:
    /// retain the style rather than guess the size of its pixel footprint.
    pub(crate) fn world_style_floor(&self, vp: Mat4) -> Option<(f32, [f32; 2])> {
        let xyz = |i| {
            let [x, y, z, _] = row(vp, i);
            Vec3::new(x, y, z)
        };
        let (x, y, w) = (xyz(0), xyz(1), xyz(3));
        let scales = [x.length(), y.length()];
        if scales.iter().any(|s| !s.is_finite() || *s <= 0.0) {
            return None;
        }
        let (x, y) = (x.try_normalize()?, y.try_normalize()?);
        if x.dot(y).abs() > 1e-4 {
            return None;
        }
        if w != Vec3::ZERO {
            let w = w.try_normalize()?;
            if x.dot(w).abs() > 1e-4 || y.dot(w).abs() > 1e-4 {
                return None;
            }
        }
        // The raster computes W in f32 too: bound cancellation and
        // rounding before using its maximum in the one-pixel floor.
        let max_w = self.upper_clip_support(row(vp, 3), [0.; 4], 1.0, 0.0)?;
        if max_w <= 0.0 {
            return None;
        }
        let minimum = ((2.0 * max_w / f64::from(scales[1])) as f32).next_up();
        (minimum.is_finite() && minimum > 0.0).then_some((minimum, scales))
    }

    /// Side-plane support of the posed geometry plus actual styled
    /// clip-space reach. The matching viewport aspect converts world reach
    /// by the X/Y row scale. Retain the conservative grown-box depth test.
    pub(crate) fn may_contain_world_style(&self, vp: Mat4, reach: f32, scales: [f32; 2]) -> bool {
        if !reach.is_finite() || reach < 0.0 {
            return true;
        }
        let reach = reach.next_up();
        let grown = self.grown(reach);
        if !reach.is_finite() || !grown.reach.is_finite() {
            return true;
        }
        let [x, y, z, w] = [0, 1, 2, 3].map(|i| row(vp, i));
        let [mx, my] = scales.map(|s| f64::from(reach) * f64::from(s));
        // Never reject on an unknown support (including possible overflow).
        // Retain even if the other rows are finite.
        let support = [
            self.upper_clip_support(w, x, 1.0, mx),
            self.upper_clip_support(w, x, -1.0, mx),
            self.upper_clip_support(w, y, 1.0, my),
            self.upper_clip_support(w, y, -1.0, my),
            grown.upper_clip_support(z, [0.; 4], 1.0, 0.0),
            grown.upper_clip_support(w, z, -1.0, 0.0),
        ];
        support.iter().any(Option::is_none) || !support.into_iter().flatten().any(|s| s < 0.0)
    }

    /// Lowest and highest corner of the world-aligned box around these bounds.
    pub(crate) fn corners(&self) -> [Vec3; 2] {
        [self.center - self.reach, self.center + self.reach]
    }
}

fn morph_bounds(mesh: &MeshData, morph_weights: &[f32]) -> Option<Aabb> {
    if morph_weights.is_empty() || mesh.morph_targets().is_empty() {
        mesh.bounds()
    } else {
        mesh.morphed_bounds(morph_weights)
    }
}

/// Whether the broad culling box already uses exactly the relevant skin
/// palette (or no skin at all). Only transparent sorting needs the subset.
pub(crate) fn transparency_bounds_reuse_culling(
    mesh: &MeshData,
    skin: Option<&SkinPalette>,
) -> bool {
    let Some(palette) = skin.filter(|p| !p.matrices.is_empty()) else {
        return true;
    };
    if mesh.joints().is_none() || mesh.weights().is_none() {
        return true;
    }
    let active = mesh.active_skin_joints();
    active.len() == palette.matrices.len()
        && active.iter().enumerate().all(|(i, &j)| i == usize::from(j))
}

/// Conservative positional bounds for transparent ordering only. Restrict
/// the joint union to indices that actually deform vertices. Mixed-weight
/// poses remain conservatively approximated by transformed whole-mesh boxes.
pub(crate) fn transparency_pose_bounds(
    mesh: &MeshData,
    morph_weights: &[f32],
    skin: Option<&SkinPalette>,
) -> Option<Aabb> {
    let morphed = morph_bounds(mesh, morph_weights)?;
    let Some(palette) = skin.filter(|p| !p.matrices.is_empty()) else {
        return Some(morphed);
    };
    if mesh.active_skin_joints().is_empty() {
        return Some(morphed);
    }
    // The raw ID cache is sorted; clamping the same way as CPU/GPU
    // deformation keeps it monotonic, including out-of-range IDs.
    let max = palette.matrices.len() - 1;
    let mut last = None;
    let mut posed = (!mesh.is_fully_weighted()).then_some(morphed);
    for &id in mesh.active_skin_joints() {
        let index = usize::from(id).min(max);
        if last == Some(index) {
            continue;
        }
        last = Some(index);
        let part = morphed.transformed(palette.matrices[index])?;
        posed = Some(posed.map_or(part, |bounds| bounds.union(part)));
    }
    posed
}

// Test-only scoped observation of actual broad local-bound calls and loop work.
#[cfg(test)]
pub(crate) mod r109_pose_observation {
    use std::cell::Cell;

    thread_local! {
        static COUNTS: Cell<Option<(usize, usize)>> = const { Cell::new(None) };
    }

    pub(crate) fn measure<T>(run: impl FnOnce() -> T) -> (T, (usize, usize)) {
        struct Reset;
        impl Drop for Reset {
            fn drop(&mut self) {
                COUNTS.with(|counts| counts.set(None));
            }
        }
        COUNTS.with(|counts| {
            assert!(counts.replace(Some((0, 0))).is_none());
        });
        let _reset = Reset;
        let result = run();
        let counts = COUNTS.with(|counts| counts.get().unwrap());
        (result, counts)
    }

    pub(crate) fn call() {
        COUNTS.with(|counts| {
            if let Some((calls, joints)) = counts.get() {
                counts.set(Some((calls + 1, joints)));
            }
        });
    }

    pub(crate) fn joint() {
        COUNTS.with(|counts| {
            if let Some((calls, joints)) = counts.get() {
                counts.set(Some((calls, joints + 1)));
            }
        });
    }
}

/// Local bounds of a mesh as drawn, after morph targets and skinning.
///
/// Linear blend skinning places each vertex at a weighted mean of its joint
/// transforms, so the union of the box under every joint encloses the pose.
/// `None` means the extent is unknown and the object must not be culled.
pub(crate) fn posed_bounds(
    mesh: &MeshData,
    morph_weights: &[f32],
    skin: Option<&SkinPalette>,
) -> Option<Aabb> {
    #[cfg(test)]
    r109_pose_observation::call();
    let morphed = morph_bounds(mesh, morph_weights)?;
    match skin {
        Some(palette)
            if !palette.matrices.is_empty()
                && mesh.joints().is_some()
                && mesh.weights().is_some() =>
        {
            let mut posed = morphed;
            for (i, joint) in palette.matrices.iter().enumerate() {
                #[cfg(test)]
                r109_pose_observation::joint();
                let part = morphed.transformed(*joint)?;
                posed = if i == 0 { part } else { posed.union(part) };
            }
            // Vertices without weights stay in the rest pose.
            Some(if mesh.is_fully_weighted() {
                posed
            } else {
                posed.union(morphed)
            })
        }
        _ => Some(morphed),
    }
}

/// Clip volume `-w <= x, y <= w` and `0 <= z <= w` as world-space planes.
#[derive(Clone, Copy, Debug)]
pub(crate) struct ViewVolume {
    planes: [Plane; 6],
    // The same planes as x, y, z and offset lanes, which compilers turn into SIMD.
    lanes: [[f32; 6]; 4],
}

fn row(m: Mat4, i: usize) -> [f32; 4] {
    let e = m.elements;
    [e[i], e[i + 4], e[i + 8], e[i + 12]]
}

fn plane(r: [f32; 4]) -> Plane {
    Plane {
        normal: Vec3::new(r[0], r[1], r[2]),
        offset: r[3],
    }
}

impl ViewVolume {
    pub(crate) fn new(view_projection: Mat4) -> Self {
        let [x, y, z, w] = [0, 1, 2, 3].map(|i| row(view_projection, i));
        let add = |r: [f32; 4], s: f32| plane(std::array::from_fn(|i| w[i] + s * r[i]));
        let planes = [
            add(x, 1.0),
            add(x, -1.0),
            add(y, 1.0),
            add(y, -1.0),
            plane(z),
            add(z, -1.0),
        ];
        Self {
            planes,
            lanes: [
                planes.map(|p| p.normal.x),
                planes.map(|p| p.normal.y),
                planes.map(|p| p.normal.z),
                planes.map(|p| p.offset),
            ],
        }
    }

    /// Rejects only when one plane separates the whole box from the volume.
    pub(crate) fn may_contain(&self, bounds: &WorldBounds) -> bool {
        let [nx, ny, nz, offset] = &self.lanes;
        let dot = |v: Vec3, i: usize| nx[i] * v.x + ny[i] * v.y + nz[i] * v.z;
        let support: [f32; 6] = std::array::from_fn(|i| {
            dot(bounds.center, i)
                + offset[i]
                + dot(bounds.axes[0], i).abs()
                + dot(bounds.axes[1], i).abs()
                + dot(bounds.axes[2], i).abs()
        });
        !support.iter().any(|s| *s < 0.0)
    }
}

/// Decides whether an object outside the camera can still darken a visible point.
///
/// Its shadow is the box swept away from the light. A clip plane that the box is
/// behind, and that the sweep never approaches, rules the caster out.
#[derive(Clone, Debug)]
pub(crate) struct CasterVolume {
    // Planes with unit normals from which the sweep recedes.
    planes: Vec<Plane>,
    /// Reach of the shadow filter in world units. `None` for one map over the whole scene,
    /// whose texels grow with the scene.
    pub(crate) slack: Option<f32>,
}

impl CasterVolume {
    /// `to_light` points from a surface to the sun, as in [`crate::Sun::direction`].
    ///
    /// `cascades` are the settings of cascades that follow the camera. They end at a depth,
    /// while the map over the whole scene reaches every surface.
    pub(crate) fn new(
        view: &ViewVolume,
        view_projection: Mat4,
        eye: Vec3,
        to_light: Vec3,
        cascades: Option<&CsmSettings>,
    ) -> Self {
        let mut planes = view.planes.to_vec();
        let mut slack = None;
        if let Some((depth_limit, filter)) =
            cascades.and_then(|csm| csm_reach(view_projection, eye, csm))
        {
            let w = plane(row(view_projection, 3));
            planes.push(Plane {
                normal: -w.normal,
                offset: depth_limit - w.offset,
            });
            slack = Some(filter);
        }
        planes.retain(|p| p.normal.dot(-to_light) <= 0.0);
        for plane in &mut planes {
            let scale = 1.0 / plane.normal.length().max(1e-30);
            plane.normal *= scale;
            plane.offset *= scale;
        }
        Self { planes, slack }
    }

    /// Distance in world units by which the shadow of a box misses the view, 0 for a hit.
    pub(crate) fn gap(&self, bounds: &WorldBounds) -> f32 {
        let gaps = self.planes.iter().map(|p| -p.support(bounds));
        gaps.fold(0.0, f32::max)
    }
}

/// [`CasterVolume::slack`] for one map over `scene`: three texels of a coarse map, which is
/// wider than any filter in use.
pub(crate) fn fitted_slack(scene: Option<Aabb>, normal_bias: f32) -> f32 {
    /// Side of the coarsest shadow map to expect.
    const TEXELS: f32 = 256.0;
    let radius = scene.map_or(0.0, |b| b.half_extents().length());
    3.0 * 2.0 * radius / TEXELS + normal_bias
}

/// View depth beyond which no cascade is sampled, and the widest PCF footprint
/// plus normal offset in world units. `None` for non-perspective cameras.
fn csm_reach(view_projection: Mat4, eye: Vec3, csm: &CsmSettings) -> Option<(f32, f32)> {
    let w = row(view_projection, 3);
    let z = row(view_projection, 2);
    let forward = Vec3::new(w[0], w[1], w[2]);
    let scale = forward.length_squared();
    if (scale - 1.0).abs() > 1e-3 {
        return None;
    }
    // Clip z is affine in view depth: z = a * depth + b. The near plane solves z = 0.
    let a = Vec3::new(z[0], z[1], z[2]).dot(forward) / scale;
    let b = z[3] - a * w[3];
    let near = (-b / a).max(0.0);
    let far = csm.max_distance.max(near + 1.0);
    // Widest corner ray fixes the radius of the sphere fitted around a cascade.
    let inverse = view_projection.inverse()?;
    let mut spread = 0.0_f32;
    for (x, y) in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)] {
        let ray = (inverse.transform_point(Vec3::new(x, y, 0.5))? - eye).try_normalize()?;
        let cos = ray.dot(forward);
        if cos <= 1e-3 {
            return None;
        }
        spread = spread.max(1.0 / (cos * cos) - 1.0);
    }
    // The CPU reference clamps cascades to 512 texels, the coarsest map in use.
    let texels = csm.resolution.clamp(16, 512) as f32;
    let radius = (far * (0.25 + spread).sqrt() + 1.0 / 16.0) * (1.0 + 2.0 / texels);
    let depth_limit = (near + far) * 0.5 + radius;
    let filter = 3.0 * 2.0 * radius / texels + csm.normal_bias;
    (depth_limit.is_finite() && filter.is_finite()).then_some((depth_limit, filter))
}

#[cfg(test)]
mod world_style_tests {
    use super::*;

    #[test]
    fn floor_uses_farthest_positive_clip_w_and_rejects_unknown_footprints() {
        let b = WorldBounds::new(
            Aabb::new(Vec3::new(-1., -1., -8.), Vec3::new(1., 1., -2.)).unwrap(),
            Mat4::IDENTITY,
        );
        let projection = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 1., 20.).unwrap();
        let (min, scales) = b.world_style_floor(projection).unwrap();
        // A one-row image at the far end (W=8) has a 16-unit pixel.
        assert!((15.999..=16.001).contains(&min));
        assert!((scales[1] - 1.0).abs() < 1e-6);
        let (min, _) = b.world_style_floor(Mat4::IDENTITY).unwrap();
        assert!((2.0..=2.001).contains(&min));

        let mut skew = Mat4::IDENTITY;
        skew.elements[4] = 0.25;
        assert!(b.world_style_floor(skew).is_none());
        let mut tiny = Mat4::IDENTITY;
        tiny.elements[5] = f32::MIN_POSITIVE;
        tiny.elements[15] = f32::MAX;
        assert!(b.world_style_floor(tiny).is_none());

        assert!(b.may_contain_world_style(Mat4::IDENTITY, f32::MAX, [1.; 2]));
        assert!(b.may_contain_world_style(Mat4::IDENTITY, f32::INFINITY, [1.; 2]));
    }

    #[test]
    fn wide_style_support_accounts_for_f32_clip_cancellation() {
        for (x, half) in [(1e9_f32, 10.0_f32 / 3.0), (1e6, 10.0 / 999.0)] {
            let eye = Vec3::new(x, 0., 0.);
            let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
            let projection = Mat4::orthographic_rh_zo(-half, half, -half, half, 0., 10.).unwrap();
            let vp = projection.mul_mat4(view);
            let b = WorldBounds::new(
                Aabb::new(Vec3::ZERO, Vec3::ZERO).unwrap(),
                Mat4::from_translation(Vec3::new(x, 0., -5.)),
            );
            let volume = ViewVolume::new(vp);
            let physical_reach = 0.0005_f32.hypot(0.0005);
            // Both fixtures were admitted by the old physical culling test.
            assert!(volume.may_contain(&b.grown(physical_reach)));
            let (floor, scales) = b.world_style_floor(vp).unwrap();
            let reach = (0.5 * floor).hypot(0.5 * floor);
            // This directly exercises the wide support even without the
            // Stage monotonic guard.
            assert!(b.may_contain_world_style(vp, reach, scales));
        }
    }
}
