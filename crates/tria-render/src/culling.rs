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
    let morphed = morph_bounds(mesh, morph_weights)?;
    match skin {
        Some(palette)
            if !palette.matrices.is_empty()
                && mesh.joints().is_some()
                && mesh.weights().is_some() =>
        {
            let mut posed = morphed;
            for (i, joint) in palette.matrices.iter().enumerate() {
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
