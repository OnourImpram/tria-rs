//! Exact custom WGSL pipeline identity on real native GPU adapters.
#![cfg(not(target_arch = "wasm32"))]

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{CustomShaderSource, Frame, Material, ShaderHandle, ShadingModel, Stage};
use tria_scene::Node;
use tria_wgpu::{Options, RenderedImage, Renderer};

const SIZE: u32 = 96;
const RED: &str =
    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(1.0,0.0,0.0,1.0); }";
const GREEN: &str =
    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(0.0,1.0,0.0,1.0); }";
const PARAM: &str = r#"
struct CustomParams { params: array<vec4<f32>, 4>, };
@group(1) @binding(0) var<uniform> u_params: CustomParams;
@fragment fn fs_main() -> @location(0) vec4<f32> { return u_params.params[0]; }
"#;

fn renderer(force_tier1: bool) -> Renderer {
    pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        force_tier1,
        ..Default::default()
    }))
    .unwrap()
}

fn stage(sources: Vec<CustomShaderSource>, transparent: bool) -> (Stage, Vec<ShaderHandle>) {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(MeshData::plane(0.85, 0.85).unwrap());
    let count = sources.len();
    let mut handles = Vec::with_capacity(count);
    for (i, source) in sources.into_iter().enumerate() {
        let handle = stage.register_shader(source);
        let mut node = Node::new("shader probe");
        let x = if count == 1 {
            0.0
        } else {
            (i as f32 * 2.0 - 1.0) * 0.65
        };
        node.transform_mut().set_translation(Vec3::new(x, 0.0, 0.0));
        let node = stage.scene.add_root(node).unwrap();
        let material = stage.materials.insert(Material {
            shading_model: ShadingModel::CustomShader(handle),
            double_sided: true,
            blend: transparent,
            ..Default::default()
        });
        stage.attach(node, mesh, material).unwrap();
        handles.push(handle);
    }
    (stage, handles)
}

fn snapshot(stage: &Stage) -> Frame {
    let eye = Vec3::Z * 4.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(0.8, 1.0, 0.1, 20.0).unwrap();
    let mut frame = stage.extract_with_camera(view, proj, eye, false).unwrap();
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame
}

fn sample(frame: &Frame, image: &RenderedImage, x: f32) -> [u8; 4] {
    let clip = frame
        .view_projection
        .transform_point(Vec3::new(x, 0.0, 0.0))
        .unwrap();
    let sx = ((clip.x * 0.5 + 0.5) * SIZE as f32).floor() as usize;
    let sy = ((0.5 - clip.y * 0.5) * SIZE as f32).floor() as usize;
    let offset = (sy * SIZE as usize + sx) * 4;
    image.rgba[offset..offset + 4].try_into().unwrap()
}
fn red(p: [u8; 4]) -> bool {
    p[0] > 120 && p[1] < 10 && p[2] < 10 && p[3] > 245
}
fn green(p: [u8; 4]) -> bool {
    p[1] > 120 && p[0] < 10 && p[2] < 10 && p[3] > 245
}

fn param_source(label: &str, rgb: [f32; 3]) -> CustomShaderSource {
    let mut params = [0.0; 16];
    params[..3].copy_from_slice(&rgb);
    params[3] = 1.0;
    CustomShaderSource::new(label, PARAM).with_uniform_params(params)
}

#[test]
#[ignore = "requires real GPU adapter"]
fn exact_custom_shader_source_identity_survives_hot_reload_and_collision() {
    for force_tier1 in [false, true] {
        let mut gpu = renderer(force_tier1);
        let mut reference = renderer(force_tier1);
        println!(
            "actual adapter {:?}, tier {:?}",
            gpu.adapter_info(),
            gpu.tier()
        );
        for transparent in [false, true] {
            gpu.clear_cache();
            reference.clear_cache();
            println!("transparent pipeline: {transparent}");
            let (mut live, handles) = stage(vec![CustomShaderSource::new("red", RED)], transparent);
            let handle = handles[0];
            let red_frame = snapshot(&live);
            let first = gpu.render_to_rgba(&red_frame, SIZE, SIZE).unwrap();
            let p = sample(&red_frame, &first, 0.0);
            assert!(red(p), "real red positive control {p:?}");
            assert_eq!(gpu.custom_pipeline_count(), 1);

            // Public source field changed in a cloned resource; Store::replace
            // preserves the handle, exactly as a native hot-reload caller can do.
            let mut next = live.custom_shaders.get(handle).unwrap().as_ref().clone();
            let stale_hash = next.hash;
            next.wgsl = GREEN.to_owned();
            assert_eq!(next.hash, stale_hash);
            next.validate().unwrap();
            live.custom_shaders.replace(handle, next).unwrap();
            let green_frame = snapshot(&live);
            assert_eq!(red_frame.custom_shaders[&handle].wgsl, RED);
            assert_eq!(green_frame.custom_shaders[&handle].wgsl, GREEN);
            assert_eq!(
                red_frame.custom_shaders[&handle].hash,
                green_frame.custom_shaders[&handle].hash
            );
            let warm = gpu.render_to_rgba(&green_frame, SIZE, SIZE).unwrap();
            let fresh = reference.render_to_rgba(&green_frame, SIZE, SIZE).unwrap();
            let [actual, expected] = [
                sample(&green_frame, &warm, 0.0),
                sample(&green_frame, &fresh, 0.0),
            ];
            println!(
                "hot reload stale hash {stale_hash:016x}, reused {actual:?}, fresh {expected:?}, count {}",
                gpu.custom_pipeline_count()
            );
            assert!(green(actual) && green(expected));
            assert_ne!(warm.rgba, first.rgba);
            assert_eq!(warm.rgba, fresh.rgba);
            assert_eq!(gpu.custom_pipeline_count(), 2);
            // The immutable old Frame remains red after the live Stage changes.
            let old_again = gpu.render_to_rgba(&red_frame, SIZE, SIZE).unwrap();
            assert_eq!(old_again.rgba, first.rgba);
            assert_eq!(gpu.custom_pipeline_count(), 2);
            gpu.clear_cache();
            assert_eq!(gpu.custom_pipeline_count(), 0);
            let cleared = gpu.render_to_rgba(&green_frame, SIZE, SIZE).unwrap();
            assert_eq!(cleared.rgba, fresh.rgba);
            assert_eq!(gpu.custom_pipeline_count(), 1);
            println!(
                "old Frame remains exact red; cache clear/rebuild preserves complete green image"
            );

            // Two different valid source texts deliberately share the public hash.
            // In addition to the hot-reload case, simultaneous separate handles
            // must never alias a compiled pipeline for different shader text.
            gpu.clear_cache();
            reference.clear_cache();
            let a = CustomShaderSource::new("collision red", RED);
            let b = CustomShaderSource::new("collision green", GREEN);
            let true_hash = b.hash;
            let mut collided = b.clone();
            collided.hash = a.hash;
            assert_ne!(true_hash, collided.hash);
            let (bad, _) = stage(vec![a.clone(), collided], transparent);
            let (good, _) = stage(vec![a, b], transparent);
            let bad_frame = snapshot(&bad);
            let good_frame = snapshot(&good);
            let wrong = gpu.render_to_rgba(&bad_frame, SIZE, SIZE).unwrap();
            let correct = reference.render_to_rgba(&good_frame, SIZE, SIZE).unwrap();
            let actual = [
                sample(&bad_frame, &wrong, -0.65),
                sample(&bad_frame, &wrong, 0.65),
            ];
            let expected = [
                sample(&good_frame, &correct, -0.65),
                sample(&good_frame, &correct, 0.65),
            ];
            println!(
                "deliberate collision actual {actual:?}, distinct hash control {expected:?}, counts {}/{}",
                gpu.custom_pipeline_count(),
                reference.custom_pipeline_count()
            );
            assert!(red(expected[0]) && green(expected[1]));
            assert_eq!(actual, expected);
            assert_eq!(wrong.rgba, correct.rgba);
            assert_eq!(gpu.custom_pipeline_count(), 2);
            assert_eq!(reference.custom_pipeline_count(), 2);

            // Same WGSL should share one pipeline regardless of per-instance
            // parameters/label. Actual red/green output proves params are separate.
            gpu.clear_cache();
            let p0 = param_source("params red", [1.0, 0.0, 0.0]);
            let p1 = param_source("params green", [0.0, 1.0, 0.0]);
            assert_eq!(p0.hash, p1.hash);
            let (shared, _) = stage(vec![p0.clone(), p1.clone()], transparent);
            let param_frame = snapshot(&shared);
            let params = gpu.render_to_rgba(&param_frame, SIZE, SIZE).unwrap();
            let samples = [
                sample(&param_frame, &params, -0.65),
                sample(&param_frame, &params, 0.65),
            ];
            assert!(red(samples[0]) && green(samples[1]));
            assert_eq!(gpu.custom_pipeline_count(), 1);
            println!(
                "same WGSL distinct label/params {samples:?}, one pipeline; shader bytes {}",
                PARAM.len()
            );

            // Only the public hash hint changes: neither image nor pipeline
            // identity should depend on the caller-controlled metadata.
            let mut other_hint = p1;
            other_hint.hash ^= 1;
            let (hint_stage, _) = stage(vec![p0, other_hint], transparent);
            let hint_frame = snapshot(&hint_stage);
            let same = gpu.render_to_rgba(&hint_frame, SIZE, SIZE).unwrap();
            assert_eq!(same.rgba, params.rgba);
            assert_eq!(gpu.custom_pipeline_count(), 1);
            println!(
                "identical shader text with different hash hint retained {} pipeline; pixels identical",
                gpu.custom_pipeline_count()
            );
        }
    }
}
