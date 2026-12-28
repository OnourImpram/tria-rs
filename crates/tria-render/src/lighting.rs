//! Multi-light PBR rig, atmospheric fog, 9-band SH IBL, and post-processing extensions.

use tria_math::Vec3;

use crate::{Blending, LightShadow, RectAreaLight, Sun};

/// Omnidirectional point light with physically plausible inverse-square falloff.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PointLight {
    /// World-space position.
    pub position: Vec3,
    /// Linear RGB color.
    pub color: [f32; 3],
    /// Luminous intensity scalar.
    pub intensity: f32,
    /// Maximum attenuation range in world units.
    pub range: f32,
}

impl PointLight {
    /// Evaluates smooth windowed inverse-square attenuation at distance `d`.
    #[must_use]
    pub fn attenuation(&self, distance: f32) -> f32 {
        if !distance.is_finite() || distance < 0.0 || self.range <= 0.0 {
            return 0.0;
        }
        let ratio = (distance / self.range).clamp(0.0, 1.0);
        let window = (1.0 - ratio * ratio * ratio * ratio).max(0.0);
        (window * window) / (distance * distance + 1.0)
    }
}

/// Light that arrives everywhere from the same direction, like that of a distant star.
///
/// It works like [`Sun`] on every built-in shading model, but casts no shadow. Every surface
/// pixel evaluates every one of them. Custom shaders and volumetric fog see only the sun.
///
/// ```
/// use tria_render::{DirectionalLight, LightingRig};
/// use tria_math::Vec3;
/// let mut rig = LightingRig::default();
/// // A cool light from behind, next to the sun of the rig.
/// rig.directionals.push(DirectionalLight {
///     direction: Vec3::new(0.0, 0.4, -1.0),
///     color: [0.6, 0.8, 1.0],
///     intensity: 2.0,
/// });
/// ```
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DirectionalLight {
    /// World direction from surfaces towards the light, as in [`Sun::direction`], of any length
    /// but zero (default straight up).
    pub direction: Vec3,
    /// Linear RGB color (`>= 0.0`, default white).
    pub color: [f32; 3],
    /// Radiance that `color` is multiplied by (`>= 0.0`, default `1.0`).
    pub intensity: f32,
}

impl Default for DirectionalLight {
    fn default() -> Self {
        Self {
            direction: Vec3::Y,
            color: [1.0; 3],
            intensity: 1.0,
        }
    }
}

impl DirectionalLight {
    /// Linear RGB radiance that arrives from [`Self::direction`].
    #[must_use]
    pub fn radiance(&self) -> [f32; 3] {
        self.color.map(|c| c * self.intensity)
    }
}

/// Focused cone spotlight with inner/outer angular penumbra.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SpotLight {
    /// World-space position.
    pub position: Vec3,
    /// Normalized direction the spotlight points toward.
    pub direction: Vec3,
    /// Linear RGB color.
    pub color: [f32; 3],
    /// Luminous intensity scalar.
    pub intensity: f32,
    /// Maximum attenuation range.
    pub range: f32,
    /// Inner cone half-angle in radians (full intensity).
    pub inner_angle: f32,
    /// Outer cone half-angle in radians (zero intensity).
    pub outer_angle: f32,
}

impl SpotLight {
    /// Evaluates combined radial and angular attenuation for a fragment at `world_pos`.
    #[must_use]
    pub fn attenuation_at(&self, world_pos: Vec3) -> f32 {
        let to_frag = world_pos - self.position;
        let dist = to_frag.length();
        if dist <= 1e-6 || self.range <= 0.0 {
            return 0.0;
        }
        let ratio = (dist / self.range).clamp(0.0, 1.0);
        let window = (1.0 - ratio.powi(4)).max(0.0);
        let radial = (window * window) / (dist * dist + 1.0);

        let dir = self.direction.try_normalize().unwrap_or(-Vec3::Y);
        let cos_theta = (to_frag / dist).dot(dir);
        let cos_outer = self.outer_angle.cos();
        let cos_inner = self.inner_angle.cos().max(cos_outer + 1e-4);
        let angular = ((cos_theta - cos_outer) / (cos_inner - cos_outer)).clamp(0.0, 1.0);
        radial * angular * angular
    }
}

/// Immutable angular parameters of a spot light. The CPU renderer can
/// prepare these once for a frame instead of normalizing the same source
/// direction and evaluating the same two cosines at each fragment.
#[derive(Clone, Copy)]
pub(crate) struct SpotCone {
    direction: Vec3,
    cos_outer: f32,
    cos_inner: f32,
}

impl SpotCone {
    fn from_light(light: &SpotLight) -> Self {
        let cos_outer = light.outer_angle.cos();
        Self {
            direction: light.direction.try_normalize().unwrap_or(-Vec3::Y),
            cos_outer,
            cos_inner: light.inner_angle.cos().max(cos_outer + 1e-4),
        }
    }

    /// Keep unusual/nonfinite authored inputs on the original evaluator.
    pub(crate) fn prepare(light: &SpotLight) -> Option<Self> {
        (light.position.is_finite()
            && light.direction.is_finite()
            && light.direction != Vec3::ZERO
            && light.range.is_finite()
            && light.range > 0.0
            && light.inner_angle.is_finite()
            && light.outer_angle.is_finite()
            && light.intensity.is_finite()
            && light.color.iter().all(|c| c.is_finite()))
        .then(|| Self::from_light(light))
    }

    /// The original radial/angular arithmetic, with the same represented
    /// world-to-fragment vector, distance, and multiplication association.
    pub(crate) fn attenuation(self, to_frag: Vec3, dist: f32, range: f32) -> f32 {
        if dist <= 1e-6 || range <= 0.0 {
            return 0.0;
        }
        let ratio = (dist / range).clamp(0.0, 1.0);
        let window = (1.0 - ratio.powi(4)).max(0.0);
        let radial = (window * window) / (dist * dist + 1.0);
        let cos_theta = (to_frag / dist).dot(self.direction);
        let angular =
            ((cos_theta - self.cos_outer) / (self.cos_inner - self.cos_outer)).clamp(0.0, 1.0);
        radial * angular * angular
    }
}

/// Two-pole ambient sky/ground hemisphere light.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HemisphereLight {
    /// Linear RGB color coming from `+Y` sky.
    pub sky_color: [f32; 3],
    /// Linear RGB color bouncing from `-Y` ground.
    pub ground_color: [f32; 3],
    /// Ambient intensity multiplier.
    pub intensity: f32,
}

impl HemisphereLight {
    /// Evaluates diffuse irradiance for a unit surface normal.
    #[must_use]
    pub fn evaluate(&self, normal: Vec3) -> [f32; 3] {
        let t = (normal.y * 0.5 + 0.5).clamp(0.0, 1.0);
        [
            (self.ground_color[0] * (1.0 - t) + self.sky_color[0] * t) * self.intensity,
            (self.ground_color[1] * (1.0 - t) + self.sky_color[1] * t) * self.intensity,
            (self.ground_color[2] * (1.0 - t) + self.sky_color[2] * t) * self.intensity,
        ]
    }
}

/// Distance-based atmospheric fog model.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Fog {
    /// Disabled fog.
    None,
    /// Linear ramp between `near` and `far`.
    Linear {
        /// Fog linear RGB color.
        color: [f32; 3],
        /// Start distance.
        near: f32,
        /// Full-fog distance.
        far: f32,
    },
    /// Exponential Beer-Lambert fog.
    Exp {
        /// Fog linear RGB color.
        color: [f32; 3],
        /// Optical density.
        density: f32,
    },
    /// Exponential-squared fog for natural horizon falloff.
    Exp2 {
        /// Fog linear RGB color.
        color: [f32; 3],
        /// Optical density.
        density: f32,
    },
}

impl Fog {
    /// Blends `surface_rgb` toward the fog color at camera distance `distance`.
    #[must_use]
    pub fn apply(&self, surface_rgb: [f32; 3], distance: f32) -> [f32; 3] {
        self.apply_to(surface_rgb, distance, Blending::Normal)
    }

    /// The same for a surface that mixes with what is behind it in a way of its own. What is
    /// behind it has the fog already.
    pub(crate) fn apply_to(
        &self,
        surface_rgb: [f32; 3],
        distance: f32,
        blending: Blending,
    ) -> [f32; 3] {
        let d = distance.max(0.0);
        let (fog_color, factor) = match *self {
            Self::None => return surface_rgb,
            Self::Linear { color, near, far } => {
                let denom = (far - near).max(1e-5);
                let f = ((d - near) / denom).clamp(0.0, 1.0);
                (color, f)
            }
            Self::Exp { color, density } => {
                let f = (1.0 - (-density.max(0.0) * d).exp()).clamp(0.0, 1.0);
                (color, f)
            }
            Self::Exp2 { color, density } => {
                let dd = density.max(0.0) * d;
                let f = (1.0 - (-(dd * dd)).exp()).clamp(0.0, 1.0);
                (color, f)
            }
        };
        let fog_color = blending.lost(fog_color);
        [
            surface_rgb[0] + (fog_color[0] - surface_rgb[0]) * factor,
            surface_rgb[1] + (fog_color[1] - surface_rgb[1]) * factor,
            surface_rgb[2] + (fog_color[2] - surface_rgb[2]) * factor,
        ]
    }
}

/// 2nd-order (9-band) Spherical Harmonics diffuse environment irradiance.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct EnvironmentLighting {
    /// Nine RGB spherical harmonic coefficients (`L00, L1-1..L22`).
    pub sh_coefficients: [[f32; 3]; 9],
    /// Global environment intensity multiplier.
    pub intensity: f32,
}

impl EnvironmentLighting {
    /// Builds a clean neutral studio environment light.
    #[must_use]
    pub const fn studio(intensity: f32) -> Self {
        Self {
            sh_coefficients: [
                [0.24, 0.25, 0.27],
                [0.08, 0.09, 0.11],
                [0.03, 0.03, 0.03],
                [0.05, 0.04, 0.03],
                [0.01, 0.01, 0.01],
                [0.0, 0.0, 0.0],
                [0.02, 0.02, 0.02],
                [0.0, 0.0, 0.0],
                [0.01, 0.01, 0.01],
            ],
            intensity,
        }
    }

    /// Evaluates 9-band SH diffuse irradiance for a unit normal.
    #[must_use]
    pub fn evaluate_irradiance(&self, normal: Vec3) -> [f32; 3] {
        let x = normal.x;
        let y = normal.y;
        let z = normal.z;
        let basis = [
            0.282_095,
            0.488_603 * y,
            0.488_603 * z,
            0.488_603 * x,
            1.092_548 * x * y,
            1.092_548 * y * z,
            0.315_392 * (3.0 * z * z - 1.0),
            1.092_548 * x * z,
            0.546_274 * (x * x - y * y),
        ];
        let mut out = [0.0_f32; 3];
        for (coeff, b) in self.sh_coefficients.iter().zip(basis) {
            out[0] += coeff[0] * b;
            out[1] += coeff[1] * b;
            out[2] += coeff[2] * b;
        }
        [
            out[0].max(0.0) * self.intensity,
            out[1].max(0.0) * self.intensity,
            out[2].max(0.0) * self.intensity,
        ]
    }
}

/// Complete scene lighting configuration supporting directional, point, spot, hemisphere, SH IBL, and fog.
#[derive(Clone, Debug)]
pub struct LightingRig {
    /// Optional primary directional sun light.
    pub sun: Option<Sun>,
    /// More directional lights, without shadows (default none).
    pub directionals: Vec<DirectionalLight>,
    /// Punctual point lights.
    pub points: Vec<PointLight>,
    /// Focused spotlights.
    pub spots: Vec<SpotLight>,
    /// Rectangular area lights (default none).
    pub rects: Vec<RectAreaLight>,
    /// Spot lights that cast shadows, by index into [`Self::spots`] (default none, at most 4).
    pub spot_shadows: Vec<LightShadow>,
    /// Point lights that cast shadows, by index into [`Self::points`] (default none, at most 2).
    pub point_shadows: Vec<LightShadow>,
    /// Optional sky/ground hemisphere fill.
    pub hemisphere: Option<HemisphereLight>,
    /// Optional 9-band SH environment irradiance.
    pub environment: Option<EnvironmentLighting>,
    /// Atmospheric fog.
    pub fog: Fog,
}

impl Default for LightingRig {
    fn default() -> Self {
        Self {
            sun: Some(Sun::default()),
            directionals: Vec::new(),
            points: Vec::new(),
            spots: Vec::new(),
            rects: Vec::new(),
            spot_shadows: Vec::new(),
            point_shadows: Vec::new(),
            hemisphere: Some(HemisphereLight {
                sky_color: [0.32, 0.36, 0.42],
                ground_color: [0.10, 0.09, 0.08],
                intensity: 0.45,
            }),
            environment: Some(EnvironmentLighting::studio(0.5)),
            fog: Fog::None,
        }
    }
}

/// Extended PBR surface parameters for analytical Cook-Torrance + Clearcoat evaluation.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PbrSurface {
    /// Linear base color RGB.
    pub base_color: [f32; 3],
    /// Metallic factor in `[0, 1]`.
    pub metallic: f32,
    /// Perceptual roughness in `[0.04, 1]`.
    pub roughness: f32,
    /// Clearcoat layer strength in `[0, 1]`.
    pub clearcoat: f32,
    /// Clearcoat roughness in `[0.04, 1]`.
    pub clearcoat_roughness: f32,
    /// Emissive linear RGB radiance.
    pub emissive: [f32; 3],
}

/// Evaluates analytical Cook-Torrance GGX + Clearcoat + IBL + Fog for a world-space point.
///
/// Leaves out [`LightingRig::rects`] and shadows, which need the full renderer.
#[must_use]
pub fn shade_pbr_surface(
    rig: &LightingRig,
    surface: &PbrSurface,
    world_pos: Vec3,
    normal: Vec3,
    camera_pos: Vec3,
) -> [f32; 3] {
    let n = normal.try_normalize().unwrap_or(Vec3::Y);
    let to_cam = camera_pos - world_pos;
    let cam_dist = to_cam.length();
    let v = to_cam.try_normalize().unwrap_or(Vec3::Z);

    let metallic = surface.metallic.clamp(0.0, 1.0);
    let roughness = surface.roughness.clamp(0.04, 1.0);
    let alpha = roughness * roughness;
    let f0 = [
        0.04 * (1.0 - metallic) + surface.base_color[0] * metallic,
        0.04 * (1.0 - metallic) + surface.base_color[1] * metallic,
        0.04 * (1.0 - metallic) + surface.base_color[2] * metallic,
    ];

    let mut radiance = surface.emissive;

    // Ambient hemisphere + SH IBL
    if let Some(hemi) = &rig.hemisphere {
        let amb = hemi.evaluate(n);
        for c in 0..3 {
            radiance[c] += amb[c] * surface.base_color[c] * (1.0 - metallic * 0.5);
        }
    }
    if let Some(env) = &rig.environment {
        let irr = env.evaluate_irradiance(n);
        for c in 0..3 {
            radiance[c] += irr[c] * surface.base_color[c] * (1.0 - metallic * 0.5);
        }
    }

    let mut accumulate_light = |l_dir: Vec3, light_rgb: [f32; 3]| {
        let n_dot_l = n.dot(l_dir).max(0.0);
        if n_dot_l <= 0.0 {
            return;
        }
        let h = (l_dir + v).try_normalize().unwrap_or(n);
        let n_dot_h = n.dot(h).max(0.0);
        let v_dot_h = v.dot(h).max(0.0);
        let n_dot_v = n.dot(v).max(1e-4);

        // GGX normal distribution
        let a2 = alpha * alpha;
        let denom = n_dot_h * n_dot_h * (a2 - 1.0) + 1.0;
        let d_ggx = a2 / (std::f32::consts::PI * denom * denom).max(1e-5);

        // Schlick-GGX geometry
        let k = (roughness + 1.0) * (roughness + 1.0) * 0.125;
        let g_v = n_dot_v / (n_dot_v * (1.0 - k) + k);
        let g_l = n_dot_l / (n_dot_l * (1.0 - k) + k);
        let g = g_v * g_l;

        let fresnel_pow = (1.0 - v_dot_h).powi(5);
        let spec_denom = (4.0 * n_dot_v * n_dot_l).max(1e-4);

        // Optional clearcoat lobe
        let cc = surface.clearcoat.clamp(0.0, 1.0);
        let cc_spec = if cc > 0.0 {
            let ca = surface.clearcoat_roughness.clamp(0.04, 1.0).powi(2);
            let ca2 = ca * ca;
            let cd = n_dot_h * n_dot_h * (ca2 - 1.0) + 1.0;
            let d_cc = ca2 / (std::f32::consts::PI * cd * cd).max(1e-5);
            let f_cc = 0.04 + 0.96 * fresnel_pow;
            cc * d_cc * f_cc * 0.25
        } else {
            0.0
        };

        for c in 0..3 {
            let f = f0[c] + (1.0 - f0[c]) * fresnel_pow;
            let spec = (d_ggx * g * f) / spec_denom;
            let kd = (1.0 - f) * (1.0 - metallic);
            let diff = kd * surface.base_color[c] / std::f32::consts::PI;
            radiance[c] += (diff + spec + cc_spec) * light_rgb[c] * n_dot_l;
        }
    };

    if let Some(sun) = &rig.sun
        && let Some(l_dir) = sun.direction.try_normalize()
    {
        accumulate_light(l_dir, sun.color);
    }
    for light in &rig.directionals {
        if let Some(l_dir) = light.direction.try_normalize() {
            accumulate_light(l_dir, light.radiance());
        }
    }
    for pt in &rig.points {
        let to_light = pt.position - world_pos;
        let dist = to_light.length();
        if let Some(l_dir) = to_light.try_normalize() {
            let att = pt.attenuation(dist) * pt.intensity;
            accumulate_light(
                l_dir,
                [pt.color[0] * att, pt.color[1] * att, pt.color[2] * att],
            );
        }
    }
    for sp in &rig.spots {
        let to_light = sp.position - world_pos;
        if let Some(l_dir) = to_light.try_normalize() {
            let att = sp.attenuation_at(world_pos) * sp.intensity;
            accumulate_light(
                l_dir,
                [sp.color[0] * att, sp.color[1] * att, sp.color[2] * att],
            );
        }
    }

    rig.fog.apply(radiance, cam_dist)
}

/// Material alpha blending policy.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum AlphaMode {
    /// Fully opaque surface.
    Opaque,
    /// Binary cutout alpha test at `cutoff`.
    Mask(f32),
    /// Standard Porter-Duff alpha blending.
    Blend,
}

/// 2D affine UV transform matching glTF `KHR_texture_transform`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TextureTransform {
    /// UV translation offset.
    pub offset: [f32; 2],
    /// UV scale factor.
    pub scale: [f32; 2],
    /// Counter-clockwise rotation in radians.
    pub rotation: f32,
}

impl Default for TextureTransform {
    fn default() -> Self {
        Self {
            offset: [0.0, 0.0],
            scale: [1.0, 1.0],
            rotation: 0.0,
        }
    }
}

impl TextureTransform {
    /// Transforms a UV coordinate pair.
    #[must_use]
    pub fn apply(&self, uv: [f32; 2]) -> [f32; 2] {
        let (s, c) = self.rotation.sin_cos();
        let sx = uv[0] * self.scale[0];
        let sy = uv[1] * self.scale[1];
        [
            sx * c - sy * s + self.offset[0],
            sx * s + sy * c + self.offset[1],
        ]
    }
}

/// Filmic tone-mapping operator selection for v0.4 post-processing pipelines.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ToneMapMode {
    /// ACES Filmic (Narkowicz 2015).
    Aces,
    /// AgX filmic curve.
    AgX,
    /// Reinhard global operator.
    Reinhard,
    /// Linear clamped passthrough.
    Linear,
    /// Film print curve with a strong contrast (Hejl and Burgess-Dawson 2010).
    Cineon,
    /// Khronos PBR Neutral: keeps base colors as authored and compresses highlights only.
    Neutral,
}

/// Extended v0.4 post-processing configuration (ACES/AgX, Chromatic Aberration, FXAA-lite).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PostProcessV4 {
    /// Tone-mapping operator.
    pub tone_map: ToneMapMode,
    /// Exposure multiplier.
    pub exposure: f32,
    /// Chromatic aberration radial strength in `[0, 1]`.
    pub chromatic_aberration: f32,
    /// Enables lightweight luma-based FXAA edge smoothing.
    pub fxaa_lite: bool,
}

impl Default for PostProcessV4 {
    fn default() -> Self {
        Self {
            tone_map: ToneMapMode::Aces,
            exposure: 1.0,
            chromatic_aberration: 0.0,
            fxaa_lite: true,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn multi_light_and_fog_produce_finite_monotonic_lighting() {
        let mut rig = LightingRig::default();
        rig.points.push(PointLight {
            position: Vec3::new(0.0, 2.0, 2.0),
            color: [1.0, 0.85, 0.6],
            intensity: 6.0,
            range: 12.0,
        });
        rig.spots.push(SpotLight {
            position: Vec3::new(0.0, 4.0, 0.0),
            direction: -Vec3::Y,
            color: [0.8, 0.9, 1.0],
            intensity: 4.0,
            range: 15.0,
            inner_angle: 0.25,
            outer_angle: 0.65,
        });
        rig.fog = Fog::Exp2 {
            color: [0.05, 0.06, 0.07],
            density: 0.08,
        };

        let surf = PbrSurface {
            base_color: [0.8, 0.4, 0.2],
            metallic: 0.2,
            roughness: 0.35,
            clearcoat: 0.5,
            clearcoat_roughness: 0.12,
            emissive: [0.0, 0.0, 0.0],
        };
        // The sun shines on the side that its direction points to.
        rig.sun = None;
        let sunny = LightingRig {
            sun: Some(crate::Sun {
                direction: Vec3::Y,
                color: [3.0; 3],
            }),
            ..rig.clone()
        };
        let lit = |rig: &LightingRig, n: Vec3| {
            shade_pbr_surface(rig, &surf, Vec3::ZERO, n, Vec3::new(3.0, 0.0, 0.0))[0]
        };
        assert!(lit(&sunny, Vec3::Y) > lit(&rig, Vec3::Y) + 0.1);
        assert_eq!(lit(&sunny, -Vec3::Y), lit(&rig, -Vec3::Y));

        let near = shade_pbr_surface(&rig, &surf, Vec3::ZERO, Vec3::Y, Vec3::new(0.0, 2.0, 3.0));
        let far = shade_pbr_surface(&rig, &surf, Vec3::ZERO, Vec3::Y, Vec3::new(0.0, 2.0, 40.0));
        assert!(near.iter().all(|c| c.is_finite() && *c >= 0.0));
        assert!(far.iter().all(|c| c.is_finite() && *c >= 0.0));
        assert!(near[0] > far[0]);
    }
}
