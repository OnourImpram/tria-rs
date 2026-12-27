//! Existing nearest and per-triangle positive controls.
mod r76_all_ray_support;
use r76_all_ray_support::{cases, emit, old_controls};

#[test]
fn r76_legacy_nearest_and_individual_triangle_contacts() {
    let mut count = 0;
    let mut hits = 0;
    for c in cases() {
        let actual = old_controls(&c);
        emit("legacy", c.name, &actual);
        count += 1;
        hits += actual.len();
    }
    assert_eq!((count, hits), (11, 18));
    println!(
        "R76_ALL_RAY_TERMINAL phase=legacy cases={count} hits={hits} nearest=exact invalid=exact"
    );
}
