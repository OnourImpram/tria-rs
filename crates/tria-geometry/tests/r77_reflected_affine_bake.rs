//! Retained admission and independently specified orientation for wide
//! finite orthogonal affine bases. No new API, geometry reconstruction,
//! or morphed-normal claim.
use tria_geometry::{MeshData, MeshError, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};

const SMALL: f32 = f32::from_bits((127 - 50) << 23);
const THIN: f32 = f32::from_bits((127 - 75) << 23);
const LARGE: f32 = f32::from_bits((127 + 65) << 23);
const HANDS: [f32; 3] = [1.0, -1.0, 1.0];

#[derive(Clone, Copy)]
struct Basis {
    name: &'static str,
    columns: [[f32; 3]; 3],
}

const BASES: [Basis; 4] = [
    Basis {
        name: "ordinary",
        columns: [[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
    },
    Basis {
        name: "tiny-uniform",
        columns: [[-SMALL, 0.0, 0.0], [0.0, SMALL, 0.0], [0.0, 0.0, SMALL]],
    },
    Basis {
        name: "anisotropic",
        columns: [[-THIN, 0.0, 0.0], [0.0, THIN, 0.0], [0.0, 0.0, 1.0]],
    },
    Basis {
        name: "dense",
        columns: [
            [-LARGE, -LARGE, -LARGE],
            [LARGE, LARGE, -2.0 * LARGE],
            [-LARGE, LARGE, 0.0],
        ],
    },
];

fn words<const N: usize>(rows: &[[f32; N]]) -> String {
    rows.iter()
        .flatten()
        .map(|v| format!("{:08x}", v.to_bits()))
        .collect::<Vec<_>>()
        .join(",")
}

fn canonical_positions(rows: [[f32; 3]; 3]) -> [[f32; 3]; 3] {
    rows.map(|p| p.map(|v| if v == 0.0 { 0.0 } else { v }))
}

fn unit(v: [f32; 3]) -> [f64; 3] {
    let v = v.map(f64::from);
    let len = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt();
    v.map(|c| c / len)
}

fn assert_direction(actual: [f32; 3], expected_axis: [f32; 3]) {
    let expected = unit(expected_axis);
    for (x, y) in actual.iter().zip(expected) {
        assert!(x.is_finite() && (f64::from(*x) - y).abs() <= 2.0e-6);
    }
    let [x, y, z] = actual.map(f64::from);
    assert!((x * x + y * y + z * z - 1.0).abs() <= 4.0e-6);
}

fn minmax(points: [[f32; 3]; 3]) -> ([f32; 3], [f32; 3]) {
    let min = std::array::from_fn(|i| points[0][i].min(points[1][i]).min(points[2][i]));
    let max = std::array::from_fn(|i| points[0][i].max(points[1][i]).max(points[2][i]));
    (min, max)
}

fn source(topology: Topology, indices: Vec<u32>, morph: bool) -> MeshData {
    let mut src = MeshData::from_vertices_with_topology(
        [Vec3::ZERO, Vec3::X, Vec3::Y]
            .into_iter()
            .zip([[-0.0, 0.0], [1.0, -0.0], [0.0, 1.0]])
            .map(|(position, uv)| Vertex {
                position,
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        indices,
        topology,
    )
    .unwrap();
    src.set_tangents(Some(HANDS.map(|h| [1.0, 0.0, 0.0, h]).to_vec()))
        .unwrap();
    src.set_uv1(Some(vec![[0.0, -0.0], [0.5, 0.0], [0.0, 0.5]]))
        .unwrap();
    src.set_source_uv0(Some(vec![[-0.0, 0.0], [0.25, 0.0], [0.0, 0.25]]))
        .unwrap();
    src.set_colors(Some(vec![
        [1.0, 0.0, 0.0, 1.0],
        [0.0, 1.0, 0.0, 0.5],
        [0.0, 0.0, 1.0, 1.0],
    ]))
    .unwrap();
    if morph {
        src.set_morph_targets(vec![
            MorphTarget {
                name: Some("offset".into()),
                position_deltas: vec![[0.5, 0.0, 0.0], [0.0, 0.25, 0.0], [0.0, 0.0, 0.125]],
                ..Default::default()
            },
            MorphTarget {
                name: Some("empty".into()),
                ..Default::default()
            },
        ])
        .unwrap();
    }
    src
}

fn outward(mesh: &MeshData) -> bool {
    let positions = mesh
        .indices()
        .iter()
        .map(|&i| {
            mesh.vertices()[i as usize]
                .position
                .to_array()
                .map(f64::from)
        })
        .collect::<Vec<_>>();
    let a: [f64; 3] = std::array::from_fn(|i| positions[1][i] - positions[0][i]);
    let b: [f64; 3] = std::array::from_fn(|i| positions[2][i] - positions[0][i]);
    let c = [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ];
    let n = mesh.vertices()[mesh.indices()[0] as usize]
        .normal
        .to_array()
        .map(f64::from);
    let d = c[0] * n[0] + c[1] * n[1] + c[2] * n[2];
    assert!(d.is_finite() && d != 0.0);
    d > 0.0
}

fn observe(basis: Basis, reflected: bool) -> bool {
    let [mut a, b, c] = basis.columns;
    if !reflected {
        a = a.map(|x| -x);
    }
    let t = c.map(|x| x * 0.25);
    let matrix = Mat4::from_cols([
        a[0], a[1], a[2], 0.0, b[0], b[1], b[2], 0.0, c[0], c[1], c[2], 0.0, t[0], t[1], t[2], 1.0,
    ]);
    // Independent literal basis-coordinate transforms, not the product
    // matrix operation: the three vertices are 0, X, Y.
    let expected_positions = [
        t,
        std::array::from_fn(|i| t[i] + a[i]),
        std::array::from_fn(|i| t[i] + b[i]),
    ];
    let expected_deltas = [
        a.map(|x| x * 0.5),
        b.map(|x| x * 0.25),
        c.map(|x| x * 0.125),
    ];
    let expected_hands = HANDS
        .map(|h| if reflected { -h } else { h })
        .map(f32::to_bits);
    let mut good = true;
    for morph in [false, true] {
        for (topology, label, indices) in [
            (Topology::TriangleList, "triangle", vec![0, 1, 2]),
            (Topology::LineList, "line", vec![2, 0, 1, 2]),
            (Topology::PointList, "point", vec![2, 0, 1, 0]),
        ] {
            let src = source(topology, indices.clone(), morph);
            let before = src.clone();
            // Both operations must admit these finite, invertible matrices.
            let out = if morph {
                src.transformed_with_position_morphs(matrix)
            } else {
                src.transformed(matrix)
            }
            .unwrap();
            out.validate().unwrap();
            assert_eq!(src, before);
            assert_eq!(out.topology(), topology);
            let positions: [[f32; 3]; 3] =
                std::array::from_fn(|i| out.vertices()[i].position.to_array());
            assert_eq!(positions, expected_positions);
            let (lo, hi) = minmax(expected_positions);
            let bounds = out.bounds().unwrap();
            assert_eq!(bounds.min().to_array(), lo);
            assert_eq!(bounds.max().to_array(), hi);
            for (j, v) in out.vertices().iter().enumerate() {
                assert_eq!(
                    v.uv.map(f32::to_bits),
                    src.vertices()[j].uv.map(f32::to_bits)
                );
                assert_direction(v.normal.to_array(), c);
                assert_eq!(
                    v.normal.to_array().map(f32::to_bits),
                    out.vertices()[0].normal.to_array().map(f32::to_bits)
                );
            }
            let tangents = out.tangents().unwrap();
            assert_eq!(tangents.len(), 3);
            let tangent_dir = |t: &[f32; 4]| [t[0], t[1], t[2]];
            for tangent in tangents {
                assert_direction(tangent_dir(tangent), a);
                assert_eq!(
                    tangent_dir(tangent).map(f32::to_bits),
                    tangent_dir(&tangents[0]).map(f32::to_bits)
                );
            }
            assert_eq!(words(out.uv1().unwrap()), words(src.uv1().unwrap()));
            assert_eq!(
                words(out.source_uv0().unwrap()),
                words(src.source_uv0().unwrap())
            );
            assert_eq!(words(out.colors().unwrap()), words(src.colors().unwrap()));
            assert_eq!(out.joints(), None);
            assert_eq!(out.weights(), None);
            let delta_words = if morph {
                let targets = out.morph_targets();
                assert_eq!(targets.len(), 2);
                assert_eq!(targets[0].name.as_deref(), Some("offset"));
                assert_eq!(targets[0].position_deltas, expected_deltas);
                assert!(
                    targets[0].normal_deltas.is_empty() && targets[0].tangent_deltas.is_empty()
                );
                assert_eq!(targets[1], src.morph_targets()[1]);
                let deltas: [[f32; 3]; 3] = std::array::from_fn(|i| targets[0].position_deltas[i]);
                let (dl, dh) = minmax(expected_deltas);
                let weights = [0.5, -1.0];
                let posed = out.morphed_bounds(&weights).unwrap();
                assert_eq!(
                    posed.min().to_array(),
                    std::array::from_fn(|i| lo[i] + dl[i] * 0.5)
                );
                assert_eq!(
                    posed.max().to_array(),
                    std::array::from_fn(|i| hi[i] + dh[i] * 0.5)
                );
                words(&canonical_positions(deltas))
            } else {
                assert!(out.morph_targets().is_empty());
                "none".into()
            };
            let mut expected_indices = indices;
            if reflected && topology == Topology::TriangleList {
                expected_indices.swap(1, 2);
            }
            let actual_hands: [u32; 3] = std::array::from_fn(|i| tangents[i][3].to_bits());
            let facing = if topology == Topology::TriangleList {
                if outward(&out) {
                    "positive"
                } else {
                    "negative"
                }
            } else {
                "na"
            };
            let pass = out.indices() == expected_indices
                && actual_hands == expected_hands
                && (topology != Topology::TriangleList || facing == "positive");
            good &= pass;
            let actual_indices = out
                .indices()
                .iter()
                .map(u32::to_string)
                .collect::<Vec<_>>()
                .join(",");
            println!(
                "R77_AFFINE_BAKE case={} reflected={} api={} topology={} indices={} hands={} facing={} pos={} delta={} normal={} tangent={} fields_exact=1 orientation={}",
                basis.name,
                reflected,
                if morph { "morph" } else { "base" },
                label,
                actual_indices,
                words(&[[tangents[0][3], tangents[1][3], tangents[2][3]]]),
                facing,
                words(&canonical_positions(positions)),
                delta_words,
                words(&[out.vertices()[0].normal.to_array()]),
                words(&[tangent_dir(&tangents[0])]),
                u8::from(pass),
            );
        }
    }
    good
}

fn invalid_controls() {
    for morph in [false, true] {
        let src = source(Topology::TriangleList, vec![0, 1, 2], morph);
        let before = src.clone();
        let mut projective = Mat4::IDENTITY;
        projective.elements[3] = 0.125;
        let mut nonfinite = Mat4::IDENTITY;
        nonfinite.elements[12] = f32::INFINITY;
        for (name, matrix) in [
            ("singular", Mat4::from_scale(Vec3::new(0.0, 1.0, 1.0))),
            ("projective", projective),
            ("nonfinite", nonfinite),
        ] {
            let result = if morph {
                src.transformed_with_position_morphs(matrix)
            } else {
                src.transformed(matrix)
            };
            assert_eq!(result, Err(MeshError::InvalidPrimitive));
            assert_eq!(src, before);
            println!(
                "R77_AFFINE_REJECT case={name} api={} atomic=1",
                if morph { "morph" } else { "base" }
            );
        }
    }
}

#[test]
fn r77_healthy_ordinary_and_positive_extreme_bakes() {
    let mut all = observe(BASES[0], true);
    for basis in BASES {
        all &= observe(basis, false);
    }
    invalid_controls();
    assert!(all, "R77_HEALTHY_ORIENTATION");
    println!("R77_AFFINE_TERMINAL case=healthy rows=30 rejects=6 orientation=1");
}

fn desired(basis: Basis) {
    let all = observe(basis, true);
    println!(
        "R77_AFFINE_TERMINAL case={} rows=6 rejects=0 orientation={}",
        basis.name,
        u8::from(all)
    );
    // All other data/attributes and source checks already succeeded; one
    // combined assertion exposes only the winding/handedness failure.
    assert!(
        all,
        "R77_EXPECTED_REFLECTION_ORIENTATION case={}",
        basis.name
    );
}

#[test]
fn r77_tiny_uniform_reflection_preserves_outward_orientation() {
    desired(BASES[1]);
}

#[test]
fn r77_anisotropic_reflection_preserves_outward_orientation() {
    desired(BASES[2]);
}

#[test]
fn r77_dense_reflection_preserves_outward_orientation() {
    desired(BASES[3]);
}
