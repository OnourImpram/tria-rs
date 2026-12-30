//! Genuine old light attenuation plus separately authored healthy per-pixel bakes.
mod r97_punctual_lighting_support;
use r97_punctual_lighting_support as s;

#[test]
fn r97_legacy_punctual_lighting_complete_panels() {
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            let old = s::ordinary(&c.frame, w);
            let old_ref = s::ordinary(&s::baked(&c, &[]), w);
            let new_ref = s::ordinary(&s::baked(&c, &c.config.requests), w);
            s::check(&c, &old, &[]);
            s::check(&c, &old_ref, &[]);
            s::check(&c, &new_ref, &c.config.requests);
            s::exact(&old, &old_ref);
            s::assert_depth(&old, &new_ref);
            assert_eq!(old.pixels() != new_ref.pixels(), s::changed(case), "{case}");
            s::exact(&old, &s::ordinary(&c.frame, 1));
            s::exact(&new_ref, &s::ordinary(&s::baked(&c, &c.config.requests), 1));
            s::record(&format!("old-{case}"), w, &old);
            s::record(&format!("baked-old-{case}"), w, &old_ref);
            s::record(&format!("baked-new-{case}"), w, &new_ref);
            println!("R97_PUNCTUAL_LEGACY case={case} workers={w} full_old_and_two_bakes=exact");
        }
        let sentinel = s::sentinel();
        let populated = s::ordinary(&s::chart("point-half").frame, w);
        s::record("old-no-call-sentinel", w, &sentinel);
        s::record("old-no-call-populated", w, &populated);
        println!("R97_PUNCTUAL_NO_CALL workers={w} no_api_call_controls=exact");
    }
}
