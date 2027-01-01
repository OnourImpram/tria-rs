//! Proposed R110 actual native GPU admission witness: raw custom non-triangles.
//! The supported custom raster contract is not expanded here. A visible unstyled
//! LineList or PointList must be rejected rather than silently drawn as triangles.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{CustomShaderSource, Draw, Frame, Material, ShadingModel, Stage, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer};

const RED: [u8; 4] = [255, 0, 0, 255];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const SHADER: &str =
    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(1.0, 0.0, 0.0, 1.0); }";
const DENIAL: &str = "custom WGSL requires triangle-list topology";

fn vertex(x: f32, y: f32) -> Vertex {
    Vertex {
        position: Vec3::new(x, y, 0.0),
        normal: Vec3::Z,
        uv: [0.5, 0.5],
    }
}

fn fixture(mesh: &Arc<MeshData>, custom: bool, visible: bool) -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.layer_mask = 1;
    let mut material = Material {
        base_color: [1.0, 0.0, 0.0, 1.0],
        unlit: !custom,
        double_sided: true,
        ..Default::default()
    };
    if custom {
        let source = CustomShaderSource::new("r110 constant red", SHADER);
        let handle = Stage::default().register_shader(source.clone());
        frame.custom_shaders.insert(handle, Arc::new(source));
        material.shading_model = ShadingModel::CustomShader(handle);
    }
    let node = Scene::new()
        .add_root(Node::new("r110 raw topology"))
        .unwrap();
    let mut draw = Draw::new(
        node,
        mesh.clone(),
        Arc::new(material),
        Mat4::from_translation(Vec3::Z * 0.5),
    )
    .unwrap();
    draw.layer_mask = if visible { 1 } else { 2 };
    frame.draws.push(draw);
    frame.validate().unwrap();
    frame
}

fn red_pixels(rgba: &[u8]) -> usize {
    assert_eq!(rgba.len(), 64 * 64 * 4);
    rgba.as_chunks::<4>()
        .0
        .iter()
        .filter(|p| **p == RED)
        .count()
}

#[test]
#[ignore = "requires a genuine native GPU or software adapter"]
fn r110_visible_raw_custom_shader_topology_requires_typed_denial() {
    let tri = Arc::new(MeshData::plane(0.75, 0.75).unwrap());
    let line = Arc::new(
        MeshData::from_lines(vec![vertex(-0.6, 0.0), vertex(0.6, 0.0)], vec![0, 1]).unwrap(),
    );
    let point = Arc::new(MeshData::from_points(vec![vertex(0.0, 0.0)], vec![0]).unwrap());
    let mut observations = Vec::new();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let expected_tier = if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        };
        assert_eq!(gpu.tier(), expected_tier, "distinct actual negotiated tier");
        println!(
            "R110_CUSTOM_TOPOLOGY_ADAPTER tier={:?} {:?}",
            gpu.tier(),
            gpu.adapter_info()
        );
        assert_eq!(gpu.sample_count(), 1);
        let good = gpu
            .render_to_rgba(&fixture(&tri, true, true), 64, 64)
            .unwrap();
        assert!(red_pixels(&good.rgba) > 0);
        assert_eq!(gpu.custom_pipeline_count(), 1);
        println!(
            "R110_CUSTOM_TOPOLOGY_TRI tier={:?} red={}",
            gpu.tier(),
            red_pixels(&good.rgba)
        );
        for (name, mesh) in [("line", &line), ("point", &point)] {
            gpu.clear_cache();
            let ordinary = fixture(mesh, false, true);
            let baseline = gpu.render_to_rgba(&ordinary, 64, 64).unwrap();
            assert!(red_pixels(&baseline.rgba) > 0, "ordinary {name} is visible");
            assert_eq!(gpu.custom_pipeline_count(), 0);
            let hidden = gpu
                .render_to_rgba(&fixture(mesh, true, false), 64, 64)
                .unwrap();
            assert!(hidden.rgba.as_chunks::<4>().0.iter().all(|p| *p == BLACK));
            assert_eq!(gpu.custom_pipeline_count(), 0);
            let rejected = gpu.render_to_rgba(&fixture(mesh, true, true), 64, 64);
            let (typed, returned_red, reason) = match rejected {
                Err(GpuError::InvalidFrame(reason)) => {
                    assert_eq!(reason, DENIAL, "topology-specific typed admission reason");
                    (true, None, Some(reason))
                }
                Ok(image) => (false, Some(red_pixels(&image.rgba)), None),
                Err(other) => panic!("unexpected {name} backend/portable result: {other}"),
            };
            let cached = gpu.custom_pipeline_count();
            gpu.check_errors().unwrap();
            let recovered = gpu.render_to_rgba(&ordinary, 64, 64).unwrap();
            assert_eq!(recovered.rgba, baseline.rgba);
            println!(
                "R110_CUSTOM_TOPOLOGY_ROW tier={:?} kind={name} ordinary_red={} typed={typed} returned_red={returned_red:?} reason={reason:?} cached={cached} masked=true recovered=true",
                gpu.tier(),
                red_pixels(&baseline.rgba)
            );
            observations.push((typed, cached));
        }
    }
    // Do not stop at the first false target: healthy controls and all four
    // actual visible cases must be observed before classification.
    assert_eq!(
        observations,
        vec![(true, 0); 4],
        "R110_RAW_CUSTOM_TOPOLOGY_REQUIRES_TYPED_DENIAL"
    );
}
