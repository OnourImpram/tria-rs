//! Genuine existing ordinary point imports, independent of the proposed XYZ API.
mod r95_xyz_import_support;
use r95_xyz_import_support::*;
use tria_geometry::{parse_pcd, parse_ply, to_pcd_bounded};

#[test]
fn r95_xyz_native_existing_pcd_ply_controls() {
    for (tag, _, pcd) in CASES {
        let mut input = unhex(pcd);
        let mesh = parse_pcd(&input).unwrap();
        let p = check(&mesh, &parse_pcd(&input).unwrap(), tag, &input);
        let before = p.clone();
        input.fill(0);
        assert_eq!(packet(&mesh), before);
        assert_eq!(to_pcd_bounded(&mesh, CAP).unwrap(), unhex(pcd));
        println!(
            "R95_XYZ_NATIVE case=ref-{tag} pcd={pcd} packet={} owned=true",
            hex(&p)
        );
    }
    let mesh = parse_ply(&unhex(PLY)).unwrap();
    let p = packet(&mesh);
    assert_eq!(p, unhex(PLAIN_PACKET));
    assert_eq!(to_pcd_bounded(&mesh, CAP).unwrap(), unhex(CASES[0].2));
    assert!(parse_pcd(b"not pcd\n").is_err());
    assert!(parse_ply(b"not ply\n").is_err());
    for (tag, _, _) in LIMITS {
        let (b, _, _) = bound_input(tag);
        assert!(!b.is_empty());
    }
    assert_eq!(fnv(ONE), 0x3391ef249527c986);
    // Exercise exact old failure variant, not the future feature or parser.
    let bad = parse_pcd(b"not pcd\n");
    typed(bad, "PCD unsupported header declaration");
    // Existing import control keeps all helper code type checked when desired API is absent.
    point_bound(&parse_pcd(b"VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nWIDTH 1\nHEIGHT 1\nPOINTS 1\nDATA ascii\n0 0 -0\n").unwrap(),1);
    assert_eq!(DENIALS.len(), 36);
    println!(
        "R95_XYZ_NATIVE case=ref-ply ply={PLY} packet={} retained=true",
        hex(&p)
    );
}
