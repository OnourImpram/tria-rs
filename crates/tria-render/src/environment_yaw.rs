//! Independent native CPU panorama and authored HDR lighting yaw.
use std::f32::consts::{FRAC_PI_2, PI};
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{
    Draw, EnvironmentBackground, EnvironmentBackgroundFallback, EnvironmentMap, Frame, FrameError,
    ShadingModel,
    background::{BackgroundAdmission, background_admission},
    raster::upper3_det,
    refraction::{canonical_camera, supported_post},
};

/// An independently displayed, borrowed linear HDR panorama with world-Y yaw.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuYawBackground<'a> {
    /// The original unrotated, linear RGB panorama.
    pub source: &'a EnvironmentMap,
    /// Finite nonnegative display intensity.
    pub intensity: f32,
    /// Finite signed radians in `[-PI, PI]`.
    pub yaw: f32,
}

/// Explicit standalone CPU lookup orientations; neither changes the frame.
///
/// Positive yaw rotates the authored environment about world +Y. Sampling
/// transforms world directions by the inverse yaw. The visible panorama and
/// lighting environment are independent, even when only one is requested.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct CpuEnvironmentYaw<'a> {
    /// Visible panorama, or the ordinary solid clear when absent.
    pub background: Option<CpuYawBackground<'a>>,
    /// Rotate lookup directions into the existing authored HDR IBL source.
    /// Finite signed radians in `[-PI, PI]`; absent leaves lighting untouched.
    pub lighting_yaw: Option<f32>,
}

/// Invalid or unsupported CPU yaw request, or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuEnvironmentYawError {
    /// Background yaw is outside the finite supported interval.
    InvalidBackgroundYaw,
    /// Lighting yaw is outside the finite supported interval.
    InvalidLightingYaw,
    /// A lighting orientation was requested without authored IBL.
    MissingLighting,
    /// Lighting orientation requires a valid authored HDR panorama, not procedural sky.
    UnsupportedLightingSource,
    /// Lighting requires a supported coherent, separate and unjittered camera.
    UnsupportedCamera,
    /// Unsupported image profile, fog, shadows, selection effects or overlays.
    UnsupportedFrame,
    /// A draw is outside the bounded static opaque triangle profile.
    UnsupportedDraw {
        /// Original authored draw ordinal, before visibility filtering.
        draw_index: usize,
    },
    /// The independently requested panorama failed existing background admission.
    Background(EnvironmentBackgroundFallback),
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuEnvironmentYawError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidBackgroundYaw => f.write_str("background yaw must be finite in [-PI, PI]"),
            Self::InvalidLightingYaw => f.write_str("lighting yaw must be finite in [-PI, PI]"),
            Self::MissingLighting => f.write_str("lighting yaw requires authored IBL"),
            Self::UnsupportedLightingSource => f.write_str("lighting yaw requires a linear HDR panorama"),
            Self::UnsupportedCamera => f.write_str("lighting yaw requires a supported separate unjittered camera"),
            Self::UnsupportedFrame => f.write_str("environment yaw requires neutral Linear post-processing without fog, shadows, outlines or overlays"),
            Self::UnsupportedDraw { draw_index } => write!(f, "environment yaw draw {draw_index} requires an ordinary static opaque triangle"),
            Self::Background(reason) => write!(f, "environment yaw background: {reason:?}"),
            Self::Frame(source) => write!(f, "environment yaw rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuEnvironmentYawError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuEnvironmentYawError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

// Construct only after validating the represented angle. Cardinal rotations
// are exact signed permutations, without approximate sin(PI) or cos(PI/2)
// residuals. The optional absence encodes the two signed-zero identities.
#[derive(Clone, Copy)]
pub(crate) enum YawLookup {
    PositiveQuarter,
    NegativeQuarter,
    Half,
    General { sin: f32, cos: f32 },
}

impl YawLookup {
    fn from_angle(yaw: f32) -> Option<Self> {
        if yaw == 0.0 {
            None
        } else if yaw == FRAC_PI_2 {
            Some(Self::PositiveQuarter)
        } else if yaw == -FRAC_PI_2 {
            Some(Self::NegativeQuarter)
        } else if yaw.abs() == PI {
            Some(Self::Half)
        } else {
            let (sin, cos) = yaw.sin_cos();
            Some(Self::General { sin, cos })
        }
    }

    // Inverse of an authored positive world-Y rotation. Keep an exact pole
    // unchanged; the visible panorama's own pole convention applies afterward.
    pub(crate) fn rotate(self, direction: Vec3) -> Vec3 {
        let Vec3 { x, y, z } = direction;
        if x == 0.0 && z == 0.0 {
            return direction;
        }
        match self {
            Self::PositiveQuarter => Vec3::new(-z, y, x),
            Self::NegativeQuarter => Vec3::new(z, y, -x),
            Self::Half => Vec3::new(-x, y, -z),
            Self::General { sin, cos } => Vec3::new(cos * x - sin * z, y, sin * x + cos * z),
        }
    }
}

pub(crate) struct PreparedYaw<'a> {
    pub(crate) background: Option<BackgroundAdmission<'a>>,
    pub(crate) background_yaw: Option<YawLookup>,
    pub(crate) lighting_yaw: Option<YawLookup>,
}

fn supported_frame(frame: &Frame) -> bool {
    supported_post(frame)
        && frame.csm.is_none()
        && frame.lights.spot_shadows.is_empty()
        && frame.lights.point_shadows.is_empty()
        && frame.shadow_casters.is_empty()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.splat_clouds.is_empty()
        && frame.instance_batches.is_empty()
}

fn supported_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    let determinant = upper3_det(draw.model);
    draw.mesh.topology() == Topology::TriangleList
        && determinant.is_finite()
        && determinant > 0.0
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && !m.transparent()
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && !draw.selected
        && !draw.shadows.cast
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw
            .mesh
            .colors()
            .is_none_or(|colors| colors.iter().all(|c| c[3] == 1.0))
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    options: CpuEnvironmentYaw<'a>,
) -> Result<PreparedYaw<'a>, CpuEnvironmentYawError> {
    use CpuEnvironmentYawError as Error;
    frame.validate()?;
    if options
        .background
        .is_some_and(|b| !(-PI..=PI).contains(&b.yaw))
    {
        return Err(Error::InvalidBackgroundYaw);
    }
    if options
        .lighting_yaw
        .is_some_and(|yaw| !(-PI..=PI).contains(&yaw))
    {
        return Err(Error::InvalidLightingYaw);
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }
    // Always check every authored draw, even a hidden layer or zero angle.
    for (draw_index, draw) in frame.draws.iter().enumerate() {
        if !supported_draw(draw) {
            return Err(Error::UnsupportedDraw { draw_index });
        }
    }
    let (background, background_yaw) = if let Some(b) = options.background {
        let request = EnvironmentBackground {
            source: b.source,
            intensity: b.intensity,
        };
        let active = background_admission(frame, request, None).map_err(Error::Background)?;
        (Some(active), YawLookup::from_angle(b.yaw))
    } else {
        (None, None)
    };
    let lighting_yaw = if let Some(yaw) = options.lighting_yaw {
        let ibl = frame.environment.as_ref().ok_or(Error::MissingLighting)?;
        if !matches!(&ibl.map, EnvironmentMap::EquirectangularHdr { .. }) {
            return Err(Error::UnsupportedLightingSource);
        }
        let p = frame.unjittered_projection_matrix().elements;
        if !canonical_camera(frame) || p[0] <= 0.0 || p[5] <= 0.0 {
            return Err(Error::UnsupportedCamera);
        }
        YawLookup::from_angle(yaw)
    } else {
        None
    };
    Ok(PreparedYaw {
        background,
        background_yaw,
        lighting_yaw,
    })
}
