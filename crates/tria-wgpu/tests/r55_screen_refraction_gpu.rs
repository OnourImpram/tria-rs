//! Actual software-Vulkan test-first extension of the independent R54 CPU
//! smooth dielectric geometry. Never infer GPU correctness from CPU output.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, IblData, Material, PostProcessConfig, ShadingModel, Sun, ToneMapMode,
};
use tria_render::{ScreenRefractionFallback, ScreenRefractionSettings};
use tria_scene::{Node, Scene};
use tria_wgpu::{
    GpuScreenRefractionFallback, GpuScreenRefractionStatus, Options, RenderTier, RenderedImage,
    Renderer,
};

const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn draw(frame: &mut Frame, mesh: MeshData, material: Material) {
    let node = Scene::new()
        .add_root(Node::new("R55 GPU synthetic surface"))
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

fn gpu_mode(force_tier1: bool, sample_count: u32) -> Renderer {
    let gpu = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1,
        sample_count,
        ..Default::default()
    }))
    .expect("actual software Vulkan adapter");
    let info = gpu.adapter_info();
    assert_eq!(info.backend, wgpu::Backend::Vulkan);
    assert_eq!(info.device_type, wgpu::DeviceType::Cpu);
    assert_eq!(
        gpu.tier(),
        if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(gpu.sample_count(), sample_count);
    assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    println!(
        "R55_ADAPTER tier={:?} samples={} {info:?}",
        gpu.tier(),
        gpu.sample_count()
    );
    gpu
}

fn gpu() -> Renderer {
    gpu_mode(false, 1)
}

fn legacy(gpu: &mut Renderer, frame: &Frame, size: [u32; 2]) -> RenderedImage {
    gpu.render_to_rgba(frame, size[0], size[1]).unwrap()
}

// The only invocation seam changed by the subsequent product; the original
// fixture submits the existing real renderer, not a missing API compile fail.
fn opted(gpu: &mut Renderer, frame: &Frame, size: [u32; 2], length: f32) -> RenderedImage {
    let (image, status) = gpu
        .render_to_rgba_with_screen_refraction(
            frame,
            size[0],
            size[1],
            ScreenRefractionSettings { ray_length: length },
        )
        .unwrap();
    assert_eq!(
        status,
        GpuScreenRefractionStatus::Applied {
            snapshot_bytes: size[0] as usize * size[1] as usize * 12
        }
    );
    image
}

fn pixel(image: &RenderedImage, x: u32, y: u32) -> [u8; 4] {
    let start = ((y * image.width + x) * 4) as usize;
    image.rgba[start..start + 4].try_into().unwrap()
}

fn stats_eq(a: &RenderedImage, b: &RenderedImage) {
    assert_eq!(a.stats.color_draws, b.stats.color_draws);
    assert_eq!(a.stats.instances, b.stats.instances);
    assert_eq!(a.stats.triangles, b.stats.triangles);
    assert_eq!(a.stats.shadow_draws, b.stats.shadow_draws);
}

fn record(name: &str, image: &RenderedImage) -> u64 {
    if let Some(dir) = std::env::var_os("TRIA_R55_GLASS_EVIDENCE") {
        let path = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&path).unwrap();
        std::fs::write(path.join(format!("{name}.rgba")), &image.rgba).unwrap();
    }
    image.rgba.iter().fold(0xcbf29ce484222325_u64, |h, &x| {
        (h ^ u64::from(x)).wrapping_mul(0x100000001b3)
    })
}

#[test]
#[ignore = "requires actual single-sample Full HDR software Vulkan adapter"]
fn r55_native_screen_refraction_independent_color_and_energy() {
    let mut gpu = gpu();
    // Independent f64 Snell derivation for n=(.6,0,.8), eta=2/3.
    let eta = 2.0_f64 / 3.0;
    let term = eta * 0.8 - (1.0 - eta * eta * (1.0 - 0.8_f64.powi(2))).sqrt();
    let ray_x = 0.6 * term;
    let ray_z = 0.8 * term - eta;
    let ortho_x = ((1. + ray_x) * 129. / 2.).floor() as u32;
    let perspective_x = ((1. + 2. * ray_x / (4. - 2. * ray_z)) * 129. / 2.).floor() as u32;
    assert_eq!((ortho_x, perspective_x), (49, 59));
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
        let bg = legacy(&mut gpu, &background, size);
        let old = legacy(&mut gpu, &frame, size);
        let actual = opted(&mut gpu, &frame, size, len);
        stats_eq(&actual, &old);
        assert_eq!(pixel(&bg, sx, y), want, "independent source color {name}");
        if exit {
            assert_eq!(pixel(&bg, ortho_x, y), GREEN, "exit blocker visible");
        }
        if center {
            assert_eq!(pixel(&old, 64, y), GREEN, "opaque foreground visible");
        } else {
            assert_ne!(pixel(&old, 64, y), want, "old witness nonvacuous {name}");
        }
        // Pixel outside the glass silhouette retains opaque source exactly.
        assert_eq!(pixel(&actual, 3, y), pixel(&old, 3, y), "outside {name}");
        let got = pixel(&actual, 64, y);
        failures += usize::from(got != want);
        println!(
            "R55_GLASS name={name} x={sx} source={want:?} old={:?} actual={got:?} expected={want:?} bg={:016x} old_hash={:016x} actual_hash={:016x} stats_exact=true",
            pixel(&old, 64, y),
            record(&format!("{name}-source"), &bg),
            record(&format!("{name}-old"), &old),
            record(&format!("{name}-actual"), &actual)
        );
    }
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
        let opaque = legacy(&mut gpu, &reference, size);
        let old = legacy(&mut gpu, &through, size);
        let actual = opted(&mut gpu, &through, size, 1.);
        stats_eq(&actual, &old);
        let y = size[1] / 2;
        let want = pixel(&opaque, 64, y);
        assert_ne!(want, BLACK, "positive reflective radiance");
        assert_ne!(pixel(&old, 64, y), want, "old dimming witness nonvacuous");
        let diff = actual
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(opaque.rgba.as_chunks::<4>().0.iter())
            .filter(|(a, b)| a != b)
            .count();
        failures += usize::from(diff != 0);
        let name = if environment { "ibl" } else { "direct" };
        println!(
            "R55_REFLECT name={name} expected={want:?} old={:?} actual={:?} diff={diff} opaque={:016x} old_hash={:016x} actual_hash={:016x} stats_exact=true",
            pixel(&old, 64, y),
            pixel(&actual, 64, y),
            record(&format!("{name}-reference"), &opaque),
            record(&format!("{name}-old"), &old),
            record(&format!("{name}-actual"), &actual)
        );
    }
    for (name, use_ibl) in [
        ("partial_tint", false),
        ("ibl_through", true),
        ("fresnel", false),
    ] {
        let tilt = if name == "fresnel" { 0. } else { 0.75 };
        let length = if name == "fresnel" { 0. } else { 1. };
        let (mut frame, background, size) =
            striped_scene(false, tilt, false, -2., 1.5, false, false);
        let m = Arc::make_mut(&mut frame.draws.last_mut().unwrap().material);
        let linear = match name {
            "partial_tint" => {
                frame.ambient = [0.25; 3];
                m.base_color = [0.5, 1., 0.5, 1.];
                m.transmission = 0.5;
                [
                    0.25 * 0.5 * 0.5 + 0.5 * 0.5,
                    0.25 * 1. * 0.5,
                    0.25 * 0.5 * 0.5,
                    1.,
                ]
            }
            "ibl_through" => [1., 0., 0., 1.],
            "fresnel" => {
                m.specular = 1.;
                [
                    0.,
                    0.,
                    (1. - ((1.5_f64 - 1.) / (1.5 + 1.)).powi(2)) as f32,
                    1.,
                ]
            }
            _ => unreachable!(),
        };
        if use_ibl {
            frame.environment = Some(IblData::procedural_studio(1.));
        }
        let (mut swatch, _) = base(false);
        draw(
            &mut swatch,
            sheet([-2., 2.], [-2., 2.], -2., 0.),
            plain(linear),
        );
        let reference = legacy(&mut gpu, &swatch, size);
        let bg = legacy(&mut gpu, &background, size);
        let old = legacy(&mut gpu, &frame, size);
        let actual = opted(&mut gpu, &frame, size, length);
        stats_eq(&actual, &old);
        let y = size[1] / 2;
        let source_x = if name == "fresnel" { 64 } else { 49 };
        assert_eq!(
            pixel(&bg, source_x, y),
            if name == "fresnel" { BLUE } else { RED }
        );
        let want = pixel(&reference, 64, y);
        assert_ne!(want, BLACK);
        assert_ne!(pixel(&old, 64, y), want, "old energy witness nonvacuous");
        let got = pixel(&actual, 64, y);
        failures += usize::from(got != want);
        println!(
            "R55_ENERGY name={name} expected={want:?} old={:?} actual={got:?} reference={:016x} old_hash={:016x} actual_hash={:016x} stats_exact=true",
            pixel(&old, 64, y),
            record(&format!("{name}-reference"), &reference),
            record(&format!("{name}-old"), &old),
            record(&format!("{name}-actual"), &actual)
        );
    }
    println!("R55_RESULT scene=12 reflection=2 energy=3 failures={failures}");
    assert_eq!(
        failures, 0,
        "screen transmission must sample immutable opaque source and retain reflected radiance"
    );
}

#[derive(Clone, Copy, Debug)]
enum Expected {
    NoOpticalDraw,
    InvalidSettings,
    Camera,
    Post,
    Material,
    Scene,
    Samples,
    Tier,
}

fn fallback(
    gpu: &mut Renderer,
    frame: &Frame,
    size: [u32; 2],
    length: f32,
    expected: Expected,
) -> RenderedImage {
    use GpuScreenRefractionFallback as F;
    use GpuScreenRefractionStatus as S;
    use ScreenRefractionFallback as P;
    let (image, status) = gpu
        .render_to_rgba_with_screen_refraction(
            frame,
            size[0],
            size[1],
            ScreenRefractionSettings { ray_length: length },
        )
        .unwrap();
    let wanted = match expected {
        Expected::NoOpticalDraw => S::NoOpticalDraw,
        Expected::InvalidSettings => S::LegacyFallback(F::Profile(P::InvalidSettings)),
        Expected::Camera => S::LegacyFallback(F::Profile(P::UnsupportedCamera)),
        Expected::Post => S::LegacyFallback(F::Profile(P::UnsupportedPost)),
        Expected::Material => S::LegacyFallback(F::Profile(P::UnsupportedMaterial)),
        Expected::Scene => S::LegacyFallback(F::Profile(P::UnsupportedScene)),
        Expected::Samples => S::LegacyFallback(F::UnsupportedSamples),
        Expected::Tier => S::LegacyFallback(F::UnsupportedTier),
    };
    assert_eq!(status, wanted);
    image
}

#[test]
#[ignore = "requires genuine Vulkan Full1/Full4/Tier1"]
fn r55_native_screen_refraction_exact_legacy_fallback() {
    let mut gpu = gpu();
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
        let old = legacy(&mut gpu, &frame, size);
        let got = fallback(&mut gpu, &frame, size, len, expected);
        assert_eq!(got.rgba, old.rgba, "exact legacy {name}");
        stats_eq(&got, &old);
        println!(
            "R55_FALLBACK name={name} expected={expected:?} exact=true digest={:016x}",
            record(&format!("fallback-{name}"), &got)
        );
    }
    for (force_tier1, samples, expected) in
        [(false, 4, Expected::Samples), (true, 1, Expected::Tier)]
    {
        let mut gpu = gpu_mode(force_tier1, samples);
        let old = legacy(&mut gpu, &glass, size);
        let got = fallback(&mut gpu, &glass, size, 1., expected);
        assert_eq!(got.rgba, old.rgba);
        stats_eq(&got, &old);
        println!(
            "R55_FALLBACK name={expected:?} exact=true digest={:016x}",
            record(&format!("fallback-{expected:?}"), &got)
        );
    }
}
