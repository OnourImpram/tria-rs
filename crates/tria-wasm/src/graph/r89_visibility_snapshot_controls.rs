//! Existing authored-tree controls, independent of the new visibility packet.
use super::*;
use tria::scene::SceneRevision;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const CAP: u32 = 16_384;
const IDENTITY: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];
pub(super) const BASE: [[u32; 5]; 11] = [
    [0, 0, 0, 1, 1],
    [2, 1, 0, 1, 1],
    [9, 1, 2, 1, 1],
    [4, 1, 0, 0, 0],
    [6, 1, 4, 1, 0],
    [7, 1, 0, 1, 1],
    [1, 0, 0, 0, 0],
    [3, 1, 1, 1, 0],
    [5, 1, 3, 1, 0],
    [10, 1, 3, 0, 0],
    [8, 0, 0, 1, 1],
];
pub(super) const HIDDEN: [[u32; 5]; 11] = [
    [0, 0, 0, 0, 0],
    [2, 1, 0, 1, 0],
    [9, 1, 2, 1, 0],
    [4, 1, 0, 0, 0],
    [6, 1, 4, 1, 0],
    [7, 1, 0, 1, 0],
    [1, 0, 0, 0, 0],
    [3, 1, 1, 1, 0],
    [5, 1, 3, 1, 0],
    [10, 1, 3, 0, 0],
    [8, 0, 0, 1, 1],
];
pub(super) const MOVED: [[u32; 5]; 11] = [
    [0, 0, 0, 1, 1],
    [2, 1, 0, 1, 1],
    [9, 1, 2, 1, 1],
    [4, 1, 0, 0, 0],
    [6, 1, 4, 1, 0],
    [7, 1, 0, 1, 1],
    [3, 1, 0, 1, 1],
    [5, 1, 3, 1, 1],
    [10, 1, 3, 0, 0],
    [1, 0, 0, 0, 0],
    [8, 0, 0, 1, 1],
];
pub(super) const PROMOTED: [[u32; 5]; 11] = [
    [0, 0, 0, 1, 1],
    [2, 1, 0, 1, 1],
    [9, 1, 2, 1, 1],
    [4, 1, 0, 0, 0],
    [6, 1, 4, 1, 0],
    [7, 1, 0, 1, 1],
    [1, 0, 0, 0, 0],
    [8, 0, 0, 1, 1],
    [3, 0, 0, 1, 1],
    [5, 1, 3, 1, 1],
    [10, 1, 3, 0, 0],
];

pub(super) fn group(e: &mut TriaEngine, name: &str, parent: Option<u32>, visible: bool) -> u32 {
    e.add_node(name, parent, None, None, &IDENTITY, visible)
        .unwrap()
}

pub(super) fn fixture() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(
        &[0., 0., 8.],
        &[0.; 3],
        &[0., 1., 0.],
        std::f32::consts::FRAC_PI_2,
        0.25,
        32.,
    )
    .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let g = e
        .create_geometry(
            vec![
                -1.25, -1.25, 0., 1.25, -1.25, 0., 1.25, 1.25, 0., -1.25, 1.25, 0.,
            ],
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let red = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let blue = e
        .set_material(None, "unlit,baseColor", &[1., 0., 0., 1., 1.])
        .unwrap();
    let green = e
        .set_material(None, "unlit,baseColor", &[1., 0., 1., 0., 1.])
        .unwrap();
    let mesh = |e: &mut TriaEngine, name, parent, material, x| {
        let mut t = IDENTITY;
        t[0] = x;
        e.add_node(name, parent, Some(g), Some(material), &t, true)
            .unwrap()
    };
    // Creation order deliberately differs from tree preorder. A real root is ID zero.
    assert_eq!(group(&mut e, "duplicate", None, true), 0);
    assert_eq!(group(&mut e, "duplicate", None, false), 1);
    assert_eq!(mesh(&mut e, "red", Some(0), red, 0.), 2);
    assert_eq!(group(&mut e, "branch", Some(1), true), 3);
    assert_eq!(group(&mut e, "local hidden", Some(0), false), 4);
    assert_eq!(mesh(&mut e, "blue ancestor hidden", Some(3), blue, 0.), 5);
    assert_eq!(group(&mut e, "descendant", Some(4), true), 6);
    assert_eq!(
        mesh(&mut e, "masked authored visible", Some(0), green, 0.),
        7
    );
    assert_eq!(
        mesh(&mut e, "offscreen authored visible", None, blue, 32.),
        8
    );
    assert_eq!(group(&mut e, "annotation", Some(2), true), 9);
    assert_eq!(group(&mut e, "both hidden", Some(3), false), 10);
    e.set_node_draw_layer_mask(7, 0).unwrap();
    e.set_active_draw_layer_mask(1);
    e
}

pub(super) fn words(rows: &[[u32; 5]]) -> Vec<u32> {
    rows.iter().flatten().copied().collect()
}

// Independently compose parent visibility using the existing individual public
// getters and ordered ids. Literal rows separately check the old control itself.
pub(super) fn old_reference(e: &TriaEngine, under: Option<u32>, rows: &[[u32; 5]]) -> Vec<u32> {
    let mut reference = Vec::new();
    let ids = e.find_nodes(None, under).unwrap();
    assert_eq!(ids, rows.iter().map(|row| row[0]).collect::<Vec<_>>());
    for id in ids {
        let parent = e.node_parent(id).unwrap();
        let own = e.node_visible(id).unwrap();
        let mut inherited = own;
        let mut cursor = parent;
        while let Some(above) = cursor {
            inherited &= e.node_visible(above).unwrap();
            cursor = e.node_parent(above).unwrap();
        }
        reference.extend([
            id,
            u32::from(parent.is_some()),
            parent.unwrap_or(0),
            u32::from(own),
            u32::from(inherited),
        ]);
    }
    assert_eq!(reference, words(rows));
    reference
}

pub(super) fn literal() -> Vec<u8> {
    // fovY=90°, camera distance=8, viewport height72: 4.5px/unit.
    // Half-width1.25 projects to 5.625px; centers strictly inside span 12x12.
    let mut bytes = [0u8, 0, 0, 255].repeat((W * H) as usize);
    for y in 30..42 {
        for x in 42..54 {
            let at = ((y * W + x) * 4) as usize;
            bytes[at..at + 4].copy_from_slice(&[255, 0, 0, 255]);
        }
    }
    bytes
}

pub(super) fn frame(e: &mut TriaEngine) {
    assert_eq!(e.pick_pixel(W / 2, H / 2).unwrap()[0], 2.);
    assert_eq!(e.render_cpu().unwrap(), literal());
}

#[derive(Debug, PartialEq)]
pub(super) struct State {
    revision: SceneRevision,
    ids: Vec<u32>,
    rows: Vec<u32>,
    json: String,
    glb: Vec<u8>,
    png: Vec<u8>,
    telemetry: String,
    camera: Vec<f32>,
    up: Vec<f32>,
    layer: u32,
}

pub(super) fn state(e: &TriaEngine) -> State {
    let ids = e.find_nodes(None, None).unwrap();
    let mut rows = Vec::new();
    for &id in &ids {
        let p = e.node_parent(id).unwrap();
        rows.extend([
            id,
            u32::from(p.is_some()),
            p.unwrap_or(0),
            u32::from(e.node_visible(id).unwrap()),
        ]);
    }
    State {
        revision: e.stage.scene.revision(),
        ids,
        rows,
        json: e.export_scene_json().unwrap(),
        glb: e.export_scene_glb(false).unwrap(),
        png: e.export_png().unwrap(),
        telemetry: e.telemetry_json(),
        camera: e.camera_values(),
        up: e.camera_up(),
        layer: e.active_draw_layer_mask(),
    }
}

pub(super) fn old_row(e: &TriaEngine, case: &str, under: Option<u32>, rows: &[[u32; 5]]) {
    println!(
        "R89_VISIBILITY_NATIVE_CONTROL {case} words={:?}",
        old_reference(e, under, rows)
    );
}

#[test]
fn r89_visibility_native_existing_controls() {
    let mut e = fixture();
    assert_eq!(e.node_children(None).unwrap(), [0, 1, 8]);
    assert_eq!(e.node_children(Some(0)).unwrap(), [2, 4, 7]);
    assert_eq!(e.node_children(Some(2)).unwrap(), [9]);
    assert_eq!(e.node_children(Some(3)).unwrap(), [5, 10]);
    assert_eq!(
        e.find_nodes(Some("duplicate".to_string()), None).unwrap(),
        [0, 1]
    );
    assert_eq!(e.node_draw_layer_masks(7).unwrap(), [0]);
    assert!(e.node_visible(7).unwrap() && e.node_visible(8).unwrap());
    frame(&mut e);
    let prior = state(&e);
    old_row(&e, "base", None, &BASE);
    old_row(&e, "root0", Some(0), &BASE[..6]);
    old_row(&e, "child2", Some(2), &BASE[1..3]);
    old_row(&e, "branch3", Some(3), &BASE[7..10]);
    old_row(&e, "leaf5", Some(5), &BASE[8..9]);
    old_row(&e, "offscreen8", Some(8), &BASE[10..]);
    assert_eq!(state(&e), prior);
    e.set_node_visible(0, false).unwrap();
    old_row(&e, "hidden", None, &HIDDEN);
    e.set_node_visible(0, true).unwrap();
    e.set_node_parent(3, Some(0), false).unwrap();
    old_row(&e, "moved", None, &MOVED);
    e.set_node_parent(3, None, false).unwrap();
    old_row(&e, "promoted", None, &PROMOTED);
    e.set_node_parent(3, Some(1), false).unwrap();
    old_row(&e, "restored", None, &BASE);
    assert_eq!(e.remove_node(10).unwrap(), 1);
    assert!(e.node_visible(10).is_err());
    assert_eq!(group(&mut e, "fresh", Some(3), false), 11);
    let mut retired = BASE;
    retired[9][0] = 11;
    old_row(&e, "retired", None, &retired);
    frame(&mut e);
    println!(
        "R89_VISIBILITY_NATIVE old_getters=true ordered=true duplicate_names=true local_effective=true hidden_descendants=true masked_offscreen=true reparent_promote=true stale_retired=true next_id=true complete_rgba=true no_render=true"
    );
}
