//! Existing native Stage attachment and visibility oracle, independent of the new bridge.
use super::r75_geometry_at_controls::{
    BLACK, GREEN, H, RED, STILL, W, bind, material, node, pixel,
};
use super::*;
use tria::assets::{Limits, load_gltf_with_sampler_filters};

pub(super) const ALL: u32 = u32::MAX;
pub(super) const HIGH: u32 = 0x8000_0000;
pub(super) const SELECTED: [u32; 4] = [1, HIGH, 2, 2];
pub(super) const ACTIVE: [u32; 6] = [ALL, 1, HIGH, 2, 0, 0x8000_0003];
const CENTERS: [(usize, usize); 4] = [(24, 54), (72, 54), (24, 18), (72, 18)];

pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}

pub(super) fn tri(e: &mut TriaEngine, x: f32) -> u32 {
    e.create_geometry(
        vec![x - 0.25, -0.25, 0., x + 0.25, -0.25, 0., x, 0.25, 0.],
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap()
}

pub(super) struct Fixture {
    pub e: TriaEngine,
    pub group: u32,
    pub panel: u32,
    pub peer: u32,
    pub g: [u32; 2],
    pub m: [u32; 2],
}

pub(super) fn fixture() -> Fixture {
    let mut e = engine();
    let g = [tri(&mut e, -1.), tri(&mut e, 1.)];
    let m = [
        material(&mut e, [1., 0., 0.]),
        material(&mut e, [0., 1., 0.]),
    ];
    let group = node(&mut e, "group", None, None, None, 0., true);
    let panel = node(
        &mut e,
        "panel",
        Some(g[0]),
        Some(m[0]),
        Some(group),
        -0.75,
        true,
    );
    let peer = node(
        &mut e,
        "peer",
        Some(g[0]),
        Some(m[0]),
        Some(group),
        0.75,
        true,
    );
    bind(&mut e, panel, g[1], m[1]);
    bind(&mut e, peer, g[1], m[1]);
    e.set_node_shadows(panel, Some(false), Some(true)).unwrap();
    Fixture {
        e,
        group,
        panel,
        peer,
        g,
        m,
    }
}

pub(super) fn bindings(e: &TriaEngine, id: u32) -> Vec<NodeBinding> {
    e.stage.node_bindings(*e.nodes.get(id).unwrap()).to_vec()
}

pub(super) fn masks(f: &Fixture) -> [u32; 4] {
    let p = f.e.node_draw_layer_masks(f.panel).unwrap();
    let q = f.e.node_draw_layer_masks(f.peer).unwrap();
    assert_eq!((p.len(), q.len()), (2, 2));
    [p[0], p[1], q[0], q[1]]
}

pub(super) fn direct_masks(f: &mut Fixture) {
    let mut p = bindings(&f.e, f.panel);
    p[0].layer_mask = 1;
    p[1].layer_mask = HIGH;
    f.e.stage
        .restore_node_bindings(*f.e.nodes.get(f.panel).unwrap(), p)
        .unwrap();
    f.e.set_node_draw_layer_mask(f.peer, 2).unwrap();
    assert_eq!(masks(f), SELECTED);
}

pub(super) struct Reference {
    e: TriaEngine,
    ids: [u32; 4],
}

pub(super) fn reference() -> Reference {
    let mut e = engine();
    let g = [tri(&mut e, -1.), tri(&mut e, 1.)];
    let m = [
        material(&mut e, [1., 0., 0.]),
        material(&mut e, [0., 1., 0.]),
    ];
    let root = e.add_node("root", None, None, None, &STILL, true).unwrap();
    let ids = std::array::from_fn(|i| {
        node(
            &mut e,
            "split",
            Some(g[i % 2]),
            Some(m[i % 2]),
            Some(root),
            if i < 2 { -0.75 } else { 0.75 },
            true,
        )
    });
    Reference { e, ids }
}

// Every triangle corner projects onto an integer pixel boundary. No pixel center is
// on a sloped or horizontal edge. This independent integer oracle covers the complete buffer.
pub(super) fn literal(bits: u8) -> Vec<u8> {
    let mut rgba = BLACK.repeat((W * H) as usize);
    for (i, &(cx, cy)) in CENTERS.iter().enumerate() {
        if bits & (1 << i) == 0 {
            continue;
        }
        let c = if i % 2 == 0 { RED } else { GREEN };
        let mut count = 0;
        for y in cy - 6..cy + 6 {
            for x in cx - 6..cx + 6 {
                let dx = (2 * x + 1) as i32 - (2 * cx) as i32;
                let dy = (2 * y + 1) as i32 - (2 * cy) as i32;
                if 2 * dx.abs() < dy + 12 {
                    let at = (y * W as usize + x) * 4;
                    rgba[at..at + 4].copy_from_slice(&c);
                    count += 1;
                }
            }
        }
        assert_eq!(count, 72);
    }
    rgba
}

pub(super) fn membership(masks: [u32; 4], active: u32, hidden: bool) -> u8 {
    masks.iter().enumerate().fold(0, |bits, (i, m)| {
        if !hidden && (*m & active != 0) {
            bits | (1 << i)
        } else {
            bits
        }
    })
}

fn glb_parts(e: &TriaEngine, name: &str) -> Vec<bool> {
    let raw = e.export_scene_glb(false).unwrap();
    assert_eq!(&raw[..4], b"glTF");
    let imported =
        load_gltf_with_sampler_filters(&raw, Limits::default(), |_| panic!("embedded only"))
            .unwrap();
    let asset = imported.asset();
    let Some(n) = asset.nodes.iter().find(|n| n.name == name) else {
        return Vec::new();
    };
    let Some(mesh) = n.mesh else {
        return Vec::new();
    };
    asset.meshes[mesh]
        .primitives
        .iter()
        .map(|p| {
            let vertices = p.mesh.vertices();
            assert_eq!(vertices.len(), 3);
            let left = vertices.iter().all(|v| v.position.x < 0.);
            let right = vertices.iter().all(|v| v.position.x > 0.);
            assert_ne!(left, right);
            let m = &asset.materials[p.material.unwrap()];
            assert!(m.unlit);
            assert_eq!(
                m.base_color,
                if left {
                    [1., 0., 0., 1.]
                } else {
                    [0., 1., 0., 1.]
                }
            );
            left
        })
        .collect()
}

pub(super) fn observe(
    f: &mut Fixture,
    ref_f: &mut Reference,
    expected: [u32; 4],
    active: u32,
    hidden: bool,
) -> u8 {
    assert_eq!(masks(f), expected);
    f.e.set_active_draw_layer_mask(active);
    f.e.set_node_visible(f.group, !hidden).unwrap();
    assert!(f.e.node_visible(f.panel).unwrap() && f.e.node_visible(f.peer).unwrap());
    let bits = membership(expected, active, hidden);
    for (i, &id) in ref_f.ids.iter().enumerate() {
        ref_f.e.set_node_visible(id, bits & (1 << i) != 0).unwrap();
    }
    let ref_rgba = ref_f.e.render_cpu().unwrap();
    let rgba = f.e.render_cpu().unwrap();
    assert_eq!(rgba.len(), 27648);
    assert_eq!(rgba, ref_rgba);
    assert_eq!(rgba, literal(bits));
    for (i, &(x, y)) in CENTERS.iter().enumerate() {
        let on = bits & (1 << i) != 0;
        let want = if on {
            if i % 2 == 0 { RED } else { GREEN }
        } else {
            BLACK
        };
        assert_eq!(pixel(&rgba, x, y), want);
        let hit = f.e.pick_pixel(x as u32, y as u32).unwrap();
        let owner = if i < 2 { f.panel } else { f.peer };
        assert_eq!(hit.first().copied(), on.then_some(f64::from(owner)));
        let ref_hit = ref_f.e.pick_pixel(x as u32, y as u32).unwrap();
        assert_eq!(
            ref_hit.first().copied(),
            on.then_some(f64::from(ref_f.ids[i]))
        );
    }
    // Export is independent of orthographic camera serialization (camera=false).
    for (offset, name) in [(0, "panel"), (2, "peer")] {
        let want: Vec<_> = (0..2)
            .filter(|&i| bits & (1 << (offset + i)) != 0)
            .map(|i| i == 0)
            .collect();
        assert_eq!(glb_parts(&f.e, name), want);
    }
    assert_eq!(
        f.e.world_bounds(Some(f.panel)).unwrap(),
        [-1.25, -1., 0., 1.25, -0.5, 0.]
    );
    assert_eq!(
        f.e.world_bounds(Some(f.peer)).unwrap(),
        [-1.25, 0.5, 0., 1.25, 1., 0.]
    );
    bits
}

pub(super) fn matrix(f: &mut Fixture, r: &mut Reference) -> [u8; 6] {
    std::array::from_fn(|i| observe(f, r, SELECTED, ACTIVE[i], false))
}

pub(super) fn perspective(e: &mut TriaEngine) {
    e.set_camera_with_up(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
}

#[test]
fn r83_part_layer_native_existing_controls() {
    let mut f = fixture();
    let mut r = reference();
    assert_eq!(masks(&f), [ALL; 4]);
    let original = bindings(&f.e, f.panel);
    assert_eq!(observe(&mut f, &mut r, [ALL; 4], ALL, false), 15);
    direct_masks(&mut f);
    assert_eq!(matrix(&mut f, &mut r), [15, 1, 2, 12, 0, 15]);
    f.e.set_node_draw_layer_mask(f.panel, HIGH).unwrap();
    assert_eq!(observe(&mut f, &mut r, [HIGH, HIGH, 2, 2], 1, false), 0);
    assert_eq!(observe(&mut f, &mut r, [HIGH, HIGH, 2, 2], HIGH, false), 3);
    direct_masks(&mut f);
    assert_eq!(observe(&mut f, &mut r, SELECTED, ALL, true), 0);
    assert_eq!(observe(&mut f, &mut r, SELECTED, ALL, false), 15);
    assert_eq!(f.e.node_geometries(f.panel).unwrap(), f.g);
    assert_eq!(f.e.node_materials(f.panel).unwrap(), f.m);
    let mut wanted = original;
    wanted[0].layer_mask = 1;
    wanted[1].layer_mask = HIGH;
    assert_eq!(bindings(&f.e, f.panel), wanted);
    perspective(&mut f.e);
    let json = f.e.export_scene_json().unwrap();
    f.e.set_node_draw_layer_mask(f.panel, ALL).unwrap();
    f.e.set_active_draw_layer_mask(0);
    assert_eq!(f.e.export_scene_json().unwrap(), json);
    println!(
        "R83_PART_LAYER_NATIVE controls=11 membership=15,1,2,12,0,15 full_rgba=true analytic=true picks=true glb_parts=true whole_all_parts=true hidden_parent=true shared_resources=true json_omitted=true"
    );
}
