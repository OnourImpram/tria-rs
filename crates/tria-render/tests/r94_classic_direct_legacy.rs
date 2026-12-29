//! Old healthy ordinary GGX and independent baked classic direct-light panels.
mod r94_classic_direct_support;
use r94_classic_direct_support as s;

#[test]
fn r94_legacy_existing_classic_reference_panels() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let old = s::ordinary(&c.frame, w);
            s::check(case, &old, &[]);
            s::exact(&old, &s::ordinary(&c.frame, 1));
            s::record(&format!("old-{case}"), w, &old);
            if s::has_baked(case) {
                let baked = s::ordinary(&s::baked(case, &c), w);
                s::check(case, &baked, &c.requests);
                s::assert_depth(&baked, &old);
                s::exact(&baked, &s::ordinary(&s::baked(case, &c), 1));
                if matches!(case, "hidden" | "backlit" | "horizon" | "no-light") {
                    s::exact(&old, &baked);
                }
                s::record(&format!("baked-{case}"), w, &baked);
            }
            println!("R94_CLASSIC_LEGACY case={case} workers={w} old_baked_raw=exact");
        }
    }
}
