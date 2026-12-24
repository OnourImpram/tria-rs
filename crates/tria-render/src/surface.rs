//! Reflectance and stylized shading terms of a surface. `clustered_pbr_v5.wgsl` in `tria-wgpu`
//! holds the same formulas, so change both.

use tria_math::{Color, Mat4, Vec3};

use crate::{Frame, Material, ShadingModel};

/// The glTF legacy specular-glossiness zero sentinel represents infinite
/// IOR. A large finite value saturates dielectric F0 to one in f32,
/// while retaining finite reciprocal arithmetic in the existing optics.
pub(crate) fn effective_ior(ior: f32) -> f32 {
    if ior == 0.0 { 1.0e10 } else { ior.max(1.0) }
}

/// Head-on reflectance of the dielectric part of a surface: `KHR_materials_specular` on top
/// of `KHR_materials_ior`.
pub(crate) fn dielectric_f0(ior: f32, specular: f32, color: [f32; 3]) -> [f32; 3] {
    let f0 = ((ior - 1.0) / (ior + 1.0)).powi(2);
    color.map(|c| (f0 * c).min(1.0) * specular)
}

/// Reflectance at a grazing angle: `specular` for a dielectric, one for a metal.
pub(crate) fn grazing_reflectance(specular: f32, metallic: f32) -> f32 {
    1.0 - (1.0 - metallic) * (1.0 - specular)
}

/// Stretched reflection lobe of `KHR_materials_anisotropy`.
#[derive(Clone, Copy)]
pub(crate) struct Anisotropy {
    // Unit directions of the stretch and across it.
    along: Vec3,
    across: Vec3,
    // Squared roughness in both directions.
    alpha: [f32; 2],
    // Share of the true normal in the one that mirrors the environment.
    upright: f32,
}

impl Anisotropy {
    /// `axes` are the tangent and bitangent, `roughness` the clamped perceptual roughness.
    pub(crate) fn new(
        strength: f32,
        rotation: f32,
        roughness: f32,
        n: Vec3,
        axes: [Vec3; 2],
    ) -> Self {
        let (sin, cos) = rotation.sin_cos();
        let unit = |v: Vec3| v.try_normalize().unwrap_or(Vec3::ZERO);
        let along = unit(unit(axes[0]) * cos + unit(axes[1]) * sin);
        let alpha = roughness * roughness;
        Self {
            along,
            across: n.cross(along),
            alpha: [alpha + (1.0 - alpha) * strength * strength, alpha],
            upright: (1.0 - strength * (1.0 - roughness)).powi(4),
        }
    }

    /// Distribution times visibility. The Fresnel factor is left to the caller.
    pub(crate) fn reflect(&self, [nl, nv, nh]: [f32; 3], [l, v, h]: [Vec3; 3]) -> f32 {
        let [at, ab] = self.alpha;
        let a2 = at * ab;
        let f = Vec3::new(ab * self.along.dot(h), at * self.across.dot(h), a2 * nh);
        let w = a2 / f.length_squared();
        let distribution = a2 * w * w / std::f32::consts::PI;
        let masking = |cosine: f32, d: Vec3| {
            Vec3::new(at * self.along.dot(d), ab * self.across.dot(d), cosine).length()
        };
        distribution * 0.5 / (nl * masking(nv, v) + nv * masking(nl, l))
    }

    /// Normal bent towards the eye across the stretch, which smears a mirrored environment.
    pub(crate) fn reflection_normal(&self, n: Vec3, v: Vec3) -> Vec3 {
        let bent = self.across.cross(v).cross(self.across);
        bent.lerp(n, self.upright).try_normalize().unwrap_or(n)
    }
}

/// Received light of a toon surface: `cosine` rounded to the nearest of `steps` levels.
pub(crate) fn toon_band(cosine: f32, steps: u8) -> f32 {
    let steps = f32::from(steps);
    (cosine * steps + 0.5).floor() / steps
}

/// Color of the matcap, normal and depth models, which no light reaches. `None` for the rest.
pub(crate) fn view_shading(
    frame: &Frame,
    m: &Material,
    base: [f32; 4],
    pos: Vec3,
    n: Vec3,
    v: Vec3,
) -> Option<[f32; 3]> {
    match m.effective_shading_model() {
        ShadingModel::Depth => {
            let clip = frame
                .view_projection
                .transform_vec4([pos.x, pos.y, pos.z, 1.0]);
            Some(display_color([1.0 - clip[2] / clip[3]; 3]))
        }
        ShadingModel::Normal => {
            let axes = camera_axes(frame.view_projection);
            Some(display_color(axes.map(|axis| n.dot(axis) * 0.5 + 0.5)))
        }
        ShadingModel::Matcap => {
            let [_, up, _] = camera_axes(frame.view_projection);
            let uv = matcap_uv(n, v, up);
            let light = m.matcap_texture.as_ref().map_or_else(
                || [0.8 + (0.2 - 0.8) * uv[1]; 3],
                |texture| {
                    // Stay on the texel centers, or a repeating texture bleeds in from the
                    // other side.
                    let edge = [texture.width(), texture.height()].map(|n| 0.5 / n as f32);
                    let inside = std::array::from_fn(|k| uv[k].clamp(edge[k], 1.0 - edge[k]));
                    let [r, g, b, _] = texture.sample(inside);
                    [r, g, b]
                },
            );
            Some(std::array::from_fn(|c| base[c] * light[c]))
        }
        _ => None,
    }
}

/// Linear color that the image stores as these values from zero to one.
fn display_color([r, g, b]: [f32; 3]) -> [f32; 3] {
    let color = Color::from_srgb(r, g, b, 1.0);
    [color.r, color.g, color.b]
}

/// World-space right, up and backward axis of the camera.
///
/// The depth row of a view projection points along the view, and removing its share also
/// removes a shift of the image center. A frame made without a separate view matrix works too.
fn camera_axes(view_projection: Mat4) -> [Vec3; 3] {
    let e = view_projection.elements;
    let row = |i: usize| Vec3::new(e[i], e[i + 4], e[i + 8]);
    let back = (-row(2)).try_normalize().unwrap_or(Vec3::Z);
    let across = |axis: Vec3| (axis - back * back.dot(axis)).try_normalize();
    [
        across(row(0)).unwrap_or(Vec3::X),
        across(row(1)).unwrap_or(Vec3::Y),
        back,
    ]
}

/// Texture coordinate of a normal in the picture of a lit sphere.
///
/// The axes face the eye, so the picture does not shear away from the image center.
fn matcap_uv(n: Vec3, v: Vec3, up: Vec3) -> [f32; 2] {
    let right = up.cross(v).try_normalize().unwrap_or(Vec3::X);
    let top = v.cross(right);
    [0.5 + 0.5 * right.dot(n), 0.5 - 0.5 * top.dot(n)]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{DirectionalLight, Draw, SoftwareFramebuffer, Texture};
    use std::sync::Arc;
    use tria_geometry::MeshData;
    use tria_scene::{Node, Scene};

    /// Pixel on the horizontal middle line of a plane at the origin, turned by `angle` about X
    /// and seen from +Z.
    fn pixel(material: Material, angle: f32, light: impl FnOnce(&mut Frame)) -> [u8; 3] {
        let view = Mat4::look_at_rh(Vec3::Z * 2.0, Vec3::ZERO, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.8, 1.0, 1.0, 5.0).unwrap();
        let mut frame = Frame::new(projection.mul_mat4(view), Vec3::Z * 2.0);
        frame.ambient = [0.0; 3];
        frame.lights.sun = None;
        light(&mut frame);
        let node = Scene::new().add_root(Node::new("plane")).unwrap();
        let mesh = Arc::new(MeshData::plane(1.0, 1.0).unwrap());
        let turn = tria_math::Quat::from_axis_angle(Vec3::X, angle).unwrap();
        let model = Mat4::from_quat(turn).unwrap();
        frame
            .draws
            .push(Draw::new(node, mesh, Arc::new(material), model).unwrap());
        let mut image = SoftwareFramebuffer::new(33, 33).unwrap();
        image.render(&frame).unwrap();
        let [r, g, b, _] = image.pixels()[16 * 33 + 18];
        [r, g, b]
    }

    fn model(shading_model: ShadingModel) -> Material {
        Material {
            shading_model,
            ..Default::default()
        }
    }

    #[test]
    fn anisotropy_stretches_the_highlight_along_one_direction() {
        let near = |a: f32, b: f32| assert!((a - b).abs() < 1e-4 * b, "{a} is not {b}");
        let lobe = |strength, rotation| {
            Anisotropy::new(strength, rotation, 0.5, Vec3::Z, [Vec3::X, Vec3::Y])
        };
        // Alpha is 0.25 across and 0.25 + 0.75 * strength^2 along. Head-on the lobe is
        // 1 / (4 PI at ab), so 1 / PI and 1 / (0.4375 PI).
        near(
            lobe(1.0, 0.0).reflect([1.0; 3], [Vec3::Z; 3]),
            std::f32::consts::FRAC_1_PI,
        );
        near(lobe(0.5, 0.0).reflect([1.0; 3], [Vec3::Z; 3]), 0.727_565);
        // All three directions 45 degrees off the normal, along the stretch and across it.
        let c = std::f32::consts::FRAC_1_SQRT_2;
        let along = [Vec3::new(c, 0.0, c); 3];
        let across = [Vec3::new(0.0, c, c); 3];
        near(lobe(1.0, 0.0).reflect([c; 3], along), 0.450_158);
        near(lobe(1.0, 0.0).reflect([c; 3], across), 0.008_548_2);
        let quarter = std::f32::consts::FRAC_PI_2;
        near(lobe(1.0, quarter).reflect([c; 3], across), 0.450_158);

        // 0.75^4 = 0.3164 of the normal and the rest of the view direction.
        let bent = lobe(0.5, 0.0).reflection_normal(Vec3::Z, along[1]);
        assert!((bent - Vec3::new(0.517_26, 0.0, 0.855_84)).length() < 1e-4);
        let same = lobe(0.5, 0.0).reflection_normal(Vec3::Z, across[1]);
        assert!((same - Vec3::Z).length() < 1e-6, "{same:?}");
    }

    #[test]
    fn toon_light_takes_the_nearest_band() {
        let bands = [0.0, 0.16, 0.17, 0.49, 0.51, 0.83, 0.84, 1.0].map(|x| toon_band(x, 3));
        let third = 1.0 / 3.0;
        for (band, expected) in
            bands
                .iter()
                .zip([0.0, 0.0, third, third, 2.0 * third, 2.0 * third, 1.0, 1.0])
        {
            assert!((band - expected).abs() < 1e-6, "{bands:?}");
        }
        assert_eq!([0.49, 0.5].map(|x| toon_band(x, 1)), [0.0, 1.0]);
    }

    #[test]
    fn toon_surface_reflects_banded_diffuse_light_alone() {
        let toon = |steps| Material {
            base_color: [0.5, 0.25, 0.0, 1.0],
            // None of these may add a highlight or remove diffuse light.
            metallic: 1.0,
            roughness: 0.0,
            clearcoat: 1.0,
            sheen_color: [1.0; 3],
            iridescence: 1.0,
            ..model(ShadingModel::Toon { steps })
        };
        let sun = |frame: &mut Frame| {
            // 60 degrees off the normal of the plane: half of the light arrives.
            frame.sun.direction = Vec3::new(3.0_f32.sqrt() * 0.5, 0.0, 0.5);
            frame.sun.color = [std::f32::consts::PI; 3];
            frame.lights.sun = Some(frame.sun);
        };
        // Radiance is base color times band, then x / (1 + x) and the sRGB curve.
        // One band: 0.5 rounds to 1, so 0.5 / 1.5 = 0.333 -> 156 and 0.25 / 1.25 = 0.2 -> 124.
        assert_eq!(pixel(toon(1), 0.0, sun), [156, 124, 0]);
        // Two bands keep one half: 0.25 / 1.25 = 0.2 -> 124 and 0.125 / 1.125 = 0.111 -> 94.
        assert_eq!(pixel(toon(2), 0.0, sun), [124, 94, 0]);
        assert_eq!(
            model(ShadingModel::Toon { steps: 0 })
                .validate()
                .unwrap_err()
                .to_string(),
            "invalid material: `shading_model.steps` is 0, expected a whole number from 1 to 255"
        );
    }

    #[test]
    fn directional_lights_add_up_on_every_lit_model() {
        let gray = |shading_model| Material {
            base_color: [0.5, 0.5, 0.5, 1.0],
            specular: 0.0,
            ..model(shading_model)
        };
        let lights = |frame: &mut Frame| {
            frame.lights.directionals = vec![
                DirectionalLight {
                    direction: Vec3::Z * 7.0,
                    color: [1.0, 0.0, 1.0],
                    intensity: std::f32::consts::PI,
                },
                // 60 degrees off the normal: half of the light arrives.
                DirectionalLight {
                    direction: Vec3::new(3.0_f32.sqrt() * 0.5, 0.0, 0.5),
                    color: [0.0, 1.0, 1.0],
                    intensity: std::f32::consts::PI,
                },
                // From behind.
                DirectionalLight {
                    direction: -Vec3::Z,
                    intensity: 100.0,
                    ..Default::default()
                },
            ];
        };
        // Red 0.5, green 0.25 and blue 0.75, then x / (1 + x) and the sRGB curve:
        // 0.3333 -> 156, 0.2 -> 124, 0.42857 -> 175.
        let standard = pixel(gray(ShadingModel::Standard), 0.0, lights);
        assert_eq!(standard, [156, 124, 175]);
        // One toon band rounds the half up, so green is 0.5 and blue 1.0 -> 0.5 -> 188.
        let toon = pixel(gray(ShadingModel::Toon { steps: 1 }), 0.0, lights);
        assert_eq!(toon, [156, 156, 188]);
        let unlit = pixel(gray(ShadingModel::Unlit), 0.0, lights);
        assert_eq!(unlit, [188; 3]);
    }

    #[test]
    fn normal_view_stores_camera_space_axes() {
        // Facing the camera: (0, 0, 1) is (127.5, 127.5, 255).
        let facing = pixel(model(ShadingModel::Normal), 0.0, |_| {});
        assert_eq!(facing, [128, 128, 255]);
        // Turned 30 degrees to look up: (0, 0.5, 0.866) is (127.5, 191.25, 237.9).
        let raised = pixel(
            model(ShadingModel::Normal),
            -std::f32::consts::FRAC_PI_6,
            |_| {},
        );
        assert_eq!(raised, [128, 191, 238]);
    }

    #[test]
    fn camera_axes_ignore_projection_and_image_shift() {
        let eye = Vec3::new(3.0, 2.0, -4.0);
        let view = Mat4::look_at_rh(eye, Vec3::Y, Vec3::Y).unwrap();
        let projection = Mat4::perspective_rh_zo(0.9, 1.7, 0.1, 40.0).unwrap();
        let shift = Mat4::from_translation(Vec3::new(0.3, -0.2, 0.0));
        let axes = camera_axes(shift.mul_mat4(projection).mul_mat4(view));
        for (i, axis) in axes.iter().enumerate() {
            let e = view.elements;
            let expected = Vec3::new(e[i], e[i + 4], e[i + 8]);
            assert!((*axis - expected).length() < 1e-5, "axis {i} is {axis:?}");
        }
    }

    #[test]
    fn depth_view_is_white_near_and_black_far() {
        // Distance 2 between planes at 1 and 5: 5 / 4 * (1 - 1 / 2) = 0.625, so 0.375 * 255.
        let depth = pixel(model(ShadingModel::Depth), 0.0, |_| {});
        assert_eq!(depth, [96; 3]);
    }

    #[test]
    fn matcap_looks_up_the_normal_on_a_lit_sphere() {
        let v = Vec3::Z;
        assert_eq!(matcap_uv(Vec3::Z, v, Vec3::Y), [0.5, 0.5]);
        for (n, uv) in [
            (Vec3::X, [1.0, 0.5]),
            (Vec3::Y, [0.5, 0.0]),
            (Vec3::new(-0.6, -0.8, 0.0), [0.2, 0.9]),
        ] {
            let got = matcap_uv(n, v, Vec3::Y);
            assert!((got[0] - uv[0]).abs() < 1e-6 && (got[1] - uv[1]).abs() < 1e-6);
        }
        // Red above, blue below. The base color multiplies the picture, and nothing darkens it.
        let picture = Texture::new(1, 2, vec![255, 0, 0, 255, 0, 0, 255, 255]).unwrap();
        let matcap = Material {
            base_color: [1.0, 1.0, 0.0, 1.0],
            matcap_texture: Some(Arc::new(picture)),
            ..model(ShadingModel::Matcap)
        };
        assert_eq!(pixel(matcap.clone(), -1.2, |_| {}), [255, 0, 0]);
        assert_eq!(pixel(matcap, 1.2, |_| {}), [0, 0, 0]);
        // Without a picture the light is 0.5 in the middle, which is sRGB 188.
        assert_eq!(pixel(model(ShadingModel::Matcap), 0.0, |_| {}), [188; 3]);
    }

    fn close(a: [f32; 3], b: [f32; 3]) {
        for (x, y) in a.iter().zip(b) {
            assert!((x - y).abs() < 1e-5, "{a:?} is not {b:?}");
        }
    }

    #[test]
    fn specular_scales_and_tints_only_the_dielectric_reflection() {
        // ((1.5 - 1) / (1.5 + 1))^2 = 0.04 and ((3 - 1) / (3 + 1))^2 = 0.25.
        close(dielectric_f0(1.5, 1.0, [1.0; 3]), [0.04; 3]);
        close(dielectric_f0(1.5, 0.5, [1.0, 0.5, 0.0]), [0.02, 0.01, 0.0]);
        // The tinted reflectance is limited to one before the strength applies.
        close(dielectric_f0(3.0, 0.5, [8.0, 2.0, 1.0]), [0.5, 0.25, 0.125]);

        assert_eq!(grazing_reflectance(1.0, 0.3), 1.0);
        assert_eq!(grazing_reflectance(0.25, 1.0), 1.0);
        assert!((grazing_reflectance(0.25, 0.0) - 0.25).abs() < 1e-6);
        assert!((grazing_reflectance(0.0, 0.5) - 0.5).abs() < 1e-6);
    }
}
