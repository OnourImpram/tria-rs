//! Old reference is an independent whole-stream update, not the proposed range bridge.
use super::*;
use std::sync::Arc;

pub(super) const P: [f32; 18] = [
    -0.5, -0.625, 0., -0.25, -0.625, 0., -0.375, -0.375, 0., 0.25, -0.625, 0., 0.5, -0.625, 0.,
    0.375, -0.375, 0.,
];
pub(super) const PATCH: [f32; 9] = [0.25, 0.125, 0., 0.5, 0.125, 0., 0.375, 0.375, 0.];
pub(super) const I: [u32; 6] = [0, 1, 2, 3, 4, 5];
pub(super) const CAP: u32 = 64 * 1024 * 1024;
pub(super) const PAYLOAD: u32 = 6 * (8 + 4 + 2 + 2 + 4) * 4 + 6 * 4;
const W: usize = 96;
const H: usize = 72;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];

pub(super) fn changed() -> Vec<f32> {
    [P[..9].to_vec(), PATCH.to_vec()].concat()
}

pub(super) fn handle(e: &TriaEngine, id: u32) -> Handle<MeshData> {
    e.geometries.get(id).unwrap().handle
}

pub(super) fn allocation(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    Arc::clone(e.stage.meshes.get(handle(e, id)).unwrap())
}

pub(super) fn replace(e: &mut TriaEngine, id: u32, m: MeshData) {
    let h = handle(e, id);
    assert!(e.stage.meshes.replace(h, m).is_some());
}

pub(super) fn authored(e: &mut TriaEngine, positions: &[f32], smooth: bool) -> u32 {
    let id = e
        .create_geometry(
            positions.to_vec(),
            Some(I.to_vec()),
            (!smooth).then(|| [0., 0., 1.].repeat(6)),
            Some([0.75, 0.5].repeat(6)),
            Some([0.25, 0.5].repeat(6)),
            Some([1., 1., 1., 1.].repeat(6)),
            Some([1., 0., 0., 1.].repeat(6)),
            None,
        )
        .unwrap();
    let mut m = allocation(e, id).as_ref().clone();
    m.set_source_uv0(Some(vec![[0.125, 0.25]; 6])).unwrap();
    replace(e, id, m);
    id
}

pub(super) fn whole_update(e: &mut TriaEngine, id: u32, positions: Vec<f32>) {
    e.update_geometry(
        id,
        Some(positions),
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
}

pub(super) fn same_streams(a: &MeshData, b: &MeshData) {
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.uv1(), b.uv1());
    assert_eq!(a.source_uv0(), b.source_uv0());
    assert_eq!(a.colors(), b.colors());
    assert_eq!(a.tangents(), b.tangents());
    for (x, y) in a.vertices().iter().zip(b.vertices()) {
        assert_eq!(x.uv, y.uv);
    }
}

fn create_node(e: &mut TriaEngine, name: &str, id: u32, rgb: [f64; 3], x: f32) -> u32 {
    let m = e
        .set_material(None, "unlit,baseColor", &[1., rgb[0], rgb[1], rgb[2], 1.])
        .unwrap();
    e.add_node(
        name,
        None,
        Some(id),
        Some(m),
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

pub(super) fn fixture(changed_directly: bool) -> Fixture {
    let mut e = TriaEngine::new(W as u32, H as u32).unwrap();
    e.set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let positions = if changed_directly {
        changed()
    } else {
        P.to_vec()
    };
    let g = authored(&mut e, &positions, false);
    let copy = if changed_directly {
        authored(&mut e, &P, false)
    } else {
        e.clone_geometry(g).unwrap()
    };
    let a = create_node(&mut e, "left", g, [1., 0., 0.], -1.);
    let b = create_node(&mut e, "right", g, [0., 1., 0.], 1.);
    let c = create_node(&mut e, "clone", copy, [0., 0., 1.], 0.);
    Fixture {
        e,
        g,
        copy,
        a,
        b,
        c,
    }
}

pub(super) fn image(f: &mut Fixture, changed: bool) -> Vec<u8> {
    let bytes = f.e.render_cpu().unwrap();
    assert_eq!(bytes.len(), W * H * 4);
    let samples = [
        (15, 48, RED, Some(f.a)),
        (
            33,
            48,
            if changed { BLACK } else { RED },
            if changed { None } else { Some(f.a) },
        ),
        (
            33,
            30,
            if changed { RED } else { BLACK },
            if changed { Some(f.a) } else { None },
        ),
        (63, 48, GREEN, Some(f.b)),
        (
            81,
            48,
            if changed { BLACK } else { GREEN },
            if changed { None } else { Some(f.b) },
        ),
        (
            81,
            30,
            if changed { GREEN } else { BLACK },
            if changed { Some(f.b) } else { None },
        ),
        (39, 48, BLUE, Some(f.c)),
        (57, 48, BLUE, Some(f.c)),
        (57, 30, BLACK, None),
    ];
    for (x, y, rgba, node) in samples {
        let start = (y * W + x) * 4;
        assert_eq!(&bytes[start..start + 4], &rgba, "{x},{y}");
        let hit = f.e.pick_pixel(x as u32, y as u32).unwrap();
        assert_eq!(hit.first().copied(), node.map(f64::from), "{x},{y}");
    }
    let top = if changed { 0.375 } else { -0.375 };
    assert_eq!(
        f.e.world_bounds(Some(f.a)).unwrap(),
        vec![-1.5, -0.625, 0., -0.5, top, 0.]
    );
    assert_eq!(
        f.e.world_bounds(Some(f.b)).unwrap(),
        vec![0.5, -0.625, 0., 1.5, top, 0.]
    );
    assert_eq!(
        f.e.world_bounds(Some(f.c)).unwrap(),
        vec![-0.5, -0.625, 0., 0.5, -0.375, 0.]
    );
    bytes
}

#[test]
fn r76_position_range_native_existing_whole_update_reference() {
    let mut f = fixture(false);
    let mut r = fixture(true);
    let before = image(&mut f, false);
    let reference = image(&mut r, true);
    assert_ne!(before, reference);
    let old = allocation(&f.e, f.g);
    let g = f.g;
    let copy = f.copy;
    let original_handle = handle(&f.e, g);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, copy)));
    assert_eq!(static_mesh_payload(&old), Some(PAYLOAD as usize));
    let frame = f.e.telemetry_json();
    whole_update(&mut f.e, g, changed());
    assert_eq!(f.e.telemetry_json(), frame);
    assert_eq!(handle(&f.e, g), original_handle);
    let new = allocation(&f.e, g);
    assert_eq!(new.as_ref(), allocation(&r.e, r.g).as_ref());
    same_streams(&old, &new);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, copy)));
    assert_eq!(image(&mut f, true), reference);
    assert_eq!(f.e.node_geometries(f.a).unwrap(), vec![g]);
    assert_eq!(f.e.node_geometries(f.b).unwrap(), vec![g]);
    assert_eq!(f.e.node_geometries(f.c).unwrap(), vec![copy]);
    println!(
        "R76_POSITION_RANGE_NATIVE old_whole=true independent_full_rgba=true analytic_picks_bounds=true same_id=true hidden_uv0=true shared_users=true independent_clone=true no_render=true"
    );
}
