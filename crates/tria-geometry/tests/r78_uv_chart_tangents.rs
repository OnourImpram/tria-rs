//! Independent, represented indexed triangle UV-chart tangents. Only unit
//! +Z authored normals and deliberately finite, well-conditioned dyadic charts.
//! No vertex welding, tangent splitting, pose, or MikkTSpace conformance claim.
use tria_geometry::{MeshData, MeshError, Vertex, compute_tangents};
use tria_math::{Vec3, Vec4};

const SMALL: f32 = f32::from_bits((127 - 14) << 23);
const BIG: f32 = f32::from_bits((127 + 70) << 23);
const THIN: f32 = f32::from_bits((127 - 40) << 23);
const LONG: f32 = f32::from_bits((127 + 10) << 23);
const PX: [u32; 4] = [0x3f800000, 0, 0, 0x3f800000];
const MX: [u32; 4] = [0x3f800000, 0, 0, 0xbf800000];
const MY: [u32; 4] = [0, 0x3f800000, 0, 0xbf800000];
const PY: [u32; 4] = [0, 0x3f800000, 0, 0x3f800000];
const FALLBACK: [u32; 4] = [0xbf800000, 0, 0, 0x3f800000];
// Shared vertex: independently solve the two chart derivatives, (3, 0, 0)
// + (0, 4, 0), then divide by 5; cross(Z, (3,4,0))·(-1,1,0)=7.
const MIXED: [u32; 4] = [0x3f19999a, 0x3f4ccccd, 0, 0x3f800000];

fn vertices(positions: &[Vec3], uvs: &[[f32; 2]]) -> Vec<Vertex> {
    assert_eq!(positions.len(), uvs.len());
    positions
        .iter()
        .zip(uvs)
        .map(|(&position, &uv)| Vertex {
            position,
            normal: Vec3::Z,
            uv,
        })
        .collect()
}

fn mesh(positions: &[Vec3], uvs: &[[f32; 2]], indices: &[u32]) -> MeshData {
    let count = positions.len();
    MeshData::from_vertices(vertices(positions, uvs), indices.to_vec())
        .unwrap()
        .with_tangents(vec![[0.0, 1.0, 0.0, -1.0]; count])
        .unwrap()
        .with_uv1(vec![[0.25, 0.75]; count])
        .unwrap()
        .with_colors(vec![[0.125, 0.25, 0.5, 1.0]; count])
        .unwrap()
}

fn triangle(uvs: [[f32; 2]; 3]) -> MeshData {
    mesh(&[Vec3::ZERO, Vec3::X, Vec3::Y], &uvs, &[0, 1, 2])
}

fn quad(scale: f32) -> MeshData {
    mesh(
        &[Vec3::ZERO, Vec3::X, Vec3::X + Vec3::Y, Vec3::Y],
        &[[0.0, 0.0], [scale, 0.0], [scale, scale], [0.0, scale]],
        &[0, 1, 2, 0, 2, 3],
    )
}

fn raw_words(t: Vec4) -> [u32; 4] {
    [t.x, t.y, t.z, t.w].map(f32::to_bits)
}

fn canonical_words(raw: [u32; 4]) -> [u32; 4] {
    raw.map(|word| if word == 0x80000000 { 0 } else { word })
}

fn hex_words(words: impl IntoIterator<Item = u32>) -> String {
    let text = words
        .into_iter()
        .map(|word| format!("{word:08x}"))
        .collect::<Vec<_>>()
        .join(",");
    if text.is_empty() { "-".into() } else { text }
}

fn check_case(case: &str, source: &MeshData, expected: &[[u32; 4]], exact_raw: bool) {
    let before = source.clone();
    let result = compute_tangents(source);
    assert_eq!(source, &before, "source and authored streams are immutable");
    assert_eq!(result.len(), source.vertices().len());
    assert_eq!(result.len(), expected.len());
    for (v, t) in source.vertices().iter().zip(&result) {
        // Validate the full returned frame BEFORE any intended direction/hand
        // assertion; even the old fallback must be finite and orthonormal.
        let [x, y, z] = t.truncate().to_array().map(f64::from);
        let [nx, ny, nz] = v.normal.to_array().map(f64::from);
        assert!(t.is_finite() && (t.w == 1.0 || t.w == -1.0));
        assert!((x * x + y * y + z * z - 1.0).abs() <= 2.0e-7);
        assert!((nx * x + ny * y + nz * z).abs() <= 1.0e-7);
    }
    let positions = hex_words(
        source
            .vertices()
            .iter()
            .flat_map(|v| v.position.to_array().map(f32::to_bits)),
    );
    let normals = hex_words(
        source
            .vertices()
            .iter()
            .flat_map(|v| v.normal.to_array().map(f32::to_bits)),
    );
    let uvs = hex_words(
        source
            .vertices()
            .iter()
            .flat_map(|v| v.uv.map(f32::to_bits)),
    );
    let indices = hex_words(source.indices().iter().copied());
    println!(
        "R78_TANGENT_INPUT case={case} positions={positions} normals={normals} uv={uvs} indices={indices}"
    );
    let mut observed = Vec::with_capacity(result.len());
    for (i, (&t, &want)) in result.iter().zip(expected).enumerate() {
        let raw = raw_words(t);
        let canonical = canonical_words(raw);
        println!(
            "R78_TANGENT_ROW case={case} vertex={i} raw={} canonical={} expected={}",
            hex_words(raw),
            hex_words(canonical),
            hex_words(want)
        );
        observed.push(if exact_raw { raw } else { canonical });
    }
    println!(
        "R78_TANGENT_COMPLETE case={case} vertices={} triangles={} source_unchanged=true frame_checked=true",
        result.len(),
        source.triangle_count()
    );
    assert_eq!(
        observed.as_slice(),
        expected,
        "R78 tangent chart direction/hand: {case}"
    );
}

fn deny(name: &str, result: Result<MeshData, MeshError>, error: MeshError) {
    assert_eq!(result, Err(error));
    println!("R78_TANGENT_DENIAL case={name} error={error:?}");
}

#[test]
fn r78_prior_ordinary_charts_and_legacy_fallbacks() {
    check_case(
        "ordinary",
        &triangle([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]),
        &[PX; 3],
        true,
    );
    check_case(
        "ordinary-mirrored",
        &triangle([[0.0, 0.0], [1.0, 0.0], [0.0, -1.0]]),
        &[MX; 3],
        true,
    );
    check_case(
        "ordinary-swapped",
        &triangle([[0.0, 0.0], [0.0, 1.0], [1.0, 0.0]]),
        &[MY; 3],
        true,
    );
    check_case("ordinary-quad", &quad(1.0), &[PX; 4], true);
    check_case("zero-uv", &triangle([[0.0, 0.0]; 3]), &[FALLBACK; 3], true);
    check_case(
        "no-triangles",
        &mesh(
            &[Vec3::ZERO, Vec3::X, Vec3::Y],
            &[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]],
            &[],
        ),
        &[FALLBACK; 3],
        true,
    );
    check_case(
        "unused-vertex",
        &mesh(
            &[Vec3::ZERO, Vec3::X, Vec3::Y, Vec3::new(8.0, 8.0, 8.0)],
            &[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.5, 0.5]],
            &[0, 1, 2],
        ),
        &[PX, PX, PX, FALLBACK],
        true,
    );
    check_case("empty", &mesh(&[], &[], &[]), &[], true);

    let valid = vertices(
        &[Vec3::ZERO, Vec3::X, Vec3::Y],
        &[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]],
    );
    let mut bad = valid.clone();
    bad[0].position.x = f32::INFINITY;
    deny(
        "nonfinite-position",
        MeshData::from_vertices(bad, vec![0, 1, 2]),
        MeshError::NonFiniteVertex,
    );
    let mut bad = valid.clone();
    bad[1].normal.y = f32::NAN;
    deny(
        "nonfinite-normal",
        MeshData::from_vertices(bad, vec![0, 1, 2]),
        MeshError::NonFiniteVertex,
    );
    let mut bad = valid.clone();
    bad[2].uv[0] = f32::INFINITY;
    deny(
        "nonfinite-uv",
        MeshData::from_vertices(bad, vec![0, 1, 2]),
        MeshError::NonFiniteVertex,
    );
    let mut bad = valid.clone();
    bad.push(Vertex {
        position: Vec3::ZERO,
        normal: Vec3::Z,
        uv: [f32::NAN, 0.0],
    });
    deny(
        "nonfinite-unused-uv",
        MeshData::from_vertices(bad, vec![0, 1, 2]),
        MeshError::NonFiniteVertex,
    );
    deny(
        "index-count",
        MeshData::from_vertices(valid.clone(), vec![0, 1]),
        MeshError::NonTriangularIndexCount,
    );
    deny(
        "index-range",
        MeshData::from_vertices(valid, vec![0, 1, 3]),
        MeshError::IndexOutOfBounds,
    );
}

#[test]
fn r78_desired_atlas_positive() {
    check_case(
        "atlas-positive",
        &triangle([[0.0, 0.0], [SMALL, 0.0], [0.0, SMALL]]),
        &[PX; 3],
        false,
    );
}

#[test]
fn r78_desired_atlas_mirrored() {
    check_case(
        "atlas-mirrored",
        &triangle([[0.0, 0.0], [SMALL, 0.0], [0.0, -SMALL]]),
        &[MX; 3],
        false,
    );
}

#[test]
fn r78_desired_atlas_swapped() {
    check_case(
        "atlas-swapped",
        &triangle([[0.0, 0.0], [0.0, SMALL], [SMALL, 0.0]]),
        &[MY; 3],
        false,
    );
}

#[test]
fn r78_desired_large_uv_positive() {
    check_case(
        "large-uv-positive",
        &triangle([[0.0, 0.0], [BIG, 0.0], [0.0, BIG]]),
        &[PX; 3],
        false,
    );
}

#[test]
fn r78_desired_large_uv_mirrored() {
    check_case(
        "large-uv-mirrored",
        &triangle([[0.0, 0.0], [BIG, 0.0], [0.0, -BIG]]),
        &[MX; 3],
        false,
    );
}

#[test]
fn r78_desired_anisotropic_uv() {
    check_case(
        "anisotropic-uv",
        &triangle([[0.0, 0.0], [THIN, 0.0], [0.0, LONG]]),
        &[PX; 3],
        false,
    );
}

#[test]
fn r78_desired_offset_atlas_mirrored() {
    check_case(
        "offset-atlas-mirrored",
        &triangle([[0.5, 0.625], [0.5 + SMALL, 0.625], [0.5, 0.625 - SMALL]]),
        &[MX; 3],
        false,
    );
}

#[test]
fn r78_desired_shared_atlas_quad() {
    check_case("shared-atlas-quad", &quad(SMALL), &[PX; 4], false);
}

#[test]
fn r78_desired_mixed_incident_charts() {
    check_case(
        "mixed-incident-charts",
        &mesh(
            &[
                Vec3::ZERO,
                Vec3::X * 3.0,
                Vec3::Y,
                Vec3::Y * (4.0 * SMALL),
                Vec3::X * (-SMALL),
            ],
            &[
                [0.0, 0.0],
                [1.0, 0.0],
                [0.0, 1.0],
                [SMALL, 0.0],
                [0.0, SMALL],
            ],
            &[0, 1, 2, 0, 3, 4],
        ),
        &[MIXED, PX, PX, PY, PY],
        false,
    );
}
