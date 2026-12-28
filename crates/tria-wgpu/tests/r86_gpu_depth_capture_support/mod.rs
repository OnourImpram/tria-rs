//! R86 independent native opaque depth capture charts; no product implementation.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Draw, Frame, Material, NodeShadows, ShadingModel, SkinPalette, Texture,
    ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer, Stats, wgpu};

const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
type Color = [u8; 4];
type Rect = [u32; 4];
const BLACK: Color = [0, 0, 0, 255];
const RED: Color = [255, 0, 0, 255];
const GREEN: Color = [0, 255, 0, 255];
const BLUE: Color = [0, 0, 255, 255];
const SENTINEL: Color = [17, 83, 149, 211];
const SIZE: [u32; 2] = [64, 64];
const CENTER: Rect = [16, 16, 48, 48];

#[derive(Clone, Copy)]
struct Chart {
    name: &'static str,
    size: [u32; 2],
    instances: u32,
    draws: u32,
}
const CHARTS: [Chart; 13] = [
    Chart {
        name: "clear-empty",
        size: SIZE,
        instances: 0,
        draws: 0,
    },
    Chart {
        name: "near-red",
        size: SIZE,
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "far-then-near",
        size: SIZE,
        instances: 2,
        draws: 2,
    },
    Chart {
        name: "near-then-far",
        size: SIZE,
        instances: 2,
        draws: 2,
    },
    Chart {
        name: "equal-red-first",
        size: SIZE,
        instances: 2,
        draws: 1,
    },
    Chart {
        name: "equal-green-first",
        size: SIZE,
        instances: 2,
        draws: 1,
    },
    Chart {
        name: "at-near",
        size: SIZE,
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "at-far",
        size: SIZE,
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "hidden-near",
        size: SIZE,
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "reflected",
        size: SIZE,
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "perspective",
        size: SIZE,
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "odd-wide",
        size: [65, 33],
        instances: 1,
        draws: 1,
    },
    Chart {
        name: "odd-small",
        size: [17, 9],
        instances: 1,
        draws: 1,
    },
];

fn neutral(perspective: bool) -> Frame {
    // Independently authored conventional RH [0,1] clip matrix:
    // perspective near=1/far=3, f=1; orthographic near=1/far=9.
    let projection = if perspective {
        Mat4::from_cols([
            1., 0., 0., 0., 0., 1., 0., 0., 0., 0., -1.5, -1., 0., 0., -1.5, 0.,
        ])
    } else {
        Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 9.).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f
}

fn quad([left, bottom, right, top]: [f32; 4], z: f32) -> Arc<MeshData> {
    Arc::new(
        MeshData::from_vertices(
            [[left, bottom], [right, bottom], [right, top], [left, top]]
                .map(|[x, y]| Vertex {
                    position: Vec3::new(x, y, z),
                    normal: Vec3::Z,
                    uv: [0.; 2],
                })
                .to_vec(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    )
}

fn add(s: &mut Scene, f: &mut Frame, mesh: Arc<MeshData>, color: Color, model: Mat4, hidden: bool) {
    let id = s.add_root(Node::new("R86 authored static sheet")).unwrap();
    let draw = Draw::new(
        id,
        mesh,
        Arc::new(Material {
            base_color: color.map(|c| f32::from(c) / 255.),
            unlit: true,
            ..Default::default()
        }),
        model,
    )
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

fn sheet(s: &mut Scene, f: &mut Frame, rect: [f32; 4], z: f32, color: Color, hidden: bool) {
    add(s, f, quad(rect, z), color, Mat4::IDENTITY, hidden);
}

fn chart(c: Chart) -> Frame {
    let mut f = neutral(c.name == "perspective");
    let mut s = Scene::new();
    let center = [-0.5, -0.5, 0.5, 0.5];
    let outer = [-0.875, -0.875, 0.875, 0.875];
    match c.name {
        "clear-empty" => {}
        "near-red" => sheet(&mut s, &mut f, [-0.75, -0.75, 0.75, 0.75], -2., RED, false),
        "far-then-near" => {
            sheet(&mut s, &mut f, outer, -7., GREEN, false);
            sheet(&mut s, &mut f, center, -3., RED, false);
        }
        "near-then-far" => {
            sheet(&mut s, &mut f, center, -3., RED, false);
            sheet(&mut s, &mut f, outer, -7., GREEN, false);
        }
        "equal-red-first" | "equal-green-first" => {
            let shared = quad(center, -5.);
            let colors = if c.name == "equal-red-first" {
                [RED, GREEN]
            } else {
                [GREEN, RED]
            };
            for color in colors {
                add(&mut s, &mut f, shared.clone(), color, Mat4::IDENTITY, false);
            }
            assert!(Arc::ptr_eq(&f.draws[0].mesh, &f.draws[1].mesh));
        }
        "at-near" => sheet(&mut s, &mut f, center, -1., BLUE, false),
        "at-far" => sheet(&mut s, &mut f, center, -9., BLUE, false),
        "hidden-near" => {
            sheet(&mut s, &mut f, outer, -7., GREEN, false);
            sheet(&mut s, &mut f, center, -2., RED, true);
        }
        "reflected" => add(
            &mut s,
            &mut f,
            quad(center, -3.),
            BLUE,
            Mat4::from_scale(Vec3::new(-1., 1., 1.)),
            false,
        ),
        "perspective" => sheet(&mut s, &mut f, [-1., -1., 1., 1.], -2., BLUE, false),
        "odd-wide" => sheet(&mut s, &mut f, center, -5., GREEN, false),
        "odd-small" => sheet(&mut s, &mut f, center, -2., BLUE, false),
        _ => unreachable!(),
    }
    f.validate().unwrap();
    f
}

fn reference(c: Chart) -> (Vec<u8>, Vec<u8>) {
    // Explicit pixel rectangles and literal [0,1] hardware depth codes.
    // Do not project vertices, read the transient, or call another renderer.
    let mut rgba = Vec::new();
    let mut depth = Vec::new();
    let inside = |[l, t, r, b]: Rect, x, y| x >= l && x < r && y >= t && y < b;
    for y in 0..c.size[1] {
        for x in 0..c.size[0] {
            let center = inside(CENTER, x, y);
            let outer = inside([4, 4, 60, 60], x, y);
            let (color, d): (Color, f32) = match c.name {
                "near-red" if inside([8, 8, 56, 56], x, y) => (RED, 0.125),
                "far-then-near" | "near-then-far" if center => (RED, 0.25),
                "far-then-near" | "near-then-far" | "hidden-near" if outer => (GREEN, 0.75),
                "equal-red-first" if center => (RED, 0.5),
                "equal-green-first" if center => (GREEN, 0.5),
                "at-near" if center => (BLUE, 0.),
                "reflected" if center => (BLUE, 0.25),
                "perspective" if center => (BLUE, 0.75),
                "odd-wide" if inside([16, 8, 49, 25], x, y) => (GREEN, 0.5),
                "odd-small" if inside([4, 2, 13, 7], x, y) => (BLUE, 0.125),
                _ => (BLACK, 1.),
            };
            rgba.extend(color);
            depth.extend(d.to_le_bytes());
        }
    }
    (rgba, depth)
}

fn renderer(mode: &str, samples: u32, tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier1,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.format(), FORMAT);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    let a = r.adapter_info();
    if std::env::var_os("TRIA_R86_GPU_DEPTH_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R86_ADAPTER mode={mode} samples={samples} info={a:?}");
    r
}

fn extent([width, height]: [u32; 2]) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}
fn byte_len([w, h]: [u32; 2]) -> usize {
    (w * h * 4) as usize
}
fn target(
    r: &Renderer,
    size: [u32; 2],
    format: wgpu::TextureFormat,
    renderable: bool,
) -> wgpu::Texture {
    let mut usage = wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::COPY_DST;
    if renderable {
        usage |= wgpu::TextureUsages::RENDER_ATTACHMENT;
    }
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R86 caller-owned color target"),
        size: extent(size),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage,
        view_formats: &[],
    })
}
fn seed(r: &Renderer, t: &wgpu::Texture) {
    r.queue().write_texture(
        t.as_image_copy(),
        &SENTINEL.repeat((SIZE[0] * SIZE[1]) as usize),
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(SIZE[0] * 4),
            rows_per_image: Some(SIZE[1]),
        },
        extent(SIZE),
    );
}
fn staging(r: &Renderer, len: u64) -> wgpu::Buffer {
    r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R86 test-only complete staging"),
        size: len,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    })
}
fn mapped(r: &Renderer, b: &wgpu::Buffer) -> Vec<u8> {
    let slice = b.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.try_recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let bytes = slice.get_mapped_range().to_vec();
    b.unmap();
    bytes
}
fn color(r: &Renderer, t: &wgpu::Texture, size: [u32; 2]) -> Vec<u8> {
    let row = size[0] * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let b = staging(r, u64::from(stride) * u64::from(size[1]));
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    e.copy_texture_to_buffer(
        t.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &b,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(size[1]),
            },
        },
        extent(size),
    );
    r.queue().submit([e.finish()]);
    let raw = mapped(r, &b);
    let mut out = Vec::with_capacity(byte_len(size));
    for y in 0..size[1] {
        let begin = (y * stride) as usize;
        out.extend_from_slice(&raw[begin..begin + row as usize]);
    }
    assert_eq!(out.len(), byte_len(size));
    out
}
fn sampled_depth(r: &Renderer, view: &wgpu::TextureView, size: [u32; 2]) -> Vec<u8> {
    // A real independent same-device compute consumer of the public sampled
    // view only. No access to the private texture or renderer transient.
    const SHADER: &str = r#"
@group(0) @binding(0) var depth_map: texture_depth_2d;
@group(0) @binding(1) var<storage, read_write> pixels: array<u32>;
@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
    let dim = textureDimensions(depth_map, 0);
    if id.x >= dim.x || id.y >= dim.y { return; }
    if id.x == 0u && id.y == 0u {
        pixels[0] = dim.x;
        pixels[1] = dim.y;
    }
    pixels[2u + id.y * dim.x + id.x] =
        bitcast<u32>(textureLoad(depth_map, vec2<i32>(id.xy), 0));
}
"#;
    let d = r.device();
    let len = byte_len(size) as u64 + 8;
    let storage = d.create_buffer(&wgpu::BufferDescriptor {
        label: Some("R86 test depth consumer"),
        size: len,
        usage: wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_SRC,
        mapped_at_creation: false,
    });
    let b = staging(r, len);
    let module = d.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("R86 texture_depth_2d consumer"),
        source: wgpu::ShaderSource::Wgsl(SHADER.into()),
    });
    let p = d.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
        label: Some("R86 test depth consumer"),
        layout: None,
        module: &module,
        entry_point: Some("main"),
        compilation_options: Default::default(),
        cache: None,
    });
    let group = d.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("R86 sampled-view-only"),
        layout: &p.get_bind_group_layout(0),
        entries: &[
            wgpu::BindGroupEntry {
                binding: 0,
                resource: wgpu::BindingResource::TextureView(view),
            },
            wgpu::BindGroupEntry {
                binding: 1,
                resource: storage.as_entire_binding(),
            },
        ],
    });
    let mut e = d.create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    {
        let mut pass = e.begin_compute_pass(&wgpu::ComputePassDescriptor {
            label: None,
            timestamp_writes: None,
        });
        pass.set_pipeline(&p);
        pass.set_bind_group(0, &group, &[]);
        pass.dispatch_workgroups(size[0].div_ceil(8), size[1].div_ceil(8), 1);
    }
    e.copy_buffer_to_buffer(&storage, 0, &b, 0, len);
    r.queue().submit([e.finish()]);
    let raw = mapped(r, &b);
    assert_eq!(raw.len(), byte_len(size) + 8);
    assert_eq!(
        [
            u32::from_le_bytes(raw[0..4].try_into().unwrap()),
            u32::from_le_bytes(raw[4..8].try_into().unwrap()),
        ],
        size,
        "actual sampled texture dimensions"
    );
    raw[8..].to_vec()
}
fn record(mode: &str, name: &str, role: &str, ext: &str, size: [u32; 2], raw: &[u8]) {
    assert_eq!(raw.len(), byte_len(size));
    if let Some(dir) = std::env::var_os("TRIA_R86_GPU_DEPTH_EVIDENCE") {
        let dir = PathBuf::from(dir).join(mode);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{name}-{role}.{ext}"));
        assert!(!path.exists());
        std::fs::write(path, raw).unwrap();
    }
}
fn stats(s: Stats, c: Chart) {
    assert_eq!(
        (s.instances, s.triangles, s.color_draws, s.shadow_draws),
        (c.instances, u64::from(c.instances) * 2, c.draws, 0),
        "{}",
        c.name
    );
}
fn ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture, c: Chart) -> Vec<u8> {
    stats(r.render(f, t).unwrap(), c);
    color(r, t, c.size)
}

type Route<C> = fn(&mut Renderer, &Frame, &wgpu::Texture) -> Result<(Stats, C), &'static str>;
type View<C> = fn(&C) -> &wgpu::TextureView;
fn capture<C>(
    r: &mut Renderer,
    c: Chart,
    f: &Frame,
    t: &wgpu::Texture,
    route: Route<C>,
    view: View<C>,
) -> (C, Vec<u8>, Vec<u8>) {
    let (s, cap) = route(r, f, t).unwrap();
    stats(s, c);
    let rgba = color(r, t, c.size);
    let depth = sampled_depth(r, view(&cap), c.size);
    let (want_rgba, want_depth) = reference(c);
    assert_eq!(rgba, want_rgba, "{} full capture color", c.name);
    assert_eq!(depth, want_depth, "{} exact sampled depth words", c.name);
    (cap, rgba, depth)
}

const DENIALS: [(&str, &str); 18] = [
    ("nonopaque-clear", "UnsupportedFrame"),
    ("bloom", "UnsupportedFrame"),
    ("jitter", "UnsupportedFrame"),
    ("hidden-selected", "UnsupportedFrame"),
    ("caster", "UnsupportedFrame"),
    ("blend", "UnsupportedFrame"),
    ("mask", "UnsupportedFrame"),
    ("transmission", "UnsupportedFrame"),
    ("lit", "UnsupportedFrame"),
    ("texture", "UnsupportedFrame"),
    ("authored-custom", "UnsupportedFrame"),
    ("skin", "UnsupportedFrame"),
    ("morph", "UnsupportedFrame"),
    ("line", "UnsupportedFrame"),
    ("point", "UnsupportedFrame"),
    ("invalid-clear", "Frame"),
    ("wrong-format", "InvalidTarget"),
    ("missing-render-usage", "InvalidTarget"),
];
fn denied_frame(name: &str) -> (Frame, wgpu::TextureFormat, bool) {
    let mut f = chart(CHARTS[1]);
    let mut format = FORMAT;
    let mut renderable = true;
    match name {
        "nonopaque-clear" => f.clear[3] = 0.5,
        "bloom" => f.post_process.bloom_enabled = true,
        "jitter" => f.apply_subpixel_jitter([0.125, -0.125]).unwrap(),
        "hidden-selected" => {
            f.draws[0].selected = true;
            f.draws[0].layer_mask = 0;
        }
        "caster" => f.draws[0].shadows.cast = true,
        "blend" => {
            let m = Arc::make_mut(&mut f.draws[0].material);
            m.blend = true;
            m.base_color[3] = 0.5;
        }
        "mask" => Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = Some(0.5),
        "transmission" => Arc::make_mut(&mut f.draws[0].material).transmission = 0.5,
        "lit" => Arc::make_mut(&mut f.draws[0].material).unlit = false,
        "texture" => {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()))
        }
        "authored-custom" => {
            let source = CustomShaderSource::new(
                "R86 authored custom control",
                "@fragment fn fs_main() -> @location(0) vec4<f32> {return vec4<f32>(1.0);}",
            );
            let mut stage = tria_render::Stage::default();
            let id = stage.register_shader(source.clone());
            assert!(f.custom_shaders.insert(id, Arc::new(source)).is_none());
            Arc::make_mut(&mut f.draws[0].material).shading_model = ShadingModel::CustomShader(id);
        }
        "skin" => {
            f.draws[0].mesh = Arc::new(
                (*f.draws[0].mesh)
                    .clone()
                    .with_skinning(vec![[0; 4]; 4], vec![[1., 0., 0., 0.]; 4])
                    .unwrap(),
            );
            f.skin_palettes.push(SkinPalette::new(vec![Mat4::IDENTITY]));
            f.draws[0].skin_index = Some(0);
        }
        "morph" => {
            f.draws[0].mesh = Arc::new(
                (*f.draws[0].mesh)
                    .clone()
                    .with_morph_targets(vec![MorphTarget {
                        position_deltas: vec![[0.; 3]; 4],
                        ..Default::default()
                    }])
                    .unwrap(),
            );
            f.draws[0].morph_weights = vec![1.];
        }
        "line" | "point" => {
            let topology = if name == "line" {
                Topology::LineList
            } else {
                Topology::PointList
            };
            f.draws[0].mesh = Arc::new(
                MeshData::from_vertices_with_topology(
                    f.draws[0].mesh.vertices().to_vec(),
                    vec![0, 1, 2, 3],
                    topology,
                )
                .unwrap(),
            );
        }
        "invalid-clear" => f.clear[0] = f32::NAN,
        "wrong-format" => format = wgpu::TextureFormat::Rgba8Unorm,
        "missing-render-usage" => renderable = false,
        "full4" | "tier1" | "consumed-backend" => {}
        _ => unreachable!(),
    }
    assert_eq!(f.validate().is_err(), name == "invalid-clear", "{name}");
    (f, format, renderable)
}
fn denial<C>(r: &mut Renderer, mode: &str, name: &str, expected: &str, route: Option<Route<C>>) {
    let (f, format, renderable) = denied_frame(name);
    let t = target(r, SIZE, format, renderable);
    seed(r, &t);
    let before = color(r, &t, SIZE);
    assert_eq!(before, SENTINEL.repeat((SIZE[0] * SIZE[1]) as usize));
    if name == "consumed-backend" {
        // A genuine validation callback, deliberately consumed exactly once.
        let _invalid = r
            .device()
            .create_shader_module(wgpu::ShaderModuleDescriptor {
                label: Some("R86 actual consumed diagnostic"),
                source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
            });
        let _ = r.device().poll(wgpu::Maintain::Wait);
        assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
        assert!(r.check_errors().is_ok());
        println!("R86_BACKEND real_callback=true consumed_once=true");
    }
    let observed = if let Some(route) = route {
        match route(r, &f, &t) {
            Err(got) => {
                assert_eq!(got, expected, "{name}");
                got
            }
            Ok(_) => panic!("{name} incorrectly admitted"),
        }
    } else {
        "not-called"
    };
    let after = color(r, &t, SIZE);
    assert_eq!(before, after);
    record(mode, name, "deny-before", "rgba", SIZE, &before);
    record(mode, name, "deny-after", "rgba", SIZE, &after);
    println!(
        "R86_DENIAL mode={mode} name={name} expected={expected} observed={observed} unchanged=true"
    );
}

fn lifecycle<C>(r: &mut Renderer, route: Route<C>, view: View<C>) {
    let a = CHARTS[1];
    let b = CHARTS[11];
    let fa = chart(a);
    let fb = chart(b);
    let ta = target(r, a.size, FORMAT, true);
    let tb = target(r, b.size, FORMAT, true);
    let (ca, _, _) = capture(r, a, &fa, &ta, route, view);
    let (cb, _, _) = capture(r, b, &fb, &tb, route, view);
    let (_, da) = reference(a);
    let (_, db) = reference(b);
    let raw = sampled_depth(r, view(&ca), a.size);
    assert_eq!(raw, da);
    record(
        "full1",
        "ownership-a-after-b",
        "depth",
        "f32le",
        a.size,
        &raw,
    );
    // A cloned sampled view remains valid even after its original owner
    // handle is dropped; later ordinary rendering must not overwrite it.
    let va: wgpu::TextureView = view(&ca).clone();
    drop(ca);
    let changed = CHARTS[4];
    let _ = ordinary(r, &chart(changed), &ta, changed);
    let raw = sampled_depth(r, &va, a.size);
    assert_eq!(raw, da);
    record(
        "full1",
        "ownership-a-after-ordinary",
        "depth",
        "f32le",
        a.size,
        &raw,
    );
    r.clear_cache();
    let resized = CHARTS[12];
    let tr = target(r, resized.size, FORMAT, true);
    let (_, rgba, _) = capture(r, resized, &chart(resized), &tr, route, view);
    assert_eq!(rgba, reference(resized).0);
    let ra = sampled_depth(r, &va, a.size);
    let rb = sampled_depth(r, view(&cb), b.size);
    assert_eq!(ra, da);
    assert_eq!(rb, db);
    record(
        "full1",
        "ownership-a-after-clear-resize",
        "depth",
        "f32le",
        a.size,
        &ra,
    );
    record(
        "full1",
        "ownership-b-after-clear-resize",
        "depth",
        "f32le",
        b.size,
        &rb,
    );
    println!(
        "R86_OWNERSHIP retained_handle=true cloned_view_after_owner_drop=true after_clear_resize=true samples=4"
    );
}

pub fn run<C>(route: Option<Route<C>>, view: Option<View<C>>) {
    assert_eq!(route.is_some(), view.is_some());
    let desired = route.is_some();
    let mut r = renderer("full1", 1, false);
    for c in CHARTS {
        let f = chart(c);
        let t = target(&r, c.size, FORMAT, true);
        let (want_rgba, want_depth) = reference(c);
        let actual = ordinary(&mut r, &f, &t, c);
        assert_eq!(actual, want_rgba, "{} actual ordinary color", c.name);
        record("full1", c.name, "ordinary", "rgba", c.size, &actual);
        record(
            "full1",
            c.name,
            "reference-color",
            "rgba",
            c.size,
            &want_rgba,
        );
        record(
            "full1",
            c.name,
            "reference-depth",
            "f32le",
            c.size,
            &want_depth,
        );
        if let (Some(route), Some(view)) = (route, view) {
            let (first, rgba, depth) = capture(&mut r, c, &f, &t, route, view);
            let (_second, repeat_rgba, repeat_depth) = capture(&mut r, c, &f, &t, route, view);
            assert_eq!(sampled_depth(&r, view(&first), c.size), depth);
            for (role, ext, raw) in [
                ("capture-color", "rgba", rgba),
                ("capture-depth", "f32le", depth),
                ("repeat-color", "rgba", repeat_rgba),
                ("repeat-depth", "f32le", repeat_depth),
            ] {
                record("full1", c.name, role, ext, c.size, &raw);
            }
        }
        println!(
            "R86_CHART name={} w={} h={} instances={} draws={} ordinary_exact=true actual_sampled={desired}",
            c.name, c.size[0], c.size[1], c.instances, c.draws
        );
    }
    for (name, expected) in DENIALS {
        denial(&mut r, "full1", name, expected, route);
    }
    denial(&mut r, "full1", "consumed-backend", "Backend", route);
    if let (Some(route), Some(view)) = (route, view) {
        let c = CHARTS[1];
        let f = chart(c);
        let t = target(&r, SIZE, FORMAT, true);
        let (_, rgba, depth) = capture(&mut r, c, &f, &t, route, view);
        record("full1", "backend-recovery", "color", "rgba", SIZE, &rgba);
        record("full1", "backend-recovery", "depth", "f32le", SIZE, &depth);
        println!("R86_RECOVERY captured=true exact=true");
        lifecycle(&mut r, route, view);
    }
    for (mode, samples, tier1, expected) in [
        ("full4", 4, false, "UnsupportedSamples"),
        ("tier1", 1, true, "UnsupportedTier"),
    ] {
        let mut r = renderer(mode, samples, tier1);
        let c = CHARTS[1];
        let f = chart(c);
        let t = target(&r, SIZE, FORMAT, true);
        let actual = ordinary(&mut r, &f, &t, c);
        let repeat = ordinary(&mut r, &f, &t, c);
        let want = reference(c).0;
        assert_eq!(actual, want);
        assert_eq!(repeat, want);
        for (role, raw) in [
            ("ordinary", actual),
            ("repeat", repeat),
            ("reference-color", want),
        ] {
            record(mode, "ordinary-control", role, "rgba", SIZE, &raw);
        }
        println!("R86_ORDINARY_CONTROL mode={mode} exact=true");
        denial(&mut r, mode, mode, expected, route);
    }
    println!(
        "R86_TERMINAL desired={desired} charts=13 actual_capture_charts={} typed_denials={} ordinary_controls=2 reference_only_old={}",
        if desired { 13 } else { 0 },
        if desired { 21 } else { 0 },
        !desired
    );
}
