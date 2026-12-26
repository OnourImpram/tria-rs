//! Native OBJ continuation CPU and ordinary GLB interoperability controls.
#![cfg(feature = "assets")]

use tria::{ImportError, assets, export::GlbExport, prelude::*};

const H: &str = "o shape\nv -0.75 -0.5 0.25 1 0 0\nv -0.25 -0.5 0.25 0 1 0\nv -0.25 0.5 0.25 0 0 1\nv -0.75 0.5 0.25 1 1 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\n";
const FACE: &str = "f 1/1/1 2/2/1 3/3/1\n";
const FACE_CONT: &str = "f 1/1/1 2/2/1 \\\n 3/3/1\n";
const LINE: &str = "l -4/-4 -3/-3 -2/-2\n";
const LINE_CONT: &str = "l -4/-4 \\\n -3/-3 \\\n -2/-2\n";
const POINT: &str = "p -3 -1 -3\n";
const POINT_CONT: &str = "p -3 \\\n -1 -3\n";
const POS: [[f32; 3]; 4] = [
    [-0.75, -0.5, 0.25],
    [-0.25, -0.5, 0.25],
    [-0.25, 0.5, 0.25],
    [-0.75, 0.5, 0.25],
];
const UV: [[f32; 2]; 4] = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
const RGB: [[f32; 4]; 4] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 1.],
    [1.; 4],
];

fn direct(topology: Topology) -> MeshData {
    let (source, indices): (&[usize], &[u32]) = match topology {
        Topology::TriangleList => (&[0, 1, 2], &[0, 1, 2]),
        Topology::LineList => (&[0, 1, 2], &[0, 1, 1, 2]),
        Topology::PointList => (&[1, 3], &[0, 1, 0]),
    };
    let vertices = source
        .iter()
        .map(|&s| Vertex {
            position: Vec3::new(POS[s][0], POS[s][1], POS[s][2]),
            normal: if topology == Topology::TriangleList {
                Vec3::Z
            } else {
                Vec3::ZERO
            },
            uv: if topology == Topology::PointList {
                [0.; 2]
            } else {
                UV[s]
            },
        })
        .collect();
    let mut mesh =
        MeshData::from_vertices_with_topology(vertices, indices.to_vec(), topology).unwrap();
    mesh.set_colors(Some(source.iter().map(|&s| RGB[s]).collect()))
        .unwrap();
    mesh
}

fn stage(mesh: MeshData) -> Stage {
    let mut s = Stage::default();
    let mesh = s.meshes.insert(mesh);
    let material = s.materials.insert(Material::default());
    let node = s.scene.add_root(Node::new("shape")).unwrap();
    s.attach(node, mesh, material).unwrap();
    s
}
fn render(stage: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [1.; 3];
    f.sun.color = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(97, 73).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}
fn coverage(fb: &SoftwareFramebuffer, topology: Topology) -> usize {
    let covered: Vec<_> = fb
        .depth()
        .iter()
        .enumerate()
        .filter(|(_, d)| **d < 1.)
        .map(|(i, _)| i)
        .collect();
    assert!(!covered.is_empty());
    match topology {
        Topology::PointList => assert_eq!(covered.len(), 2),
        Topology::LineList => assert!(covered.len() > 20),
        Topology::TriangleList => assert!(covered.len() > 100),
    }
    assert!(
        covered
            .iter()
            .all(|&i| (fb.depth()[i] - 0.25).abs() < 1e-5 && fb.pixels()[i][3] == 255)
    );
    assert!(
        covered
            .iter()
            .any(|&i| fb.pixels()[i][..3].iter().any(|&c| c > 20))
    );
    covered.len()
}
fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer, topology: Topology) -> usize {
    let count = coverage(a, topology);
    assert_eq!(coverage(b, topology), count);
    assert_eq!(a.pixels(), b.pixels());
    assert_eq!(a.depth(), b.depth());
    count
}
fn same_mesh(a: &MeshData, b: &MeshData) {
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.vertices(), b.vertices());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.colors(), b.colors());
}
fn imported_mesh(a: &Imported) -> &MeshData {
    assert_eq!(a.nodes.len(), 1);
    let bindings = a.stage.node_bindings(a.nodes[0].unwrap());
    assert_eq!(bindings.len(), 1);
    a.stage.meshes.get(bindings[0].mesh).unwrap()
}
fn glb_roundtrip(s: &Stage, mesh: &MeshData, fb: &SoftwareFramebuffer) -> usize {
    let glb = GlbExport::new(s).to_bytes().unwrap();
    assert_eq!(&glb[..4], b"glTF");
    let a = assets::load_glb(&glb).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    same_mesh(&p.mesh, mesh);
    assert_eq!(p.colors.as_deref(), mesh.colors());
    // The ordinary writer also serializes Stage's default directional sun.
    // Rendering above changes an extracted Frame, not that authored Stage.
    // Validate the exact geometry/light source ordinals separately instead
    // of asking the direct OBJ one-node helper to accept a GLB scene.
    assert_eq!(a.nodes.len(), 2);
    assert_eq!(a.nodes[0].name, "shape");
    assert_eq!(a.nodes[0].mesh, Some(0));
    assert_eq!(a.nodes[0].light, None);
    assert_eq!(a.nodes[1].name, "sun");
    assert_eq!(a.nodes[1].mesh, None);
    assert_eq!(a.nodes[1].light, Some(0));
    assert_eq!(a.lights.len(), 1);
    let reopen = Imported::glb(&glb).unwrap();
    assert_eq!(reopen.nodes.len(), 2);
    let geometry = reopen.nodes[0].unwrap();
    let sun = reopen.nodes[1].unwrap();
    assert_ne!(geometry, sun);
    let bindings = reopen.stage.node_bindings(geometry);
    assert_eq!(bindings.len(), 1);
    assert!(reopen.stage.node_bindings(sun).is_empty());
    same_mesh(reopen.stage.meshes.get(bindings[0].mesh).unwrap(), mesh);
    exact(&render(&reopen.stage, 4), fb, mesh.topology());
    glb.len()
}

fn ordinary(topology: Topology, record: &str) -> (MeshData, SoftwareFramebuffer, usize) {
    let mesh = direct(topology);
    let stage = stage(mesh.clone());
    let fb = render(&stage, 1);
    let one = Imported::obj(&format!("{H}{record}")).unwrap();
    same_mesh(imported_mesh(&one), &mesh);
    exact(&render(&one.stage, 4), &fb, topology);
    glb_roundtrip(&one.stage, &mesh, &fb);
    let bytes = glb_roundtrip(&stage, &mesh, &fb);
    (mesh, fb, bytes)
}

fn probe(label: &str, result: &Result<Imported, ImportError>) {
    match result {
        Ok(_) => println!("R63 facade probe {label}: Ok"),
        Err(ImportError::Asset(e)) => println!("R63 facade probe {label}: Err({e:?})"),
        Err(e) => panic!("unexpected OBJ facade failure: {e:?}"),
    }
}

#[test]
fn r63_prior_ordinary_native_cpu_and_glb_controls() {
    for (label, topology, record) in [
        ("face", Topology::TriangleList, FACE),
        ("line", Topology::LineList, LINE),
        ("point", Topology::PointList, POINT),
    ] {
        let (mesh, fb, bytes) = ordinary(topology, record);
        println!(
            "R63 prior CPU {label}: coverage={} GLB bytes={bytes} indices={} color_diff=0 depth_diff=0",
            coverage(&fb, topology),
            mesh.indices().len()
        );
    }
}

fn continued(label: &str, topology: Topology, plain: &str, joined: &str) {
    let (mesh, expected, _) = ordinary(topology, plain);
    println!(
        "R63 desired CPU {label}: prior coverage={}",
        coverage(&expected, topology)
    );
    let source = format!("{H}{joined}");
    let a = Imported::obj(&source);
    let b = Imported::obj(&source.replace('\n', "\r\n"));
    probe(&format!("{label}-lf"), &a);
    probe(&format!("{label}-crlf"), &b);
    let mut observed = None;
    for result in [a, b] {
        let got = result.expect("R63 continued OBJ facade must import");
        same_mesh(imported_mesh(&got), &mesh);
        let cov = exact(&render(&got.stage, 1), &expected, topology);
        exact(&render(&got.stage, 4), &expected, topology);
        let bytes = glb_roundtrip(&got.stage, &mesh, &expected);
        let witness = (cov, bytes);
        if let Some(previous) = observed {
            assert_eq!(previous, witness);
        }
        observed = Some(witness);
    }
    let (cov, bytes) = observed.unwrap();
    println!(
        "R63 exact CPU {label}: coverage={cov} GLB bytes={bytes} indices={} LF/CRLF workers1/4 color_diff=0 depth_diff=0",
        mesh.indices().len()
    );
}

#[test]
fn r63_desired_face_native_cpu_and_glb() {
    continued("face", Topology::TriangleList, FACE, FACE_CONT);
}
#[test]
fn r63_desired_line_native_cpu_and_glb() {
    continued("line", Topology::LineList, LINE, LINE_CONT);
}
#[test]
fn r63_desired_point_native_cpu_and_glb() {
    continued("point", Topology::PointList, POINT, POINT_CONT);
}
