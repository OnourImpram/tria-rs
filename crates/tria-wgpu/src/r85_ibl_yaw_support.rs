//! R85 frozen native GPU IBL yaw support. Nothing in this module is product code.
use super::{GpuError, Options, RenderTier, Renderer, Stats};
use crate::wgpu;
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, EnvironmentMap, Frame, IblData, Material, NodeShadows, ToneMapMode,
};
use tria_scene::{Node, Scene};

pub(super) const SIZE: u32 = 64;
const BYTES: usize = (SIZE * SIZE * 4) as usize;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];
pub(super) const SENTINEL: [u8; 4] = [17, 83, 149, 211];
pub(super) const ABORT: &str = "R85 injected abort after IBL queue writes";
#[derive(Clone, Copy)]
pub(super) struct Mode {
    pub(super) name: &'static str,
    samples: u32,
    tier1: bool,
}
pub(super) const FULL: [Mode; 2] = [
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
pub(super) const TIER1: Mode = Mode {
    name: "tier1",
    samples: 1,
    tier1: true,
};
#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum Angle {
    Zero,
    NegativeZero,
    Plus45,
    Minus45,
    Plus90,
    Minus90,
    Plus180,
    Minus180,
}
impl Angle {
    pub(super) fn value(self) -> f32 {
        use std::f32::consts::{FRAC_PI_2, FRAC_PI_4, PI};
        match self {
            Self::Zero => 0.,
            Self::NegativeZero => -0.,
            Self::Plus45 => FRAC_PI_4,
            Self::Minus45 => -FRAC_PI_4,
            Self::Plus90 => FRAC_PI_2,
            Self::Minus90 => -FRAC_PI_2,
            Self::Plus180 => PI,
            Self::Minus180 => -PI,
        }
    }
    pub(super) fn name(self) -> &'static str {
        match self {
            Self::Zero => "zero",
            Self::NegativeZero => "negative-zero",
            Self::Plus45 => "plus45",
            Self::Minus45 => "minus45",
            Self::Plus90 => "plus90",
            Self::Minus90 => "minus90",
            Self::Plus180 => "plus180",
            Self::Minus180 => "minus180",
        }
    }
    fn vector(self) -> (f64, f64) {
        // Independent authored coefficients, not trigonometry from the product.
        match self {
            Self::Zero | Self::NegativeZero => (1., 0.),
            Self::Plus45 => (
                std::f64::consts::FRAC_1_SQRT_2,
                std::f64::consts::FRAC_1_SQRT_2,
            ),
            Self::Minus45 => (
                std::f64::consts::FRAC_1_SQRT_2,
                -std::f64::consts::FRAC_1_SQRT_2,
            ),
            Self::Plus90 => (0., 1.),
            Self::Minus90 => (0., -1.),
            Self::Plus180 | Self::Minus180 => (-1., 0.),
        }
    }
    fn rotation(self) -> Mat4 {
        assert!(!matches!(self, Self::Plus45 | Self::Minus45));
        let (c, s) = self.vector();
        let (c, s) = (c as f32, s as f32);
        Mat4::from_cols([c, 0., s, 0., 0., 1., 0., 0., -s, 0., c, 0., 0., 0., 0., 1.])
    }
}
const ANGLES: [Angle; 8] = [
    Angle::Zero,
    Angle::NegativeZero,
    Angle::Plus45,
    Angle::Minus45,
    Angle::Plus90,
    Angle::Minus90,
    Angle::Plus180,
    Angle::Minus180,
];
const CARDINALS: [Angle; 6] = [
    Angle::Zero,
    Angle::NegativeZero,
    Angle::Plus90,
    Angle::Minus90,
    Angle::Plus180,
    Angle::Minus180,
];
#[derive(Clone, Copy)]
pub(super) enum Chart {
    Diffuse,
    Specular,
    Direct,
}
impl Chart {
    fn name(self) -> &'static str {
        match self {
            Self::Diffuse => "diffuse",
            Self::Specular => "specular",
            Self::Direct => "direct",
        }
    }
}
pub(super) fn environment(shift: usize) -> IblData {
    // Four nonuniform longitude plateaus. u=0 +X red, 1/4 +Z green,
    // 1/2 -X blue and 3/4 -Z yellow (with source shift rotating palette).
    const PALETTE: [[f32; 3]; 4] = [
        [0.75, 0.0625, 0.0625],
        [0.0625, 0.75, 0.0625],
        [0.0625, 0.0625, 0.75],
        [0.5, 0.5, 0.0625],
    ];
    let mut bytes = Vec::new();
    for _y in 0..16 {
        for x in 0..32 {
            bytes.extend(PALETTE[((x + 4) / 8 + shift) % 4]);
        }
    }
    let mut ibl = IblData::from_equirectangular_hdr(32, 16, bytes, 1.).unwrap();
    // Independently authored SH, not inferred from the prefiltered source.
    let sh = &mut ibl.sh9.sh_coefficients;
    *sh = [[0.; 3]; 9];
    sh[0] = [0.625; 3];
    sh[1] = [0.125, 0., -0.125];
    sh[2] = [0.25, -0.25, 0.];
    sh[3] = [-0.25, 0.125, 0.25];
    // Different finite value intentionally: GPU uses the outer IblData intensity.
    ibl.sh9.intensity = 0.5;
    ibl
}
pub(super) fn reference_ibl(source: &IblData, angle: Angle) -> IblData {
    let mut env = source.clone();
    let (c, s) = angle.vector();
    let original = source.sh9.sh_coefficients;
    env.sh9.sh_coefficients[3] = std::array::from_fn(|k| {
        (c * f64::from(original[3][k]) + s * f64::from(original[2][k])) as f32
    });
    env.sh9.sh_coefficients[2] = std::array::from_fn(|k| {
        (c * f64::from(original[2][k]) - s * f64::from(original[3][k])) as f32
    });
    env
}
fn projection() -> Mat4 {
    Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap()
}
fn rectangle(
    f: &mut Frame,
    [x0, y0, x1, y1]: [u32; 4],
    n: Vec3,
    mat: Material,
    model: Mat4,
    hidden: bool,
) {
    let mesh = MeshData::from_vertices(
        [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]
            .into_iter()
            .map(|(x, y)| Vertex {
                position: Vec3::new(x as f32 / 32. - 1., 1. - y as f32 / 32., -2.),
                normal: n,
                uv: [0.; 2],
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let node = Scene::new()
        .add_root(Node::new("R85 independent chart"))
        .unwrap();
    let draw = Draw::new(node, Arc::new(mesh), Arc::new(mat), model)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        });
    f.draws.push(if hidden {
        draw.with_layer_mask(0)
    } else {
        draw
    });
}
pub(super) fn frame(source: &IblData, chart: Chart, reference: Angle) -> Frame {
    let model = if matches!(chart, Chart::Specular) {
        reference.rotation()
    } else {
        Mat4::IDENTITY
    };
    // The exact signed permutation rotates the entire ordinary scene and
    // inverse camera. Screen coverage, view angle and BRDF remain fixed;
    // only the world-space cube lookup changes. No product yaw API here.
    let view = if matches!(chart, Chart::Specular) {
        model.transpose()
    } else {
        Mat4::IDENTITY
    };
    let mut f = Frame::new_with_camera(view, projection(), Vec3::ZERO);
    f.clear = [0., 0., 0., 1.];
    f.sun.color = [0.; 3];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f.environment = Some(match chart {
        Chart::Diffuse => reference_ibl(source, reference),
        Chart::Specular => source.clone(),
        Chart::Direct => {
            let mut no_ibl = source.clone();
            no_ibl.intensity = 0.;
            f.lights.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color: [0., 0., 0.5],
                intensity: 1.,
            });
            no_ibl
        }
    });
    let diffuse = Material {
        base_color: [0.5, 0.5, 0.5, 1.],
        roughness: 0.75,
        specular: 0.,
        ..Default::default()
    };
    let badge = Material {
        base_color: [1., 0., 1., 1.],
        unlit: true,
        ..Default::default()
    };
    if matches!(chart, Chart::Specular) {
        let metal = Material {
            base_color: [0.5, 0.5, 0.5, 1.],
            metallic: 1.,
            roughness: 0.045,
            ..Default::default()
        };
        rectangle(&mut f, [8, 8, 28, 56], Vec3::Z, metal.clone(), model, false);
        rectangle(
            &mut f,
            [36, 8, 56, 56],
            Vec3::Z,
            Material {
                roughness: 0.65,
                ..metal
            },
            model,
            false,
        );
    } else {
        rectangle(
            &mut f,
            [8, 8, 24, 24],
            Vec3::Z,
            diffuse.clone(),
            model,
            false,
        );
        rectangle(
            &mut f,
            [40, 8, 56, 24],
            Vec3::X,
            diffuse.clone(),
            model,
            false,
        );
        rectangle(&mut f, [8, 40, 24, 56], Vec3::Y, diffuse, model, false);
        rectangle(
            &mut f,
            [40, 40, 56, 56],
            Vec3::Z,
            badge.clone(),
            model,
            false,
        );
    }
    rectangle(&mut f, [0, 0, 64, 64], Vec3::Z, badge, model, true);
    f
}
pub(super) fn renderer(mode: Mode, role: &str) -> Renderer {
    let mut r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: mode.tier1,
        sample_count: mode.samples,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(
        r.tier(),
        if mode.tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), mode.samples);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), wgpu::TextureFormat::Rgba8UnormSrgb);
    let a = r.adapter_info();
    if std::env::var_os("TRIA_R85_GPU_IBL_EVIDENCE").is_some() {
        assert_eq!(a.backend, wgpu::Backend::Vulkan);
        assert_eq!(a.device_type, wgpu::DeviceType::Cpu);
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R85_ADAPTER mode={} role={role} info={a:?}", mode.name);
    r.ibl.r85_uploads.clear();
    r
}
fn extent() -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: SIZE,
        height: SIZE,
        depth_or_array_layers: 1,
    }
}
pub(super) fn target(r: &Renderer, render: bool, format: wgpu::TextureFormat) -> wgpu::Texture {
    let mut usage = wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::COPY_DST;
    if render {
        usage |= wgpu::TextureUsages::RENDER_ATTACHMENT;
    }
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R85 caller-owned exact target"),
        size: extent(),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage,
        view_formats: &[],
    })
}
pub(super) fn seed(r: &Renderer, t: &wgpu::Texture) {
    r.queue().write_texture(
        t.as_image_copy(),
        &SENTINEL.repeat((SIZE * SIZE) as usize),
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(SIZE * 4),
            rows_per_image: Some(SIZE),
        },
        extent(),
    );
}
pub(super) fn read(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let staging = r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R85 full RGBA"),
        size: BYTES as u64,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    encoder.copy_texture_to_buffer(
        t.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &staging,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(SIZE * 4),
                rows_per_image: Some(SIZE),
            },
        },
        extent(),
    );
    r.queue().submit([encoder.finish()]);
    let slice = staging.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.try_recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let bytes = slice.get_mapped_range().to_vec();
    staging.unmap();
    assert_eq!(bytes.len(), BYTES);
    bytes
}
pub(super) fn record(mode: Mode, name: &str, role: &str, bytes: &[u8]) {
    assert_eq!(bytes.len(), BYTES);
    if let Some(dir) = std::env::var_os("TRIA_R85_GPU_IBL_EVIDENCE") {
        let dir = PathBuf::from(dir).join(mode.name);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{name}-{role}.rgba"));
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}
pub(super) fn upload_trace(r: &mut Renderer, expected: usize) {
    let rows = std::mem::take(&mut r.ibl.r85_uploads);
    println!("R85_UPLOAD_TRACE expected={expected} actual={rows:?}");
    assert_eq!(rows.len(), expected);
    if expected != 0 {
        assert_eq!(
            rows,
            vec![
                (0, 64, 196608),
                (1, 32, 49152),
                (2, 16, 12288),
                (3, 8, 3072),
                (4, 4, 768)
            ]
        );
    }
}
fn stats(s: &Stats, chart: Chart) {
    let draws: u32 = if matches!(chart, Chart::Specular) {
        2
    } else {
        4
    };
    assert_eq!(
        (s.color_draws, s.instances, s.triangles, s.shadow_draws),
        (draws, draws, u64::from(draws) * 2, 0)
    );
}
fn pixel(p: &[u8], x: u32, y: u32) -> [u8; 4] {
    let at = ((y * SIZE + x) * 4) as usize;
    p[at..at + 4].try_into().unwrap()
}
fn inside([l, t, r, b]: [u32; 4], x: u32, y: u32) -> bool {
    x >= l && x < r && y >= t && y < b
}
fn analytic(p: &[u8], chart: Chart, angle: Angle, source: &IblData) {
    // Exact whole layout/alpha independent from the ordinary GPU references.
    let rectangles: &[[u32; 4]] = if matches!(chart, Chart::Specular) {
        &[[8, 8, 28, 56], [36, 8, 56, 56]]
    } else {
        &[
            [8, 8, 24, 24],
            [40, 8, 56, 24],
            [8, 40, 24, 56],
            [40, 40, 56, 56],
        ]
    };
    for y in 0..SIZE {
        for x in 0..SIZE {
            let v = pixel(p, x, y);
            assert_eq!(v[3], 255);
            if !rectangles.iter().any(|&rect| inside(rect, x, y)) {
                assert_eq!(v, BLACK, "clear/hidden coverage");
            }
            if !matches!(chart, Chart::Specular) && inside([40, 40, 56, 56], x, y) {
                assert_eq!(v, MAGENTA, "unlit control");
            }
        }
    }
    match chart {
        Chart::Diffuse => {
            // Independently evaluated first-order SH rank for each literal
            // normal. Strict channel relations only where predicted values
            // differ substantially; full raw exact reference remains mandatory.
            let env = reference_ibl(source, angle);
            for (x, y, axis) in [(16, 16, 2), (48, 16, 3), (16, 48, 1)] {
                let actual = pixel(p, x, y);
                let coeff = env.sh9.sh_coefficients;
                let ideal = std::array::from_fn::<_, 3, _>(|c| {
                    0.282095 * f64::from(coeff[0][c]) + 0.488603 * f64::from(coeff[axis][c])
                });
                for a in 0..3 {
                    for b in 0..3 {
                        if ideal[a] > ideal[b] + 0.02 {
                            assert!(
                                actual[a] > actual[b],
                                "SH independently predicted channel rank"
                            );
                        }
                    }
                }
                assert_ne!(actual, BLACK);
            }
        }
        Chart::Specular => {
            // Strong sharp reflectance from the explicitly asymmetric cube.
            let sharp = pixel(p, 18, 32);
            let rough = pixel(p, 46, 32);
            assert_ne!(sharp, BLACK);
            assert_ne!(rough, BLACK);
            let c = match angle {
                Angle::Zero | Angle::NegativeZero => 1,
                Angle::Plus90 => 2,
                Angle::Minus90 => 0,
                Angle::Plus180 | Angle::Minus180 => 0,
                _ => unreachable!(),
            };
            if matches!(angle, Angle::Plus180 | Angle::Minus180) {
                assert!(sharp[0] > sharp[2] && sharp[1] > sharp[2]);
            } else {
                assert!((0..3).all(|k| k == c || sharp[c] > sharp[k]));
            }
        }
        Chart::Direct => {
            let v = pixel(p, 16, 16);
            assert!(v[2] > 0 && v[0] == 0 && v[1] == 0);
        }
    }
}
pub(super) type Capture = fn(&mut Renderer, &Frame, &wgpu::Texture, f32) -> Stats;
pub(super) fn ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, _yaw: f32) -> Stats {
    r.render(f, t).unwrap()
}
pub(super) fn take_frame(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    angle: Angle,
    chart: Chart,
    capture: Capture,
    uploads: usize,
) -> Vec<u8> {
    let s = capture(r, f, t, angle.value());
    stats(&s, chart);
    upload_trace(r, uploads);
    read(r, t)
}
pub(super) fn run_charts(mode: Mode, old: bool, capture: Capture) -> usize {
    let a = environment(0);
    let mut actual = renderer(mode, "chart-request");
    let mut reference = renderer(mode, "chart-reference");
    assert_eq!(actual.adapter_info(), reference.adapter_info());
    let t = target(&actual, true, actual.format());
    let rt = target(&reference, true, reference.format());
    let mut cold_a = true;
    let mut cold_r = true;
    let mut gaps = 0;
    const DIRECT: [Angle; 2] = [Angle::Zero, Angle::Plus90];
    for (chart, angles) in [
        (Chart::Diffuse, ANGLES.as_slice()),
        (Chart::Specular, CARDINALS.as_slice()),
        (Chart::Direct, DIRECT.as_slice()),
    ] {
        for &angle in angles {
            let name = format!("{}-{}", chart.name(), angle.name());
            let original = frame(&a, chart, Angle::Zero);
            let want = frame(&a, chart, angle);
            let baseline = take_frame(
                &mut reference,
                &original,
                &rt,
                Angle::Zero,
                chart,
                ordinary,
                if std::mem::take(&mut cold_r) { 5 } else { 0 },
            );
            let expected = take_frame(&mut reference, &want, &rt, Angle::Zero, chart, ordinary, 0);
            let result = take_frame(
                &mut actual,
                &original,
                &t,
                angle,
                chart,
                capture,
                if std::mem::take(&mut cold_a) { 5 } else { 0 },
            );
            analytic(&baseline, chart, Angle::Zero, &a);
            analytic(&expected, chart, angle, &a);
            let differs = !matches!(angle, Angle::Zero | Angle::NegativeZero)
                && !matches!(chart, Chart::Direct);
            if differs {
                assert_ne!(baseline, expected, "{name}");
                gaps += 1;
            } else {
                assert_eq!(baseline, expected, "{name}");
            }
            assert_eq!(&result, if old { &baseline } else { &expected }, "{name}");
            record(mode, &name, "baseline", &baseline);
            record(mode, &name, "reference", &expected);
            record(mode, &name, "request", &result);
            println!(
                "R85_CHART mode={} name={name} intended_difference={differs} old={old} full=true",
                mode.name
            );
        }
    }
    assert_eq!(gaps, 10);
    println!(
        "R85_CHART_TERMINAL mode={} charts=16 gaps={gaps}",
        mode.name
    );
    gaps
}
pub(super) fn assert_sentinel(r: &Renderer, t: &wgpu::Texture, mode: Mode, name: &str) {
    let raw = read(r, t);
    assert!(raw.as_chunks::<4>().0.iter().all(|p| *p == SENTINEL));
    record(mode, name, "sentinel-after", &raw);
}
pub(super) fn consumed_backend(r: &mut Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R85 actual consumed diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
    upload_trace(r, 0);
}

pub(super) fn cow_source(a: &IblData) -> IblData {
    let mut edited = a.clone();
    let EnvironmentMap::EquirectangularHdr { data, .. } = &mut edited.map else {
        unreachable!()
    };
    let before = data.revision();
    for rgb in data.to_mut().as_chunks_mut::<3>().0 {
        rgb.rotate_left(1);
    }
    assert_ne!(before, data.revision());
    assert_ne!(edited.map, a.map);
    edited
}
pub(super) type Abort = fn(&mut Renderer, &Frame, &wgpu::Texture, f32);
pub(super) type Backend = fn(&mut Renderer, &Frame, &wgpu::Texture, f32);

struct Lifecycle<'a> {
    mode: Mode,
    old: bool,
    actual: &'a mut Renderer,
    reference: &'a mut Renderer,
    t: &'a wgpu::Texture,
    rt: &'a wgpu::Texture,
    capture: Capture,
    reference_map: Option<(u32, u32, u64)>,
}
fn key(env: &IblData) -> (u32, u32, u64) {
    let EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data,
    } = &env.map
    else {
        unreachable!()
    };
    (*width, *height, data.revision())
}
impl Lifecycle<'_> {
    fn proof(
        &mut self,
        name: &str,
        source: &IblData,
        chart: Chart,
        angle: Angle,
        uploads: usize,
        ordinary_only: bool,
    ) -> Vec<u8> {
        let original = frame(source, chart, Angle::Zero);
        let wanted = frame(source, chart, angle);
        let map = key(source);
        let ref_uploads = if self.reference_map == Some(map) {
            0
        } else {
            5
        };
        self.reference_map = Some(map);
        let baseline = take_frame(
            self.reference,
            &original,
            self.rt,
            Angle::Zero,
            chart,
            ordinary,
            ref_uploads,
        );
        let reference = take_frame(
            self.reference,
            &wanted,
            self.rt,
            Angle::Zero,
            chart,
            ordinary,
            0,
        );
        let result = take_frame(
            self.actual,
            &original,
            self.t,
            angle,
            chart,
            if ordinary_only {
                ordinary
            } else {
                self.capture
            },
            uploads,
        );
        let expected = if ordinary_only || self.old {
            &baseline
        } else {
            &reference
        };
        assert_eq!(&result, expected, "{name}");
        record(self.mode, name, "baseline", &baseline);
        record(self.mode, name, "reference", &reference);
        record(self.mode, name, "request", &result);
        println!(
            "R85_LIFECYCLE mode={} name={name} ordinary={ordinary_only} uploads={uploads} full=true",
            self.mode.name
        );
        result
    }
    fn no_ibl(&mut self, source: &IblData) {
        let mut f = frame(source, Chart::Direct, Angle::Zero);
        f.environment = None;
        let baseline = take_frame(
            self.reference,
            &f,
            self.rt,
            Angle::Zero,
            Chart::Direct,
            ordinary,
            0,
        );
        let result = take_frame(
            self.actual,
            &f,
            self.t,
            Angle::Zero,
            Chart::Direct,
            ordinary,
            0,
        );
        assert_eq!(result, baseline);
        assert!(pixel(&result, 16, 16)[2] > 0);
        record(self.mode, "ordinary-no-ibl", "baseline", &baseline);
        record(self.mode, "ordinary-no-ibl", "reference", &baseline);
        record(self.mode, "ordinary-no-ibl", "request", &result);
        println!(
            "R85_LIFECYCLE mode={} name=ordinary-no-ibl ordinary=true uploads=0 full=true",
            self.mode.name
        );
    }
    fn injected_abort(&mut self, name: &str, source: &IblData, abort: Abort) {
        let f = frame(source, Chart::Specular, Angle::Zero);
        seed(self.actual, self.t);
        record(
            self.mode,
            name,
            "sentinel-before",
            &SENTINEL.repeat((SIZE * SIZE) as usize),
        );
        self.actual.ibl.r85_abort_after_upload = true;
        abort(self.actual, &f, self.t, Angle::Plus90.value());
        assert!(!self.actual.ibl.r85_abort_after_upload);
        upload_trace(self.actual, 5);
        assert_sentinel(self.actual, self.t, self.mode, name);
        println!(
            "R85_INJECTED_ABORT mode={} name={name} actual_writes=5 target_unchanged=true actual_fault=false",
            self.mode.name
        );
    }
}
pub(super) fn run_lifecycle(
    mode: Mode,
    old: bool,
    capture: Capture,
    abort: Abort,
    backend: Backend,
) {
    use Angle::{Plus45, Plus90, Zero};
    let a = environment(0);
    let b = environment(1);
    let changed = cow_source(&a);
    let mut reshaped = a.clone();
    let EnvironmentMap::EquirectangularHdr { width, height, .. } = &mut reshaped.map else {
        unreachable!()
    };
    std::mem::swap(width, height);
    assert_ne!(key(&a), key(&reshaped));
    assert_eq!(key(&a).2, key(&reshaped).2);
    assert_ne!(key(&a), key(&b));
    assert_ne!(key(&a), key(&changed));
    let mut sh = a.clone();
    sh.sh9.sh_coefficients[0][0] += 0.5;
    let mut intensity = a.clone();
    intensity.intensity = 0.5;
    assert_eq!(key(&a), key(&sh));
    assert_eq!(key(&a), key(&intensity));
    let mut actual = renderer(mode, "lifecycle-request");
    let mut reference = renderer(mode, "lifecycle-reference");
    assert_eq!(actual.adapter_info(), reference.adapter_info());
    let t = target(&actual, true, actual.format());
    let rt = target(&reference, true, reference.format());
    let mut l = Lifecycle {
        mode,
        old,
        actual: &mut actual,
        reference: &mut reference,
        t: &t,
        rt: &rt,
        capture,
        reference_map: None,
    };
    let cold = l.proof("cold-a", &a, Chart::Specular, Zero, 5, false);
    let angled = l.proof("warm-angle", &a, Chart::Specular, Plus90, 0, false);
    assert_eq!(cold == angled, old);
    let alternate = l.proof("source-b", &b, Chart::Specular, Plus90, 5, false);
    assert_ne!(angled, alternate);
    let resumed = l.proof("resume-a", &a, Chart::Specular, Plus90, 5, false);
    assert_eq!(angled, resumed);
    let edited = l.proof("cow-a", &changed, Chart::Specular, Plus90, 5, false);
    assert_ne!(edited, angled);
    let original = l.proof("resume-snapshot", &a, Chart::Specular, Plus90, 5, false);
    assert_eq!(angled, original);
    l.proof(
        "same-revision-reshape",
        &reshaped,
        Chart::Specular,
        Plus90,
        5,
        false,
    );
    assert_eq!(
        l.proof("resume-shape", &a, Chart::Specular, Plus90, 5, false),
        angled
    );
    l.proof("sh-edit", &sh, Chart::Diffuse, Plus45, 0, false);
    l.proof(
        "intensity-edit",
        &intensity,
        Chart::Diffuse,
        Plus45,
        0,
        false,
    );
    assert_eq!(
        l.proof("ordinary-same", &a, Chart::Specular, Zero, 0, true),
        cold
    );
    l.actual.clear_cache();
    assert_eq!(
        l.proof("after-clear", &a, Chart::Specular, Plus90, 0, false),
        angled
    );
    l.no_ibl(&a);
    assert_eq!(
        l.proof("resume-after-no-ibl", &a, Chart::Specular, Plus90, 0, false),
        angled
    );
    l.proof("ordinary-source-b", &b, Chart::Specular, Zero, 5, true);
    let refresh = if old { 0 } else { 5 };
    assert_eq!(
        l.proof(
            "strict-after-ordinary-upload",
            &b,
            Chart::Specular,
            Plus90,
            refresh,
            false
        ),
        alternate
    );
    assert_eq!(
        l.proof("strict-b-warm", &b, Chart::Specular, Plus90, 0, false),
        alternate
    );

    l.injected_abort("abort-to-a", &a, abort);
    assert_eq!(
        l.proof(
            "retry-aborted-a",
            &a,
            Chart::Specular,
            Plus90,
            refresh,
            false
        ),
        angled
    );
    l.injected_abort("abort-to-b", &b, abort);
    l.proof(
        "ordinary-after-abort",
        &b,
        Chart::Specular,
        Zero,
        refresh,
        true,
    );
    assert_eq!(
        l.proof(
            "strict-after-ordinary-recovery",
            &b,
            Chart::Specular,
            Plus90,
            refresh,
            false
        ),
        alternate
    );
    assert_eq!(
        l.proof("warm-after-abort", &b, Chart::Specular, Plus90, 0, false),
        alternate
    );

    seed(l.actual, l.t);
    record(
        mode,
        "consumed-fault-boundary",
        "sentinel-before",
        &SENTINEL.repeat((SIZE * SIZE) as usize),
    );
    consumed_backend(l.actual);
    if !old {
        let f = frame(&b, Chart::Specular, Zero);
        backend(l.actual, &f, l.t, Plus90.value());
        upload_trace(l.actual, 0);
    }
    assert_sentinel(l.actual, l.t, mode, "consumed-fault-boundary");
    println!(
        "R85_CONSUMED_BACKEND mode={} real_callback=true consumed_once=true strict_attempted={} writes=0 target_unchanged=true",
        mode.name, !old
    );
    assert_eq!(
        l.proof(
            "backend-recovery",
            &b,
            Chart::Specular,
            Plus90,
            refresh,
            false
        ),
        alternate
    );
    assert_eq!(
        l.proof("warm-recovered", &b, Chart::Specular, Plus90, 0, false),
        alternate
    );

    // Fresh independent Renderer/device cannot inherit another owner's proof.
    let mut peer = renderer(mode, "lifecycle-independent-device");
    assert_eq!(peer.adapter_info(), l.actual.adapter_info());
    let pt = target(&peer, true, peer.format());
    let f = frame(&b, Chart::Specular, Zero);
    let peer_raw = take_frame(&mut peer, &f, &pt, Plus90, Chart::Specular, capture, 5);
    assert_eq!(peer_raw, alternate);
    record(mode, "independent-device-cold", "request", &peer_raw);
    println!(
        "R85_DEVICE_PEER mode={} cold_uploads=5 full=true",
        mode.name
    );
    assert_eq!(
        l.proof(
            "original-device-still-warm",
            &b,
            Chart::Specular,
            Plus90,
            0,
            false
        ),
        alternate
    );
    println!(
        "R85_LIFECYCLE_TERMINAL mode={} phase_rows=24 peer=1 injected=2 actual_callback=1",
        mode.name
    );
}

pub(super) fn ordinary_tier1() {
    let mode = TIER1;
    let source = environment(0);
    let mut r = renderer(mode, "tier1-ordinary");
    let t = target(&r, true, r.format());
    let f = frame(&source, Chart::Diffuse, Angle::Zero);
    let raw = take_frame(&mut r, &f, &t, Angle::Zero, Chart::Diffuse, ordinary, 5);
    let warm = take_frame(&mut r, &f, &t, Angle::Zero, Chart::Diffuse, ordinary, 0);
    assert_eq!(raw, warm);
    analytic(&raw, Chart::Diffuse, Angle::Zero, &source);
    record(mode, "ordinary", "cold", &raw);
    record(mode, "ordinary", "warm", &warm);
    println!("R85_TIER1_ORDINARY cold=5 warm=0 exact=true");
}

pub(super) const MAX_SOURCE: f32 = 256.;
pub(super) const MAX_SH_SUM: f32 = 1024.;
pub(super) const MAX_INTENSITY: f32 = 4.;

fn change_map(env: &mut IblData, value: f32) {
    let EnvironmentMap::EquirectangularHdr { data, .. } = &mut env.map else {
        unreachable!()
    };
    data.to_mut()[0] = value;
}
pub(super) fn run_bounds(mode: Mode, old: bool, capture: Capture) {
    let a = environment(0);
    let mut source_bound = a.clone();
    change_map(&mut source_bound, MAX_SOURCE);
    let mut sh_bound = a.clone();
    for c in &mut sh_bound.sh9.sh_coefficients {
        c[0] = 0.;
    }
    sh_bound.sh9.sh_coefficients[0][0] = MAX_SH_SUM;
    let mut outer_bound = a.clone();
    outer_bound.intensity = MAX_INTENSITY;
    let mut actual = renderer(mode, "bounds-request");
    let mut reference = renderer(mode, "bounds-reference");
    assert_eq!(actual.adapter_info(), reference.adapter_info());
    let t = target(&actual, true, actual.format());
    let rt = target(&reference, true, reference.format());
    let mut l = Lifecycle {
        mode,
        old,
        actual: &mut actual,
        reference: &mut reference,
        t: &t,
        rt: &rt,
        capture,
        reference_map: None,
    };
    // Bright authored source and SH limits admitted at zero outer intensity
    // (the direct chart independently proves unchanged geometry/direct light).
    l.proof(
        "source-bound",
        &source_bound,
        Chart::Direct,
        Angle::Zero,
        5,
        false,
    );
    l.proof("sh-bound", &sh_bound, Chart::Direct, Angle::Zero, 5, false);
    l.proof(
        "outer-bound",
        &outer_bound,
        Chart::Diffuse,
        Angle::Zero,
        0,
        false,
    );
    println!(
        "R85_BOUNDS mode={} source=256 sh_abs_sum=1024 outer_intensity=4 accepted=3",
        mode.name
    );
}

#[derive(Clone, Copy, Debug)]
pub(super) enum Denial {
    InvalidYaw,
    UnsupportedTier,
    InvalidSource,
    SourceRange,
    UnsupportedFrame,
    Frame,
    Target,
}
pub(super) type Deny = fn(&mut Renderer, &Frame, &wgpu::Texture, f32, Denial);
fn denial(
    r: &mut Renderer,
    t: &wgpu::Texture,
    mode: Mode,
    name: &str,
    frame: &Frame,
    check: (f32, Denial),
    deny: Option<Deny>,
) {
    let (yaw, expected) = check;
    seed(r, t);
    record(
        mode,
        name,
        "sentinel-before",
        &SENTINEL.repeat((SIZE * SIZE) as usize),
    );
    if let Some(deny) = deny {
        deny(r, frame, t, yaw, expected);
    }
    upload_trace(r, 0);
    assert_sentinel(r, t, mode, name);
    println!(
        "R85_DENIAL mode={} name={name} expected={expected:?} actual_typed={} writes=0 target_unchanged=true",
        mode.name,
        deny.is_some()
    );
}
pub(super) fn run_denials(mode: Mode, deny: Option<Deny>, capture: Capture) {
    use Denial::{
        Frame as BadFrame, InvalidSource, InvalidYaw, SourceRange, Target, UnsupportedFrame,
        UnsupportedTier,
    };
    let source = environment(0);
    let good = frame(&source, Chart::Diffuse, Angle::Zero);
    let mut r = renderer(mode, "denials");
    let t = target(&r, true, r.format());
    if mode.tier1 {
        for (name, yaw) in [
            ("tier1-zero", 0.),
            ("tier1-negative-zero", -0.),
            ("tier1-positive", Angle::Plus90.value()),
        ] {
            denial(&mut r, &t, mode, name, &good, (yaw, UnsupportedTier), deny);
        }
        println!(
            "R85_DENIAL_TERMINAL mode={} attempts=3 typed={}",
            mode.name,
            deny.is_some()
        );
        return;
    }
    let warm_before = take_frame(&mut r, &good, &t, Angle::Zero, Chart::Diffuse, capture, 5);
    record(mode, "before-denials", "request", &warm_before);
    let pi = std::f32::consts::PI;
    let over = f32::from_bits(pi.to_bits() + 1);
    for (name, yaw) in [
        ("yaw-nan", f32::NAN),
        ("yaw-inf", f32::INFINITY),
        ("yaw-negative-inf", f32::NEG_INFINITY),
        ("yaw-nextup", over),
        ("yaw-nextdown", -over),
        ("yaw-periodic-positive", std::f32::consts::TAU),
        ("yaw-periodic-negative", -std::f32::consts::TAU),
    ] {
        denial(&mut r, &t, mode, name, &good, (yaw, InvalidYaw), deny);
    }
    let mut absent = good.clone();
    absent.environment = None;
    denial(
        &mut r,
        &t,
        mode,
        "source-absent-zero",
        &absent,
        (0., InvalidSource),
        deny,
    );
    let mut procedural = good.clone();
    procedural.environment = Some(IblData::procedural_studio(1.));
    denial(
        &mut r,
        &t,
        mode,
        "source-procedural",
        &procedural,
        (0., InvalidSource),
        deny,
    );
    for (name, w, h) in [
        ("shape-zero", 0, 16),
        ("shape-mismatch", 31, 16),
        ("shape-too-large", 65536, 65536),
    ] {
        let mut bad = good.clone();
        let env = bad.environment.as_mut().unwrap();
        let EnvironmentMap::EquirectangularHdr { width, height, .. } = &mut env.map else {
            unreachable!()
        };
        *width = w;
        *height = h;
        denial(&mut r, &t, mode, name, &bad, (0., InvalidSource), deny);
    }
    for (name, value, expected) in [
        ("radiance-negative", -1., InvalidSource),
        ("radiance-nan", f32::NAN, InvalidSource),
        (
            "radiance-nextup-generic-cached",
            f32::from_bits(MAX_SOURCE.to_bits() + 1),
            SourceRange,
        ),
    ] {
        let mut bad = good.clone();
        let env = bad.environment.as_mut().unwrap();
        change_map(env, value);
        if matches!(expected, SourceRange) {
            env.validate().unwrap();
        }
        denial(&mut r, &t, mode, name, &bad, (0., expected), deny);
    }
    for (name, edit) in [
        ("sh-nextup", 0),
        ("sh-sum-nextup", 1),
        ("sh-nan", 2),
        ("intensity-nextup", 3),
        ("intensity-negative", 4),
        ("intensity-inf", 5),
    ] {
        let mut bad = good.clone();
        let env = bad.environment.as_mut().unwrap();
        let expected = match edit {
            0 => {
                for c in &mut env.sh9.sh_coefficients {
                    c[0] = 0.;
                }
                env.sh9.sh_coefficients[0][0] = f32::from_bits(MAX_SH_SUM.to_bits() + 1);
                SourceRange
            }
            1 => {
                for c in &mut env.sh9.sh_coefficients {
                    c[0] = 0.;
                }
                env.sh9.sh_coefficients[0][0] = 512.;
                env.sh9.sh_coefficients[2][0] = -f32::from_bits(512_f32.to_bits() + 2);
                SourceRange
            }
            2 => {
                env.sh9.sh_coefficients[0][0] = f32::NAN;
                InvalidSource
            }
            3 => {
                env.intensity = f32::from_bits(MAX_INTENSITY.to_bits() + 1);
                SourceRange
            }
            4 => {
                env.intensity = -1.;
                InvalidSource
            }
            _ => {
                env.intensity = f32::INFINITY;
                InvalidSource
            }
        };
        denial(&mut r, &t, mode, name, &bad, (0., expected), deny);
    }
    for (name, edit) in [
        ("profile-bloom", 0),
        ("profile-exposure", 1),
        ("mat-blend", 2),
        ("mat-alpha-mask", 3),
        ("mat-clearcoat", 4),
        ("mat-transmission", 5),
        ("mat-anisotropy", 6),
        ("draw-selected", 7),
        ("draw-hidden-selected", 8),
        ("draw-caster", 9),
        ("draw-reflected", 10),
    ] {
        let mut bad = good.clone();
        match edit {
            0 => bad.post_process.bloom_enabled = true,
            1 => bad.post_process.exposure = 2.,
            2 => Arc::make_mut(&mut bad.draws[0].material).blend = true,
            3 => Arc::make_mut(&mut bad.draws[0].material).alpha_cutoff = Some(0.5),
            4 => Arc::make_mut(&mut bad.draws[0].material).clearcoat = 0.5,
            5 => Arc::make_mut(&mut bad.draws[0].material).transmission = 0.5,
            6 => Arc::make_mut(&mut bad.draws[0].material).anisotropy = 0.5,
            7 => bad.draws[0].selected = true,
            8 => bad.draws.last_mut().unwrap().selected = true,
            9 => bad.draws[0].shadows.cast = true,
            _ => bad.draws[0]
                .set_model(Mat4::from_cols([
                    -1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
                ]))
                .unwrap(),
        }
        denial(&mut r, &t, mode, name, &bad, (0., UnsupportedFrame), deny);
    }
    let mut bad = good.clone();
    bad.clear[0] = f32::NAN;
    denial(
        &mut r,
        &t,
        mode,
        "invalid-clear",
        &bad,
        (0., BadFrame),
        deny,
    );
    let linear = target(&r, true, wgpu::TextureFormat::Rgba8Unorm);
    denial(
        &mut r,
        &linear,
        mode,
        "target-linear",
        &good,
        (0., Target),
        deny,
    );
    let no_attachment = target(&r, false, r.format());
    denial(
        &mut r,
        &no_attachment,
        mode,
        "target-no-attachment",
        &good,
        (0., Target),
        deny,
    );
    // A validated same-source healthy frame after all portable denials. The
    // rejected frames may not have poisoned source admission or cube state.
    let raw = take_frame(&mut r, &good, &t, Angle::Zero, Chart::Diffuse, capture, 0);
    assert_eq!(raw, warm_before);
    analytic(&raw, Chart::Diffuse, Angle::Zero, &source);
    record(mode, "after-denials", "request", &raw);
    println!(
        "R85_DENIAL_TERMINAL mode={} attempts=35 typed={}",
        mode.name,
        deny.is_some()
    );
}
