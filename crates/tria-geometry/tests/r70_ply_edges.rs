//! Original ordinary edge-only PLY fixtures, independently encoded.
use tria_geometry::{
    MeshData, MeshError, MeshFileError, Topology, Vertex, parse_ply, to_obj, to_ply, to_stl,
};
use tria_math::Vec3;

const POS: [[f64; 3]; 5] = [
    [-0.875, -0.5, 0.25],
    [-0.375, 0.5, 0.25],
    [0.375, -0.5, 0.25],
    [0.875, 0.5, 0.25],
    [9., 9., 0.25],
];
const NORMAL: [[f64; 3]; 5] = [
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 0., 1.],
    [0., 0., -1.],
    [0., 0., 0.],
];
const UV: [[f64; 2]; 5] = [
    [0., 0.25],
    [0.25, 0.75],
    [0.5, 0.25],
    [0.75, 0.75],
    [1., 0.5],
];
const COLOR: [[u8; 4]; 5] = [
    [255, 0, 0, 255],
    [0, 255, 0, 128],
    [0, 0, 255, 64],
    [255, 255, 255, 255],
    [255, 0, 255, 0],
];
const EDGES: [[i32; 2]; 4] = [[1, 0], [0, 1], [3, 2], [3, 2]];
const ORDERED: [u32; 8] = [1, 0, 0, 1, 3, 2, 3, 2];
const POINTS: [u32; 5] = [0, 1, 2, 3, 4];
const XYZ: &str = "property double x\nproperty double y\nproperty double z\n";
const ATTR: &str = "property double nx\nproperty double ny\nproperty double nz\nproperty double s\nproperty double t\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\n";
const EDGE: &str = "property int vertex1\nproperty int vertex2\n";
const ROWS: &str = "-.875 -.5 .25\n-.375 .5 .25\n.375 -.5 .25\n.875 .5 .25\n9 9 .25\n";

fn fixture(encoding: &str, attributes: bool, reverse: bool, edge_rgb: bool) -> Vec<u8> {
    let edge = if reverse {
        "property uint32 vertex2\nproperty int32 vertex1\n"
    } else {
        EDGE
    };
    let extras = if edge_rgb {
        "property uchar red\nproperty uchar green\nproperty uchar blue\n"
    } else {
        ""
    };
    let mut out=format!("ply\nformat {encoding} 1.0\nelement vertex 5\n{XYZ}{}element edge 4\n{edge}{extras}end_header\n",if attributes {ATTR} else {""}).into_bytes();
    if encoding == "ascii" {
        for (i, p) in POS.iter().enumerate() {
            let [x, y, z] = *p;
            out.extend(format!("{x} {y} {z}").bytes());
            if attributes {
                let [nx, ny, nz] = NORMAL[i];
                let [s, t] = UV[i];
                let [r, g, b, a] = COLOR[i];
                out.extend(format!(" {nx} {ny} {nz} {s} {t} {r} {g} {b} {a}").bytes());
            }
            out.push(b'\n');
        }
        for (i, [a, b]) in EDGES.iter().copied().enumerate() {
            let (first, second) = if reverse { (b, a) } else { (a, b) };
            out.extend(format!("{first} {second}").bytes());
            if edge_rgb {
                let [r, g, b, _] = COLOR[i];
                out.extend(format!(" {r} {g} {b}").bytes());
            }
            out.push(b'\n');
        }
    } else {
        let big = encoding == "binary_big_endian";
        for (i, p) in POS.iter().enumerate() {
            for x in p {
                out.extend(if big {
                    x.to_be_bytes()
                } else {
                    x.to_le_bytes()
                });
            }
            if attributes {
                for x in NORMAL[i].into_iter().chain(UV[i]) {
                    out.extend(if big {
                        x.to_be_bytes()
                    } else {
                        x.to_le_bytes()
                    });
                }
                out.extend(COLOR[i]);
            }
        }
        for (i, [a, b]) in EDGES.iter().copied().enumerate() {
            // Independent positive i32/u32 wire values are exactly representable in both.
            let pair = if reverse { [b, a] } else { [a, b] };
            for x in pair {
                out.extend(if big {
                    x.to_be_bytes()
                } else {
                    x.to_le_bytes()
                });
            }
            if edge_rgb {
                out.extend(&COLOR[i][..3]);
            }
        }
    }
    out
}
fn direct(topology: Topology, attributes: bool) -> MeshData {
    let vertices = POS
        .iter()
        .enumerate()
        .map(|(i, &p)| Vertex {
            position: Vec3::from_array(p.map(|x| x as f32)),
            normal: if attributes {
                Vec3::from_array(NORMAL[i].map(|x| x as f32))
            } else {
                Vec3::ZERO
            },
            uv: if attributes {
                [UV[i][0] as f32, 1.0 - UV[i][1] as f32]
            } else {
                [0.; 2]
            },
        })
        .collect();
    let indices = match topology {
        Topology::PointList => POINTS.to_vec(),
        Topology::LineList => ORDERED.to_vec(),
        Topology::TriangleList => vec![0, 2, 1],
    };
    let mut mesh = MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap();
    if attributes {
        // Endpoint RGB values are independent of transfer-curve rounding; alpha is linear.
        mesh.set_colors(Some(
            COLOR
                .map(|[r, g, b, a]| {
                    [
                        f32::from(r) / 255.,
                        f32::from(g) / 255.,
                        f32::from(b) / 255.,
                        f32::from(a) / 255.,
                    ]
                })
                .to_vec(),
        ))
        .unwrap();
    }
    mesh
}
fn same(a: &MeshData, b: &MeshData) -> bool {
    a.topology() == b.topology()
        && a.vertices() == b.vertices()
        && a.indices() == b.indices()
        && a.colors() == b.colors()
}
fn text(schema: &str, edge_rows: &str) -> String {
    format!(
        "ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}element edge 1\n{schema}end_header\n{ROWS}{edge_rows}"
    )
}
fn err(text: &str) -> MeshFileError {
    MeshFileError::Format(text.to_owned())
}

#[test]
fn r70_prior_plain_points_unknown_edges_and_zero_count() {
    let plain = format!("ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}end_header\n{ROWS}");
    let unknown = text("property float radius\n", "1.5\n");
    let zero = format!(
        "ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}element edge 0\n{EDGE}end_header\n{ROWS}"
    );
    let no_properties =
        format!("ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}element edge 7\nend_header\n{ROWS}");
    let want = direct(Topology::PointList, false);
    for f in [plain, unknown, zero, no_properties] {
        assert!(same(&parse_ply(f.as_bytes()).unwrap(), &want));
    }
    println!(
        "R70_PLY_EDGE_PRIOR case=points plain_unknown_zero_empty_schema_exact=true vertices=5 indices=5"
    );
}
#[test]
fn r70_prior_mixed_face_edge_strips_and_writers() {
    let ordinary = format!(
        "ply\nformat ascii 1.0\nelement vertex 5\n{XYZ}element face 1\nproperty list uchar int vertex_indices\nend_header\n{ROWS}3 0 2 1\n"
    );
    let plain = parse_ply(ordinary.as_bytes()).unwrap();
    assert_eq!(plain.topology(), Topology::TriangleList);
    assert_eq!(plain.indices(), [0, 2, 1]);
    assert_eq!(plain.vertices().len(), 5);
    let mixed =
        ordinary.replace("end_header", &format!("element edge 2\n{EDGE}end_header")) + "1 0\n3 2\n";
    assert!(same(&parse_ply(mixed.as_bytes()).unwrap(), &plain));
    let strip = ordinary.replace("element face 1", "element tristrips 1");
    let plain_strip = parse_ply(strip.as_bytes()).unwrap();
    let mixed_strip =
        strip.replace("end_header", &format!("element edge 2\n{EDGE}end_header")) + "1 0\n3 2\n";
    assert!(same(
        &parse_ply(mixed_strip.as_bytes()).unwrap(),
        &plain_strip
    ));
    let line = direct(Topology::LineList, true);
    assert_eq!(to_ply(&line), Err(MeshError::InvalidIndexCount));
    assert_eq!(to_stl(&line), Err(MeshError::InvalidIndexCount));
    let obj = to_obj(&line).unwrap();
    assert_eq!(
        obj.lines()
            .filter(|l| l.starts_with("l "))
            .collect::<Vec<_>>(),
        ["l 2/2 1/1", "l 1/1 2/2", "l 4/4 3/3", "l 4/4 3/3"]
    );
    let points = MeshData::from_points(line.vertices().to_vec(), vec![3, 1, 3]).unwrap();
    let ply = parse_ply(&to_ply(&points).unwrap()).unwrap();
    assert_eq!(ply.indices(), POINTS);
    println!(
        "R70_PLY_EDGE_PRIOR case=mixed face_strip_exact=true writer_line_errors=2 obj_ordered_pairs=4 point_writer_all_vertices=5"
    );
}
#[test]
fn r70_prior_truncated_binary_remains_exact_error() {
    for encoding in ["binary_little_endian", "binary_big_endian"] {
        let mut b = fixture(encoding, false, false, false);
        b.pop();
        assert_eq!(parse_ply(&b), Err(err("the PLY file ends too early")));
    }
    println!("R70_PLY_EDGE_PRIOR case=truncated binary_errors=2 exact=true");
}
#[test]
fn r70_desired_explicit_edge_occurrences_all_encodings() {
    let mut gaps = 0;
    for encoding in ["ascii", "binary_little_endian", "binary_big_endian"] {
        // Three configurations: ordinary Open3D shape, alternate scalar order,
        // authored vertex attributes and separate ignored edge RGB. No edge color claim.
        for (attributes, reverse, edge_rgb) in [
            (false, false, false),
            (false, true, true),
            (true, true, true),
        ] {
            let mesh = parse_ply(&fixture(encoding, attributes, reverse, edge_rgb)).unwrap();
            let old = same(&mesh, &direct(Topology::PointList, attributes));
            let selected = same(&mesh, &direct(Topology::LineList, attributes));
            assert!(old ^ selected, "unexpected PLY edge import behavior");
            println!(
                "R70_PLY_EDGE_SELECTED encoding={encoding} attributes={attributes} reverse={reverse} edge_rgb={edge_rgb} old={old} selected={selected} vertex_rows=5 unused_exact=true"
            );
            gaps += usize::from(!selected);
        }
    }
    assert_eq!(
        gaps, 0,
        "R70 explicit edge connectivity must survive all encodings"
    );
}
#[test]
fn r70_desired_explicit_edge_typed_domains_and_schema() {
    let mut gaps = 0;
    for (label, schema, row, reason) in [
        (
            "negative",
            EDGE,
            "-1 2\n",
            "PLY edge endpoint must be a nonnegative integer of its declared type",
        ),
        (
            "fraction",
            EDGE,
            "1.5 2\n",
            "PLY edge endpoint must be a nonnegative integer of its declared type",
        ),
        (
            "nonfinite",
            EDGE,
            "NaN 2\n",
            "PLY edge endpoint must be a nonnegative integer of its declared type",
        ),
        (
            "int_overflow",
            EDGE,
            "2147483648 2\n",
            "PLY edge endpoint must be a nonnegative integer of its declared type",
        ),
        (
            "uchar_overflow",
            "property uchar vertex1\nproperty int vertex2\n",
            "256 2\n",
            "PLY edge endpoint must be a nonnegative integer of its declared type",
        ),
        (
            "outside",
            EDGE,
            "5 2\n",
            "PLY edge endpoint outside vertex array",
        ),
        (
            "missing",
            "property int vertex1\n",
            "2\n",
            "PLY edge needs one scalar integer vertex1 and vertex2",
        ),
        (
            "duplicate",
            "property int vertex1\nproperty int vertex1\nproperty int vertex2\n",
            "0 1 2\n",
            "PLY edge needs one scalar integer vertex1 and vertex2",
        ),
        (
            "float",
            "property float vertex1\nproperty int vertex2\n",
            "1 2\n",
            "PLY edge needs one scalar integer vertex1 and vertex2",
        ),
        (
            "list",
            "property list uchar int vertex1\nproperty int vertex2\n",
            "1 1 2\n",
            "PLY edge needs one scalar integer vertex1 and vertex2",
        ),
    ] {
        let got = parse_ply(text(schema, row).as_bytes());
        let old = got
            .as_ref()
            .is_ok_and(|m| same(m, &direct(Topology::PointList, false)));
        let selected = got == Err(err(reason));
        assert!(
            old ^ selected,
            "unexpected selected edge rejection {label}: {got:?}"
        );
        println!(
            "R70_PLY_EDGE_DOMAIN case={label} old={old} selected={selected} exact_diagnostic=true"
        );
        gaps += usize::from(!selected);
    }
    for (encoding, big) in [("binary_little_endian", false), ("binary_big_endian", true)] {
        for (label, value, reason) in [
            (
                "binary_negative",
                -1_i32,
                "PLY edge endpoint must be a nonnegative integer of its declared type",
            ),
            (
                "binary_outside",
                5_i32,
                "PLY edge endpoint outside vertex array",
            ),
        ] {
            let mut bytes = fixture(encoding, false, false, false);
            let end = bytes
                .windows(b"end_header\n".len())
                .position(|w| w == b"end_header\n")
                .unwrap()
                + b"end_header\n".len()
                + 5 * 3 * 8;
            bytes[end..end + 4].copy_from_slice(&if big {
                value.to_be_bytes()
            } else {
                value.to_le_bytes()
            });
            let got = parse_ply(&bytes);
            let old = got
                .as_ref()
                .is_ok_and(|m| same(m, &direct(Topology::PointList, false)));
            let selected = got == Err(err(reason));
            assert!(
                old ^ selected,
                "unexpected selected binary edge rejection {label}: {got:?}"
            );
            println!(
                "R70_PLY_EDGE_DOMAIN case={label} encoding={encoding} old={old} selected={selected} exact_diagnostic=true"
            );
            gaps += usize::from(!selected);
        }
    }
    assert_eq!(
        gaps, 0,
        "R70 selected edge scalar/index schema must fail closed"
    );
}
#[test]
fn r70_desired_explicit_edge_aggregate_preflight() {
    let edge_count = format!(
        "ply\nformat ascii 1.0\nelement vertex 1\n{XYZ}element edge {}\n{EDGE}end_header\n",
        (1usize << 24) + 1
    );
    let vertices = format!(
        "ply\nformat ascii 1.0\nelement vertex {}\n{XYZ}element vertex 1\n{XYZ}element edge 1\n{EDGE}end_header\n",
        1usize << 25
    );
    let edge_sum = format!(
        "ply\nformat ascii 1.0\nelement vertex 1\n{XYZ}element edge {}\n{EDGE}element edge 1\n{EDGE}end_header\n",
        1usize << 24
    );
    let mut gaps = 0;
    for (label, input, reason) in [
        ("indices", edge_count, "PLY edge index item limit"),
        ("vertices", vertices, "PLY edge vertex item limit"),
        ("aggregate_indices", edge_sum, "PLY edge index item limit"),
    ] {
        let got = parse_ply(input.as_bytes());
        let old = got == Err(err("the PLY file ends too early"));
        let selected = got == Err(err(reason));
        assert!(
            old ^ selected,
            "unexpected bounded preflight {label}: {got:?}"
        );
        println!("R70_PLY_EDGE_DOMAIN case={label} old={old} selected={selected} before_read=true");
        gaps += usize::from(!selected);
    }
    assert_eq!(
        gaps, 0,
        "R70 explicit edge aggregate limits must be checked before reads/reserves"
    );
}
