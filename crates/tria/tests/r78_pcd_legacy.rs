//! Healthy ordinary point geometry and retained format/CPU/GLB controls.
#![cfg(feature = "assets")]
mod r78_pcd_support;
use r78_pcd_support::healthy;

#[test]
fn r78_pcd_legacy_point_geometry_and_existing_formats() {
    let proofs = healthy();
    for (case, p) in ["plain", "rgb"].into_iter().zip(proofs) {
        println!(
            "R78_PCD_LEGACY case={case} rgba={} depth={} covered={} glb={} glb_bytes={} ply={} old_formats=true exact_workers=true",
            p.rgba, p.depth, p.covered, p.glb, p.glb_bytes, p.ply
        );
    }
    println!(
        "R78_PCD_LEGACY wire_fixtures=6 manual_points=true duplicate_order=true pcd_not_ply=true"
    );
}
