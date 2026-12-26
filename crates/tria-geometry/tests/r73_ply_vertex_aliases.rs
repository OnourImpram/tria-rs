//! Original asymmetric ordinary PLY scalar vertex-property alias fixtures.
use tria_geometry::{MeshData, MeshError, MeshFileError, Topology, parse_ply, to_ply};
use tria_math::Vec3;

const POS: [[f64; 3]; 3] = [[-0.5, 0.25, 0.25], [1., 0.25, 0.25], [-0.5, 1.5, 0.25]];
const NORMAL: [[f64; 3]; 3] = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]];
const UV: [[f64; 2]; 3] = [[0.125, 0.25], [0.75, 0.5], [0.25, 0.875]];
const RGBA: [[u8; 4]; 3] = [[255, 0, 0, 255], [0, 255, 0, 128], [0, 0, 255, 0]];
const EDGES: [u32; 6] = [2, 0, 0, 1, 2, 0];
const CANON: [&str; 12] = [
    "x", "y", "z", "nx", "ny", "nz", "s", "t", "red", "green", "blue", "alpha",
];
const SHORT: [&str; 12] = [
    "px",
    "py",
    "pz",
    "normalx",
    "normaly",
    "normalz",
    "tx",
    "ty",
    "diffuse_r",
    "diffuse_g",
    "diffuse_b",
    "alpha",
];
const LONG_POS: [&str; 3] = ["posx", "posy", "posz"];
// This permutation is deliberately unrelated to stream order.
const ORDER: [usize; 12] = [2, 8, 0, 4, 9, 7, 1, 3, 10, 6, 5, 11];
const POSITION_REQUIRED: &str = "PLY element `vertex` needs the properties x, y and z";
const ALIASED_COLOR_INVALID: &str =
    "PLY aliased vertex color must be an integer of its declared unsigned-byte type";

#[derive(Clone, Copy, Debug)]
enum Encoding {
    Text,
    Little,
    Big,
}
impl Encoding {
    fn format(self) -> &'static str {
        match self {
            Self::Text => "ascii",
            Self::Little => "binary_little_endian",
            Self::Big => "binary_big_endian",
        }
    }
    fn label(self) -> &'static str {
        match self {
            Self::Text => "ascii",
            Self::Little => "le",
            Self::Big => "be",
        }
    }
}
const ENCODINGS: [Encoding; 3] = [Encoding::Text, Encoding::Little, Encoding::Big];

#[derive(Clone, Copy, Debug)]
struct Column {
    name: &'static str,
    slot: usize,
    value: Option<f64>,
}
fn columns(names: [&'static str; 12]) -> Vec<Column> {
    ORDER
        .into_iter()
        .map(|slot| Column {
            name: names[slot],
            slot,
            value: None,
        })
        .collect()
}
fn scalar(c: Column, row: usize) -> f64 {
    c.value.unwrap_or_else(|| match c.slot {
        0..=2 => POS[row][c.slot],
        3..=5 => NORMAL[row][c.slot - 3],
        6..=7 => UV[row][c.slot - 6],
        _ => f64::from(RGBA[row][c.slot - 8]),
    })
}
fn top_name(top: Topology) -> &'static str {
    match top {
        Topology::TriangleList => "triangle",
        Topology::PointList => "point",
        Topology::LineList => "edge",
    }
}
fn fixture(enc: Encoding, cols: &[Column], top: Topology) -> Vec<u8> {
    let mut out = format!("ply\nformat {} 1.0\nelement vertex 3\n", enc.format()).into_bytes();
    for c in cols {
        let kind = match c.slot {
            0..=2 => "double",
            3..=7 => "float",
            _ => "uchar",
        };
        out.extend(format!("property {kind} {}\n", c.name).bytes());
    }
    match top {
        Topology::TriangleList => {
            out.extend(b"element face 1\nproperty list uchar int vertex_indices\n")
        }
        Topology::LineList => {
            out.extend(b"element edge 3\nproperty int vertex1\nproperty int vertex2\n")
        }
        Topology::PointList => (),
    }
    out.extend(b"end_header\n");
    for row in 0..3 {
        for (i, &c) in cols.iter().enumerate() {
            let v = scalar(c, row);
            match enc {
                Encoding::Text => {
                    if i != 0 {
                        out.push(b' ');
                    }
                    out.extend(v.to_string().bytes());
                }
                Encoding::Little => match c.slot {
                    0..=2 => out.extend(v.to_le_bytes()),
                    3..=7 => out.extend((v as f32).to_le_bytes()),
                    _ => out.push(v as u8),
                },
                Encoding::Big => match c.slot {
                    0..=2 => out.extend(v.to_be_bytes()),
                    3..=7 => out.extend((v as f32).to_be_bytes()),
                    _ => out.push(v as u8),
                },
            }
        }
        if matches!(enc, Encoding::Text) {
            out.push(b'\n');
        }
    }
    match enc {
        Encoding::Text => match top {
            Topology::TriangleList => out.extend(b"3 0 1 2\n"),
            Topology::LineList => out.extend(b"2 0\n0 1\n2 0\n"),
            Topology::PointList => (),
        },
        Encoding::Little | Encoding::Big => {
            let order = match top {
                Topology::TriangleList => {
                    out.push(3);
                    &[0, 1, 2][..]
                }
                Topology::LineList => &EDGES[..],
                Topology::PointList => &[][..],
            };
            for &i in order {
                out.extend(if matches!(enc, Encoding::Big) {
                    i.to_be_bytes()
                } else {
                    i.to_le_bytes()
                });
            }
        }
    }
    out
}
fn bytes_hex(b: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut out = String::with_capacity(b.len() * 2);
    for byte in b {
        write!(&mut out, "{byte:02x}").unwrap();
    }
    out
}
fn bits(values: impl Iterator<Item = f32>) -> String {
    use std::fmt::Write as _;
    let mut out = String::new();
    for value in values {
        write!(&mut out, "{:08x}", value.to_bits()).unwrap();
    }
    out
}
fn geometry_exact(
    m: &MeshData,
    top: Topology,
    normals: bool,
    uv: bool,
    color: bool,
    midtone: bool,
) {
    assert_eq!(m.topology(), top);
    assert_eq!(m.vertices().len(), 3);
    assert_eq!(
        m.indices(),
        match top {
            Topology::TriangleList | Topology::PointList => &[0, 1, 2][..],
            Topology::LineList => &EDGES[..],
        }
    );
    for (i, v) in m.vertices().iter().enumerate() {
        assert_eq!(v.position, Vec3::from_array(POS[i].map(|x| x as f32)));
        let n = if normals {
            Vec3::from_array(NORMAL[i].map(|x| x as f32))
        } else if top == Topology::TriangleList {
            Vec3::Z
        } else {
            Vec3::ZERO
        };
        assert_eq!(v.normal, n);
        let expected = if uv {
            [UV[i][0] as f32, 1.0 - UV[i][1] as f32]
        } else {
            [0.; 2]
        };
        assert_eq!(v.uv, expected);
    }
    if color {
        let colors = m.colors().unwrap();
        assert_eq!(colors.len(), 3);
        for (i, c) in colors.iter().enumerate() {
            let expected = RGBA[i].map(|v| f32::from(v) / 255.);
            if midtone {
                // independent sRGB formula, not Tria's color helper.
                let v = 128.0_f64 / 255.;
                let want = (((v + 0.055) / 1.055).powf(2.4)) as f32;
                assert!((c[0] - want).abs() <= 2e-6);
                assert_eq!(c[1..], expected[1..]);
            } else {
                assert_eq!(*c, expected);
            }
        }
    } else {
        assert!(m.colors().is_none());
    }
}
fn same(a: &MeshData, b: &MeshData) -> bool {
    a.topology() == b.topology()
        && a.vertices() == b.vertices()
        && a.indices() == b.indices()
        && a.colors() == b.colors()
}
fn canonical(enc: Encoding, top: Topology, midtone: bool) -> MeshData {
    let mut cols = columns(CANON);
    if midtone {
        cols.iter_mut().find(|c| c.slot == 8).unwrap().value = Some(128.);
    }
    let m = parse_ply(&fixture(enc, &cols, top)).unwrap();
    geometry_exact(&m, top, true, true, true, midtone);
    m
}
fn row(case: &str, status: &str, wire: &[u8], mesh: Option<&MeshData>, writer: &str, error: &str) {
    let (top, p, n, uv, color, indices) = mesh.map_or_else(
        || {
            (
                "none",
                "none".into(),
                "none".into(),
                "none".into(),
                "none".into(),
                "none".into(),
            )
        },
        |m| {
            (
                top_name(m.topology()),
                bits(m.vertices().iter().flat_map(|v| v.position.to_array())),
                bits(m.vertices().iter().flat_map(|v| v.normal.to_array())),
                bits(m.vertices().iter().flat_map(|v| v.uv)),
                m.colors()
                    .map_or_else(|| "none".into(), |c| bits(c.iter().flatten().copied())),
                m.indices()
                    .iter()
                    .map(u32::to_string)
                    .collect::<Vec<_>>()
                    .join(","),
            )
        },
    );
    println!(
        "R73_PLY_ROW case={case} state={status} top={top} p={p} n={n} uv={uv} rgba={color} indices={indices} writer={writer} error={} wire={}",
        bytes_hex(error.as_bytes()),
        bytes_hex(wire)
    );
}
fn proved_writer(m: &MeshData, truth: &MeshData) -> &'static str {
    if m.topology() == Topology::LineList {
        assert_eq!(to_ply(m), Err(MeshError::InvalidIndexCount));
        assert_eq!(to_ply(truth), Err(MeshError::InvalidIndexCount));
        "unsupported"
    } else {
        let actual = to_ply(m).unwrap();
        let expected = to_ply(truth).unwrap();
        assert_eq!(actual, expected);
        "exact"
    }
}
fn prior_good(case: &str, wire: &[u8], top: Topology, truth: &MeshData) {
    let m = parse_ply(wire).unwrap();
    assert_eq!(m.topology(), top);
    assert!(same(&m, truth));
    row(
        case,
        "healthy",
        wire,
        Some(&m),
        proved_writer(&m, truth),
        "",
    );
}
fn target(
    case: &str,
    enc: Encoding,
    cols: &[Column],
    top: Topology,
    old_attributes: Option<[bool; 3]>,
    midtone: bool,
) -> bool {
    let wire = fixture(enc, cols, top);
    let truth = canonical(enc, top, midtone);
    match parse_ply(&wire) {
        Ok(m) if same(&m, &truth) => {
            geometry_exact(&m, top, true, true, true, midtone);
            row(
                case,
                "corrected",
                &wire,
                Some(&m),
                proved_writer(&m, &truth),
                "",
            );
            false
        }
        Ok(m) => {
            let [n, uv, c] = old_attributes.expect("old positional aliases reject");
            geometry_exact(&m, top, n, uv, c, false);
            assert!(!same(&m, &truth));
            row(case, "old_gap", &wire, Some(&m), "not_admitted", "");
            true
        }
        Err(e) => {
            assert!(old_attributes.is_none());
            assert_eq!(e, MeshFileError::Format(POSITION_REQUIRED.into()));
            row(
                case,
                "old_gap",
                &wire,
                None,
                "not_admitted",
                POSITION_REQUIRED,
            );
            true
        }
    }
}

#[test]
fn r73_prior_canonical_legacy_and_optional_custom() {
    for enc in ENCODINGS {
        let truth = canonical(enc, Topology::TriangleList, false);
        let label = enc.label();
        prior_good(
            &format!("canonical_{label}"),
            &fixture(enc, &columns(CANON), Topology::TriangleList),
            Topology::TriangleList,
            &truth,
        );
        let mut legacy = CANON;
        legacy[6..11].copy_from_slice(&[
            "texture_u",
            "texture_v",
            "diffuse_red",
            "diffuse_green",
            "diffuse_blue",
        ]);
        prior_good(
            &format!("legacy_{label}"),
            &fixture(enc, &columns(legacy), Topology::TriangleList),
            Topology::TriangleList,
            &truth,
        );
        // Deliberately conflicting complete alternate fields must not change an existing canonical group.
        let mut both = columns(CANON);
        both.extend(
            columns(SHORT)
                .into_iter()
                .filter(|c| c.slot != 11)
                .map(|mut c| {
                    c.value = Some(if c.slot < 8 { 9. } else { 17. });
                    c
                }),
        );
        prior_good(
            &format!("canonical_wins_{label}"),
            &fixture(enc, &both, Topology::TriangleList),
            Topology::TriangleList,
            &truth,
        );
        let partial = [
            Column {
                name: "x",
                slot: 0,
                value: None,
            },
            Column {
                name: "y",
                slot: 1,
                value: None,
            },
            Column {
                name: "z",
                slot: 2,
                value: None,
            },
            Column {
                name: "normalx",
                slot: 3,
                value: None,
            },
            Column {
                name: "tx",
                slot: 6,
                value: None,
            },
            Column {
                name: "diffuse_g",
                slot: 9,
                value: None,
            },
        ];
        let wire = fixture(enc, &partial, Topology::TriangleList);
        let m = parse_ply(&wire).unwrap();
        geometry_exact(&m, Topology::TriangleList, false, false, false, false);
        row(
            &format!("partial_custom_{label}"),
            "healthy",
            &wire,
            Some(&m),
            "not_compared",
            "",
        );
    }
}

#[test]
fn r73_prior_position_rejection_and_bounds() {
    let head = "ply\nformat ascii 1.0\nelement vertex 3\n";
    let tail = "end_header\n";
    for (case, properties) in [
        ("missing_position", "property float px\nproperty float py\n"),
        (
            "mixed_position",
            "property float px\nproperty float posy\nproperty float pz\n",
        ),
        (
            "ambiguous_position",
            "property float px\nproperty float py\nproperty float pz\nproperty float posx\nproperty float posy\nproperty float posz\n",
        ),
        (
            "duplicate_position",
            "property float px\nproperty float px\nproperty float py\nproperty float pz\n",
        ),
        (
            "list_position",
            "property list uchar float px\nproperty float py\nproperty float pz\n",
        ),
        (
            "wrong_type_position",
            "property uchar px\nproperty float py\nproperty float pz\n",
        ),
    ] {
        let wire = format!("{head}{properties}{tail}").into_bytes();
        assert_eq!(
            parse_ply(&wire),
            Err(MeshFileError::Format(POSITION_REQUIRED.into()))
        );
        row(
            case,
            "domain_rejected",
            &wire,
            None,
            "not_admitted",
            POSITION_REQUIRED,
        );
    }
    let wire = b"ply\nformat ascii 1.0\nelement vertex 33554433\nproperty float px\nproperty float py\nproperty float pz\nend_header\n";
    let e = parse_ply(wire).unwrap_err();
    let expected = "PLY header line 3: `element vertex 33554433`";
    assert_eq!(e, MeshFileError::Format(expected.into()));
    row(
        "vertex_count_cap",
        "domain_rejected",
        wire,
        None,
        "not_admitted",
        expected,
    );
}

#[test]
fn r73_desired_position_aliases() {
    let mut unresolved = 0;
    for enc in ENCODINGS {
        for (label, positions) in [("px", [SHORT[0], SHORT[1], SHORT[2]]), ("posx", LONG_POS)] {
            let mut names = CANON;
            names[..3].copy_from_slice(&positions);
            unresolved += usize::from(target(
                &format!("{label}_{}", enc.label()),
                enc,
                &columns(names),
                Topology::TriangleList,
                None,
                false,
            ));
        }
    }
    assert_eq!(
        unresolved, 0,
        "R73 complete alternate position families must import"
    );
}
#[test]
fn r73_desired_optional_alias_groups() {
    let mut unresolved = 0;
    for enc in ENCODINGS {
        for (label, start, end, old) in [
            ("normal", 3, 6, [false, true, true]),
            ("uv", 6, 8, [true, false, true]),
            ("rgb", 8, 11, [true, true, false]),
        ] {
            let mut names = CANON;
            names[start..end].copy_from_slice(&SHORT[start..end]);
            unresolved += usize::from(target(
                &format!("{label}_{}", enc.label()),
                enc,
                &columns(names),
                Topology::TriangleList,
                Some(old),
                false,
            ));
        }
    }
    assert_eq!(
        unresolved, 0,
        "R73 complete alternate optional groups must preserve their streams"
    );
}
#[test]
fn r73_desired_combined_alias_topologies() {
    let mut unresolved = 0;
    for enc in ENCODINGS {
        for top in [
            Topology::TriangleList,
            Topology::PointList,
            Topology::LineList,
        ] {
            unresolved += usize::from(target(
                &format!("all_{}_{}", top_name(top), enc.label()),
                enc,
                &columns(SHORT),
                top,
                None,
                false,
            ));
        }
    }
    let mut names = CANON;
    names[8..11].copy_from_slice(&SHORT[8..11]);
    let mut cols = columns(names);
    cols.iter_mut().find(|c| c.slot == 8).unwrap().value = Some(128.);
    unresolved += usize::from(target(
        "rgb_midtone_ascii",
        Encoding::Text,
        &cols,
        Topology::TriangleList,
        Some([true, true, false]),
        true,
    ));
    assert_eq!(
        unresolved, 0,
        "R73 complete alternate groups across ordinary mesh topologies"
    );
}
#[test]
fn r73_desired_selected_alias_domains() {
    let mut unresolved = 0;
    for (case, value) in [
        ("rgb_fraction", 0.5),
        ("rgb_below", -1.),
        ("rgb_above", 256.),
    ] {
        let mut names = CANON;
        names[8..11].copy_from_slice(&SHORT[8..11]);
        let mut cols = columns(names);
        cols.iter_mut().find(|c| c.slot == 8).unwrap().value = Some(value);
        let wire = fixture(Encoding::Text, &cols, Topology::TriangleList);
        match parse_ply(&wire) {
            Ok(m) => {
                geometry_exact(&m, Topology::TriangleList, true, true, false, false);
                row(case, "old_gap", &wire, Some(&m), "not_admitted", "");
                unresolved += 1;
            }
            Err(e) => {
                assert_eq!(e, MeshFileError::Format(ALIASED_COLOR_INVALID.into()));
                row(
                    case,
                    "corrected",
                    &wire,
                    None,
                    "not_admitted",
                    ALIASED_COLOR_INVALID,
                );
            }
        }
    }
    for (case, slot) in [("normal_nonfinite", 3), ("uv_nonfinite", 6)] {
        let mut names = CANON;
        let range = if slot == 3 { 3..6 } else { 6..8 };
        names[range.clone()].copy_from_slice(&SHORT[range]);
        let mut cols = columns(names);
        cols.iter_mut().find(|c| c.slot == slot).unwrap().value = Some(f64::INFINITY);
        let wire = fixture(Encoding::Little, &cols, Topology::TriangleList);
        match parse_ply(&wire) {
            Ok(m) => {
                geometry_exact(
                    &m,
                    Topology::TriangleList,
                    slot != 3,
                    slot != 6,
                    true,
                    false,
                );
                row(case, "old_gap", &wire, Some(&m), "not_admitted", "");
                unresolved += 1;
            }
            Err(e) => {
                assert_eq!(e, MeshFileError::Mesh(MeshError::NonFiniteVertex));
                row(
                    case,
                    "corrected",
                    &wire,
                    None,
                    "not_admitted",
                    &e.to_string(),
                );
            }
        }
    }
    let mut names = CANON;
    names[..3].copy_from_slice(&SHORT[..3]);
    let mut wire = fixture(Encoding::Little, &columns(names), Topology::TriangleList);
    assert!(wire.pop().is_some());
    let e = parse_ply(&wire).unwrap_err();
    let truncated = "the PLY file ends too early";
    let old = e == MeshFileError::Format(POSITION_REQUIRED.into());
    if old {
        unresolved += 1;
    } else {
        assert_eq!(e, MeshFileError::Format(truncated.into()));
    }
    row(
        "truncated_position",
        if old { "old_gap" } else { "corrected" },
        &wire,
        None,
        "not_admitted",
        if old { POSITION_REQUIRED } else { truncated },
    );
    assert_eq!(
        unresolved, 0,
        "R73 selected alias payloads must obey existing finite stream and declared byte bounds"
    );
}
