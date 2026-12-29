//! Existing raw colored STL import and local geometry state.
use super::TriaEngine;
use super::r82_pcd_import_controls::{allocation, frame, owner, state};
use std::fmt::Write as _;

pub(super) const CAP: u32 = 8 * 1024 * 1024;
pub(super) fn gold(transparent: bool, edited: bool) -> Vec<u8> {
    let mut out = b"Tria.rs binary".to_vec();
    out.resize(80, 0);
    out[14..20].copy_from_slice(b"COLOR=");
    out[20..24].copy_from_slice(if transparent {
        &[0, 0, 0, 0]
    } else {
        &[13, 97, 222, 173]
    });
    let x = if edited { 3.25 } else { 3. };
    let faces = [
        [[0_f32, 0., 0.], [1., 0., 0.], [0., 1., 0.]],
        [[1., 0., 0.], [1., 1., 0.], [0., 1., 0.]],
        [[2., 0., 0.], [x, 0., 0.], [2., 1., 0.]],
    ];
    let count = if transparent { 2_u32 } else { 3 };
    out.extend(count.to_le_bytes());
    let attr = if transparent {
        [31_u16, 0x7623, 0]
    } else {
        [31_u16, 0x8000, 0x7623]
    };
    for (face, a) in faces.into_iter().zip(attr).take(count as usize) {
        out.extend([0_f32, 0., 1.].into_iter().flat_map(f32::to_le_bytes));
        out.extend(face.into_iter().flatten().flat_map(f32::to_le_bytes));
        out.extend(a.to_le_bytes());
    }
    out
}
pub(super) fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(2 * b.len());
    for x in b {
        write!(s, "{x:02x}").unwrap();
    }
    s
}
pub(super) fn bind(e: &mut TriaEngine, id: u32) {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "Magics facets",
        None,
        Some(id),
        Some(m),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
}
#[test]
fn r92_stl_magics_raw_existing_import_and_legacy() {
    let mut e = owner();
    let a = gold(false, false);
    let b = gold(true, false);
    let id = e.import_stl(&a).unwrap();
    let transparent = e.import_stl(&b).unwrap();
    assert_eq!(allocation(&e, id).triangle_count(), 3);
    assert_eq!(allocation(&e, id).vertices().len(), 9);
    assert_eq!(allocation(&e, transparent).triangle_count(), 2);
    assert!(
        allocation(&e, transparent)
            .colors()
            .unwrap()
            .iter()
            .all(|c| c[3] == 0.)
    );
    assert!(
        allocation(&e, transparent)
            .colors()
            .unwrap()
            .iter()
            .any(|c| c[0] > 0.)
    );
    e.remove_geometry(transparent).unwrap();
    let packet = e.geometry_attributes_snapshot(id, 2048).unwrap();
    let copy = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(copy, 7, &[3.25, 0., 0.], 2048)
        .unwrap();
    assert_eq!(allocation(&e, copy).vertices()[7].position.x, 3.25);
    assert_eq!(allocation(&e, id).vertices()[7].position.x, 3.);
    e.remove_geometry(copy).unwrap();
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let bytes = e.export_scene_glb(false).unwrap();
    let ply = e.export_geometry_ply(id, CAP).unwrap();
    assert!(e.export_geometry_stl(id, CAP).is_err());
    assert_eq!(e.geometry_attributes_snapshot(id, 2048).unwrap(), packet);
    assert_eq!(state(&e), before);
    println!(
        "R92_STL_MAGICS_RAW case=healthy colored={} transparent={} packet={} ply={} frame={} depth={} glb={} clone=true old_stl_denied=true",
        hex(&a),
        hex(&b),
        hex(&packet),
        hex(&ply),
        hex(&image.0),
        hex(&image
            .1
            .iter()
            .flat_map(|x| x.to_le_bytes())
            .collect::<Vec<_>>()),
        hex(&bytes)
    );
}
