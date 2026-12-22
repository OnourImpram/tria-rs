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
}

impl WorldBounds {
    pub(crate) fn new(local: Aabb, world: Mat4) -> Self {
        let c = local.center();
        let h = local.half_extents();
        let e = world.elements;
        let column = |i: usize| Vec3::new(e[i], e[i + 1], e[i + 2]);
        let axes = [column(0) * h.x, column(4) * h.y, column(8) * h.z];
        Self {
            center: column(0) * c.x + column(4) * c.y + column(8) * c.z + column(12),
            axes,
        }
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
    let morphed = if morph_weights.is_empty() || mesh.morph_targets().is_empty() {
        mesh.bounds()?
    } else {
        mesh.morphed_bounds(morph_weights)?
    };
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
    // Plane, world-space slack scaled to the plane, and whether the sweep recedes from it.
    planes: Vec<(Plane, f32, bool)>,
}

impl CasterVolume {
    /// `to_light` points from a surface to the sun, as in [`crate::Sun::direction`].
    pub(crate) fn new(
        view: &ViewVolume,
        view_projection: Mat4,
        eye: Vec3,
        to_light: Vec3,
        csm: Option<&CsmSettings>,
    ) -> Self {
        let mut planes = view.planes.to_vec();
        let mut slack = 0.0;
        if let Some((depth_limit, filter)) =
            csm.and_then(|csm| csm_reach(view_projection, eye, csm))
        {
            let w = plane(row(view_projection, 3));
            planes.push(Plane {
                normal: -w.normal,
                offset: depth_limit - w.offset,
            });
            slack = filter;
        }
        Self {
            planes: planes
                .into_iter()
                .map(|p| (p, slack * p.normal.length(), p.normal.dot(-to_light) <= 0.0))
                .collect(),
        }
    }

    pub(crate) fn may_shadow_view(&self, bounds: &WorldBounds) -> bool {
        !self
            .planes
            .iter()
            .any(|&(p, slack, recedes)| recedes && p.support(bounds) < -slack)
    }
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
