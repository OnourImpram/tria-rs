//! Old native whole-target render controls. Existing results are not a bug.
mod r75_render_viewport_support;
use r75_render_viewport_support as s;
use tria_render::SoftwareFramebuffer;

#[test]
fn r75_legacy_full_viewport_charts_and_replace() {
    for workers in [1, 4] {
        for panel in s::PANELS {
            assert!(
                panel.origin[0] + panel.size[0] <= s::ATLAS[0]
                    && panel.origin[1] + panel.size[1] <= s::ATLAS[1]
            );
            let mut target = s::sentinel(panel.size);
            target
                .render_with_workers(&s::frame(panel.chart), workers)
                .unwrap();
            s::check(&target, |x, y| s::literal(panel.chart, panel.size, x, y));
            s::record(&format!("legacy-{}-w{workers}", panel.name), &target);
            println!(
                "R75_VIEWPORT_LEGACY case={} workers={workers} width={} height={} rgba=exact depth_bits=exact whole_replace=true",
                panel.name, panel.size[0], panel.size[1]
            );
        }
    }
    // Existing size cap and multiplication rejection: all rejected before allocation.
    assert!(SoftwareFramebuffer::new(0, 1).is_none());
    assert!(SoftwareFramebuffer::new(4096, 4097).is_none());
    assert!(SoftwareFramebuffer::new(u32::MAX, u32::MAX).is_none());
    println!("R75_VIEWPORT_LEGACY_CAP zero=true oversized=true overflow=true cap_pixels=16777216");
}
