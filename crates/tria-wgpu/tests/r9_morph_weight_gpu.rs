//! Actual-adapter checks for tiny nonzero morph weights in both GPU tiers.
//! The mathematical reference has the same final attributes baked into its
//! rest mesh, with no morph upload or shader morph work.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{ColorSpace, CsmSettings, Draw, Frame, Material, Texture};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};

fn meshes(size: f32, scale: f32, w: f32) -> (Arc<MeshData>, Arc<MeshData>) {
    let plane = MeshData::plane(size, size).unwrap();
    let count = plane.vertices().len();
    let p = [scale, 0., 0.];
    let n = [scale, 0., -scale];
    let t = [-scale, scale, 0.];
    let dynamic = plane
        .clone()
        .with_tangents(vec![[1., 0., 0., -1.]; count])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![p; count],
            normal_deltas: vec![n; count],
            tangent_deltas: vec![t; count],
            ..Default::default()
        }])
        .unwrap();
    let baked = MeshData::from_vertices(
        plane
            .vertices()
            .iter()
            .map(|v| Vertex {
                position: v.position + Vec3::from_array(p) * w,
                normal: v.normal + Vec3::from_array(n) * w,
                ..*v
            })
            .collect(),
        plane.indices().to_vec(),
    )
    .unwrap()
    .with_tangents(vec![[1. + t[0] * w, t[1] * w, t[2] * w, -1.]; count])
    .unwrap();
    (Arc::new(dynamic), Arc::new(baked))
}

fn draw(mesh: Arc<MeshData>, mat: Arc<Material>, z: f32, w: f32) -> Draw {
    Draw::new(
        Scene::new()
            .add_root(Node::new("R9 morph fixture"))
            .unwrap(),
        mesh,
        mat,
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
    .with_morph_weights(vec![w])
}

fn exact(a: &[u8], b: &[u8], label: &str) {
    let changed = a.iter().zip(b).filter(|(a, b)| a != b).count();
    assert_eq!(a.len(), b.len());
    assert_eq!(changed, 0, "{label}: mismatched RGBA bytes");
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn small_nonzero_morphs_match_baked_color_normal_tangent_and_shadow() {
    let material = Arc::new(Material {
        roughness: 0.7,
        normal_texture: Some(Arc::new(
            Texture::new(1, 1, vec![218, 128, 218, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear),
        )),
        ..Default::default()
    });
    let shadow_mat = Arc::new(Material::default());
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 256,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let mut color = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
        color.sun.direction = Vec3::new(1., 0., 1.).try_normalize().unwrap();
        color.sun.color = [2.; 3];
        let mut shadow = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.);
        shadow.sun.direction = Vec3::new(1., 0., -1.).try_normalize().unwrap();
        shadow.sun.color = [5.; 3];
        shadow.ambient = [0.06; 3];
        shadow.csm = Some(CsmSettings {
            resolution: 256,
            ..Default::default()
        });
        shadow.draws.push(draw(
            Arc::new(MeshData::plane(2., 2.).unwrap()),
            shadow_mat.clone(),
            0.75,
            0.,
        ));
        let unshadowed = gpu.render_to_rgba(&shadow, 128, 128).unwrap().rgba;
        let (mesh, _) = meshes(0.6, 1e6, 0.);
        color.draws.push(draw(mesh, material.clone(), 0.5, 0.));
        let rest_color = gpu.render_to_rgba(&color, 80, 80).unwrap().rgba;
        let (mesh, _) = meshes(0.34, 1e6, 0.);
        shadow.shadow_casters = vec![draw(mesh, shadow_mat.clone(), 0.25, 0.)];
        let rest_shadow = gpu.render_to_rgba(&shadow, 128, 128).unwrap().rgba;
        assert_ne!(
            rest_shadow, unshadowed,
            "caster-only control must shade receiver"
        );

        for (w, scale) in [
            (0., 1e6),
            (-0., 1e6),
            (5e-7, 1e6),
            (-5e-7, 1e6),
            (1e-6, 1e6),
            (-1e-6, 1e6),
            (0.5, 1.),
        ] {
            let (dynamic, baked) = meshes(0.6, scale, w);
            color.draws[0] = draw(dynamic, material.clone(), 0.5, w);
            let actual = gpu.render_to_rgba(&color, 80, 80).unwrap().rgba;
            color.draws[0] = draw(baked, material.clone(), 0.5, 0.);
            let expected = gpu.render_to_rgba(&color, 80, 80).unwrap().rgba;
            exact(
                &actual,
                &expected,
                &format!("tier1={force_tier1}, color w={w}"),
            );
            if w != 0. {
                assert_ne!(
                    expected, rest_color,
                    "pose control must change color at {w}"
                );
            }

            let (dynamic, baked) = meshes(0.34, scale, w);
            shadow.shadow_casters = vec![draw(dynamic, shadow_mat.clone(), 0.25, w)];
            let actual = gpu.render_to_rgba(&shadow, 128, 128).unwrap().rgba;
            shadow.shadow_casters = vec![draw(baked, shadow_mat.clone(), 0.25, 0.)];
            let expected = gpu.render_to_rgba(&shadow, 128, 128).unwrap().rgba;
            exact(
                &actual,
                &expected,
                &format!("tier1={force_tier1}, shadow w={w}"),
            );
            if w != 0. {
                assert_ne!(
                    expected, rest_shadow,
                    "pose control must move shadow at {w}"
                );
            }
        }
        eprintln!(
            "tiny morph color and shadow exact on {}",
            gpu.backend_label()
        );
    }
}
