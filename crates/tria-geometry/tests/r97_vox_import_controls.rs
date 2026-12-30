//! Existing PLY controls independent of absent VOX API.
mod r97_vox_import_support;
use r97_vox_import_support::*;
use tria_geometry::parse_ply;
#[test]
fn r97_vox_native_existing_ply_surface_controls() {
    exercise_support();
    for (tag, _, ply, gold) in CASES {
        let mut b = unhex(ply);
        let m = parse_ply(&b).unwrap();
        let p = check(&m, &parse_ply(&b).unwrap(), gold);
        b.fill(0);
        assert_eq!(packet(&m), p);
        println!(
            "R97_VOX_NATIVE case=ref-{tag} ply={ply} packet={} retained=true",
            hex(&p)
        );
    }
}
