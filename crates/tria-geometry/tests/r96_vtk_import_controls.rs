//! Existing owned PLY triangle controls, independent of the absent VTK API.
mod r96_vtk_import_support;
use r96_vtk_import_support::*;
use tria_geometry::{PlyImportLimits, parse_ply_with_limits};
#[test]
fn r96_vtk_native_existing_ply_triangle_controls() {
    exercise_support();
    for (tag, _, ply, gold) in CASES {
        let mut b = unhex(ply);
        let m = parse_ply_with_limits(&b, PlyImportLimits::default()).unwrap();
        let reference = parse_ply_with_limits(&b, PlyImportLimits::default()).unwrap();
        let p = check(&m, &reference, gold);
        b.fill(0);
        assert_eq!(packet(&m), p);
        println!(
            "R96_VTK_NATIVE case=ref-{tag} ply={ply} packet={} retained=true",
            hex(&p)
        );
    }
}
