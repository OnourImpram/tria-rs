//! Positive old controls; conservative AABB and ray contracts are not defects.
mod r64_primitive_overlap_support;
use r64_primitive_overlap_support::*;
use tria_math::Vec3;

#[test]
fn r64_legacy_analytic_closed_primitive_reference_and_aabb_false_positives() {
    let mut false_positives = 0;
    for case in CASES {
        let body = case.body_at(Vec3::ZERO);
        case.assert_reference(Vec3::ZERO, &body);
        false_positives += usize::from(case.aabb_touch && !case.expected);
        case.emit("REFERENCE");
    }
    assert_eq!(false_positives, 5);
    println!(
        "R64_PRIMITIVE_OVERLAP_LEGACY_SUMMARY rows=28 aabb_false_positives=5 no_overlap_api_claim=true"
    );
}

#[test]
fn r64_legacy_trigger_snapshot_and_directional_sensor_exclusion() {
    let (world, sensor, actor) = trigger_world();
    let before = snapshot(&world);
    let center = world.body(actor).unwrap().position;
    let hit = world.raycast(center, Vec3::X, 0.).unwrap();
    assert_eq!((hit.body, hit.distance), (actor, 0.));
    assert!(
        world
            .raycast_filtered(center, Vec3::X, 0., |id, _| id != actor)
            .is_none()
    );
    assert!(world.body(sensor).unwrap().is_sensor);
    assert_eq!(snapshot(&world), before);
    println!(
        "R64_PRIMITIVE_OVERLAP_LEGACY_TRIGGER snapshot=exact sensor_excluded_from_ray=true self_ray=zero no_state_change=true"
    );
}
