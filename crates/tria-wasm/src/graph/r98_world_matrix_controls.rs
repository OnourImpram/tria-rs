//! Native R98 healthy local-matrix route and independent complete frame oracle.
use super::r75_geometry_at_controls::{BLACK, GREEN, H, RED, STILL, W, material};
use super::r83_part_layer_controls::{engine, tri};
use super::{Mat4, TriaEngine};
use tria::scene::SceneRevision;

pub(super) struct Fixture {
    pub e: TriaEngine,
    pub parent: u32,
    pub target: u32,
    pub hidden: u32,
    pub peer: u32,
    pub sibling: u32,
    pub g: [u32; 2],
    pub m: [u32; 2],
}

pub(super) fn placed(
    e: &mut TriaEngine,
    name: &str,
    parent: Option<u32>,
    geometry: Option<u32>,
    material: Option<u32>,
    p: [f32; 3],
    visible: bool,
) -> u32 {
    let mut trs = STILL;
    trs[..3].copy_from_slice(&p);
    e.add_node(name, parent, geometry, material, &trs, visible)
        .unwrap()
}

pub(super) fn world(x: f32, y: f32, z: f32) -> [f32; 16] {
    let mut m = Mat4::IDENTITY.elements;
    m[12..15].copy_from_slice(&[x, y, z]);
    m
}

pub(super) fn fixture() -> Fixture {
    let mut e = engine();
    let g = [tri(&mut e, 0.), tri(&mut e, 0.)];
    let m = [
        material(&mut e, [1., 0., 0.]),
        material(&mut e, [0., 1., 0.]),
    ];
    let parent = placed(&mut e, "parent", None, None, None, [1., -0.75, 0.], true);
    let target = placed(
        &mut e,
        "target",
        Some(parent),
        Some(g[0]),
        Some(m[0]),
        [-2., 0., 0.],
        true,
    );
    let hidden = placed(
        &mut e,
        "hidden",
        Some(target),
        None,
        None,
        [0., 2., 0.],
        false,
    );
    let sibling = placed(
        &mut e,
        "sibling",
        Some(parent),
        None,
        None,
        [0., 3., 0.],
        false,
    );
    let peer = placed(
        &mut e,
        "peer",
        None,
        Some(g[1]),
        Some(m[1]),
        [1., 0.75, 0.],
        true,
    );
    e.set_node_draw_layer_mask(target, 1).unwrap();
    e.set_node_draw_layer_mask(peer, 2).unwrap();
    e.set_active_draw_layer_mask(u32::MAX);
    e.set_node_shadows(target, Some(false), Some(true)).unwrap();
    Fixture {
        e,
        parent,
        target,
        hidden,
        peer,
        sibling,
        g,
        m,
    }
}

pub(super) fn literal(moved: bool) -> Vec<u8> {
    let mut rgba = BLACK.repeat((W * H) as usize);
    let positions: [(i32, i32, [u8; 4]); 2] =
        [(if moved { 72 } else { 24 }, 54, RED), (72, 18, GREEN)];
    for (cx, cy, color) in positions {
        let mut count = 0;
        for y in cy - 6..cy + 6 {
            for x in cx - 6..cx + 6 {
                let dx = 2 * x + 1 - 2 * cx;
                let dy = 2 * y + 1 - 2 * cy;
                if 2 * dx.abs() < dy + 12 {
                    let at = (y as usize * W as usize + x as usize) * 4;
                    rgba[at..at + 4].copy_from_slice(&color);
                    count += 1;
                }
            }
        }
        assert_eq!(count, 72);
    }
    rgba
}

#[derive(Debug, PartialEq)]
pub(super) struct Snapshot {
    pub revision: SceneRevision,
    pub records: Vec<NodeRecord>,
    pub roots: Vec<u32>,
    pub counts: [usize; 4],
    pub glb: Vec<u8>,
    pub telemetry: String,
}

#[derive(Debug, PartialEq)]
pub(super) struct NodeRecord {
    pub id: u32,
    pub name: String,
    pub parent: Option<u32>,
    pub children: Vec<u32>,
    pub local: Vec<u32>,
    pub world: Vec<u32>,
    pub visible: bool,
    pub parts: Vec<u32>,
    pub selected: bool,
    pub shadows: [bool; 2],
}

pub(super) fn snapshot(e: &TriaEngine) -> Snapshot {
    Snapshot {
        revision: e.stage.scene.revision(),
        records: e
            .find_nodes(None, None)
            .unwrap()
            .into_iter()
            .map(|id| {
                let key = *e.nodes.get(id).unwrap();
                NodeRecord {
                    id,
                    name: e.node_name(id).unwrap(),
                    parent: e.node_parent(id).unwrap(),
                    children: e.node_children(Some(id)).unwrap(),
                    local: e
                        .node_values(id)
                        .unwrap()
                        .into_iter()
                        .map(f32::to_bits)
                        .collect(),
                    world: e
                        .node_world(id)
                        .unwrap()
                        .into_iter()
                        .map(f32::to_bits)
                        .collect(),
                    visible: e.node_visible(id).unwrap(),
                    parts: e.node_part_bindings_snapshot(id, 2, 4).unwrap(),
                    selected: e.stage.is_node_selected(key),
                    shadows: [
                        e.node_casts_shadow(id).unwrap(),
                        e.node_receives_shadow(id).unwrap(),
                    ],
                }
            })
            .collect(),
        roots: e.node_children(None).unwrap(),
        counts: [
            e.nodes.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len(),
        ],
        glb: e.export_scene_glb(false).unwrap(),
        telemetry: e.telemetry_json(),
    }
}

#[test]
fn r98_world_matrix_native_existing_local_control() {
    let mut f = fixture();
    let n = f.target;
    assert_eq!(f.e.node_world(n).unwrap(), world(-1., -0.75, 0.));
    assert_eq!(f.e.render_cpu().unwrap(), literal(false));
    assert_eq!(
        f.e.pick_pixel(24, 54).unwrap().first().copied(),
        Some(f64::from(n))
    );
    let before = snapshot(&f.e);
    let target = world(1., -0.75, 0.);
    assert_eq!(f.e.update_instances_batch(&[n], &target).unwrap(), 1);
    assert_eq!(f.e.node_world(n).unwrap(), world(2., -1.5, 0.));
    f.e.set_node_position(n, -2., 0., 0.).unwrap();
    let reset = snapshot(&f.e);
    assert_eq!(reset.glb, before.glb);
    assert_eq!(reset.records, before.records);
    assert_eq!(reset.telemetry, before.telemetry);
    f.e.set_node_position(n, 0., 0., 0.).unwrap();
    assert_eq!(f.e.node_world(n).unwrap(), target);
    assert_eq!(f.e.node_world(f.hidden).unwrap(), world(1., 1.25, 0.));
    assert_eq!(f.e.render_cpu().unwrap(), literal(true));
    assert_eq!(
        f.e.pick_pixel(72, 54).unwrap().first().copied(),
        Some(f64::from(n))
    );
    assert!(f.e.pick_pixel(24, 54).unwrap().is_empty());
    println!(
        "R98_WORLD_NATIVE CONTROL initial=-1 local_as_world=2 desired=1 hidden_world=1,1.25 full_frame=true retained_handles=true"
    );
    println!(
        "R98_WORLD_NATIVE CONTROL_GLB {}",
        super::r97_part_batch_controls::hex(&before.glb)
    );
    println!(
        "R98_WORLD_NATIVE CONTROL_MANUAL_GLB {}",
        super::r97_part_batch_controls::hex(&f.e.export_scene_glb(false).unwrap())
    );
    println!(
        "R98_WORLD_NATIVE CONTROL_RGBA {}",
        super::r97_part_batch_controls::hex(&literal(true))
    );
}
