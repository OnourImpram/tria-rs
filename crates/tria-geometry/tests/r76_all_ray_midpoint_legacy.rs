//! Observes the original represented per-triangle admission at the midpoint.
mod r76_all_ray_midpoint_support;
use r76_all_ray_midpoint_support::{cases, emit, old_controls};

#[test]
fn r76_legacy_weighted_midpoint_rounds_finite() {
    for c in cases() {
        let hit = old_controls(&c);
        emit("legacy", &c, &hit);
    }
    println!("R76_ALL_RAY_MIDPOINT_TERMINAL phase=legacy cases=2 prior_nearest_and_slab=exact");
}
