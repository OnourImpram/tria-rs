//! Healthy old base-alpha behavior; the independent opacity-map binding is
//! deliberately absent from the old product. No old visual error assertion.
#[path = "r69_opacity_mask_support/mod.rs"]
mod support;
use support::*;

#[test]
fn r69_legacy_base_alpha_full_images() {
    let mut rows = 0;
    let mut requested_pixels = 0;
    for case in CASES {
        let source = source(case);
        // Valid independent level-zero data exists, but no opacity binding:
        // exact texel-center green samples remain ordinary direct sampling.
        for (u, green) in [0.25, 0.75].into_iter().zip(case.green) {
            assert_eq!(source.sample([u, 0.5])[1], f32::from(green) / 255.);
        }
        assert_eq!(transform(case).offset[0], if case.shift { 0.5 } else { 0. });
        let frame = frame(case);
        for workers in [1, 4] {
            let name = format!("cpu{workers}--{}", case.name);
            let actual = rendered(&frame, workers);
            let independent = rendered(&reference(case.legacy), workers);
            capture(&actual, &format!("{name}--actual"), case.legacy);
            capture(&independent, &format!("{name}--reference"), case.legacy);
            assert_eq!(buffers(&actual), buffers(&independent));
            let hypothetical = desired_difference(case);
            requested_pixels += hypothetical;
            rows += 1;
            println!(
                "R69_OPACITY_LEGACY mode=cpu{workers} case={} old_red={} requested_mask_red={} hypothetical_changed_pixels={hypothetical} legacy_rgba_depth=exact",
                case.name,
                red_count(case.legacy),
                red_count(case.desired)
            );
        }
    }
    println!(
        "R69_OPACITY_LEGACY_SUMMARY rows={rows} requested_pixels={requested_pixels} missing_binding_only=true"
    );
    assert_eq!(rows, 20);
    assert_eq!(requested_pixels, 7168);
}
