//! R99 independent literal THS1 oracle and old real manual authored getters.
use super::TriaEngine;
use super::r75_geometry_at_controls::{STILL, material};
use super::r83_part_layer_controls::{engine, tri};
use super::r98_world_matrix_controls::{literal, snapshot, world};

pub(super) const CAP: u32 = 16_384;
pub(super) const BYTES: u32 = 16 * 1024 * 1024;
pub(super) const NAME: &str = "\u{feff}雪\0😀";
pub(super) const IDS: [u32; 6] = [0, 2, 3, 4, 5, 6];

#[derive(Clone, Debug, PartialEq)]
pub(super) struct Row {
    pub id: u32,
    pub parent: Option<u32>,
    pub visible: bool,
    pub effective: bool,
    pub name: String,
    pub local: [u32; 10],
    pub world: [u32; 16],
}

pub(super) fn local(p: [f32; 3], scale: [f32; 3]) -> [f32; 10] {
    let mut t = STILL;
    t[..3].copy_from_slice(&p);
    t[7..].copy_from_slice(&scale);
    t
}

pub(super) fn row(
    id: u32,
    parent: Option<u32>,
    visibility: [bool; 2],
    name: &str,
    t: [f32; 10],
    w: [f32; 16],
) -> Row {
    Row {
        id,
        parent,
        visible: visibility[0],
        effective: visibility[1],
        name: name.into(),
        local: t.map(f32::to_bits),
        world: w.map(f32::to_bits),
    }
}

pub(super) fn expected() -> [Row; 6] {
    let mut singular = world(1., 2.25, 0.);
    singular[0] = 0.;
    [
        row(
            0,
            None,
            [true, true],
            "dup",
            local([1., -0.75, -0.], [1.; 3]),
            world(1., -0.75, -0.),
        ),
        row(
            2,
            Some(0),
            [true, true],
            NAME,
            local([-2., 0., 0.], [1.; 3]),
            world(-1., -0.75, 0.),
        ),
        row(
            3,
            Some(2),
            [false, false],
            "",
            local([0., 2., 0.], [1.; 3]),
            world(-1., 1.25, 0.),
        ),
        row(
            4,
            Some(3),
            [true, false],
            "",
            local([0., 0., 1.], [1.; 3]),
            world(-1., 1.25, 1.),
        ),
        row(
            5,
            Some(0),
            [false, false],
            "dup",
            local([0., 3., 0.], [0., 1., 1.]),
            singular,
        ),
        row(
            6,
            None,
            [true, true],
            "dup",
            local([1., 0.75, 0.], [1.; 3]),
            world(1., 0.75, 0.),
        ),
    ]
}

pub(super) fn group(
    e: &mut TriaEngine,
    name: &str,
    parent: Option<u32>,
    t: [f32; 10],
    visible: bool,
) -> u32 {
    e.add_node(name, parent, None, None, &t, visible).unwrap()
}

pub(super) fn fixture() -> TriaEngine {
    let mut e = engine();
    let g = [tri(&mut e, 0.), tri(&mut e, 0.)];
    let m = [
        material(&mut e, [1., 0., 0.]),
        material(&mut e, [0., 1., 0.]),
    ];
    assert_eq!(
        group(&mut e, "dup", None, local([1., -0.75, -0.], [1.; 3]), true),
        0
    );
    assert_eq!(group(&mut e, "retired", None, STILL, false), 1);
    assert_eq!(e.remove_node(1).unwrap(), 1);
    assert_eq!(
        e.add_node(
            NAME,
            Some(0),
            Some(g[0]),
            Some(m[0]),
            &local([-2., 0., 0.], [1.; 3]),
            true
        )
        .unwrap(),
        2
    );
    assert_eq!(
        group(&mut e, "", Some(2), local([0., 2., 0.], [1.; 3]), false),
        3
    );
    assert_eq!(
        group(&mut e, "", Some(3), local([0., 0., 1.], [1.; 3]), true),
        4
    );
    assert_eq!(
        group(
            &mut e,
            "dup",
            Some(0),
            local([0., 3., 0.], [0., 1., 1.]),
            false
        ),
        5
    );
    assert_eq!(
        e.add_node(
            "dup",
            None,
            Some(g[1]),
            Some(m[1]),
            &local([1., 0.75, 0.], [1.; 3]),
            true
        )
        .unwrap(),
        6
    );
    e.set_node_draw_layer_mask(2, 1).unwrap();
    e.set_node_draw_layer_mask(6, 2).unwrap();
    e.set_active_draw_layer_mask(u32::MAX);
    e.set_node_shadows(2, Some(false), Some(true)).unwrap();
    e
}

pub(super) fn manual(e: &TriaEngine, under: Option<u32>, cap: u32) -> Vec<Row> {
    let snap = e.node_visibility_snapshot(cap, under).unwrap();
    let (v, rem) = snap.as_chunks::<5>();
    assert!(rem.is_empty());
    v.iter()
        .map(|a| Row {
            id: a[0],
            parent: (a[1] != 0).then_some(a[2]),
            visible: a[3] != 0,
            effective: a[4] != 0,
            name: e.node_name(a[0]).unwrap(),
            local: <[f32; 10]>::try_from(e.node_values(a[0]).unwrap())
                .unwrap()
                .map(f32::to_bits),
            world: <[f32; 16]>::try_from(e.node_world(a[0]).unwrap())
                .unwrap()
                .map(f32::to_bits),
        })
        .collect()
}

/// Independent little-endian test oracle, not a call to the prospective encoder.
pub(super) fn wire(rows: &[Row], visited: u32) -> Vec<u8> {
    let name_bytes: usize = rows.iter().map(|r| r.name.len()).sum();
    let mut b = Vec::new();
    b.extend(b"THS1");
    for v in [rows.len() as u32, name_bytes as u32, visited] {
        b.extend(v.to_le_bytes());
    }
    let mut offset = 0;
    for r in rows {
        let flags = u32::from(r.parent.is_some())
            | (u32::from(r.visible) << 1)
            | (u32::from(r.effective) << 2);
        for v in [
            r.id,
            r.parent.unwrap_or(0),
            flags,
            offset,
            r.name.len() as u32,
        ] {
            b.extend(v.to_le_bytes());
        }
        for v in r.local.into_iter().chain(r.world) {
            b.extend(v.to_le_bytes());
        }
        offset += r.name.len() as u32;
    }
    for r in rows {
        b.extend(r.name.as_bytes());
    }
    assert_eq!(b.len(), 16 + 124 * rows.len() + name_bytes);
    b
}

pub(super) fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325_u64, |h, x| {
        (h ^ u64::from(*x)).wrapping_mul(0x100000001b3)
    })
}

pub(super) fn hex(b: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut s = String::with_capacity(2 * b.len());
    for x in b {
        write!(s, "{x:02x}").unwrap();
    }
    s
}
pub(super) fn marker(name: &str, b: &[u8]) {
    println!("R99_HIERARCHY_NATIVE {name} {}", hex(b));
}

pub(super) fn frame(e: &mut TriaEngine) -> Vec<u8> {
    let rgba = e.render_cpu().unwrap();
    assert_eq!(rgba, literal(false));
    assert_eq!(e.pick_pixel(24, 54).unwrap().first().copied(), Some(2.));
    assert_eq!(e.pick_pixel(72, 18).unwrap().first().copied(), Some(6.));
    rgba
}

#[test]
fn r99_hierarchy_native_existing_manual_control() {
    let mut e = fixture();
    let rgba = frame(&mut e);
    let before = snapshot(&e);
    let want = expected();
    let rows = manual(&e, None, 6);
    assert_eq!(rows, want);
    assert_eq!(e.find_nodes(None, None).unwrap(), IDS);
    assert_eq!(e.node_children(Some(0)).unwrap(), [2, 5]);
    assert_eq!(manual(&e, Some(3), 4), want[2..4]);
    assert_eq!(manual(&e, Some(4), 4), want[3..4]);
    assert_eq!(e.node_parent(2).unwrap(), Some(0));
    assert_eq!(e.node_world(0).unwrap()[14].to_bits(), (-0.0_f32).to_bits());
    assert_eq!(snapshot(&e), before);
    marker("CONTROL_REFERENCE", &wire(&rows, 6));
    marker("CONTROL_GLB", &before.glb);
    marker("CONTROL_RGBA", &rgba);
    println!(
        "R99_HIERARCHY_NATIVE CONTROL rows=6 manual_reference_not_new_packet=true sparse=true parent_zero=true hidden_ancestor=true signed_root=true full_frame=true no_mutation=true"
    );
}
