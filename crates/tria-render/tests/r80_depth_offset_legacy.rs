//! Actual ordinary first-wins CPU color/depth baseline; no proposed API references.
mod r80_depth_offset_support;
use r80_depth_offset_support as s;
use s::Case;

#[test]
fn r80_legacy_ordinary_coplanar_depth_and_geometry() {
    for worker in [1, 4] {
        for case in s::CASES {
            let (frame, requests) = s::chart(case);
            assert!(!requests.is_empty());
            assert!(requests.iter().all(|r| r.index < frame.draws.len()
                && r.offset.is_finite()
                && r.offset.abs() <= 1. / 16.));
            let before = s::picks(&frame, case);
            let f = s::ordinary(&frame, worker);
            s::check(&f, case, false);
            assert_eq!(s::picks(&frame, case), before);
            if case == Case::Chronology {
                assert_eq!(requests[0].index, 1);
                s::exact(&f, &s::ordinary(&frame, 1));
            }
            let name = format!("legacy-{}", s::name(case));
            s::record(&name, worker, &f);
            println!("R80_DEPTH_OFFSET_LEGACY case={name} workers={worker} attachments=exact");
        }
    }
    println!("R80_DEPTH_OFFSET_LEGACY_TERMINAL images=42 raw_buffers=84");
}
