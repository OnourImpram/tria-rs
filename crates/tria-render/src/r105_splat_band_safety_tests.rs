use super::{DrawSplat, SplatBandIndex, SplatFootprint};

fn screen(x: f32, y: f32, radius: f32) -> DrawSplat {
    DrawSplat {
        ndc_x: 2.0 * x / 128.0 - 1.0,
        ndc_y: 1.0 - 2.0 * y / 512.0,
        ndc_z: 0.5,
        sort_depth: 0.5,
        conic: [2.0, 0.25, 3.0],
        radius_px: radius,
        rgba: [1.0, 0.5, 0.25, 0.5],
    }
}

#[test]
fn r105_splat_band_membership_stable_clipped_and_crossing() {
    // Every even splat spans exactly two bands. Odd splats are offscreen,
    // including rows or columns; their sorted source indices never enter.
    let mut splats = Vec::new();
    for i in 0..1024 {
        splats.push(match i % 4 {
            0 | 2 => screen(1.5, 8.0, 2.0),
            1 => screen(-10.0, 8.0, 2.0),
            _ => screen(10.0, 600.0, 2.0),
        });
    }
    let index = SplatBandIndex::prepare(&splats, 128, 512, 17).unwrap();
    assert_eq!(index.band_height, 8);
    let expected: Vec<usize> = (0..1024).step_by(2).collect();
    assert_eq!(index.bands[0], expected);
    assert_eq!(index.bands[1], expected);
    assert!(index.bands[2..].iter().all(Vec::is_empty));
    assert_eq!(index.footprints.len(), splats.len());
    let f = index.footprints[0];
    assert_eq!((f.min_x, f.max_x, f.min_y, f.max_y), (0, 4, 6, 10));
    assert_eq!(
        (f.cx.to_bits(), f.cy.to_bits()),
        (1.5_f32.to_bits(), 8.0_f32.to_bits())
    );
}

#[test]
fn r105_splat_band_budget_and_nonfinite_fallback() {
    let local: Vec<_> = (0..1024).map(|_| screen(1.5, 1.5, 1.0)).collect();
    assert!(SplatBandIndex::prepare(&local[..1023], 128, 512, 17).is_none());
    assert!(SplatBandIndex::prepare(&local, 128, 512, 1).is_none());
    assert!(SplatBandIndex::prepare(&local, 128, 512, 17).is_some());
    // 4097 full-height splats would occupy 262208 references, beyond cap.
    let full: Vec<_> = (0..4097).map(|_| screen(64.0, 256.0, 512.0)).collect();
    let exact = SplatBandIndex::prepare(&full[..4096], 128, 512, 17).unwrap();
    assert!(exact.bands.iter().all(|b| b.len() == 4096));
    assert!(SplatBandIndex::prepare(&full, 128, 512, 17).is_none());
    let mut unusual = local;
    unusual[0].ndc_x = f32::MAX;
    assert!(SplatBandIndex::prepare(&unusual, 128, 512, 17).is_none());
    // Direct path retains legacy saturating float cast even on this input.
    assert_eq!(
        SplatFootprint::new(&unusual[0], 128.0, 512.0).min_x,
        usize::MAX
    );
}

#[test]
fn r105_splat_band_indexed_ewa_matches_direct_crossing_depth() {
    use crate::bands::split;

    // Dense eligible splats with cross terms, clipped footprints, repeated
    // centers, strict equality occlusion and equal-order color compositing.
    let mut splats = Vec::new();
    for i in 0..1024 {
        let x = (i % 32) as f32 * 4.0 - 1.0;
        let y = (i / 64) as f32 * 8.0 + 8.0;
        let mut s = screen(x, y, 3.0);
        s.rgba = if i % 2 == 0 {
            [1.0, 0.1, 0.0, 0.5]
        } else {
            [0.0, 0.25, 1.0, 0.25]
        };
        splats.push(s);
    }
    let index = SplatBandIndex::prepare(&splats, 128, 512, 17).unwrap();
    let mut direct_depth: Vec<f32> = (0..128 * 512)
        .map(|i| if i % 3 == 0 { 0.5 } else { 1.0 })
        .collect();
    let original_depth = direct_depth.clone();
    let mut indexed_depth = direct_depth.clone();
    let mut direct = vec![[0.0, 0.0, 0.0, 1.0]; 128 * 512];
    let mut indexed = direct.clone();
    for mut band in split(128, 512, 1, &mut direct_depth, &mut direct) {
        band.draw_splats(&splats);
    }
    for mut band in split(128, 512, 17, &mut indexed_depth, &mut indexed) {
        band.draw_indexed_splats(&splats, &index);
    }
    assert!(
        direct
            .iter()
            .zip(&indexed)
            .all(|(a, b)| a.map(f32::to_bits) == b.map(f32::to_bits))
    );
    assert_eq!(direct_depth, original_depth);
    assert_eq!(indexed_depth, original_depth);
    assert!(indexed.iter().any(|p| p[0] > 0.0 || p[2] > 0.0));
    assert!(
        indexed
            .iter()
            .zip(indexed_depth)
            .all(|(p, d)| d != 0.5 || *p == [0.0, 0.0, 0.0, 1.0])
    );
}
