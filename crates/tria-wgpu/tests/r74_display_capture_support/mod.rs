//! Independently authored camera charts and literal display-code references.
//! The old route copies actual source bytes through a portable texture; the
//! new route only maps the final observation target, never the capture.
use std::{path::Path, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Draw, Frame, Material, NodeShadows, Sun, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

pub const SOURCE: u32 = 8;
pub const WIDTH: u32 = 48;
pub const HEIGHT: u32 = 16;
pub const WHITE: [u8; 4] = [255, 255, 255, 255];
pub const SENTINEL: [u8; 4] = [255, 0, 255, 255];

// Source linear RGB and independently tabulated IEC sRGB display codes.
// The dyadic .125/.25/.625 values are safely separated from half-code
// decisions; no renderer transfer function is called by the literal.
#[derive(Clone, Copy)]
pub enum Chart {
    A,
    B,
}
const A_RGB: [[f32; 3]; 4] = [
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 0., 1.],
    [0.25, 0.125, 0.625],
];
const B_RGB: [[f32; 3]; 4] = [
    [0.625, 0.25, 0.125],
    [0., 1., 1.],
    [1., 1., 0.],
    [1., 0., 1.],
];
const A_BYTES: [[u8; 4]; 4] = [
    [255, 0, 0, 255],
    [0, 255, 0, 255],
    [0, 0, 255, 255],
    [137, 99, 207, 255],
];
const B_BYTES: [[u8; 4]; 4] = [
    [207, 137, 99, 255],
    [0, 255, 255, 255],
    [255, 255, 0, 255],
    [255, 0, 255, 255],
];

pub fn source_literal(chart: Chart) -> Vec<u8> {
    let palette = match chart {
        Chart::A => A_BYTES,
        Chart::B => B_BYTES,
    };
    let mut bytes = Vec::new();
    for y in 0..SOURCE {
        for x in 0..SOURCE {
            let quadrant = usize::from(x >= SOURCE / 2) + 2 * usize::from(y >= SOURCE / 2);
            bytes.extend_from_slice(&palette[quadrant]);
        }
    }
    bytes
}

pub fn monitor_literal(left: Option<Chart>, right: Option<Chart>) -> Vec<u8> {
    let mut bytes = Vec::new();
    for y in 0..HEIGHT {
        for x in 0..WIDTH {
            let chart = if x < 16 {
                left
            } else if x >= 32 {
                right
            } else {
                None
            };
            let color = if let Some(chart) = chart {
                let palette = match chart {
                    Chart::A => A_BYTES,
                    Chart::B => B_BYTES,
                };
                let quadrant = usize::from(x % 16 >= 8) + 2 * usize::from(y >= 8);
                palette[quadrant]
            } else {
                WHITE
            };
            bytes.extend_from_slice(&color);
        }
    }
    bytes
}

pub fn solid(width: u32, height: u32, pixel: [u8; 4]) -> Vec<u8> {
    pixel.repeat((width * height) as usize)
}

pub fn renderer(scope: &str, samples: u32, tier1: bool, format: wgpu::TextureFormat) -> Renderer {
    let gpu = pollster::block_on(Renderer::headless_with_format(
        Options {
            force_fallback_adapter: true,
            sample_count: samples,
            shadow_size: 0,
            force_tier1: tier1,
        },
        format,
    ))
    .unwrap();
    assert_eq!(gpu.sample_count(), samples);
    let tier = if tier1 {
        RenderTier::WebGl2Downlevel
    } else {
        RenderTier::WebGpuFull
    };
    assert_eq!(gpu.tier(), tier);
    assert_eq!(gpu.format(), format);
    let adapter = gpu.adapter_info();
    assert_eq!(
        (adapter.backend, adapter.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(adapter.name.to_lowercase().contains("llvmpipe"));
    println!(
        "R74_CAPTURE_ADAPTER scope={scope} tier={tier:?} samples={samples} format={format:?} {adapter:?}"
    );
    gpu
}

pub fn frame(half_width: f32, clear: [f32; 4]) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-half_width, half_width, -1., 1., 1., 3.).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    f.clear = clear;
    f.ambient = [0.; 3];
    f.sun = Sun {
        direction: Vec3::Z,
        color: [0.; 3],
    };
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

fn quad() -> Arc<MeshData> {
    // Mesh bottom-left, bottom-right, top-right, top-left; UV origin top-left.
    let positions = [[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]];
    let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
    Arc::new(
        MeshData::from_vertices(
            positions
                .into_iter()
                .zip(uv)
                .map(|([x, y], uv)| Vertex {
                    position: Vec3::new(x, y, -2.),
                    normal: Vec3::Z,
                    uv,
                })
                .collect(),
            vec![0, 1, 2, 0, 2, 3],
        )
        .unwrap(),
    )
}

fn unlit(color: [f32; 3], texture: Option<Arc<Texture>>) -> Arc<Material> {
    Arc::new(Material {
        base_color: [color[0], color[1], color[2], 1.],
        unlit: true,
        double_sided: true,
        texture,
        ..Default::default()
    })
}

pub fn copied_texture(bytes: Vec<u8>) -> Arc<Texture> {
    Arc::new(
        Texture::new(SOURCE, SOURCE, bytes)
            .unwrap()
            .with_color_space(ColorSpace::Srgb)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
    )
}

fn draw(
    scene: &mut Scene,
    mesh: &Arc<MeshData>,
    material: &Arc<Material>,
    model: Mat4,
    layer: u32,
) -> Draw {
    Draw::new(
        scene.add_root(Node::new("R74 chart")).unwrap(),
        mesh.clone(),
        material.clone(),
        model,
    )
    .unwrap()
    .with_layer_mask(layer)
    .with_shadows(NodeShadows {
        cast: false,
        receive: false,
    })
}

pub fn source_frame(chart: Chart) -> Frame {
    let mut f = frame(1., [0., 0., 0., 1.]);
    let mesh = quad();
    let rgb = match chart {
        Chart::A => A_RGB,
        Chart::B => B_RGB,
    };
    let centers = [[-0.5, 0.5], [0.5, 0.5], [-0.5, -0.5], [0.5, -0.5]];
    let mut scene = Scene::new();
    for ([x, y], color) in centers.into_iter().zip(rgb) {
        let model = Mat4::from_translation(Vec3::new(x, y, 0.))
            .mul_mat4(Mat4::from_scale(Vec3::new(0.5, 0.5, 1.)));
        f.draws
            .push(draw(&mut scene, &mesh, &unlit(color, None), model, 1));
    }
    f
}

pub fn monitor_frame(left: Option<Arc<Texture>>, right: Option<Arc<Texture>>) -> Frame {
    let mut f = frame(3., [0., 0., 0., 1.]);
    let mesh = quad();
    let white = unlit([1.; 3], None);
    let left = left.map_or_else(|| white.clone(), |t| unlit([1.; 3], Some(t)));
    let right = right.map_or_else(|| white.clone(), |t| unlit([1.; 3], Some(t)));
    let mut scene = Scene::new();
    // Original draw0 is hidden and would obscure the left panel if admitted.
    // Actual visible ordinal1, unbound ordinal2, visible ordinal3.
    f.draws.push(draw(
        &mut scene,
        &mesh,
        &white,
        Mat4::from_translation(Vec3::new(-2., 0., 0.5)),
        2,
    ));
    for (x, material) in [(-2., left), (0., white), (2., right)] {
        f.draws.push(draw(
            &mut scene,
            &mesh,
            &material,
            Mat4::from_translation(Vec3::new(x, 0., 0.)),
            1,
        ));
    }
    assert_eq!(f.draws.len(), 4);
    assert!(
        f.draws
            .windows(2)
            .all(|w| Arc::ptr_eq(&w[0].mesh, &w[1].mesh))
    );
    f
}

pub fn target(gpu: &Renderer, width: u32, height: u32) -> wgpu::Texture {
    gpu.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R74 independent observation target"),
        size: wgpu::Extent3d {
            width,
            height,
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: gpu.format(),
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
        view_formats: &[],
    })
}

// The authored observation target is the only texture mapped by the desired
// test. The immutable capture API never exposes its underlying GPU resource.
pub fn read_target(gpu: &Renderer, target: &wgpu::Texture) -> Vec<u8> {
    let size = target.size();
    let row = size.width * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let staging = gpu.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R74 final observation readback"),
        size: u64::from(stride) * u64::from(size.height),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = gpu
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor::default());
    encoder.copy_texture_to_buffer(
        target.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &staging,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(size.height),
            },
        },
        size,
    );
    gpu.queue().submit([encoder.finish()]);
    let slice = staging.slice(..);
    let (sender, receiver) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |r| {
        let _ = sender.send(r);
    });
    let _ = gpu.device().poll(wgpu::Maintain::Wait);
    gpu.check_errors().unwrap();
    receiver.try_recv().unwrap().unwrap();
    let mut bytes = Vec::new();
    {
        let mapped = slice.get_mapped_range();
        for padded in mapped.chunks_exact(stride as usize) {
            bytes.extend_from_slice(&padded[..row as usize]);
        }
    }
    staging.unmap();
    assert_eq!(bytes.len(), (row * size.height) as usize);
    bytes
}

pub fn ordinary(gpu: &mut Renderer, f: &Frame, target: &wgpu::Texture) -> Stats {
    let stats = gpu.render(f, target).unwrap();
    gpu.check_errors().unwrap();
    stats
}

pub fn observe(name: &str, width: u32, height: u32, actual: &[u8], expected: &[u8]) {
    assert_eq!(actual.len(), (width * height * 4) as usize);
    assert_eq!(actual.len(), expected.len());
    for (i, (actual, expected)) in actual
        .as_chunks::<4>()
        .0
        .iter()
        .zip(expected.as_chunks::<4>().0)
        .enumerate()
    {
        assert_eq!(
            actual,
            expected,
            "{name} pixel {}:{}",
            i % width as usize,
            i / width as usize
        );
    }
    if let Some(dir) = std::env::var_os("TRIA_R74_CAPTURE_RAW_DIR") {
        let dir = Path::new(&dir);
        std::fs::create_dir_all(dir).unwrap();
        std::fs::write(dir.join(format!("{name}.rgba")), actual).unwrap();
    }
    println!(
        "R74_CAPTURE_IMAGE case={name} width={width} height={height} bytes={} exact=true",
        actual.len()
    );
}

pub fn sentinel_frame() -> Frame {
    frame(3., [1., 0., 1., 1.])
}
