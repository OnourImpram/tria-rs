//! Actual software Vulkan independent native HDR panorama, no CPU/GPU parity inference.

use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, EnvironmentMap, Frame, IblData, Material, ScreenRefractionSettings, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [129, 97];
const CENTER: [u32; 2] = [64, 48];
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn source(width: u32, height: u32, rgb: impl Fn(u32, u32) -> [f32; 3]) -> EnvironmentMap {
    let mut data = Vec::new();
    for y in 0..height {
        for x in 0..width {
            data.extend(rgb(x, y));
        }
    }
    EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data: data.into(),
    }
}

fn palette() -> EnvironmentMap {
    source(8, 6, |x, y| {
        if y < 2 {
            [1., 0., 1.]
        } else if y >= 4 {
            [0., 1., 1.]
        } else {
            match x {
                0 | 7 => [1., 0., 0.],
                1 | 2 => [0., 1., 0.],
                3 | 4 => [1., 1., 0.],
                _ => [0., 0., 1.],
            }
        }
    })
}

fn camera(eye: Vec3, forward: Vec3, up: Vec3, size: [u32; 2], fovy: f32) -> Frame {
    let view = Mat4::look_at_rh(eye, eye + forward, up).unwrap();
    let projection =
        Mat4::perspective_rh_zo(fovy, size[0] as f32 / size[1] as f32, 0.1, 20.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn default_camera(forward: Vec3, up: Vec3) -> Frame {
    camera(Vec3::ZERO, forward, up, SIZE, std::f32::consts::FRAC_PI_2)
}

// Independent f64 transfer, intentionally not the product color helper.
fn srgb(rgb: [f32; 3]) -> [u8; 4] {
    let mut out = [255; 4];
    for (dst, x) in out.iter_mut().zip(rgb) {
        let x = f64::from(x).clamp(0., 1.);
        let y = if x <= 0.0031308 {
            12.92 * x
        } else {
            1.055 * x.powf(1. / 2.4) - 0.055
        };
        *dst = (255. * y).round() as u8;
    }
    out
}

fn sheet(x: [f32; 2], y: [f32; 2], z: f32, tilt: f32) -> MeshData {
    let normal = Vec3::new(tilt, 0., 1.).try_normalize().unwrap();
    MeshData::from_vertices(
        [[x[0], y[0]], [x[1], y[0]], [x[1], y[1]], [x[0], y[1]]]
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z - tilt * x),
                normal,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap()
}

fn draw(frame: &mut Frame, mesh: MeshData, material: Material) {
    let node = Scene::new().add_root(Node::new("R56 foreground")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
}

struct Witness {
    name: &'static str,
    frame: Frame,
    map: EnvironmentMap,
    intensity: f32,
    probe: [u32; 2],
    expected: [f32; 3],
}
fn witnesses() -> Vec<Witness> {
    let p = palette();
    let angle = 5_f32.to_radians();
    let wide = 120_f32.to_radians();
    // At top-center, `ny=96/97`; tan(FOV/2)=sqrt(3), so y of
    // the unit ray is ~.864 and v=.168, in the two magenta rows.
    let rows = [
        ("plus-x", Vec3::X, Vec3::Y, 1., [1., 0., 0.]),
        ("plus-z", Vec3::Z, Vec3::Y, 1., [0., 1., 0.]),
        ("minus-x", -Vec3::X, Vec3::Y, 1., [1., 1., 0.]),
        ("minus-z", -Vec3::Z, Vec3::Y, 1., [0., 0., 1.]),
        ("zenith", Vec3::Y, Vec3::Z, 1., [1., 0., 1.]),
        ("ground", -Vec3::Y, Vec3::Z, 1., [0., 1., 1.]),
        ("diagonal", Vec3::X + Vec3::Z, Vec3::Y, 1., [0.5, 0.5, 0.]),
        (
            "half-intensity",
            Vec3::X + Vec3::Z,
            Vec3::Y,
            0.5,
            [0.25, 0.25, 0.],
        ),
        (
            "seam-negative",
            Vec3::new(angle.cos(), 0., -angle.sin()),
            Vec3::Y,
            1.,
            [1., 0., 0.],
        ),
        (
            "seam-positive",
            Vec3::new(angle.cos(), 0., angle.sin()),
            Vec3::Y,
            1.,
            [1., 0., 0.],
        ),
    ];
    let mut result = rows
        .into_iter()
        .map(|(name, d, up, intensity, expected)| Witness {
            name,
            frame: default_camera(d, up),
            map: p.clone(),
            intensity,
            probe: CENTER,
            expected,
        })
        .collect::<Vec<_>>();
    for (name, y, expected) in [("top", 0, [1., 0., 1.]), ("bottom", 96, [0., 1., 1.])] {
        result.push(Witness {
            name,
            frame: camera(Vec3::ZERO, -Vec3::Z, Vec3::Y, SIZE, wide),
            map: p.clone(),
            intensity: 1.,
            probe: [64, y],
            expected,
        });
    }
    result.push(Witness {
        name: "translated",
        frame: camera(
            Vec3::new(8., -4., 16.),
            -Vec3::Z,
            Vec3::Y,
            SIZE,
            std::f32::consts::FRAC_PI_2,
        ),
        map: p.clone(),
        intensity: 1.,
        probe: CENTER,
        expected: [0., 0., 1.],
    });
    // Four raw panorama texels per cube sharp-level displacement. The exact
    // center at u=.75 is x=767.5 on a 1024-wide source, between two red texels.
    result.push(Witness {
        name: "raw-resolution",
        frame: default_camera(-Vec3::Z, Vec3::Y),
        map: source(1024, 8, |x, _| {
            if x == 767 || x == 768 {
                [1., 0., 0.]
            } else {
                [0.; 3]
            }
        }),
        intensity: 1.,
        probe: CENTER,
        expected: [1., 0., 0.],
    });
    result.push(Witness {
        name: "hdr-before-scale",
        frame: default_camera(-Vec3::Z, Vec3::Y),
        map: source(4, 2, |_, _| [2., 0., 0.]),
        intensity: 0.25,
        probe: CENTER,
        expected: [0.5, 0., 0.],
    });
    // Independent visual source does not replace or infer the authored IBL.
    let mut frame = default_camera(-Vec3::Z, Vec3::Y);
    frame.environment = Some(IblData::procedural_studio(0.));
    result.push(Witness {
        name: "independent-ibl",
        frame,
        map: p,
        intensity: 1.,
        probe: CENTER,
        expected: [0., 0., 1.],
    });
    result
}

// Independent widened analytic ray and bilinear address oracle over the
// fixture's original raw panorama. No renderer sampler or image result is
// used to decide the desired reference.
fn analytic_source(
    frame: &Frame,
    map: &EnvironmentMap,
    intensity: f32,
    size: [u32; 2],
    probe: [u32; 2],
) -> [f64; 3] {
    let v = frame.view.elements.map(f64::from);
    let p = frame.projection.elements.map(f64::from);
    let nx = 2. * (f64::from(probe[0]) + 0.5) / f64::from(size[0]) - 1.;
    let ny = 1. - 2. * (f64::from(probe[1]) + 0.5) / f64::from(size[1]);
    let direction = [0, 4, 8].map(|i| v[i] * nx / p[0] + v[i + 1] * ny / p[5] - v[i + 2]);
    let norm = direction.iter().map(|d| d * d).sum::<f64>().sqrt();
    let [x, y, z] = direction.map(|d| d / norm);
    let EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data,
    } = map
    else {
        panic!("raw panorama fixture");
    };
    let u = z.atan2(x) / std::f64::consts::TAU;
    let v = y.clamp(-1., 1.).acos() / std::f64::consts::PI;
    let tx = u.rem_euclid(1.) * f64::from(*width) - 0.5;
    let ty = v * f64::from(*height) - 0.5;
    let (ix, iy) = (tx.floor() as i64, ty.floor() as i64);
    let (fx, fy) = (tx - tx.floor(), ty - ty.floor());
    let read = |dx: i64, dy: i64, k: usize| {
        let i = ((iy + dy).clamp(0, i64::from(*height) - 1) * i64::from(*width)
            + (ix + dx).rem_euclid(i64::from(*width))) as usize;
        f64::from(data[3 * i + k])
    };
    std::array::from_fn(|k| {
        f64::from(intensity)
            * ((read(0, 0, k) * (1. - fx) + read(1, 0, k) * fx) * (1. - fy)
                + (read(0, 1, k) * (1. - fx) + read(1, 1, k) * fx) * fy)
    })
}

fn foreground_cases() -> [(&'static str, Material, [u8; 4]); 3] {
    [
        (
            "opaque",
            Material {
                base_color: [0., 1., 0., 1.],
                unlit: true,
                ..Default::default()
            },
            [0, 255, 0, 255],
        ),
        (
            "mask",
            Material {
                base_color: [0., 1., 0., 0.],
                alpha_cutoff: Some(0.5),
                unlit: true,
                ..Default::default()
            },
            [255, 0, 0, 255],
        ),
        (
            "blend",
            Material {
                base_color: [0., 1., 0., 0.5],
                blend: true,
                unlit: true,
                ..Default::default()
            },
            srgb([0.5, 0.5, 0.]),
        ),
    ]
}

fn glass_case(ior: f32) -> (Frame, EnvironmentMap, [u32; 2], [u8; 4]) {
    // Independent R55 screen-space Snell derivation: center direction -Z
    // and normal=(.6,0,.8), eta=2/3, ray length=2. The projected
    // exit pixel is x=59 on this 129×129 camera, rather than x=64.
    let eta = 2_f64 / 3.;
    let term = eta * 0.8 - (1. - eta * eta * (1. - 0.8_f64.powi(2))).sqrt();
    let x = 0.6 * term;
    let z = 0.8 * term - eta;
    let exit_x = ((1. + 2. * x / (4. - 2. * z)) * 129. / 2.).floor() as u32;
    assert_eq!(exit_x, 59);
    let ray_x = 2. * (f64::from(exit_x) + 0.5) / 129. - 1.;
    let tex_x = ((-1_f64).atan2(ray_x) / std::f64::consts::TAU).rem_euclid(1.) * 1024. - 0.5;
    assert!((749. ..760.).contains(&tex_x));
    let map = source(1024, 8, |x, _| {
        if (747..=761).contains(&x) {
            [1., 0., 0.]
        } else {
            [0., 0., 1.]
        }
    });
    let size = [129, 129];
    let mut frame = camera(
        Vec3::Z * 4.,
        -Vec3::Z,
        Vec3::Y,
        size,
        std::f32::consts::FRAC_PI_2,
    );
    draw(
        &mut frame,
        sheet([-0.65, 0.65], [-0.65, 0.65], 0., 0.75),
        Material {
            base_color: [1.; 4],
            roughness: 0.045,
            ior,
            transmission: 1.,
            specular: 0.,
            ..Default::default()
        },
    );
    (
        frame,
        map,
        size,
        if ior == 1. {
            [0, 0, 255, 255]
        } else {
            [255, 0, 0, 255]
        },
    )
}

use tria_render::{EnvironmentBackground, NativeRenderProfile};
use tria_wgpu::{
    GpuEnvironmentBackgroundStatus, GpuScreenRefractionStatus, Options, RenderTier, RenderedImage,
    Renderer,
};

fn gpu(force_tier1: bool, samples: u32) -> Renderer {
    let gpu = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1,
        sample_count: samples,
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
    assert_eq!(gpu.sample_count(), samples);
    assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    println!(
        "R56_ADAPTER tier={:?} samples={samples} {info:?}",
        gpu.tier()
    );
    gpu
}
fn legacy(gpu: &mut Renderer, frame: &Frame, size: [u32; 2]) -> RenderedImage {
    gpu.render_to_rgba(frame, size[0], size[1]).unwrap()
}

// Use the new explicit option at the original old-renderer invocation seam.
fn opted(
    gpu: &mut Renderer,
    frame: &Frame,
    map: &EnvironmentMap,
    intensity: f32,
    size: [u32; 2],
    glass: Option<ScreenRefractionSettings>,
) -> RenderedImage {
    let (image, status) = gpu
        .render_to_rgba_with_profile(
            frame,
            size[0],
            size[1],
            NativeRenderProfile {
                environment_background: Some(EnvironmentBackground {
                    source: map,
                    intensity,
                }),
                screen_refraction: glass,
            },
        )
        .unwrap();
    let EnvironmentMap::EquirectangularHdr { width, height, .. } = map else {
        unreachable!()
    };
    assert_eq!(
        status.environment_background,
        Some(GpuEnvironmentBackgroundStatus::Applied {
            texture_bytes: *width as usize * *height as usize * 8
        })
    );
    assert_eq!(
        status.screen_refraction,
        glass.map(|_| GpuScreenRefractionStatus::Applied {
            snapshot_bytes: size[0] as usize * size[1] as usize * 12
        })
    );
    image
}

fn pixel(image: &RenderedImage, p: [u32; 2]) -> [u8; 4] {
    let at = ((p[1] * image.width + p[0]) * 4) as usize;
    image.rgba[at..at + 4].try_into().unwrap()
}
fn record(name: &str, image: &RenderedImage) {
    if let Some(dir) = std::env::var_os("TRIA_R56_GPU_EVIDENCE") {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(
            std::path::PathBuf::from(dir).join(format!("{name}.rgba")),
            &image.rgba,
        )
        .unwrap();
    }
}
fn assert_transfer(actual: [u8; 4], ideal: [u8; 4]) {
    for (a, i) in actual.into_iter().zip(ideal) {
        if i == 0 || i == 255 {
            assert_eq!(a, i, "exact transfer endpoint");
        } else {
            assert!(
                a.abs_diff(i) <= 1,
                "interior transfer diagnostic {a} vs {i}"
            );
        }
    }
}
fn stats_eq(a: &RenderedImage, b: &RenderedImage) {
    assert_eq!(
        (
            a.stats.color_draws,
            a.stats.instances,
            a.stats.triangles,
            a.stats.shadow_draws
        ),
        (
            b.stats.color_draws,
            b.stats.instances,
            b.stats.triangles,
            b.stats.shadow_draws
        )
    );
}
#[test]
#[ignore = "requires actual single-sample Full software Vulkan adapter"]
fn r56_gpu_independent_hdr_background() {
    let mut gpu = gpu(false, 1);
    let mut failed = 0;
    for w in witnesses() {
        let analytic = analytic_source(&w.frame, &w.map, w.intensity, SIZE, w.probe);
        assert!(
            analytic
                .iter()
                .zip(w.expected)
                .all(|(&a, e)| (a - f64::from(e)).abs() < 1e-6),
            "independent ray {}",
            w.name
        );
        let old = legacy(&mut gpu, &w.frame, SIZE);
        assert!(old.rgba.as_chunks::<4>().0.iter().all(|&p| p == BLACK));
        let mut control = w.frame.clone();
        control.clear = [w.expected[0], w.expected[1], w.expected[2], 1.];
        let reference = legacy(&mut gpu, &control, SIZE);
        let ideal = srgb(w.expected);
        let expected = pixel(&reference, w.probe);
        // Ideal transfer is a diagnostic: the existing GPU's framebuffer
        // quantization can choose the neighboring code at an interior channel.
        // The corrected sky must still match the actual same-backend clear
        // swatch exactly, including alpha and saturated endpoints.
        assert_transfer(expected, ideal);
        assert!(
            reference
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .all(|&p| p == expected),
            "homogeneous independent clear transfer {}",
            w.name
        );
        let image = opted(&mut gpu, &w.frame, &w.map, w.intensity, SIZE, None);
        stats_eq(&image, &old);
        let actual = pixel(&image, w.probe);
        println!(
            "R56_GPU_SKY name={} ideal={ideal:?} expected={expected:?} actual={actual:?} old={:?} stats_exact=true",
            w.name,
            pixel(&old, w.probe)
        );
        if actual != expected {
            failed += 1;
        }
        record(&format!("{}-old", w.name), &old);
        record(&format!("{}-reference", w.name), &reference);
        record(w.name, &image);
    }
    let uniform = source(2, 2, |_, _| [1., 0., 0.]);
    for (name, material, center) in foreground_cases() {
        let mut frame = default_camera(-Vec3::Z, Vec3::Y);
        draw(
            &mut frame,
            sheet([-0.5, 0.5], [-0.5, 0.5], -2., 0.),
            material,
        );
        let old = legacy(&mut gpu, &frame, SIZE);
        let mut control = frame.clone();
        control.clear = [1., 0., 0., 1.];
        let reference = legacy(&mut gpu, &control, SIZE);
        let ideal = center;
        let center = pixel(&reference, CENTER);
        assert_transfer(center, ideal);
        assert_eq!(pixel(&reference, [0, 0]), [255, 0, 0, 255]);
        let image = opted(&mut gpu, &frame, &uniform, 1., SIZE, None);
        stats_eq(&image, &reference);
        let diff = image
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(reference.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count();
        println!(
            "R56_GPU_FOREGROUND name={name} diff={diff} center={:?} ideal={ideal:?} reference={center:?} stats_exact=true",
            pixel(&image, CENTER)
        );
        assert_ne!(old.rgba, reference.rgba);
        if diff != 0 {
            failed += 1;
        }
        record(&format!("{name}-old"), &old);
        record(&format!("{name}-reference"), &reference);
        record(name, &image);
    }
    for (name, ior) in [("glass-straight", 1.), ("glass-bent", 1.5)] {
        let (frame, map, size, expected) = glass_case(ior);
        let mut empty = frame.clone();
        empty.draws.clear();
        let background = opted(&mut gpu, &empty, &map, 1., size, None);
        let image = opted(
            &mut gpu,
            &frame,
            &map,
            1.,
            size,
            Some(ScreenRefractionSettings { ray_length: 2. }),
        );
        let source_probe = [if ior == 1. { 64 } else { 59 }, 64];
        let analytic = analytic_source(&empty, &map, 1., size, source_probe).map(|x| x as f32);
        assert_eq!(srgb(analytic), expected);
        let sample = pixel(&background, source_probe);
        let actual = pixel(&image, [64, 64]);
        println!(
            "R56_GPU_GLASS name={name} expected={expected:?} actual={actual:?} background_sample={sample:?}"
        );
        if actual != expected || sample != expected {
            failed += 1;
        }
        record(&format!("{name}-background"), &background);
        record(name, &image);
    }
    assert_eq!(failed, 0, "R56 GPU HDR background visual witnesses");
}

#[test]
#[ignore = "requires native Full1/Full4/Tier1 software Vulkan"]
fn r56_gpu_profile_fallbacks_and_independent_statuses() {
    use tria_render::{EnvironmentBackgroundFallback as F, ScreenRefractionFallback};
    use tria_wgpu::{GpuEnvironmentBackgroundFallback as G, GpuScreenRefractionFallback};
    let base = default_camera(-Vec3::Z, Vec3::Y);
    let valid = source(2, 2, |_, _| [1., 0., 0.]);
    let malformed = EnvironmentMap::EquirectangularHdr {
        width: 2,
        height: 2,
        data: vec![1.].into(),
    };
    let huge = EnvironmentMap::EquirectangularHdr {
        width: u32::MAX,
        height: u32::MAX,
        data: Vec::new().into(),
    };
    let nan = source(1, 1, |_, _| [f32::NAN, 0., 0.]);
    let hdr = source(1, 1, |_, _| [65504., 0., 0.]);
    let procedural = IblData::procedural_studio(1.).map;
    let mut jitter = base.clone();
    jitter.apply_subpixel_jitter([0.01, 0.]).unwrap();
    let mut post = base.clone();
    post.post_process.bloom_enabled = true;
    let mut translucent = base.clone();
    translucent.clear[3] = 0.5;
    let mut combined = Frame::new(base.view_projection, base.eye);
    combined.post_process.tone_map = ToneMapMode::Linear;
    let ortho = Frame::new_with_camera(
        base.view,
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 0.1, 20.).unwrap(),
        base.eye,
    );
    fn request(map: &EnvironmentMap, intensity: f32) -> NativeRenderProfile<'_> {
        NativeRenderProfile {
            environment_background: Some(EnvironmentBackground {
                source: map,
                intensity,
            }),
            ..Default::default()
        }
    }
    {
        let mut renderer = gpu(false, 1);
        for (name, frame, map, intensity, reason) in [
            ("bad-intensity", &base, &valid, -1., F::InvalidIntensity),
            ("bad-shape", &base, &malformed, 1., F::UnsupportedSource),
            ("huge-shape", &base, &huge, 1., F::SourceBudget),
            ("nonfinite-source", &base, &nan, 1., F::RadianceRange),
            ("scaled-overflow", &base, &hdr, 2., F::RadianceRange),
            ("procedural", &base, &procedural, 1., F::UnsupportedSource),
            ("jitter", &jitter, &valid, 1., F::UnsupportedCamera),
            ("orthographic", &ortho, &valid, 1., F::UnsupportedCamera),
            ("combined", &combined, &valid, 1., F::UnsupportedCamera),
            ("post", &post, &valid, 1., F::UnsupportedPost),
            ("clear-alpha", &translucent, &valid, 1., F::UnsupportedPost),
        ] {
            let old = legacy(&mut renderer, frame, SIZE);
            let (current, status) = renderer
                .render_to_rgba_with_profile(frame, SIZE[0], SIZE[1], request(map, intensity))
                .unwrap();
            assert_eq!(
                status.environment_background,
                Some(GpuEnvironmentBackgroundStatus::LegacyFallback(G::Profile(
                    reason
                )))
            );
            assert_eq!(status.screen_refraction, None);
            assert_eq!(current.rgba, old.rgba, "{name}");
            stats_eq(&current, &old);
            println!("R56_GPU_FALLBACK name={name} reason={reason:?} exact=true");
        }
        // The source shape is real, but the actual enabled device rejects its width.
        let wide = source(
            renderer.device().limits().max_texture_dimension_2d + 1,
            1,
            |_, _| [1., 0., 0.],
        );
        let old = legacy(&mut renderer, &base, SIZE);
        let (current, status) = renderer
            .render_to_rgba_with_profile(&base, SIZE[0], SIZE[1], request(&wide, 1.))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(GpuEnvironmentBackgroundStatus::LegacyFallback(
                G::UnsupportedLimits
            ))
        );
        assert_eq!(current.rgba, old.rgba);
        let (frame, map, size, _) = glass_case(1.5);
        let refraction = ScreenRefractionSettings { ray_length: 2. };
        let (original, original_status) = renderer
            .render_to_rgba_with_screen_refraction(&frame, size[0], size[1], refraction)
            .unwrap();
        let (image, status) = renderer
            .render_to_rgba_with_profile(
                &frame,
                size[0],
                size[1],
                NativeRenderProfile {
                    environment_background: Some(EnvironmentBackground {
                        source: &malformed,
                        intensity: 1.,
                    }),
                    screen_refraction: Some(refraction),
                },
            )
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(GpuEnvironmentBackgroundStatus::LegacyFallback(G::Profile(
                F::UnsupportedSource
            )))
        );
        assert_eq!(status.screen_refraction, Some(original_status));
        assert_eq!(image.rgba, original.rgba);
        let background_only = opted(&mut renderer, &frame, &map, 1., size, None);
        let (image, status) = renderer
            .render_to_rgba_with_profile(
                &frame,
                size[0],
                size[1],
                NativeRenderProfile {
                    environment_background: Some(EnvironmentBackground {
                        source: &map,
                        intensity: 1.,
                    }),
                    screen_refraction: Some(ScreenRefractionSettings { ray_length: -1. }),
                },
            )
            .unwrap();
        assert!(matches!(
            status.environment_background,
            Some(GpuEnvironmentBackgroundStatus::Applied { .. })
        ));
        assert_eq!(
            status.screen_refraction,
            Some(GpuScreenRefractionStatus::LegacyFallback(
                GpuScreenRefractionFallback::Profile(ScreenRefractionFallback::InvalidSettings)
            ))
        );
        assert_eq!(image.rgba, background_only.rgba);
        assert_eq!(
            opted(&mut renderer, &base, &valid, 0., SIZE, None).rgba,
            old.rgba
        );
        println!(
            "R56_GPU_INDEPENDENT_STATUS background_fallback_exact=true glass_fallback_exact=true zero_intensity_exact=true limit_fallback_exact=true"
        );
    }
    for (tier1, samples, reason) in [
        (false, 4, G::UnsupportedSamples),
        (true, 1, G::UnsupportedTier),
    ] {
        let mut renderer = gpu(tier1, samples);
        let old = legacy(&mut renderer, &base, SIZE);
        let (image, status) = renderer
            .render_to_rgba_with_profile(&base, SIZE[0], SIZE[1], request(&valid, 1.))
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(GpuEnvironmentBackgroundStatus::LegacyFallback(reason))
        );
        assert_eq!(image.rgba, old.rgba);
        stats_eq(&image, &old);
        println!(
            "R56_GPU_MODE_FALLBACK tier={:?} samples={samples} reason={reason:?} exact=true",
            renderer.tier()
        );
    }
}

// R57 test-first profile coverage. Retain the complete preceding R56 fixtures.
struct R57ToneWitness {
    name: &'static str,
    mode: ToneMapMode,
    exposure: f32,
    hdr: [f32; 3],
    intensity: f32,
    ideal: [u8; 4],
    foreground: Option<&'static str>,
    center_ideal: [u8; 4],
}

fn r57_tone_witnesses() -> Vec<R57ToneWitness> {
    // Independently evaluated f64 operator + sRGB, with an HDR source
    // (4,2,.5) scaled to (2,1,.25) before exposure. The exact target
    // remains the whole same-backend emissive reference, not these
    // interior quantization diagnostics.
    let mut cases = Vec::new();
    for (mode, names, ideal) in [
        (
            ToneMapMode::Linear,
            ["linear-half", "linear-unit", "linear-double"],
            [
                [255, 188, 99, 255],
                [255, 255, 137, 255],
                [255, 255, 188, 255],
            ],
        ),
        (
            ToneMapMode::Reinhard,
            ["reinhard-half", "reinhard-unit", "reinhard-double"],
            [
                [188, 156, 94, 255],
                [213, 188, 124, 255],
                [231, 213, 156, 255],
            ],
        ),
        (
            ToneMapMode::Aces,
            ["aces-half", "aces-unit", "aces-double"],
            [
                [232, 206, 115, 255],
                [245, 232, 165, 255],
                [252, 245, 206, 255],
            ],
        ),
        (
            ToneMapMode::Cineon,
            ["cineon-half", "cineon-unit", "cineon-double"],
            [
                [216, 188, 109, 255],
                [233, 216, 150, 255],
                [244, 233, 188, 255],
            ],
        ),
        (
            ToneMapMode::Neutral,
            ["neutral-half", "neutral-unit", "neutral-double"],
            [
                [240, 174, 84, 255],
                [250, 193, 128, 255],
                [253, 209, 166, 255],
            ],
        ),
    ] {
        for ((name, exposure), expected) in names.into_iter().zip([0.5, 1., 2.]).zip(ideal) {
            cases.push(R57ToneWitness {
                name,
                mode,
                exposure,
                hdr: [4., 2., 0.5],
                intensity: 0.5,
                ideal: expected,
                foreground: None,
                center_ideal: expected,
            });
        }
    }
    // Existing independent AgX (4,.5,.01) reference is [.990849,.522830,.313858]
    // in linear sRGB; its display bytes are 254,191,152 (not double encoded).
    cases.push(R57ToneWitness {
        name: "agx-unit",
        mode: ToneMapMode::AgX,
        exposure: 1.,
        hdr: [4., 0.5, 0.01],
        intensity: 1.,
        ideal: [254, 191, 152, 255],
        foreground: None,
        center_ideal: [254, 191, 152, 255],
    });
    // Legacy unit Reinhard tones lit PBR before blending but not unlit.
    // Its background (.666...,.5,.2) blends with raw green at alpha .5
    // to (1/3,.75,.1). ACES2 instead blends HDR (2,1,.25) and green first,
    // exposes the result to (2,2,.25) and maps as [245,245,165].
    for (mode, exposure, ideal, names, centers) in [
        (
            ToneMapMode::Reinhard,
            1.,
            [213, 188, 124, 255],
            ["reinhard-opaque", "reinhard-mask", "reinhard-blend"],
            [[0, 255, 0, 255], [213, 188, 124, 255], [156, 225, 89, 255]],
        ),
        (
            ToneMapMode::Aces,
            2.,
            [252, 245, 206, 255],
            ["aces-opaque", "aces-mask", "aces-blend"],
            [[0, 245, 0, 255], [252, 245, 206, 255], [245, 245, 165, 255]],
        ),
    ] {
        for ((name, foreground), center_ideal) in names
            .into_iter()
            .zip(["opaque", "mask", "blend"])
            .zip(centers)
        {
            cases.push(R57ToneWitness {
                name,
                mode,
                exposure,
                hdr: [4., 2., 0.5],
                intensity: 0.5,
                ideal,
                foreground: Some(foreground),
                center_ideal,
            });
        }
    }
    cases
}

fn r57_tone_frames(w: &R57ToneWitness) -> (Frame, Frame) {
    let mut frame = default_camera(-Vec3::Z, Vec3::Y);
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = w.mode;
    frame.post_process.exposure = w.exposure;
    let mut reference = frame.clone();
    // The independent reference is ordinary opaque emissive geometry drawn
    // by the old renderer; the raw HDR map and background feature are unused.
    // At z=-4, these bounds cover every pixel in the 129x97 perspective.
    draw(
        &mut reference,
        sheet([-8., 8.], [-8., 8.], -4., 0.),
        Material {
            base_color: [0., 0., 0., 1.],
            emissive: w.hdr,
            emissive_strength: w.intensity,
            specular: 0.,
            ..Default::default()
        },
    );
    if let Some(name) = w.foreground {
        let (_, material, _) = foreground_cases()
            .into_iter()
            .find(|(n, _, _)| *n == name)
            .unwrap();
        draw(
            &mut frame,
            sheet([-0.5, 0.5], [-0.5, 0.5], -2., 0.),
            material.clone(),
        );
        draw(
            &mut reference,
            sheet([-0.5, 0.5], [-0.5, 0.5], -2., 0.),
            material,
        );
    }
    (frame, reference)
}

fn r57_pole_source() -> EnvironmentMap {
    // At exactly v=0 or v=1 latitude clamps to row 0 or 5. Longitude
    // u=0 mixes x7/x0: red north, blue south. The incorrect u=.5
    // mixes x3/x4: green north, yellow south. Other rows are nonpole.
    source(8, 6, |x, y| match (y, x) {
        (0, 0 | 7) => [1., 0., 0.],
        (0, 3 | 4) => [0., 1., 0.],
        (5, 0 | 7) => [0., 0., 1.],
        (5, 3 | 4) => [1., 1., 0.],
        (0 | 5, _) => [0., 1., 1.],
        _ => [1., 0., 1.],
    })
}

fn r57_rolled_pole(north: bool, negative_x: bool) -> Frame {
    let a = std::f32::consts::FRAC_1_SQRT_2;
    let ry = if north { -1. } else { 1. };
    let parity = if negative_x { 1. } else { -1. };
    let right = Vec3::new(-a * parity, 0., -a * ry * parity);
    let up = Vec3::new(-a * parity, 0., a * ry * parity);
    let back = Vec3::new(0., ry, 0.);
    assert!(right.cross(up).dot(back) > 0.9999);
    // Avoid look_at canonicalizing an authored signed zero in the view's back
    // vector. This is still an ordinary finite rigid RH view at the origin.
    let view = Mat4::from_cols([
        right.x, up.x, back.x, 0., right.y, up.y, back.y, 0., right.z, up.z, back.z, 0., 0., 0.,
        0., 1.,
    ]);
    let projection = Mat4::perspective_rh_zo(
        std::f32::consts::FRAC_PI_2,
        SIZE[0] as f32 / SIZE[1] as f32,
        0.1,
        20.,
    )
    .unwrap();
    let mut frame = Frame::new_with_camera(view, projection, Vec3::ZERO);
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    // Independent represented pixel-center ray sign check. Not a sampler
    // result, and no claim about runtime until render targets execute.
    let nx = 2. * (CENTER[0] as f32 + 0.5) / SIZE[0] as f32 - 1.;
    let ny = 1. - 2. * (CENTER[1] as f32 + 0.5) / SIZE[1] as f32;
    let d = right * (nx / projection.elements[0]) + up * (ny / projection.elements[5]) - back;
    assert_eq!(
        d.x.to_bits(),
        if negative_x { (-0_f32).to_bits() } else { 0 }
    );
    assert_eq!(d.z, 0.);
    assert_eq!(d.y, -ry);
    frame
}

fn r57_pole_witnesses() -> [(&'static str, Frame, [f32; 3]); 7] {
    [
        (
            "north-rolled-negative-x",
            r57_rolled_pole(true, true),
            [1., 0., 0.],
        ),
        (
            "south-rolled-negative-x",
            r57_rolled_pole(false, true),
            [0., 0., 1.],
        ),
        (
            "north-rolled-positive-x",
            r57_rolled_pole(true, false),
            [1., 0., 0.],
        ),
        (
            "south-rolled-positive-x",
            r57_rolled_pole(false, false),
            [0., 0., 1.],
        ),
        (
            "north-ordinary",
            default_camera(Vec3::Y, Vec3::Z),
            [1., 0., 0.],
        ),
        (
            "south-ordinary",
            default_camera(-Vec3::Y, Vec3::Z),
            [0., 0., 1.],
        ),
        (
            "equator-nonpole",
            default_camera(Vec3::X, Vec3::Y),
            [1., 0., 1.],
        ),
    ]
}

fn r57_gpu_record(name: &str, image: &RenderedImage) {
    if let Some(dir) = std::env::var_os("TRIA_R57_GPU_EVIDENCE") {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(
            std::path::PathBuf::from(dir).join(format!("{name}.rgba")),
            &image.rgba,
        )
        .unwrap();
    }
}

#[test]
#[ignore = "requires actual Full1 software Vulkan adapter"]
fn r57_gpu_exact_pole_longitude() {
    let mut gpu = gpu(false, 1);
    let map = r57_pole_source();
    let mut failed = 0;
    for (name, frame, rgb) in r57_pole_witnesses() {
        let old = legacy(&mut gpu, &frame, SIZE);
        assert!(old.rgba.as_chunks::<4>().0.iter().all(|&p| p == BLACK));
        let mut control = frame.clone();
        control.clear = [rgb[0], rgb[1], rgb[2], 1.];
        let reference = legacy(&mut gpu, &control, SIZE);
        let expected = srgb(rgb);
        assert!(
            reference
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .all(|&p| p == expected)
        );
        let current = opted(&mut gpu, &frame, &map, 1., SIZE, None);
        stats_eq(&current, &old);
        assert!(frame.pick_pixel(CENTER, SIZE).unwrap().is_none());
        let actual = pixel(&current, CENTER);
        println!(
            "R57_GPU_POLE name={name} expected={expected:?} actual={actual:?} stats_exact=true"
        );
        failed += usize::from(actual != expected);
        r57_gpu_record(&format!("pole-{name}-old"), &old);
        r57_gpu_record(&format!("pole-{name}-reference"), &reference);
        r57_gpu_record(&format!("pole-{name}-target"), &current);
    }
    assert_eq!(failed, 0, "R57 GPU exact-pole longitude visual witnesses");
}

#[test]
#[ignore = "requires actual Full1 software Vulkan adapter"]
fn r57_gpu_neutral_tonemap_background() {
    use tria_render::EnvironmentBackgroundFallback as F;
    use tria_wgpu::GpuEnvironmentBackgroundFallback as G;
    let mut gpu = gpu(false, 1);
    let mut failed = 0;
    for w in r57_tone_witnesses() {
        let (frame, reference_frame) = r57_tone_frames(&w);
        let map = source(2, 2, |_, _| w.hdr);
        let old = legacy(&mut gpu, &frame, SIZE);
        let reference = legacy(&mut gpu, &reference_frame, SIZE);
        let corner = pixel(&reference, [0, 0]);
        let center = pixel(&reference, CENTER);
        assert_transfer(corner, w.ideal);
        assert_transfer(center, w.center_ideal);
        if w.foreground.is_none() {
            assert!(
                reference
                    .rgba
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .all(|&p| p == corner)
            );
        }
        assert_ne!(old.rgba, reference.rgba);
        let (current, status) = gpu
            .render_to_rgba_with_profile(
                &frame,
                SIZE[0],
                SIZE[1],
                NativeRenderProfile {
                    environment_background: Some(EnvironmentBackground {
                        source: &map,
                        intensity: w.intensity,
                    }),
                    ..Default::default()
                },
            )
            .unwrap();
        let applied = match status.environment_background {
            Some(GpuEnvironmentBackgroundStatus::Applied { texture_bytes: 32 }) => true,
            Some(GpuEnvironmentBackgroundStatus::LegacyFallback(G::Profile(
                F::UnsupportedPost,
            ))) => {
                assert_eq!(current.rgba, old.rgba);
                false
            }
            other => panic!("unexpected R57 GPU background status {other:?}"),
        };
        assert_eq!(status.screen_refraction, None);
        stats_eq(&current, &old);
        assert!(frame.pick_pixel([0, 0], SIZE).unwrap().is_none());
        if w.foreground.is_none() {
            assert!(frame.pick_pixel(CENTER, SIZE).unwrap().is_none());
        }
        let diff = current
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(reference.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count();
        println!(
            "R57_GPU_TONE name={} mode={:?} exposure={} applied={applied} diff={diff} corner={:?} reference={corner:?} center={:?} center_reference={center:?} stats_exact=true",
            w.name,
            w.mode,
            w.exposure,
            pixel(&current, [0, 0]),
            pixel(&current, CENTER)
        );
        failed += usize::from(!applied || diff != 0);
        for (label, image) in [
            ("old", &old),
            ("reference", &reference),
            ("target", &current),
        ] {
            r57_gpu_record(&format!("tone-{}-{label}", w.name), image);
        }
    }
    assert_eq!(
        failed, 0,
        "R57 GPU neutral tone-map background visual witnesses"
    );
}

// R57 bounded admission rows: preserve the pre-exposure limit, also check
// exposed radiance after storage rounding, and reject ambiguous Reinhard.
fn r57_guard_frames() -> Vec<(
    &'static str,
    Frame,
    EnvironmentMap,
    f32,
    tria_render::EnvironmentBackgroundFallback,
)> {
    use tria_render::EnvironmentBackgroundFallback as F;
    let base = default_camera(-Vec3::Z, Vec3::Y);
    let mut cases = Vec::new();
    for (name, bits) in [
        ("reinhard-near-below", 1_f32.to_bits() - 1),
        ("reinhard-near-above", 1_f32.to_bits() + 1),
    ] {
        let mut frame = base.clone();
        frame.post_process.tone_map = ToneMapMode::Reinhard;
        frame.post_process.exposure = f32::from_bits(bits);
        cases.push((
            name,
            frame,
            source(2, 2, |_, _| [4., 2., 0.5]),
            0.5,
            F::UnsupportedPost,
        ));
    }
    for (name, max, intensity, exposure) in [
        ("before-exposure-overflow", 65504., 2., 0.25),
        ("after-exposure-overflow", 65504., 1., 2.),
        // First half-round upper * exposure still fits, but a second
        // conservative scene-target half step does not. A conservative
        // refusal, not a claim that this exact source physically overflows.
        ("second-half-bound", 32752., 1., 1.997),
    ] {
        let mut frame = base.clone();
        frame.post_process.tone_map = ToneMapMode::Aces;
        frame.post_process.exposure = exposure;
        cases.push((
            name,
            frame,
            source(1, 1, |_, _| [max, 0., 0.]),
            intensity,
            F::RadianceRange,
        ));
    }
    cases
}

#[test]
#[ignore = "requires actual Full1 software Vulkan adapter"]
fn r57_gpu_exposure_guards_and_independent_glass() {
    use tria_wgpu::{GpuEnvironmentBackgroundFallback as G, GpuScreenRefractionFallback};
    let mut gpu = gpu(false, 1);
    for (name, frame, map, intensity, reason) in r57_guard_frames() {
        let old = legacy(&mut gpu, &frame, SIZE);
        let (actual, status) = gpu
            .render_to_rgba_with_profile(
                &frame,
                SIZE[0],
                SIZE[1],
                NativeRenderProfile {
                    environment_background: Some(EnvironmentBackground {
                        source: &map,
                        intensity,
                    }),
                    ..Default::default()
                },
            )
            .unwrap();
        assert_eq!(
            status.environment_background,
            Some(GpuEnvironmentBackgroundStatus::LegacyFallback(G::Profile(
                reason
            )))
        );
        assert_eq!(status.screen_refraction, None);
        assert_eq!(actual.rgba, old.rgba);
        stats_eq(&actual, &old);
        println!("R57_GPU_GUARD name={name} reason={reason:?} exact=true");
    }
    let mut frame = default_camera(-Vec3::Z, Vec3::Y);
    frame.post_process.exposure = 2.;
    let black = source(1, 1, |_, _| [0.; 3]);
    let old = legacy(&mut gpu, &frame, SIZE);
    let zero = opted(&mut gpu, &frame, &black, f32::MAX, SIZE, None);
    assert_eq!(zero.rgba, old.rgba);
    stats_eq(&zero, &old);
    let (mut frame, map, size, _) = glass_case(1.5);
    frame.post_process.tone_map = ToneMapMode::Aces;
    frame.post_process.exposure = 2.;
    let background_only = opted(&mut gpu, &frame, &map, 1., size, None);
    let (both, status) = gpu
        .render_to_rgba_with_profile(
            &frame,
            size[0],
            size[1],
            NativeRenderProfile {
                environment_background: Some(EnvironmentBackground {
                    source: &map,
                    intensity: 1.,
                }),
                screen_refraction: Some(ScreenRefractionSettings { ray_length: 2. }),
            },
        )
        .unwrap();
    assert_eq!(
        status.environment_background,
        Some(GpuEnvironmentBackgroundStatus::Applied {
            texture_bytes: 65536
        })
    );
    assert_eq!(
        status.screen_refraction,
        Some(GpuScreenRefractionStatus::LegacyFallback(
            GpuScreenRefractionFallback::Profile(
                tria_render::ScreenRefractionFallback::UnsupportedPost
            )
        ))
    );
    assert_eq!(both.rgba, background_only.rgba);
    stats_eq(&both, &background_only);
    println!(
        "R57_GPU_INDEPENDENT zero_hdr_exact=true background_applied=true glass_unsupported_post_exact=true"
    );
}
