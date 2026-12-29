//! Genuine old smooth and independently authored per-face healthy references.
mod r96_flat_shading_support;
use r96_flat_shading_support as s;

#[test]
fn r96_legacy_indexed_flat_shading_reference_panels() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let old = s::ordinary(&c.frame, w);
            let reference_frame = s::baked(case, &c);
            let reference = s::ordinary(&reference_frame, w);
            s::check(case, &old, &[]);
            s::check(case, &reference, &c.requests);
            s::assert_depth(&old, &reference);
            assert_eq!(
                old.pixels() != reference.pixels(),
                s::changed(case),
                "{case}"
            );
            s::exact(&old, &s::ordinary(&c.frame, 1));
            s::exact(&reference, &s::ordinary(&reference_frame, 1));
            s::record(&format!("old-{case}"), w, &old);
            s::record(&format!("baked-{case}"), w, &reference);
            println!("R96_FLAT_LEGACY case={case} workers={w} old_baked_complete=exact");
        }
    }
}
