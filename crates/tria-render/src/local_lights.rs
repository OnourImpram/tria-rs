//! Rectangular area lights and shadow settings for point and spot lights.
use std::f32::consts::PI;

use tria_math::{Mat4, Quat, Vec3};

use crate::error::{FieldIssue, Span, check};
use crate::{
    LightingRig, Material, PointLight, ShadingModel, SpotLight, clustered::evaluate_eon_diffuse,
    surface::toon_band,
};

/// Spot lights that can cast shadows in one frame.
pub(crate) const MAX_SPOT_SHADOWS: usize = 4;
/// Point lights that can cast shadows in one frame. Each needs six maps.
pub(crate) const MAX_POINT_SHADOWS: usize = 2;
/// Half angle in radians that a spot shadow map can cover.
const WIDEST_CONE: f32 = 1.5;

// Fitted constants of `highlight`, repeated in `local_lights_v5.wgsl`.
const LEAN: [f32; 2] = [0.13, 0.61];
const WIDTH: f32 = 0.41;
const NARROW: f32 = 0.3;
const GAIN: [f32; 2] = [0.19, 0.155];
const SOFTEN: f32 = 0.57;

/// Rectangle that emits light evenly from its front, like a window or a soft box.
///
/// The rectangle spans local X and Y and shines along local -Z, as in three.js. Its back
/// is dark, it has no falloff range and it casts no shadow. The rectangle itself is not
/// drawn, so add an emissive plane to see it.
///
/// Diffuse light is exact: it uses the form factor of the rectangle, clipped at the
/// horizon of the surface. Highlights are an approximation without lookup tables. The GGX
/// lobe is replaced by a stretched cosine lobe around the reflected view direction, for
/// which the integral over the rectangle is also exact. Smooth surfaces mirror the
/// rectangle with its true shape. Against numeric integration of the BRDF the mean error of
/// the highlight is about 3 % at roughness 0.3, 10 % at 0.5 and 35 % at 0.8, where the
/// highlight of a non-metal is faint next to its diffuse light.
/// Every surface pixel evaluates every rectangle.
///
/// ```
/// use tria_render::{LightingRig, RectAreaLight};
/// use tria_math::{Quat, Vec3};
/// let mut rig = LightingRig::default();
/// rig.rects.push(RectAreaLight {
///     position: Vec3::new(0.0, 3.0, 0.0),
///     // Turns local -Z down to the floor.
///     orientation: Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap(),
///     width: 2.0,
///     intensity: 5.0,
///     ..Default::default()
/// });
/// ```
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RectAreaLight {
    /// World-space center.
    pub position: Vec3,
    /// Rotation of the rectangle. The default shines along world -Z.
    pub orientation: Quat,
    /// Size along local X (`> 0.0`, default `1.0`).
    pub width: f32,
    /// Size along local Y (`> 0.0`, default `1.0`).
    pub height: f32,
    /// Linear RGB color (`>= 0.0`, default white).
    pub color: [f32; 3],
    /// Emitted radiance (`>= 0.0`, default `1.0`), the `intensity` in nits of three.js.
    /// A larger rectangle therefore gives more light. The emitted power is
    /// `intensity * width * height * PI`.
    pub intensity: f32,
}

impl Default for RectAreaLight {
    fn default() -> Self {
        Self {
            position: Vec3::ZERO,
            orientation: Quat::IDENTITY,
            width: 1.0,
            height: 1.0,
            color: [1.0; 3],
            intensity: 1.0,
        }
    }
}

impl RectAreaLight {
    /// World vectors from the center to the middle of the right and of the top edge.
    #[must_use]
    pub fn half_axes(&self) -> [Vec3; 2] {
        let turn = |v: Vec3| self.orientation.rotate_vec3(v).unwrap_or(v);
        [
            turn(Vec3::X) * (self.width * 0.5),
            turn(Vec3::Y) * (self.height * 0.5),
        ]
    }

    /// Diffuse irradiance factor at a surface point from 0 to 1: the share of a cosine
    /// weighted hemisphere that the lit side of the rectangle covers. Multiplied by
    /// `color * intensity` and the albedo it is the reflected radiance.
    #[must_use]
    pub fn form_factor(&self, point: Vec3, normal: Vec3) -> f32 {
        let Some(normal) = normal.try_normalize() else {
            return 0.0;
        };
        self.corners_from(point)
            .map_or(0.0, |corners| diffuse_form_factor(&corners, normal))
    }

    /// Corners relative to `point`, counter-clockwise as seen from there, or `None` behind
    /// the rectangle.
    fn corners_from(&self, point: Vec3) -> Option<[Vec3; 4]> {
        let [x, y] = self.half_axes();
        let center = self.position - point;
        // The front looks along -Z, which is `y cross x`.
        (y.cross(x).dot(center) < 0.0).then(|| {
            [
                center - x - y,
                center + x - y,
                center + x + y,
                center - x + y,
            ]
        })
    }
}

/// Turns on the shadow of one point or spot light.
///
/// Push it to [`LightingRig::spot_shadows`] or [`LightingRig::point_shadows`]. The shadow
/// map has the resolution of [`crate::CsmSettings::resolution`], or 1024 texels without
/// cascades, and takes 4 bytes a texel. A point light needs six maps. Opaque and alpha
/// masked triangles cast shadows, blended materials do not.
///
/// ```
/// use tria_render::{LightShadow, LightingRig, SpotLight};
/// use tria_math::Vec3;
/// let mut rig = LightingRig::default();
/// rig.spots.push(SpotLight {
///     position: Vec3::new(0.0, 5.0, 0.0),
///     direction: -Vec3::Y,
///     color: [1.0; 3],
///     intensity: 40.0,
///     range: 12.0,
///     inner_angle: 0.4,
///     outer_angle: 0.6,
/// });
/// rig.spot_shadows.push(LightShadow { light: 0, ..Default::default() });
/// ```
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LightShadow {
    /// Index into [`LightingRig::spots`] or [`LightingRig::points`].
    pub light: usize,
    /// Distance from the light below which nothing casts a shadow (`> 0.0`, default
    /// `0.1`), so a lamp model around the light does not block it. At most half the range
    /// of the light is used.
    pub near: f32,
    /// Extra distance in world units by which a surface is moved towards the light before
    /// the shadow test (`>= 0.0`, default `0.0`). Raise it when a surface shades itself in
    /// stripes. An offset that fits the size of a shadow texel is always applied.
    pub bias: f32,
}

impl Default for LightShadow {
    fn default() -> Self {
        Self {
            light: 0,
            near: 0.1,
            bias: 0.0,
        }
    }
}

/// Light that a [`LightShadowView`] belongs to.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShadowedLight {
    /// Index into [`LightingRig::spots`].
    Spot(usize),
    /// Index into [`LightingRig::points`]. Its six views follow each other in the order
    /// `+X, -X, +Y, -Y, +Z, -Z`.
    Point(usize),
}

/// Camera of one shadow map of a point or spot light. Both renderers use the same views.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LightShadowView {
    /// Light that sees this view.
    pub light: ShadowedLight,
    /// World to clip matrix with depth from 0 to 1.
    pub view_projection: Mat4,
    /// Width of one shadow texel at distance 1 from the light.
    pub texel: f32,
    /// Offset towards the light in world units: [`LightShadow::bias`] and a small share of
    /// the range for rounding.
    pub bias: f32,
}

fn shadow_view(
    light: ShadowedLight,
    settings: &LightShadow,
    [position, forward, up]: [Vec3; 3],
    range: f32,
    half_angle: f32,
    resolution: u32,
) -> Option<LightShadowView> {
    if range <= 0.0 || half_angle <= 0.0 {
        return None;
    }
    let texels = resolution.max(16) as f32;
    // Four texels more on each side, so the filter at the border reads real depths.
    let edge = half_angle.min(WIDEST_CONE).tan() * (1.0 + 8.0 / texels);
    let near = settings.near.min(range * 0.5);
    let projection = Mat4::perspective_rh_zo(2.0 * edge.atan(), 1.0, near, range)?;
    let view = Mat4::look_at_rh(position, position + forward, up)?;
    let view_projection = projection.mul_mat4(view);
    view_projection.is_finite().then_some(LightShadowView {
        light,
        view_projection,
        texel: 2.0 * edge / texels,
        bias: settings.bias + range * 1e-4,
    })
}

fn spot_view(
    index: usize,
    spot: &SpotLight,
    settings: &LightShadow,
    resolution: u32,
) -> Option<LightShadowView> {
    let forward = spot.direction.try_normalize().unwrap_or(-Vec3::Y);
    let up = if forward.y.abs() > 0.98 {
        Vec3::Z
    } else {
        Vec3::Y
    };
    shadow_view(
        ShadowedLight::Spot(index),
        settings,
        [spot.position, forward, up],
        spot.range,
        spot.outer_angle,
        resolution,
    )
}

fn point_views(
    index: usize,
    point: &PointLight,
    settings: &LightShadow,
    resolution: u32,
) -> Option<[LightShadowView; 6]> {
    let mut views = [None; 6];
    for (slot, forward) in
        views
            .iter_mut()
            .zip([Vec3::X, -Vec3::X, Vec3::Y, -Vec3::Y, Vec3::Z, -Vec3::Z])
    {
        let up = if forward.y == 0.0 { Vec3::Y } else { Vec3::Z };
        *slot = Some(shadow_view(
            ShadowedLight::Point(index),
            settings,
            [point.position, forward, up],
            point.range,
            PI / 4.0,
            resolution,
        )?);
    }
    let [a, b, c, d, e, f] = views;
    Some([a?, b?, c?, d?, e?, f?])
}

impl LightingRig {
    /// Shadow cameras of this rig for maps of `resolution` texels a side.
    ///
    /// Spot lights come first, then point lights, each in the order of their list. A light
    /// that is listed twice uses the first entry, and a light without a range has no view.
    #[must_use]
    pub fn shadow_views(&self, resolution: u32) -> Vec<LightShadowView> {
        let mut views: Vec<LightShadowView> = Vec::new();
        for settings in self.spot_shadows.iter().take(MAX_SPOT_SHADOWS) {
            let light = ShadowedLight::Spot(settings.light);
            if let Some(spot) = self.spots.get(settings.light)
                && views.iter().all(|v| v.light != light)
            {
                views.extend(spot_view(settings.light, spot, settings, resolution));
            }
        }
        for settings in self.point_shadows.iter().take(MAX_POINT_SHADOWS) {
            let light = ShadowedLight::Point(settings.light);
            if let Some(point) = self.points.get(settings.light)
                && views.iter().all(|v| v.light != light)
            {
                views.extend(
                    point_views(settings.light, point, settings, resolution)
                        .into_iter()
                        .flatten(),
                );
            }
        }
        views
    }

    /// Checks directional and area lights and shadow settings.
    pub(crate) fn validate_local(&self) -> Result<(), FieldIssue> {
        for light in &self.directionals {
            let [r, g, b] = light.color;
            check(&[
                ("lights.directionals.color", r, Span::NonNegative),
                ("lights.directionals.color", g, Span::NonNegative),
                ("lights.directionals.color", b, Span::NonNegative),
                (
                    "lights.directionals.intensity",
                    light.intensity,
                    Span::NonNegative,
                ),
            ])?;
            if light.direction.try_normalize().is_none() {
                return Err(FieldIssue {
                    field: "lights.directionals.direction length",
                    value: light.direction.length(),
                    expected: "a finite vector that is not zero, pointing from surfaces to the \
                               light",
                });
            }
        }
        for rect in &self.rects {
            let [px, py, pz] = rect.position.to_array();
            let [r, g, b] = rect.color;
            check(&[
                ("lights.rects.position", px, Span::Finite),
                ("lights.rects.position", py, Span::Finite),
                ("lights.rects.position", pz, Span::Finite),
                ("lights.rects.width", rect.width, Span::Positive),
                ("lights.rects.height", rect.height, Span::Positive),
                ("lights.rects.color", r, Span::NonNegative),
                ("lights.rects.color", g, Span::NonNegative),
                ("lights.rects.color", b, Span::NonNegative),
                ("lights.rects.intensity", rect.intensity, Span::NonNegative),
            ])?;
            let q = rect.orientation;
            if q.try_normalize().is_none() {
                return Err(FieldIssue {
                    field: "lights.rects.orientation length",
                    value: q.dot(q).sqrt(),
                    expected: "a finite quaternion that is not zero",
                });
            }
        }
        for (shadows, lights, limit, fields) in [
            (
                &self.spot_shadows,
                self.spots.len(),
                MAX_SPOT_SHADOWS,
                [
                    "lights.spot_shadows.len()",
                    "lights.spot_shadows.light",
                    "lights.spot_shadows.near",
                    "lights.spot_shadows.bias",
                ],
            ),
            (
                &self.point_shadows,
                self.points.len(),
                MAX_POINT_SHADOWS,
                [
                    "lights.point_shadows.len()",
                    "lights.point_shadows.light",
                    "lights.point_shadows.near",
                    "lights.point_shadows.bias",
                ],
            ),
        ] {
            let [len, light, near, bias] = fields;
            if shadows.len() > limit {
                return Err(FieldIssue {
                    field: len,
                    value: shadows.len() as f32,
                    expected: if limit == MAX_SPOT_SHADOWS {
                        "at most 4 spot lights with a shadow"
                    } else {
                        "at most 2 point lights with a shadow"
                    },
                });
            }
            for shadow in shadows {
                if shadow.light >= lights {
                    return Err(FieldIssue {
                        field: light,
                        value: shadow.light as f32,
                        expected: "the index of a light in the same rig",
                    });
                }
                check(&[
                    (near, shadow.near, Span::Positive),
                    (bias, shadow.bias, Span::NonNegative),
                ])?;
            }
        }
        Ok(())
    }
}

/// Area light prepared for shading.
#[derive(Clone, Copy, Debug)]
pub(crate) struct RectEmitter {
    light: RectAreaLight,
    radiance: [f32; 3],
}

impl RectEmitter {
    pub(crate) fn new(light: &RectAreaLight) -> Self {
        Self {
            light: *light,
            radiance: light.color.map(|c| c * light.intensity),
        }
    }
}

/// Shading inputs of one surface point, after textures. Factors are clamped to their range.
#[derive(Clone, Copy, Debug)]
pub(crate) struct RectSurface<'a> {
    pub material: &'a Material,
    pub position: Vec3,
    pub normal: Vec3,
    /// Unit direction to the eye.
    pub view: Vec3,
    pub albedo: [f32; 3],
    pub metallic: f32,
    pub roughness: f32,
    pub f0: [f32; 3],
    /// Reflectance at a grazing angle.
    pub f90: f32,
}

/// Radiance reflected to the eye from one area light, `eval_rect_light` in WGSL.
pub(crate) fn rect_light(emitter: &RectEmitter, s: &RectSurface<'_>) -> [f32; 3] {
    let Some(corners) = emitter.light.corners_from(s.position) else {
        return [0.0; 3];
    };
    let share = diffuse_form_factor(&corners, s.normal);
    if share <= 0.0 {
        return [0.0; 3];
    }
    let m = s.material;
    if let ShadingModel::Toon { steps } = m.effective_shading_model() {
        // A point light bands the cosine and not its falloff. Here the greatest share that
        // any normal receives at this point is the falloff, and what is left the cosine.
        let greatest = facing_form_factor(&corners);
        let received = greatest * toon_band((share / greatest).min(1.0), steps);
        return std::array::from_fn(|c| s.albedo[c] * received * emitter.radiance[c]);
    }
    let transmission = m.transmission.clamp(0.0, 1.0);
    let toward = unit(corners[0] + corners[2]);
    let half = unit(toward + s.view);
    let vh = s.view.dot(half).clamp(0.0, 1.0);
    let nh = s.normal.dot(half).clamp(0.0, 1.0);
    let nv = s.normal.dot(s.view).max(0.0001);
    let grazing = (1.0 - nv).powi(5);
    let (highlight, soften) = highlight(&corners, s.normal, s.view, s.roughness);

    let tint = |cosine: f32| -> [f32; 3] {
        let opd = 2.0 * m.iridescence_ior.max(1.0) * m.iridescence_thickness * cosine;
        [0.0098, 0.0114, 0.0135].map(|k| 0.5 + 0.5 * (opd * k).cos())
    };
    let film = m.iridescence.clamp(0.0, 1.0);
    let fresnel = |c: usize, power: f32, tint: [f32; 3]| {
        let f = s.f0[c] + (s.f90 - s.f0[c]) * power;
        f * (1.0 - film) + tint[c] * film
    };
    let (body_tint, gloss_tint) = if film > 0.0 {
        (tint(vh), tint(nv))
    } else {
        ([0.0; 3], [0.0; 3])
    };

    let eon = matches!(m.effective_shading_model(), ShadingModel::Physical)
        .then(|| evaluate_eon_diffuse(s.albedo, s.roughness, s.normal, toward, s.view));
    let sheen = if m.sheen_color.iter().any(|c| *c > 0.0) {
        let inverse = 1.0 / m.sheen_roughness.clamp(0.04, 1.0);
        let sine = (1.0 - nh * nh).max(1e-4);
        (2.0 + inverse) * sine.powf(inverse * 0.5) * 0.125 * share
    } else {
        0.0
    };
    let coat = m.clearcoat.clamp(0.0, 1.0);
    let coat_fresnel = 0.04 + 0.96 * grazing;
    let coat_light = if coat > 0.0 {
        let roughness = m.clearcoat_roughness.clamp(0.045, 1.0);
        let (share, _) = self::highlight(&corners, s.normal, s.view, roughness);
        coat * coat_fresnel * nv * nv * share
    } else {
        0.0
    };
    let under_coat = 1.0 - coat * coat_fresnel;
    let body = (1.0 - s.metallic) * (1.0 - transmission) * share;
    std::array::from_fn(|c| {
        let diffuse = match eon {
            Some(eon) => eon[c] * PI * body,
            None => (1.0 - fresnel(c, (1.0 - vh).powi(5), body_tint)) * s.albedo[c] * body,
        };
        let gloss = fresnel(c, grazing * soften, gloss_tint) * highlight;
        let sheen = m.sheen_color[c] * sheen;
        ((diffuse + gloss + sheen) * under_coat + coat_light) * emitter.radiance[c]
    })
}

/// Share of the GGX lobe that hits the rectangle, and how much roughness weakens the
/// Fresnel gain at grazing angles.
///
/// Near its peak GGX equals a cosine lobe stretched by `2 * alpha` along the plane of view
/// and by `2 * alpha * dot(n, v)` across it. The other constants fit the result to
/// a numeric integral of the BRDF over 60 random rectangles, for reflectance 0.04 and 1.
fn highlight(corners: &[Vec3; 4], normal: Vec3, view: Vec3, roughness: f32) -> (f32, f32) {
    let alpha = roughness * roughness;
    let nv = normal.dot(view).max(0.0001);
    let mirror = normal * (2.0 * normal.dot(view)) - view;
    // A rough lobe leans from the mirror direction towards the normal.
    let lean = ((LEAN[0] + LEAN[1] * alpha) * alpha).clamp(0.0, 1.0);
    let axis = unit(mirror * (1.0 - lean) + normal * lean);
    let in_plane = normal - axis * normal.dot(axis);
    let in_plane = if in_plane.length_squared() > 1e-6 {
        unit(in_plane)
    } else {
        across(axis)
    };
    let sideways = axis.cross(in_plane);
    let wide = 2.0 * alpha / (1.0 + WIDTH * alpha);
    let narrow = wide * (nv + (1.0 - nv) * (NARROW * alpha).clamp(0.0, 1.0));
    let to_lobe = |p: Vec3| {
        Vec3::new(
            p.dot(in_plane) / wide,
            p.dot(sideways) / narrow,
            p.dot(axis),
        )
    };

    // The surface hides what lies below its own horizon. Clip there first, then clip at the
    // horizon of the lobe.
    let mut sum = HorizonSum::default();
    let (mut leave, mut enter, mut crossed) = (Vec3::ZERO, Vec3::ZERO, false);
    for i in 0..4 {
        let (a, b) = (corners[i], corners[(i + 1) % 4]);
        let (ha, hb) = (a.dot(normal), b.dot(normal));
        if ha <= 0.0 && hb <= 0.0 {
            continue;
        }
        if ha > 0.0 && hb > 0.0 {
            sum.edge(to_lobe(a), to_lobe(b));
            continue;
        }
        let cut = a.lerp(b, ha / (ha - hb));
        if ha > 0.0 {
            sum.edge(to_lobe(a), to_lobe(cut));
            leave = cut;
        } else {
            sum.edge(to_lobe(cut), to_lobe(b));
            enter = cut;
        }
        crossed = true;
    }
    if crossed {
        sum.edge(to_lobe(leave), to_lobe(enter));
    }

    let k = (roughness + 1.0) * (roughness + 1.0) / 8.0;
    let shadowing = nv / (nv * (1.0 - k) + k);
    let gain = shadowing * shadowing / (1.0 + (GAIN[0] + GAIN[1] * alpha) * alpha);
    (sum.share() * gain, 1.0 / (1.0 + SOFTEN * alpha))
}

/// Integral over a spherical polygon of the cosine to +Z above the plane Z = 0.
///
/// Lambert's formula sums `angle * axis.z` over the edges. Edges are clipped one by one.
/// A convex outline leaves and enters the horizon once, and the edge between both points
/// closes it.
#[derive(Default)]
struct HorizonSum {
    total: f32,
    leave: Vec3,
    enter: Vec3,
    crossed: bool,
}

impl HorizonSum {
    fn edge(&mut self, a: Vec3, b: Vec3) {
        if a.z <= 0.0 && b.z <= 0.0 {
            return;
        }
        if a.z > 0.0 && b.z > 0.0 {
            self.total += edge_integral(a, b);
            return;
        }
        let cut = a.lerp(b, a.z / (a.z - b.z));
        if a.z > 0.0 {
            self.total += edge_integral(a, cut);
            self.leave = cut;
        } else {
            self.total += edge_integral(cut, b);
            self.enter = cut;
        }
        self.crossed = true;
    }

    /// Share of the full hemisphere, from 0 to 1.
    fn share(mut self) -> f32 {
        if self.crossed {
            self.total += edge_integral(self.leave, self.enter);
        }
        (self.total / (2.0 * PI)).clamp(0.0, 1.0)
    }
}

/// `angle(a, b) * unit(a cross b)`.
fn edge_vector(a: Vec3, b: Vec3) -> Vec3 {
    let (a, b) = (unit(a), unit(b));
    let axis = a.cross(b);
    let sine = axis.length();
    let ratio = if sine > 1e-6 {
        sine.atan2(a.dot(b)) / sine
    } else {
        1.0
    };
    axis * ratio
}

fn edge_integral(a: Vec3, b: Vec3) -> f32 {
    edge_vector(a, b).z
}

fn unit(v: Vec3) -> Vec3 {
    v * (1.0 / v.length_squared().max(1e-20).sqrt())
}

/// Any unit vector across the unit vector `axis`.
fn across(axis: Vec3) -> Vec3 {
    let helper = if axis.x.abs() > 0.9 { Vec3::Y } else { Vec3::X };
    unit(helper - axis * axis.dot(helper))
}

fn diffuse_form_factor(corners: &[Vec3; 4], normal: Vec3) -> f32 {
    let x = across(normal);
    let y = normal.cross(x);
    let local = corners.map(|p| Vec3::new(p.dot(x), p.dot(y), p.dot(normal)));
    let mut sum = HorizonSum::default();
    for i in 0..4 {
        sum.edge(local[i], local[(i + 1) % 4]);
    }
    sum.share()
}

/// Form factor for the normal that receives the most light from the whole rectangle.
fn facing_form_factor(corners: &[Vec3; 4]) -> f32 {
    let sum = (0..4).fold(Vec3::ZERO, |sum, i| {
        sum + edge_vector(corners[i], corners[(i + 1) % 4])
    });
    (sum.length() / (2.0 * PI)).max(1e-20)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::DirectionalLight;

    fn down(position: Vec3, width: f32, height: f32) -> RectAreaLight {
        RectAreaLight {
            position,
            orientation: Quat::from_axis_angle(Vec3::X, -PI / 2.0).unwrap(),
            width,
            height,
            ..Default::default()
        }
    }

    /// Small repeatable generator from 0 to 1.
    fn dice(seed: u32) -> impl FnMut() -> f32 {
        let mut state = seed;
        move || {
            state ^= state << 13;
            state ^= state >> 17;
            state ^= state << 5;
            state as f32 / u32::MAX as f32
        }
    }

    fn random_rect(unit: &mut impl FnMut() -> f32) -> RectAreaLight {
        let mut pick = |low: f32, high: f32| low + (high - low) * unit();
        let axis = Vec3::new(pick(-1.0, 1.0), pick(-1.0, 1.0), pick(-1.0, 1.0));
        RectAreaLight {
            position: Vec3::new(pick(-2.0, 2.0), pick(-0.5, 2.5), pick(-2.0, 2.0)),
            orientation: Quat::from_axis_angle(axis, pick(0.0, 6.0)).unwrap(),
            width: pick(0.4, 3.0),
            height: pick(0.4, 3.0),
            ..Default::default()
        }
    }

    /// Midpoint rule over the rectangle of `f(direction) * dω`, seen from the origin.
    fn integrate(light: &RectAreaLight, n: usize, mut f: impl FnMut(Vec3) -> f64) -> f64 {
        let [x, y] = light.half_axes();
        let front = -unit(x.cross(y));
        let area = f64::from(light.width * light.height) / (n * n) as f64;
        let mut sum = 0.0;
        for i in 0..n {
            for j in 0..n {
                let at = |k: usize| (k as f32 + 0.5) / n as f32 * 2.0 - 1.0;
                let p = light.position + x * at(i) + y * at(j);
                let direction = unit(p);
                let cosine = f64::from(-direction.dot(front));
                if cosine > 0.0 {
                    sum += f(direction) * cosine * area / f64::from(p.length_squared());
                }
            }
        }
        sum
    }

    #[test]
    fn a_square_overhead_has_the_textbook_form_factor() {
        // Differential area to a parallel rectangle above one corner, for a = b = 1:
        // F = 2 / (2 pi) * 2 * (1 / sqrt 2) * atan(1 / sqrt 2) / 2, four of them make a
        // square of side 2 at height 1.
        let corner = (0.5_f32.sqrt() * 0.5_f32.sqrt().atan()) / PI;
        let light = down(Vec3::Y, 2.0, 2.0);
        let factor = light.form_factor(Vec3::ZERO, Vec3::Y);
        assert!((factor - 4.0 * corner).abs() < 1e-5, "{factor}");
        // The sides swap, the back is dark, and so is a surface that faces away.
        assert_eq!(light.form_factor(Vec3::Y * 2.0, -Vec3::Y), 0.0);
        assert_eq!(light.form_factor(Vec3::ZERO, -Vec3::Y), 0.0);
        // A huge rectangle fills the hemisphere.
        let sky = down(Vec3::Y, 1e4, 1e4).form_factor(Vec3::ZERO, Vec3::Y);
        assert!((sky - 1.0).abs() < 1e-3, "{sky}");
        // Half of it lies below the horizon of a wall.
        let wall = down(Vec3::Y, 1e4, 1e4).form_factor(Vec3::ZERO, Vec3::X);
        assert!((wall - 0.5).abs() < 1e-3, "{wall}");
    }

    #[test]
    fn the_form_factor_equals_numeric_integration() {
        let mut unit = dice(0x1234_5678);
        let (mut lit, mut cut) = (0, 0);
        for case in 0..200 {
            let light = random_rect(&mut unit);
            let reference =
                integrate(&light, 200, |d| f64::from(d.y.max(0.0))) / std::f64::consts::PI;
            let factor = f64::from(light.form_factor(Vec3::ZERO, Vec3::Y));
            let [x, y] = light.half_axes();
            let reach = x.y.abs() + y.y.abs();
            lit += usize::from(reference > 1e-3);
            cut += usize::from(reference > 1e-3 && light.position.y < reach);
            // Rectangles that nearly touch the point defeat the midpoint rule.
            if light.position.length() > 0.8 {
                assert!(
                    (factor - reference).abs() < 2e-3 + reference * 0.01,
                    "case {case}: {factor} instead of {reference}, {light:?}"
                );
            }
        }
        assert!(lit > 40 && cut > 15, "{lit} lit, {cut} across the horizon");
    }

    /// Specular part of `eval_light` in `raster.rs` times the cosine.
    fn specular(roughness: f32, f0: f32, view: Vec3, light: Vec3) -> f64 {
        let (nl, nv) = (light.y.max(0.0), view.y.max(0.0001));
        if nl <= 0.0 {
            return 0.0;
        }
        let half = unit(view + light);
        let a2 = f64::from(roughness).powi(4);
        let nh = f64::from(half.y);
        let k = (roughness + 1.0).powi(2) / 8.0;
        let g = |x: f32| x / (x * (1.0 - k) + k);
        let d = a2 / (std::f64::consts::PI * (nh * nh * (a2 - 1.0) + 1.0).powi(2));
        let f = f0 + (1.0 - f0) * (1.0 - view.dot(half).clamp(0.0, 1.0)).powi(5);
        d * f64::from(g(nl) * g(nv) * f / (4.0 * nl * nv).max(0.0001) * nl)
    }

    #[test]
    fn highlights_stay_close_to_the_integrated_brdf() {
        // Mean error relative to the mean reference, for dielectrics and mirrors.
        for (roughness, limits) in [
            (0.3, [0.05, 0.05]),
            (0.5, [0.12, 0.16]),
            (0.8, [0.40, 0.50]),
        ] {
            for (f0, limit) in [0.04, 1.0].into_iter().zip(limits) {
                let mut unit = dice(0x0BAD_CAFE);
                let (mut error, mut total, mut sum) = (0.0, 0.0, 0.0);
                for _ in 0..150 {
                    let light = random_rect(&mut unit);
                    let slope = unit() * 1.2;
                    let view = Vec3::new(slope.sin(), slope.cos(), 0.0);
                    let reference = integrate(&light, 100, |d| specular(roughness, f0, view, d));
                    if light.position.length() < 0.8 {
                        continue;
                    }
                    let value = light.corners_from(Vec3::ZERO).map_or(0.0, |corners| {
                        let (share, soften) = highlight(&corners, Vec3::Y, view, roughness);
                        share * (f0 + (1.0 - f0) * (1.0 - view.y).powi(5) * soften)
                    });
                    error += (f64::from(value) - reference).abs();
                    sum += f64::from(value);
                    total += reference;
                }
                let (error, balance) = (error / total, sum / total);
                eprintln!("roughness {roughness} f0 {f0}: error {error:.3} total {balance:.3}");
                assert!(error < limit, "roughness {roughness}, f0 {f0}: {error}");
                assert!(
                    (0.75..1.35).contains(&balance),
                    "{roughness} {f0}: {balance}"
                );
            }
        }
    }

    #[test]
    fn a_far_rectangle_equals_a_directional_light() {
        // 0.2 by 0.2 at distance 10 fills 4e-4 sr, so it acts like one direction.
        let direction = unit(Vec3::new(0.5, 1.0, 0.2));
        let turn = Quat::from_axis_angle(-Vec3::Z.cross(-direction), {
            (-Vec3::Z).dot(-direction).acos()
        });
        let light = RectAreaLight {
            position: direction * 10.0,
            orientation: turn.unwrap(),
            width: 0.2,
            height: 0.2,
            color: [2.0, 1.0, 0.5],
            intensity: 100.0,
        };
        let material = Material {
            roughness: 0.4,
            ..Default::default()
        };
        let view = unit(Vec3::new(-0.3, 1.0, 0.1));
        let surface = RectSurface {
            material: &material,
            position: Vec3::ZERO,
            normal: Vec3::Y,
            view,
            albedo: [0.5; 3],
            metallic: 0.0,
            roughness: 0.4,
            f0: [0.04; 3],
            f90: 1.0,
        };
        let [r, g, b] = rect_light(&RectEmitter::new(&light), &surface);
        let half = unit(direction + view);
        let f = 0.04 + 0.96 * (1.0 - view.dot(half)).powi(5);
        let brdf = (1.0 - f) * 0.5 / PI * direction.y + specular(0.4, 0.04, view, direction) as f32;
        let expected = brdf * 4e-4 * 200.0;
        assert!((r / expected - 1.0).abs() < 0.12, "{r} and {expected}");
        assert!((r - 2.0 * g).abs() < 1e-6 && (g - 2.0 * b).abs() < 1e-6);
    }

    #[test]
    fn toon_surfaces_band_the_cosine_and_not_the_falloff() {
        let material = Material {
            shading_model: ShadingModel::Toon { steps: 2 },
            // Layers that a toon surface does not have.
            transmission: 0.5,
            clearcoat: 1.0,
            iridescence: 1.0,
            sheen_color: [1.0; 3],
            ..Default::default()
        };
        let reflected = |light: &RectAreaLight, degrees: f32| {
            let (sin, cos) = degrees.to_radians().sin_cos();
            let normal = Vec3::new(sin, cos, 0.0);
            let surface = RectSurface {
                material: &material,
                position: Vec3::ZERO,
                normal,
                view: unit(Vec3::new(0.4, 1.0, 0.8)),
                albedo: [0.5, 0.25, 0.0],
                metallic: 0.0,
                roughness: 0.3,
                f0: [0.0; 3],
                f90: 0.0,
            };
            rect_light(&RectEmitter::new(light), &surface)
        };
        // The cosine of 30, 50 and 80 degrees is 0.87, 0.64 and 0.17: two, one and no level.
        // Near and far lights band alike, and brightness still falls with the distance.
        for (height, size) in [(1.0, 1.0), (3.0, 0.5)] {
            let light = down(Vec3::Y * height, size, size);
            let full = light.form_factor(Vec3::ZERO, Vec3::Y);
            for (degrees, level) in [(0.0, 1.0), (30.0, 1.0), (50.0, 0.5), (80.0, 0.0)] {
                let [r, g, b] = reflected(&light, degrees);
                let expected = 0.5 * full * level;
                assert!(
                    (r - expected).abs() < 1e-6 && (g - expected * 0.5).abs() < 1e-6 && b == 0.0,
                    "{degrees} degrees at {height}: {r}, {g}, {b} and not {expected}"
                );
            }
        }
    }

    #[test]
    fn a_surface_without_specular_reflects_diffuse_light_alone() {
        let material = Material {
            specular: 0.0,
            ..Default::default()
        };
        let light = down(Vec3::new(3.0, 1.0, 0.0), 1.0, 1.0);
        let surface = RectSurface {
            material: &material,
            position: Vec3::ZERO,
            normal: Vec3::Y,
            // Close to the surface, where every other material mirrors.
            view: unit(Vec3::new(-3.0, 1.0, 0.0)),
            albedo: [0.0; 3],
            metallic: 0.0,
            roughness: 0.2,
            f0: [0.0; 3],
            f90: 0.0,
        };
        assert_eq!(rect_light(&RectEmitter::new(&light), &surface), [0.0; 3]);
        let glossy = RectSurface {
            f90: 1.0,
            ..surface
        };
        assert!(rect_light(&RectEmitter::new(&light), &glossy)[0] > 0.01);
    }

    #[test]
    fn bad_settings_are_named() {
        let text = |edit: fn(&mut LightingRig)| {
            let mut rig = LightingRig::default();
            edit(&mut rig);
            rig.validate_local().unwrap_err().to_string()
        };
        assert_eq!(
            text(|rig| rig.directionals.push(DirectionalLight {
                intensity: -1.0,
                ..Default::default()
            })),
            "`lights.directionals.intensity` is -1, expected a finite number that is 0 or more"
        );
        assert_eq!(
            text(|rig| rig.directionals.push(DirectionalLight {
                direction: Vec3::ZERO,
                ..Default::default()
            })),
            "`lights.directionals.direction length` is 0, expected a finite vector that is not \
             zero, pointing from surfaces to the light"
        );
        assert_eq!(
            text(|rig| rig.rects.push(RectAreaLight {
                width: 0.0,
                ..Default::default()
            })),
            "`lights.rects.width` is 0, expected a finite number above 0"
        );
        assert_eq!(
            text(|rig| rig.rects.push(RectAreaLight {
                orientation: Quat::new(0.0, 0.0, 0.0, 0.0),
                ..Default::default()
            })),
            "`lights.rects.orientation length` is 0, expected a finite quaternion that is not zero"
        );
        assert_eq!(
            text(|rig| rig.spot_shadows.push(LightShadow::default())),
            "`lights.spot_shadows.light` is 0, expected the index of a light in the same rig"
        );
        assert_eq!(
            text(|rig| rig.spot_shadows = vec![LightShadow::default(); 5]),
            "`lights.spot_shadows.len()` is 5, expected at most 4 spot lights with a shadow"
        );
        assert_eq!(
            text(|rig| rig.point_shadows = vec![LightShadow::default(); 3]),
            "`lights.point_shadows.len()` is 3, expected at most 2 point lights with a shadow"
        );
        assert!(LightingRig::default().validate_local().is_ok());
    }

    #[test]
    fn shadow_views_follow_the_lists() {
        let spot = SpotLight {
            position: Vec3::new(0.0, 5.0, 0.0),
            direction: -Vec3::Y,
            color: [1.0; 3],
            intensity: 1.0,
            range: 10.0,
            inner_angle: 0.3,
            outer_angle: 0.5,
        };
        let mut rig = LightingRig {
            spots: vec![spot, SpotLight { range: 0.0, ..spot }, spot],
            ..Default::default()
        };
        rig.points.push(PointLight {
            position: Vec3::ZERO,
            color: [1.0; 3],
            intensity: 1.0,
            range: 5.0,
        });
        let entry = |light| LightShadow {
            light,
            ..Default::default()
        };
        rig.spot_shadows = vec![entry(2), entry(1), entry(0), entry(2)];
        rig.point_shadows = vec![entry(0)];
        let views = rig.shadow_views(512);
        let lights: Vec<_> = views.iter().map(|v| v.light).collect();
        let mut expected = vec![ShadowedLight::Spot(2), ShadowedLight::Spot(0)];
        expected.extend([ShadowedLight::Point(0); 6]);
        assert_eq!(lights, expected);
        // The rim of the cone lands inside the map, and the texel size matches the matrix.
        let floor = |x: f32| Vec3::new(x, 0.0, 0.0);
        let clip = |x: f32| views[0].view_projection.transform_point(floor(x)).unwrap();
        let rim = clip(5.0 * 0.5_f32.tan());
        assert!(rim.x.abs().max(rim.y.abs()) < 1.0 && rim.x.abs().max(rim.y.abs()) > 0.97);
        let step = clip(views[0].texel * 5.0) - clip(0.0);
        assert!((step.length() * 256.0 - 1.0).abs() < 1e-2, "{step:?}");
        // Each cube face looks along its axis.
        for (i, axis) in [Vec3::X, -Vec3::X, Vec3::Y, -Vec3::Y, Vec3::Z, -Vec3::Z]
            .into_iter()
            .enumerate()
        {
            let p = views[2 + i].view_projection.transform_point(axis).unwrap();
            assert!(p.x.abs() < 1e-5 && p.y.abs() < 1e-5 && (0.0..1.0).contains(&p.z));
        }
    }
}
