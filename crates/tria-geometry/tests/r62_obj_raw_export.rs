//! Native OBJ writer topology witnesses: independent self-authored reference text.
use tria_geometry::{MeshData, MeshError, Topology, Vertex, parse_ply, to_obj, to_ply, to_stl};
use tria_math::Vec3;

const TRIANGLE: &str = "# Tria.rs\nv 0 0 0.25\nv 0.5 0 0.25\nv 0 0.5 0.25\nvt 0 1\nvt 0.5 0.5\nvt 1 0.25\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nf 1/1/1 2/2/2 3/3/3\n";
const POINT_POS: [[f32; 3]; 5] = [
    [-0.75, 0.25, 0.25],
    [-0.25, -0.25, 0.25],
    [0.25, 0.25, 0.25],
    [0.75, -0.25, 0.25],
    [9., 9., 0.25],
];
const POINT_INDEX: [u32; 5] = [3, 1, 3, 0, 2];
const POINT_OBJ: &str = "# Tria.rs\nv -0.75 0.25 0.25\nv -0.25 -0.25 0.25\nv 0.25 0.25 0.25\nv 0.75 -0.25 0.25\nv 9 9 0.25\np 4\np 2\np 4\np 1\np 3\n";
const LINE_POS: [[f32; 3]; 6] = [
    [-0.875, -0.5, 0.25],
    [-0.625, 0.5, 0.25],
    [-0.375, -0.5, 0.25],
    [0.375, 0.5, 0.25],
    [0.875, -0.5, 0.25],
    [9., 9., 0.25],
];
const LINE_UV: [[f32; 2]; 6] = [
    [0., 0.25],
    [0.25, 0.75],
    [0.5, 0.25],
    [0.75, 0.75],
    [1., 0.25],
    [0.5, 0.5],
];
const LINE_INDEX: [u32; 8] = [1, 0, 0, 2, 4, 3, 4, 3];
const LINE_OBJ: &str = "# Tria.rs\nv -0.875 -0.5 0.25\nv -0.625 0.5 0.25\nv -0.375 -0.5 0.25\nv 0.375 0.5 0.25\nv 0.875 -0.5 0.25\nv 9 9 0.25\nvt 0 0.75\nvt 0.25 0.25\nvt 0.5 0.75\nvt 0.75 0.25\nvt 1 0.75\nvt 0.5 0.5\nl 2/2 1/1\nl 1/1 3/3\nl 5/5 4/4\nl 5/5 4/4\n";

fn vertices(pos: &[[f32; 3]], uv: &[[f32; 2]]) -> Vec<Vertex> {
    assert_eq!(pos.len(), uv.len());
    pos.iter()
        .zip(uv)
        .map(|(p, &uv)| Vertex {
            position: Vec3::new(p[0], p[1], p[2]),
            normal: Vec3::Z,
            uv,
        })
        .collect()
}

fn triangle() -> MeshData {
    MeshData::from_vertices(
        vertices(
            &[[0., 0., 0.25], [0.5, 0., 0.25], [0., 0.5, 0.25]],
            &[[0., 0.], [0.5, 0.5], [1., 0.75]],
        ),
        vec![0, 1, 2],
    )
    .unwrap()
}

fn point() -> MeshData {
    MeshData::from_points(
        vertices(&POINT_POS, &[[0.25, 0.75]; 5]),
        POINT_INDEX.to_vec(),
    )
    .unwrap()
}

fn line() -> MeshData {
    MeshData::from_lines(vertices(&LINE_POS, &LINE_UV), LINE_INDEX.to_vec()).unwrap()
}

fn probe(label: &str, result: &Result<String, MeshError>) {
    match result {
        Ok(text) => println!("R62 OBJ probe {label}: Ok(bytes={})", text.len()),
        Err(e) => println!("R62 OBJ probe {label}: Err({e:?})"),
    }
}

fn records<'a>(text: &'a str, prefix: &str) -> Vec<&'a str> {
    text.lines().filter(|l| l.starts_with(prefix)).collect()
}

// Independent display conversion, intentionally f64. The existing OBJ
// writer's RGB policy is retained; decimal roundoff is not an alpha contract.
fn srgb(linear: f32) -> f64 {
    let x = f64::from(linear);
    if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    }
}

fn rgb_rows(text: &str, mesh: &MeshData) {
    let rows = records(text, "v ");
    let colors = mesh.colors().unwrap();
    assert_eq!(rows.len(), mesh.vertices().len());
    for ((row, v), rgba) in rows.iter().zip(mesh.vertices()).zip(colors) {
        let fields: Vec<_> = row.split_whitespace().collect();
        assert_eq!(fields.len(), 7, "OBJ writer keeps only RGB");
        let pos = [fields[1], fields[2], fields[3]].map(|x| x.parse::<f32>().unwrap());
        assert_eq!(pos, v.position.to_array());
        for i in 0..3 {
            let display = fields[i + 4].parse::<f64>().unwrap();
            assert!((display - srgb(rgba[i])).abs() < 1e-5);
        }
    }
}

#[test]
fn r62_prior_triangle_obj_complete_bytes_empty_and_rgb_policy() {
    let mut mesh = triangle();
    let text = to_obj(&mesh).unwrap();
    assert_eq!(text.as_bytes(), TRIANGLE.as_bytes());
    assert_eq!(text.len(), 122);
    let empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    assert_eq!(to_obj(&empty).unwrap(), "# Tria.rs\n");
    let vertex_only = MeshData::from_vertices(mesh.vertices().to_vec(), Vec::new()).unwrap();
    assert_eq!(
        to_obj(&vertex_only).unwrap(),
        TRIANGLE.strip_suffix("f 1/1/1 2/2/2 3/3/3\n").unwrap()
    );
    mesh.set_colors(Some(vec![
        [0.2, 0.5, 0.05, 0.4],
        [1., 0., 0., 0.75],
        [0., 0., 1., 1.],
    ]))
    .unwrap();
    let colored = to_obj(&mesh).unwrap();
    rgb_rows(&colored, &mesh);
    assert_eq!(records(&colored, "vt "), records(TRIANGLE, "vt "));
    assert_eq!(records(&colored, "vn "), records(TRIANGLE, "vn "));
    assert_eq!(records(&colored, "f "), records(TRIANGLE, "f "));
    println!(
        "R62 prior triangle exact bytes=122 empty_header=true vertex_only_v_vt_vn=true rgb_only=true"
    );
    // Guard retains this actual old color-conversion witness. The test above
    // establishes independent numeric correctness rather than guessing decimals.
    println!(
        "R62 prior triangle colored v rows={:?}",
        records(&colored, "v ")
    );
}

#[test]
fn r62_prior_empty_invalid_and_non_obj_formats_unchanged() {
    let p = point();
    let l = line();
    assert_eq!(to_stl(&p).unwrap_err(), MeshError::InvalidIndexCount);
    assert_eq!(to_stl(&l).unwrap_err(), MeshError::InvalidIndexCount);
    assert_eq!(to_ply(&l).unwrap_err(), MeshError::InvalidIndexCount);
    // PLY's historical point export writes all vertex rows, without indices.
    let ply = parse_ply(&to_ply(&p).unwrap()).unwrap();
    assert_eq!(ply.topology(), Topology::PointList);
    assert_eq!(ply.indices(), &[0, 1, 2, 3, 4]);
    assert_eq!(ply.vertices().len(), POINT_POS.len());
    for (v, pos) in ply.vertices().iter().zip(POINT_POS) {
        assert_eq!(v.position.to_array(), pos);
    }
    for topology in [Topology::PointList, Topology::LineList] {
        for vs in [Vec::new(), p.vertices().to_vec()] {
            let mesh = MeshData::from_vertices_with_topology(vs, Vec::new(), topology).unwrap();
            assert_eq!(to_obj(&mesh).unwrap_err(), MeshError::InvalidIndexCount);
        }
    }
    assert_eq!(
        MeshData::from_lines(l.vertices().to_vec(), vec![0]).unwrap_err(),
        MeshError::InvalidIndexCount
    );
    assert_eq!(
        MeshData::from_lines(l.vertices().to_vec(), vec![0, 6]).unwrap_err(),
        MeshError::IndexOutOfBounds
    );
    assert_eq!(
        MeshData::from_points(p.vertices().to_vec(), vec![5]).unwrap_err(),
        MeshError::IndexOutOfBounds
    );
    println!(
        "R62 prior empty raw OBJ errors=4, malformed index constructors=3, STL errors=2, PLY line error and all source points exact"
    );
}

#[test]
fn r62_desired_point_obj_complete_ordered_bytes() {
    let mesh = point();
    assert_eq!(mesh.indices(), POINT_INDEX);
    let result = to_obj(&mesh);
    probe("point", &result);
    let text = result.expect("R62 explicit indexed point OBJ writer must succeed");
    assert_eq!(text.as_bytes(), POINT_OBJ.as_bytes());
    assert_eq!(text.len(), 113);
    assert_eq!(mesh.indices(), POINT_INDEX);
    assert_eq!(mesh.vertices().len(), 5);
    println!(
        "R62 exact point OBJ source vertices=5 occurrences=5 unique=4 no_uv_normal_face_line=true"
    );
}

#[test]
fn r62_desired_line_obj_complete_pairs_and_uv_bytes() {
    let mesh = line();
    assert_eq!(mesh.indices(), LINE_INDEX);
    let result = to_obj(&mesh);
    probe("line", &result);
    let text = result.expect("R62 explicit indexed line OBJ writer must succeed");
    assert_eq!(text.as_bytes(), LINE_OBJ.as_bytes());
    assert_eq!(text.len(), 221);
    assert_eq!(mesh.indices(), LINE_INDEX);
    assert_eq!(mesh.vertices().len(), 6);
    println!(
        "R62 exact line OBJ source vertices=6 segments=4 repeated_pair=true no_bridge=true UV_flip=true"
    );
}

#[test]
fn r62_desired_raw_point_and_line_rgb_only_writer() {
    let mut p = point();
    let mut l = line();
    p.set_colors(Some(vec![
        [1., 0., 0., 1.],
        [0.2, 0.5, 0.05, 0.4],
        [0., 0., 1., 0.5],
        [1., 1., 1., 0.75],
        [0., 1., 0., 0.25],
    ]))
    .unwrap();
    l.set_colors(Some(vec![
        [1., 0., 0., 1.],
        [1., 1., 1., 0.8],
        [0.2, 0.5, 0.05, 0.4],
        [0., 0., 1., 0.5],
        [1., 1., 0., 1.],
        [0., 1., 0., 0.25],
    ]))
    .unwrap();
    let a = to_obj(&p);
    let b = to_obj(&l);
    probe("point-rgb", &a);
    probe("line-rgb", &b);
    let a = a.expect("R62 point RGB-only OBJ writer must succeed");
    let b = b.unwrap();
    rgb_rows(&a, &p);
    rgb_rows(&b, &l);
    assert_eq!(records(&a, "p "), records(POINT_OBJ, "p "));
    assert_eq!(records(&b, "l "), records(LINE_OBJ, "l "));
    assert_eq!(records(&b, "vt "), records(LINE_OBJ, "vt "));
    for text in [&a, &b] {
        assert!(records(text, "vn ").is_empty());
        assert!(records(text, "f ").is_empty());
    }
    assert!(records(&a, "vt ").is_empty());
    assert!(records(&a, "l ").is_empty());
    assert!(records(&b, "p ").is_empty());
    println!(
        "R62 exact raw RGB-only writer all source rows, display conversion tolerance, alpha not emitted"
    );
}
