//! Independent native mesh PLY corner-UV interoperability fixtures.
//! Synthetic geometry; no upstream model files or implementation.
use tria_geometry::{MeshData, MeshFileError, Topology, parse_ply, to_ply};
use tria_math::Vec3;

const WEDGE: &str = "ply
format ascii 1.0
element vertex 4
property float x
property float y
property float z
property float s
property float t
element face 2
property list uchar int vertex_indices
property list uchar float texcoord
end_header
-.75 -.75 .25 0 0
.75 -.75 .25 0 0
.75 .75 .25 0 0
-.75 .75 .25 0 0
3 0 1 2 6 .25 .75 .25 .75 .25 .75
3 0 2 3 6 .75 .25 .75 .25 .75 .25
";
const BAKED: &str = "ply
format ascii 1.0
element vertex 6
property float x
property float y
property float z
property float s
property float t
element face 2
property list uchar int vertex_indices
end_header
-.75 -.75 .25 .25 .75
.75 -.75 .25 .25 .75
.75 .75 .25 .25 .75
-.75 -.75 .25 .75 .25
.75 .75 .25 .75 .25
-.75 .75 .25 .75 .25
3 0 1 2
3 3 4 5
";

const POS: [[f32; 3]; 4] = [
    [-0.75, -0.75, 0.25],
    [0.75, -0.75, 0.25],
    [0.75, 0.75, 0.25],
    [-0.75, 0.75, 0.25],
];
const FACES: [[i32; 3]; 2] = [[0, 1, 2], [0, 2, 3]];
const BOTTOM: [[f32; 2]; 2] = [[0.25, 0.75], [0.75, 0.25]];
const TOP: [[f32; 2]; 2] = [[0.25, 0.25], [0.75, 0.75]];

fn parse(s: &str) -> MeshData {
    parse_ply(s.as_bytes()).unwrap()
}
fn corners(mesh: &MeshData) -> Vec<(Vec3, [f32; 2])> {
    mesh.indices()
        .iter()
        .map(|&i| {
            let v = mesh.vertices()[i as usize];
            (v.position, v.uv)
        })
        .collect()
}
fn expected_corners() -> Vec<(Vec3, [f32; 2])> {
    FACES
        .into_iter()
        .zip(TOP)
        .flat_map(|(face, uv)| face.map(|i| (Vec3::from_array(POS[i as usize]), uv)))
        .collect()
}
fn reordered_ascii() -> String {
    WEDGE
        .replace(
            "property list uchar int vertex_indices\nproperty list uchar float texcoord",
            "property list uchar float texcoord\nproperty list uchar int vertex_indices",
        )
        .replace(
            "3 0 1 2 6 .25 .75 .25 .75 .25 .75",
            "6 .25 .75 .25 .75 .25 .75 3 0 1 2",
        )
        .replace(
            "3 0 2 3 6 .75 .25 .75 .25 .75 .25",
            "6 .75 .25 .75 .25 .75 .25 3 0 2 3",
        )
}

fn binary(big: bool, reverse: bool) -> Vec<u8> {
    let header = if reverse {
        reordered_ascii()
    } else {
        WEDGE.to_owned()
    };
    let end = header.find("end_header\n").unwrap() + "end_header\n".len();
    let encoding = if big {
        "binary_big_endian"
    } else {
        "binary_little_endian"
    };
    let mut bytes = header[..end].replace("ascii", encoding).into_bytes();
    let floats = |out: &mut Vec<u8>, values: &[f32]| {
        for &x in values {
            out.extend(if big {
                x.to_be_bytes()
            } else {
                x.to_le_bytes()
            });
        }
    };
    for p in POS {
        floats(&mut bytes, &p);
        floats(&mut bytes, &[0., 0.]);
    }
    for (face, uv) in FACES.into_iter().zip(BOTTOM) {
        let ids = |out: &mut Vec<u8>| {
            out.push(3);
            for i in face {
                out.extend(if big {
                    i.to_be_bytes()
                } else {
                    i.to_le_bytes()
                });
            }
        };
        let tex = |out: &mut Vec<u8>| {
            out.push(6);
            for _ in face {
                floats(out, &uv);
            }
        };
        if reverse {
            tex(&mut bytes);
            ids(&mut bytes);
        } else {
            ids(&mut bytes);
            tex(&mut bytes);
        }
    }
    bytes
}

#[test]
fn r57_prior_baked_vertex_uv_and_point_cloud() {
    let mesh = parse(BAKED);
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.vertices().len(), 6);
    assert_eq!(mesh.triangle_count(), 2);
    assert_eq!(corners(&mesh), expected_corners());
    assert!(mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
    assert!(mesh.colors().is_none());
    let cloud = parse(
        "ply\nformat ascii 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nproperty float s\nproperty float t\nend_header\n0 0 0 .25 .75\n1 2 3 .75 .25\n",
    );
    assert_eq!(cloud.topology(), Topology::PointList);
    assert_eq!(cloud.indices(), [0, 1]);
    assert_eq!(cloud.vertices()[0].uv, TOP[0]);
    assert_eq!(cloud.vertices()[1].uv, TOP[1]);
    let reimport = parse_ply(&to_ply(&mesh).unwrap()).unwrap();
    assert_eq!(corners(&reimport), expected_corners());
    assert_eq!(mesh.bounds(), reimport.bounds());
    println!("R57 prior baked corners=6 triangles=2 point_uv_exact=true ply_export_exact=true");
}

fn area(mesh: &MeshData) -> f32 {
    mesh.indices()
        .as_chunks::<3>()
        .0
        .iter()
        .map(|tri| {
            let [a, b, c] = tri.map(|i| mesh.vertices()[i as usize].position);
            (b - a).cross(c - a).z * 0.5
        })
        .sum()
}

const CONCAVE_HEADER: &str = "ply\nformat ascii 1.0\nelement vertex 5\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\n";
const CONCAVE_VERTICES: &str = "0 0 0\n2 0 0\n2 2 0\n1 1 0\n0 2 0\n";
fn concave(wedge: bool) -> String {
    let prop = if wedge {
        "property list uchar float texcoord\n"
    } else {
        ""
    };
    let uv = if wedge {
        " 10 0 0 1 0 1 1 .5 .5 0 1"
    } else {
        ""
    };
    format!("{CONCAVE_HEADER}{prop}end_header\n{CONCAVE_VERTICES}5 0 1 2 3 4{uv}\n")
}

#[test]
fn r57_prior_strip_concave_and_invalid_boundaries() {
    let strip = parse(
        "ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement tristrips 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n1 1 0\n4 0 1 2 3\n",
    );
    assert_eq!(strip.indices(), [0, 1, 2, 1, 3, 2]);
    assert_eq!(area(&strip), 1.);
    let plain = parse(&concave(false));
    assert_eq!(plain.triangle_count(), 3);
    assert_eq!(area(&plain), 3.);
    assert!(plain.vertices().iter().all(|v| v.uv == [0.; 2]));
    let malformed = WEDGE.replace("3 0 1 2 6", "3 0 1 9 6");
    assert!(matches!(
        parse_ply(malformed.as_bytes()),
        Err(MeshFileError::Format(_))
    ));
    let binary = binary(false, true);
    assert!(matches!(
        parse_ply(&binary[..binary.len() - 1]),
        Err(MeshFileError::Format(_))
    ));
    println!("R57 prior strip_area=1 concave_area=3 legacy_bounds_and_truncation_rejected=true");
}

#[test]
fn r57_desired_triangle_corner_uvs_all_encodings_and_property_orders() {
    let mut cases = vec![
        ("ascii-indices-first", WEDGE.as_bytes().to_vec()),
        ("ascii-uv-first", reordered_ascii().into_bytes()),
    ];
    for (name, big, reverse) in [
        ("little-indices-first", false, false),
        ("little-uv-first", false, true),
        ("big-indices-first", true, false),
        ("big-uv-first", true, true),
    ] {
        cases.push((name, binary(big, reverse)));
    }
    let baked = parse(BAKED);
    assert_eq!(corners(&baked), expected_corners());
    let mut mismatches = 0;
    for (name, bytes) in cases {
        let mesh = parse_ply(&bytes).unwrap();
        assert_eq!(mesh.topology(), Topology::TriangleList);
        assert_eq!(mesh.triangle_count(), 2);
        assert_eq!(mesh.bounds(), baked.bounds());
        assert!(mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
        let c = corners(&mesh);
        assert_eq!(
            c.iter().map(|v| v.0).collect::<Vec<_>>(),
            expected_corners().iter().map(|v| v.0).collect::<Vec<_>>()
        );
        let diff = c
            .iter()
            .zip(expected_corners())
            .filter(|(a, b)| **a != *b)
            .count();
        println!(
            "R57 triangle name={name} source_vertices={} corner_diff={diff} uv0={:?} uv3={:?}",
            mesh.vertices().len(),
            c[0].1,
            c[3].1
        );
        mismatches += usize::from(diff != 0 || mesh.vertices().len() != 6);
    }
    assert_eq!(
        mismatches, 0,
        "R57 complete face-corner UV rows must override vertex UV and split exactly the two shared corners"
    );
}

#[test]
fn r57_desired_polygon_corner_mapping_and_shared_no_seam() {
    const QUAD: &str = "ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nend_header\n0 0 0\n1 0 0\n1 1 0\n0 1 0\n4 0 1 2 3 8 0 0 1 0 1 1 0 1\n";
    let q = parse(QUAD);
    assert_eq!(q.triangle_count(), 2);
    assert_eq!(area(&q), 1.);
    assert_eq!(q.vertices().len(), 4);
    let q_uv = [[0., 1.], [1., 1.], [1., 0.], [0., 1.], [1., 0.], [0., 0.]];
    let q_actual: Vec<_> = corners(&q).iter().map(|v| v.1).collect();
    let q_diff = q_actual.iter().zip(q_uv).filter(|(a, b)| **a != *b).count();
    let plain = parse(&concave(false));
    let with = parse(&concave(true));
    assert_eq!(with.triangle_count(), plain.triangle_count());
    assert_eq!(area(&with), 3.);
    assert_eq!(with.vertices().len(), 5);
    assert_eq!(
        corners(&with).iter().map(|c| c.0).collect::<Vec<_>>(),
        corners(&plain).iter().map(|c| c.0).collect::<Vec<_>>()
    );
    let n_diff = corners(&with)
        .iter()
        .filter(|(p, uv)| *uv != [p.x * 0.5, 1. - p.y * 0.5])
        .count();
    // Different source faces with the same UV at each shared position do not create a seam.
    let shared = WEDGE
        .replace("3 0 1 2 6 .25 .75 .25 .75 .25 .75", "3 0 1 2 6 0 0 1 0 1 1")
        .replace("3 0 2 3 6 .75 .25 .75 .25 .75 .25", "3 0 2 3 6 0 0 1 1 0 1");
    let s = parse(&shared);
    assert_eq!(s.vertices().len(), 4);
    let s_diff = corners(&s)
        .iter()
        .filter(|(p, uv)| {
            *uv != [
                if p.x < 0. { 0. } else { 1. },
                if p.y < 0. { 1. } else { 0. },
            ]
        })
        .count();
    println!(
        "R57 polygons quad_diff={q_diff} concave_diff={n_diff} shared_diff={s_diff} shared_vertices={} triangles={}",
        s.vertices().len(),
        s.triangle_count()
    );
    assert_eq!(
        [q_diff, n_diff, s_diff],
        [0; 3],
        "R57 face-local corner order must survive triangulation without manufacturing seams"
    );
}

const FOLDED_POS: [[f32; 3]; 4] = [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]];
const FOLDED_COLORS: [[u8; 4]; 4] = [
    [255, 0, 0, 64],
    [0, 255, 0, 128],
    [0, 0, 255, 192],
    [255, 255, 255, 255],
];
const FOLDED_AUTHORED: [[f32; 3]; 4] = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.], [-1., 0., 0.]];
fn folded(with_uv: bool, authored: bool) -> String {
    use std::fmt::Write as _;
    let mut s="ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\n".to_owned();
    if authored {
        s.push_str("property float nx\nproperty float ny\nproperty float nz\n");
    }
    s.push_str("property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nelement face 2\nproperty list uchar int vertex_indices\n");
    if with_uv {
        s.push_str("property list uchar float texcoord\n");
    }
    s.push_str("end_header\n");
    for (i, [x, y, z]) in FOLDED_POS.into_iter().enumerate() {
        write!(s, "{x} {y} {z}").unwrap();
        if authored {
            let [nx, ny, nz] = FOLDED_AUTHORED[i];
            write!(s, " {nx} {ny} {nz}").unwrap();
        }
        let [r, g, b, a] = FOLDED_COLORS[i];
        writeln!(s, " {r} {g} {b} {a}").unwrap();
    }
    if with_uv {
        s.push_str("3 0 1 2 6 .25 .75 .25 .75 .25 .75\n3 0 3 1 6 .75 .25 .75 .25 .75 .25\n");
    } else {
        s.push_str("3 0 1 2\n3 0 3 1\n");
    }
    s
}

#[test]
fn r57_desired_seam_split_preserves_source_normals_and_rgba() {
    let a = std::f32::consts::FRAC_1_SQRT_2;
    let normals = [Vec3::new(0., a, a), Vec3::new(0., a, a), Vec3::Z, Vec3::Y];
    let mut bad = 0;
    for authored in [false, true] {
        let original = parse(&folded(false, authored));
        let mesh = parse(&folded(true, authored));
        assert_eq!(mesh.bounds(), original.bounds());
        let colors = mesh.colors().unwrap();
        let old_colors = original.colors().unwrap();
        let indices = [0, 1, 2, 0, 3, 1];
        assert_eq!(mesh.indices().len(), indices.len());
        let mut diff = 0;
        for (corner, (&i, source)) in mesh.indices().iter().zip(indices).enumerate() {
            let vertex = mesh.vertices()[i as usize];
            let expect_normal = if authored {
                Vec3::from_array(FOLDED_AUTHORED[source])
            } else {
                normals[source]
            };
            assert_eq!(vertex.position, Vec3::from_array(FOLDED_POS[source]));
            assert!((original.vertices()[source].normal - expect_normal).length() <= 1e-6);
            assert_eq!(vertex.normal, original.vertices()[source].normal);
            assert_eq!(colors[i as usize], old_colors[source]);
            let [r, g, b, a] = FOLDED_COLORS[source].map(|v| (f64::from(v) / 255.) as f32);
            assert_eq!(colors[i as usize], [r, g, b, a]);
            diff += usize::from(vertex.uv != TOP[corner / 3]);
        }
        println!(
            "R57 folded authored={authored} corner_diff={diff} vertices={} normals_colors_exact=true",
            mesh.vertices().len()
        );
        bad += usize::from(diff != 0 || mesh.vertices().len() != 6);
    }
    assert_eq!(
        bad, 0,
        "R57 UV seam duplicates must preserve pre-split source smooth/authored normals and RGBA"
    );
}

fn selected_row(properties: &str, row: &str) -> String {
    format!(
        "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\n{properties}end_header\n0 0 0\n1 0 0\n0 1 0\n{row}\n"
    )
}

#[test]
fn r57_desired_selected_corner_uv_malformed_records_reject() {
    const PROPS: &str =
        "property list uchar int vertex_indices\nproperty list uchar double texcoord\n";
    let duplicate = format!("{PROPS}property list uchar double texcoord\n");
    let cases = [
        ("short", PROPS, "3 0 1 2 4 0 0 1 0"),
        ("long", PROPS, "3 0 1 2 8 0 0 1 0 1 1 0 1"),
        ("nan", PROPS, "3 0 1 2 6 NaN 0 1 0 1 1"),
        ("overflow", PROPS, "3 0 1 2 6 1e300 0 1 0 1 1"),
        ("fractional-index", PROPS, "3 .5 1 2 6 0 0 1 0 1 1"),
        ("fractional-count", PROPS, "3 0 1 2 6.5 0 0 1 0 1 1"),
        (
            "duplicate",
            &duplicate,
            "3 0 1 2 6 0 0 1 0 1 1 6 0 0 1 0 1 1",
        ),
        (
            "missing-index",
            "property list uchar double texcoord\n",
            "6 0 0 1 0 1 1",
        ),
    ];
    let mut gap = 0;
    for (name, prop, row) in cases {
        let result = parse_ply(selected_row(prop, row).as_bytes());
        let typed = matches!(result, Err(MeshFileError::Format(_)));
        println!(
            "R57 malformed name={name} typed={typed} accepted={}",
            result.is_ok()
        );
        gap += usize::from(!typed);
    }
    assert_eq!(
        gap, 0,
        "R57 selected PLY face UV records require complete finite pairs and integral counts/indices"
    );
}

#[test]
fn r57_desired_split_uv_survives_existing_vertex_ply_export() {
    let source = parse(WEDGE);
    let encoded = to_ply(&source).unwrap();
    let restored = parse_ply(&encoded).unwrap();
    assert_eq!(restored.bounds(), source.bounds());
    assert_eq!(corners(&restored), corners(&source));
    let difference = corners(&restored)
        .iter()
        .zip(expected_corners())
        .filter(|(a, b)| **a != *b)
        .count();
    println!(
        "R57 mesh PLY reexport bytes={} desired_corner_diff={difference} vertices={}",
        encoded.len(),
        restored.vertices().len()
    );
    assert_eq!(
        difference, 0,
        "R57 vertex-UV PLY export must retain admitted face-corner UV mappings"
    );
}
