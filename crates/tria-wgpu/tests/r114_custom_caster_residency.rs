//! Off-camera custom shader caster-only resources have no submitted GPU consumer.
//! Genuine Stage extraction with an active spot shadow, independent omitted-caster
//! reference, cold/warm/shared/visible transitions. Native software device only.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CustomShaderSource, Frame, LightShadow, Material, ShadingModel, SpotLight, Stage,
    Texture, TextureFilter, ToneMapMode,
};
use tria_scene::Node;
use tria_wgpu::{GpuError, Options, RenderTier, Renderer, Stats};

const SIZE: u32 = 96;
const N: usize = 16;
const MODES: [(&str, bool, u32, RenderTier); 3] = [
    ("full1", false, 1, RenderTier::WebGpuFull),
    ("full4", false, 4, RenderTier::WebGpuFull),
    ("tier1", true, 1, RenderTier::WebGl2Downlevel),
];
fn frame(stage: &Stage) -> Frame {
    // Exact known local-light culling geometry: source blocker x=4.5,
    // outside the orthographic [-2,2] image, inside the spot shadow cone.
    let eye = Vec3::Y * 20.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, -Vec3::Z).unwrap();
    let proj = Mat4::orthographic_rh_zo(-2.0, 2.0, -2.0, 2.0, 0.1, 40.0).unwrap();
    let mut f = stage.extract_with_camera(view, proj, eye, true).unwrap();
    f.clear = [0., 0., 0., 1.];
    f.ambient = [0.; 3];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.validate().unwrap();
    f
}
fn authored() -> (Frame, Frame, Frame) {
    let mut stage = Stage::default();
    stage.lights.sun = None;
    stage.lights.spots.push(SpotLight {
        position: Vec3::new(9., 5., 0.),
        direction: Vec3::new(-9., -5., 0.),
        color: [1.; 3],
        intensity: 200.,
        range: 40.,
        inner_angle: 0.6,
        outer_angle: 0.7,
    });
    stage.lights.spot_shadows.push(LightShadow {
        light: 0,
        ..Default::default()
    });
    let floor = stage.scene.add_root(Node::new("receiver")).unwrap();
    stage
        .scene
        .node_mut(floor)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::Y * -0.5);
    let mesh = stage.meshes.insert(MeshData::cuboid(12., 1., 12.).unwrap());
    let material = stage.materials.insert(Material {
        roughness: 1.,
        ..Default::default()
    });
    stage.attach(floor, mesh, material).unwrap();
    let shader = stage.register_shader(CustomShaderSource::new(
        "R114 textured custom",
        r#"
@group(1) @binding(1) var image: texture_2d<f32>;
@group(1) @binding(2) var samp: sampler;
@fragment fn fs_main() -> @location(0) vec4<f32> {
    return textureSampleLevel(image, samp, vec2<f32>(0.5), 0.0);
}
"#,
    ));
    let at = Vec3::new(4.5, 2.5, 0.);
    let mut first = None;
    for i in 0..N {
        let mut node = Node::new(format!("custom-offcamera-{i}"));
        node.transform_mut().set_translation(at);
        let node = stage.scene.add_root(node).unwrap();
        let mesh = stage.meshes.insert(MeshData::cuboid(0.4, 2., 2.).unwrap());
        let texture = Arc::new(
            Texture::new(64, 64, [255 - i as u8, 0, 0, 255].repeat(4096))
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        );
        let material = stage.materials.insert(Material {
            shading_model: ShadingModel::CustomShader(shader),
            texture: Some(texture),
            ..Default::default()
        });
        stage.attach(node, mesh, material).unwrap();
        if i == 0 {
            first = Some((node, mesh, material));
        }
    }
    let (first_node, first_mesh, first_material) = first.unwrap();
    let hidden = frame(&stage);
    assert_eq!((hidden.draws.len(), hidden.shadow_casters.len()), (1, N));
    assert_eq!(hidden.draws[0].node, floor);
    assert!(hidden.shadow_casters.iter().all(|d| matches!(d.material.effective_shading_model(),ShadingModel::CustomShader(h) if h==shader)));
    assert_eq!(
        hidden
            .shadow_casters
            .iter()
            .map(|d| Arc::as_ptr(&d.mesh))
            .collect::<std::collections::HashSet<_>>()
            .len(),
        N
    );
    assert_eq!(
        hidden
            .shadow_casters
            .iter()
            .map(|d| Arc::as_ptr(d.material.texture.as_ref().unwrap()))
            .collect::<std::collections::HashSet<_>>()
            .len(),
        N
    );
    stage
        .scene
        .node_mut(first_node)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(0., 2.5, 0.));
    let revealed = frame(&stage);
    assert_eq!(
        (revealed.draws.len(), revealed.shadow_casters.len()),
        (2, N - 1)
    );
    assert!(revealed.draws.iter().any(|d| d.node == first_node));
    stage
        .scene
        .node_mut(first_node)
        .unwrap()
        .transform_mut()
        .set_translation(at);
    let mut node = Node::new("visible-shared-peer");
    node.transform_mut().set_translation(Vec3::new(0., 2.5, 0.));
    let peer = stage.scene.add_root(node).unwrap();
    stage.attach(peer, first_mesh, first_material).unwrap();
    let shared = frame(&stage);
    assert_eq!((shared.draws.len(), shared.shadow_casters.len()), (2, N));
    let a = shared.draws.iter().find(|d| d.node == peer).unwrap();
    let b = shared
        .shadow_casters
        .iter()
        .find(|d| d.node == first_node)
        .unwrap();
    assert!(Arc::ptr_eq(&a.mesh, &b.mesh));
    assert!(Arc::ptr_eq(
        a.material.texture.as_ref().unwrap(),
        b.material.texture.as_ref().unwrap()
    ));
    (hidden, revealed, shared)
}
fn omitted(f: &Frame) -> Frame {
    let mut r = f.clone();
    r.shadow_casters.clear();
    r
}
fn metrics(s: Stats) -> [usize; 4] {
    [
        s.mesh_uploads as usize,
        s.texture_uploads as usize,
        s.resident_meshes,
        s.resident_textures,
    ]
}
fn draws(s: Stats) -> (u32, u64, u32, u32) {
    (s.instances, s.triangles, s.color_draws, s.shadow_draws)
}
fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |h, x| {
        (h ^ u64::from(*x)).wrapping_mul(0x100000001b3)
    })
}
fn observe(gpu: &mut Renderer, mode: &str, case: &str, f: &Frame) -> (Vec<u8>, Stats, usize) {
    let image = gpu.render_to_rgba(f, SIZE, SIZE).unwrap();
    gpu.check_errors().unwrap();
    assert_eq!(image.rgba.len(), (SIZE * SIZE * 4) as usize);
    if let Some(path) = std::env::var_os("TRIA_R114_RAW") {
        let path = std::path::Path::new(&path);
        std::fs::create_dir_all(path).unwrap();
        std::fs::write(path.join(format!("{mode}-{case}.rgba")), &image.rgba).unwrap();
    }
    let count = gpu.custom_pipeline_count();
    let m = metrics(image.stats);
    let d = draws(image.stats);
    println!(
        "R114_CUSTOM_CASTER_ROW mode={mode} case={case} mesh={} texture={} resident_mesh={} resident_texture={} instances={} triangles={} color={} shadow={} pipeline={count} fnv={:016x}",
        m[0],
        m[1],
        m[2],
        m[3],
        d.0,
        d.1,
        d.2,
        d.3,
        fnv(&image.rgba)
    );
    (image.rgba, image.stats, count)
}
#[test]
#[ignore = "requires actual native software Vulkan adapter"]
fn r114_offcamera_custom_casters_do_not_upload_unused_resources() {
    let mut observations = Vec::new();
    for (mode, force_tier1, sample_count, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            force_fallback_adapter: true,
            sample_count,
            shadow_size: 0,
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), sample_count);
        println!(
            "R114_CUSTOM_CASTER_ADAPTER mode={mode} tier={tier:?} samples={sample_count} {:?}",
            gpu.adapter_info()
        );
        let (hidden, revealed, shared) = authored();
        let base = omitted(&hidden);
        let visible = omitted(&revealed);
        let (b, bs, bp) = observe(&mut gpu, mode, "base", &base);
        assert_eq!(metrics(bs), [1, 0, 1, 0]);
        assert_eq!(bp, 0);
        assert!(b.as_chunks::<4>().0.iter().any(|p| p[0] > 32));
        // A real ordinary off-camera caster of the same geometry must still
        // cast a visible spot shadow. This is not a no-shadows fixture.
        let mut ordinary = hidden.clone();
        ordinary.shadow_casters.truncate(1);
        ordinary.shadow_casters[0].material = Arc::new(Material::default());
        gpu.clear_cache();
        let (o, os, op) = observe(&mut gpu, mode, "ordinary_shadow", &ordinary);
        assert_ne!(o, b);
        assert_eq!(metrics(os), [2, 0, 2, 0]);
        assert_eq!(op, 0);
        gpu.clear_cache();
        let (v, vs, vp) = observe(&mut gpu, mode, "visible_reference", &visible);
        assert_ne!(v, b);
        assert_eq!(metrics(vs), [2, 1, 2, 1]);
        assert_eq!(vp, 1);
        assert!(v.as_chunks::<4>().0.contains(&[255, 0, 0, 255]));
        gpu.clear_cache();
        let (a, as_, ap) = observe(&mut gpu, mode, "hidden_cold", &hidden);
        assert_eq!(a, b);
        assert_eq!(draws(as_), draws(bs));
        assert_eq!(ap, 0);
        let (w, ws, wp) = observe(&mut gpu, mode, "hidden_warm", &hidden);
        assert_eq!(w, b);
        assert_eq!(draws(ws), draws(bs));
        assert_eq!(wp, 0);
        let (r, rs, rp) = observe(&mut gpu, mode, "reveal", &revealed);
        assert_eq!(r, v);
        assert_eq!(draws(rs), draws(vs));
        assert_eq!(rp, 1);
        let (rw, rws, rwp) = observe(&mut gpu, mode, "reveal_warm", &revealed);
        assert_eq!(rw, v);
        assert_eq!(draws(rws), draws(vs));
        assert_eq!(rwp, 1);
        let (h, hs, hp) = observe(&mut gpu, mode, "hidden_again", &hidden);
        assert_eq!(h, b);
        assert_eq!(draws(hs), draws(bs));
        assert_eq!(hp, 1); // previously used still-live shader cache
        gpu.clear_cache();
        let (s, ss, sp) = observe(&mut gpu, mode, "shared_cold", &shared);
        assert_eq!(s, v);
        assert_eq!(draws(ss), draws(vs));
        assert_eq!(sp, 1);
        let (sw, sws, swp) = observe(&mut gpu, mode, "shared_warm", &shared);
        assert_eq!(sw, v);
        assert_eq!(draws(sws), draws(vs));
        assert_eq!(swp, 1);
        // Retain the existing typed texture extent denial even on this
        // no-consumer route; no oversized GPU allocation is attempted.
        gpu.clear_cache();
        let max = gpu.device().limits().max_texture_dimension_2d;
        let width = max.checked_add(1).unwrap();
        let too_wide = Arc::new(Texture::new(width, 1, vec![255; width as usize * 4]).unwrap());
        let mut bad = hidden.clone();
        Arc::make_mut(&mut bad.shadow_casters[0].material).texture = Some(too_wide);
        match gpu.render_to_rgba(&bad, SIZE, SIZE) {
            Err(GpuError::Size {
                width: w,
                height: h,
                max: m,
            }) => assert_eq!((w, h, m), (width, 1, max)),
            other => panic!("unexpected no-consumer texture extent result: {other:?}"),
        };
        println!(
            "R114_CUSTOM_CASTER_EXTENT mode={mode} width={width} height=1 max={max} typed=true"
        );
        gpu.check_errors().unwrap();
        drop(bad);
        let (recovered, _, _) = observe(&mut gpu, mode, "recovered", &base);
        assert_eq!(recovered, b);
        observations.push([
            metrics(as_),
            metrics(ws),
            metrics(rs),
            metrics(rws),
            metrics(hs),
            metrics(ss),
            metrics(sws),
        ]);
    }
    println!(
        "R114_CUSTOM_CASTER_TERMINAL modes={} target_rows={}",
        observations.len(),
        observations.len() * 7
    );
    let expected = [
        [1, 0, 1, 0],
        [0, 0, 1, 0],
        [1, 1, 2, 1],
        [0, 0, 2, 1],
        [0, 0, 2, 1],
        [2, 1, 2, 1],
        [0, 0, 2, 1],
    ];
    assert_eq!(
        observations,
        vec![expected; 3],
        "R114_CUSTOM_CASTER_UNUSED_RESIDENCY"
    );
}
