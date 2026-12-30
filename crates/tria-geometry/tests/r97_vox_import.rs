//! Desired explicit bounded ordinary single-model VOX.
use tria_geometry::{parse_ply, parse_vox};
mod r97_vox_import_support;
use r97_vox_import_support::*;
#[test]
fn r97_vox_native_owned_surface() {
    exercise_support();
    for (tag, vox, ply, gold) in CASES {
        let mut b = unhex(vox);
        let m = parse_vox(&b).unwrap();
        let p = check(&m, &parse_ply(&unhex(ply)).unwrap(), gold);
        b.fill(0);
        assert_eq!(packet(&m), p);
        println!(
            "R97_VOX_NATIVE case=vox-{tag} vox={vox} ply={ply} packet={} owned=true same_ply=true",
            hex(&p)
        );
    }
}
#[test]
fn r97_vox_native_exact_denials() {
    let mut rows = Vec::new();
    for (tag, wire, want) in DENIALS {
        typed(parse_vox(&unhex(wire)), want);
        rows.push(format!("{tag}:{wire}:{}", hex(want.as_bytes())));
    }
    println!(
        "R97_VOX_NATIVE case=denials rows={} count={} exact=true",
        rows.join("|"),
        DENIALS.len()
    );
}
#[test]
fn r97_vox_native_bounded() {
    let mut rows = Vec::new();
    for (tag, size, h, n, ni, gold, error) in LIMITS {
        let b = bound_input(tag);
        assert_eq!(b.len(), size);
        assert_eq!(fnv(&b), h);
        if let Some(want) = error {
            typed(parse_vox(&b), want);
        } else {
            assert_bound(&parse_vox(&b).unwrap(), n, ni, gold);
        }
        rows.push(format!(
            "{tag}:{size}:{h:016x}:{n}:{ni}:{gold:016x}:{}",
            hex(error.unwrap_or("").as_bytes())
        ));
    }
    println!(
        "R97_VOX_NATIVE case=limits rows={} count={} exact=true",
        rows.join("|"),
        LIMITS.len()
    );
}
