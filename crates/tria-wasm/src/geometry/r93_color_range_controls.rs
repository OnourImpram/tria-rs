//! Existing whole-color update is the independent old reference, not the proposed bridge.
use super::*;
use std::sync::Arc;

pub(super) const CAP: u32 = 64 * 1024 * 1024;
pub(super) const PAYLOAD: u32 = 504;
pub(super) const P: [f32; 18] = [
    -0.5, -0.625, 0., -0.25, -0.625, 0., -0.375, -0.375, 0., 0.25, -0.625, 0., 0.5, -0.625, 0.,
    0.375, -0.375, 0.,
];
pub(super) const I: [u32; 6] = [0, 1, 2, 3, 4, 5];
pub(super) const RED: [f32; 4] = [1., 0., 0., 1.];
pub(super) const GREEN: [f32; 4] = [0., 1., 0., 1.];
pub(super) const BLUE: [f32; 4] = [0., 0., 1., 1.];
pub(super) const MASK: [f32; 4] = [0., 0., 1., 0.];
const W: usize = 96;
const H: usize = 72;

pub(super) fn colors(selected: [f32; 4]) -> Vec<f32> {
    [RED.repeat(3), selected.repeat(3)].concat()
}
pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}
pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}
pub(super) fn replace(e: &mut TriaEngine, id: u32, mesh: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, mesh).is_some());
}
pub(super) fn authored(e: &mut TriaEngine, selected: [f32; 4], smooth: bool) -> u32 {
    let id = e
        .create_geometry(
            P.to_vec(),
            Some(I.to_vec()),
            (!smooth).then(|| [0., 0., 1.].repeat(6)),
            Some([0.75, 0.5].repeat(6)),
            Some([0.25, 0.5].repeat(6)),
            Some(colors(selected)),
            Some([1., 0., 0., 1.].repeat(6)),
            None,
        )
        .unwrap();
    let mut mesh = allocation(e, id).as_ref().clone();
    mesh.set_source_uv0(Some(vec![[0.125, 0.25]; 6])).unwrap();
    replace(e, id, mesh);
    id
}
pub(super) fn whole(e: &mut TriaEngine, id: u32, selected: [f32; 4]) {
    e.update_geometry(
        id,
        None,
        None,
        None,
        None,
        None,
        Some(colors(selected)),
        None,
        None,
    )
    .unwrap();
}
pub(super) fn other_streams(a: &MeshData, b: &MeshData) {
    assert_eq!(a.vertices(), b.vertices());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.uv1(), b.uv1());
    assert_eq!(a.source_uv0(), b.source_uv0());
    assert_eq!(a.tangents(), b.tangents());
    assert_eq!(a.joints(), b.joints());
    assert_eq!(a.weights(), b.weights());
    assert_eq!(a.morph_targets(), b.morph_targets());
}

fn create_node(e: &mut TriaEngine, name: &str, geometry: u32, x: f32) -> u32 {
    let material = e
        .set_material(
            None,
            "unlit,baseColor,alphaCutoff",
            &[1., 1., 1., 1., 1., 0.5],
        )
        .unwrap();
    e.add_node(
        name,
        None,
        Some(geometry),
        Some(material),
        &[x, 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap()
}
pub(super) struct Fixture {
    pub e: TriaEngine,
    pub g: u32,
    pub copy: u32,
    pub a: u32,
    pub b: u32,
    pub c: u32,
}
pub(super) fn fixture(selected: [f32; 4]) -> Fixture {
    let mut e = TriaEngine::new(W as u32, H as u32).unwrap();
    e.set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let g = authored(&mut e, selected, false);
    let copy = if selected == GREEN {
        e.clone_geometry(g).unwrap()
    } else {
        authored(&mut e, GREEN, false)
    };
    let a = create_node(&mut e, "left", g, -1.);
    let b = create_node(&mut e, "right", g, 1.);
    let c = create_node(&mut e, "clone", copy, 0.);
    Fixture {
        e,
        g,
        copy,
        a,
        b,
        c,
    }
}
pub(super) fn attachments(f: &Fixture) {
    assert_eq!(f.e.node_geometries(f.a).unwrap(), vec![f.g]);
    assert_eq!(f.e.node_geometries(f.b).unwrap(), vec![f.g]);
    assert_eq!(f.e.node_geometries(f.c).unwrap(), vec![f.copy]);
}
// Exact authored whole-packet oracle; no decoder/re-encoder of the actual bytes.
pub(super) fn packet(selected: [f32; 4]) -> Vec<u8> {
    let mut b = Vec::new();
    for v in [1_u32, 0, 6, 6, 15] {
        b.extend(v.to_le_bytes());
    }
    for v in P
        .into_iter()
        .chain([0_f32, 0., 1.].repeat(6))
        .chain([0.75_f32, 0.5].repeat(6))
        .chain([0.25_f32, 0.5].repeat(6))
        .chain([0.125_f32, 0.25].repeat(6))
        .chain(colors(selected))
        .chain([1_f32, 0., 0., 1.].repeat(6))
    {
        b.extend(v.to_le_bytes());
    }
    for v in I {
        b.extend(v.to_le_bytes());
    }
    assert_eq!(b.len(), 524);
    b
}
pub(super) fn image(f: &mut Fixture, selected: [f32; 4]) -> Vec<u8> {
    let bytes = f.e.render_cpu().unwrap();
    assert_eq!(bytes.len(), W * H * 4);
    let r = [255, 0, 0, 255];
    let g = [0, 255, 0, 255];
    let black = [0, 0, 0, 255];
    let s = if selected == GREEN {
        g
    } else if selected == BLUE {
        [0, 0, 255, 255]
    } else {
        black
    };
    // Existing coordinate projections are exact. Geometric pick deliberately ignores alpha,
    // hence the two masked triangles still pick their original nodes.
    for (x, y, rgba, node) in [
        (15, 48, r, Some(f.a)),
        (33, 48, s, Some(f.a)),
        (63, 48, r, Some(f.b)),
        (81, 48, s, Some(f.b)),
        (39, 48, r, Some(f.c)),
        (57, 48, g, Some(f.c)),
        (57, 30, black, None),
    ] {
        let start = (y * W + x) * 4;
        assert_eq!(&bytes[start..start + 4], &rgba, "{x},{y}");
        assert_eq!(
            f.e.pick_pixel(x as u32, y as u32).unwrap().first().copied(),
            node.map(f64::from),
            "{x},{y}"
        );
    }
    // Full independent flat-colour frame from analytic projected triangles, pixel-centre coverage.
    let mut expected = black.repeat(W * H);
    for (shift, other) in [(-24_i32, s), (0, g), (24, s)] {
        for (left, rgb) in [(36_i32, r), (54_i32, other)] {
            for y in 45..51 {
                for x in left + shift..left + shift + 6 {
                    let xx = 2 * x + 1;
                    let yy = 2 * y + 1;
                    let center = 2 * (left + shift + 3);
                    let delta = yy - 90;
                    if 2 * (xx - center).abs() < delta {
                        let at = (y as usize * W + x as usize) * 4;
                        expected[at..at + 4].copy_from_slice(&rgb);
                    }
                }
            }
        }
    }
    assert_eq!(bytes, expected);
    bytes
}
#[test]
fn r93_color_range_native_existing_whole_update_reference() {
    let mut f = fixture(GREEN);
    let mut blue = fixture(BLUE);
    let mut masked = fixture(MASK);
    let before = image(&mut f, GREEN);
    let expected_blue = image(&mut blue, BLUE);
    let expected_mask = image(&mut masked, MASK);
    assert_ne!(before, expected_blue);
    assert_ne!(expected_blue, expected_mask);
    let old = allocation(&f.e, f.g);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    assert_eq!(static_mesh_payload(&old), Some(PAYLOAD as usize));
    let old_packet = f.e.geometry_attributes_snapshot(f.g, PAYLOAD).unwrap();
    assert_eq!(old_packet, packet(GREEN));
    let h = handle(&f.e, f.g);
    let telemetry = f.e.telemetry_json();
    whole(&mut f.e, f.g, BLUE);
    let b = allocation(&f.e, f.g);
    other_streams(&old, &b);
    assert_eq!(b.as_ref(), allocation(&blue.e, blue.g).as_ref());
    assert_eq!(
        f.e.export_scene_glb(false).unwrap(),
        blue.e.export_scene_glb(false).unwrap()
    );
    assert!(b.has_constant_vertex_alpha());
    let blue_packet = f.e.geometry_attributes_snapshot(f.g, PAYLOAD).unwrap();
    assert_eq!(blue_packet, packet(BLUE));
    assert_eq!(f.e.telemetry_json(), telemetry);
    assert_eq!(image(&mut f, BLUE), expected_blue);
    let telemetry = f.e.telemetry_json();
    whole(&mut f.e, f.g, MASK);
    let m = allocation(&f.e, f.g);
    assert_eq!(m.as_ref(), allocation(&masked.e, masked.g).as_ref());
    assert!(!m.has_constant_vertex_alpha());
    assert_eq!(f.e.telemetry_json(), telemetry);
    assert_eq!(handle(&f.e, f.g), h);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    let mask_packet = f.e.geometry_attributes_snapshot(f.g, PAYLOAD).unwrap();
    assert_eq!(mask_packet, packet(MASK));
    assert_eq!(
        f.e.export_scene_glb(false).unwrap(),
        masked.e.export_scene_glb(false).unwrap()
    );
    attachments(&f);
    assert_eq!(image(&mut f, MASK), expected_mask);
    println!(
        "R93_COLOR_RANGE_NATIVE CONTROL_PACKET {:?}",
        [old_packet, blue_packet, mask_packet]
    );
    println!(
        "R93_COLOR_RANGE_NATIVE CONTROL whole_update=true exact_rgba=true exact_glb=true hidden_uv0=true alpha_cache=true shared_users=true independent_clone=true no_edit_render=true"
    );
}
