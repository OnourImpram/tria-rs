//! Independent dyadic straight-alpha charts. The legacy route is an actual
//! ordinary native draw, not a mock of the missing explicit blend profile.
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Draw, Frame, Material, NodeShadows, ShadingModel, Store, Texture,
    ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

const SIZE: u32 = 64;
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
type Color = [f32; 4];
type Rect = [u32; 4];
const FULL: Rect = [0, 0, 64, 64];
const CENTER: Rect = [16, 16, 48, 48];
const D: Color = [0.25, 0.125, 0.0, 0.25];
const S: Color = [0.5, 0.25, 0.5, 0.5];
const RED: Color = [1.0, 0.0, 0.0, 0.5];
const GREEN: Color = [0.0, 1.0, 0.0, 0.5];
const OPAQUE: Color = [0.0, 1.0, 0.0, 1.0];
const ZERO: Color = [1.0, 0.0, 1.0, 0.0];
const OLD_LONE: Color = [0.375, 0.1875, 0.25, 0.625];
const ADD_LONE: Color = [0.5, 0.25, 0.25, 0.75];
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    requests: &'static [usize],
    instances: u32,
    changed: bool,
    old: Color,
    desired: Color,
}

// All constants are independently authored dyadic results, not a call to
// the candidate blending implementation. Reference alpha is the final
// display value: any intermediate HDR alpha above one is clamped only there.
const CASES: [Case; 12] = [
    Case {
        name: "lone",
        requests: &[0],
        instances: 1,
        changed: true,
        old: OLD_LONE,
        desired: ADD_LONE,
    },
    Case {
        name: "late-clamp",
        requests: &[1, 0],
        instances: 3,
        changed: true,
        old: [15.0 / 32.0, 0.0, 0.0, 29.0 / 32.0],
        desired: [7.0 / 8.0, 0.0, 0.0, 1.0],
    },
    Case {
        name: "equal-add-normal",
        requests: &[0],
        instances: 2,
        changed: true,
        old: [9.0 / 32.0, 9.0 / 16.0, 0.0, 13.0 / 16.0],
        desired: [5.0 / 16.0, 5.0 / 8.0, 0.0, 7.0 / 8.0],
    },
    Case {
        name: "equal-normal-add",
        requests: &[1],
        instances: 2,
        changed: true,
        old: [17.0 / 32.0, 5.0 / 16.0, 0.0, 13.0 / 16.0],
        desired: [9.0 / 16.0, 5.0 / 8.0, 0.0, 1.0],
    },
    Case {
        name: "shared-middle",
        requests: &[1],
        instances: 3,
        changed: true,
        old: [15.0 / 32.0, 15.0 / 64.0, 1.0 / 32.0, 29.0 / 32.0],
        desired: [9.0 / 16.0, 9.0 / 32.0, 1.0 / 16.0, 1.0],
    },
    Case {
        name: "occluded-center",
        requests: &[0],
        instances: 2,
        changed: true,
        old: OLD_LONE,
        desired: ADD_LONE,
    },
    Case {
        name: "perspective",
        requests: &[0],
        instances: 1,
        changed: true,
        old: OLD_LONE,
        desired: ADD_LONE,
    },
    Case {
        name: "zero-alpha",
        requests: &[0],
        instances: 1,
        changed: false,
        old: D,
        desired: D,
    },
    Case {
        name: "hidden-bound",
        requests: &[0],
        instances: 1,
        changed: false,
        old: OLD_LONE,
        desired: OLD_LONE,
    },
    Case {
        name: "occluded-full",
        requests: &[0],
        instances: 2,
        changed: false,
        old: OPAQUE,
        desired: OPAQUE,
    },
    Case {
        name: "empty",
        requests: &[],
        instances: 1,
        changed: false,
        old: OLD_LONE,
        desired: OLD_LONE,
    },
    Case {
        name: "ordinary-shared",
        requests: &[0],
        instances: 3,
        changed: false,
        old: [7.0 / 16.0, 7.0 / 32.0, 1.0 / 16.0, 13.0 / 16.0],
        desired: [7.0 / 16.0, 7.0 / 32.0, 1.0 / 16.0, 13.0 / 16.0],
    },
];

fn frame(perspective: bool, clear: Color) -> Frame {
    let eye = Vec3::ZERO;
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = if perspective {
        Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 1.0, 8.0).unwrap()
    } else {
        Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 8.0).unwrap()
    };
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = clear;
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.csm = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    f
}

fn mesh(positions: [Vec3; 4]) -> Arc<MeshData> {
    Arc::new(
        MeshData::from_vertices(
            positions
                .into_iter()
                .map(|position| Vertex {
                    position,
                    normal: Vec3::Z,
                    uv: [0.0; 2],
                })
                .collect(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    )
}

fn quad([x0, y0, x1, y1]: Rect, z: f32) -> Arc<MeshData> {
    let x = |p| p as f32 / 32.0 - 1.0;
    let y = |p| 1.0 - p as f32 / 32.0;
    mesh([
        Vec3::new(x(x0), y(y1), z),
        Vec3::new(x(x1), y(y1), z),
        Vec3::new(x(x1), y(y0), z),
        Vec3::new(x(x0), y(y0), z),
    ])
}
fn material(color: Color, blend: bool) -> Arc<Material> {
    Arc::new(Material {
        base_color: color,
        unlit: true,
        blend,
        ..Default::default()
    })
}
fn add(s: &mut Scene, f: &mut Frame, mesh: Arc<MeshData>, material: Arc<Material>, mask: u32) {
    let id = s
        .add_root(Node::new("R84 ordinary static triangle"))
        .unwrap();
    f.draws.push(
        Draw::new(id, mesh, material, Mat4::IDENTITY)
            .unwrap()
            .with_layer_mask(mask)
            .with_shadows(NO_SHADOWS),
    );
}
fn field(s: &mut Scene, f: &mut Frame, rect: Rect, z: f32, color: Color, blend: bool) {
    add(s, f, quad(rect, z), material(color, blend), u32::MAX);
}
fn chart(c: Case) -> Frame {
    let tie_d = [0.125, 0.25, 0.0, 0.25];
    let shared_d = [0.25, 0.125, 0.25, 0.25];
    let mut f = frame(
        c.name == "perspective",
        match c.name {
            "late-clamp" => [0.75, 0.0, 0.0, 0.25],
            "equal-add-normal" | "equal-normal-add" => tie_d,
            "shared-middle" | "ordinary-shared" => shared_d,
            _ => D,
        },
    );
    let mut s = Scene::new();
    match c.name {
        "lone" | "empty" => field(&mut s, &mut f, FULL, -3.0, S, true),
        "late-clamp" => {
            field(&mut s, &mut f, FULL, -4.0, RED, true);
            field(&mut s, &mut f, FULL, -3.0, RED, true);
            field(&mut s, &mut f, FULL, -2.0, [0.0, 0.0, 0.0, 0.5], true);
        }
        "equal-add-normal" | "equal-normal-add" => {
            // Both share the same depth. The original stable sorted
            // transparent order and strict Less/no depth write must remain.
            let m = quad(FULL, -3.0);
            let colors = if c.name == "equal-add-normal" {
                [RED, GREEN]
            } else {
                [GREEN, RED]
            };
            for color in colors {
                add(&mut s, &mut f, m.clone(), material(color, true), u32::MAX);
            }
        }
        "shared-middle" | "ordinary-shared" => {
            if c.name == "ordinary-shared" {
                field(&mut s, &mut f, FULL, -4.0, ZERO, true);
            }
            let m = quad(FULL, -3.0);
            let a = material([0.5, 0.25, 0.0, 0.5], true);
            let n = if c.name == "shared-middle" { 3 } else { 2 };
            for _ in 0..n {
                add(&mut s, &mut f, m.clone(), a.clone(), u32::MAX);
            }
            let draws = &f.draws[f.draws.len() - n..];
            assert!(
                draws
                    .windows(2)
                    .all(|pair| Arc::ptr_eq(&pair[0].mesh, &pair[1].mesh)
                        && Arc::ptr_eq(&pair[0].material, &pair[1].material))
            );
        }
        "occluded-center" | "occluded-full" => {
            field(&mut s, &mut f, FULL, -3.0, S, true);
            let rect = if c.name == "occluded-center" {
                CENTER
            } else {
                FULL
            };
            field(&mut s, &mut f, rect, -2.0, OPAQUE, false);
        }
        "perspective" => {
            // Represented clip W is 2 at the left and 4 at the right.
            // All four projected corners exceed the viewport; clipping
            // and perspective interpolation must retain the constant tint.
            let m = mesh([
                Vec3::new(-8.0, -8.0, -2.0),
                Vec3::new(8.0, -8.0, -4.0),
                Vec3::new(8.0, 8.0, -4.0),
                Vec3::new(-8.0, 8.0, -2.0),
            ]);
            add(&mut s, &mut f, m, material(S, true), u32::MAX);
        }
        "zero-alpha" => field(&mut s, &mut f, FULL, -3.0, ZERO, true),
        "hidden-bound" => {
            f.layer_mask = 1;
            add(&mut s, &mut f, quad(FULL, -4.0), material(RED, true), 2);
            add(&mut s, &mut f, quad(FULL, -3.0), material(S, true), 1);
        }
        _ => unreachable!(),
    }
    f.validate().unwrap();
    f
}
fn reference(c: Case, desired: bool) -> Frame {
    // The reference is an independently authored dynamic clear, not a
    // second blend implementation. For the partial occluder only, ordinary
    // geometry on the reference yields the same aligned depth-tested mask.
    let mut f = frame(
        c.name == "perspective",
        if desired { c.desired } else { c.old },
    );
    if c.name == "occluded-center" {
        field(&mut Scene::new(), &mut f, CENTER, -2.0, OPAQUE, false);
    }
    f.validate().unwrap();
    f
}
fn renderer(mode: &str, role: &str, samples: u32, forced: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: forced,
    }))
    .unwrap();
    let tier = if forced {
        RenderTier::WebGl2Downlevel
    } else {
        RenderTier::WebGpuFull
    };
    assert_eq!(r.tier(), tier);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.format(), FORMAT);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    let a = r.adapter_info();
    assert_eq!(
        (a.backend, a.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(a.name.to_lowercase().contains("llvmpipe"));
    println!(
        "R84_GPU_ADDITIVE_ADAPTER mode={mode} role={role} tier={tier:?} samples={samples} {a:?}"
    );
    r
}
fn extent() -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: SIZE,
        height: SIZE,
        depth_or_array_layers: 1,
    }
}
fn target(r: &Renderer, format: wgpu::TextureFormat, renderable: bool) -> wgpu::Texture {
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R84 additive observation target"),
        size: extent(),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::COPY_SRC
            | wgpu::TextureUsages::COPY_DST
            | if renderable {
                wgpu::TextureUsages::RENDER_ATTACHMENT
            } else {
                wgpu::TextureUsages::empty()
            },
        view_formats: &[],
    })
}
fn sentinel() -> Vec<u8> {
    (0..SIZE * SIZE)
        .flat_map(|i| {
            [
                (i * 3 % 251) as u8,
                (i * 7 % 251) as u8,
                (i * 11 % 251) as u8,
                (i * 13 % 251) as u8,
            ]
        })
        .collect()
}
fn upload(r: &Renderer, t: &wgpu::Texture, bytes: &[u8]) {
    r.queue().write_texture(
        t.as_image_copy(),
        bytes,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(SIZE * 4),
            rows_per_image: Some(SIZE),
        },
        extent(),
    );
}
fn read(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let buffer = r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R84 independent readback"),
        size: u64::from(SIZE * SIZE * 4),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R84 independent readback"),
        });
    e.copy_texture_to_buffer(
        t.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &buffer,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(SIZE * 4),
                rows_per_image: Some(SIZE),
            },
        },
        extent(),
    );
    r.queue().submit([e.finish()]);
    let s = buffer.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    s.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let result = s.get_mapped_range().to_vec();
    buffer.unmap();
    result
}
fn ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture) -> (Stats, Vec<u8>) {
    let s = r.render(f, t).unwrap();
    (s, read(r, t))
}
fn stats(s: Stats, c: Case) {
    // Existing transparent records are one draw each, even those sharing
    // an Arc; the explicit profile must not split/reorder or drop them.
    assert_eq!(
        (s.instances, s.triangles, s.shadow_draws, s.color_draws),
        (c.instances, u64::from(c.instances) * 2, 0, c.instances),
        "{}",
        c.name
    );
}
fn gap(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
/// Write one phase's evidence without ever replacing an earlier record.
pub(super) fn write_rgba_in(
    root: &std::path::Path,
    legacy: bool,
    mode: &str,
    name: &str,
    role: &str,
    bytes: &[u8],
) -> std::io::Result<std::path::PathBuf> {
    use std::io::Write as _;

    assert_eq!(bytes.len(), (SIZE * SIZE * 4) as usize);
    let root = root.join(if legacy { "legacy" } else { "desired" });
    std::fs::create_dir_all(&root)?;
    let p = root.join(format!("{mode}-{name}-{role}.rgba"));
    // create_new performs the no-overwrite check atomically, even when two
    // invocations of the same phase race. Never truncate a retained witness.
    std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&p)?
        .write_all(bytes)?;
    Ok(p)
}

fn write_rgba(legacy: bool, mode: &str, name: &str, role: &str, bytes: &[u8]) {
    assert_eq!(bytes.len(), (SIZE * SIZE * 4) as usize);
    if let Some(root) = std::env::var_os("TRIA_R84_GPU_ADDITIVE_EVIDENCE") {
        let root = std::path::PathBuf::from(root);
        write_rgba_in(&root, legacy, mode, name, role, bytes).unwrap_or_else(|err| {
            if err.kind() == std::io::ErrorKind::AlreadyExists {
                panic!("duplicate evidence: {mode}/{name}/{role}: {err}");
            }
            panic!("could not create evidence for {mode}/{name}/{role}: {err}")
        });
    }
}
fn verify_reference(c: Case, desired: bool, bytes: &[u8]) {
    let first = &bytes[..4];
    let alpha = if desired { c.desired[3] } else { c.old[3] };
    assert_eq!(first[3], (alpha * 255.0).round() as u8);
    for (i, px) in bytes.as_chunks::<4>().0.iter().enumerate() {
        let x = i % SIZE as usize;
        let y = i / SIZE as usize;
        if c.name == "occluded-center" && (16..48).contains(&x) && (16..48).contains(&y) {
            assert_eq!(*px, [0, 255, 0, 255]);
        } else {
            assert_eq!(px, first, "{} complete reference", c.name);
        }
    }
    let expected = if desired { c.desired } else { c.old };
    for (i, (&value, &code)) in expected[..3].iter().zip(&first[..3]).enumerate() {
        if value == 0.0 {
            assert_eq!(code, 0);
        } else if value == 1.0 {
            assert_eq!(code, 255);
        } else {
            assert!((1..255).contains(&code));
        }
        for (&other_value, &other_code) in expected[i + 1..3].iter().zip(&first[i + 1..3]) {
            assert_eq!(code.cmp(&other_code), value.total_cmp(&other_value));
        }
    }
}

type RouteResult = Result<Stats, &'static str>;
const DENIALS: [(&str, &str); 18] = [
    ("ordinal", "InvalidDraw"),
    ("duplicate", "DuplicateDraw"),
    ("budget", "TooManyDraws"),
    ("texture", "UnsupportedDraw"),
    ("mask", "UnsupportedDraw"),
    ("nonblend", "UnsupportedDraw"),
    ("optical", "UnsupportedDraw"),
    ("lit", "UnsupportedDraw"),
    ("authored-custom", "UnsupportedDraw"),
    ("vertex-color", "UnsupportedDraw"),
    ("posed", "UnsupportedDraw"),
    ("selected", "UnsupportedDraw"),
    ("caster", "UnsupportedDraw"),
    ("reflected", "UnsupportedDraw"),
    ("post", "UnsupportedFrame"),
    ("invalid-frame", "Frame"),
    ("wrong-format", "InvalidTarget"),
    ("missing-render-usage", "InvalidTarget"),
];
fn denials(
    r: &mut Renderer,
    mode: &str,
    legacy: bool,
    forced: bool,
    route: &mut impl FnMut(&mut Renderer, &Frame, &wgpu::Texture, &[usize]) -> RouteResult,
) {
    let rows: &[(&str, &str)] = if forced {
        &[("tier1", "UnsupportedTier")]
    } else {
        &DENIALS
    };
    for &(name, expected) in rows {
        let mut f = chart(CASES[0]);
        let mut requests = vec![0];
        let mut format = FORMAT;
        let mut renderable = true;
        match name {
            "ordinal" => requests[0] = usize::MAX,
            "duplicate" => requests.push(0),
            "budget" => requests = vec![0; 257],
            "texture" => {
                Arc::make_mut(&mut f.draws[0].material).texture =
                    Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()))
            }
            "mask" => Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = Some(0.5),
            "nonblend" => {
                let m = Arc::make_mut(&mut f.draws[0].material);
                m.blend = false;
                m.base_color[3] = 1.0;
            }
            "optical" => Arc::make_mut(&mut f.draws[0].material).transmission = 0.5,
            "lit" => Arc::make_mut(&mut f.draws[0].material).unlit = false,
            "authored-custom" => {
                // Legacy unlit intentionally overrides the actual shader.
                // The requested profile must not admit authored custom.
                let source = CustomShaderSource::new(
                    "R84 authored custom control",
                    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(0.0,1.0,0.0,0.5); }",
                );
                let mut store = Store::default();
                let handle = store.insert(source.clone());
                assert!(f.custom_shaders.insert(handle, Arc::new(source)).is_none());
                Arc::make_mut(&mut f.draws[0].material).shading_model =
                    ShadingModel::CustomShader(handle);
            }
            "vertex-color" => Arc::make_mut(&mut f.draws[0].mesh)
                .set_colors(Some(vec![[1.0; 4]; 4]))
                .unwrap(),
            "posed" => {
                let m = (*f.draws[0].mesh)
                    .clone()
                    .with_morph_targets(vec![MorphTarget {
                        position_deltas: vec![[0.0; 3]; 4],
                        ..Default::default()
                    }])
                    .unwrap();
                f.draws[0].mesh = Arc::new(m);
                f.draws[0].morph_weights = vec![1.0];
            }
            "selected" => f.draws[0].selected = true,
            "caster" => f.draws[0].shadows.cast = true,
            "reflected" => f.draws[0]
                .set_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)))
                .unwrap(),
            "post" => f.post_process.fxaa_enabled = true,
            "invalid-frame" => f.clear[0] = f32::NAN,
            "wrong-format" => format = wgpu::TextureFormat::Rgba8Unorm,
            "missing-render-usage" => renderable = false,
            "tier1" => {}
            _ => unreachable!(),
        }
        assert_eq!(
            f.validate().is_err(),
            name == "invalid-frame",
            "{name} portable control"
        );
        let t = target(r, format, renderable);
        let mark = sentinel();
        upload(r, &t, &mark);
        let before = read(r, &t);
        assert_eq!(before, mark);
        let observed = if legacy {
            "not-called"
        } else {
            let got = route(r, &f, &t, &requests).unwrap_err();
            assert_eq!(got, expected, "{mode}/{name} typed denial");
            got
        };
        let after = read(r, &t);
        assert_eq!(before, after);
        write_rgba(legacy, mode, name, "deny-before", &before);
        write_rgba(legacy, mode, name, "deny-after", &after);
        println!(
            "R84_GPU_ADDITIVE_DENIAL mode={mode} case={name} expected={expected} observed={observed} unchanged=true"
        );
    }
}
pub fn run(
    legacy: bool,
    mut route: impl FnMut(&mut Renderer, &Frame, &wgpu::Texture, &[usize]) -> RouteResult,
) {
    let mut unresolved = 0;
    for (mode, samples, forced) in [("full1", 1, false), ("full4", 4, false), ("tier1", 1, true)] {
        let mut r = renderer(mode, "actual", samples, forced);
        let mut ref_r = renderer(mode, "reference", samples, forced);
        let t = target(&r, FORMAT, true);
        let ref_t = target(&ref_r, FORMAT, true);
        let mut red = 0;
        for c in CASES {
            let f = chart(c);
            let (s, old) = ordinary(&mut r, &f, &t);
            stats(s, c);
            let (_, a) = ordinary(&mut ref_r, &reference(c, false), &ref_t);
            verify_reference(c, false, &a);
            assert_eq!(old, a, "{mode}/{} independent legacy image", c.name);
            let empty_s = route(&mut r, &f, &t, &[]).unwrap();
            stats(empty_s, c);
            let empty = read(&r, &t);
            assert_eq!(empty, old);
            for (role, raw) in [("ordinary", &old), ("reference-old", &a), ("empty", &empty)] {
                write_rgba(legacy, mode, c.name, role, raw);
            }
            if forced {
                println!(
                    "R84_GPU_ADDITIVE_TIER1 mode={mode} case={} ordinary=true empty=true instances={} draws={}",
                    c.name, c.instances, c.instances
                );
                continue;
            }
            let (_, b) = ordinary(&mut ref_r, &reference(c, true), &ref_t);
            verify_reference(c, true, &b);
            let expected_gap = if !c.changed {
                0
            } else if c.name == "occluded-center" {
                3072
            } else {
                4096
            };
            assert_eq!(gap(&a, &b), expected_gap);
            let s = route(&mut r, &f, &t, c.requests).unwrap();
            stats(s, c);
            let actual = read(&r, &t);
            assert_eq!(
                &actual,
                if legacy { &a } else { &b },
                "{mode}/{} complete candidate",
                c.name
            );
            let missing = gap(&actual, &b);
            assert_eq!(missing, if legacy { expected_gap } else { 0 });
            red += u32::from(missing != 0);
            write_rgba(legacy, mode, c.name, "reference-new", &b);
            write_rgba(legacy, mode, c.name, "actual", &actual);
            println!(
                "R84_GPU_ADDITIVE_ROW mode={mode} case={} target={} gap={missing} expected_gap={expected_gap} exact=true empty=true instances={} draws={}",
                c.name, c.changed, c.instances, c.instances
            );
            if c.name == "shared-middle" {
                for stage in ["warm", "after-clear"] {
                    if stage == "after-clear" {
                        r.clear_cache();
                    }
                    stats(route(&mut r, &f, &t, c.requests).unwrap(), c);
                    let again = read(&r, &t);
                    assert_eq!(again, actual);
                    write_rgba(legacy, mode, c.name, stage, &again);
                    println!(
                        "R84_GPU_ADDITIVE_REPEAT mode={mode} stage={stage} exact=true instances=3 draws=3"
                    );
                }
            }
        }
        denials(&mut r, mode, legacy, forced, &mut route);
        let (s, after) = ordinary(&mut r, &chart(CASES[0]), &t);
        stats(s, CASES[0]);
        let (_, a) = ordinary(&mut ref_r, &reference(CASES[0], false), &ref_t);
        assert_eq!(after, a);
        write_rgba(legacy, mode, "ordinary", "after", &after);
        let target_rows = if forced { 0 } else { 7 };
        let healthy = if forced { 12 } else { 5 };
        let atomic = if forced { 1 } else { 18 };
        let raw = if forced { 39 } else { 99 };
        assert_eq!(red, if legacy { target_rows } else { 0 });
        unresolved += red;
        println!(
            "R84_GPU_ADDITIVE_MODE mode={mode} targets={target_rows} unresolved={red} healthy={healthy} denials={atomic} raw={raw}"
        );
    }
    let phase = if legacy { "legacy" } else { "desired" };
    println!(
        "R84_GPU_ADDITIVE_DONE phase={phase} targets=14 unresolved={unresolved} healthy=22 denials=37 raw=237"
    );
    let expected = if legacy && std::env::var_os("TRIA_R84_GPU_ADDITIVE_EXPECT_OLD_RED").is_none() {
        14
    } else {
        0
    };
    assert_eq!(
        unresolved, expected,
        "R84 explicit native straight-alpha additive mesh capability"
    );
}
