//! Compatibility controls for the existing implicit positive sign on an
//! explicitly zero (including signed zero) authored tangent hand, and for
//! absent tangents. Not a claim that zero is a valid glTF handedness.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, ShadingModel, SoftwareFramebuffer, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn map() -> Arc<Texture> {
    Arc::new(
        Texture::new(1, 1, vec![128, 230, 204, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn frame(
    node: NodeId,
    sx: f32,
    sy: f32,
    hand: Option<f32>,
    baked: bool,
    texture: &Arc<Texture>,
) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let original = MeshData::plane(1.0, 1.0).unwrap();
    let mut vertices = original.vertices().to_vec();
    if baked {
        for vertex in &mut vertices {
            vertex.position.x *= sx;
            vertex.position.y *= sy;
            assert_eq!(vertex.normal, Vec3::Z);
        }
    }
    let mut mesh = MeshData::from_vertices(vertices, original.indices().to_vec()).unwrap();
    if let Some(hand) = hand {
        let count = mesh.vertices().len();
        mesh.set_tangents(Some(vec![
            [if baked { sx } else { 1.0 }, 0.0, 0.0, hand];
            count
        ]))
        .unwrap();
    }
    let model = Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0));
    let model = if baked {
        model
    } else {
        model.mul_mat4(Mat4::from_scale(Vec3::new(sx, sy, 1.0)))
    };
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                shading_model: ShadingModel::Normal,
                normal_texture: Some(texture.clone()),
                double_sided: true,
                ..Default::default()
            }),
            model,
        )
        .unwrap(),
    );
    frame.sort();
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn pixel(&self, x: u32, y: u32) -> [u8; 4] {
        let offset = ((y * SIZE + x) * 4) as usize;
        self.rgba[offset..offset + 4].try_into().unwrap()
    }

    fn geometry(&self) {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        for y in 0..SIZE {
            for x in 0..SIZE {
                let inside = (16..48).contains(&x) && (16..48).contains(&y);
                let p = self.pixel(x, y);
                assert_eq!(p[3], 255);
                assert_eq!(p != BLACK, inside);
                if let Some(depth) = &self.depth {
                    assert_eq!(
                        depth[(y * SIZE + x) as usize],
                        if inside { 0.5 } else { 1.0 }
                    );
                }
            }
        }
    }
}

fn controls(mode: &str, render: &mut impl FnMut(&Frame) -> Capture) {
    let node = Scene::new()
        .add_root(Node::new("zero tangent hand"))
        .unwrap();
    let texture = map();
    for (case, sx, sy, zero_green, absent_green) in [
        ("mirror_x", -1.0, 1.0, 25, 230),
        ("mirror_y", 1.0, -1.0, 230, 25),
    ] {
        let mut rows = Vec::new();
        for (name, hand) in [
            ("plus_zero", Some(0.0_f32)),
            ("minus_zero", Some(-0.0_f32)),
            ("absent", None),
        ] {
            // The baked comparison deliberately retains the same zero
            // sign or absent stream. It is a legacy compatibility
            // oracle, not an intended orientation for invalid glTF w.
            let actual = render(&frame(node, sx, sy, hand, false, &texture));
            let reference = render(&frame(node, sx, sy, hand, true, &texture));
            assert_eq!(actual.rgba, reference.rgba, "zero/absent compatibility");
            assert_eq!(actual.depth, reference.depth);
            actual.geometry();
            reference.geometry();
            let green = actual.pixel(32, 32)[1];
            assert_eq!(
                green,
                if hand.is_some() {
                    zero_green
                } else {
                    absent_green
                }
            );
            rows.push((name, actual, green));
        }
        assert_eq!(rows[0].1.rgba, rows[1].1.rgba, "signed zero equivalence");
        assert_eq!(rows[0].1.depth, rows[1].1.depth);
        for (name, image, green) in rows {
            let depth = if image.depth.is_some() { "exact" } else { "na" };
            println!(
                "R36_ZERO_HAND_CONTROL {mode} case={case} hand={name} coverage=1024 reference_diff=0 depth={depth} green={green} zero_pair_exact=true"
            );
        }
    }
}

#[test]
fn cpu_mirrored_zero_or_absent_tangent_hand_preserves_existing_behavior() {
    controls("CPU", &mut |frame| {
        let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        target.render_with_workers(frame, 1).unwrap();
        Capture {
            rgba: target.pixels().as_flattened().to_vec(),
            depth: Some(target.depth().to_vec()),
        }
    });
    println!("R36_ZERO_HAND_SUMMARY CPU controls=6");
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_mirrored_zero_or_absent_tangent_hand_preserves_existing_behavior() {
    for (force_tier1, samples, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R36_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R36_ZERO_HAND_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        controls(&mode, &mut |frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        });
        gpu.check_errors().unwrap();
    }
    println!("R36_ZERO_HAND_SUMMARY GPU controls=18");
}
