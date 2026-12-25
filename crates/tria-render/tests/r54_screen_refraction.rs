//! Independent native image-space witnesses for the opt-in smooth dielectric profile.
//! The original test-only baseline renders the existing CPU path; the corrected
//! candidate replaces only the opted invocation seam with the public API.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, IblData, Material, PostProcessConfig, ScreenRefractionFallback,
    ScreenRefractionSettings, ScreenRefractionStatus, ShadingModel, SoftwareFramebuffer, Sun,
    ToneMapMode,
};
use tria_scene::{Node, Scene};

const ACTIVE: bool = true;
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];

#[derive(Clone, Copy, Debug)]
enum Expected {
    Applied,
    NoOpticalDraw,
    InvalidSettings,
    Camera,
    Post,
    Material,
    Scene,
}

fn draw(frame: &mut Frame, mesh: MeshData, material: Material) {
    let node = Scene::new()
        .add_root(Node::new("R54 synthetic surface"))
        .unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
}

fn sheet(x: [f32; 2], y: [f32; 2], z: f32, tilt: f32) -> MeshData {
    let n = Vec3::new(tilt, 0., 1.).try_normalize().unwrap();
    let corners = [[x[0], y[0]], [x[1], y[0]], [x[1], y[1]], [x[0], y[1]]];
    MeshData::from_vertices(
        corners
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z - tilt * x),
                normal: n,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}

fn plain(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    }
}

fn glass(ior: f32) -> Material {
    Material {
        base_color: [1.; 4],
        metallic: 0.,
        roughness: 0.045,
        ior,
        transmission: 1.,
        specular: 0.,
        shading_model: ShadingModel::Standard,
        ..Default::default()
    }
}

fn base(perspective: bool) -> (Frame, [u32; 2]) {
    let eye = Vec3::Z * 4.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let (projection, size) = if perspective {
        (
            Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 0.1, 20.).unwrap(),
            [129, 129],
        )
    } else {
        (
            Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 20.).unwrap(),
            [129, 97],
        )
    };
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    (f, size)
}

fn striped_scene(
    perspective: bool,
    tilt: f32,
    swap: bool,
    behind_z: f32,
    ior: f32,
    exit_blocker: bool,
    center_blocker: bool,
) -> (Frame, Frame, [u32; 2]) {
    let (mut frame, size) = base(perspective);
    let boundary = if perspective { -0.18 } else { -0.1 };
    let boundary = if tilt < 0. { -boundary } else { boundary };
    let left = if swap {
        [0., 0., 1., 1.]
    } else {
        [1., 0., 0., 1.]
    };
    let right = if swap {
        [1., 0., 0., 1.]
    } else {
        [0., 0., 1., 1.]
    };
    draw(
        &mut frame,
        sheet([-10., boundary], [-10., 10.], behind_z, 0.),
        plain(left),
    );
    draw(
        &mut frame,
        sheet([boundary, 10.], [-10., 10.], behind_z, 0.),
        plain(right),
    );
    if exit_blocker {
        // At the refracted sample x=-.23, not at the glass target x=0.
        draw(
            &mut frame,
            sheet([-0.28, -0.18], [-0.12, 0.12], 1., 0.),
            plain([0., 1., 0., 1.]),
        );
    }
    if center_blocker {
        draw(
            &mut frame,
            sheet([-0.06, 0.06], [-0.06, 0.06], 1., 0.),
            plain([0., 1., 0., 1.]),
        );
    }
    let background = frame.clone();
    draw(
        &mut frame,
        sheet([-0.65, 0.65], [-0.65, 0.65], 0., tilt),
        glass(ior),
    );
    (frame, background, size)
}

fn legacy(frame: &Frame, size: [u32; 2], workers: usize) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    fb.render_with_workers(frame, workers).unwrap();
    fb
}

fn opted(
    frame: &Frame,
    size: [u32; 2],
    workers: usize,
    ray_length: f32,
    expected: Expected,
) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    let got = fb
        .render_with_screen_refraction(frame, ScreenRefractionSettings { ray_length }, workers)
        .unwrap();
    use ScreenRefractionFallback as Fallback;
    use ScreenRefractionStatus as Status;
    let wanted = match expected {
        Expected::Applied => Status::Applied {
            snapshot_bytes: (size[0] * size[1]) as usize * 20,
        },
        Expected::NoOpticalDraw => Status::NoOpticalDraw,
        Expected::InvalidSettings => Status::LegacyFallback(Fallback::InvalidSettings),
        Expected::Camera => Status::LegacyFallback(Fallback::UnsupportedCamera),
        Expected::Post => Status::LegacyFallback(Fallback::UnsupportedPost),
        Expected::Material => Status::LegacyFallback(Fallback::UnsupportedMaterial),
        Expected::Scene => Status::LegacyFallback(Fallback::UnsupportedScene),
    };
    assert_eq!(got, wanted, "actual opted renderer admission");
    fb
}

fn pixel(fb: &SoftwareFramebuffer, x: u32, y: u32) -> [u8; 4] {
    fb.pixels()[(y * fb.width() + x) as usize]
}

fn digest(fb: &SoftwareFramebuffer) -> (u64, u64) {
    let mut color = 0xcbf29ce484222325_u64;
    let mut depth = color;
    for &v in fb.rgba8() {
        color = (color ^ u64::from(v)).wrapping_mul(0x100000001b3);
    }
    for &v in fb.depth() {
        depth = (depth ^ u64::from(v.to_bits())).wrapping_mul(0x100000001b3);
    }
    (color, depth)
}

#[test]
fn r54_bent_scene_color_and_exact_opaque_depth() {
    // Independent f64 Snell oracle for the represented design geometry:
    // n=(.6,0,.8), I=(0,0,-1), eta=2/3.
    let eta = 2.0_f64 / 3.0;
    let term = eta * 0.8 - (1.0 - eta * eta * (1.0 - 0.8_f64.powi(2))).sqrt();
    let ray_x = 0.6 * term;
    let ray_z = 0.8 * term - eta;
    let ortho_x = ((1. + ray_x) * 129. / 2.).floor() as u32;
    let perspective_x = ((1. + 2. * ray_x / (4. - 2. * ray_z)) * 129. / 2.).floor() as u32;
    assert_eq!(ortho_x, 49);
    assert_eq!(perspective_x, 59);
    assert!(ray_x < -0.22 && ray_x > -0.24 && ray_z < -0.97);
    // Name, perspective, tilt, swap, background Z, IOR, ray length,
    // exit blocker, center blocker, independently expected source X and color.
    let cases = [
        (
            "ortho_bend",
            false,
            0.75,
            false,
            -2.,
            1.5,
            1.,
            false,
            false,
            ortho_x,
            RED,
        ),
        (
            "ortho_reverse",
            false,
            -0.75,
            false,
            -2.,
            1.5,
            1.,
            false,
            false,
            128 - ortho_x,
            BLUE,
        ),
        (
            "ortho_swap",
            false,
            0.75,
            true,
            -2.,
            1.5,
            1.,
            false,
            false,
            ortho_x,
            BLUE,
        ),
        (
            "ortho_ior_one",
            false,
            0.75,
            false,
            -2.,
            1.,
            1.,
            false,
            false,
            64,
            BLUE,
        ),
        (
            "ortho_thin",
            false,
            0.75,
            false,
            -2.,
            1.5,
            0.,
            false,
            false,
            64,
            BLUE,
        ),
        (
            "ortho_exit_blocked",
            false,
            0.75,
            false,
            -2.,
            1.5,
            1.,
            true,
            false,
            64,
            BLUE,
        ),
        (
            "ortho_offscreen",
            false,
            0.75,
            false,
            -8.,
            1.5,
            5.,
            false,
            false,
            64,
            BLUE,
        ),
        (
            "ortho_center_blocked",
            false,
            0.75,
            false,
            -2.,
            1.5,
            1.,
            false,
            true,
            64,
            GREEN,
        ),
        (
            "perspective_bend",
            true,
            0.75,
            false,
            -3.,
            1.5,
            2.,
            false,
            false,
            perspective_x,
            RED,
        ),
        (
            "perspective_reverse",
            true,
            -0.75,
            false,
            -3.,
            1.5,
            2.,
            false,
            false,
            128 - perspective_x,
            BLUE,
        ),
        (
            "perspective_ior_one",
            true,
            0.75,
            false,
            -3.,
            1.,
            2.,
            false,
            false,
            64,
            BLUE,
        ),
        (
            "perspective_thin",
            true,
            0.75,
            false,
            -3.,
            1.5,
            0.,
            false,
            false,
            64,
            BLUE,
        ),
    ];
    let mut failures = 0;
    for (name, perspective, tilt, swap, z, ior, len, exit, center, sx, want) in cases {
        let (frame, background, size) =
            striped_scene(perspective, tilt, swap, z, ior, exit, center);
        let y = size[1] / 2;
        let bg = legacy(&background, size, 1);
        let old = legacy(&frame, size, 1);
        let actual = opted(&frame, size, 1, len, Expected::Applied);
        let four = opted(&frame, size, 4, len, Expected::Applied);
        assert_eq!(actual, four, "worker exact {name}");
        assert_eq!(
            actual.depth(),
            bg.depth(),
            "glass remains non-depth-writing {name}"
        );
        assert_eq!(pixel(&bg, sx, y), want, "independent source color {name}");
        if exit {
            assert_eq!(pixel(&bg, ortho_x, y), GREEN, "exit blocker is visible");
            assert!(
                bg.depth()[(y * size[0] + ortho_x) as usize]
                    < bg.depth()[(y * size[0] + 64) as usize]
            );
        }
        if center {
            assert_eq!(pixel(&old, 64, y), GREEN, "opaque center foreground");
        } else {
            // Legacy unlit source color fades by the known old optical alpha;
            // genuinely prove the old path not already implementing the profile.
            assert_ne!(pixel(&old, 64, y), want, "old witness nonvacuous {name}");
        }
        let got = pixel(&actual, 64, y);
        failures += usize::from(got != want);
        let (img, dep) = digest(&actual);
        println!(
            "R54_GLASS name={name} source_x={sx} source={want:?} old={:?} actual={got:?} wanted={want:?} depth_exact=true worker_exact=true rgba={img:016x} depth={dep:016x} active={ACTIVE}",
            pixel(&old, 64, y)
        );
    }
    assert_eq!(
        failures, 0,
        "screen refraction must sample the independent opaque geometry at its projected exit (or the safe straight-through fallback)"
    );
}

#[test]
fn r54_optical_transmission_does_not_dim_the_reflective_lobe() {
    let mut failures = 0;
    for environment in [false, true] {
        let (mut reference, size) = base(false);
        draw(
            &mut reference,
            sheet([-2., 2.], [-2., 2.], -2., 0.),
            plain([0., 0., 0., 1.]),
        );
        let mut reflective = glass(1.5);
        reflective.base_color = [0., 0., 0., 1.];
        reflective.specular = 1.;
        reflective.transmission = 0.;
        if environment {
            reference.environment = Some(IblData::procedural_studio(1.));
        } else {
            reference.sun = Sun {
                direction: Vec3::new(0.03, 0., 1.),
                color: [1.; 3],
            };
            reference.lights.sun = Some(reference.sun);
        }
        draw(
            &mut reference,
            sheet([-0.65, 0.65], [-0.65, 0.65], 0., 0.),
            reflective,
        );
        let mut through = reference.clone();
        Arc::make_mut(&mut through.draws.last_mut().unwrap().material).transmission = 1.;
        let opaque = legacy(&reference, size, 1);
        let original = legacy(&through, size, 1);
        let actual = opted(&through, size, 1, 1., Expected::Applied);
        let four = opted(&through, size, 4, 1., Expected::Applied);
        assert_eq!(actual, four);
        assert_eq!(
            actual.depth(),
            original.depth(),
            "reflection keeps legacy optical depth"
        );
        let y = size[1] / 2;
        let want = pixel(&opaque, 64, y);
        assert_ne!(want, BLACK, "positive reflected radiance");
        assert_ne!(
            pixel(&original, 64, y),
            want,
            "legacy optical dimming actually observed"
        );
        let difference = actual
            .pixels()
            .iter()
            .zip(opaque.pixels())
            .filter(|(a, b)| a != b)
            .count();
        failures += usize::from(difference != 0);
        println!(
            "R54_REFLECT environment={environment} legacy={:?} expected={want:?} actual={:?} diff={difference} exact_workers=true active={ACTIVE}",
            pixel(&original, 64, y),
            pixel(&actual, 64, y)
        );
    }
    assert_eq!(
        failures, 0,
        "optical transmission must preserve nonzero reflection, not attenuate the whole surface by coverage"
    );
}

#[test]
fn r54_unsupported_profiles_and_ordinary_frames_keep_legacy_exact() {
    let (glass, background, size) = striped_scene(false, 0.75, false, -2., 1.5, false, false);
    let mut controls = vec![
        ("no_target", background, 1., Expected::NoOpticalDraw),
        (
            "nan_length",
            glass.clone(),
            f32::NAN,
            Expected::InvalidSettings,
        ),
        (
            "negative_length",
            glass.clone(),
            -1.,
            Expected::InvalidSettings,
        ),
        (
            "infinite_length",
            glass.clone(),
            f32::INFINITY,
            Expected::InvalidSettings,
        ),
    ];
    let mut combined = glass.clone();
    combined.view = Mat4::IDENTITY;
    combined.projection = Mat4::IDENTITY;
    combined.unjittered_projection = Mat4::IDENTITY;
    controls.push(("combined_only", combined, 1., Expected::Camera));
    let mut jitter = glass.clone();
    jitter.apply_subpixel_jitter([0.01, 0.]).unwrap();
    controls.push(("jitter", jitter, 1., Expected::Camera));
    let mut reinhard = glass.clone();
    reinhard.post_process = PostProcessConfig::default();
    controls.push(("default_reinhard", reinhard, 1., Expected::Post));
    let mut selected = glass.clone();
    selected.draws.last_mut().unwrap().selected = true;
    controls.push(("selected_outline", selected, 1., Expected::Post));
    let mut fxaa = glass.clone();
    fxaa.post_process.fxaa_enabled = true;
    controls.push(("fxaa", fxaa, 1., Expected::Post));
    let mut blend = glass.clone();
    Arc::make_mut(&mut blend.draws.last_mut().unwrap().material).blend = true;
    controls.push(("authored_blend", blend, 1., Expected::Material));
    let mut mask = glass.clone();
    Arc::make_mut(&mut mask.draws.last_mut().unwrap().material).alpha_cutoff = Some(0.);
    controls.push(("explicit_mask_zero", mask, 1., Expected::Material));
    let mut rough = glass.clone();
    Arc::make_mut(&mut rough.draws.last_mut().unwrap().material).roughness = 0.5;
    controls.push(("rough", rough, 1., Expected::Material));
    let mut metallic = glass.clone();
    Arc::make_mut(&mut metallic.draws.last_mut().unwrap().material).metallic = 1.;
    controls.push(("metal", metallic, 1., Expected::Material));
    let mut double = glass.clone();
    Arc::make_mut(&mut double.draws.last_mut().unwrap().material).double_sided = true;
    controls.push(("double_sided", double, 1., Expected::Material));
    let mut sentinel = glass.clone();
    Arc::make_mut(&mut sentinel.draws.last_mut().unwrap().material).ior = 0.;
    controls.push(("legacy_ior", sentinel, 1., Expected::Material));
    let mut two = glass.clone();
    let second = two.draws.last().unwrap().clone();
    two.draws.push(second);
    controls.push(("two_glass", two, 1., Expected::Scene));
    let mut mixed = glass.clone();
    draw(
        &mut mixed,
        sheet([-0.3, 0.3], [-0.3, 0.3], -0.4, 0.),
        Material {
            blend: true,
            base_color: [1., 1., 0., 0.4],
            unlit: true,
            ..Default::default()
        },
    );
    controls.push(("mixed_blend", mixed, 1., Expected::Scene));
    let mut unsorted = glass.clone();
    unsorted.draws.swap(0, 2);
    controls.push(("unsorted", unsorted, 1., Expected::Scene));
    let mut clear = glass.clone();
    clear.clear[3] = 0.5;
    controls.push(("transparent_clear", clear, 1., Expected::Post));
    for (name, frame, len, expected) in controls {
        let old = legacy(&frame, size, 1);
        let actual = opted(&frame, size, 1, len, expected);
        let four = opted(&frame, size, 4, len, expected);
        assert_eq!(actual, old, "legacy fallback exact {name}");
        assert_eq!(actual, four, "worker exact {name}");
        let (img, dep) = digest(&actual);
        println!(
            "R54_FALLBACK name={name} reason={expected:?} rgba={img:016x} depth={dep:016x} exact=true active={ACTIVE}"
        );
    }
}

#[test]
fn r54_scene_color_replaces_environment_through_and_scales_ambient_diffuse() {
    let mut failures = 0;
    for (name, ibl) in [("partial_tint", false), ("ibl_through", true)] {
        let (mut frame, background, size) =
            striped_scene(false, 0.75, false, -2., 1.5, false, false);
        let want = if ibl {
            // T=1, F=0, so all transmitted radiance comes from the red scene
            // sample, not a second contribution from the sky.
            frame.environment = Some(IblData::procedural_studio(1.));
            RED
        } else {
            frame.ambient = [0.25; 3];
            let m = Arc::make_mut(&mut frame.draws.last_mut().unwrap().material);
            m.base_color = [0.5, 1., 0.5, 1.];
            m.transmission = 0.5;
            // Independent analytic energy for this deliberately lightless
            // scene: ambient * tint * (1-T) + red * tint * T, F=0.
            let linear = [0.3125_f64, 0.125, 0.0625];
            let encoded = linear.map(|v| {
                let srgb = if v <= 0.0031308 {
                    12.92 * v
                } else {
                    1.055 * v.powf(1. / 2.4) - 0.055
                };
                (srgb * 255.).round() as u8
            });
            [encoded[0], encoded[1], encoded[2], 255]
        };
        let y = size[1] / 2;
        let bg = legacy(&background, size, 1);
        assert_eq!(pixel(&bg, 49, y), RED, "independent scene source");
        let old = legacy(&frame, size, 1);
        let actual = opted(&frame, size, 1, 1., Expected::Applied);
        let four = opted(&frame, size, 4, 1., Expected::Applied);
        assert_eq!(actual, four);
        assert_eq!(actual.depth(), bg.depth());
        let got = pixel(&actual, 64, y);
        assert_ne!(pixel(&old, 64, y), want, "old energy witness nonvacuous");
        failures += usize::from(got != want);
        println!(
            "R54_ENERGY name={name} old={:?} desired={want:?} actual={got:?} depth_exact=true worker_exact=true active={ACTIVE}",
            pixel(&old, 64, y)
        );
    }
    assert_eq!(
        failures, 0,
        "scene transmission replaces environment-through radiance and preserves the independent diffuse fraction"
    );
}

#[test]
fn r54_normal_incidence_fresnel_preserves_the_transmitted_energy_share() {
    let (mut frame, background, size) = striped_scene(false, 0., false, -2., 1.5, false, false);
    Arc::make_mut(&mut frame.draws.last_mut().unwrap().material).specular = 1.;
    // Independently compute normal incidence of an air/glass interface:
    // F0=((1.5-1)/(1.5+1))²=.04 so blue scene radiance is .96.
    let transmitted = 1. - ((1.5_f64 - 1.) / (1.5 + 1.)).powi(2);
    let byte = ((1.055 * transmitted.powf(1. / 2.4) - 0.055) * 255.).round() as u8;
    assert_eq!(byte, 250);
    let y = size[1] / 2;
    let bg = legacy(&background, size, 1);
    assert_eq!(pixel(&bg, 64, y), BLUE);
    let old = legacy(&frame, size, 1);
    let actual = opted(&frame, size, 1, 0., Expected::Applied);
    let four = opted(&frame, size, 4, 0., Expected::Applied);
    assert_eq!(actual, four);
    assert_eq!(actual.depth(), bg.depth());
    assert_eq!(pixel(&old, 64, y), [0, 0, 237, 255]);
    assert_eq!(pixel(&actual, 64, y), [0, 0, byte, 255]);
    println!(
        "R54_FRESNEL old={:?} actual={:?} expected=[0, 0, 250, 255] worker_exact=true depth_exact=true",
        pixel(&old, 64, y),
        pixel(&actual, 64, y)
    );
}

#[test]
fn r54_reused_framebuffer_has_no_stale_snapshot_and_can_return_to_legacy() {
    let (red, background, size) = striped_scene(false, 0.75, false, -2., 1.5, false, false);
    let (blue, _, _) = striped_scene(false, 0.75, true, -2., 1.5, false, false);
    let mut reused = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    let status = ScreenRefractionStatus::Applied {
        snapshot_bytes: size[0] as usize * size[1] as usize * 20,
    };
    for (name, frame, want) in [
        ("red", &red, RED),
        ("blue", &blue, BLUE),
        ("red_again", &red, RED),
    ] {
        let got = reused
            .render_with_screen_refraction(frame, ScreenRefractionSettings { ray_length: 1. }, 1)
            .unwrap();
        assert_eq!(got, status);
        assert_eq!(pixel(&reused, 64, size[1] / 2), want);
        assert_eq!(reused, opted(frame, size, 4, 1., Expected::Applied));
        let (img, dep) = digest(&reused);
        println!(
            "R54_REUSE name={name} center={want:?} rgba={img:016x} depth={dep:016x} exact=true"
        );
    }
    // The largest finite ray length cannot turn an out-of-screen exit into
    // an unbounded coordinate or stale access. Use the straight source.
    let got = reused
        .render_with_screen_refraction(
            &red,
            ScreenRefractionSettings {
                ray_length: f32::MAX,
            },
            1,
        )
        .unwrap();
    assert_eq!(got, status);
    assert_eq!(pixel(&reused, 64, size[1] / 2), BLUE);
    assert_eq!(reused.depth(), legacy(&background, size, 1).depth());
    let (img, dep) = digest(&reused);
    println!(
        "R54_REUSE name=extreme_ray center={BLUE:?} rgba={img:016x} depth={dep:016x} exact=true"
    );
    let got = reused
        .render_with_screen_refraction(&background, ScreenRefractionSettings { ray_length: 1. }, 1)
        .unwrap();
    assert_eq!(got, ScreenRefractionStatus::NoOpticalDraw);
    assert_eq!(reused, legacy(&background, size, 1));
    reused.render_with_workers(&red, 1).unwrap();
    assert_eq!(reused, legacy(&red, size, 1));
    println!("R54_REUSE name=ordinary_after_opted exact=true");
}
