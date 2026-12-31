//! Frozen R101 ordinary PLY homogeneous unsigned-short face RGB(A) admission.
use tria_geometry::{
    MeshData, MeshFileError, PlyImportLimits, Topology, parse_ply, parse_ply_with_limits,
};
use tria_math::Vec3;

const POS: [[f32; 3]; 5] = [
    [0., -0.625, 0.],
    [0., 0.625, 0.],
    [-0.75, 0., 0.],
    [0.75, 0., 0.],
    [0.9375, 0.9375, 0.],
];
const FACES: [[i32; 3]; 3] = [[0, 1, 2], [0, 3, 1], [0, 3, 1]];
const PLAIN_IDS: [u32; 9] = [0, 1, 2, 0, 3, 1, 0, 3, 1];
const SEAM_IDS: [u32; 9] = [0, 1, 2, 5, 3, 6, 5, 3, 6];
const WIDE: [[u16; 4]; 3] = [
    [65535, 1024, 32768, 65535],
    [12345, 40001, 65535, 4097],
    [12345, 40001, 65535, 4097],
];
const BYTE: [[u16; 4]; 3] = [[255, 4, 127, 255], [48, 156, 255, 16], [48, 156, 255, 16]];
const XYZ: &str = "property float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\n";
const INDEX: &str = "property list uchar int vertex_indices\n";
const WIDE_RGB: &str = "property uint16 blue\nproperty ushort red\nproperty ushort green\n";
const WIDE_RGBA: &str =
    "property uint16 blue\nproperty ushort red\nproperty uint16 alpha\nproperty ushort green\n";
const BYTE_RGB: &str = "property uint8 blue\nproperty uchar red\nproperty uchar green\n";
const BYTE_RGBA: &str =
    "property uint8 blue\nproperty uchar red\nproperty uint8 alpha\nproperty uchar green\n";
const UNSIGNED_SHORT_ERROR: &str =
    "PLY face color must be an integer of its declared unsigned-short type";
const DUPLICATE_RGB: &str = "PLY face color needs one scalar ushort red, green and blue";
const DUPLICATE_ALPHA: &str = "PLY face color needs at most one scalar ushort alpha";

#[derive(Clone, Copy)]
enum Depth {
    Byte,
    Short,
}
impl Depth {
    fn full(self) -> u16 {
        match self {
            Self::Byte => 255,
            Self::Short => 65535,
        }
    }
    fn rows(self) -> [[u16; 4]; 3] {
        match self {
            Self::Byte => BYTE,
            Self::Short => WIDE,
        }
    }
    fn schema(self, alpha: bool) -> &'static str {
        match (self, alpha) {
            (Self::Byte, false) => BYTE_RGB,
            (Self::Byte, true) => BYTE_RGBA,
            (Self::Short, false) => WIDE_RGB,
            (Self::Short, true) => WIDE_RGBA,
        }
    }
}

fn vertex_rows() -> String {
    POS.into_iter()
        .map(|[x, y, z]| format!("{x} {y} {z} 0 0 1\n"))
        .collect()
}
fn plain() -> Vec<u8> {
    let rows: String = FACES
        .into_iter()
        .map(|[a, b, c]| format!("3 {a} {b} {c}\n"))
        .collect();
    format!(
        "ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}element face 3\n{INDEX}end_header\n{}{rows}",
        vertex_rows()
    )
    .into_bytes()
}

fn fixture(encoding: &str, color_first: bool, alpha: bool, depth: Depth) -> Vec<u8> {
    let schema = depth.schema(alpha);
    let face = if color_first {
        format!("{schema}{INDEX}")
    } else {
        format!("{INDEX}{schema}")
    };
    let mut out = format!(
        "ply\nformat {encoding} 1.0\nelement vertex 5\n{XYZ}element face 3\n{face}end_header\n"
    )
    .into_bytes();
    let colors = depth.rows().map(|[r, g, b, a]| {
        if alpha {
            vec![b, r, a, g]
        } else {
            vec![b, r, g]
        }
    });
    if encoding == "ascii" {
        out.extend(vertex_rows().bytes());
        for ([a, b, c], channels) in FACES.into_iter().zip(colors) {
            let ids = format!("3 {a} {b} {c}");
            let values = channels
                .into_iter()
                .map(|v| v.to_string())
                .collect::<Vec<_>>()
                .join(" ");
            let row = if color_first {
                format!("{values} {ids}\n")
            } else {
                format!("{ids} {values}\n")
            };
            out.extend(row.bytes());
        }
    } else {
        let big = encoding == "binary_big_endian";
        for [x, y, z] in POS {
            for v in [x, y, z, 0., 0., 1.] {
                out.extend(if big {
                    v.to_be_bytes()
                } else {
                    v.to_le_bytes()
                });
            }
        }
        let write_color = |out: &mut Vec<u8>, channels: &[u16]| {
            for &v in channels {
                match depth {
                    Depth::Byte => out.push(u8::try_from(v).unwrap()),
                    Depth::Short => out.extend(if big {
                        v.to_be_bytes()
                    } else {
                        v.to_le_bytes()
                    }),
                }
            }
        };
        for (ids, channels) in FACES.into_iter().zip(colors) {
            if color_first {
                write_color(&mut out, &channels);
            }
            out.push(3);
            for id in ids {
                out.extend(if big {
                    id.to_be_bytes()
                } else {
                    id.to_le_bytes()
                });
            }
            if !color_first {
                write_color(&mut out, &channels);
            }
        }
    }
    out
}

fn analytic(channels: [u16; 4], full: u16) -> [f32; 4] {
    let [r, g, b, a] = channels.map(|v| f64::from(v) / f64::from(full));
    let linear = |v: f64| {
        if v <= 0.04045 {
            (v / 12.92) as f32
        } else {
            (((v + 0.055) / 1.055).powf(2.4)) as f32
        }
    };
    [linear(r), linear(g), linear(b), a as f32]
}
fn near(actual: [f32; 4], expected: [f32; 4]) -> bool {
    actual[..3]
        .iter()
        .zip(&expected[..3])
        .all(|(&a, &b)| (a - b).abs() <= 2e-6)
        && actual[3].to_bits() == expected[3].to_bits()
}
fn corners(m: &MeshData) -> Vec<(Vec3, Vec3, [f32; 2])> {
    m.indices()
        .iter()
        .map(|&i| {
            let v = m.vertices()[i as usize];
            (v.position, v.normal, v.uv)
        })
        .collect()
}
fn expected_colors(depth: Depth, alpha: bool) -> [[f32; 4]; 7] {
    let mut a = depth.rows()[0];
    let mut b = depth.rows()[1];
    if !alpha {
        a[3] = depth.full();
        b[3] = depth.full();
    }
    let a = analytic(a, depth.full());
    let b = analytic(b, depth.full());
    [a, a, a, b, [1.; 4], b, b]
}
fn assert_geometry(m: &MeshData, plain: &MeshData) {
    assert_eq!(m.topology(), Topology::TriangleList);
    assert_eq!(corners(m), corners(plain));
    assert_eq!(
        m.vertices()[4].position,
        Vec3::new(POS[4][0], POS[4][1], POS[4][2])
    );
}
fn selected(m: &MeshData, depth: Depth, alpha: bool) -> bool {
    m.indices() == SEAM_IDS
        && m.vertices().len() == 7
        && m.colors().is_some_and(|c| {
            c.len() == 7
                && c.iter()
                    .zip(expected_colors(depth, alpha))
                    .all(|(&a, b)| near(a, b))
        })
}
fn ordinary(bytes: &[u8], bounded: bool) -> Result<MeshData, MeshFileError> {
    if bounded {
        parse_ply_with_limits(bytes, PlyImportLimits::default())
    } else {
        parse_ply(bytes)
    }
}

#[test]
fn r101_prior_uchar_and_uint8_all_encodings_orders_alpha() {
    let p = parse_ply(&plain()).unwrap();
    for enc in ["ascii", "binary_little_endian", "binary_big_endian"] {
        for order in [false, true] {
            for alpha in [false, true] {
                let bytes = fixture(enc, order, alpha, Depth::Byte);
                let a = ordinary(&bytes, false).unwrap();
                let b = ordinary(&bytes, true).unwrap();
                assert_eq!(a, b);
                assert_geometry(&a, &p);
                assert!(selected(&a, Depth::Byte, alpha));
                println!(
                    "R101_PLY_PRIOR encoding={enc} color_first={order} alpha={alpha} uchar_exact=true both=true"
                );
            }
        }
    }
}

#[test]
fn r101_desired_ushort_uint16_face_color_all_encodings_orders_alpha() {
    let p = parse_ply(&plain()).unwrap();
    let mut gaps = 0;
    for enc in ["ascii", "binary_little_endian", "binary_big_endian"] {
        for order in [false, true] {
            for alpha in [false, true] {
                let bytes = fixture(enc, order, alpha, Depth::Short);
                for bounded in [false, true] {
                    let m = ordinary(&bytes, bounded).unwrap();
                    assert_geometry(&m, &p);
                    let old = m == p && m.indices() == PLAIN_IDS && m.colors().is_none();
                    let new = selected(&m, Depth::Short, alpha);
                    assert!(old ^ new, "unexpected actual face colors: {m:?}");
                    println!(
                        "R101_PLY_U16 encoding={enc} color_first={order} alpha={alpha} bounded={bounded} old={old} desired={new} geometry_exact=true"
                    );
                    gaps += usize::from(!new);
                }
            }
        }
    }
    assert_eq!(
        gaps, 0,
        "R101 all 24 valid homogeneous uint16 observations must retain color seams and precision"
    );
}

fn vertex_colored() -> String {
    let xyz = vertex_rows();
    let rows: String = xyz
        .lines()
        .map(|l| format!("{l} 0 40001 0 32769\n"))
        .collect();
    let tail: String = FACES
        .into_iter()
        .map(|[a, b, c]| format!("3 {a} {b} {c}\n"))
        .collect();
    format!(
        "ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}property ushort red\nproperty uint16 green\nproperty ushort blue\nproperty uint16 alpha\nelement face 3\n{INDEX}end_header\n{rows}{tail}"
    )
}
fn suffix_face(text: &str, group: &str, suffix: &str) -> String {
    let changed = text.replace(
        &format!("element face 3\n{INDEX}"),
        &format!("element face 3\n{INDEX}{group}"),
    );
    changed
        .replace("3 0 1 2\n", &format!("3 0 1 2{suffix}\n"))
        .replace("3 0 3 1\n", &format!("3 0 3 1{suffix}\n"))
}

#[test]
fn r101_prior_ushort_vertex_and_unsupported_mixed_face_groups() {
    let base = vertex_colored();
    let expected = parse_ply(base.as_bytes()).unwrap();
    let color = analytic([0, 40001, 0, 32769], 65535);
    assert!(expected.colors().unwrap().iter().all(|&v| near(v, color)));
    for (label, schema, values) in [
        (
            "mixed_rgb",
            "property ushort red\nproperty uchar green\nproperty ushort blue\n",
            " 65535 255 0",
        ),
        (
            "mixed_alpha",
            "property ushort red\nproperty ushort green\nproperty ushort blue\nproperty uchar alpha\n",
            " 65535 0 0 128",
        ),
        (
            "partial",
            "property ushort red\nproperty ushort green\n",
            " 65535 0",
        ),
        (
            "float",
            "property float red\nproperty float green\nproperty float blue\n",
            " 1 0 0",
        ),
        (
            "alias",
            "property ushort diffuse_red\nproperty ushort diffuse_green\nproperty ushort diffuse_blue\n",
            " 65535 0 0",
        ),
    ] {
        let mixed = suffix_face(&base, schema, values);
        for bounded in [false, true] {
            assert_eq!(ordinary(mixed.as_bytes(), bounded).unwrap(), expected);
        }
        println!("R101_PLY_PRIOR mode={label} vertex_fallback_exact=true both=true");
    }
}

#[test]
fn r101_desired_equal_cross_depth_colors_and_vertex_fallback() {
    // U8 128 maps to the identical fraction as U16 32896 (128*257).
    // Use two conventional face elements rather than a mixed-channel schema.
    let s = format!(
        "ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}element face 1\n{INDEX}property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nelement face 2\n{INDEX}property ushort red\nproperty uint16 green\nproperty ushort blue\nproperty ushort alpha\nend_header\n{}3 0 1 2 255 0 0 128\n3 0 3 1 65535 0 0 32896\n3 0 3 1 65535 0 0 32896\n",
        vertex_rows()
    );
    let p = parse_ply(&plain()).unwrap();
    let target = analytic([65535, 0, 0, 32896], 65535);
    let mut gaps = 0;
    for bounded in [false, true] {
        let m = ordinary(s.as_bytes(), bounded).unwrap();
        assert_geometry(&m, &p);
        let cols = m
            .colors()
            .expect("the U8 selected face already colors the mesh");
        let old = m.vertices().len() == 7
            && m.indices() == SEAM_IDS
            && m.indices()[..3]
                .iter()
                .all(|&i| near(cols[i as usize], target))
            && m.indices()[3..]
                .iter()
                .all(|&i| cols[i as usize] == [1.; 4]);
        let new = m.vertices().len() == 5
            && m.indices() == PLAIN_IDS
            && m.indices().iter().all(|&i| near(cols[i as usize], target))
            && cols[4] == [1.; 4];
        assert!(old ^ new, "unexpected cross-depth behavior");
        println!(
            "R101_PLY_MIXED_ELEMENTS bounded={bounded} old={old} desired={new} equal_rgba_no_split=true"
        );
        gaps += usize::from(!new);
    }
    let v = vertex_colored();
    let original = parse_ply(v.as_bytes()).unwrap();
    let mixed=v.replace("element face 3\n",&format!("element face 1\n{INDEX}property ushort red\nproperty ushort green\nproperty ushort blue\nproperty ushort alpha\nelement face 2\n")).replace("3 0 1 2\n","3 0 1 2 65535 1024 32768 65535\n");
    for bounded in [false, true] {
        let m = ordinary(mixed.as_bytes(), bounded).unwrap();
        assert_geometry(&m, &original);
        let old = m == original;
        let desired = m.vertices().len() == 7
            && m.indices() == SEAM_IDS
            && m.colors().is_some_and(|c| {
                m.indices()[..3]
                    .iter()
                    .all(|&i| near(c[i as usize], analytic(WIDE[0], 65535)))
                    && m.indices()[3..]
                        .iter()
                        .all(|&i| near(c[i as usize], analytic([0, 40001, 0, 32769], 65535)))
            });
        assert!(old ^ desired);
        println!(
            "R101_PLY_FALLBACK bounded={bounded} old={old} desired={desired} vertex_fallback=true"
        );
        gaps += usize::from(!desired);
    }
    assert_eq!(
        gaps, 0,
        "equivalent cross-depth face colors and uncolored vertex fallback must retain semantics"
    );
}

#[test]
fn r101_desired_selected_ushort_domain_and_limits() {
    let source = String::from_utf8(fixture("ascii", false, true, Depth::Short)).unwrap();
    let row = "3 0 1 2 32768 65535 65535 1024\n";
    assert!(source.contains(row));
    let cases = [
        (
            "negative",
            source.replace(row, "3 0 1 2 -1 65535 65535 1024\n"),
            UNSIGNED_SHORT_ERROR,
        ),
        (
            "overflow",
            source.replace(row, "3 0 1 2 65536 65535 65535 1024\n"),
            UNSIGNED_SHORT_ERROR,
        ),
        (
            "fraction",
            source.replace(row, "3 0 1 2 1.5 65535 65535 1024\n"),
            UNSIGNED_SHORT_ERROR,
        ),
        (
            "nonfinite",
            source.replace(row, "3 0 1 2 NaN 65535 65535 1024\n"),
            UNSIGNED_SHORT_ERROR,
        ),
        (
            "alpha",
            source.replace(row, "3 0 1 2 32768 65535 65536 1024\n"),
            UNSIGNED_SHORT_ERROR,
        ),
        (
            "duplicate_rgb",
            source
                .replace(
                    "property ushort red\n",
                    "property ushort red\nproperty ushort red\n",
                )
                .replace(row, "3 0 1 2 32768 65535 0 65535 1024\n")
                .replace(
                    "3 0 3 1 65535 12345 4097 40001\n",
                    "3 0 3 1 65535 12345 0 4097 40001\n",
                ),
            DUPLICATE_RGB,
        ),
        (
            "duplicate_alpha",
            source
                .replace(
                    "property uint16 alpha\n",
                    "property uint16 alpha\nproperty ushort alpha\n",
                )
                .replace(row, "3 0 1 2 32768 65535 65535 1 1024\n")
                .replace(
                    "3 0 3 1 65535 12345 4097 40001\n",
                    "3 0 3 1 65535 12345 4097 1 40001\n",
                ),
            DUPLICATE_ALPHA,
        ),
    ];
    let p = parse_ply(&plain()).unwrap();
    let mut gaps = 0;
    for (label, malformed, error) in cases {
        for bounded in [false, true] {
            let result = ordinary(malformed.as_bytes(), bounded);
            let old = result.as_ref().is_ok_and(|m| m == &p);
            let desired = result == Err(MeshFileError::Format(error.into()));
            assert!(old ^ desired, "unexpected {label} result {result:?}");
            println!("R101_PLY_DOMAIN case={label} bounded={bounded} old={old} desired={desired}");
            gaps += usize::from(!desired);
        }
    }
    let bytes = fixture("ascii", false, true, Depth::Short);
    let cap = PlyImportLimits {
        max_output_vertices: 6,
        ..PlyImportLimits::default()
    };
    let r = parse_ply_with_limits(&bytes, cap);
    let old = r.as_ref().is_ok_and(|m| m == &p);
    let desired = r
        == Err(MeshFileError::Format(
            "PLY output vertex limit exceeded".into(),
        ));
    assert!(old ^ desired, "unexpected bounded seam cap result {r:?}");
    println!("R101_PLY_DOMAIN case=output_vertex_cap old={old} desired={desired}");
    gaps += usize::from(!desired);
    let huge = format!(
        "ply\nformat ascii 1.0\nelement vertex {}\nproperty float x\nproperty float y\nproperty float z\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nelement face 1\n{INDEX}{WIDE_RGB}end_header\n",
        1u32 << 25
    );
    let r = parse_ply(huge.as_bytes());
    let old = r == Err(MeshFileError::Format("the PLY file ends too early".into()));
    let desired = r == Err(MeshFileError::Format("PLY face-color item limit".into()));
    assert!(old ^ desired, "unexpected aggregate admission {r:?}");
    println!("R101_PLY_DOMAIN case=aggregate_vertices old={old} desired={desired}");
    gaps += usize::from(!desired);
    assert_eq!(
        gaps, 0,
        "selected uint16 faces must reject invalid property domains before mutation/allocation"
    );
}

#[test]
fn r101_prior_binary_truncation_and_small_index_budget() {
    for enc in ["binary_little_endian", "binary_big_endian"] {
        let mut bytes = fixture(enc, false, true, Depth::Short);
        bytes.pop();
        for bounded in [false, true] {
            assert_eq!(
                ordinary(&bytes, bounded),
                Err(MeshFileError::Format("the PLY file ends too early".into()))
            );
        }
    }
    let bytes = fixture("ascii", false, true, Depth::Short);
    assert_eq!(
        parse_ply_with_limits(
            &bytes,
            PlyImportLimits {
                max_indices: 8,
                ..PlyImportLimits::default()
            }
        ),
        Err(MeshFileError::Format(
            "PLY index item limit exceeded".into()
        ))
    );
    println!("R101_PLY_PRIOR truncated_binary_and_index_cap=true");
}

#[test]
fn r101_desired_uint16_with_existing_uv_chart() {
    let original = String::from_utf8(plain())
        .unwrap()
        .replace(
            INDEX,
            &format!("{INDEX}property list uchar float texcoord\n"),
        )
        .replace("3 0 1 2\n", "3 0 1 2 6 0.25 0.25 0.25 0.25 0.25 0.25\n")
        .replace("3 0 3 1\n", "3 0 3 1 6 0.75 0.75 0.75 0.75 0.75 0.75\n");
    let expected = parse_ply(original.as_bytes()).unwrap();
    assert_eq!(expected.vertices().len(), 7);
    assert_eq!(expected.indices(), SEAM_IDS);
    let colored=original.replace(
        "property list uchar float texcoord\n",
        "property list uchar float texcoord\nproperty ushort red\nproperty ushort green\nproperty uint16 blue\nproperty uint16 alpha\n",
    ).replace("0.25 0.25\n","0.25 0.25 65535 1024 32768 65535\n")
    .replace("0.75 0.75\n","0.75 0.75 12345 40001 65535 4097\n");
    let mut gaps = 0;
    for bounded in [false, true] {
        let m = ordinary(colored.as_bytes(), bounded).unwrap();
        assert_eq!(m.indices(), expected.indices());
        assert_eq!(corners(&m), corners(&expected));
        assert_eq!(m.vertices().len(), 7);
        let old = m == expected && m.colors().is_none();
        let desired = selected(&m, Depth::Short, true);
        assert!(old ^ desired, "unexpected combined UV/color result");
        println!("R101_PLY_UV bounded={bounded} old={old} desired={desired} no_extra_split=true");
        gaps += usize::from(!desired);
    }
    assert_eq!(
        gaps, 0,
        "existing UV seam must retain selected U16 face RGB(A) without extra duplicate vertices"
    );
}
