//! Bounded opt-in CPU screen-space dielectric transmission. The ordinary
//! renderer never allocates these immutable opaque scene snapshots.
use std::fmt;

use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};

use crate::{Draw, Fog, Frame, FrameError, ShadingModel, ToneMapMode};

/// Maximum additional logical CPU snapshot bytes for this opt-in profile.
///
/// The snapshot is one linear RGBA f32 image and one f32 depth image.
/// This is a checked logical allocation budget, not a process RSS claim.
pub const SCREEN_REFRACTION_MAX_SNAPSHOT_BYTES: usize = 64 * 1024 * 1024;

/// Explicit sharp, single-layer scene transmission for the CPU renderer.
///
/// It is an approximate screen-space profile, not authored volume
/// thickness or multi-layer ray tracing. Existing render calls do not
/// opt in. See `SoftwareFramebuffer::render_with_screen_refraction`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ScreenRefractionSettings {
    /// Finite nonnegative world-space ray length through the smooth surface.
    /// Zero samples straight through; positive values shift the scene sample.
    pub ray_length: f32,
}

/// Invalid explicit smooth-screen absorption settings or ordinary frame failure.
///
/// Options are validated before any framebuffer writes, even if the valid
/// frame would otherwise take the legacy or no-optical-draw route.
#[derive(Clone, Debug, PartialEq)]
pub enum ScreenRefractionAbsorptionError {
    /// A linear attenuation color component is not finite in [0, 1].
    InvalidAttenuationColor,
    /// Attenuation distance is not positive finite or positive infinity.
    InvalidAttenuationDistance,
    /// World-space traveled ray length is negative or nonfinite.
    InvalidRayLength,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for ScreenRefractionAbsorptionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidAttenuationColor => {
                f.write_str("screen refraction absorption color requires finite linear RGB in [0, 1]")
            }
            Self::InvalidAttenuationDistance => {
                f.write_str("screen refraction absorption distance requires a positive finite value or positive infinity")
            }
            Self::InvalidRayLength => {
                f.write_str("screen refraction absorption requires a finite nonnegative world-space ray length")
            }
            Self::Frame(source) => write!(f, "screen refraction absorption: {source}"),
        }
    }
}

impl std::error::Error for ScreenRefractionAbsorptionError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for ScreenRefractionAbsorptionError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

// Validate every option even for a neutral medium or unsupported optical draw.
// The represented f32 ratio can underflow or overflow in f32, but not in f64.
// Precompute these linear factors once per render, never per fragment.
pub(crate) fn absorption_factors(
    settings: ScreenRefractionSettings,
    color: [f32; 3],
    distance: f32,
) -> Result<Option<[f32; 3]>, ScreenRefractionAbsorptionError> {
    use ScreenRefractionAbsorptionError as Error;
    if !color.into_iter().all(|c| (0. ..=1.).contains(&c)) {
        return Err(Error::InvalidAttenuationColor);
    }
    if distance.is_nan() || distance <= 0. {
        return Err(Error::InvalidAttenuationDistance);
    }
    let length = settings.ray_length;
    if !length.is_finite() || length < 0. {
        return Err(Error::InvalidRayLength);
    }
    if length == 0. || distance == f32::INFINITY {
        return Ok(None);
    }
    let ratio = f64::from(length) / f64::from(distance);
    let factors = color.map(|c| {
        if c == 0. {
            0.
        } else if c == 1. {
            1.
        } else {
            f64::from(c).powf(ratio) as f32
        }
    });
    // An exactly neutral represented result takes the literal old path.
    Ok((factors != [1.; 3]).then_some(factors))
}

/// Why an explicitly requested CPU screen-refraction profile retained the
/// previous optical approximation rather than altering an unsupported scene.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ScreenRefractionFallback {
    /// A negative or nonfinite ray length.
    InvalidSettings,
    /// Noncanonical separate camera or active jitter.
    UnsupportedCamera,
    /// Nonlinear/inline post, active image effects, fog, outline, or clear alpha.
    UnsupportedPost,
    /// The optical material or draw is outside the initial sharp dielectric profile.
    UnsupportedMaterial,
    /// Multiple or mixed optical/transparent draws, invalid draw order, or overlays.
    UnsupportedScene,
    /// Checked snapshot byte budget or reservation failed.
    SnapshotBudget,
}

/// Outcome of an explicit CPU screen-refraction request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ScreenRefractionStatus {
    /// The eligible draw used the immutable opaque-scene route. Individual
    /// invalid or blocked exit samples fall back to the straight-through
    /// scene sample or legacy shading; no guarantee of visible bent pixels.
    Applied {
        /// Logical bytes reserved for the color and depth snapshot.
        snapshot_bytes: usize,
    },
    /// No submitted optical draw, so no snapshot was needed.
    NoOpticalDraw,
    /// The previous optical approximation was retained. An independently
    /// requested background may still be applied.
    LegacyFallback(ScreenRefractionFallback),
}

use ScreenRefractionFallback as Fallback;
use ScreenRefractionStatus as Status;

pub(crate) struct OpaqueSnapshot {
    pub(crate) draw_index: usize,
    pub(crate) bytes: usize,
    size: [usize; 2],
    vp: Mat4,
    ray_length: f32,
    absorption: Option<[f32; 3]>,
    color: Vec<[f32; 4]>,
    depth: Vec<f32>,
}

fn visible(frame: &Frame, draw: &Draw) -> bool {
    (draw.layer_mask & frame.layer_mask) != 0
        && !draw.mesh.indices().is_empty()
        && !draw.material.fully_masked()
}

// Shared rigid, separately represented, unjittered camera pose. Projection
// shape admission remains the responsibility of each optical profile.
pub(crate) fn canonical_camera_pose(frame: &Frame) -> bool {
    if frame.jitter_offset != [0.; 2] || frame.view_projection != frame.unjittered_view_projection()
    {
        return false;
    }
    let projection = frame.unjittered_projection_matrix();
    if !projection.is_finite()
        || !frame.view.is_finite()
        || projection.mul_mat4(frame.view) != frame.view_projection
    {
        return false;
    }
    let e = frame.view.elements;
    if [e[3], e[7], e[11], e[15]] != [0., 0., 0., 1.] {
        return false;
    }
    let right = Vec3::new(e[0], e[4], e[8]);
    let up = Vec3::new(e[1], e[5], e[9]);
    let back = Vec3::new(e[2], e[6], e[10]);
    const TOLERANCE: f32 = 1e-4;
    if [right, up, back]
        .into_iter()
        .any(|axis| (axis.length_squared() - 1.).abs() > TOLERANCE)
        || right.dot(up).abs() > TOLERANCE
        || right.dot(back).abs() > TOLERANCE
        || up.dot(back).abs() > TOLERANCE
        || right.cross(up).dot(back) <= 0.
    {
        return false;
    }
    let eye = frame
        .view
        .transform_vec4([frame.eye.x, frame.eye.y, frame.eye.z, 1.]);
    eye.iter().all(|v| v.is_finite())
        && !eye[..3].iter().any(|v| v.abs() > TOLERANCE)
        && eye[3] == 1.
}

pub(crate) fn canonical_camera(frame: &Frame) -> bool {
    if !canonical_camera_pose(frame) {
        return false;
    }
    if frame.orthographic_mesh_view_direction().is_some() {
        return true;
    }
    // Finite symmetric conventional RH perspective, not a combined-only or
    // arbitrary custom projection. The actual view-projection is still used.
    let p = frame.unjittered_projection_matrix().elements;
    p[0] > 0.
        && p[5] > 0.
        && p[10] < -1.
        && p[14] < 0.
        && p[11] == -1.
        && p[15] == 0.
        && [p[1], p[2], p[3], p[4], p[6], p[7], p[8], p[9], p[12], p[13]]
            .into_iter()
            .all(|v| v == 0.)
}

pub(crate) fn supported_post(frame: &Frame) -> bool {
    let p = &frame.post_process;
    p.tone_map == ToneMapMode::Linear && p.exposure == 1. && no_image_effects(frame)
}

// Shared strict image-effect and fog exclusions. Screen refraction retains
// its exact Linear/unit-exposure check; the panorama admits more tone curves.
pub(crate) fn no_image_effects(frame: &Frame) -> bool {
    let p = &frame.post_process;
    p.vignette == 0.
        && p.chromatic_aberration == 0.
        && p.film_grain == 0.
        && !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && !p.fxaa_enabled
        && !frame.has_outline()
        && matches!(frame.lights.fog, Fog::None)
        && frame.clear[3] == 1.
}

fn eligible(draw: &Draw) -> bool {
    let m = &draw.material;
    let determinant = crate::raster::upper3_det(draw.model);
    draw.mesh.topology() == Topology::TriangleList
        && draw.skin_index.is_none()
        && draw.morph_weights.is_empty()
        && determinant.is_finite()
        && determinant > 0.
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Physical
        )
        && m.transmission > 0.
        && m.alpha_cutoff.is_none()
        && !m.alpha_blended()
        && !m.double_sided
        && m.metallic == 0.
        && m.roughness <= 0.045
        && m.ior >= 1.
        && m.clearcoat == 0.
        && m.sheen_color == [0.; 3]
        && m.iridescence == 0.
        && m.anisotropy == 0.
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
}

fn snapshot_size(size: [usize; 2]) -> Option<(usize, usize)> {
    let count = size[0].checked_mul(size[1])?;
    let bytes = count.checked_mul(size_of::<[f32; 4]>() + size_of::<f32>())?;
    (bytes <= SCREEN_REFRACTION_MAX_SNAPSHOT_BYTES).then_some((count, bytes))
}

/// Validated, allocation-free admission for the shared smooth-dielectric profile.
#[doc(hidden)]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ScreenRefractionAdmission {
    /// Sole admitted optical draw in the caller's ordered frame.
    pub draw_index: usize,
    /// Number of pixels in the checked viewport.
    pub pixel_count: usize,
    /// Checked logical CPU snapshot allocation size.
    pub snapshot_bytes: usize,
}

/// Shared CPU/GPU profile admission, after ordinary frame validation.
/// Does not allocate snapshots or certify any GPU resources.
#[doc(hidden)]
pub fn screen_refraction_admission(
    frame: &Frame,
    size: [usize; 2],
    settings: ScreenRefractionSettings,
) -> Result<ScreenRefractionAdmission, Status> {
    let fallback = |reason| Status::LegacyFallback(reason);
    if !settings.ray_length.is_finite() || settings.ray_length < 0. {
        return Err(fallback(Fallback::InvalidSettings));
    }
    let mut optical = frame
        .draws
        .iter()
        .enumerate()
        .filter(|(_, d)| visible(frame, d) && d.material.transmission > 0.);
    let Some((draw_index, draw)) = optical.next() else {
        return Err(Status::NoOpticalDraw);
    };
    if optical.next().is_some() {
        return Err(fallback(Fallback::UnsupportedScene));
    }
    if !eligible(draw) {
        return Err(fallback(Fallback::UnsupportedMaterial));
    }
    // Preserve the original complete image ordering. An admitted
    // optical draw must be the sole transparent draw and last visible
    // mesh in the caller's already ordered Frame.
    if frame.draws.iter().enumerate().any(|(i, d)| {
        visible(frame, d) && i != draw_index && (i > draw_index || d.material.transparent())
    }) || !frame.splat_batches.is_empty()
        || !frame.particle_batches.is_empty()
        || !frame.debug_lines.is_empty()
    {
        return Err(fallback(Fallback::UnsupportedScene));
    }
    if !canonical_camera(frame) {
        return Err(fallback(Fallback::UnsupportedCamera));
    }
    if !supported_post(frame) {
        return Err(fallback(Fallback::UnsupportedPost));
    }
    let (count, bytes) = snapshot_size(size).ok_or_else(|| fallback(Fallback::SnapshotBudget))?;
    Ok(ScreenRefractionAdmission {
        draw_index,
        pixel_count: count,
        snapshot_bytes: bytes,
    })
}

impl OpaqueSnapshot {
    /// Called only by the explicit API, after ordinary frame validation.
    pub(crate) fn prepare(
        frame: &Frame,
        size: [usize; 2],
        settings: ScreenRefractionSettings,
    ) -> Result<Self, Status> {
        let admission = screen_refraction_admission(frame, size, settings)?;
        let fallback = |reason| Status::LegacyFallback(reason);
        let count = admission.pixel_count;
        let bytes = admission.snapshot_bytes;
        let draw_index = admission.draw_index;
        let mut color = Vec::new();
        let mut depth = Vec::new();
        color
            .try_reserve_exact(count)
            .map_err(|_| fallback(Fallback::SnapshotBudget))?;
        depth
            .try_reserve_exact(count)
            .map_err(|_| fallback(Fallback::SnapshotBudget))?;
        Ok(Self {
            draw_index,
            bytes,
            size,
            vp: frame.unjittered_view_projection(),
            ray_length: settings.ray_length,
            absorption: None,
            color,
            depth,
        })
    }

    /// Attach the separately validated, precomputed medium only to this snapshot.
    pub(crate) fn with_absorption(mut self, factors: Option<[f32; 3]>) -> Self {
        self.absorption = factors;
        self
    }

    /// Exact one-time copy after ordinary opaque drawing and before the
    /// optical draw. Nothing writes these arrays during band rendering.
    pub(crate) fn capture(&mut self, color: &[[f32; 4]], depth: &[f32]) {
        debug_assert!(self.color.is_empty() && self.depth.is_empty());
        debug_assert_eq!(color.len(), self.size[0] * self.size[1]);
        debug_assert_eq!(depth.len(), color.len());
        self.color.extend_from_slice(color);
        self.depth.extend_from_slice(depth);
    }

    fn rgb(&self, index: usize) -> Option<[f32; 3]> {
        let [r, g, b, a] = *self.color.get(index)?;
        (a == 1. && [r, g, b].into_iter().all(f32::is_finite)).then_some([r, g, b])
    }

    /// Return the selected captured scene RGB, with an optional linear medium.
    /// An invalid sample stays None so ordinary legacy fragment shading is unchanged.
    pub(crate) fn behind(
        &self,
        pixel: [usize; 2],
        entry_depth: f32,
        pos: Vec3,
        normal: Vec3,
        view: Vec3,
        ior: f32,
    ) -> Option<[f32; 3]> {
        let rgb = self.sample_behind(pixel, entry_depth, pos, normal, view, ior)?;
        Some(if let Some(factors) = self.absorption {
            std::array::from_fn(|c| rgb[c] * factors[c])
        } else {
            rgb
        })
    }

    /// Project a clear dielectric ray exit into the immutable opaque image.
    /// Unknown/offscreen/foreground exits use the straight-through current
    /// pixel, never stale data or edge clamping.
    fn sample_behind(
        &self,
        pixel: [usize; 2],
        entry_depth: f32,
        pos: Vec3,
        normal: Vec3,
        view: Vec3,
        ior: f32,
    ) -> Option<[f32; 3]> {
        let [width, height] = self.size;
        let straight = pixel[1] * width + pixel[0];
        let straight_rgb = self.rgb(straight)?;
        let c = normal.dot(view);
        if !c.is_finite() || c <= 0. || !pos.is_finite() {
            return None;
        }
        if self.ray_length == 0. || ior == 1. {
            return Some(straight_rgb);
        }
        let c = c.min(1.);
        let eta = 1. / ior;
        let radicand = 1. - eta * eta * (1. - c * c);
        if !radicand.is_finite() || radicand < 0. {
            return Some(straight_rgb);
        }
        let ray = normal * (eta * c - radicand.sqrt()) - view * eta;
        let exit = pos + ray * self.ray_length;
        let clip = self.vp.transform_vec4([exit.x, exit.y, exit.z, 1.]);
        let [x, y, z, w] = clip;
        if !clip.into_iter().all(f32::is_finite) || w <= 0. {
            return Some(straight_rgb);
        }
        let (x, y, z) = (x / w, y / w, z / w);
        if !(-1. ..=1.).contains(&x)
            || !(-1. ..=1.).contains(&y)
            || !(entry_depth..=1.).contains(&z)
        {
            return Some(straight_rgb);
        }
        let sx = ((x * 0.5 + 0.5) * width as f32).floor() as usize;
        let sy = ((0.5 - y * 0.5) * height as f32).floor() as usize;
        if sx >= width || sy >= height {
            return Some(straight_rgb);
        }
        let index = sy * width + sx;
        if self.depth[index] >= z {
            Some(self.rgb(index).unwrap_or(straight_rgb))
        } else {
            Some(straight_rgb)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checked_snapshot_budget_never_needs_an_extreme_allocation() {
        assert_eq!(snapshot_size([1920, 1080]), Some((2073600, 41472000)));
        assert_eq!(snapshot_size([3840, 2160]), None);
        assert_eq!(snapshot_size([usize::MAX, 2]), None);
        assert_eq!(snapshot_size([usize::MAX, 1]), None);
    }
}
