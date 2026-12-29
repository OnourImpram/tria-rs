//! Old healthy radial/ordinary unlit and independent baked fog controls.
mod r95_view_depth_fog_support;
use r95_view_depth_fog_support as s;

#[test]
fn r95_legacy_view_depth_fog_reference_panels() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let old = s::ordinary(&c.frame, w);
            s::check(case, &old, &[]);
            s::exact(&old, &s::ordinary(&c.frame, 1));
            s::record(&format!("old-{case}"), w, &old);
            if s::has_baked(case) {
                let f = s::baked(case, &c);
                let baked = s::ordinary(&f, w);
                s::check(case, &baked, &c.requests);
                s::assert_depth(&baked, &old);
                s::exact(&baked, &s::ordinary(&f, 1));
                s::record(&format!("baked-{case}"), w, &baked);
            }
            println!("R95_FOG_LEGACY case={case} workers={w} old_baked_raw=exact");
        }
    }
}
