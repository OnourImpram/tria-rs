//! Same-backend native CPU and ordinary GLB proof for a tiny aliased PLY triangle.
#![cfg(feature = "assets")]
use tria::{
    assets,
    export::GlbExport,
    geometry::{MeshFileError, parse_ply},
    prelude::*,
};

const HEADER: &str = "ply\nformat ascii 1.0\nelement vertex 3\n";
const STANDARD: &str = "property float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\nproperty uchar red\nproperty uchar green\nproperty uchar blue\n";
const ALIASES: &str = "property float posx\nproperty float posy\nproperty float posz\nproperty float normalx\nproperty float normaly\nproperty float normalz\nproperty float tx\nproperty float ty\nproperty uchar diffuse_r\nproperty uchar diffuse_g\nproperty uchar diffuse_b\n";
const BODY: &str = "element face 1\nproperty list uchar int vertex_indices\nend_header\n-.75 -.5 .25 1 0 0 .125 .25 255 0 0\n.75 -.5 .25 0 1 0 .75 .5 0 255 0\n-.75 .5 .25 0 0 1 .25 .875 0 0 255\n3 0 1 2\n";
const POSITION_REQUIRED: &str = "PLY element `vertex` needs the properties x, y and z";
const POS: [[f32; 3]; 3] = [[-0.75, -0.5, 0.25], [0.75, -0.5, 0.25], [-0.75, 0.5, 0.25]];
const NORMAL: [[f32; 3]; 3] = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]];
const UV: [[f32; 2]; 3] = [[0.125, 0.75], [0.75, 0.5], [0.25, 0.125]];
const COLORS: [[f32; 4]; 3] = [[1., 0., 0., 1.], [0., 1., 0., 1.], [0., 0., 1., 1.]];
fn direct() -> MeshData {
    let vertices = POS
        .into_iter()
        .zip(NORMAL)
        .zip(UV)
        .map(|((p, n), uv)| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::from_array(n),
            uv,
        })
        .collect();
    MeshData::from_vertices(vertices, vec![0, 1, 2])
        .unwrap()
        .with_colors(COLORS.to_vec())
        .unwrap()
}
fn same(a: &MeshData, b: &MeshData) -> bool {
    a.topology() == b.topology()
        && a.vertices() == b.vertices()
        && a.indices() == b.indices()
        && a.colors() == b.colors()
}
fn stage(mesh: MeshData) -> Stage {
    let mut s = Stage::default();
    let mesh = s.meshes.insert(mesh);
    let material = s.materials.insert(Material {
        unlit: true,
        ..Material::default()
    });
    let n = s
        .scene
        .add_root(Node::new("aliased vertex triangle"))
        .unwrap();
    s.attach(n, mesh, material).unwrap();
    s
}
fn render(s: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = s.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(97, 73).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}
fn equal(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert_eq!(a.depth(), b.depth());
}
fn nonvacuous(a: &SoftwareFramebuffer) -> usize {
    let n = a.depth().iter().filter(|&&d| d < 1.).count();
    assert!(n > 500);
    let channels = (0..3)
        .map(|i| a.pixels().iter().filter(|p| p[i] > 64).count())
        .collect::<Vec<_>>();
    assert!(channels.iter().all(|&count| count > 100));
    n
}
fn proof(
    mesh: MeshData,
    expected: &MeshData,
    truth: &Stage,
    reference: &SoftwareFramebuffer,
) -> (usize, usize) {
    assert!(same(&mesh, expected));
    let s = stage(mesh);
    let one = render(&s, 1);
    let four = render(&s, 4);
    equal(reference, &one);
    equal(&one, &four);
    let n = nonvacuous(&one);
    let bytes = GlbExport::new(&s).to_bytes().unwrap();
    assert_eq!(bytes, GlbExport::new(truth).to_bytes().unwrap());
    assert_eq!(&bytes[..4], b"glTF");
    let a = assets::load_glb(&bytes).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert!(same(&p.mesh, expected));
    assert_eq!(p.colors.as_deref(), expected.colors());
    (n, bytes.len())
}
fn canonical_proof() -> (MeshData, Stage, SoftwareFramebuffer, usize, usize) {
    let expected = direct();
    let truth = stage(expected.clone());
    let reference = render(&truth, 1);
    equal(&reference, &render(&truth, 4));
    let wire = format!("{HEADER}{STANDARD}{BODY}");
    let mesh = parse_ply(wire.as_bytes()).unwrap();
    let (n, b) = proof(mesh, &expected, &truth, &reference);
    (expected, truth, reference, n, b)
}
#[test]
fn r73_prior_canonical_ply_cpu_glb() {
    let (_, _, _, n, b) = canonical_proof();
    println!(
        "R73_PLY_FACADE case=canonical state=healthy coverage={n} glb_bytes={b} cpu_rgba_depth=true worker_exact=true glb_exact=true"
    );
}
#[test]
fn r73_desired_aliased_ply_cpu_glb() {
    let (expected, truth, reference, n, b) = canonical_proof();
    let wire = format!("{HEADER}{ALIASES}{BODY}");
    let old = match parse_ply(wire.as_bytes()) {
        Ok(mesh) => {
            assert_eq!(proof(mesh, &expected, &truth, &reference), (n, b));
            println!(
                "R73_PLY_FACADE case=aliases state=corrected coverage={n} glb_bytes={b} cpu_rgba_depth=true worker_exact=true glb_exact=true"
            );
            false
        }
        Err(e) => {
            assert_eq!(e, MeshFileError::Format(POSITION_REQUIRED.into()));
            println!(
                "R73_PLY_FACADE case=aliases state=old_gap coverage={n} glb_bytes={b} cpu_rgba_depth=false worker_exact=false glb_exact=false"
            );
            true
        }
    };
    assert_eq!(
        usize::from(old),
        0,
        "R73 alternate vertex names must retain native CPU and ordinary GLB equivalent geometry"
    );
}
