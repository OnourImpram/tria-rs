//! Conservative whole-static-draw admission for the explicit CPU color pass.
//! This deliberately uses the renderer's represented f32 transform order,
//! not a reconstructed f64 center/extent or a geometric six-corner test.
use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};

use crate::{Draw, Frame, FrameError, ShadingModel};

const MIN_VERTICES: usize = 1024;
const MAX_COMPONENT: f32 = 65536.0;
const CLIP_MARGIN: f64 = 512.0 * f32::EPSILON as f64;

/// Actual main-color draw-preparation work for a successful explicit
/// static-frustum render. Every count is an occurrence, including shared
/// mesh instances. Layer/empty/fully-masked exclusions precede counting.
/// Auxiliary shadow, outline and overlay work is not included.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CpuFrustumCullReport {
    /// Original active main-color draws considered, including fallbacks.
    pub considered_draws: usize,
    /// Draws retained for the ordinary ScreenMesh constructor.
    pub retained_draws: usize,
    /// Draws certified completely outside one homogeneous clip plane.
    pub culled_draws: usize,
    /// Original input vertices omitted with certified draws, not unique assets.
    pub culled_vertices: usize,
    /// Original indexed triangle occurrences omitted with certified draws.
    pub culled_triangles: usize,
    /// Successful ordinary main-color ScreenMesh constructions.
    pub prepared_draws: usize,
    /// Original vertex occurrences passed to those successful constructions.
    pub prepared_vertices: usize,
    /// Actual returned screen-corner occurrences, including styled expansion.
    pub prepared_corners: usize,
}

fn checked_count(total: &mut usize, n: usize) -> Result<(), FrameError> {
    *total = total.checked_add(n).ok_or(FrameError::Size)?;
    Ok(())
}

impl CpuFrustumCullReport {
    pub(crate) fn considered(&mut self, draw: &Draw, culled: bool) -> Result<(), FrameError> {
        checked_count(&mut self.considered_draws, 1)?;
        if culled {
            checked_count(&mut self.culled_draws, 1)?;
            checked_count(&mut self.culled_vertices, draw.mesh.vertices().len())?;
            checked_count(&mut self.culled_triangles, draw.mesh.triangle_count())?;
        } else {
            checked_count(&mut self.retained_draws, 1)?;
        }
        Ok(())
    }

    pub(crate) fn prepared(&mut self, draw: &Draw, corners: usize) -> Result<(), FrameError> {
        checked_count(&mut self.prepared_draws, 1)?;
        checked_count(&mut self.prepared_vertices, draw.mesh.vertices().len())?;
        checked_count(&mut self.prepared_corners, corners)
    }
}

fn bounded(x: f32) -> bool {
    x.is_finite() && x.abs() <= MAX_COMPONENT
}

fn bounded_matrix(m: Mat4) -> bool {
    m.elements.into_iter().all(bounded)
}

/// Admission is deliberately conservative. The main-color proof does not
/// prove visibility for any shadow, selected overlay, styled primitive, or
/// jittered/custom view. Such frames otherwise render normally.
pub(crate) fn frame_eligible(frame: &Frame, vp: Mat4) -> bool {
    let pp = &frame.post_process;
    if frame.jitter_offset != [0.0, 0.0]
        || frame.csm.is_some()
        || !frame.shadow_casters.is_empty()
        || !frame.lights.spot_shadows.is_empty()
        || !frame.lights.point_shadows.is_empty()
        || frame.has_outline()
        || !frame.debug_lines.is_empty()
        || !frame.particle_batches.is_empty()
        || !frame.splat_batches.is_empty()
        || !frame.custom_shaders.is_empty()
        || pp.bloom_enabled
        || pp.ssao_enabled
        || pp.fxaa_enabled
        || pp.taa_enabled
        || pp.ssr_enabled
        || pp.volumetric_fog_enabled
        || pp.dof_enabled
        || pp.motion_blur_enabled
        || pp.vignette != 0.0
        || pp.chromatic_aberration != 0.0
        || pp.film_grain != 0.0
    {
        return false;
    }
    let projection = frame.unjittered_projection_matrix();
    if !bounded_matrix(frame.view)
        || !bounded_matrix(projection)
        || !bounded_matrix(vp)
        || !frame.view.is_affine()
        || projection != frame.projection
        || projection.mul_mat4(frame.view) != vp
        || frame.view_projection != vp
    {
        return false;
    }
    let p = projection.elements;
    if p[0] <= 0.0 || p[5] <= 0.0 {
        return false;
    }
    let perspective = p[10] < -1.0
        && p[14] < 0.0
        && p[11] == -1.0
        && p[15] == 0.0
        && [p[1], p[2], p[3], p[4], p[6], p[7], p[8], p[9], p[12], p[13]]
            .into_iter()
            .all(|x| x == 0.0);
    let ortho = frame.orthographic_mesh_view_direction().is_some();
    if !perspective && !ortho {
        return false;
    }
    // Recognize a coherent, proper rigid view, including its authored eye.
    // Numerical tolerance is only camera admission; the actual conservative
    // bounds below use the literal represented matrix, never a fitted view.
    let v = frame.view.elements;
    let (right, up, back) = (
        Vec3::new(v[0], v[4], v[8]),
        Vec3::new(v[1], v[5], v[9]),
        Vec3::new(v[2], v[6], v[10]),
    );
    const AXIS_TOLERANCE: f32 = 1e-4;
    if [right, up, back]
        .into_iter()
        .any(|axis| (axis.length_squared() - 1.0).abs() > AXIS_TOLERANCE)
        || right.dot(up).abs() > AXIS_TOLERANCE
        || right.dot(back).abs() > AXIS_TOLERANCE
        || up.dot(back).abs() > AXIS_TOLERANCE
        || right.cross(up).dot(back) <= 0.0
        || !frame.eye.to_array().into_iter().all(bounded)
    {
        return false;
    }
    let eye = frame
        .view
        .transform_vec4([frame.eye.x, frame.eye.y, frame.eye.z, 1.0]);
    eye[..3]
        .iter()
        .all(|x| x.is_finite() && x.abs() <= AXIS_TOLERANCE)
        && eye[3] == 1.0
}

/// Interval endpoints are represented f32 values. Correctly rounded
/// multiplication by a constant and addition are monotonic, so endpoint
/// evaluation in exactly the old operation order encloses every represented
/// vertex evaluation. Signed zero is numerically equal for this certificate.
/// No fused multiply-add, corner-only f64 evaluation, or reassociation.
#[derive(Clone, Copy)]
struct Interval {
    lo: f32,
    hi: f32,
}

impl Interval {
    const ONE: Self = Self { lo: 1.0, hi: 1.0 };

    fn new(lo: f32, hi: f32) -> Option<Self> {
        (bounded(lo) && bounded(hi) && lo <= hi).then_some(Self { lo, hi })
    }

    fn mul(self, a: f32) -> Option<Self> {
        let lo = self.lo * a;
        let hi = self.hi * a;
        // Reject non-finite intermediates before min/max could hide NaN.
        if !bounded(lo) || !bounded(hi) {
            return None;
        }
        Self::new(lo.min(hi), lo.max(hi))
    }

    fn add(self, b: Self) -> Option<Self> {
        Self::new(self.lo + b.lo, self.hi + b.hi)
    }

    fn magnitude(self) -> f64 {
        f64::from(self.lo.abs().max(self.hi.abs()))
    }
}

fn multiply(m: Mat4, v: [Interval; 4]) -> Option<[Interval; 4]> {
    let row = |i: usize| {
        // Exactly Mat4::transform_vec4's left-associated f32 products/sums.
        v[0].mul(m.elements[i])?
            .add(v[1].mul(m.elements[i + 4])?)?
            .add(v[2].mul(m.elements[i + 8])?)?
            .add(v[3].mul(m.elements[i + 12])?)
    };
    Some([row(0)?, row(1)?, row(2)?, row(3)?])
}

/// Return true only when the actual legacy clipper has no possible output.
/// Every uncertain condition, including finite out-of-profile transforms,
/// returns false so the old constructor still observes its own errors.
pub(crate) fn discard(draw: &Draw, vp: Mat4) -> bool {
    let material = &draw.material;
    if draw.mesh.vertices().len() < MIN_VERTICES
        || draw.mesh.topology() != Topology::TriangleList
        || draw.skin_index.is_some()
        || draw.mesh.joints().is_some()
        || draw.mesh.weights().is_some()
        || !draw.morph_weights.is_empty()
        || !draw.mesh.morph_targets().is_empty()
        || draw.selected
        || material.transparent()
        || material.alpha_cutoff.is_some()
        || material.line.is_some()
        || material.point.is_some()
        || !matches!(
            material.effective_shading_model(),
            ShadingModel::Unlit | ShadingModel::Standard | ShadingModel::Physical
        )
        || !draw.model.is_affine()
        || !bounded_matrix(draw.model)
    {
        return false;
    }
    let Some(bounds) = draw.mesh.bounds() else {
        return false;
    };
    // MeshData's cached box includes *all* original vertices, including
    // those unreferenced by the index buffer. Deformation is absent here.
    let min = bounds.min();
    let max = bounds.max();
    let (Some(x), Some(y), Some(z)) = (
        Interval::new(min.x, max.x),
        Interval::new(min.y, max.y),
        Interval::new(min.z, max.z),
    ) else {
        return false;
    };
    let Some(mut world) = multiply(draw.model, [x, y, z, Interval::ONE]) else {
        return false;
    };
    // Affine W must be exactly one for the ordinary transform_point divide
    // to be exact and for its exceptional recovery path to be unreachable.
    if world[3].lo != 1.0 || world[3].hi != 1.0 {
        return false;
    }
    world[3] = Interval::ONE;
    let Some(clip) = multiply(vp, world) else {
        return false;
    };
    let [x, y, z, w] = clip;
    let magnitude = clip
        .into_iter()
        .map(Interval::magnitude)
        .fold(1.0, f64::max);
    // The six bounds correspond to Corner::distances. f64 is used only
    // to bound the magnitude and compare a strict distance margin over
    // already certified represented clip endpoints.
    let upper = [
        f64::from(w.hi) + f64::from(x.hi),
        f64::from(w.hi) - f64::from(x.lo),
        f64::from(w.hi) + f64::from(y.hi),
        f64::from(w.hi) - f64::from(y.lo),
        f64::from(z.hi),
        f64::from(w.hi) - f64::from(z.lo),
    ];
    // Earlier homogeneous clipping planes may introduce rounded vertices.
    // With opposite nonzero finite signed distances, the old t is in [0,1].
    // For each component its f32 a*(1-t)+b*t incurs at most 16 eps*(M+E)
    // absolute error including subtraction and subnormals (M >= 1).
    // After at most five previous planes E < 81 eps*M. Two component
    // errors and the final distance rounding are < 165 eps*M. The
    // deliberately larger 512 eps*M guard retains all uncertain borders,
    // including exact zero and the one-ULP far-plane mix witness.
    upper.into_iter().any(|d| d < -CLIP_MARGIN * magnitude)
}
