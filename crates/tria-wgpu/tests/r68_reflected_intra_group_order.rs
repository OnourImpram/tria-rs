//! Supplemental corrected-only R68 old-group ordering and shadow-batch control.
//! The three near draws share a mesh, five texture identities and the original
//! negative-determinant/double-sided legacy key. Their color runs must not be
//! globally regrouped, and the shared shadow range must not be split.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const BLUE: [u8; 4] = [0, 0, 255, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];

fn quad(center: f32, half: [f32; 2], depth: f32, front: bool) -> Arc<MeshData> {
    let [hx, hy] = half;
    let vertices = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
        .map(|[x, y]| Vertex {
            position: Vec3::new(x + center, y, depth),
            normal: Vec3::Z,
            uv: [0.5, 0.5],
        })
        .to_vec();
    let indices = if front {
        vec![0, 1, 2, 0, 2, 3]
    } else {
        vec![0, 2, 1, 0, 3, 2]
    };
    Arc::new(MeshData::from_vertices(vertices, indices).unwrap())
}

fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: Arc<MeshData>,
    color: [f32; 4],
    model: Mat4,
    double_sided: bool,
    cast: bool,
) {
    let node = scene
        .add_root(Node::new("R68 original group order"))
        .unwrap();
    frame.draws.push(
        Draw::new(
            node,
            mesh,
            Arc::new(Material {
                base_color: color,
                unlit: true,
                double_sided,
                ..Default::default()
            }),
            model,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast,
            receive: false,
        }),
    );
}

fn setup() -> (Scene, Frame) {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    add(
        &mut scene,
        &mut frame,
        quad(0., [1., 1.], 0.75, true),
        [0., 0., 1., 1.],
        Mat4::IDENTITY,
        false,
        false,
    );
    (scene, frame)
}

fn subject(front: bool, all_double: bool) -> Frame {
    let (mut scene, mut frame) = setup();
    let shared = quad(0., [0.25, 0.5], 0., front);
    for (center, color, double_sided) in [
        (-0.5, [1., 0., 0., 1.], false),
        (0.5, [0., 1., 0., 1.], true),
        (0.5, [1., 0., 1., 1.], false),
    ] {
        let model = Mat4::from_translation(Vec3::new(center, 0., 0.25))
            * Mat4::from_scale(Vec3::new(-1., 1., 1.));
        add(
            &mut scene,
            &mut frame,
            shared.clone(),
            color,
            model,
            double_sided || all_double,
            true,
        );
    }
    assert!(
        frame.draws[1..]
            .iter()
            .all(|draw| Arc::ptr_eq(&draw.mesh, &shared))
    );
    frame
}

fn reference(front: bool) -> Frame {
    let (mut scene, mut frame) = setup();
    // Independent world-baked visible quads with explicit front indices;
    // the red near draw exists only for the authored front case. The same
    // depth of green and magenta must retain green's earlier original row.
    if front {
        add(
            &mut scene,
            &mut frame,
            quad(-0.5, [0.25, 0.5], 0.25, true),
            [1., 0., 0., 1.],
            Mat4::IDENTITY,
            false,
            false,
        );
    }
    add(
        &mut scene,
        &mut frame,
        quad(0.5, [0.25, 0.5], 0.25, true),
        [0., 1., 0., 1.],
        Mat4::IDENTITY,
        false,
        false,
    );
    frame
}

fn pixels(front_or_double: bool) -> Vec<u8> {
    let mut result = Vec::new();
    for y in 0..SIZE {
        for x in 0..SIZE {
            let color = if (16..48).contains(&y) && (40..56).contains(&x) {
                GREEN
            } else if front_or_double && (16..48).contains(&y) && (8..24).contains(&x) {
                RED
            } else {
                BLUE
            };
            result.extend_from_slice(&color);
        }
    }
    result
}

fn raw(name: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R68_CULL_ORDER_RAW_DIR").map(PathBuf::from) {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join(format!("{name}.rgba")), bytes).unwrap();
    }
}

#[test]
#[ignore = "requires an actual native GPU adapter"]
fn r68_gpu_reflected_intra_group_order_and_shadow_runs() {
    let mut gpu = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size: 64,
        ..Default::default()
    }))
    .unwrap();
    assert_eq!(gpu.tier(), RenderTier::WebGpuFull);
    assert_eq!(gpu.sample_count(), 1);
    if std::env::var_os("TRIA_R68_REQUIRE_SOFTWARE_VULKAN").is_some() {
        assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.adapter_info().driver, "llvmpipe");
    }
    println!(
        "R68_ORDER_ADAPTER mode=full1 tier=WebGpuFull samples=1 {:?}",
        gpu.adapter_info()
    );
    for front in [true, false] {
        let face = if front { "front" } else { "back" };
        let actual = gpu
            .render_to_rgba(&subject(front, false), SIZE, SIZE)
            .unwrap();
        let reference = gpu.render_to_rgba(&reference(front), SIZE, SIZE).unwrap();
        let control = gpu
            .render_to_rgba(&subject(front, true), SIZE, SIZE)
            .unwrap();
        gpu.check_errors().unwrap();
        assert_eq!(actual.rgba, pixels(front));
        assert_eq!(reference.rgba, pixels(front));
        assert_eq!(control.rgba, pixels(true));
        assert_eq!(actual.stats.instances, 4);
        assert_eq!(control.stats.instances, 4);
        assert_eq!(actual.stats.triangles, 8);
        assert_eq!(control.stats.triangles, 8);
        assert_eq!(actual.stats.color_draws, 4);
        assert_eq!(control.stats.color_draws, 2);
        // Same one caster-fit directional layer and original combined
        // near group on both sides; the extra color commands are not casters.
        assert_eq!(actual.stats.shadow_draws, 1);
        assert_eq!(control.stats.shadow_draws, 1);
        raw(&format!("{face}--actual"), &actual.rgba);
        raw(&format!("{face}--reference"), &reference.rgba);
        raw(&format!("{face}--legacy-double-control"), &control.rgba);
        println!(
            "R68_ORDER_ROW face={face} red={} green=512 rgba_diff=0 instances=4 triangles=8 color_draws=4 control_draws=2 shadow_draws=1 control_shadow_draws=1",
            if front { 512 } else { 0 }
        );
    }
    println!("R68_ORDER_SUMMARY rows=2 gaps=0 raw=6");
}
