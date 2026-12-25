//! Ephemeral R42 actual upstream writer integration probe.
//! Copy only into an isolated detached checkout for the explicitly authorized
//! hosted witness; do not add an environment-dependent test to normal suites.
use std::{
    env,
    fs::File,
    io::Read,
    path::{Path, PathBuf},
};

use tria_math::{Mat4, Vec3};
use tria_splats::{DecodedSpz, SplatCloud};

fn root() -> PathBuf {
    PathBuf::from(env::var_os("TRIA_R42_SPZ_DIR").expect("TRIA_R42_SPZ_DIR"))
}

fn bounded(relative: &str) -> Vec<u8> {
    let path = root().join(Path::new(relative));
    let mut bytes = Vec::new();
    File::open(path)
        .unwrap()
        .take(4097)
        .read_to_end(&mut bytes)
        .unwrap();
    assert!(bytes.len() <= 4096, "witness file too large");
    bytes
}

fn spz(mode: &str) -> DecodedSpz {
    SplatCloud::parse_spz_v3(&bounded(&format!("outputs/{mode}.spz")), 2).unwrap()
}

fn ply(filename: &str) -> SplatCloud {
    SplatCloud::parse_3dgs_ply(&bounded(&format!("fixtures/{filename}.ply")), 2).unwrap()
}

fn near(actual: f32, expected: f32) {
    let tolerance = 2e-6 * expected.abs().max(1.);
    assert!(
        actual.is_finite() && expected.is_finite() && (actual - expected).abs() <= tolerance,
        "actual {actual:?} expected {expected:?}"
    );
}

fn near_array<const N: usize>(actual: [f32; N], expected: [f32; N]) {
    for (a, e) in actual.into_iter().zip(expected) {
        near(a, e);
    }
}

fn sign_invariant_quat_error(actual: [f32; 4], expected: [f32; 4]) -> f32 {
    let norm = |sign: f32| {
        actual
            .iter()
            .zip(expected)
            .map(|(a, e)| (a - sign * e).powi(2))
            .sum::<f32>()
    };
    norm(1.).min(norm(-1.)).sqrt()
}

fn compare_cloud(actual: &SplatCloud, reference: &SplatCloud) {
    assert_eq!(actual.len(), 2);
    assert_eq!(reference.len(), 2);
    assert_eq!(actual.sh_degree(), 3);
    assert_eq!(reference.sh_degree(), 3);
    assert_eq!(actual.sh_rest(), reference.sh_rest());
    for (a, e) in actual.raw_records().into_iter().zip(reference.raw_records()) {
        assert_eq!(a.position, e.position);
        near_array(a.scale, e.scale);
        near(a.opacity, e.opacity);
        near_array(a.color, e.color);
        assert!(sign_invariant_quat_error(a.rotation_xyzw, e.rotation_xyzw) <= 2e-6);
    }
    for (a, e) in actual.splats().iter().zip(reference.splats()) {
        for (column_a, column_e) in a
            .covariance_3d()
            .cols
            .into_iter()
            .zip(e.covariance_3d().cols)
        {
            near_array(column_a, column_e);
        }
    }
}

#[test]
fn r42_pinned_spz_data_and_aa_metadata() {
    let aa = spz("v3-raw-aa");
    let noaa = spz("v3-raw-noaa");
    assert_eq!(aa.version(), 3);
    assert_eq!(noaa.version(), 3);
    assert!(aa.antialiased());
    assert!(!noaa.antialiased());
    let reference = ply("reference-raw");
    compare_cloud(aa.cloud(), &reference);
    compare_cloud(noaa.cloud(), &reference);
    assert_eq!(aa.cloud().splats(), noaa.cloud().splats());
    assert_eq!(aa.cloud().sh_rest(), noaa.cloud().sh_rest());
    assert_eq!(aa.cloud().bounds(), noaa.cloud().bounds());
    println!("R42_NATIVE_DATA count=2 degree=3 aa_metadata=0,1 all_streams=verified");
}

// Independent real-SH polynomial oracle for the two sparse authored rows.
// The coefficients below are the analytically quantized authored values, not
// values read from a decoded cloud. The input direction is camera -> splat.
fn expected_color(i: usize, dir: Vec3) -> [f32; 3] {
    let (x, y, z) = (f64::from(dir.x), f64::from(dir.y), f64::from(dir.z));
    let c1 = 0.488_602_511_902_919_9;
    let xx = x * x;
    let yy = y * y;
    let zz = z * z;
    let dc_bytes = [[139., 112., 154.], [105., 135., 124.]][i];
    let base = dc_bytes.map(|b| {
        0.5 + (1. / (4. * std::f64::consts::PI)).sqrt() * (b / 255. - 0.5) / 0.15
    });
    let delta = if i == 0 {
        [
            0.25 * c1 * z
                + 0.375 * 1.092_548_430_592_079_2 * x * y
                + 0.25 * 0.373_176_332_590_115_4 * z * (2. * zz - 3. * xx - 3. * yy),
            -0.1875 * (-c1 * y)
                - 0.25 * 0.315_391_565_252_520_05 * (2. * zz - xx - yy)
                + 0.125 * (-0.590_043_589_926_643_5) * y * (3. * xx - yy),
            0.125 * (-c1 * x)
                + 0.125 * (-1.092_548_430_592_079_2) * x * z
                - 0.375 * (-0.457_045_799_464_465_8) * x * (4. * zz - xx - yy),
        ]
    } else {
        [
            -0.125 * (-c1 * y)
                + 0.25 * (-1.092_548_430_592_079_2) * y * z
                + 0.125 * 1.445_305_721_320_277 * z * (xx - yy),
            0.375 * c1 * z
                + 0.375 * 0.546_274_215_296_039_6 * (xx - yy)
                - 0.25 * (-0.457_045_799_464_465_8) * y * (4. * zz - xx - yy),
            -0.1875 * (-c1 * x)
                - 0.375 * 1.092_548_430_592_079_2 * x * y
                + 0.375 * (-0.590_043_589_926_643_5) * x * (xx - 3. * yy),
        ]
    };
    // A single f64 -> f32 conversion for the independent final oracle.
    std::array::from_fn(|channel| (base[channel] + delta[channel]).max(0.) as f32)
}

#[test]
fn r42_pinned_spz_original_loss_and_directional_sh() {
    let aa = spz("v3-raw-aa");
    let original = ply("input");
    let cloud = aa.cloud();
    assert_eq!(cloud.len(), 2);
    assert_eq!(original.len(), 2);
    // Bound quantization loss; the exact wire comparison is a separate oracle.
    for (a, e) in cloud.raw_records().into_iter().zip(original.raw_records()) {
        for (x, y) in a.position.into_iter().zip(e.position) {
            assert!((x - y).abs() <= 0.5 / 4096. + 2e-7);
        }
        for (x, y) in a.scale.into_iter().zip(e.scale) {
            assert!((x.ln() - y.ln()).abs() <= 0.5 / 16. + 2e-6);
        }
        assert!((a.opacity - e.opacity).abs() <= 0.5 / 255. + 2e-6);
        for (x, y) in a.color[..3].iter().zip(&e.color[..3]) {
            assert!((x - y).abs() <= 0.282_094_8 * 0.5 / (0.15 * 255.) + 2e-6);
        }
        // For three quantized components error <= 0.5/(511*sqrt(2)),
        // reconstruct the omitted component magnitude >= 0.5. The combined
        // Euclidean error bound is < 0.003; account for f32 rounding.
        assert!(sign_invariant_quat_error(a.rotation_xyzw, e.rotation_xyzw) <= 0.0031);
    }
    for (a, e) in cloud
        .sh_rest()
        .unwrap()
        .iter()
        .zip(original.sh_rest().unwrap())
    {
        for (k, (ac, ec)) in a.iter().zip(e).enumerate() {
            let bucket = if k < 3 { 8. } else { 16. };
            for (x, y) in ac.iter().zip(ec) {
                assert!((x - y).abs() <= 0.5 * (bucket + 1.) / 128. + 2e-6);
            }
        }
    }
    println!("R42_NATIVE_LOSS original_quantization_bounds=verified");
    let s = 1. / 3.0_f32.sqrt();
    for direction in [Vec3::Z, -Vec3::Z, Vec3::new(s, s, s), Vec3::new(-s, s, s)] {
        for i in 0..2 {
            near_array(cloud.evaluate_color(i, direction), expected_color(i, direction));
        }
    }
    let red_forward = cloud.evaluate_color(0, Vec3::Z)[0];
    let red_backward = cloud.evaluate_color(0, -Vec3::Z)[0];
    assert!(red_forward - red_backward > 0.6);
    println!("R42_NATIVE_SH directions=4 all_channels=verified");
}

#[test]
fn r42_pinned_spz_projection_and_basis_control() {
    let raw = spz("v3-raw-aa");
    let rdf = spz("v3-rdf-aa");
    assert_eq!(rdf.version(), 3);
    assert!(rdf.antialiased());
    let raw_reference = ply("reference-raw");
    let rdf_reference = ply("reference-rdf");
    compare_cloud(raw.cloud(), &raw_reference);
    compare_cloud(rdf.cloud(), &rdf_reference);
    for (a, b) in raw.cloud().splats().iter().zip(rdf.cloud().splats()) {
        assert_eq!(b.position, Vec3::new(a.position.x, -a.position.y, -a.position.z));
        assert_ne!(b.position, a.position);
    }
    println!("R42_NATIVE_BASIS explicit_rdf=verified raw_unchanged=verified");
    let projection = Mat4::perspective_rh_zo(1.1, 96. / 80., 0.1, 20.).unwrap();
    for eye in [Vec3::Z * 4.5, -Vec3::Z * 4.5, Vec3::new(3., 2., 5.)] {
        let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
        for (cloud, reference) in [
            (raw.cloud(), &raw_reference),
            (rdf.cloud(), &rdf_reference),
        ] {
            let actual = cloud.project_and_sort(view, projection, 96, 80, 0.001);
            let expected = reference.project_and_sort(view, projection, 96, 80, 0.001);
            assert_eq!(actual.len(), 2);
            assert_eq!(expected.len(), 2);
            for (a, e) in actual.iter().zip(expected) {
                assert_eq!(a.source_index, e.source_index);
                near_array(a.ndc_pos, e.ndc_pos);
                near_array(a.conic, e.conic);
                near(a.radius_px, e.radius_px);
                near_array(a.rgba, e.rgba);
                assert!(a.radius_px > 0.);
            }
        }
    }
    println!("R42_NATIVE_PROJECT views=3 count=2 covariance=verified");
}

#[test]
fn r42_pinned_spz_version_and_budget_boundary() {
    assert_eq!(
        SplatCloud::parse_spz_v3(&bounded("outputs/v4-default.spz"), 2).err(),
        Some("spz gzip metadata exceeds safety limit or is malformed")
    );
    assert_eq!(
        SplatCloud::parse_spz_v3(&bounded("outputs/v3-raw-aa.spz"), 1).err(),
        Some("spz vertex count exceeds safety limit or is zero")
    );
    println!("R42_NATIVE_BOUNDARY default_v4=rejected count_limit1=rejected");
}
