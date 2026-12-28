//! Existing local PCD adoption and geometry ownership controls.
use super::r82_pcd_import_controls::{allocation, bind, frame, owner, state};
use super::*;
use std::fmt::Write as _;

pub(super) const PCD_CAP: u32 = 8 * 1024 * 1024;
type PcdRow = ([f32; 3], [f32; 3], u32);
const ROWS: [PcdRow; 4] = [
    ([-0., 0., 0.25], [-0., 2., -1.], 0x0080ff),
    ([0.75, -0.5, 0.25], [1., 0., -0.], 0xff7f01),
    ([-0., 0., 0.25], [0.; 3], 0x1140f0),
    ([-0.5, 0.75, 0.25], [0.25, 0.5, 0.75], 0x010203),
];
pub(super) fn gold(colored: bool, edited: bool) -> Vec<u8> {
    let (fields, size, kind, count) = if colored {
        (" rgb", " 4", " U", " 1")
    } else {
        ("", "", "", "")
    };
    let mut out=format!("# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z{fields}\nSIZE 4 4 4 4 4 4{size}\nTYPE F F F F F F{kind}\nCOUNT 1 1 1 1 1 1{count}\nWIDTH 4\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 4\nDATA binary\n").into_bytes();
    for (i, (mut p, n, rgb)) in ROWS.into_iter().enumerate() {
        if edited && i == 1 {
            p[0] = 0.5;
        }
        for x in p.into_iter().chain(n) {
            out.extend(x.to_le_bytes());
        }
        if colored {
            out.extend(rgb.to_le_bytes());
        }
    }
    out
}
pub(super) fn hex_bytes(b: &[u8]) -> String {
    let mut out = String::with_capacity(b.len() * 2);
    for x in b {
        write!(out, "{x:02x}").unwrap();
    }
    out
}
#[test]
fn r89_pcd_export_raw_existing_import_and_scene() {
    let mut e = owner();
    let input = gold(true, false);
    let id = e.import_pcd(&input).unwrap();
    let plain = e.import_pcd(&gold(false, false)).unwrap();
    let a = allocation(&e, id);
    assert_eq!(a.indices(), &[0, 1, 2, 3]);
    assert_eq!(a.vertices()[0].position.x.to_bits(), (-0_f32).to_bits());
    assert_eq!(a.vertices()[0].normal.x.to_bits(), (-0_f32).to_bits());
    assert_eq!(a.vertices()[0].normal.y, 2.);
    assert!(allocation(&e, plain).colors().is_none());
    let packet = e.geometry_attributes_snapshot(id, 1024).unwrap();
    let clone = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(clone, 1, &[0.5, -0.5, 0.25], 1024)
        .unwrap();
    assert_eq!(allocation(&e, clone).vertices()[1].position.x, 0.5);
    assert_eq!(allocation(&e, id).vertices()[1].position.x, 0.75);
    e.remove_geometry(clone).unwrap();
    e.remove_geometry(plain).unwrap();
    let _node = bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let ply = e.export_geometry_ply(id, PCD_CAP).unwrap();
    let obj = e.export_geometry_obj(id, PCD_CAP).unwrap();
    assert!(e.export_geometry_stl(id, PCD_CAP).is_err());
    assert_eq!(state(&e), before);
    assert_eq!(e.geometry_attributes_snapshot(id, 1024).unwrap(), packet);
    println!(
        "R89_PCD_EXPORT_RAW case=healthy wire={} packet={} ply={} obj={} frame={} depth={} glb={} clone=true stl_denied=true",
        hex_bytes(&input),
        hex_bytes(&packet),
        hex_bytes(&ply),
        hex_bytes(&obj),
        hex_bytes(&image.0),
        hex_bytes(
            &image
                .1
                .iter()
                .flat_map(|x| x.to_le_bytes())
                .collect::<Vec<_>>()
        ),
        hex_bytes(&glb)
    );
}
