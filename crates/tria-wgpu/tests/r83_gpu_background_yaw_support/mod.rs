//! Independent source-column permutation and full-image reference for a
//! visible panorama yaw. No product rotation, sampler, or GPU shader helper.
use super::{
    GpuEnvironmentBackgroundFallback, GpuEnvironmentBackgroundStatus, Options, RenderTier,
    Renderer, Stats, wgpu,
};
use std::{
    f32::consts::{FRAC_PI_2, FRAC_PI_4, PI},
    path::PathBuf,
    sync::Arc,
};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, EnvironmentBackground, EnvironmentBackgroundFallback, EnvironmentMap,
    Frame, IblData, Material, NativeRenderProfile, NodeShadows, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub const SIZE: u32 = 64;
const WIDTH: u32 = 16;
const HEIGHT: u32 = 8;
const BYTES: usize = (SIZE * SIZE * 4) as usize;
const TEX_BYTES: usize = (WIDTH * HEIGHT * 8) as usize;
type Pixel = [u8; 4];
const BLACK: Pixel = [0, 0, 0, 255];
const RED: Pixel = [255, 0, 0, 255];
const GREEN: Pixel = [0, 255, 0, 255];
const BLUE: Pixel = [0, 0, 255, 255];
const YELLOW: Pixel = [255, 255, 0, 255];
const CYAN: Pixel = [0, 255, 255, 255];
const MAGENTA: Pixel = [255, 0, 255, 255];
const WHITE: Pixel = [255, 255, 255, 255];
const PALETTE: [Pixel; 8] = [RED, GREEN, BLUE, YELLOW, CYAN, MAGENTA, WHITE, BLACK];
const SENTINEL: Pixel = [19, 71, 143, 197];
const NEAR: [u32; 4] = [12, 20, 20, 44];
const FAR: [u32; 4] = [8, 16, 24, 48];
const LIT: [u32; 4] = [40, 16, 56, 48];

#[derive(Clone, Copy)]
pub struct Mode {
    name: &'static str,
    samples: u32,
    tier1: bool,
}
pub const FULL: [Mode; 2] = [
    Mode {
        name: "full1",
        samples: 1,
        tier1: false,
    },
    Mode {
        name: "full4",
        samples: 4,
        tier1: false,
    },
];
pub const TIER1: Mode = Mode {
    name: "tier1",
    samples: 1,
    tier1: true,
};

#[derive(Clone, Copy, Eq, PartialEq)]
enum Camera {
    Forward,
    Seam,
    Offaxis,
    PoleTop,
    PoleBottom,
    Wide,
}
#[derive(Clone, Copy, Eq, PartialEq)]
enum Foreground {
    None,
    Lit,
    IblOnly,
    DirectOnly,
    Dark,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    yaw: f32,
    // Integer authored column permutation for the independent reference.
    // General +/-0.8 rad use the adjacent 45-degree *plateau*, not a claim
    // those angles equal a discrete shift on arbitrary panorama texels.
    shift: i32,
    camera: Camera,
    intensity: f32,
    foreground: Foreground,
    alternate: bool,
    old: Pixel,
    wanted: Pixel,
    upload: u32,
}
const fn chart(name: &'static str, yaw: f32, shift: i32, old: Pixel, wanted: Pixel) -> Case {
    Case {
        name,
        yaw,
        shift,
        camera: Camera::Forward,
        intensity: 1.,
        foreground: Foreground::None,
        alternate: false,
        old,
        wanted,
        upload: 0,
    }
}
const CASES: [Case; 25] = [
    Case {
        upload: 1,
        ..chart("zero", 0., 0, WHITE, WHITE)
    },
    chart("negzero", -0., 0, WHITE, WHITE),
    chart("plus45", FRAC_PI_4, 2, WHITE, BLACK),
    chart("minus45", -FRAC_PI_4, -2, WHITE, MAGENTA),
    chart("plus90", FRAC_PI_2, 4, WHITE, RED),
    chart("minus90", -FRAC_PI_2, -4, WHITE, CYAN),
    chart("plus180", PI, 8, WHITE, BLUE),
    chart("minus180", -PI, -8, WHITE, BLUE),
    chart("general-plus", 0.8, 2, WHITE, BLACK),
    chart("general-minus", -0.8, -2, WHITE, MAGENTA),
    Case {
        camera: Camera::Seam,
        ..chart("seam-plus90", FRAC_PI_2, 4, RED, BLUE)
    },
    Case {
        camera: Camera::Offaxis,
        ..chart("offaxis-minus90", -FRAC_PI_2, -4, BLUE, RED)
    },
    Case {
        camera: Camera::PoleTop,
        ..chart("zenith", FRAC_PI_2, 4, YELLOW, YELLOW)
    },
    Case {
        camera: Camera::PoleBottom,
        ..chart("ground", -FRAC_PI_2, -4, CYAN, CYAN)
    },
    Case {
        intensity: 0.,
        ..chart("zero-intensity", FRAC_PI_4, 2, BLACK, BLACK)
    },
    Case {
        camera: Camera::Wide,
        ..chart("wide-plus90", FRAC_PI_2, 4, WHITE, RED)
    },
    Case {
        camera: Camera::Wide,
        ..chart("wide-minus90", -FRAC_PI_2, -4, WHITE, CYAN)
    },
    Case {
        foreground: Foreground::Lit,
        ..chart("foreground-zero", 0., 0, WHITE, WHITE)
    },
    Case {
        foreground: Foreground::Lit,
        ..chart("foreground-plus90", FRAC_PI_2, 4, WHITE, RED)
    },
    Case {
        foreground: Foreground::Lit,
        ..chart("foreground-minus90", -FRAC_PI_2, -4, WHITE, CYAN)
    },
    Case {
        foreground: Foreground::IblOnly,
        ..chart("foreground-ibl-only", FRAC_PI_2, 4, WHITE, RED)
    },
    Case {
        foreground: Foreground::DirectOnly,
        ..chart("foreground-direct-only", -FRAC_PI_2, -4, WHITE, CYAN)
    },
    Case {
        foreground: Foreground::Dark,
        ..chart("foreground-no-light", FRAC_PI_2, 4, WHITE, RED)
    },
    Case {
        alternate: true,
        upload: 1,
        ..chart("changed-source", 0., 0, RED, RED)
    },
    Case {
        upload: 1,
        ..chart("resume-original", 0., 0, WHITE, WHITE)
    },
];

fn source(shift: i32, alternate: bool) -> EnvironmentMap {
    // u=k/8 samples the pair of equal texels 2*k-1, 2*k. The narrow
    // camera stays strictly inside that plateau, including general +/-0.8.
    // Longitude-independent pole rows retain the defined u=0 convention.
    let mut data = Vec::new();
    for y in 0..HEIGHT {
        for x in 0..WIDTH {
            let k = (((x as i32 + shift + if alternate { 4 } else { 0 }).rem_euclid(WIDTH as i32)
                + 1)
                / 2)
                % 8;
            let p = if y < 2 {
                YELLOW
            } else if y >= 6 {
                CYAN
            } else {
                PALETTE[k as usize]
            };
            data.extend(p[..3].iter().map(|v| f32::from(*v) / 255.));
        }
    }
    EnvironmentMap::EquirectangularHdr {
        width: WIDTH,
        height: HEIGHT,
        data: data.into(),
    }
}
fn rgb(pixel: Pixel) -> [f32; 4] {
    pixel.map(|v| f32::from(v) / 255.)
}
fn projection(f: f32, offaxis: bool) -> Mat4 {
    let mut p = Mat4::from_cols([
        f, 0., 0., 0., 0., f, 0., 0., 0., 0., -1.5, -1., 0., 0., -1.5, 0.,
    ]);
    if offaxis {
        p.elements[8] = 0.125;
        p.elements[9] = -0.125;
    }
    p
}
fn camera(kind: Camera) -> Frame {
    let (forward, up) = match kind {
        Camera::Forward | Camera::Wide => (-Vec3::Z, Vec3::Y),
        Camera::Seam => (Vec3::X, Vec3::Y),
        Camera::Offaxis => (Vec3::Z, Vec3::Y),
        Camera::PoleTop => (Vec3::Y, Vec3::Z),
        Camera::PoleBottom => (-Vec3::Y, Vec3::Z),
    };
    let view = Mat4::look_at_rh(Vec3::ZERO, forward, up).unwrap();
    let mut frame = Frame::new_with_camera(
        view,
        projection(
            if kind == Camera::Wide { 1. } else { 8. },
            kind == Camera::Offaxis,
        ),
        Vec3::ZERO,
    );
    frame.clear = rgb(BLACK);
    frame.sun.color = [0.; 3];
    frame.ambient = [0.; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.csm = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    frame
}
fn rectangle(frame: &mut Frame, [x0, y0, x1, y1]: [u32; 4], depth: f32, mat: Material) {
    // Direct represented x/y projection to integer pixel boundaries, rather
    // than constructing the reference with product projection helpers.
    let mesh = MeshData::from_vertices(
        [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]
            .map(|(x, y)| Vertex {
                position: Vec3::new(
                    (x as f32 / 32. - 1.) * depth / 8.,
                    (1. - y as f32 / 32.) * depth / 8.,
                    -depth,
                ),
                normal: Vec3::Z,
                uv: [0.; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let node = Scene::new()
        .add_root(Node::new("R83 independently fixed foreground"))
        .unwrap();
    frame.draws.push(
        Draw::new(node, Arc::new(mesh), Arc::new(mat), Mat4::IDENTITY)
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}
fn unlit(color: Pixel) -> Material {
    Material {
        base_color: rgb(color),
        unlit: true,
        ..Default::default()
    }
}
fn frame(case: Case, light: &IblData) -> Frame {
    let mut frame = camera(case.camera);
    if case.foreground != Foreground::None {
        // Near first, far second: the old strict depth test must preserve
        // the near rectangle. No panorama modifies normal or lighting data.
        rectangle(&mut frame, NEAR, 1.5, unlit(GREEN));
        rectangle(&mut frame, FAR, 2., unlit(BLUE));
        rectangle(
            &mut frame,
            LIT,
            2.,
            Material {
                base_color: [0.5, 0.5, 0.5, 1.],
                metallic: 0.,
                roughness: 0.75,
                ..Default::default()
            },
        );
        if matches!(case.foreground, Foreground::Lit | Foreground::IblOnly) {
            frame.environment = Some(light.clone());
        }
        if matches!(case.foreground, Foreground::Lit | Foreground::DirectOnly) {
            frame.lights.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color: [0., 0., 0.25],
                intensity: 1.,
            });
        }
    }
    frame
}
fn inside([l, t, r, b]: [u32; 4], x: u32, y: u32) -> bool {
    x >= l && x < r && y >= t && y < b
}
fn pixel(rgba: &[u8], x: u32, y: u32) -> Pixel {
    let at = ((y * SIZE + x) * 4) as usize;
    rgba[at..at + 4].try_into().unwrap()
}
fn all_color(rgba: &[u8], p: Pixel) {
    assert_eq!(rgba.len(), BYTES);
    assert!(rgba.as_chunks::<4>().0.iter().all(|x| *x == p));
}
fn analytic(rgba: &[u8], ordinary: &[u8], case: Case, expected: Pixel) {
    assert_eq!(rgba.len(), BYTES);
    if case.camera == Camera::Wide {
        // Nonconstant panorama and exact endpoint triplet at the center row.
        let (left, right) = if expected == WHITE {
            (MAGENTA, BLACK)
        } else if expected == RED {
            (BLACK, GREEN)
        } else {
            (YELLOW, MAGENTA)
        };
        assert_eq!(pixel(rgba, 0, 32), left);
        assert_eq!(pixel(rgba, 32, 32), expected);
        assert_eq!(pixel(rgba, 63, 32), right);
        assert!(rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
        return;
    }
    // For each narrow chart every background pixel is inside a literal
    // constant swatch. Foreground region identity is checked independently
    // of the shifted reference, against the full ordinary render.
    for y in 0..SIZE {
        for x in 0..SIZE {
            let want = if case.foreground == Foreground::None {
                expected
            } else if inside(NEAR, x, y) {
                GREEN
            } else if inside(FAR, x, y) {
                BLUE
            } else if inside(LIT, x, y) {
                pixel(ordinary, x, y)
            } else {
                expected
            };
            assert_eq!(pixel(rgba, x, y), want, "{} x={x} y={y}", case.name);
            if case.foreground != Foreground::None && (inside(NEAR, x, y) || inside(FAR, x, y)) {
                assert_eq!(pixel(ordinary, x, y), want);
            }
        }
    }
    if matches!(
        case.foreground,
        Foreground::Lit | Foreground::IblOnly | Foreground::DirectOnly
    ) {
        let p = pixel(ordinary, 48, 32);
        assert_ne!(p, BLACK);
        assert_ne!(p, WHITE);
        assert_eq!(p[3], 255);
    }
    if case.foreground == Foreground::Dark {
        assert_eq!(pixel(ordinary, 48, 32), BLACK);
    }
}

fn start(mode: Mode, role: &str) -> Renderer {
    let gpu = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: mode.tier1,
        sample_count: mode.samples,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(
        gpu.tier(),
        if mode.tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(gpu.sample_count(), mode.samples);
    assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(gpu.format(), wgpu::TextureFormat::Rgba8UnormSrgb);
    let a = gpu.adapter_info();
    if std::env::var_os("TRIA_R83_GPU_YAW_EVIDENCE").is_some() {
        assert_eq!(a.backend, wgpu::Backend::Vulkan);
        assert_eq!(a.device_type, wgpu::DeviceType::Cpu);
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R83_ADAPTER mode={} role={role} info={a:?}", mode.name);
    gpu
}
fn size() -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: SIZE,
        height: SIZE,
        depth_or_array_layers: 1,
    }
}
fn target(gpu: &Renderer, format: wgpu::TextureFormat, render: bool) -> wgpu::Texture {
    let mut usage = wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::COPY_DST;
    if render {
        usage |= wgpu::TextureUsages::RENDER_ATTACHMENT;
    }
    gpu.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R83 full raw witness"),
        size: size(),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage,
        view_formats: &[],
    })
}
fn seed(gpu: &Renderer, target: &wgpu::Texture) {
    gpu.queue().write_texture(
        target.as_image_copy(),
        &SENTINEL.repeat((SIZE * SIZE) as usize),
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(SIZE * 4),
            rows_per_image: Some(SIZE),
        },
        size(),
    );
}
fn read(gpu: &Renderer, target: &wgpu::Texture) -> Vec<u8> {
    let staging = gpu.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R83 complete RGBA"),
        size: BYTES as u64,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = gpu
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    encoder.copy_texture_to_buffer(
        target.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &staging,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(SIZE * 4),
                rows_per_image: Some(SIZE),
            },
        },
        size(),
    );
    gpu.queue().submit([encoder.finish()]);
    let slice = staging.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |v| {
        tx.send(v).unwrap();
    });
    let _ = gpu.device().poll(wgpu::Maintain::Wait);
    rx.try_recv().unwrap().unwrap();
    gpu.check_errors().unwrap();
    let bytes = slice.get_mapped_range().to_vec();
    staging.unmap();
    assert_eq!(bytes.len(), BYTES);
    bytes
}
fn record(mode: Mode, name: &str, role: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R83_GPU_YAW_EVIDENCE") {
        let dir = PathBuf::from(dir).join(mode.name);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{name}-{role}.rgba"));
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}
fn bg(map: &EnvironmentMap, intensity: f32) -> EnvironmentBackground<'_> {
    EnvironmentBackground {
        source: map,
        intensity,
    }
}
fn legacy(
    gpu: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    request: EnvironmentBackground<'_>,
) -> (Stats, GpuEnvironmentBackgroundStatus) {
    let (stats, status) = gpu
        .render_with_profile(
            frame,
            target,
            NativeRenderProfile {
                environment_background: Some(request),
                screen_refraction: None,
            },
        )
        .unwrap();
    assert_eq!(status.screen_refraction, None);
    (stats, status.environment_background.unwrap())
}
// The old integration target alone invokes the explicit legacy capture.
#[allow(dead_code)]
pub fn legacy_capture(
    gpu: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    request: EnvironmentBackground<'_>,
    _yaw: f32,
) -> (Stats, Option<(u32, u32)>) {
    let (stats, status) = legacy(gpu, frame, target, request);
    assert_eq!(
        status,
        GpuEnvironmentBackgroundStatus::Applied {
            texture_bytes: TEX_BYTES
        }
    );
    (stats, None)
}
fn submission(stats: &Stats) -> (u32, u32, u64, u32) {
    (
        stats.color_draws,
        stats.instances,
        stats.triangles,
        stats.shadow_draws,
    )
}
pub type Capture = fn(
    &mut Renderer,
    &Frame,
    &wgpu::Texture,
    EnvironmentBackground<'_>,
    f32,
) -> (Stats, Option<(u32, u32)>);
pub type Deny = fn(&mut Renderer, &Frame, &wgpu::Texture, EnvironmentBackground<'_>, f32, Denial);

pub fn run_full(mode: Mode, old: bool, capture: Capture) {
    let mut gpu = start(mode, "actual");
    let mut reference = start(mode, "reference");
    assert_eq!(gpu.adapter_info(), reference.adapter_info());
    let t = target(&gpu, gpu.format(), true);
    let rt = target(&reference, reference.format(), true);
    let a = source(0, false);
    let b = source(0, true);
    // Separate asymmetric authored HDR IBL (different source ID and chart).
    // Its positive color and direct-fill controls must remain fixed by yaw.
    let data = (0..32)
        .flat_map(|i| {
            if i % 8 < 4 {
                [0.25, 0.125, 0.0625]
            } else {
                [0.0625, 0.25, 0.125]
            }
        })
        .collect();
    let light = IblData::from_equirectangular_hdr(8, 4, data, 1.).unwrap();
    let mut changed = 0;
    let mut lit = None;
    // Check all actual complete buffers before evaluating the one intended
    // old-red terminal assertion (exact 17 misses per full mode).
    for case in CASES {
        let frame = frame(case, &light);
        let ordinary_st = reference.render(&frame, &rt).unwrap();
        let ordinary = read(&reference, &rt);
        let original = if case.alternate { &b } else { &a };
        let shifted = source(case.shift, case.alternate);
        let (ref_st, ref_status) =
            legacy(&mut reference, &frame, &rt, bg(&shifted, case.intensity));
        assert_eq!(
            ref_status,
            GpuEnvironmentBackgroundStatus::Applied {
                texture_bytes: TEX_BYTES
            }
        );
        let expect = read(&reference, &rt);
        analytic(&expect, &ordinary, case, case.wanted);
        let (st, trace) = capture(&mut gpu, &frame, &t, bg(original, case.intensity), case.yaw);
        let actual = read(&gpu, &t);
        analytic(
            &actual,
            &ordinary,
            case,
            if old { case.old } else { case.wanted },
        );
        let expected_stats = if case.foreground == Foreground::None {
            (0, 0, 0, 0)
        } else {
            (3, 3, 6, 0)
        };
        assert_eq!(submission(&st), submission(&ref_st));
        assert_eq!(submission(&st), submission(&ordinary_st));
        // Actual ordinary dynamic grouping can coalesce identical mesh keys;
        // these three independently allocated mesh objects are distinct.
        assert_eq!(submission(&st), expected_stats);
        assert_eq!(trace, if old { None } else { Some((case.upload, 1)) });
        let diff = actual != expect;
        assert_eq!(diff, old && case.old != case.wanted);
        changed += usize::from(diff);
        if case.name == "foreground-zero" {
            lit = Some(ordinary.clone());
        }
        if matches!(case.name, "foreground-plus90" | "foreground-minus90") {
            assert_eq!(lit.as_ref().unwrap(), &ordinary);
        }
        if matches!(
            case.name,
            "foreground-ibl-only" | "foreground-direct-only" | "foreground-no-light"
        ) {
            assert_ne!(lit.as_ref().unwrap(), &ordinary);
        }
        println!(
            "R83_CASE mode={} name={} changed={} trace={trace:?} stats={:?} old={} ",
            mode.name,
            case.name,
            u8::from(diff),
            submission(&st),
            u8::from(old)
        );
        record(mode, case.name, "actual", &actual);
        record(mode, case.name, "reference", &expect);
        record(mode, case.name, "ordinary", &ordinary);
    }
    let clear = camera(Camera::Forward);
    gpu.render(&clear, &t).unwrap();
    let ordinary = read(&gpu, &t);
    all_color(&ordinary, BLACK);
    record(mode, "ordinary-clear", "actual", &ordinary);
    let (st, trace) = capture(&mut gpu, &clear, &t, bg(&a, 1.), 0.);
    let recovery = read(&gpu, &t);
    all_color(&recovery, WHITE);
    assert_eq!(submission(&st), (0, 0, 0, 0));
    assert_eq!(trace, if old { None } else { Some((1, 1)) });
    record(mode, "recovery", "actual", &recovery);
    println!(
        "R83_FULL mode={} changes={changed} rows=25 recovery={trace:?}",
        mode.name
    );
    assert_eq!(changed, if old { 17 } else { 0 });
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Denial {
    InvalidYaw,
    Background(GpuEnvironmentBackgroundFallback),
    Target,
}
#[allow(clippy::too_many_arguments)] // Single exact denial record, no shared mutable request state.
fn denied(
    mode: Mode,
    gpu: &mut Renderer,
    old: bool,
    call: Option<Deny>,
    name: &str,
    frame: &Frame,
    target: &wgpu::Texture,
    request: EnvironmentBackground<'_>,
    yaw: f32,
    reason: Denial,
) {
    seed(gpu, target);
    let before = read(gpu, target);
    all_color(&before, SENTINEL);
    if let Some(f) = call {
        f(gpu, frame, target, request, yaw, reason);
    }
    let after = read(gpu, target);
    assert_eq!(before, after);
    record(mode, name, "before", &before);
    record(mode, name, "after", &after);
    assert_eq!(call.is_none(), old);
    println!(
        "R83_DENIAL mode={} name={name} attempted={} reason={reason:?}",
        mode.name,
        u8::from(!old)
    );
}

pub fn run_denials(mode: Mode, old: bool, call: Option<Deny>) {
    use Denial::{Background, InvalidYaw, Target};
    use EnvironmentBackgroundFallback as F;
    use GpuEnvironmentBackgroundFallback as G;
    let mut gpu = start(mode, "denials");
    let normal = target(&gpu, gpu.format(), true);
    let wrong = target(&gpu, wgpu::TextureFormat::Rgba8Unorm, true);
    let no_attachment = target(&gpu, gpu.format(), false);
    let base = camera(Camera::Forward);
    let valid = source(0, false);
    if mode.tier1 {
        // The existing explicit background intentionally retains its clear
        // and reports a typed fallback; the new call must reject atomically.
        let mut visible = base.clone();
        visible.clear = rgb(GREEN);
        gpu.render(&visible, &normal).unwrap();
        let ordinary = read(&gpu, &normal);
        let (_, status) = legacy(&mut gpu, &visible, &normal, bg(&valid, 1.));
        assert_eq!(
            status,
            GpuEnvironmentBackgroundStatus::LegacyFallback(G::UnsupportedTier)
        );
        let fallback = read(&gpu, &normal);
        assert_eq!(ordinary, fallback);
        all_color(&fallback, GREEN);
        record(mode, "ordinary", "actual", &ordinary);
        record(mode, "legacy-fallback", "actual", &fallback);
        denied(
            mode,
            &mut gpu,
            old,
            call,
            "unsupported-tier",
            &base,
            &normal,
            bg(&valid, 1.),
            FRAC_PI_2,
            Background(G::UnsupportedTier),
        );
        return;
    }
    let malformed = EnvironmentMap::EquirectangularHdr {
        width: 2,
        height: 2,
        data: vec![1.].into(),
    };
    let radiance = EnvironmentMap::EquirectangularHdr {
        width: 1,
        height: 1,
        data: vec![f32::NAN, 0., 0.].into(),
    };
    let procedural = IblData::procedural_studio(1.).map;
    let mut jitter = base.clone();
    jitter.apply_subpixel_jitter([0.01, 0.]).unwrap();
    let mut ortho = Frame::new_with_camera(
        Mat4::IDENTITY,
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap(),
        Vec3::ZERO,
    );
    ortho.post_process.tone_map = ToneMapMode::Linear;
    let mut combined = Frame::new(base.view_projection, base.eye);
    combined.post_process.tone_map = ToneMapMode::Linear;
    let mut bloom = base.clone();
    bloom.post_process.bloom_enabled = true;
    let mut alpha = base.clone();
    alpha.clear[3] = 0.5;
    for (name, yaw) in [
        ("nan-yaw", f32::NAN),
        ("infinite-yaw", f32::INFINITY),
        ("negative-infinite-yaw", f32::NEG_INFINITY),
        ("too-positive", f32::from_bits(PI.to_bits() + 1)),
        ("too-negative", -f32::from_bits(PI.to_bits() + 1)),
    ] {
        denied(
            mode,
            &mut gpu,
            old,
            call,
            name,
            &base,
            &normal,
            bg(&valid, 1.),
            yaw,
            InvalidYaw,
        );
    }
    for (name, frame, map, intensity, reason) in [
        (
            "negative-intensity",
            &base,
            &valid,
            -1.,
            F::InvalidIntensity,
        ),
        ("source-shape", &base, &malformed, 1., F::UnsupportedSource),
        ("source-radiance", &base, &radiance, 1., F::RadianceRange),
        ("procedural", &base, &procedural, 1., F::UnsupportedSource),
        ("jitter", &jitter, &valid, 1., F::UnsupportedCamera),
        ("orthographic", &ortho, &valid, 1., F::UnsupportedCamera),
        ("combined", &combined, &valid, 1., F::UnsupportedCamera),
        ("bloom", &bloom, &valid, 1., F::UnsupportedPost),
        ("nonopaque-clear", &alpha, &valid, 1., F::UnsupportedPost),
    ] {
        denied(
            mode,
            &mut gpu,
            old,
            call,
            name,
            frame,
            &normal,
            bg(map, intensity),
            FRAC_PI_2,
            Background(G::Profile(reason)),
        );
    }
    for (name, t) in [
        ("wrong-target-format", &wrong),
        ("target-no-attachment", &no_attachment),
    ] {
        denied(
            mode,
            &mut gpu,
            old,
            call,
            name,
            &base,
            t,
            bg(&valid, 1.),
            FRAC_PI_2,
            Target,
        );
    }
}
