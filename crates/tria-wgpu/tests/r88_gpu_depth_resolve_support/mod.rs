//! R88 Full4 explicit minimum captured depth, independent color-coverage oracle.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, Texture, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{
    GpuDepthCapture, GpuDepthCaptureError, GpuError, Options, RenderTier, Renderer, Stats, wgpu,
};

const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const SIZE: [u32; 2] = [64, 64];
const SENTINEL: [u8; 4] = [17, 83, 149, 211];
const SRGB: [u8; 5] = [0, 137, 187, 225, 255];
type Rect = [f32; 4]; // screen-space edge coordinates, y downward
type Route =
    fn(&mut Renderer, &Frame, &wgpu::Texture) -> Result<(Stats, GpuDepthCapture), &'static str>;

#[derive(Clone, Copy)]
struct Chart {
    name: &'static str,
    size: [u32; 2],
    red: Option<Rect>,
    blue: Option<Rect>,
    red_z: f32,
    blue_z: f32,
    blue_first: bool,
    hidden_red: bool,
    reflect_red: bool,
}
const EMPTY: Chart = Chart {
    name: "clear-empty",
    size: SIZE,
    red: None,
    blue: None,
    red_z: -2.,
    blue_z: -7.,
    blue_first: true,
    hidden_red: false,
    reflect_red: false,
};
const RED: Chart = Chart {
    name: "aligned-red",
    red: Some([8., 8., 56., 56.]),
    ..EMPTY
};
const BOTH: Chart = Chart {
    name: "far-before-near",
    red: Some([16., 16., 48., 48.]),
    blue: Some([4., 4., 60., 60.]),
    ..EMPTY
};
const LEFT: Chart = Chart {
    name: "complement-left",
    red: Some([16., 16., 32.5, 48.]),
    blue: Some([8., 8., 56., 56.]),
    ..EMPTY
};
const RIGHT: Chart = Chart {
    name: "complement-right",
    red: Some([32.5, 16., 48., 48.]),
    ..LEFT
};
const WIDE: Chart = Chart {
    name: "odd-wide",
    size: [65, 33],
    red: Some([16.25, 8.25, 48.75, 24.75]),
    ..EMPTY
};
const SMALL: Chart = Chart {
    name: "odd-small",
    size: [17, 9],
    red: Some([4.25, 2.25, 12.75, 6.75]),
    ..EMPTY
};
const CHARTS: [Chart; 14] = [
    EMPTY,
    RED,
    BOTH,
    Chart {
        name: "near-before-far",
        blue_first: false,
        ..BOTH
    },
    LEFT,
    RIGHT,
    Chart {
        name: "near-clear-edge",
        red: Some([16., 16., 31.5, 48.]),
        ..EMPTY
    },
    Chart {
        name: "far-clear-edge",
        blue: Some([16., 16., 48., 32.5]),
        ..EMPTY
    },
    WIDE,
    SMALL,
    Chart {
        name: "near-plane",
        red: Some([16., 16., 48., 48.]),
        red_z: -1.,
        ..EMPTY
    },
    Chart {
        name: "far-plane",
        blue: Some([16., 16., 48., 48.]),
        blue_z: -9.,
        ..EMPTY
    },
    Chart {
        name: "hidden-near",
        hidden_red: true,
        ..BOTH
    },
    Chart {
        name: "reflected",
        red: Some([16., 16., 48., 48.]),
        red_z: -3.,
        reflect_red: true,
        ..EMPTY
    },
];

fn neutral() -> Frame {
    let p = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 9.).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO);
    f.clear = [0., 1., 0., 1.];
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
fn mesh(c: Chart, rect: Rect, z: f32) -> Arc<MeshData> {
    let [x0, y0, x1, y1] = rect;
    let x = |v: f32| 2. * v / c.size[0] as f32 - 1.;
    let y = |v: f32| 1. - 2. * v / c.size[1] as f32;
    let vertices = [
        [x(x0), y(y1)],
        [x(x1), y(y1)],
        [x(x1), y(y0)],
        [x(x0), y(y0)],
    ]
    .map(|[x, y]| Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [0.; 2],
    })
    .to_vec();
    Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap())
}
fn frame(c: Chart) -> Frame {
    let mut f = neutral();
    let mut scene = Scene::new();
    for is_red in if c.blue_first {
        [false, true]
    } else {
        [true, false]
    } {
        let Some(rect) = (if is_red { c.red } else { c.blue }) else {
            continue;
        };
        let z = if is_red { c.red_z } else { c.blue_z };
        let color = if is_red {
            [1., 0., 0., 1.]
        } else {
            [0., 0., 1., 1.]
        };
        let model = if is_red && c.reflect_red {
            Mat4::from_scale(Vec3::new(-1., 1., 1.))
        } else {
            Mat4::IDENTITY
        };
        let node = scene
            .add_root(Node::new("R88 literal opaque sheet"))
            .unwrap();
        let draw = Draw::new(
            node,
            mesh(c, rect, z),
            Arc::new(Material {
                base_color: color,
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
        f.draws.push(if is_red && c.hidden_red {
            draw.with_layer_mask(0)
        } else {
            draw
        });
    }
    f.validate().unwrap();
    f
}
fn stats(s: Stats, c: Chart) {
    let n = u32::from(c.red.is_some() && !c.hidden_red) + u32::from(c.blue.is_some());
    assert_eq!(
        (s.instances, s.triangles, s.color_draws, s.shadow_draws),
        (n, u64::from(n) * 2, n, 0),
        "{}",
        c.name
    );
}
fn renderer(mode: &str, samples: u32, tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier1,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(r.sample_count(), samples);
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), FORMAT);
    let a = r.adapter_info();
    if std::env::var_os("TRIA_R88_DEPTH_RESOLVE_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R88_ADAPTER mode={mode} samples={samples} info={a:?}");
    r
}
fn extent([w, h]: [u32; 2]) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: w,
        height: h,
        depth_or_array_layers: 1,
    }
}
fn length([w, h]: [u32; 2]) -> usize {
    (w as usize) * (h as usize) * 4
}
fn target(r: &Renderer, size: [u32; 2]) -> wgpu::Texture {
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R88 caller color"),
        size: extent(size),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: FORMAT,
        usage: wgpu::TextureUsages::COPY_SRC
            | wgpu::TextureUsages::COPY_DST
            | wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    })
}
fn staging(r: &Renderer, len: u64) -> wgpu::Buffer {
    r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R88 actual readback"),
        size: len,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    })
}
fn mapped(r: &Renderer, b: &wgpu::Buffer) -> Vec<u8> {
    let sl = b.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    sl.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.try_recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let bytes = sl.get_mapped_range().to_vec();
    b.unmap();
    bytes
}
fn image_copy(t: &wgpu::Texture, mip: u32, layer: u32) -> wgpu::TexelCopyTextureInfo<'_> {
    wgpu::TexelCopyTextureInfo {
        texture: t,
        mip_level: mip,
        origin: wgpu::Origin3d {
            x: 0,
            y: 0,
            z: layer,
        },
        aspect: wgpu::TextureAspect::All,
    }
}
fn color(r: &Renderer, t: &wgpu::Texture, size: [u32; 2], mip: u32, layer: u32) -> Vec<u8> {
    let row = size[0] * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let b = staging(r, u64::from(stride) * u64::from(size[1]));
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    e.copy_texture_to_buffer(
        image_copy(t, mip, layer),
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
    let mut out = Vec::with_capacity(length(size));
    for y in 0..size[1] {
        let i = (y * stride) as usize;
        out.extend_from_slice(&raw[i..i + row as usize]);
    }
    assert_eq!(out.len(), length(size));
    out
}
fn seed(r: &Renderer, t: &wgpu::Texture, size: [u32; 2], mip: u32, layer: u32) {
    r.queue().write_texture(
        image_copy(t, mip, layer),
        &SENTINEL.repeat(length(size) / 4),
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(size[0] * 4),
            rows_per_image: Some(size[1]),
        },
        extent(size),
    );
}
fn sampled_depth(r: &Renderer, view: &wgpu::TextureView, size: [u32; 2]) -> Vec<u8> {
    // Real independent compute consumer only of the returned public depth view.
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
    pixels[2u + id.y*dim.x + id.x] = bitcast<u32>(textureLoad(depth_map, vec2<i32>(id.xy), 0));
}
"#;
    let d = r.device();
    let len = length(size) as u64 + 8;
    let storage = d.create_buffer(&wgpu::BufferDescriptor {
        label: Some("R88 complete depth consumer"),
        size: len,
        usage: wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_SRC,
        mapped_at_creation: false,
    });
    let b = staging(r, len);
    let module = d.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("R88 independent depth reader"),
        source: wgpu::ShaderSource::Wgsl(SHADER.into()),
    });
    let p = d.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
        label: None,
        layout: None,
        module: &module,
        entry_point: Some("main"),
        compilation_options: Default::default(),
        cache: None,
    });
    let group = d.create_bind_group(&wgpu::BindGroupDescriptor {
        label: None,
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
    assert_eq!(raw.len(), length(size) + 8);
    assert_eq!(
        [
            u32::from_le_bytes(raw[..4].try_into().unwrap()),
            u32::from_le_bytes(raw[4..8].try_into().unwrap())
        ],
        size
    );
    raw[8..].to_vec()
}
fn raw(mode: &str, name: &str, role: &str, kind: &str, size: [u32; 2], bytes: &[u8]) {
    assert_eq!(bytes.len(), length(size));
    if let Some(root) = std::env::var_os("TRIA_R88_DEPTH_RESOLVE_EVIDENCE") {
        let dir = PathBuf::from(root).join(mode);
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join(format!("{name}-{role}.{kind}"));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}
#[derive(Clone, Copy, PartialEq, Eq)]
enum Cover {
    None,
    Edge,
    All,
}
fn coverage(rect: Option<Rect>, x: u32, y: u32) -> Cover {
    let Some([l, t, r, b]) = rect else {
        return Cover::None;
    };
    let x = x as f32;
    let y = y as f32;
    if x + 1. <= l || x >= r || y + 1. <= t || y >= b {
        Cover::None
    } else if x >= l && x + 1. <= r && y >= t && y + 1. <= b {
        Cover::All
    } else {
        Cover::Edge
    }
}
fn counts(p: &[u8]) -> [usize; 3] {
    assert_eq!(p[3], 255);
    let c = [p[0], p[1], p[2]].map(|x| {
        SRGB.iter()
            .position(|&v| v == x)
            .expect("exact one-hot four-sample color palette")
    });
    assert_eq!(c.iter().sum::<usize>(), 4, "four real one-hot samples");
    c
}
fn px(bytes: &[u8], size: [u32; 2], x: u32, y: u32) -> &[u8] {
    let i = ((y * size[0] + x) * 4) as usize;
    &bytes[i..i + 4]
}
fn oracle(c: Chart, rgba: &[u8]) -> (Vec<u8>, usize) {
    // No depth from the renderer is used here. Interior/exterior geometry
    // fixes all definite colors. A mixed pixel's resolved one-hot color
    // independently determines whether any nearer red/blue sample exists.
    // We do not assume a numerical MSAA sample pattern or sample index.
    assert_eq!(rgba.len(), length(c.size));
    let red = if c.hidden_red || c.red_z == -9. {
        None
    } else {
        c.red
    };
    let blue = if c.blue_z == -9. { None } else { c.blue };
    let mut depth = Vec::with_capacity(rgba.len());
    let mut mixed = 0;
    for y in 0..c.size[1] {
        for x in 0..c.size[0] {
            let n = counts(px(rgba, c.size, x, y));
            match (coverage(red, x, y), coverage(blue, x, y)) {
                (Cover::All, _) => assert_eq!(n, [4, 0, 0]),
                (Cover::None, Cover::All) => assert_eq!(n, [0, 0, 4]),
                (Cover::None, Cover::None) => assert_eq!(n, [0, 4, 0]),
                (Cover::Edge, Cover::All) => assert_eq!(n[1], 0),
                (Cover::Edge, Cover::None) => assert_eq!(n[2], 0),
                (Cover::None, Cover::Edge) => assert_eq!(n[0], 0),
                (Cover::Edge, Cover::Edge) => panic!("unadmitted overlapping partial chart edges"),
            }
            mixed += usize::from(n.iter().filter(|&&v| v > 0).count() > 1);
            let d = if n[0] > 0 {
                (-c.red_z - 1.) / 8.
            } else if n[2] > 0 {
                (-c.blue_z - 1.) / 8.
            } else {
                1.
            };
            depth.extend(d.to_le_bytes());
        }
    }
    let want = matches!(
        c.name,
        "complement-left"
            | "complement-right"
            | "near-clear-edge"
            | "far-clear-edge"
            | "odd-wide"
            | "odd-small"
    );
    assert_eq!(mixed > 0, want, "{} real mixed or aligned control", c.name);
    (depth, mixed)
}
fn ordinary(r: &mut Renderer, c: Chart, f: &Frame, t: &wgpu::Texture) -> Vec<u8> {
    stats(r.render(f, t).unwrap(), c);
    color(r, t, c.size, 0, 0)
}
fn capture(
    r: &mut Renderer,
    c: Chart,
    f: &Frame,
    t: &wgpu::Texture,
    route: Route,
    want_col: &[u8],
    want_depth: &[u8],
) -> (GpuDepthCapture, Vec<u8>, Vec<u8>) {
    let (s, cap) = route(r, f, t).unwrap();
    stats(s, c);
    assert_eq!([cap.width(), cap.height()], c.size);
    let col = color(r, t, c.size, 0, 0);
    let d = sampled_depth(r, cap.view(), c.size);
    assert_eq!(col, want_col, "{} ordinary color unchanged", c.name);
    assert_eq!(d, want_depth, "{} whole sampled minimum", c.name);
    (cap, col, d)
}
fn existing_denial(r: &mut Renderer, mode: &str, expected: &str) {
    let f = frame(RED);
    let t = target(r, SIZE);
    seed(r, &t, SIZE, 0, 0);
    let before = color(r, &t, SIZE, 0, 0);
    assert_eq!(before, SENTINEL.repeat(length(SIZE) / 4));
    let e = r.render_with_depth_capture(&f, &t).unwrap_err();
    match (expected, e) {
        ("UnsupportedSamples", GpuDepthCaptureError::UnsupportedSamples)
        | ("UnsupportedTier", GpuDepthCaptureError::UnsupportedTier) => {}
        (_, e) => panic!("unexpected existing denial {e}"),
    }
    let after = color(r, &t, SIZE, 0, 0);
    assert_eq!(after, before);
    raw(mode, "existing-rejection", "before", "rgba", SIZE, &before);
    raw(mode, "existing-rejection", "after", "rgba", SIZE, &after);
    println!("R88_EXISTING_DENIAL mode={mode} typed={expected} unchanged=true");
}
fn full1_control() {
    let mut r = renderer("full1", 1, false);
    let f = frame(RED);
    let t = target(&r, SIZE);
    let col = ordinary(&mut r, RED, &f, &t);
    let (want, _) = oracle(RED, &col);
    let (s, cap) = r.render_with_depth_capture(&f, &t).unwrap();
    stats(s, RED);
    let actual = color(&r, &t, SIZE, 0, 0);
    let d = sampled_depth(&r, cap.view(), SIZE);
    assert_eq!(actual, col);
    assert_eq!(d, want);
    raw("full1", "existing-control", "ordinary", "rgba", SIZE, &col);
    raw(
        "full1",
        "existing-control",
        "capture-color",
        "rgba",
        SIZE,
        &actual,
    );
    raw(
        "full1",
        "existing-control",
        "capture-depth",
        "f32le",
        SIZE,
        &d,
    );
    println!("R88_EXISTING_FULL1 actual_sampled=true whole_exact=true");
}
const FRAME_DENIALS: [(&str, &str); 12] = [
    ("nonopaque-clear", "UnsupportedFrame"),
    ("jitter", "UnsupportedFrame"),
    ("hidden-selected", "UnsupportedFrame"),
    ("caster", "UnsupportedFrame"),
    ("blend", "UnsupportedFrame"),
    ("mask", "UnsupportedFrame"),
    ("lit", "UnsupportedFrame"),
    ("texture", "UnsupportedFrame"),
    ("bloom", "UnsupportedFrame"),
    ("combined-camera", "UnsupportedFrame"),
    ("invalid-clear", "Frame"),
    ("consumed-backend", "Backend"),
];
fn denied_frame(name: &str) -> Frame {
    let mut f = frame(RED);
    match name {
        "nonopaque-clear" => f.clear[3] = 0.5,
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
        "lit" => Arc::make_mut(&mut f.draws[0].material).unlit = false,
        "texture" => {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()))
        }
        "bloom" => f.post_process.bloom_enabled = true,
        "combined-camera" => {
            let combined = f.view_projection;
            let mut g = Frame::new(combined, Vec3::ZERO);
            g.draws = f.draws;
            g.clear = f.clear;
            g.ambient = f.ambient;
            g.sun = f.sun;
            g.lights = f.lights;
            g.post_process = f.post_process;
            f = g;
        }
        "invalid-clear" => f.clear[0] = f32::NAN,
        "consumed-backend" => {}
        _ => unreachable!(),
    }
    assert_eq!(f.validate().is_err(), name == "invalid-clear", "{name}");
    f
}
fn invoke(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    route: Option<Route>,
    expected: &'static str,
) -> &'static str {
    if let Some(call) = route {
        match call(r, f, t) {
            Err(e) => {
                assert_eq!(e, expected);
                e
            }
            Ok(_) => panic!("unexpected admitted {expected}"),
        }
    } else {
        "not-called"
    }
}
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R88 real consumed diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
    println!("R88_BACKEND real_callback=true consumed_once=true");
}
fn frame_denial(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    expected: &'static str,
    route: Option<Route>,
) {
    let f = if mode == "full4" {
        denied_frame(name)
    } else {
        frame(RED)
    };
    let t = target(r, SIZE);
    seed(r, &t, SIZE, 0, 0);
    let before = color(r, &t, SIZE, 0, 0);
    assert_eq!(before, SENTINEL.repeat(length(SIZE) / 4));
    if name == "consumed-backend" {
        real_fault(r);
    }
    let observed = invoke(r, &f, &t, route, expected);
    let after = color(r, &t, SIZE, 0, 0);
    assert_eq!(after, before);
    raw(mode, name, "deny-before", "rgba", SIZE, &before);
    raw(mode, name, "deny-after", "rgba", SIZE, &after);
    println!(
        "R88_DENIAL mode={mode} name={name} w=64 h=64 subresources=1 expected={expected} observed={observed} unchanged=true"
    );
}
fn target_denial(r: &mut Renderer, name: &str, route: Option<Route>) {
    let size = if name == "budget" { [2049, 2048] } else { SIZE };
    let usage = wgpu::TextureUsages::COPY_DST | wgpu::TextureUsages::COPY_SRC;
    let renderable = name != "missing-render-usage" && name != "3d";
    let format = if name == "wrong-format" {
        wgpu::TextureFormat::Rgba8Unorm
    } else {
        FORMAT
    };
    let layers = if name == "array" || name == "3d" {
        2
    } else {
        1
    };
    let mips = if name == "mip" { 2 } else { 1 };
    let dim = if name == "3d" {
        wgpu::TextureDimension::D3
    } else {
        wgpu::TextureDimension::D2
    };
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R88 legal rejected caller allocation"),
        size: wgpu::Extent3d {
            depth_or_array_layers: layers,
            ..extent(size)
        },
        mip_level_count: mips,
        sample_count: 1,
        dimension: dim,
        format,
        usage: if renderable {
            usage | wgpu::TextureUsages::RENDER_ATTACHMENT
        } else {
            usage
        },
        view_formats: &[],
    });
    let mut before = Vec::new();
    for mip in 0..mips {
        for layer in 0..layers {
            let sub = [size[0] >> mip, size[1] >> mip];
            seed(r, &t, sub, mip, layer);
            let b = color(r, &t, sub, mip, layer);
            assert_eq!(b, SENTINEL.repeat(length(sub) / 4));
            raw(
                "full4",
                name,
                &format!("deny-before-m{mip}-l{layer}"),
                "rgba",
                sub,
                &b,
            );
            before.push((mip, layer, sub, b));
        }
    }
    let expected = if name == "budget" {
        "CaptureBudget"
    } else {
        "InvalidTarget"
    };
    let observed = invoke(r, &frame(RED), &t, route, expected);
    for (mip, layer, sub, b) in before {
        let a = color(r, &t, sub, mip, layer);
        assert_eq!(a, b);
        raw(
            "full4",
            name,
            &format!("deny-after-m{mip}-l{layer}"),
            "rgba",
            sub,
            &a,
        );
    }
    println!(
        "R88_DENIAL mode=full4 name={name} w={} h={} subresources={} expected={expected} observed={observed} unchanged=true",
        size[0],
        size[1],
        layers * mips
    );
}
fn msaa_denial(r: &mut Renderer, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R88 actual MSAA color rejection"),
        size: extent(SIZE),
        mip_level_count: 1,
        sample_count: 4,
        dimension: wgpu::TextureDimension::D2,
        format: FORMAT,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    });
    let resolved = target(r, SIZE);
    let tv = t.create_view(&wgpu::TextureViewDescriptor::default());
    let rv = resolved.create_view(&wgpu::TextureViewDescriptor::default());
    let resolve = |r: &Renderer, load: wgpu::LoadOp<wgpu::Color>| {
        let mut e = r
            .device()
            .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
        {
            let _pass = e.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: None,
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &tv,
                    resolve_target: Some(&rv),
                    ops: wgpu::Operations {
                        load,
                        store: wgpu::StoreOp::Store,
                    },
                })],
                depth_stencil_attachment: None,
                occlusion_query_set: None,
                timestamp_writes: None,
            });
        }
        r.queue().submit([e.finish()]);
    };
    resolve(
        r,
        wgpu::LoadOp::Clear(wgpu::Color {
            r: 1.,
            g: 0.,
            b: 1.,
            a: 1.,
        }),
    );
    let before = color(r, &resolved, SIZE, 0, 0);
    assert_eq!(before, [255, 0, 255, 255].repeat(length(SIZE) / 4));
    let expected = "InvalidTarget";
    let observed = invoke(r, &frame(RED), &t, route, expected);
    resolve(r, wgpu::LoadOp::Load);
    let after = color(r, &resolved, SIZE, 0, 0);
    assert_eq!(after, before);
    raw("full4", "msaa-color", "deny-before", "rgba", SIZE, &before);
    raw("full4", "msaa-color", "deny-after", "rgba", SIZE, &after);
    println!(
        "R88_DENIAL mode=full4 name=msaa-color w=64 h=64 subresources=1 expected={expected} observed={observed} unchanged=true"
    );
}
fn lifecycle(r: &mut Renderer, route: Route) {
    let a = LEFT;
    let b = WIDE;
    let f = frame(a);
    let g = frame(b);
    let ta = target(r, a.size);
    let tb = target(r, b.size);
    let ac = ordinary(r, a, &f, &ta);
    let (ad, _) = oracle(a, &ac);
    let (ca, _, _) = capture(r, a, &f, &ta, route, &ac, &ad);
    let bc = ordinary(r, b, &g, &tb);
    let (bd, _) = oracle(b, &bc);
    let (cb, _, _) = capture(r, b, &g, &tb, route, &bc, &bd);
    let aa = sampled_depth(r, ca.view(), a.size);
    assert_eq!(aa, ad);
    raw(
        "full4",
        "ownership-a-after-b",
        "depth",
        "f32le",
        a.size,
        &aa,
    );
    let va = ca.view().clone();
    drop(ca);
    let _ = ordinary(r, RIGHT, &frame(RIGHT), &ta);
    let aa = sampled_depth(r, &va, a.size);
    assert_eq!(aa, ad);
    raw(
        "full4",
        "ownership-a-after-ordinary",
        "depth",
        "f32le",
        a.size,
        &aa,
    );
    r.clear_cache();
    let tc = target(r, SMALL.size);
    let fc = frame(SMALL);
    let cc = ordinary(r, SMALL, &fc, &tc);
    let (cd, _) = oracle(SMALL, &cc);
    let (_c, _, _) = capture(r, SMALL, &fc, &tc, route, &cc, &cd);
    let aa = sampled_depth(r, &va, a.size);
    let bb = sampled_depth(r, cb.view(), b.size);
    assert_eq!(aa, ad);
    assert_eq!(bb, bd);
    raw(
        "full4",
        "ownership-a-after-clear-resize",
        "depth",
        "f32le",
        a.size,
        &aa,
    );
    raw(
        "full4",
        "ownership-b-after-clear-resize",
        "depth",
        "f32le",
        b.size,
        &bb,
    );
    println!(
        "R88_OWNERSHIP independent=true cloned_after_drop=true ordinary=true clear_resize=true sampled_words=4"
    );
}
// The pinned software Vulkan target's output transfer is measured independently
// by the actual ordinary Full4 renderer, not inferred from a mixed edge.
// The ideal analytical sRGB half code rounds to 188; this exact host outputs
// 187 for a represented flat half. All five literal calibration images must
// match on each real run before interpreting any mixed coverage.
fn calibrate_palette(r: &mut Renderer) {
    for (k, &code) in SRGB.iter().enumerate() {
        let v = k as f32 / 4.;
        let mut f = frame(RED);
        f.clear = [v, v, v, 1.];
        Arc::make_mut(&mut f.draws[0].material).base_color = [v, v, v, 1.];
        f.validate().unwrap();
        let t = target(r, SIZE);
        let name = format!("calibration-{k}");
        let col = ordinary(r, RED, &f, &t);
        raw("full4", &name, "ordinary", "rgba", SIZE, &col);
        let repeat = ordinary(r, RED, &f, &t);
        raw("full4", &name, "repeat-ordinary", "rgba", SIZE, &repeat);
        let expect = [code, code, code, 255].repeat(length(SIZE) / 4);
        assert_eq!(col, expect, "actual same-run palette calibration {k}");
        assert_eq!(
            repeat, col,
            "actual same-run palette calibration repeat {k}"
        );
        println!("R88_PALETTE_CALIBRATION k={k} code={code} w=64 h=64 whole_exact=true");
    }
}

pub fn run(route: Option<Route>) {
    full1_control();
    let mut r = renderer("full4", 4, false);
    existing_denial(&mut r, "full4", "UnsupportedSamples");
    calibrate_palette(&mut r);
    let mut left = Vec::new();
    let mut right = Vec::new();
    for c in CHARTS {
        let f = frame(c);
        let t = target(&r, c.size);
        let col = ordinary(&mut r, c, &f, &t);
        raw("full4", c.name, "ordinary", "rgba", c.size, &col);
        let repeat = ordinary(&mut r, c, &f, &t);
        raw("full4", c.name, "repeat-ordinary", "rgba", c.size, &repeat);
        assert_eq!(repeat, col);
        let (d, mixed) = oracle(c, &col);
        if c.name == "complement-left" {
            left = col.clone();
        }
        if c.name == "complement-right" {
            right = col.clone();
        }
        if let Some(call) = route {
            let (cap, col1, d1) = capture(&mut r, c, &f, &t, call, &col, &d);
            let (_cap2, col2, d2) = capture(&mut r, c, &f, &t, call, &col, &d);
            assert_eq!(sampled_depth(&r, cap.view(), c.size), d1);
            for (role, kind, bytes) in [
                ("capture-color", "rgba", col1),
                ("capture-depth", "f32le", d1),
                ("repeat-color", "rgba", col2),
                ("repeat-depth", "f32le", d2),
            ] {
                raw("full4", c.name, role, kind, c.size, &bytes);
            }
        }
        println!(
            "R88_CHART name={} w={} h={} mixed={} ordinary_exact=true actual_resolved={}",
            c.name,
            c.size[0],
            c.size[1],
            mixed,
            route.is_some()
        );
    }
    for y in 16..48 {
        let l = counts(px(&left, SIZE, 32, y));
        let q = counts(px(&right, SIZE, 32, y));
        assert!((1..4).contains(&l[0]) && (1..4).contains(&q[0]) && l[0] + q[0] == 4);
        assert_eq!((l[1], q[1]), (0, 0));
    }
    println!(
        "R88_COMPLEMENT rows=32 both_mixed=true disjoint_counts=4 fixed_sample0_wrong=true mean_max_wrong=true"
    );
    for (name, want) in FRAME_DENIALS {
        frame_denial(&mut r, "full4", name, want, route);
    }
    if let Some(call) = route {
        let f = frame(RED);
        let t = target(&r, SIZE);
        // The first admitted render after the consumed fault must be a reliable
        // actual capture, not an ordinary warm-up clearing the fault state.
        let (s, cap) = call(&mut r, &f, &t).unwrap();
        stats(s, RED);
        let c = color(&r, &t, SIZE, 0, 0);
        let d = sampled_depth(&r, cap.view(), SIZE);
        let (w, _) = oracle(RED, &c);
        assert_eq!(d, w);
        raw("full4", "backend-recovery", "color", "rgba", SIZE, &c);
        raw("full4", "backend-recovery", "depth", "f32le", SIZE, &d);
        println!("R88_RECOVERY actual_resolved=true whole_exact=true");
        lifecycle(&mut r, call);
    }
    for name in [
        "wrong-format",
        "missing-render-usage",
        "array",
        "mip",
        "3d",
        "budget",
    ] {
        target_denial(&mut r, name, route);
    }
    msaa_denial(&mut r, route);
    let mut r = renderer("full1-new", 1, false);
    frame_denial(
        &mut r,
        "full1-new",
        "samples",
        "UnsupportedResolveSamples",
        route,
    );
    let mut r = renderer("tier1", 1, true);
    existing_denial(&mut r, "tier1", "UnsupportedTier");
    frame_denial(&mut r, "tier1", "tier", "UnsupportedTier", route);
    println!(
        "R88_TERMINAL desired={} charts=14 actual_resolves={} typed_denials={} complementary=32 prior_full1=true prior_rejections=2",
        route.is_some(),
        if route.is_some() { 28 } else { 0 },
        if route.is_some() { 21 } else { 0 }
    );
}
