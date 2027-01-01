//! R106 supplemental exact finite represented row/band membership and pixel parity.
use super::{Corner, LineDepth, RawMask, clip_segment, line_band_step_range, split};

#[test]
fn represented_row_intervals_match_exhaustive_indices() {
    const H: usize = 512;
    let cases = [
        (7.999_999, 8.000_001, 17),
        (8.000_001, 7.999_999, 17),
        (0.1, 511.87, 513),
        (511.87, 0.1, 513),
        (-0.0, 0.0, 257),
        (0.0, -0.0, 257),
        (512., 512., 1),
        (-0.1, -0.1, 1),
        (63.75, 64.25, 3),
        (64.25, 63.75, 3),
        (-13.7, 520.1, 547),
        (520.1, -13.7, 547),
    ];
    for (ay, by, steps) in cases {
        for top in (0..H).step_by(8) {
            let bottom = top + 8;
            let admitted = line_band_step_range(ay, by, steps, top, bottom, H).unwrap();
            let expected: Vec<_> = (0..=steps)
                .filter(|&s| {
                    let t = s as f32 / steps as f32;
                    let row = (ay + (by - ay) * t).floor() as isize;
                    (top as isize..bottom as isize).contains(&row)
                })
                .collect();
            assert_eq!(admitted.collect::<Vec<_>>(), expected);
        }
    }
    for (ay, by, steps) in [
        (f32::NAN, 1., 4),
        (1., f32::INFINITY, 4),
        (-f32::MAX, f32::MAX, 4),
        (0., 1., 0),
        (0., 1., (1 << 24) + 1),
        (0., 1., usize::MAX),
    ] {
        assert!(line_band_step_range(ay, by, steps, 0, 8, H).is_none());
    }
    assert!(line_band_step_range(0., 511., 511, 0, H, H).is_none());
}

#[test]
fn non_dyadic_unequal_w_clipped_and_blend_pixels_match_direct() {
    const W: usize = 128;
    const H: usize = 512;
    let corner = |x: f32, y: f32, z: f32, w: f32, color| Corner {
        clip: [(x / 64. - 1.) * w, (1. - y / 256.) * w, z * w, w],
        color,
        ..Corner::default()
    };
    let a = corner(16.3, 7.99, 0.17, 0.75, [1., 0.2, 0., 0.42]);
    let b = corner(109.7, 254.31, 0.67, 3.25, [0.3, 1., 0.7, 0.76]);
    let c = corner(87.33, 300.671, -0.31, 2.1, [0.2, 0.73, 1., 0.5]);
    let d = corner(4.321, 485.2, 0.75, 1.4, [0.95, 0.21, 0.4, 0.5]);
    let (e, f) = clip_segment(c, d).unwrap();
    let g = corner(55.11, 160.019, 0.15, 1., [1., 0., 0., 0.5]);
    let h = corner(55.7, 160.34, 0.63, 1.1, [0., 1., 0., 0.5]);
    let render = |workers| {
        let mut hdr = vec![[0., 0., 0., 1.]; W * H];
        let mut depth = vec![1.; W * H];
        for mut band in split(W, H, workers, &mut depth, &mut hdr) {
            band.raster_line(a, b, LineDepth::MeshOpaque, None);
            band.raster_line(b, a, LineDepth::MeshBlend, None);
            band.raster_line(
                e,
                f,
                LineDepth::MeshOpaque,
                Some(RawMask {
                    factor: 1.,
                    cutoff: 0.5,
                }),
            );
            band.raster_line(f, e, LineDepth::DebugScene, None);
            band.raster_line(g, h, LineDepth::MeshBlend, None);
            band.raster_line(h, g, LineDepth::DebugOverlay, None);
        }
        (
            hdr.iter()
                .flatten()
                .map(|v| v.to_bits())
                .collect::<Vec<_>>(),
            depth.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        )
    };
    let expected = render(1);
    assert!(expected.1.iter().any(|&d| d != 1.0_f32.to_bits()));
    assert!(
        expected
            .0
            .as_chunks::<4>()
            .0
            .iter()
            .any(|p| p[0..3] != [0, 0, 0])
    );
    for workers in [2, 8, 17] {
        assert_eq!(render(workers), expected);
    }
    if let Ok(dir) = std::env::var("R106_LINE_RAW") {
        for (name, data) in [
            ("supplement-hdr", expected.0),
            ("supplement-depth", expected.1),
        ] {
            let bytes = data
                .iter()
                .flat_map(|v| v.to_le_bytes())
                .collect::<Vec<_>>();
            std::fs::write(
                std::path::Path::new(&dir).join(format!("{name}.bin")),
                bytes,
            )
            .unwrap();
        }
    }
}
