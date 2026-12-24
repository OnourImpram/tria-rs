//! Strict standard 3DGS PLY shape, bounded admission and SH evaluation regressions.

use tria_math::Vec3;
use tria_splats::{SH_C0, SplatCloud};

fn fields(degree: u8) -> Vec<String> {
    let mut fields = [
        "x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2",
    ]
    .map(str::to_owned)
    .to_vec();
    fields.extend((0..3 * ((usize::from(degree) + 1).pow(2) - 1)).map(|i| format!("f_rest_{i}")));
    fields.extend(
        [
            "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3",
        ]
        .map(str::to_owned),
    );
    fields
}

fn row(degree: u8) -> Vec<f32> {
    let per_ch = (usize::from(degree) + 1).pow(2) - 1;
    let mut row = vec![0.; 9 + 3 * per_ch];
    if per_ch > 0 {
        row[10] = 0.3;
    }
    if per_ch >= 15 {
        row[20] = 0.1;
    }
    row.extend([
        (9.0_f32).ln(),
        (0.25_f32).ln(),
        (0.125_f32).ln(),
        (0.5_f32).ln(),
        core::f32::consts::FRAC_1_SQRT_2,
        0.,
        0.,
        core::f32::consts::FRAC_1_SQRT_2,
    ]);
    row
}

fn ply(fields: &[String], rows: &[Vec<f32>], count: usize, binary: bool) -> Vec<u8> {
    let format = if binary {
        "binary_little_endian"
    } else {
        "ascii"
    };
    let mut out = format!("ply\nformat {format} 1.0\nelement vertex {count}\n").into_bytes();
    for name in fields {
        out.extend(format!("property float {name}\n").as_bytes());
    }
    out.extend(b"end_header\n");
    for row in rows {
        if binary {
            for x in row {
                out.extend(x.to_le_bytes());
            }
        } else {
            out.extend(
                row.iter()
                    .map(f32::to_string)
                    .collect::<Vec<_>>()
                    .join(" ")
                    .as_bytes(),
            );
            out.push(b'\n');
        }
    }
    out
}

fn close(a: f32, b: f32) {
    assert!((a - b).abs() < 1e-6, "{a} != {b}");
}

#[test]
fn strict_binary_and_ascii_preserve_degree_0_1_3_and_named_order() {
    for degree in [0, 1, 3] {
        let names = fields(degree);
        let r = row(degree);
        let mut names_reordered = names.clone();
        names_reordered.reverse();
        let mut r_reordered = r.clone();
        r_reordered.reverse();
        let bin = SplatCloud::parse_3dgs_ply(&ply(&names, core::slice::from_ref(&r), 1, true), 1)
            .unwrap();
        let ascii = SplatCloud::parse_3dgs_ply(&ply(&names_reordered, &[r_reordered], 1, false), 1)
            .unwrap();
        assert_eq!(bin.len(), 1);
        assert_eq!(bin.sh_degree(), degree);
        assert_eq!(bin.splats(), ascii.splats());
        assert_eq!(bin.sh_rest(), ascii.sh_rest());
        assert_eq!(bin.bounds(), ascii.bounds());
        let s = bin.splats()[0];
        close(s.opacity, 0.9);
        close(s.scale.x, 0.25);
        close(s.scale.y, 0.125);
        close(s.scale.z, 0.5);
        // Rotation swaps local X/Y covariance variances.
        let cov = s.covariance_3d();
        close(cov.mul_vec3(Vec3::X).x, 0.125_f32.powi(2));
        close(cov.mul_vec3(Vec3::Y).y, 0.25_f32.powi(2));
        let delta = if degree == 0 { 0. } else { 0.488_602_5 * 0.3 }
            + if degree == 3 {
                2. * 0.373_176_34 * 0.1
            } else {
                0.
            };
        close(bin.evaluate_color(0, Vec3::Z)[0], 0.5 + delta);
        close(bin.evaluate_color(0, -Vec3::Z)[0], 0.5 - delta);
        close(bin.evaluate_color(0, Vec3::Z)[1], 0.5);
    }
}

#[test]
fn strict_degree_2_xy_is_even_under_antipodal_view() {
    let names = fields(2);
    let mut r = row(2);
    // Only the second-order xy basis, not a first- or third-order lobe.
    r[9..9 + 24].fill(0.);
    r[12] = 0.3;
    r[20] = 0.1;
    r[28] = -0.2;
    let cloud = SplatCloud::parse_3dgs_ply(&ply(&names, &[r], 1, true), 1).unwrap();
    assert_eq!(cloud.sh_degree(), 2);
    let d = Vec3::new(1., 1., 1.).try_normalize().unwrap();
    let opposite_x = Vec3::new(-1., 1., 1.).try_normalize().unwrap();
    let delta = 1.092_548_4 * 0.3 / 3.;
    close(cloud.evaluate_color(0, d)[0], 0.5 + delta);
    close(cloud.evaluate_color(0, opposite_x)[0], 0.5 - delta);
    close(cloud.evaluate_color(0, -d)[0], 0.5 + delta);
    close(cloud.evaluate_color(0, d)[1], 0.5 + 1.092_548_4 * 0.1 / 3.);
    close(cloud.evaluate_color(0, d)[2], 0.5 - 1.092_548_4 * 0.2 / 3.);
}

#[test]
fn strict_higher_sh_is_summed_before_clamping_dc() {
    let names = fields(1);
    let mut r = row(1);
    r[6] = -3.;
    r[10] = 1.;
    let bytes = ply(&names, &[r], 1, true);
    let cloud = SplatCloud::parse_3dgs_ply(&bytes, 1).unwrap();
    let expected = (0.5 - 3. * SH_C0 + 0.488_602_5).max(0.);
    assert!(expected > 0.);
    close(cloud.evaluate_color(0, Vec3::Z)[0], expected);
    close(cloud.evaluate_color(0, -Vec3::Z)[0], 0.);
    let old = SplatCloud::parse_ply(&bytes, 1).unwrap();
    assert!(old.evaluate_color(0, Vec3::Z)[0] > expected + 0.3);
}

#[test]
fn strict_saturated_opacity_logits_are_valid_and_invalid_records_fail_whole_cloud() {
    let names = fields(1);
    let op = names.iter().position(|name| name == "opacity").unwrap();
    let mut transparent = row(1);
    transparent[op] = f32::NEG_INFINITY;
    let mut opaque = row(1);
    opaque[op] = f32::INFINITY;
    for binary in [true, false] {
        let bytes = ply(&names, &[transparent.clone(), opaque.clone()], 2, binary);
        let cloud = SplatCloud::parse_3dgs_ply(&bytes, 2).unwrap();
        assert_eq!(cloud.splats()[0].opacity, 0.);
        assert_eq!(cloud.splats()[1].opacity, 1.);
        for index in [0, 6, 9, op, op + 1, op + 4] {
            let mut bad = opaque.clone();
            bad[index] = f32::NAN;
            assert!(
                SplatCloud::parse_3dgs_ply(&ply(&names, &[transparent.clone(), bad], 2, binary), 2)
                    .is_err()
            );
        }
        let mut bad = opaque.clone();
        bad[op + 4..op + 8].fill(0.);
        assert!(SplatCloud::parse_3dgs_ply(&ply(&names, &[bad], 1, binary), 1).is_err());
        let mut bad = opaque.clone();
        bad[op + 1] = f32::INFINITY;
        assert!(SplatCloud::parse_3dgs_ply(&ply(&names, &[bad], 1, binary), 1).is_err());
    }
}

#[test]
fn strict_finite_but_overflowing_sh_rejects_before_loading() {
    let names = fields(3);
    let mut r = row(3);
    for i in [10, 14, 20] {
        r[i] = f32::MAX;
    }
    assert_eq!(
        SplatCloud::parse_3dgs_ply(&ply(&names, &[r], 1, true), 1).unwrap_err(),
        "3dgs SH magnitude exceeds finite evaluation"
    );
}

#[test]
fn strict_schema_and_declared_budgets_fail_before_allocating_or_returning_partial_data() {
    let names = fields(1);
    let r = row(1);
    let bytes = ply(&names, core::slice::from_ref(&r), 1, true);
    assert!(SplatCloud::parse_3dgs_ply(&bytes, 0).is_err());
    assert!(SplatCloud::parse_3dgs_ply(&bytes, SplatCloud::DEFAULT_MAX_SPLATS + 1).is_err());
    for truncated in [0, 16, bytes.len() - 1] {
        assert!(SplatCloud::parse_3dgs_ply(&bytes[..truncated], 1).is_err());
    }
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert!(SplatCloud::parse_3dgs_ply(&trailing, 1).is_err());
    assert!(
        SplatCloud::parse_3dgs_ply(&ply(&names, core::slice::from_ref(&r), 2, true), 2).is_err()
    );
    let huge = ply(&names, &[], SplatCloud::DEFAULT_MAX_SPLATS, true);
    assert_eq!(
        SplatCloud::parse_3dgs_ply(&huge, SplatCloud::DEFAULT_MAX_SPLATS).unwrap_err(),
        "3dgs decoded size exceeds safety limit"
    );
    let mut duplicate = names.clone();
    duplicate[10] = duplicate[9].clone();
    assert!(
        SplatCloud::parse_3dgs_ply(&ply(&duplicate, core::slice::from_ref(&r), 1, true), 1)
            .is_err()
    );
    let mut gapped = names.clone();
    gapped[17] = "f_rest_12".into();
    assert!(
        SplatCloud::parse_3dgs_ply(&ply(&gapped, core::slice::from_ref(&r), 1, true), 1).is_err()
    );
    let mut missing = names.clone();
    missing[6] = "unused".into();
    assert!(
        SplatCloud::parse_3dgs_ply(&ply(&missing, core::slice::from_ref(&r), 1, true), 1).is_err()
    );
    assert!(SplatCloud::parse_3dgs_ply(&ply(&fields(4), &[row(4)], 1, true), 1).is_err());
    // Malformed ASCII tokens must not silently shift subsequent numeric fields.
    let ascii = String::from_utf8(ply(&names, &[r], 1, false)).unwrap();
    let (header, body) = ascii.split_once("end_header\n").unwrap();
    let mut tokens = body.split_whitespace().collect::<Vec<_>>();
    tokens[0] = "bad";
    let invalid = format!("{header}end_header\n{}\n", tokens.join(" "));
    assert!(SplatCloud::parse_3dgs_ply(invalid.as_bytes(), 1).is_err());
    let empty = SplatCloud::parse_3dgs_ply(&ply(&names, &[], 0, true), 0).unwrap();
    assert!(empty.is_empty() && empty.bounds().is_none());
    // Keep the positional point-cloud fallback in the historical parser.
    let legacy = b"ply\nformat ascii 1.0\nelement vertex 1\nend_header\n0 0 0 255 0 0\n";
    assert_eq!(SplatCloud::parse_ply(legacy, 1).unwrap().len(), 1);
    assert!(SplatCloud::parse_3dgs_ply(legacy, 1).is_err());
}
