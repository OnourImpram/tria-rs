//! R78 native GPU color-write suppression, frozen independent ordinary/depth chronology controls.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, Texture, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

const SIZE: u32 = 64;
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
type Color = [u8; 4];
type Rect = [u32; 4];
const BLACK: Color = [0, 0, 0, 255];
const RED: Color = [255, 0, 0, 255];
const BLUE: Color = [0, 0, 255, 255];
const GREEN: Color = [0, 255, 0, 255];
const FRACTIONAL: Color = [0, 0, 255, 96];
const FULL: Rect = [0, 0, 64, 64];
const PROXY: Rect = [16, 16, 48, 48];
const CENTER: Rect = [24, 24, 40, 40];
const LEFT: Rect = [8, 16, 24, 48];
const MIDDLE: Rect = [24, 16, 40, 48];
const RIGHT: Rect = [40, 16, 56, 48];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    requests: &'static [usize],
    instances: u32,
    old_batches: u32,
    new_batches: u32,
    target: bool,
}

const CASES: [Case; 12] = [
    Case {
        name: "early-proxy",
        requests: &[0],
        instances: 2,
        old_batches: 2,
        new_batches: 2,
        target: true,
    },
    Case {
        name: "late-proxy",
        requests: &[1],
        instances: 2,
        old_batches: 2,
        new_batches: 2,
        target: true,
    },
    Case {
        name: "near-first",
        requests: &[1],
        instances: 3,
        old_batches: 3,
        new_batches: 3,
        target: false,
    },
    Case {
        name: "near-after",
        requests: &[0],
        instances: 3,
        old_batches: 3,
        new_batches: 3,
        target: true,
    },
    Case {
        name: "equal-depth",
        requests: &[0],
        instances: 2,
        old_batches: 2,
        new_batches: 2,
        target: true,
    },
    Case {
        name: "backface-single",
        requests: &[0],
        instances: 2,
        old_batches: 2,
        new_batches: 2,
        target: false,
    },
    Case {
        name: "backface-double",
        requests: &[0],
        instances: 2,
        old_batches: 2,
        new_batches: 2,
        target: true,
    },
    Case {
        name: "hidden-proxy",
        requests: &[0],
        instances: 1,
        old_batches: 1,
        new_batches: 1,
        target: false,
    },
    Case {
        name: "fractional-clear",
        requests: &[0],
        instances: 1,
        old_batches: 1,
        new_batches: 1,
        target: true,
    },
    Case {
        name: "reflected-single",
        requests: &[0],
        instances: 2,
        old_batches: 2,
        new_batches: 2,
        target: true,
    },
    Case {
        name: "shared-group",
        requests: &[3, 1],
        instances: 4,
        old_batches: 2,
        new_batches: 4,
        target: true,
    },
    Case {
        name: "packed-chronology",
        requests: &[2],
        instances: 3,
        old_batches: 2,
        new_batches: 3,
        target: true,
    },
];

fn frame() -> Frame {
    let eye = Vec3::ZERO;
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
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

fn quad([x0, y0, x1, y1]: Rect, z: f32, reverse: bool) -> Arc<MeshData> {
    let x = |p| p as f32 / 32.0 - 1.0;
    let y = |p| 1.0 - p as f32 / 32.0;
    let indices = if reverse {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    Arc::new(
        MeshData::from_vertices(
            [
                [x(x0), y(y1)],
                [x(x1), y(y1)],
                [x(x1), y(y0)],
                [x(x0), y(y0)],
            ]
            .into_iter()
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z),
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .collect(),
            indices,
        )
        .unwrap(),
    )
}

fn material(c: Color, double_sided: bool) -> Arc<Material> {
    Arc::new(Material {
        base_color: c.map(|v| f32::from(v) / 255.0),
        unlit: true,
        double_sided,
        ..Default::default()
    })
}

fn add(
    s: &mut Scene,
    f: &mut Frame,
    mesh: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    mask: u32,
) {
    let id = s.add_root(Node::new("R78 static plain unlit")).unwrap();
    f.draws.push(
        Draw::new(id, mesh, mat, model)
            .unwrap()
            .with_layer_mask(mask)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}

fn piece(s: &mut Scene, f: &mut Frame, rect: Rect, z: f32, c: Color) {
    add(
        s,
        f,
        quad(rect, z, false),
        material(c, false),
        Mat4::IDENTITY,
        u32::MAX,
    );
}

fn case_frame(c: Case) -> Frame {
    let mut f = frame();
    let mut s = Scene::new();
    match c.name {
        "early-proxy" | "equal-depth" | "near-after" => {
            piece(&mut s, &mut f, PROXY, -2.0, RED);
            piece(
                &mut s,
                &mut f,
                FULL,
                if c.name == "equal-depth" { -2.0 } else { -4.0 },
                BLUE,
            );
            if c.name == "near-after" {
                piece(&mut s, &mut f, CENTER, -1.5, GREEN);
            }
        }
        "late-proxy" | "near-first" => {
            if c.name == "near-first" {
                piece(&mut s, &mut f, FULL, -1.5, GREEN);
            } else {
                piece(&mut s, &mut f, FULL, -4.0, BLUE);
            }
            piece(&mut s, &mut f, PROXY, -2.0, RED);
            if c.name == "near-first" {
                piece(&mut s, &mut f, FULL, -4.0, BLUE);
            }
        }
        "backface-single" | "backface-double" | "hidden-proxy" | "reflected-single" => {
            let reverse = c.name.starts_with("backface-");
            let model = if c.name == "reflected-single" {
                Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0))
            } else {
                Mat4::IDENTITY
            };
            add(
                &mut s,
                &mut f,
                quad(PROXY, -2.0, reverse),
                material(RED, c.name == "backface-double"),
                model,
                if c.name == "hidden-proxy" {
                    0
                } else {
                    u32::MAX
                },
            );
            piece(&mut s, &mut f, FULL, -4.0, BLUE);
        }
        "fractional-clear" => {
            f.clear = [0.0, 0.0, 1.0, 0.375];
            piece(&mut s, &mut f, PROXY, -2.0, RED);
        }
        "shared-group" => {
            // Hidden earlier original ordinal0; original 1/2/3 same Arc and key.
            add(
                &mut s,
                &mut f,
                quad(FULL, -1.5, false),
                material(GREEN, false),
                Mat4::IDENTITY,
                0,
            );
            let mesh = quad(MIDDLE, -2.0, false);
            let mat = material(RED, false);
            for x in [-0.5, 0.0, 0.5] {
                add(
                    &mut s,
                    &mut f,
                    mesh.clone(),
                    mat.clone(),
                    Mat4::from_translation(Vec3::new(x, 0.0, 0.0)),
                    u32::MAX,
                );
            }
            assert!(
                f.draws[1..4]
                    .windows(2)
                    .all(|w| Arc::ptr_eq(&w[0].mesh, &w[1].mesh)
                        && Arc::ptr_eq(&w[0].material, &w[1].material))
            );
            piece(&mut s, &mut f, FULL, -4.0, BLUE);
        }
        "packed-chronology" => {
            // Authored A1, B, A2; existing GPU packs shared A1,A2 before B.
            // A2 is an invisible near proxy on the right. CPU authored order
            // retains earlier B blue there; GPU packed order blocks later B.
            let mesh = quad(MIDDLE, -2.0, false);
            let mat = material(RED, false);
            add(
                &mut s,
                &mut f,
                mesh.clone(),
                mat.clone(),
                Mat4::from_translation(Vec3::new(-0.5, 0.0, 0.0)),
                u32::MAX,
            );
            piece(&mut s, &mut f, FULL, -4.0, BLUE);
            add(
                &mut s,
                &mut f,
                mesh,
                mat,
                Mat4::from_translation(Vec3::new(0.5, 0.0, 0.0)),
                u32::MAX,
            );
            assert!(
                Arc::ptr_eq(&f.draws[0].mesh, &f.draws[2].mesh)
                    && Arc::ptr_eq(&f.draws[0].material, &f.draws[2].material)
            );
        }
        _ => unreachable!(),
    }
    f.validate().unwrap();
    f
}

// Literal independent rectangle chart. Not a simulation of renderer depth or
// batching; each case is a closed-form expected color result.
fn chart(c: Case, desired: bool, cpu: bool) -> (Color, Vec<(Rect, Color)>) {
    let mut layers = Vec::new();
    let clear = if c.name == "fractional-clear" {
        FRACTIONAL
    } else {
        BLACK
    };
    if c.name == "near-first" {
        layers.push((FULL, GREEN));
    } else if c.name == "fractional-clear" {
        if !desired {
            layers.push((PROXY, RED));
        }
    } else {
        layers.push((FULL, BLUE));
        match c.name {
            "backface-single" | "hidden-proxy" => {}
            "shared-group" => {
                for r in [LEFT, MIDDLE, RIGHT] {
                    layers.push((r, if desired && r != MIDDLE { BLACK } else { RED }));
                }
            }
            "packed-chronology" => {
                layers.push((LEFT, RED));
                layers.push((
                    RIGHT,
                    if !desired {
                        RED
                    } else if cpu {
                        BLUE
                    } else {
                        BLACK
                    },
                ));
            }
            _ => {
                layers.push((
                    PROXY,
                    if !desired {
                        RED
                    } else if c.name == "late-proxy" {
                        BLUE
                    } else {
                        BLACK
                    },
                ));
                if c.name == "near-after" {
                    layers.push((CENTER, GREEN));
                }
            }
        }
    }
    (clear, layers)
}

fn literal(c: Case, desired: bool, cpu: bool) -> Vec<u8> {
    let (clear, layers) = chart(c, desired, cpu);
    let mut out = vec![0; (SIZE * SIZE * 4) as usize];
    for p in out.as_chunks_mut::<4>().0 {
        *p = clear;
    }
    for ([x0, y0, x1, y1], col) in layers {
        for y in y0..y1 {
            for x in x0..x1 {
                let i = ((y * SIZE + x) * 4) as usize;
                out[i..i + 4].copy_from_slice(&col);
            }
        }
    }
    out
}

fn reference(c: Case, desired: bool) -> Frame {
    let mut f = frame();
    let mut s = Scene::new();
    if c.name == "fractional-clear" {
        f.clear = [0.0, 0.0, 1.0, 0.375];
    }
    let (_, layers) = chart(c, desired, false);
    // Geometry-only reference. No invisible draws or shared batching.
    for (i, (r, color)) in layers.into_iter().enumerate() {
        piece(&mut s, &mut f, r, -4.0 + 0.5 * i as f32, color);
    }
    f.validate().unwrap();
    f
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

fn write_raw(name: &str, kind: &str, bytes: &[u8]) {
    if let Some(d) = std::env::var_os("TRIA_R78_GPU_DEPTH_EVIDENCE") {
        let root = std::path::PathBuf::from(d);
        std::fs::create_dir_all(&root).unwrap();
        let p = root.join(format!("{name}.{kind}"));
        assert!(!p.exists(), "duplicate evidence {p:?}");
        std::fs::write(p, bytes).unwrap();
    }
}

fn write_rgba(name: &str, b: &[u8]) {
    assert_eq!(b.len(), (SIZE * SIZE * 4) as usize);
    write_raw(name, "rgba", b);
}

fn cpu() {
    for c in CASES {
        let f = case_frame(c);
        let mut old = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        let mut new = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        old.render_with_workers(&f, 1).unwrap();
        new.render_with_depth_only_draws(&f, c.requests, 4).unwrap();
        let a = old.pixels().as_flattened();
        let b = new.pixels().as_flattened();
        assert_eq!(a, literal(c, false, true));
        assert_eq!(b, literal(c, true, true));
        assert_eq!(
            old.depth(),
            new.depth(),
            "depth-only preserves ordinary accepted depth"
        );
        assert!(
            old.depth()
                .iter()
                .all(|v| [0.125, 0.25, 0.75, 1.0].contains(v))
        );
        write_rgba(&format!("cpu-{}-ordinary", c.name), a);
        write_rgba(&format!("cpu-{}-depth-only", c.name), b);
        for (role, depth) in [("ordinary", old.depth()), ("depth-only", new.depth())] {
            let bytes: Vec<u8> = depth.iter().flat_map(|x| x.to_le_bytes()).collect();
            write_raw(&format!("cpu-{}-{role}", c.name), "f32le", &bytes);
        }
        println!(
            "R78_GPU_DEPTH_CPU case={} gap={} depth_exact=true packed_distinct={}",
            c.name,
            gap(a, b),
            c.name == "packed-chronology"
        );
    }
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
    println!("R78_GPU_DEPTH_ADAPTER mode={mode} role={role} tier={tier:?} samples={samples} {a:?}");
    r
}
fn extent() -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: SIZE,
        height: SIZE,
        depth_or_array_layers: 1,
    }
}
fn target(r: &Renderer, format: wgpu::TextureFormat) -> wgpu::Texture {
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R78 observation target"),
        size: extent(),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT
            | wgpu::TextureUsages::COPY_DST
            | wgpu::TextureUsages::COPY_SRC,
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
fn upload(r: &Renderer, t: &wgpu::Texture, b: &[u8]) {
    r.queue().write_texture(
        t.as_image_copy(),
        b,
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
        label: Some("R78 observation only"),
        size: u64::from(SIZE * SIZE * 4),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R78 observation only"),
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
    let out = s.get_mapped_range().to_vec();
    buffer.unmap();
    out
}
fn ordinary(r: &mut Renderer, f: &Frame) -> Vec<u8> {
    r.render_to_rgba(f, SIZE, SIZE).unwrap().rgba
}

const DENIALS: [(&str, &str); 16] = [
    ("ordinal", "InvalidDraw"),
    ("duplicate", "DuplicateDraw"),
    ("budget", "TooManyDraws"),
    ("texture", "UnsupportedDraw"),
    ("mask", "UnsupportedDraw"),
    ("blend", "UnsupportedDraw"),
    ("optical", "UnsupportedDraw"),
    ("posed", "UnsupportedDraw"),
    ("selected", "UnsupportedDraw"),
    ("caster", "UnsupportedDraw"),
    ("factor-alpha", "UnsupportedDraw"),
    ("vertex-alpha", "UnsupportedDraw"),
    ("mixed-group", "UnsupportedDraw"),
    ("post", "UnsupportedFrame"),
    ("invalid-frame", "Frame"),
    ("wrong-target", "InvalidTarget"),
];
type RouteResult = Result<Stats, &'static str>;
fn denials(
    r: &mut Renderer,
    mode: &str,
    legacy: bool,
    route: &mut impl FnMut(&mut Renderer, &Frame, &wgpu::Texture, &[usize]) -> RouteResult,
) {
    for (name, error) in DENIALS {
        let mut f = case_frame(CASES[0]);
        let mut q = vec![0];
        let mut format = FORMAT;
        match name {
            "ordinal" => q[0] = usize::MAX,
            "duplicate" => q.push(0),
            "budget" => q = vec![0; 257],
            "texture" => {
                Arc::make_mut(&mut f.draws[0].material).texture =
                    Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()))
            }
            "mask" => Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = Some(0.5),
            "blend" => Arc::make_mut(&mut f.draws[0].material).blend = true,
            "optical" => Arc::make_mut(&mut f.draws[0].material).transmission = 0.5,
            "posed" => f.draws[0].morph_weights = vec![0.25],
            "selected" => f.draws[0].selected = true,
            "caster" => f.draws[0].shadows.cast = true,
            "factor-alpha" => Arc::make_mut(&mut f.draws[0].material).base_color[3] = 0.5,
            "vertex-alpha" => Arc::make_mut(&mut f.draws[0].mesh)
                .set_colors(Some(vec![[1.0, 1.0, 1.0, 0.5]; 4]))
                .unwrap(),
            "mixed-group" => {
                // Same mesh/key as bound draw; an unbound lit row prevents the
                // ordinary group's static plain unlit proof.
                let mut d = f.draws[1].clone();
                d.mesh = f.draws[0].mesh.clone();
                Arc::make_mut(&mut d.material).unlit = false;
                f.draws[1] = d;
            }
            "post" => f.post_process.ssao_enabled = true,
            "invalid-frame" => f.clear[0] = f32::NAN,
            "wrong-target" => format = wgpu::TextureFormat::Rgba8Unorm,
            _ => unreachable!(),
        }
        assert_eq!(
            f.validate().is_err(),
            name == "invalid-frame",
            "{name} portable validation"
        );
        let t = target(r, format);
        let s = sentinel();
        upload(r, &t, &s);
        let a = read(r, &t);
        assert_eq!(a, s);
        let observed = if legacy {
            "not-called"
        } else {
            let e = route(r, &f, &t, &q).unwrap_err();
            assert_eq!(e, error, "{name} typed denial");
            e
        };
        let b = read(r, &t);
        assert_eq!(a, b);
        write_rgba(&format!("{mode}-deny-{name}-before"), &a);
        write_rgba(&format!("{mode}-deny-{name}-after"), &b);
        println!(
            "R78_GPU_DEPTH_DENIAL mode={mode} case={name} expected={error} observed={observed} unchanged=true"
        );
    }
}

pub fn run(
    legacy: bool,
    mut route: impl FnMut(&mut Renderer, &Frame, &wgpu::Texture, &[usize]) -> RouteResult,
) {
    cpu();
    let mut unresolved = 0;
    for (mode, samples, forced) in [("full1", 1, false), ("full4", 4, false), ("tier1", 1, true)] {
        let mut r = renderer(mode, "actual", samples, forced);
        let mut ref_r = renderer(mode, "reference", samples, forced);
        let mut red = 0;
        for c in CASES {
            let f = case_frame(c);
            let old = ordinary(&mut r, &f);
            let a = ordinary(&mut ref_r, &reference(c, false));
            let b = ordinary(&mut ref_r, &reference(c, true));
            assert_eq!(old, literal(c, false, false));
            assert_eq!(a, old);
            assert_eq!(b, literal(c, true, false));
            let t = target(&r, FORMAT);
            let empty_stats = route(&mut r, &f, &t, &[]).unwrap();
            assert_eq!(empty_stats.color_draws, c.old_batches);
            let empty = read(&r, &t);
            assert_eq!(empty, old);
            let stats = route(&mut r, &f, &t, c.requests).unwrap();
            let expected_batches = if legacy { c.old_batches } else { c.new_batches };
            assert_eq!(
                (
                    stats.instances,
                    stats.triangles,
                    stats.shadow_draws,
                    stats.color_draws
                ),
                (c.instances, u64::from(c.instances) * 2, 0, expected_batches),
                "{mode}/{}",
                c.name
            );
            let actual = read(&r, &t);
            assert_eq!(&actual, if legacy { &a } else { &b });
            let missing = gap(&actual, &b);
            assert_eq!(missing > 0, legacy && c.target);
            red += u32::from(missing > 0);
            for (role, img) in [
                ("ordinary", &old),
                ("reference-old", &a),
                ("reference-new", &b),
                ("empty", &empty),
                ("actual", &actual),
            ] {
                write_rgba(&format!("{mode}-{}-{role}", c.name), img);
            }
            println!(
                "R78_GPU_DEPTH_ROW mode={mode} case={} target={} gap={missing} exact=true empty=true instances={} batches={expected_batches}",
                c.name, c.target, c.instances
            );
            if c.name == "shared-group" {
                for stage in ["warm", "after-clear"] {
                    if stage == "after-clear" {
                        r.clear_cache();
                    }
                    let stats = route(&mut r, &f, &t, c.requests).unwrap();
                    assert_eq!(
                        (
                            stats.instances,
                            stats.triangles,
                            stats.shadow_draws,
                            stats.color_draws
                        ),
                        (4, 8, 0, expected_batches)
                    );
                    let img = read(&r, &t);
                    assert_eq!(img, actual);
                    write_rgba(&format!("{mode}-shared-group-{stage}"), &img);
                    println!(
                        "R78_GPU_DEPTH_REPEAT mode={mode} case=shared-group stage={stage} gap={missing} exact=true batches={expected_batches}"
                    );
                }
            }
        }
        denials(&mut r, mode, legacy, &mut route);
        let after = ordinary(&mut r, &case_frame(CASES[0]));
        assert_eq!(after, literal(CASES[0], false, false));
        write_rgba(&format!("{mode}-ordinary-after"), &after);
        assert_eq!(red, if legacy { 9 } else { 0 });
        unresolved += red;
        println!(
            "R78_GPU_DEPTH_MODE mode={mode} targets=9 unresolved={red} healthy=3 denials=16 raw=95"
        );
    }
    let phase = if legacy { "legacy" } else { "desired" };
    println!(
        "R78_GPU_DEPTH_DONE phase={phase} targets=27 unresolved={unresolved} healthy=9 denials=48 raw=333"
    );
    let expected = if legacy && std::env::var_os("TRIA_R78_EXPECT_OLD_RED").is_none() {
        27
    } else {
        0
    };
    assert_eq!(
        unresolved, expected,
        "R78 explicit native invisible depth occlusion capability"
    );
}
