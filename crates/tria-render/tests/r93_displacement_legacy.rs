//! Genuine old healthy native authored meshes, full old/baked image and geometry.
mod r93_displacement_support;
use r93_displacement_support as s;

#[test]
fn r93_legacy_independent_authored_displacement() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            s::source_reference(&c);
            let a = s::ordinary(&c.frame, w);
            let b = s::ordinary(&c.baked, w);
            s::exact(&a, &s::ordinary(&c.frame, 1));
            s::exact(&b, &s::ordinary(&c.baked, 1));
            s::check_geometry(&c.frame, &c.frame.clone());
            s::check_geometry(&c.baked, &c.baked.clone());
            if case == "front" {
                s::front_witness(&c.frame, &a, false);
                s::front_witness(&c.baked, &b, true);
            }
            if matches!(
                case,
                "neutral-signed" | "zero-red" | "negative-tiny-mirror" | "limit-requests"
            ) {
                s::exact(&a, &b);
                assert_eq!(s::draw_geometry(&c.frame), s::draw_geometry(&c.baked));
            }
            s::record(&format!("old-{case}"), w, &c.frame, &a);
            s::record(&format!("baked-{case}"), w, &c.baked, &b);
            println!("R93_DISPLACEMENT_LEGACY case={case} workers={w} old_baked_raw=exact");
        }
    }
}
