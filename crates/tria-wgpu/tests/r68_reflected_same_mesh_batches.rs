//! Supplemental R68 same-mesh/material mixed parity instances.
//! A distinct mesh per large warm tile cannot catch accidental parity
//! merging in the ordinary instancing key. Keep this separate small witness.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];

fn solid(color: [f32; 4]) -> Arc<Material> {
    Arc::new(Material {
        unlit: true,
        base_color: color,
        ..Default::default()
    })
}

fn mesh(
    width: f32,
    height: f32,
    front: bool,
    sign: f32,
    shift: f32,
    depth: f32,
    bake_flip: bool,
) -> Arc<MeshData> {
    let vertices = [
        [-width, -height],
        [width, -height],
        [width, height],
        [-width, height],
    ]
    .map(|[x, y]| Vertex {
        position: Vec3::new(x * sign + shift, y, depth),
        normal: Vec3::Z,
        uv: [0.5, 0.5],
    })
    .to_vec();
    let mut indices = if front {
        vec![0, 1, 2, 0, 2, 3]
    } else {
        vec![0, 2, 1, 0, 3, 2]
    };
    if bake_flip {
        for triangle in indices.as_chunks_mut::<3>().0 {
            triangle.swap(1, 2);
        }
    }
    Arc::new(MeshData::from_vertices(vertices, indices).unwrap())
}

fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: Arc<MeshData>,
    material: Arc<Material>,
    model: Mat4,
) {
    let node = scene.add_root(Node::new("R68 same-mesh culling")).unwrap();
    frame.draws.push(
        Draw::new(node, mesh, material, model)
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}

fn transform(side: usize, phase: usize) -> Mat4 {
    let shift = if side == 0 { -0.5 } else { 0.5 };
    let sign = if side == phase { 1. } else { -1. };
    Mat4::from_translation(Vec3::new(shift, 0., 0.25)) * Mat4::from_scale(Vec3::new(sign, 1., 1.))
}

fn frame(front: bool, phase: usize, baked: bool) -> Frame {
    let mut scene = Scene::new();
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    add(
        &mut scene,
        &mut frame,
        mesh(1., 1., true, 1., 0., 0.75, false),
        solid([0., 0., 1., 1.]),
        Mat4::IDENTITY,
    );
    let red = solid([1., 0., 0., 1.]);
    let shared = mesh(0.25, 0.5, front, 1., 0., 0., false);
    for side in 0..2 {
        let reflected = side != phase;
        let (geometry, model) = if baked {
            // Independent baked geometry: explicit mirror, translation and
            // authored triangle reversal, identity model (no determinant).
            (
                mesh(
                    0.25,
                    0.5,
                    front,
                    if reflected { -1. } else { 1. },
                    if side == 0 { -0.5 } else { 0.5 },
                    0.25,
                    reflected,
                ),
                Mat4::IDENTITY,
            )
        } else {
            (shared.clone(), transform(side, phase))
        };
        add(&mut scene, &mut frame, geometry, red.clone(), model);
    }
    if !baked {
        assert!(Arc::ptr_eq(&frame.draws[1].mesh, &frame.draws[2].mesh));
        assert!(Arc::ptr_eq(
            &frame.draws[1].material,
            &frame.draws[2].material
        ));
    }
    frame
}

fn pixels(front: bool, phase: usize, legacy: bool) -> Vec<u8> {
    let mut out = Vec::new();
    for y in 0..SIZE {
        for x in 0..SIZE {
            let side = if (8..24).contains(&x) {
                Some(0)
            } else if (40..56).contains(&x) {
                Some(1)
            } else {
                None
            };
            // Two disjoint 16x32 rectangles, independently authored in
            // pixel space with blue far occluder. Old negative-det back
            // panel incorrectly writes near red on its reflected side.
            let red = (16..48).contains(&y)
                && side.is_some_and(|side| front || (legacy && side != phase));
            out.extend_from_slice(if red { &RED } else { &BLUE });
        }
    }
    out
}

fn capture(gpu: &mut Renderer, frame: &Frame, name: &str) -> Vec<u8> {
    let image = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap();
    gpu.check_errors().unwrap();
    assert_eq!([image.width, image.height], [SIZE; 2]);
    assert_eq!(image.stats.instances, 3);
    assert_eq!(image.stats.triangles, 6);
    assert_eq!(image.stats.shadow_draws, 0);
    // Present and proposed orientation-specific cull pipelines require
    // separate parity command groups even for the same source buffers.
    assert_eq!(image.stats.color_draws, 3);
    assert_eq!(image.rgba.len(), (SIZE * SIZE * 4) as usize);
    if let Some(dir) = std::env::var_os("TRIA_R68_CULL_PAIR_RAW_DIR").map(PathBuf::from) {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join(format!("{name}.rgba")), &image.rgba).unwrap();
    }
    image.rgba
}

#[test]
#[ignore = "requires an actual native GPU adapter"]
fn r68_gpu_same_mesh_parity_batches() {
    let mut gaps = 0;
    for (mode, force_tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("down1", true, 1, RenderTier::WebGl2Downlevel),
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
        if std::env::var_os("TRIA_R68_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
        }
        println!(
            "R68_PAIR_ADAPTER mode={mode} tier={tier:?} samples={samples} {:?}",
            gpu.adapter_info()
        );
        for front in [true, false] {
            let face = if front { "front" } else { "back" };
            let mut subject = frame(front, 0, false);
            let mut results = Vec::new();
            // Same live mesh/material allocations, signs swapped without
            // replacing either resource. No intervening reference render.
            for phase in [0, 1] {
                for (side, draw) in subject.draws.iter_mut().skip(1).enumerate() {
                    draw.set_model(transform(side, phase)).unwrap();
                }
                results.push(capture(
                    &mut gpu,
                    &subject,
                    &format!("{mode}--{face}-{phase}--actual"),
                ));
            }
            for (phase, actual) in results.into_iter().enumerate() {
                let reference = capture(
                    &mut gpu,
                    &frame(front, phase, true),
                    &format!("{mode}--{face}-{phase}--reference"),
                );
                assert!(
                    reference == pixels(front, phase, false),
                    "independent baked full RGBA"
                );
                let count = actual
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .zip(reference.as_chunks::<4>().0)
                    .filter(|(a, b)| a != b)
                    .count();
                if count != 0 {
                    assert!(!front && count == 512, "unexpected same-source difference");
                    assert!(
                        actual == pixels(front, phase, true),
                        "exact guarded old same-source backface"
                    );
                }
                gaps += usize::from(count != 0);
                println!(
                    "R68_PAIR_ROW mode={mode} face={face} phase={phase} draws=3 instances=3 desired_red={} observed_red={} rgba_diff={count}",
                    if front { 1024 } else { 0 },
                    actual
                        .as_chunks::<4>()
                        .0
                        .iter()
                        .filter(|p| **p == RED)
                        .count()
                );
            }
        }
    }
    println!("R68_PAIR_SUMMARY rows=12 gaps={gaps}");
    assert_eq!(
        gaps, 0,
        "R68 same-mesh authored backfaces admitted after reflection"
    );
}
