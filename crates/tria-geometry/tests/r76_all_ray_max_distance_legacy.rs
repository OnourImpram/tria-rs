//! Existing raw triangle, brute nearest and legacy BVH/slab boundary controls.
mod r76_all_ray_max_support;
use r76_all_ray_max_support::{cases, emit, expected, old_controls};

#[test]
fn r76_legacy_representable_distance_rounding_boundary() {
    let mut count = 0;
    for c in cases() {
        old_controls(&c);
        emit("legacy", &c, &expected(&c));
        count += 1;
    }
    assert_eq!(count, 12);
    println!("R76_ALL_RAY_MAX_TERMINAL phase=legacy cases={count} prior_nearest_and_slab=exact");
}
