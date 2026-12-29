//! Desired bounded legacy VTK POLYDATA triangle importer; old source has no parse_vtk.
use tria_geometry::{PlyImportLimits, parse_ply_with_limits, parse_vtk};
mod r96_vtk_import_support;
use r96_vtk_import_support::*;
#[test]
fn r96_vtk_native_owned_exact_surfaces() {
    exercise_support();
    for (tag, vtk, ply, gold) in CASES {
        let mut input = unhex(vtk);
        let m = parse_vtk(&input).unwrap();
        let reference = parse_ply_with_limits(&unhex(ply), PlyImportLimits::default()).unwrap();
        let p = check(&m, &reference, gold);
        input.fill(0);
        assert_eq!(packet(&m), p);
        println!(
            "R96_VTK_NATIVE case=vtk-{tag} vtk={vtk} ply={ply} packet={} owned=true same_ply=true",
            hex(&p)
        );
    }
}
#[test]
fn r96_vtk_native_complete_byte_count_and_token_caps() {
    let mut rows = Vec::new();
    for (tag, size, h, n, ni, error, parts) in LIMITS {
        let b = bound_input(parts, size);
        assert_eq!(fnv(&b), h);
        if let Some(want) = error {
            typed(parse_vtk(&b), want);
        } else {
            assert_bound(&parse_vtk(&b).unwrap(), n, ni);
        }
        rows.push(format!(
            "{tag}:{size}:{h:016x}:{n}:{ni}:{}",
            hex(error.unwrap_or("").as_bytes())
        ));
    }
    println!(
        "R96_VTK_NATIVE case=limits rows={} count=13 exact=true",
        rows.join("|")
    );
}
#[test]
fn r96_vtk_native_exact_typed_mesh_denials() {
    let mut rows = Vec::new();
    for (tag, wire, want) in DENIALS {
        typed(parse_vtk(&unhex(wire)), want);
        rows.push(format!("{tag}:{wire}:{}", hex(want.as_bytes())));
    }
    println!(
        "R96_VTK_NATIVE case=denials rows={} count=59 exact=true",
        rows.join("|")
    );
}
