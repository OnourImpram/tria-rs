//! Exact dyadic perspective camera, independent analytic EWA conic witnesses.
use tria_math::{Mat4, Quat, Vec3};
use tria_splats::{GaussianSplat, SplatCloud};

const PROJ: Mat4 = Mat4 {
    elements: [
        1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, -1.25, -1.0, 0.0, 0.0, -0.625, 0.0,
    ],
};
fn raw(x: f32, y: f32, z: f32, scale: f32, opacity: f32) -> GaussianSplat {
    GaussianSplat {
        position: Vec3::new(x, y, z),
        scale: Vec3::new(scale, scale, scale),
        rotation: Quat::IDENTITY,
        opacity,
        color: [1.0, 0.0, 0.0],
    }
}
#[test]
fn r113_ewa_offscreen_splat_footprints_project() {
    let mut correct = true;
    for (case, x, y) in [
        ("left", -3.0, 0.0),
        ("right", 3.0, 0.0),
        ("top", 0.0, 3.0),
        ("bottom", 0.0, -3.0),
    ] {
        let rows = SplatCloud::from_splats(vec![raw(x, y, -2.0, 0.5, 0.5)]).project_and_sort(
            Mat4::IDENTITY,
            PROJ,
            32,
            32,
            0.004,
        );
        // J diagonal 8, grazing term 10.4; sigma=.5. Analytic covariance:
        // selected axis 16+27.04+.3=43.34, other axis 16+.3=16.3.
        let expected = if x == 0.0 {
            [1.0 / 16.3, 0.0, 1.0 / 43.34]
        } else {
            [1.0 / 43.34, 0.0, 1.0 / 16.3]
        };
        if let [row] = rows.as_slice() {
            println!(
                "R113_EWA case={case} rows=1 source={} center={:?} radius={} conic={:?}",
                row.source_index, row.ndc_pos, row.radius_px, row.conic
            );
            correct &= row.source_index == 0
                && row.ndc_pos == [x / 2.0, y / 2.0, 2.0]
                && row.rgba == [1.0, 0.0, 0.0, 0.5]
                && row.radius_px == 20.0
                && row
                    .conic
                    .iter()
                    .zip(expected)
                    .all(|(a, b)| (*a - b).abs() < 1e-6);
        } else {
            println!("R113_EWA case={case} rows={}", rows.len());
            correct = false;
        }
    }
    assert!(
        correct,
        "R113_EWA_SPLAT_TARGET: intersecting raw footprints culled"
    );
}
#[test]
fn r113_ewa_splat_healthy_controls() {
    let cloud = SplatCloud::from_splats(vec![
        raw(0.0, 0.0, -2.0, 0.01, 0.5),
        raw(2.5, 0.0, -2.0, 0.01, 0.5),
        raw(0.0, 0.0, -2.25, 0.01, 0.5),
        raw(3.0, 0.0, -2.0, 0.01, 0.5),
        raw(8.0, 0.0, -2.0, 10.0, 0.5),
        raw(0.0, 0.0, -2.0, 0.5, 0.003),
        raw(0.0, 0.0, 2.0, 0.5, 0.5),
        raw(0.0, 0.0, -4.0, 0.5, 0.5),
    ]);
    let rows = cloud.project_and_sort(Mat4::IDENTITY, PROJ, 32, 32, 0.004);
    assert_eq!(
        rows.iter().map(|r| r.source_index).collect::<Vec<_>>(),
        vec![2, 0, 1]
    );
    assert!(rows.iter().all(|r| r.radius_px <= 32.0));
    println!("R113_EWA_HEALTHY rows=3 source_order=2,0,1");
}
