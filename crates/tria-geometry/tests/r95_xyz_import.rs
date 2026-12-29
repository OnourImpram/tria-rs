//! Desired bounded ASCII XYZ/XYZRGB importer; old source has no parse_xyz symbol.
use tria_geometry::{parse_pcd, parse_xyz, to_pcd_bounded};
mod r95_xyz_import_support;
use r95_xyz_import_support::*;
#[test]
fn r95_xyz_native_owned_exact_clouds() {
    for (tag, xyz, pcd) in CASES {
        let reference = unhex(pcd);
        let mut src = unhex(xyz);
        let m = parse_xyz(&src).unwrap();
        let before = check(&m, &parse_pcd(&reference).unwrap(), tag, &reference);
        src.fill(0);
        assert_eq!(packet(&m), before);
        assert_eq!(to_pcd_bounded(&m, CAP).unwrap(), reference);
        println!(
            "R95_XYZ_NATIVE case=xyz-{tag} xyz={xyz} pcd={pcd} packet={} owned=true same_pcd=true",
            hex(&before)
        );
    }
    assert_eq!(
        packet(&tria_geometry::parse_ply(&unhex(PLY)).unwrap()),
        unhex(PLAIN_PACKET)
    );
}
#[test]
fn r95_xyz_native_complete_byte_row_and_line_caps() {
    let mut rows = Vec::new();
    for (tag, size, h) in LIMITS {
        let (b, n, error) = bound_input(tag);
        assert_eq!((b.len(), fnv(&b)), (size, h));
        if let Some(want) = error {
            typed(parse_xyz(&b), want);
        } else {
            point_bound(&parse_xyz(&b).unwrap(), n);
        }
        rows.push(format!(
            "{tag}:{size}:{h:016x}:{n}:{}",
            hex(error.unwrap_or("").as_bytes())
        ));
    }
    println!(
        "R95_XYZ_NATIVE case=limits rows={} count=10 exact=true",
        rows.join("|")
    );
}
#[test]
fn r95_xyz_native_strict_ascii_rows_typed_denials() {
    let mut rows = Vec::new();
    for (tag, wire, want) in DENIALS {
        typed(parse_xyz(&unhex(wire)), want);
        rows.push(format!("{tag}:{wire}:{}", hex(want.as_bytes())));
    }
    println!(
        "R95_XYZ_NATIVE case=denials rows={} count=36 exact=true",
        rows.join("|")
    );
}
