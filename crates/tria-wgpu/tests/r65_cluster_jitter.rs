//! Test-first witness for cluster lookup under absolute camera jitter.
//! The cluster grid deliberately stays unjittered. Match physical geometry,
//! clip positions and lighting against the independent all-punctual-light
//! branch. A red is admitted only as the exact complete no-light image.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClusterGrid, Draw, Frame, Material, NodeShadows, PointLight, SpotLight, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_shadows::extract_perspective_params;
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: usize = 257;
const W: f64 = SIZE as f64;
const NEAR: f32 = 0.1;
const FAR: f32 = 20.0;
const PLANE: f64 = 2.0;
const RANGE: f32 = 0.004;
const TILES: [u32; 2] = [16, 9];
const SLICES: u32 = 16;

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    pixel: [usize; 2],
    // Screen-space translation in pixels, Y down. The camera API is NDC Y up.
    shift: [f64; 2],
    light_offset: [f64; 2],
    target: bool,
    orthographic: bool,
}

const CASES: [Case; 11] = [
    Case {
        name: "x_pos",
        pixel: [128, 128],
        shift: [0.25, 0.0],
        light_offset: [-0.0021089494163424263, 0.0],
        target: true,
        orthographic: false,
    },
    Case {
        name: "x_neg",
        pixel: [144, 128],
        shift: [-0.375, 0.0],
        light_offset: [0.002, 0.0],
        target: true,
        orthographic: false,
    },
    Case {
        name: "y_pos",
        pixel: [128, 85],
        shift: [0.0, -0.375],
        light_offset: [0.0, -0.0025],
        target: true,
        orthographic: false,
    },
    Case {
        name: "y_neg",
        pixel: [128, 171],
        shift: [0.0, 0.375],
        light_offset: [0.0, 0.0025],
        target: true,
        orthographic: false,
    },
    Case {
        name: "corner",
        pixel: [128, 85],
        shift: [0.25, -0.375],
        light_offset: [-0.0015, -0.0022],
        target: true,
        orthographic: false,
    },
    Case {
        name: "edge",
        pixel: [0, 128],
        shift: [0.75, 0.0],
        light_offset: [-0.0021089494163424263, 0.0],
        target: true,
        orthographic: false,
    },
    Case {
        name: "outer_corner",
        pixel: [0, 0],
        shift: [0.75, 0.75],
        light_offset: [-0.0015, 0.0015],
        target: true,
        orthographic: false,
    },
    Case {
        name: "interior",
        pixel: [120, 128],
        shift: [0.25, -0.25],
        light_offset: [0.0, 0.0],
        target: false,
        orthographic: false,
    },
    Case {
        name: "same_cell",
        pixel: [127, 128],
        shift: [0.25, 0.0],
        light_offset: [0.0, 0.0],
        target: false,
        orthographic: false,
    },
    Case {
        name: "reset",
        pixel: [120, 128],
        shift: [0.0, 0.0],
        light_offset: [0.0, 0.0],
        target: false,
        orthographic: false,
    },
    Case {
        name: "ortho",
        pixel: [128, 128],
        shift: [0.0, 0.0],
        light_offset: [0.0, 0.0],
        target: false,
        orthographic: true,
    },
];

#[derive(Clone, Copy, Debug)]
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

fn projection(c: Case) -> Mat4 {
    if c.orthographic {
        Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, NEAR, FAR).unwrap()
    } else {
        Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, NEAR, FAR).unwrap()
    }
}

fn sample_world(c: Case) -> [f64; 3] {
    // Independent inverse of the ordinary symmetric projection at z=-2.
    let p = projection(c);
    let sx = c.pixel[0] as f64 + 0.5 - c.shift[0];
    let sy = c.pixel[1] as f64 + 0.5 - c.shift[1];
    let k = if c.orthographic { 1.0 } else { PLANE };
    [
        k * (2.0 * sx / W - 1.0) / f64::from(p.elements[0]),
        k * (1.0 - 2.0 * sy / W) / f64::from(p.elements[5]),
        -PLANE,
    ]
}

fn light_position(c: Case) -> Vec3 {
    let p = sample_world(c);
    Vec3::new(
        (p[0] + c.light_offset[0]) as f32,
        (p[1] + c.light_offset[1]) as f32,
        -1.998,
    )
}

fn lights(c: Case, kind: Kind) -> (Vec<PointLight>, Vec<SpotLight>) {
    let light = light_position(c);
    let s = sample_world(c);
    let target = Vec3::new(s[0] as f32, s[1] as f32, s[2] as f32);
    match kind {
        Kind::Point => (
            vec![PointLight {
                position: light,
                color: [0.0, 1.0, 0.0],
                intensity: 30.0,
                range: RANGE,
            }],
            Vec::new(),
        ),
        Kind::Spot => (
            Vec::new(),
            vec![SpotLight {
                position: light,
                direction: (target - light).try_normalize().unwrap(),
                color: [0.0, 1.0, 0.0],
                intensity: 30.0,
                range: RANGE,
                inner_angle: 0.55,
                outer_angle: 0.85,
            }],
        ),
    }
}

fn cluster_camera(c: Case) -> Frame {
    let p = projection(c);
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO);
    // Every actual row exercises replacement (or exact reset), not additive
    // jitter. No temporal post effect is active.
    f.apply_subpixel_jitter([0.125 / SIZE as f32, -0.125 / SIZE as f32])
        .unwrap();
    let offset = [
        (2.0 * c.shift[0] / W) as f32,
        (-2.0 * c.shift[1] / W) as f32,
    ];
    f.apply_subpixel_jitter(offset).unwrap();
    assert_eq!(f.jitter_offset, offset);
    assert_eq!(f.unjittered_projection_matrix(), p);
    assert_eq!(f.unjittered_view_projection(), p);
    assert_eq!(f.view, Mat4::IDENTITY);
    assert_eq!(f.prev_view_projection, p);
    if offset == [0.0; 2] {
        assert_eq!(f.view_projection, p);
    } else {
        assert_ne!(f.view_projection, p);
    }
    f
}

fn tile(p: [f64; 2]) -> [i32; 2] {
    std::array::from_fn(|i| (p[i] / W * f64::from(TILES[i])).floor() as i32)
}

fn inside_tile(t: [i32; 2]) -> bool {
    (0..TILES[0] as i32).contains(&t[0]) && (0..TILES[1] as i32).contains(&t[1])
}

// Independent tangent-of-sphere bounds in the two world/depth planes.
// Union the historical center/radius estimate and an explicit outward margin;
// this is a proof of a whole omitted tile and one-pixel physical support, not
// a copied production cluster-assignment implementation.
fn bounds(c: Case) -> [[f64; 2]; 2] {
    let l = light_position(c);
    let d = -f64::from(l.z);
    let r = f64::from(RANGE);
    let p = projection(c);
    let q = r / d;
    std::array::from_fn(|i| {
        let center = if i == 0 {
            f64::from(l.x)
        } else {
            f64::from(l.y)
        };
        let f = f64::from(p.elements[5 * i]);
        if c.orthographic {
            return [f * (center - r) - 0.00005, f * (center + r) + 0.00005];
        }
        let cx = center / d;
        let tangent = q * (cx * cx + 1.0 - q * q).sqrt();
        let legacy_r = r / (d - r);
        let lo = (cx - tangent) / (1.0 - q * q);
        let hi = (cx + tangent) / (1.0 - q * q);
        [
            f * lo.min(cx - legacy_r) - 0.00005,
            f * hi.max(cx + legacy_r) + 0.00005,
        ]
    })
}

#[derive(Clone, Copy)]
struct Geometry {
    stable: [i32; 2],
    raw: [i32; 2],
    range_margin: f64,
}

fn geometry(c: Case, kind: Kind) -> Geometry {
    let sample = sample_world(c);
    let l = light_position(c);
    let d = (sample[0] - f64::from(l.x))
        .hypot(sample[1] - f64::from(l.y))
        .hypot(sample[2] - f64::from(l.z));
    let margin = f64::from(RANGE) - d;
    assert!(margin > 0.0005, "strictly illuminated sample {}", c.name);
    assert!((f64::from(l.z) - sample[2]) / d > 0.55);
    let g = cluster_camera(c);
    let projected = g
        .view_projection
        .transform_point(Vec3::new(
            sample[0] as f32,
            sample[1] as f32,
            sample[2] as f32,
        ))
        .unwrap();
    let screen = [
        (f64::from(projected.x) * 0.5 + 0.5) * W,
        (0.5 - f64::from(projected.y) * 0.5) * W,
    ];
    let physical = [c.pixel[0] as f64 + 0.5, c.pixel[1] as f64 + 0.5];
    for i in 0..2 {
        assert!((screen[i] - physical[i]).abs() < 0.0002);
    }
    assert!((0.0..1.0).contains(&projected.z));
    let stable = tile([physical[0] - c.shift[0], physical[1] - c.shift[1]]);
    let raw = tile(physical);
    assert!(inside_tile(raw));
    let [[xmin, xmax], [ymin, ymax]] = bounds(c);
    let screen_bounds = [
        [
            (xmin * 0.5 + 0.5) * W + c.shift[0],
            (xmax * 0.5 + 0.5) * W + c.shift[0],
        ],
        [
            (0.5 - ymax * 0.5) * W + c.shift[1],
            (0.5 - ymin * 0.5) * W + c.shift[1],
        ],
    ];
    // Every visible point in the conservative sphere projection lies in the
    // one known physical pixel, even for possible MSAA sample positions.
    for (i, interval) in screen_bounds.iter().enumerate() {
        assert!(interval[0].max(0.0) >= c.pixel[i] as f64);
        assert!(interval[1].min(W) <= c.pixel[i] as f64 + 1.0);
        assert!(interval[0] < physical[i] && interval[1] > physical[i]);
    }
    let (points, spots) = lights(c, kind);
    if let Some(spot) = spots.first() {
        let toward = (Vec3::new(sample[0] as f32, sample[1] as f32, sample[2] as f32) - l)
            .try_normalize()
            .unwrap();
        assert!(toward.dot(spot.direction) > spot.inner_angle.cos());
    }
    let p = projection(c);
    let pers = extract_perspective_params(p);
    assert_eq!(pers.is_some(), !c.orthographic);
    if let Some((_, _, near, far)) = pers {
        let mut grid = ClusterGrid::new(TILES[0], TILES[1], SLICES, near, far);
        grid.assign_lights(Mat4::IDENTITY, p, &points, &spots);
        let z = grid.depth_slice(PLANE as f32);
        assert_eq!(z, 9);
        let has_raw = grid
            .lights_in_cluster(raw[0] as u32, raw[1] as u32, z)
            .contains(&0);
        assert_eq!(has_raw, !c.target, "stable grid raw cell {}", c.name);
        if inside_tile(stable) {
            assert!(
                grid.lights_in_cluster(stable[0] as u32, stable[1] as u32, z)
                    .contains(&0)
            );
            assert_eq!(stable != raw, c.target);
        } else {
            assert!(c.target);
            assert!(xmax < -1.0 || xmin > 1.0 || ymax < -1.0 || ymin > 1.0);
            for tz in 0..SLICES {
                for ty in 0..TILES[1] {
                    for tx in 0..TILES[0] {
                        assert!(grid.lights_in_cluster(tx, ty, tz).is_empty());
                    }
                }
            }
        }
        if c.target {
            // Independent padded projection interval cannot intersect the
            // current raw tile on at least one axis.
            let sx = [(xmin * 0.5 + 0.5) * W, (xmax * 0.5 + 0.5) * W];
            let sy = [(0.5 - ymax * 0.5) * W, (0.5 - ymin * 0.5) * W];
            assert!([sx, sy].into_iter().enumerate().any(|(i, b)| {
                let step = W / f64::from(TILES[i]);
                b[1] < f64::from(raw[i]) * step || b[0] > f64::from(raw[i] + 1) * step
            }));
        }
    } else {
        assert!(!c.target);
    }
    Geometry {
        stable,
        raw,
        range_margin: margin,
    }
}

#[test]
fn r65_cluster_jitter_analytic() {
    let mut rows = 0;
    for kind in [Kind::Point, Kind::Spot] {
        for c in CASES {
            let g = geometry(c, kind);
            println!(
                "R65_JITTER_GEOMETRY kind={} case={} target={} ortho={} x={} y={} sx={} sy={} rx={} ry={} margin={:.9} support_one_pixel=true stable_grid_exact=true",
                kind.name(),
                c.name,
                u8::from(c.target),
                u8::from(c.orthographic),
                c.pixel[0],
                c.pixel[1],
                g.stable[0],
                g.stable[1],
                g.raw[0],
                g.raw[1],
                g.range_margin
            );
            rows += 1;
        }
    }
    assert_eq!(rows, 22);
    println!("R65_JITTER_ANALYTIC_DONE rows={rows} targets=14 controls=8");
}

fn draw() -> Draw {
    // Uniform emissive red confirms coverage of the *entire* panel; clear is
    // contrasting blue. The punctual light is pure green. The plane extends
    // beyond the frame even when jitter reveals a formerly offscreen edge.
    let positions = [[-2.2, -2.2], [2.2, -2.2], [2.2, 2.2], [-2.2, 2.2]];
    let mesh = MeshData::from_vertices(
        positions
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, -2.0),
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
        .add_root(Node::new("R65 entire receiver panel"))
        .unwrap();
    Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        })
}

fn fill(f: &mut Frame, c: Case, kind: Kind, d: &Draw) {
    f.clear = [0.0, 0.0, 1.0, 1.0];
    f.ambient = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    (f.lights.points, f.lights.spots) = lights(c, kind);
    f.draws.push(d.clone());
    f.validate().unwrap();
}

fn frames(c: Case, kind: Kind, d: &Draw) -> (Frame, Frame, Frame) {
    let mut clustered = cluster_camera(c);
    fill(&mut clustered, c, kind, d);
    // Same physical VP, view, geometry, draw, lights and settings; only the
    // separate-camera metadata is absent, so the all-light route is selected.
    let mut all = Frame::new(clustered.view_projection, Vec3::ZERO);
    all.prev_view_projection = clustered.prev_view_projection;
    fill(&mut all, c, kind, d);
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
    (dark, all, clustered)
}

fn capture(mode: &str, kind: Kind, c: Case, role: &str, rgba: &[u8]) {
    if let Some(folder) = std::env::var_os("TRIA_R65_JITTER_RAW") {
        let path =
            PathBuf::from(folder).join(format!("{mode}-{}-{}-{role}.rgba", kind.name(), c.name));
        assert!(!path.exists(), "fresh raw capture path");
        std::fs::write(path, rgba).unwrap();
    }
}

fn pixels(rgba: &[u8]) -> &[[u8; 4]] {
    assert_eq!(rgba.len(), SIZE * SIZE * 4);
    rgba.as_chunks::<4>().0
}

fn differences(a: &[u8], b: &[u8]) -> usize {
    pixels(a)
        .iter()
        .zip(pixels(b))
        .filter(|(x, y)| x != y)
        .count()
}

#[test]
#[ignore = "requires real Vulkan llvmpipe Full1, Full4 and forced Tier1"]
fn actual_clustered_jitter_matches_same_vp_all_lights() {
    let mut rows = 0;
    let mut targets = 0;
    let mut controls = 0;
    let mut red = 0;
    for (mode, force_tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Options::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let adapter = gpu.adapter_info();
        assert_eq!(adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(adapter.device_type, wgpu::DeviceType::Cpu);
        assert!(adapter.name.to_lowercase().contains("llvmpipe"));
        println!(
            "R65_JITTER_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {adapter:?}",
            gpu.hdr_format()
        );
        let d = draw();
        for kind in [Kind::Point, Kind::Spot] {
            for c in CASES {
                geometry(c, kind);
                let (dark, all, clustered) = frames(c, kind, &d);
                let mut images = Vec::new();
                let mut graph = None;
                for (role, f) in [
                    ("dark", &dark),
                    ("all", &all),
                    ("clustered", &clustered),
                    ("repeat", &clustered),
                ] {
                    let im = gpu.render_to_rgba(f, SIZE as u32, SIZE as u32).unwrap();
                    gpu.check_errors().unwrap();
                    assert_eq!((im.width, im.height), (SIZE as u32, SIZE as u32));
                    assert_eq!(
                        (
                            im.stats.instances,
                            im.stats.triangles,
                            im.stats.color_draws,
                            im.stats.shadow_draws
                        ),
                        (1, 2, 1, 0)
                    );
                    let names: Vec<String> =
                        gpu.plan().ordered_names().map(str::to_owned).collect();
                    assert!(!names.iter().any(|n| n.contains("ssao")
                        || n.contains("taa")
                        || n.contains("ssr")
                        || n.contains("froxel")
                        || n.contains("bloom")));
                    if let Some(ref expected) = graph {
                        assert_eq!(&names, expected);
                    } else {
                        graph = Some(names);
                    }
                    capture(mode, kind, c, role, &im.rgba);
                    images.push(im);
                }
                assert_eq!(images[1].stats, images[2].stats);
                assert_eq!(images[2].stats, images[3].stats);
                assert_eq!(
                    images[1].stats.mesh_uploads + images[1].stats.texture_uploads,
                    0
                );
                let (dark, all, current, repeat) = (
                    &images[0].rgba,
                    &images[1].rgba,
                    &images[2].rgba,
                    &images[3].rgba,
                );
                let i = c.pixel[1] * SIZE + c.pixel[0];
                let dark_pixel = pixels(dark)[i];
                let lit_pixel = pixels(all)[i];
                let actual_pixel = pixels(current)[i];
                assert!(
                    dark_pixel[0] > 0
                        && dark_pixel[1] == 0
                        && dark_pixel[2] == 0
                        && dark_pixel[3] == 255
                );
                assert!(
                    pixels(dark).iter().all(|&p| p == dark_pixel),
                    "complete uniform geometry coverage"
                );
                assert!(
                    lit_pixel[1] > 24,
                    "independent actual all-light positive {} {:?}: {:?}",
                    c.name,
                    kind,
                    lit_pixel
                );
                assert_eq!(
                    [lit_pixel[0], lit_pixel[2], lit_pixel[3]],
                    [dark_pixel[0], dark_pixel[2], dark_pixel[3]]
                );
                assert_eq!(differences(all, dark), 1, "exact one-pixel support");
                assert_eq!(current, repeat, "same-frame actual repeat");
                let diff = differences(all, current);
                if c.target {
                    targets += 1;
                    if diff != 0 {
                        assert_eq!(diff, 1);
                        assert_eq!(current, dark, "only exact omitted-light red admitted");
                        red += 1;
                    } else {
                        assert_eq!(current, all);
                    }
                } else {
                    controls += 1;
                    assert_eq!(current, all, "healthy independent control {}", c.name);
                    assert_eq!(diff, 0);
                }
                println!(
                    "R65_JITTER_ROW mode={mode} kind={} case={} target={} x={} y={} bytes={} dark_g={} all_g={} actual_g={} separation=1 reference_diff={diff} repeat_exact=true stats_exact=true graph_exact=true",
                    kind.name(),
                    c.name,
                    u8::from(c.target),
                    c.pixel[0],
                    c.pixel[1],
                    all.len(),
                    dark_pixel[1],
                    lit_pixel[1],
                    actual_pixel[1]
                );
                rows += 1;
            }
        }
    }
    assert_eq!((rows, targets, controls), (66, 42, 24));
    println!("R65_JITTER_DONE rows={rows} targets={targets} controls={controls} red={red}");
    assert_eq!(
        red, 0,
        "R65 Forward+ jitter tile omitted a visible punctual light"
    );
}
