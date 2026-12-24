//! Mipmap footprints cover the entire source, including odd edge texels.
use tria_render::{ColorSpace, Texture};

fn mip(texture: &Texture, level: u32) -> (u32, u32, Vec<u8>) {
    let (w, h, data) = texture.mip_level_data(level).unwrap();
    (w, h, data.to_vec())
}

#[test]
fn three_texels_contribute_to_the_only_mip_in_both_axes_and_encodings() {
    let data = vec![0, 0, 0, 255, 0, 0, 0, 128, 255, 255, 255, 0];
    let mut failures = Vec::new();
    for (w, h) in [(3, 1), (1, 3)] {
        for (color_space, expected) in [
            (ColorSpace::Linear, [85, 85, 85, 128]),
            (ColorSpace::Srgb, [156, 156, 156, 128]),
        ] {
            let tex = Texture::new(w, h, data.clone())
                .unwrap()
                .with_color_space(color_space)
                .with_mipmaps();
            assert_eq!(tex.mip_levels(), 2);
            assert_eq!(tex.rgba(), data);
            let actual = mip(&tex, 1);
            println!("{w}x{h} {color_space:?} mip={actual:?}, expected={expected:?}");
            if actual != (1, 1, expected.to_vec()) {
                failures.push((w, h, color_space));
            }
        }
    }
    assert!(failures.is_empty(), "lost edge contributions: {failures:?}");
}

#[test]
fn nonintegral_footprints_cover_the_odd_middle_and_edge_in_two_dimensions() {
    // The destination cells cover source rows [0,2.5] and [2.5,5],
    // all three columns. Blue is an indicator of the far row OR column.
    let texels: Vec<u8> = (0..5)
        .flat_map(|y| {
            (0..3).flat_map(move |x| {
                [
                    [0, 60, 240][x],
                    [0, 20, 100, 180, 240][y],
                    if x == 2 || y == 4 { 255 } else { 0 },
                    (x * 50 + y * 25) as u8,
                ]
            })
        })
        .collect();
    let texture = Texture::new(3, 5, texels.clone())
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_mipmaps();
    let (l1, l2) = (mip(&texture, 1), mip(&texture, 2));
    println!("3x5 linear: level1={l1:?}; level2={l2:?}");
    assert_eq!(l1, (1, 2, vec![100, 28, 85, 70, 100, 188, 153, 130]));
    assert_eq!(l2, (1, 1, vec![100, 108, 119, 100]));
    // Transposition preserves the per-footprint averages.
    let transposed: Vec<u8> = (0..3)
        .flat_map(|x| (0..5).map(move |y| (y * 3 + x) * 4))
        .flat_map(|i| texels[i..i + 4].iter().copied())
        .collect();
    let transposed = Texture::new(5, 3, transposed)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_mipmaps();
    assert_eq!(mip(&transposed, 1), (2, 1, l1.2));
    assert_eq!(mip(&transposed, 2), l2);
}

#[test]
fn even_nonuniform_srgb_and_linear_controls_keep_existing_two_by_two_bytes() {
    let rgba = vec![
        0, 0, 0, 0, 255, 255, 255, 255, 0, 0, 0, 128, 255, 255, 255, 128,
    ];
    for (space, bytes) in [
        (ColorSpace::Linear, [128, 128, 128, 128]),
        (ColorSpace::Srgb, [188, 188, 188, 128]),
    ] {
        for (w, h) in [(2, 2), (1, 4), (4, 1)] {
            let tex = Texture::new(w, h, rgba.clone())
                .unwrap()
                .with_color_space(space)
                .with_mipmaps();
            let last = mip(&tex, tex.mip_levels() - 1);
            assert_eq!(last, (1, 1, bytes.to_vec()), "{w}x{h} {space:?}");
        }
    }
}

#[test]
#[ignore = "explicit native release timing probe"]
fn mip_generation_workload() {
    use std::{hint::black_box, time::Instant};
    for (w, h) in [(1024, 1024), (1023, 1025), (513, 257)] {
        let mut state = 0x71C0_2E3D_u32;
        let rgba: Vec<u8> = (0..w * h * 4)
            .map(|_| {
                state ^= state << 13;
                state ^= state >> 17;
                state ^= state << 5;
                state as u8
            })
            .collect();
        let mut texture = Texture::new(w, h, rgba).unwrap();
        let mut measurements = Vec::new();
        for i in 0..13 {
            let start = Instant::now();
            texture.generate_mipmaps();
            black_box(texture.mip_level_data(texture.mip_levels() - 1));
            if i >= 2 {
                measurements.push(start.elapsed());
            }
        }
        measurements.sort_unstable();
        let mut hash = 0xcbf29ce484222325_u64;
        for level in 0..texture.mip_levels() {
            for &byte in texture.mip_level_data(level).unwrap().2 {
                hash = (hash ^ u64::from(byte)).wrapping_mul(0x100000001b3);
            }
        }
        println!(
            "mip_workload {w}x{h}: median_ns={} min_ns={} max_ns={} chain_fnv={hash:016x}",
            measurements[measurements.len() / 2].as_nanos(),
            measurements[0].as_nanos(),
            measurements.last().unwrap().as_nanos()
        );
    }
}

#[test]
fn small_mixed_size_pyramids_match_independent_linear_area_integration() {
    let mut state = 0xE123_89FE_u32;
    for h in 1..=11_u32 {
        for w in 1..=11_u32 {
            let data: Vec<u8> = (0..w * h * 4)
                .map(|_| {
                    state ^= state << 13;
                    state ^= state >> 17;
                    state ^= state << 5;
                    state as u8
                })
                .collect();
            let tex = Texture::new(w, h, data)
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_mipmaps();
            assert_eq!(tex.mip_levels(), tex.max_mip_levels());
            for level in 1..tex.mip_levels() {
                let (pw, ph, prev) = tex.mip_level_data(level - 1).unwrap();
                let (nw, nh, next) = tex.mip_level_data(level).unwrap();
                assert_eq!([nw, nh], [(pw / 2).max(1), (ph / 2).max(1)]);
                let cell_w = f64::from(pw) / f64::from(nw);
                let cell_h = f64::from(ph) / f64::from(nh);
                let area = cell_w * cell_h;
                for y in 0..nh {
                    for x in 0..nw {
                        let (x0, y0) = (f64::from(x) * cell_w, f64::from(y) * cell_h);
                        let (x1, y1) = (x0 + cell_w, y0 + cell_h);
                        let mut sum = [0.0_f64; 4];
                        // Independent (deliberately slow) whole-source intersection oracle.
                        for sy in 0..ph {
                            for sx in 0..pw {
                                let ox =
                                    (x1.min(f64::from(sx + 1)) - x0.max(f64::from(sx))).max(0.);
                                let oy =
                                    (y1.min(f64::from(sy + 1)) - y0.max(f64::from(sy))).max(0.);
                                for k in 0..4 {
                                    sum[k] += f64::from(prev[((sy * pw + sx) * 4) as usize + k])
                                        * ox
                                        * oy;
                                }
                            }
                        }
                        for k in 0..4 {
                            let expected = (sum[k] / area).round() as u8;
                            let actual = next[((y * nw + x) * 4) as usize + k];
                            // Independent f64 vs renderer f32 rounding can differ by one
                            // at half-byte boundaries. Named edge fixtures above are exact.
                            assert!(
                                actual.abs_diff(expected) <= 1,
                                "{w}x{h}, level={level}, ({x},{y}) channel={k}: {actual} vs {expected}"
                            );
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn cached_and_very_wide_uncached_footprints_keep_the_last_texel() {
    // 8193 -> 4096 cached columns; 8195 -> 4097 exceeds the bounded cache.
    // Use three rows so the cache is eligible. Only the last column is white.
    for w in [8193, 8195] {
        for h in [3, 5] {
            let rgba: Vec<u8> = (0..h)
                .flat_map(|_| {
                    (0..w).flat_map(|x| {
                        let value = if x == w - 1 { 255 } else { 0 };
                        [value; 4]
                    })
                })
                .collect();
            let texture = Texture::new(w, h, rgba)
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_mipmaps();
            let (nw, nh, data) = texture.mip_level_data(1).unwrap();
            assert_eq!((nw, nh), (w / 2, h / 2));
            for y in 0..nh {
                let end = ((y + 1) * nw * 4) as usize;
                assert_eq!(&data[end - 4..end], &[127; 4]);
                assert!(
                    data[end - (nw * 4) as usize..end - 4]
                        .iter()
                        .all(|&v| v == 0)
                );
            }
        }
    }
}
