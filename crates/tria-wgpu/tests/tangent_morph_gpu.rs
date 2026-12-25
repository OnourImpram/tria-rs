//! GPU adapter regression for tangent-only glTF morphs. The baked reference
//! uses the same CPU morph API as Imported::from_asset and Motion::sample.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria::assets::{MorphTarget as AssetMorph, Primitive};
use tria::prelude::{Mat4, MeshData, Node, Scene, Vec3};
use tria_geometry::MorphTarget;
use tria_render::{Draw, Frame, Material, Sun, Texture};
use tria_wgpu::{Options, Renderer};

#[test]
#[ignore = "requires WebGPU adapter"]
fn tangent_only_morph_matches_cpu_baked_reference_on_gpu() {
    let mut renderer = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size: 256,
        ..Default::default()
    }))
    .unwrap();
    let mesh = MeshData::plane(1.8, 1.8).unwrap();
    let count = mesh.vertices().len();
    let mesh = mesh
        .with_tangents(vec![[1.0, 0.0, 0.0, -1.0]; count])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            tangent_deltas: vec![[-1.0, 1.0, 0.0]; count],
            ..Default::default()
        }])
        .unwrap();
    let primitive = Primitive {
        mesh,
        material: None,
        uv_sets: Default::default(),
        colors: None,
        influences: None,
        morph_targets: vec![AssetMorph {
            positions: None,
            normals: None,
        }],
        flat_normals: false,
    };
    let normal_texture = Arc::new(
        Texture::new(1, 1, vec![218, 128, 218, 255])
            .unwrap()
            .with_color_space(tria_render::ColorSpace::Linear),
    );
    let material = Arc::new(Material {
        normal_texture: Some(normal_texture),
        roughness: 0.7,
        ..Default::default()
    });
    let id = Scene::new().add_root(Node::new("tangent morph")).unwrap();
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 20.0).unwrap();
    let mut frame = Frame::new_with_camera(view, proj, eye);
    frame.sun = Sun {
        direction: Vec3::new(
            std::f32::consts::FRAC_1_SQRT_2,
            0.0,
            std::f32::consts::FRAC_1_SQRT_2,
        ),
        color: [2.0; 3],
    };
    frame.draws.push(
        Draw::new(
            id,
            Arc::new(primitive.mesh.clone()),
            material.clone(),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_morph_weights(vec![0.0]),
    );
    let rest = renderer.render_to_rgba(&frame, 96, 96).unwrap();
    for w in [0.5, 1.0] {
        frame.draws[0].morph_weights = vec![w];
        let gpu = renderer.render_to_rgba(&frame, 96, 96).unwrap();
        assert_ne!(
            gpu.rgba, rest.rgba,
            "tangent morph must change lighting at {w}"
        );
        let mut reference = frame.clone();
        reference.draws[0] = Draw::new(
            id,
            Arc::new(primitive.morphed(&[w]).unwrap()),
            material.clone(),
            Mat4::IDENTITY,
        )
        .unwrap();
        let cpu_baked = renderer.render_to_rgba(&reference, 96, 96).unwrap();
        let max = gpu
            .rgba
            .iter()
            .zip(cpu_baked.rgba)
            .map(|(&a, b)| a.abs_diff(b))
            .max()
            .unwrap();
        assert!(
            max <= 1,
            "CPU bake and GPU deform differ at weight {w}: {max}"
        );
    }
}
