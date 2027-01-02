//! GPU preparation only: actual packed rows on both raw projection routes.
use super::{SplatInstanceGpu, build_splats};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, SplatBatch, SplatRecord};

const PROJ: Mat4 = Mat4 {
    elements: [
        1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, -1.25, -1.0, 0.0, 0.0, -0.625, 0.0,
    ],
};
const CONIC: f32 = f32::from_bits(0x3c7ece3c);
const RADIUS: f32 = f32::from_bits(0x41c07311);
fn raw(x: f32, y: f32, z: f32, scale: f32, opacity: f32) -> SplatRecord {
    SplatRecord {
        position: [x, y, z],
        opacity,
        scale_or_conic: [scale; 3],
        radius_px: 1.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [1.0, 0.0, 0.0, opacity],
    }
}
fn prepare(records: Vec<SplatRecord>, projected: bool, perspective: bool) -> Vec<SplatInstanceGpu> {
    let mut f = if perspective {
        Frame::new_with_camera(Mat4::IDENTITY, PROJ, Vec3::ZERO)
    } else {
        Frame::new(Mat4::IDENTITY, Vec3::Z)
    };
    f.splat_batches.push(SplatBatch {
        splats: records.into(),
        projected,
        model: Mat4::IDENTITY,
    });
    f.validate().unwrap();
    build_splats(&f, 32, 32, perspective)
}
fn save(case: &str, route: &str, kind: &str, rows: &[SplatInstanceGpu]) {
    if let Some(path) = std::env::var_os("TRIA_R113_GPU_SPLAT_RAW") {
        let path = std::path::PathBuf::from(path);
        std::fs::create_dir_all(&path).unwrap();
        let file = path.join(format!("{route}-{case}-{kind}.rows"));
        assert!(!file.exists());
        std::fs::write(file, bytemuck::cast_slice::<_, u8>(rows)).unwrap();
    }
}
#[test]
fn r113_gpu_raw_splat_footprints_pack() {
    let mut correct = true;
    for perspective in [false, true] {
        let route = if perspective { "ewa" } else { "fallback" };
        for (case, x, y) in [
            ("left", -1.5, 0.0),
            ("right", 1.5, 0.0),
            ("top", 0.0, 1.5),
            ("bottom", 0.0, -1.5),
        ] {
            let r = if perspective {
                raw(x * 2.0, y * 2.0, -2.0, 0.5, 0.5)
            } else {
                raw(x, y, 0.5, 0.5, 0.5)
            };
            let mut p = raw(x, y, if perspective { 2.0 } else { 0.5 }, 0.5, 0.5);
            p.scale_or_conic = if !perspective {
                [CONIC, 0.0, CONIC]
            } else if x == 0.0 {
                [1.0 / 16.3, 0.0, 1.0 / 43.34]
            } else {
                [1.0 / 43.34, 0.0, 1.0 / 16.3]
            };
            p.radius_px = if perspective { 20.0 } else { RADIUS };
            let a = prepare(vec![r], false, perspective);
            let b = prepare(vec![p], true, perspective);
            assert_eq!(b.len(), 1);
            assert_eq!(
                b[0].ndc_center_radius,
                [x, y, if perspective { 0.9375 } else { 0.5 }, p.radius_px]
            );
            save(case, route, "raw", &a);
            save(case, route, "projected", &b);
            let same = if let [row] = a.as_slice() {
                row.ndc_center_radius == b[0].ndc_center_radius
                    && row.color == b[0].color
                    && row.conic_opacity[3] == b[0].conic_opacity[3]
                    && if perspective {
                        row.conic_opacity
                            .iter()
                            .zip(b[0].conic_opacity)
                            .all(|(a, b)| (*a - b).abs() < 1e-6)
                    } else {
                        row.conic_opacity == b[0].conic_opacity
                    }
            } else {
                false
            };
            println!(
                "R113_GPU route={route} case={case} raw={} projected={} equal={same}",
                a.len(),
                b.len()
            );
            correct &= same;
        }
    }
    assert!(
        correct,
        "R113_GPU_SPLAT_TARGET: intersecting raw footprints culled"
    );
}
#[test]
fn r113_gpu_splat_healthy_controls() {
    for perspective in [false, true] {
        let (z, far, scale) = if perspective {
            (-2.0, -2.25, 2.0)
        } else {
            (0.5, 0.75, 1.0)
        };
        let mut b = raw(0.0, 0.0, far, 0.01, 0.5);
        b.color = [0.0, 0.0, 1.0, 0.5];
        let rows = prepare(
            vec![
                raw(0.0, 0.0, z, 0.01, 0.5),
                raw(1.25 * scale, 0.0, z, 0.01, 0.5),
                b,
                raw(1.5 * scale, 0.0, z, 0.01, 0.5),
                raw(4.0 * scale, 0.0, z, 10.0, 0.5),
                raw(0.0, 0.0, z, 0.5, 0.003),
                raw(0.0, 0.0, if perspective { 2.0 } else { -0.5 }, 0.5, 0.5),
                raw(0.0, 0.0, if perspective { -4.0 } else { 1.5 }, 0.5, 0.5),
            ],
            false,
            perspective,
        );
        assert_eq!(rows.len(), 3);
        assert_eq!(
            rows.iter()
                .map(|r| (r.ndc_center_radius[0], r.color))
                .collect::<Vec<_>>(),
            vec![
                (0.0, [0.0, 0.0, 1.0, 1.0]),
                (0.0, [1.0, 0.0, 0.0, 1.0]),
                (1.25, [1.0, 0.0, 0.0, 1.0])
            ]
        );
        assert!(rows.iter().all(|r| r.ndc_center_radius[3] <= 32.0));
        println!(
            "R113_GPU_HEALTHY perspective={perspective} rows=3 far_first=true tie_stable=true"
        );
    }
}
