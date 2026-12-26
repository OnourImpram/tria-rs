//! Actual finite world-space point/spot range contract, including ranges below
//! one millimetre and nonpositive values accepted by the existing Frame.
//! Same physical VP, no ambient or shadows; the independent ordinary-radius
//! reference is one saturated green pixel on a fully covered red panel.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClusterGrid, Draw, Frame, Material, NodeShadows, PointLight, SoftwareFramebuffer, SpotLight,
    ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_shadows::extract_perspective_params;
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: usize = 257;
const W: f64 = SIZE as f64;
const NEAR: f32 = 0.1;
const FAR: f32 = 20.0;
const DEPTH: f32 = 2.0;
const TINY: f32 = 1.0 / 2048.0;
const OUTSIDE: f32 = 3.0 / 4096.0;
const INSIDE: f32 = 1.0 / 4096.0;
const REFERENCE: f32 = 0.004;
const FLOOR: f32 = 0.001;

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    range: f32,
    offset: f32,
    jitter: bool,
    lit: bool,
}
const CASES: [Case; 8] = [
    Case {
        name: "zero",
        range: 0.0,
        offset: OUTSIDE,
        jitter: false,
        lit: false,
    },
    Case {
        name: "negative",
        range: -TINY,
        offset: OUTSIDE,
        jitter: false,
        lit: false,
    },
    Case {
        name: "tiny_outside",
        range: TINY,
        offset: OUTSIDE,
        jitter: false,
        lit: false,
    },
    Case {
        name: "tiny_inside",
        range: TINY,
        offset: INSIDE,
        jitter: false,
        lit: true,
    },
    Case {
        name: "floor",
        range: FLOOR,
        offset: OUTSIDE,
        jitter: false,
        lit: true,
    },
    Case {
        name: "normal",
        range: REFERENCE,
        offset: OUTSIDE,
        jitter: false,
        lit: true,
    },
    Case {
        name: "jitter_outside",
        range: TINY,
        offset: OUTSIDE,
        jitter: true,
        lit: false,
    },
    Case {
        name: "jitter_inside",
        range: TINY,
        offset: INSIDE,
        jitter: true,
        lit: true,
    },
];

#[derive(Clone, Copy)]
enum Kind {
    Point,
    Spot,
}
impl Kind {
    fn name(self) -> &'static str {
        match self {
            Self::Point => "point",
            Self::Spot => "spot",
        }
    }
}

fn pixel(c: Case) -> [usize; 2] {
    // Both jitter rows lie safely in an interior stable XY tile.
    [if c.jitter { 120 } else { 128 }, 128]
}

fn shift(c: Case) -> [f64; 2] {
    if c.jitter { [0.125, -0.125] } else { [0.0; 2] }
}

fn projection() -> Mat4 {
    Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, NEAR, FAR).unwrap()
}

fn camera(c: Case) -> Frame {
    let p = projection();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO);
    let s = shift(c);
    f.apply_subpixel_jitter([(2.0 * s[0] / W) as f32, (-2.0 * s[1] / W) as f32])
        .unwrap();
    assert_eq!(f.unjittered_projection_matrix(), p);
    assert_eq!(f.view, Mat4::IDENTITY);
    f
}

fn sample(c: Case) -> Vec3 {
    let pix = pixel(c);
    let s = shift(c);
    let p = projection().elements;
    let x = 2.0 * (pix[0] as f64 + 0.5 - s[0]) / W - 1.0;
    let y = 1.0 - 2.0 * (pix[1] as f64 + 0.5 - s[1]) / W;
    Vec3::new(
        (f64::from(DEPTH) * x / f64::from(p[0])) as f32,
        (f64::from(DEPTH) * y / f64::from(p[5])) as f32,
        -DEPTH,
    )
}

fn point(c: Case, range: f32) -> PointLight {
    let p = sample(c);
    PointLight {
        position: Vec3::new(p.x, p.y, p.z + c.offset),
        color: [0.0, 1.0, 0.0],
        intensity: 30.0,
        range,
    }
}

fn spot(c: Case, range: f32) -> SpotLight {
    let p = point(c, range);
    SpotLight {
        position: p.position,
        direction: -Vec3::Z,
        color: p.color,
        intensity: p.intensity,
        range: p.range,
        inner_angle: 0.55,
        outer_angle: 0.85,
    }
}

fn lights(c: Case, k: Kind, range: f32) -> (Vec<PointLight>, Vec<SpotLight>) {
    match k {
        Kind::Point => (vec![point(c, range)], Vec::new()),
        Kind::Spot => (Vec::new(), vec![spot(c, range)]),
    }
}

fn geometry(c: Case, k: Kind) {
    let p = sample(c);
    let l = point(c, c.range);
    let d = (l.position - p).length();
    // Representable dyadic offsets at z=-2 give strictly interior or exterior
    // distances, well separated from the existing coincident-distance guard.
    assert_eq!(d, c.offset);
    assert!(d > 1e-5 && d < FLOOR);
    assert_eq!(d < c.range && c.range > 0.0, c.lit);
    let a = match k {
        Kind::Point => l.attenuation(d),
        Kind::Spot => spot(c, c.range).attenuation_at(p),
    };
    assert!(a.is_finite());
    assert_eq!(a > 0.0, c.lit);
    if !c.lit {
        assert_eq!(a, 0.0);
    }
    // The old GPU floor predicts positive attenuation for all eight cases.
    // The ordinary-radius reference is positive at exactly the same sample.
    let ref_a = match k {
        Kind::Point => point(c, REFERENCE).attenuation(d),
        Kind::Spot => spot(c, REFERENCE).attenuation_at(p),
    };
    assert!(ref_a > 0.9);

    let f = camera(c);
    let ndc = f.view_projection.transform_point(p).unwrap();
    let phys = [
        (f64::from(ndc.x) * 0.5 + 0.5) * W,
        (0.5 - f64::from(ndc.y) * 0.5) * W,
    ];
    let pix = pixel(c);
    for i in 0..2 {
        assert!((phys[i] - pix[i] as f64 - 0.5).abs() < 0.0002);
    }
    assert!((0.0..1.0).contains(&ndc.z));
    // At the receiver's known plane z=-2, the whole reference sphere-plane
    // intersection lies strictly inside one projected physical pixel.
    let proj = projection().elements;
    let radius_pixels =
        f64::from(REFERENCE) * f64::from(proj[0].max(proj[5])) * W / (2.0 * f64::from(DEPTH));
    assert!(radius_pixels + 0.0002 < 0.5);

    let s = shift(c);
    let s_x = ((pix[0] as f64 + 0.5 - s[0]) * 16.0 / W).floor() as u32;
    let s_y = ((pix[1] as f64 + 0.5 - s[1]) * 9.0 / W).floor() as u32;
    let r_x = ((pix[0] as f64 + 0.5) * 16.0 / W).floor() as u32;
    let r_y = ((pix[1] as f64 + 0.5) * 9.0 / W).floor() as u32;
    assert_eq!((s_x, s_y), (r_x, r_y));
    let (_, _, near, far) = extract_perspective_params(projection()).unwrap();
    let exact_z = ((f64::from(DEPTH) / f64::from(near)).ln()
        / (f64::from(far) / f64::from(near)).ln()
        * 16.0)
        .floor() as u32;
    assert_eq!(exact_z, 9);
    let (points, spots) = lights(c, k, c.range);
    let mut grid = ClusterGrid::new(16, 9, 16, near, far);
    grid.assign_lights(Mat4::IDENTITY, projection(), &points, &spots);
    assert_eq!(grid.depth_slice(DEPTH), exact_z);
    // A positive short sphere is retained in the same coarse cell even when
    // the exact receiver is outside its authored influence; nonpositive
    // spheres are intentionally excluded by the host's existing assignment.
    let member = grid.lights_in_cluster(s_x, s_y, exact_z).contains(&0);
    assert_eq!(member, c.range > 0.0);
    if c.jitter {
        let sx = (pix[0] as f64 + 0.5 - s[0]) * 16.0 / W;
        let sy = (pix[1] as f64 + 0.5 - s[1]) * 9.0 / W;
        assert!(sx.fract() > 0.1 && sx.fract() < 0.9);
        assert!(sy.fract() > 0.1 && sy.fract() < 0.9);
    }
    println!(
        "R66_RANGE_GEOMETRY kind={} case={} range_bits={:08x} offset_bits={:08x} lit={} x={} y={} tx={} ty={} tz={} jitter={} member={} one_pixel=true cpu_exact=true",
        k.name(),
        c.name,
        c.range.to_bits(),
        c.offset.to_bits(),
        u8::from(c.lit),
        pix[0],
        pix[1],
        s_x,
        s_y,
        exact_z,
        u8::from(c.jitter),
        u8::from(member)
    );
}

#[test]
fn r66_finite_punctual_range_analytic() {
    for k in [Kind::Point, Kind::Spot] {
        for c in CASES {
            geometry(c, k);
        }
    }
    println!("R66_RANGE_ANALYTIC_DONE rows=16 outside=8 inside=8");
}

fn draw() -> Draw {
    let positions = [[-2.2, -2.2], [2.2, -2.2], [2.2, 2.2], [-2.2, 2.2]];
    let mesh = MeshData::from_vertices(
        positions
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, -DEPTH),
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let material = Material {
        base_color: [1.0; 4],
        roughness: 0.75,
        metallic: 0.0,
        specular: 0.0,
        emissive: [0.035, 0.0, 0.0],
        ..Default::default()
    };
    let node = Scene::new()
        .add_root(Node::new("R66 range receiver panel"))
        .unwrap();
    Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        })
}

fn fill(f: &mut Frame, c: Case, k: Kind, d: &Draw, range: f32) {
    f.clear = [0.0, 0.0, 1.0, 1.0];
    f.ambient = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    (f.lights.points, f.lights.spots) = lights(c, k, range);
    f.draws.push(d.clone());
    f.validate().unwrap();
}

fn frames(c: Case, k: Kind, d: &Draw) -> [Frame; 4] {
    let mut clustered = camera(c);
    fill(&mut clustered, c, k, d, c.range);
    let mut all = Frame::new(clustered.view_projection, Vec3::ZERO);
    all.prev_view_projection = clustered.prev_view_projection;
    fill(&mut all, c, k, d, c.range);
    assert_eq!(all.view_projection, clustered.view_projection);
    assert_eq!(all.view, clustered.view);
    assert_eq!(all.prev_view_projection, clustered.prev_view_projection);
    assert_eq!(all.lights.points, clustered.lights.points);
    assert_eq!(all.lights.spots, clustered.lights.spots);
    assert_eq!(all.unjittered_projection_matrix(), Mat4::IDENTITY);
    assert!(extract_perspective_params(all.unjittered_projection_matrix()).is_none());
    let mut dark = all.clone();
    dark.lights.points.clear();
    dark.lights.spots.clear();
    dark.validate().unwrap();
    let mut reference = all.clone();
    (reference.lights.points, reference.lights.spots) = lights(c, k, REFERENCE);
    reference.validate().unwrap();
    [dark, reference, all, clustered]
}

// The CPU renderer intentionally uses the unjittered VP (R8).  Compare
// identical effective authored projections, not temporal-jitter metadata:
// for the two shifted-view controls bake the already shifted projection as
// the ordinary separate-camera projection, leaving the GPU fixture untouched.
fn cpu_frames(c: Case, k: Kind, d: &Draw) -> [Frame; 4] {
    let mut f = frames(c, k, d);
    if c.jitter {
        let mut baked = Frame::new_with_camera(Mat4::IDENTITY, f[3].projection, Vec3::ZERO);
        baked.prev_view_projection = f[3].prev_view_projection;
        fill(&mut baked, c, k, d, c.range);
        assert_eq!(baked.jitter_offset, [0.0; 2]);
        f[3] = baked;
    }
    let bits = |frame: &Frame| {
        frame
            .unjittered_view_projection()
            .elements
            .map(f32::to_bits)
    };
    let expected = bits(&f[2]);
    assert!(f.iter().all(|frame| bits(frame) == expected));
    let encode = |frame: &Frame| bits(frame).map(|word| format!("{word:08x}")).join(",");
    println!(
        "R66_RANGE_CPU_EFFECTIVE_VP kind={} case={} jitter_baked={} dark={} reference={} all={} clustered={}",
        k.name(),
        c.name,
        u8::from(c.jitter),
        encode(&f[0]),
        encode(&f[1]),
        encode(&f[2]),
        encode(&f[3]),
    );
    f
}

const ROLES: [&str; 6] = [
    "dark",
    "reference",
    "all",
    "all-repeat",
    "clustered",
    "clustered-repeat",
];
fn corresponding_frames(f: &[Frame; 4]) -> [&Frame; 6] {
    [&f[0], &f[1], &f[2], &f[2], &f[3], &f[3]]
}
fn capture(mode: &str, k: Kind, c: Case, role: &str, rgba: &[u8]) {
    if let Some(folder) = std::env::var_os("TRIA_R66_RANGE_RAW") {
        let path =
            PathBuf::from(folder).join(format!("{mode}-{}-{}-{role}.rgba", k.name(), c.name));
        assert!(!path.exists(), "fresh capture");
        std::fs::write(path, rgba).unwrap();
    }
}

fn pixels(rgba: &[u8]) -> &[[u8; 4]] {
    assert_eq!(rgba.len(), SIZE * SIZE * 4);
    rgba.as_chunks::<4>().0
}

// Only exact desired images or exact predicted legacy images can be admitted.
// An unknown/partial picture is a setup or other defect, not an old range red.
fn classify(mode: &str, k: Kind, c: Case, im: &[Vec<u8>], gpu: bool) -> bool {
    assert_eq!(im.len(), 6);
    let pix = pixel(c);
    let i = pix[1] * SIZE + pix[0];
    let dark = &im[0];
    let reference = &im[1];
    let base = pixels(dark)[i];
    let lit = pixels(reference)[i];
    assert!(base[0] > 0 && base[1..] == [0, 0, 255]);
    assert!(pixels(dark).iter().all(|&p| p == base));
    assert_eq!(lit, [base[0], 255, 0, 255]);
    assert_eq!(
        pixels(dark)
            .iter()
            .zip(pixels(reference))
            .filter(|(a, b)| a != b)
            .count(),
        1
    );
    assert_eq!(im[2], im[3]);
    assert_eq!(im[4], im[5]);
    let want = if c.lit { reference } else { dark };
    let old = &im[2] != want;
    if old {
        assert!(gpu && !c.lit);
        assert_eq!(&im[2], reference);
        assert_eq!(&im[4], if c.range > 0.0 { reference } else { dark });
    } else {
        assert_eq!(&im[2], want);
        assert_eq!(&im[4], want);
    }
    println!(
        "R66_RANGE_ROW mode={mode} kind={} case={} lit={} x={} y={} bytes={} dark_g={} reference_g={} all_g={} clustered_g={} old={} repeat_exact=true all_full_exact=true clustered_full_exact=true",
        k.name(),
        c.name,
        u8::from(c.lit),
        pix[0],
        pix[1],
        dark.len(),
        base[1],
        lit[1],
        pixels(&im[2])[i][1],
        pixels(&im[4])[i][1],
        u8::from(old),
    );
    old
}

#[test]
fn r66_cpu_finite_punctual_range() {
    let d = draw();
    let mut rows = 0;
    for k in [Kind::Point, Kind::Spot] {
        for c in CASES {
            let f = cpu_frames(c, k, &d);
            let mut image = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
            let mut im = Vec::new();
            for (role, frame) in ROLES.into_iter().zip(corresponding_frames(&f)) {
                image.render(frame).unwrap();
                let rgba = image.pixels().as_flattened().to_vec();
                capture("cpu", k, c, role, &rgba);
                im.push(rgba);
            }
            assert!(!classify("cpu", k, c, &im, false));
            rows += 1;
        }
    }
    assert_eq!(rows, 16);
    println!("R66_RANGE_DONE scope=cpu rows={rows} targets=8 controls=8 red=0");
}

#[test]
#[ignore = "requires genuine native Vulkan Full1 Full4 forced Tier1"]
fn r66_gpu_finite_punctual_range() {
    let mut rows = 0;
    let mut red = 0;
    for (mode, forced, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: forced,
            sample_count: samples,
            ..Options::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let a = gpu.adapter_info();
        assert_eq!(a.backend, wgpu::Backend::Vulkan);
        assert_eq!(a.device_type, wgpu::DeviceType::Cpu);
        assert!(a.name.to_lowercase().contains("llvmpipe"));
        println!(
            "R66_RANGE_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {a:?}",
            gpu.hdr_format()
        );
        let d = draw();
        for k in [Kind::Point, Kind::Spot] {
            for c in CASES {
                let f = frames(c, k, &d);
                let mut im = Vec::new();
                let mut stats = None;
                let mut graph = None;
                for (role, frame) in ROLES.into_iter().zip(corresponding_frames(&f)) {
                    let r = gpu.render_to_rgba(frame, SIZE as u32, SIZE as u32).unwrap();
                    gpu.check_errors().unwrap();
                    assert_eq!((r.width, r.height), (SIZE as u32, SIZE as u32));
                    assert_eq!(
                        (
                            r.stats.instances,
                            r.stats.triangles,
                            r.stats.color_draws,
                            r.stats.shadow_draws
                        ),
                        (1, 2, 1, 0)
                    );
                    let names: Vec<String> =
                        gpu.plan().ordered_names().map(str::to_owned).collect();
                    assert!(!names.iter().any(|n| {
                        ["ssao", "taa", "ssr", "froxel", "bloom"]
                            .iter()
                            .any(|&x| n.contains(x))
                    }));
                    if let Some(ref expected) = graph {
                        assert_eq!(&names, expected);
                    } else {
                        graph = Some(names);
                    }
                    if role != "dark" {
                        assert_eq!(r.stats.mesh_uploads + r.stats.texture_uploads, 0);
                        if let Some(ref expected) = stats {
                            assert_eq!(&r.stats, expected);
                        } else {
                            stats = Some(r.stats);
                        }
                    }
                    capture(mode, k, c, role, &r.rgba);
                    im.push(r.rgba);
                }
                red += usize::from(classify(mode, k, c, &im, true));
                println!(
                    "R66_RANGE_CONTROL mode={mode} kind={} case={} stats_exact=true graph_exact=true native_readback=true",
                    k.name(),
                    c.name
                );
                rows += 1;
            }
        }
    }
    assert_eq!(rows, 48);
    println!("R66_RANGE_DONE scope=gpu rows={rows} targets=24 controls=24 red={red}");
    assert_eq!(
        red, 0,
        "R66 GPU punctual light exceeds the finite authored range"
    );
}
