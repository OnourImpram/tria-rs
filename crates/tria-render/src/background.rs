//! Explicit display of an independent raw linear HDR panorama. The lighting
//! environment is never implicitly used as a visible background.
use tria_math::Vec3;

use crate::environment_yaw::YawLookup;
use crate::{EnvironmentMap, Frame, ScreenRefractionSettings, ScreenRefractionStatus, ToneMapMode};

/// Maximum logical HDR16 RGBA source texture bytes for the bounded profile.
/// The corresponding CPU source is borrowed, not copied.
pub const ENVIRONMENT_BACKGROUND_MAX_TEXTURE_BYTES: usize = 64 * 1024 * 1024;
const MAX_HALF: f32 = 65504.;

/// An explicit visible environment source, separate from the lighting IBL.
/// The initial profile uses EquirectangularHdr, not procedural skies, and
/// wraps longitude while clamping latitude at the poles.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct EnvironmentBackground<'a> {
    /// Borrowed original linear RGB panorama. Never the filtered IBL cube.
    pub source: &'a EnvironmentMap,
    /// Independent finite nonnegative display intensity.
    pub intensity: f32,
}

/// Additive per-render opt-ins. Absent options use the existing rendering
/// path; neither changes the authored Frame or its pickable geometry.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct NativeRenderProfile<'a> {
    /// Independent visible environment background.
    pub environment_background: Option<EnvironmentBackground<'a>>,
    /// Existing smooth screen-space dielectric route, independently admitted.
    pub screen_refraction: Option<ScreenRefractionSettings>,
}

/// Why the requested background retains the authored solid clear.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum EnvironmentBackgroundFallback {
    /// Intensity is not finite and nonnegative.
    InvalidIntensity,
    /// Unsupported raw map kind, dimensions or tightly packed shape.
    UnsupportedSource,
    /// Source exceeds the checked logical texture budget.
    SourceBudget,
    /// Source or scaled radiance is outside the finite HDR16 range.
    RadianceRange,
    /// Separate, rigid canonical perspective camera with supported shifts is required.
    UnsupportedCamera,
    /// Unsupported exposure/post profile, image effects, nonopaque clear or fog.
    UnsupportedPost,
}

/// CPU background result, independent of any optional screen refraction.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum EnvironmentBackgroundStatus {
    /// The original panorama was sampled into the existing linear scene color.
    Applied {
        /// Number of borrowed source texels; no extra CPU image allocation.
        source_texels: usize,
    },
    /// The authored solid clear was retained.
    LegacyFallback(EnvironmentBackgroundFallback),
}

/// CPU outcomes for the explicitly requested options.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct NativeRenderProfileStatus {
    /// Absent if no background was requested.
    pub environment_background: Option<EnvironmentBackgroundStatus>,
    /// Absent if no screen-refraction option was requested.
    pub screen_refraction: Option<ScreenRefractionStatus>,
}

// Opaque metadata is separately validated from the IBL SharedBuffer's cached
// predicate. Its exact shape+revision permits a GPU owner to skip rescanning
// an already validated immutable source, never a changed COW revision.
#[doc(hidden)]
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BackgroundSourceInfo {
    width: u32,
    height: u32,
    revision: u64,
    max: f32,
    bytes: usize,
}
impl BackgroundSourceInfo {
    /// Source dimensions.
    #[must_use]
    pub fn size(self) -> [u32; 2] {
        [self.width, self.height]
    }
    /// Logical RGBA16Float texture bytes.
    #[must_use]
    pub fn texture_bytes(self) -> usize {
        self.bytes
    }
}

/// Allocation-free shared admission for an explicit background.
#[doc(hidden)]
#[derive(Clone, Copy)]
pub struct BackgroundAdmission<'a> {
    request: EnvironmentBackground<'a>,
    info: BackgroundSourceInfo,
    right: Vec3,
    up: Vec3,
    // Ordinary camera-back axis, or the ray constant shifted by its
    // two admitted off-axis perspective terms.
    back: Vec3,
    inv_projection: [f32; 2],
    inline_reinhard: bool,
}

impl BackgroundAdmission<'_> {
    /// Validated exact source identity and logical upload size.
    #[must_use]
    pub fn source_info(self) -> BackgroundSourceInfo {
        self.info
    }

    /// Validated tightly packed original RGB values.
    #[must_use]
    pub fn source_rgb(&self) -> &[f32] {
        match self.request.source {
            EnvironmentMap::EquirectangularHdr { data, .. } => data,
            EnvironmentMap::ProceduralSky { .. } => unreachable!("validated HDR panorama"),
        }
    }

    /// Independent uniform rows for camera-relative rays, intensity and the
    /// legacy inline Reinhard flag (extent.z); no shared shader ABI.
    #[must_use]
    pub fn uniform(self, width: usize, height: usize) -> [[f32; 4]; 4] {
        [
            [
                self.right.x,
                self.right.y,
                self.right.z,
                self.inv_projection[0],
            ],
            [self.up.x, self.up.y, self.up.z, self.inv_projection[1]],
            [
                self.back.x,
                self.back.y,
                self.back.z,
                self.request.intensity,
            ],
            [
                width as f32,
                height as f32,
                if self.inline_reinhard { 1. } else { 0. },
                0.,
            ],
        ]
    }

    pub(crate) fn sample(self, x: usize, y: usize, width: usize, height: usize) -> [f32; 4] {
        self.sample_direction(self.ray(x, y, width, height))
    }

    pub(crate) fn sample_yawed(
        self,
        x: usize,
        y: usize,
        width: usize,
        height: usize,
        yaw: YawLookup,
    ) -> [f32; 4] {
        self.sample_direction(yaw.rotate(self.ray(x, y, width, height)))
    }

    fn ray(self, x: usize, y: usize, width: usize, height: usize) -> Vec3 {
        let nx = 2. * (x as f32 + 0.5) / width as f32 - 1.;
        let ny = 1. - 2. * (y as f32 + 0.5) / height as f32;
        self.right * (nx * self.inv_projection[0]) + self.up * (ny * self.inv_projection[1])
            - self.back
    }

    fn sample_direction(self, direction: Vec3) -> [f32; 4] {
        // Longitude is arbitrary at an exact pole. Canonicalize both signed
        // horizontal zeros to the same u=0 convention as the GPU backdrop.
        // Do not change the shared EnvironmentMap/IBL sampling contract.
        let direction = if direction.x == 0. && direction.z == 0. {
            Vec3::new(0., direction.y, 0.)
        } else {
            direction
        };
        let [r, g, b] = self.request.source.sample(direction);
        let intensity = self.request.intensity;
        let rgb = [r * intensity, g * intensity, b * intensity];
        // Default exact-unit Reinhard already tones lit surfaces before
        // blending and its final post is passthrough. Do the same for sky
        // without changing old unlit/clear or the ordinary post process.
        let [r, g, b] = if self.inline_reinhard {
            rgb.map(|c| c / (1. + c))
        } else {
            rgb
        };
        [r, g, b, 1.]
    }
}

use EnvironmentBackgroundFallback as Fallback;

fn source_info(
    source: &EnvironmentMap,
    previous: Option<BackgroundSourceInfo>,
) -> Result<BackgroundSourceInfo, Fallback> {
    let EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data,
    } = source
    else {
        return Err(Fallback::UnsupportedSource);
    };
    if *width == 0 || *height == 0 {
        return Err(Fallback::UnsupportedSource);
    }
    let pixels = (*width as usize)
        .checked_mul(*height as usize)
        .ok_or(Fallback::SourceBudget)?;
    let bytes = pixels.checked_mul(8).ok_or(Fallback::SourceBudget)?;
    if bytes > ENVIRONMENT_BACKGROUND_MAX_TEXTURE_BYTES {
        return Err(Fallback::SourceBudget);
    }
    if pixels.checked_mul(3) != Some(data.len()) {
        return Err(Fallback::UnsupportedSource);
    }
    let revision = data.revision();
    if let Some(info) =
        previous.filter(|p| p.width == *width && p.height == *height && p.revision == revision)
    {
        return Ok(info);
    }
    let mut max = 0_f32;
    // Do not use SharedBuffer::validate_once: IBL has a different predicate.
    for &value in data.iter() {
        if !value.is_finite() || !(0. ..=MAX_HALF).contains(&value) {
            return Err(Fallback::RadianceRange);
        }
        max = max.max(value);
    }
    Ok(BackgroundSourceInfo {
        width: *width,
        height: *height,
        revision,
        max,
        bytes,
    })
}

fn half_upper(max: f64) -> f64 {
    // One full relative significand step plus one smallest subnormal step,
    // clamped to the greatest finite binary16 value. Only use this bound
    // after the underlying authored/scaled values have passed their range.
    if max == 0. {
        0.
    } else {
        (max + max / 1024. + 2_f64.powi(-24)).min(f64::from(MAX_HALF))
    }
}

fn radiance_in_range(info: BackgroundSourceInfo, intensity: f32, exposure: f32) -> bool {
    // Preserve the original R56 pre-exposure range guard. A later exposure
    // must never mask an unrepresentable scene-target write.
    let upper = half_upper(f64::from(info.max)) * f64::from(intensity);
    if upper > f64::from(MAX_HALF) {
        return false;
    }
    // Nonunit exposure additionally accounts for the HDR scene target's
    // binary16 storage of the sampled, intensity-scaled radiance. Use a
    // widened conservative bound; don't silently saturate at either step.
    exposure == 1. || half_upper(upper) * f64::from(exposure) <= f64::from(MAX_HALF)
}

fn background_post(frame: &Frame) -> Result<bool, Fallback> {
    let p = &frame.post_process;
    if !crate::refraction::no_image_effects(frame) || !p.exposure.is_finite() || p.exposure <= 0. {
        return Err(Fallback::UnsupportedPost);
    }
    // Existing CPU/GPU legacy neutral paths detect near-unit Reinhard
    // approximately. Only exact unit is unambiguous for this explicit sky
    // profile; keep the intervening nonexact neighborhood on legacy.
    if p.tone_map == ToneMapMode::Reinhard && (p.exposure - 1.).abs() <= 1e-6 {
        if p.exposure != 1. {
            return Err(Fallback::UnsupportedPost);
        }
        return Ok(true);
    }
    Ok(false)
}

/// Checked shared camera/post/source admission. The previous opaque metadata
/// may only be reused for the same actual source dimensions and COW revision.
/// Does not allocate or alter the frame.
#[doc(hidden)]
pub fn background_admission<'a>(
    frame: &Frame,
    request: EnvironmentBackground<'a>,
    previous: Option<BackgroundSourceInfo>,
) -> Result<BackgroundAdmission<'a>, Fallback> {
    if !request.intensity.is_finite() || request.intensity < 0. {
        return Err(Fallback::InvalidIntensity);
    }
    let p = frame.unjittered_projection_matrix().elements;
    let off_axis = p[8] != 0. || p[9] != 0.;
    let camera_valid = if off_axis {
        // Only the two conventional perspective shift terms may differ
        // from the original symmetric profile. Optical refraction keeps
        // its separate original projection restriction.
        crate::refraction::canonical_camera_pose(frame)
            && p[0] > 0.
            && p[5] > 0.
            && p[10] < -1.
            && p[14] < 0.
            && p[11] == -1.
            && p[15] == 0.
            && [p[1], p[2], p[3], p[4], p[6], p[7], p[12], p[13]]
                .into_iter()
                .all(|v| v == 0.)
    } else {
        crate::refraction::canonical_camera(frame)
            && frame.orthographic_mesh_view_direction().is_none()
    };
    if !camera_valid {
        return Err(Fallback::UnsupportedCamera);
    }
    let inv_projection = [p[0].recip(), p[5].recip()];
    // A conservative finite ray range on all pixel centers, including
    // intermediate squares in both the CPU and the GPU normalization.
    if inv_projection
        .into_iter()
        .any(|v| !v.is_normal() || !(0. ..=1e8).contains(&v))
    {
        return Err(Fallback::UnsupportedCamera);
    }
    let e = frame.view.elements;
    let right = Vec3::new(e[0], e[4], e[8]);
    let up = Vec3::new(e[1], e[5], e[9]);
    let back = Vec3::new(e[2], e[6], e[10]);
    let back = if off_axis {
        // clip.x = p0*x + p8*z, clip.w = -z, so the camera ray is
        // ((ndc.x+p8)/p0, (ndc.y+p9)/p5, -1). Fold the constant
        // terms into the existing private uniform's back vector. Match
        // represented reciprocal multiplication used by the pixel ray.
        // Bound this new cancellation-prone profile separately; retain
        // the older symmetric admission and arithmetic without alteration.
        const OFF_AXIS_LIMIT: f32 = 1024.;
        let offset = [p[8], p[9]];
        let shift = [offset[0] * inv_projection[0], offset[1] * inv_projection[1]];
        if inv_projection.into_iter().any(|v| v > OFF_AXIS_LIMIT)
            || shift.into_iter().zip(offset).any(|(v, original)| {
                !v.is_finite() || v.abs() > OFF_AXIS_LIMIT || (original != 0. && !v.is_normal())
            })
        {
            return Err(Fallback::UnsupportedCamera);
        }
        let shifted = back - right * shift[0] - up * shift[1];
        if !shifted.is_finite() {
            return Err(Fallback::UnsupportedCamera);
        }
        shifted
    } else {
        back
    };
    let inline_reinhard = background_post(frame)?;
    let info = source_info(request.source, previous)?;
    if !radiance_in_range(info, request.intensity, frame.post_process.exposure) {
        return Err(Fallback::RadianceRange);
    }
    Ok(BackgroundAdmission {
        request,
        info,
        right,
        up,
        back,
        inv_projection,
        inline_reinhard,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r61_background_offaxis_signed_shift_and_scope_bounds() {
        use tria_math::Mat4;

        let map = EnvironmentMap::EquirectangularHdr {
            width: 1,
            height: 1,
            data: vec![1., 0., 0.].into(),
        };
        let request = EnvironmentBackground {
            source: &map,
            intensity: 1.,
        };
        let projection = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        let frame = |projection| {
            let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
            frame.post_process.tone_map = ToneMapMode::Linear;
            frame
        };
        let symmetric = background_admission(&frame(projection), request, None).unwrap();
        assert_eq!(symmetric.uniform(4, 4)[2], [0., 0., 1., 1.]);

        let mut shifted = projection;
        shifted.elements[8] = -0.5;
        shifted.elements[9] = 0.25;
        let shifted_frame = frame(shifted);
        let admitted = background_admission(&shifted_frame, request, None).unwrap();
        assert_eq!(admitted.uniform(4, 4)[2], [0.5, -0.25, 1., 1.]);
        assert!(!crate::refraction::canonical_camera(&shifted_frame));

        let mut wide = projection;
        wide.elements[0] = 1. / 2048.;
        // Preserve the older symmetric scale limit exactly.
        assert!(background_admission(&frame(wide), request, None).is_ok());
        wide.elements[8] = 1. / 1024.;
        assert_eq!(
            background_admission(&frame(wide), request, None).err(),
            Some(Fallback::UnsupportedCamera)
        );

        let mut large_shift = projection;
        large_shift.elements[8] = -1024.;
        assert!(background_admission(&frame(large_shift), request, None).is_ok());
        large_shift.elements[8] = -1025.;
        assert_eq!(
            background_admission(&frame(large_shift), request, None).err(),
            Some(Fallback::UnsupportedCamera)
        );

        let mut underflow = projection;
        underflow.elements[0] = 2f32.powi(100);
        underflow.elements[8] = f32::MIN_POSITIVE;
        assert_eq!(
            background_admission(&frame(underflow), request, None).err(),
            Some(Fallback::UnsupportedCamera)
        );
    }

    #[test]
    fn r56_background_source_budget_range_and_cow_are_independent() {
        let mut source = EnvironmentMap::EquirectangularHdr {
            width: 1,
            height: 1,
            data: vec![2., 0., 0.].into(),
        };
        let a = source_info(&source, None).unwrap();
        assert_eq!(a.texture_bytes(), 8);
        assert!(radiance_in_range(a, 0.25, 1.));
        assert!(!radiance_in_range(a, MAX_HALF, 1.));
        let cloned = source.clone();
        let EnvironmentMap::EquirectangularHdr { data, .. } = &mut source else {
            unreachable!()
        };
        // The cached IBL-style finite/nonnegative predicate must not admit an
        // out-of-range value for the independently validated HDR16 background.
        data.to_mut()[0] = MAX_HALF + 1.;
        assert!(data.validate_once(|x| x.iter().all(|v| v.is_finite() && *v >= 0.)));
        assert_eq!(source_info(&source, Some(a)), Err(Fallback::RadianceRange));
        assert_eq!(source_info(&cloned, Some(a)), Ok(a));
        let oversized = EnvironmentMap::EquirectangularHdr {
            width: u32::MAX,
            height: u32::MAX,
            data: Vec::new().into(),
        };
        assert_eq!(source_info(&oversized, None), Err(Fallback::SourceBudget));
    }
}
