//! Real GPU reference for mixed raw/preprojected Gaussian painter order.
//! Preprojected fixtures use the exact same isotropic EWA projector as raw
//! GPU batches, so readbacks can be compared byte-for-byte.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Draw, Frame, Material, SplatBatch, SplatRecord};
use tria_scene::{Node, Scene};
use tria_splats::{GaussianSplat, SplatCloud};
use tria_wgpu::{Options, Renderer};
const SIZE: u32 = 64;

fn camera(eye_z: f32) -> Frame {
    let eye = Vec3::Z * eye_z;
    let view = Mat4::from_translation(-eye);
    let projection = Mat4::perspective_rh_zo(1., 1., 0.1, 10.).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0., 0., 0., 1.];
    f
}
fn batch(f: &Frame, d: f32, red: bool, projected: bool) -> SplatBatch {
    let scale = d * 0.125;
    let color = if red { [1., 0., 0.] } else { [0., 0., 1.] };
    let world = Vec3::Z * (f.eye.z - d);
    let rotation = Quat::new(0., 0., 0., 1.);
    let record = if projected {
        let cloud = SplatCloud::from_splats(vec![GaussianSplat {
            position: world,
            scale: Vec3::ONE * scale,
            rotation,
            opacity: 0.5,
            color,
        }]);
        let projected = cloud.project_and_sort(f.view, f.projection, SIZE, SIZE, 0.004);
        assert_eq!(projected.len(), 1);
        let p = projected[0];
        SplatRecord {
            position: p.ndc_pos,
            opacity: p.rgba[3],
            scale_or_conic: p.conic,
            radius_px: p.radius_px,
            rotation: [0., 0., 0., 1.],
            color: p.rgba,
        }
    } else {
        SplatRecord {
            position: [0.; 3],
            opacity: 0.5,
            scale_or_conic: [scale; 3],
            radius_px: 1.,
            rotation: [0., 0., 0., 1.],
            color: [color[0], color[1], color[2], 0.5],
        }
    };
    SplatBatch {
        splats: vec![record].into(),
        projected,
        model: if projected {
            Mat4::IDENTITY
        } else {
            Mat4::from_translation(world)
        },
    }
}
fn scene(
    eye: f32,
    red_d: f32,
    blue_d: f32,
    red_first: bool,
    red_proj: bool,
    blue_proj: bool,
    wall: bool,
) -> Frame {
    let mut f = camera(eye);
    for red in [red_first, !red_first] {
        let splat = batch(
            &f,
            if red { red_d } else { blue_d },
            red,
            if red { red_proj } else { blue_proj },
        );
        f.splat_batches.push(splat);
    }
    if wall {
        f.draws.push(
            Draw::new(
                Scene::new()
                    .add_root(Node::new("opaque depth control"))
                    .unwrap(),
                Arc::new(MeshData::plane(4., 4.).unwrap()),
                Arc::new(Material {
                    unlit: true,
                    base_color: [0., 1., 0., 1.],
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * (eye - 3.)),
            )
            .unwrap(),
        );
    }
    f
}
fn exact(a: &[u8], b: &[u8], label: &str) {
    assert_eq!(a.len(), b.len());
    assert_eq!(
        a.iter().zip(b).filter(|(x, y)| x != y).count(),
        0,
        "{label}"
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn mixed_raw_projected_splats_use_the_same_depth_order_on_gpu() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let pixel = 4 * (SIZE / 2 * SIZE + SIZE / 2) as usize;
        let mut count = 0;
        for eye in [0., 3.] {
            for (r, b) in [(2., 4.), (4., 2.), (2., 2.)] {
                for red_first in [false, true] {
                    let raw = gpu
                        .render_to_rgba(
                            &scene(eye, r, b, red_first, false, false, false),
                            SIZE,
                            SIZE,
                        )
                        .unwrap()
                        .rgba;
                    let projected = gpu
                        .render_to_rgba(&scene(eye, r, b, red_first, true, true, false), SIZE, SIZE)
                        .unwrap()
                        .rgba;
                    exact(&raw, &projected, "single-representation EWA controls");
                    let red_last = if r == b { !red_first } else { r < b };
                    if red_last {
                        assert!(raw[pixel] > raw[pixel + 2].saturating_add(20));
                    } else {
                        assert!(raw[pixel + 2] > raw[pixel].saturating_add(20));
                    }
                    for red_projected in [false, true] {
                        let mixed = gpu
                            .render_to_rgba(
                                &scene(eye, r, b, red_first, red_projected, !red_projected, false),
                                SIZE,
                                SIZE,
                            )
                            .unwrap()
                            .rgba;
                        exact(
                            &mixed,
                            &raw,
                            &format!(
                                "eye={eye} r={r} b={b} first_red={red_first} red_projected={red_projected}"
                            ),
                        );
                        count += 1;
                    }
                }
            }
            let raw = gpu
                .render_to_rgba(&scene(eye, 2., 4., true, false, false, true), SIZE, SIZE)
                .unwrap()
                .rgba;
            let projected = gpu
                .render_to_rgba(&scene(eye, 2., 4., true, true, true, true), SIZE, SIZE)
                .unwrap()
                .rgba;
            exact(&raw, &projected, "opaque depth controls");
            for red_projected in [false, true] {
                let mixed = gpu
                    .render_to_rgba(
                        &scene(eye, 2., 4., true, red_projected, !red_projected, true),
                        SIZE,
                        SIZE,
                    )
                    .unwrap()
                    .rgba;
                exact(&mixed, &raw, "mixed opaque depth");
                assert!(
                    mixed[pixel] > 100 && mixed[pixel + 1] > 100 && mixed[pixel + 2] <= 1,
                    "far splat must remain behind opaque plane"
                );
            }
        }
        eprintln!(
            "{}: {count} exact mixed raw/projected GPU ordering controls",
            gpu.backend_label()
        );
    }
}
