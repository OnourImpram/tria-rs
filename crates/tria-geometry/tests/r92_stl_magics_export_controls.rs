//! Genuine existing colored STL import and old colorless export behavior.
mod r92_stl_magics_export_support;
use r92_stl_magics_export_support::*;
use tria_geometry::{MeshFileError, parse_ply, parse_stl, to_ply_bounded, to_stl, to_stl_bounded};

// Existing STL geometric-normal writer retains the second authored facet's
// exact negative-zero Y word. Do not change the independent Magics gold.
fn legacy_wire(faces: &[[[f32; 3]; 3]]) -> Vec<u8> {
    assert!(matches!(faces.len(), 2 | 3));
    assert_eq!(faces[1], FACES[1]);
    let mut bytes = wire(faces, &vec![0; faces.len()], None);
    assert_eq!(bytes[138..142], [0; 4]);
    bytes[141] = 0x80;
    assert_eq!(
        fnv(&bytes),
        if faces.len() == 3 {
            0x761cd65687836cf0
        } else {
            0x16c20ec6b4cd1391
        }
    );
    bytes
}

#[test]
fn r92_stl_magics_native_existing_colored_import() {
    let a = wire(&FACES, &ATTRS, Some(DEFAULT));
    let b = wire(&FACES[..2], &[0x001f, 0x7623], Some([0; 4]));
    assert_eq!((a.len(), b.len()), (234, 184));
    assert_eq!((fnv(&a), fnv(&b)), (0x215efd30728ee41b, 0x7591c6beb483ad29));
    for (bytes, faces, attrs, default) in [
        (a.as_slice(), FACES.as_slice(), ATTRS.as_slice(), DEFAULT),
        (b.as_slice(), &FACES[..2], &[0x001f, 0x7623], [0; 4]),
    ] {
        let m = parse_stl(bytes).unwrap();
        check_mesh(&m, faces, attrs, default);
        assert_eq!(m.vertices().len(), faces.len() * 3);
        let before = m.clone();
        let legacy = to_stl(&m).unwrap();
        assert_eq!(legacy, legacy_wire(faces));
        assert!(parse_stl(&legacy).unwrap().colors().is_none());
        assert_eq!(
            to_stl_bounded(&m, CAP),
            Err(MeshFileError::Format(
                "STL export would omit an extra vertex stream".into()
            ))
        );
        let p = to_ply_bounded(&m, CAP).unwrap();
        let reopened = parse_ply(&p).unwrap();
        assert_eq!(reopened.triangle_count(), faces.len());
        assert!(reopened.colors().is_some());
        assert_eq!(m, before);
    }
    println!(
        "R92_STL_MAGICS_CORE case=healthy colored={} transparent={} legacy={} alpha_zero_rgb=true old_bounded_denied=true ply_retained=true",
        hex(&a),
        hex(&b),
        hex(&legacy_wire(&FACES))
    );
}
