//! Independent two-target glTF and ordinary baked triangle reference.
use super::*;
const DOC: &str = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{"byteLength":132,"uri":"morph.bin"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":36},{"buffer":0,"byteOffset":108,"byteLength":8},{"buffer":0,"byteOffset":116,"byteLength":16}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.25,0],"max":[0.375,0.375,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3","min":[0.5,0,0],"max":[0.5,0,0]},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0.5,0],"max":[0,0.5,0]},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":4,"type":"SCALAR"}],"materials":[{"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"extensions":{"KHR_materials_unlit":{}}}],"meshes":[{"weights":[0.25,0.75],"primitives":[{"attributes":{"POSITION":0},"material":0,"targets":[{"POSITION":1},{"POSITION":2}]}]}],"nodes":[{"name":"A","mesh":0,"translation":[-1,0,0]},{"name":"B","mesh":0,"translation":[1,0,0],"weights":[0.75,0.25]}],"scenes":[{"nodes":[0,1]}],"scene":0,"animations":[{"name":"Shape","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]}"#;
pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const A: [f32; 2] = [0.25, 0.75];
pub(super) const B: [f32; 2] = [0.75, 0.25];
pub(super) const EDIT: [f32; 2] = [0.875, 0.125];
pub(super) const HALF: [f32; 2] = [0.5, 0.5];
fn bin() -> Vec<u8> {
    [
        -0.375_f32, -0.25, 0., 0.375, -0.25, 0., -0.125, 0.375, 0., 0.5, 0., 0., 0.5, 0., 0., 0.5,
        0., 0., 0., 0.5, 0., 0., 0.5, 0., 0., 0.5, 0., 0., 1., 0., 0., 1., 1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect()
}
pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(&[0., 0., 4.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
pub(super) fn load(e: &mut TriaEngine, name: &str) -> (u32, u32, u32) {
    let m = e
        .gltf_from(DOC, name, false, |uri| {
            assert_eq!(uri, "morph.bin");
            Some(bin())
        })
        .unwrap();
    let root = e.model_root(m).unwrap();
    let find = |s: &str| e.find_nodes(Some(s.into()), Some(root)).unwrap()[0];
    assert_eq!(e.model_clips(m).unwrap(), ["Shape"]);
    assert_eq!(e.model_durations(m).unwrap(), [1.]);
    (m, find("A"), find("B"))
}
pub(super) fn weights(e: &TriaEngine, id: u32) -> &[f32] {
    e.stage
        .node_morph_weights(*e.nodes.get(id).unwrap())
        .unwrap()
}
fn near(a: &[f32], b: &[f32]) {
    assert_eq!(a.len(), b.len());
    for (&a, &b) in a.iter().zip(b) {
        assert!(a.is_finite() && (a - b).abs() < 2e-5, "{a} != {b}");
    }
}
fn expected(x: f32, w: [f32; 2]) -> [f32; 6] {
    let x = x + 0.5 * w[0];
    let y = 0.5 * w[1];
    [x - 0.375, y - 0.25, 0., x + 0.375, y + 0.375, 0.]
}
fn baked(wa: [f32; 2], wb: [f32; 2]) -> Vec<u8> {
    let mut e = engine();
    let mat = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    for (x, w) in [(-1., wa), (1., wb)] {
        let dx = x + 0.5 * w[0];
        let dy = 0.5 * w[1];
        let p = vec![
            dx - 0.375,
            dy - 0.25,
            0.,
            dx + 0.375,
            dy - 0.25,
            0.,
            dx - 0.125,
            dy + 0.375,
            0.,
        ];
        let g = e
            .create_geometry(p, Some(vec![0, 1, 2]), None, None, None, None, None, None)
            .unwrap();
        e.add_node(
            "baked",
            None,
            Some(g),
            Some(mat),
            &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
            true,
        )
        .unwrap();
    }
    e.render_cpu().unwrap()
}
pub(super) fn check_pose(
    e: &mut TriaEngine,
    a: u32,
    b: u32,
    wa: [f32; 2],
    wb: [f32; 2],
) -> Vec<u8> {
    assert_eq!(weights(e, a), wa);
    assert_eq!(weights(e, b), wb);
    assert_eq!(e.node_geometries(a).unwrap(), e.node_geometries(b).unwrap());
    for (id, x, w) in [(a, -1., wa), (b, 1., wb)] {
        near(&e.world_bounds(Some(id)).unwrap(), &expected(x, w));
        let px = x + w[0] * 0.5 - 0.125 / 3.;
        let py = w[1] * 0.5 - 0.125 / 3.;
        let f = 4. * (0.9_f32 / 2.).tan();
        assert_eq!(
            e.pick_ndc(px / (f * W as f32 / H as f32), py / f).unwrap()[0] as u32,
            id
        );
    }
    let rgba = e.render_cpu().unwrap();
    assert_eq!(rgba.len(), (W * H * 4) as usize);
    assert_eq!(&rgba[..4], &[0, 0, 0, 255]);
    assert!(rgba.as_chunks::<4>().0.contains(&[255, 0, 0, 255]));
    assert_eq!(rgba, baked(wa, wb));
    rgba
}
pub(super) fn exported(e: &TriaEngine, wa: [f32; 2], wb: [f32; 2]) {
    let glb = e.export_scene_glb_with_animations(false).unwrap();
    let parsed = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
    let asset = parsed.asset();
    for (name, w) in [("A", wa), ("B", wb)] {
        let n = asset.nodes.iter().find(|n| n.name == name).unwrap();
        assert_eq!(n.weights.as_deref(), Some(w.as_slice()));
    }
    assert_eq!(asset.animations.len(), 1);
    let clip = &asset.animations[0];
    assert_eq!(clip.name, "Shape");
    let c: Vec<_> = clip.morph_channels().collect();
    assert_eq!(c.len(), 1);
    assert_eq!(c[0].target_count, 2);
    assert_eq!(c[0].times, [0., 1.]);
    assert_eq!(c[0].values, [0., 0., 1., 1.]);
    assert_eq!(c[0].interpolation, Interpolation::Linear);
}
#[test]
fn r73_manual_morph_native_existing_controls() {
    let mut e = engine();
    let (m, a, b) = load(&mut e, "ours");
    let rest = check_pose(&mut e, a, b, A, B);
    exported(&e, A, B);
    e.play_clip_at(m, 0, "once", 0., 0.5, 0.).unwrap();
    let half = check_pose(&mut e, a, b, HALF, B);
    assert_ne!(half, rest);
    exported(&e, HALF, B);
    e.stop_clips(m, 0.).unwrap();
    assert_eq!(check_pose(&mut e, a, b, A, B), rest);
    println!(
        "R73_MANUAL_MORPH native_existing=true shared_geometry=true node_rest=true original_clip=true full_baked_rgba=true"
    );
}
