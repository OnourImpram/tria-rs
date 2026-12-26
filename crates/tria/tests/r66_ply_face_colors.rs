//! Native same-backend CPU and ordinary GLB proof of authored PLY face RGB.
#![cfg(feature = "assets")]
use tria::{assets, export::GlbExport, geometry::parse_ply, prelude::*};

const FACE: &str = "ply
format ascii 1.0
element vertex 4
property float x
property float y
property float z
element face 2
property list uchar int vertex_indices
property uchar red
property uchar green
property uchar blue
end_header
-.75 -.5 .25
.75 -.5 .25
.75 .5 .25
-.75 .5 .25
3 0 1 2 255 0 0
3 0 2 3 0 0 255
";
const POS: [[f32; 3]; 4] = [
    [-0.75, -0.5, 0.25],
    [0.75, -0.5, 0.25],
    [0.75, 0.5, 0.25],
    [-0.75, 0.5, 0.25],
];
const RED: [f32; 4] = [1., 0., 0., 1.];
const BLUE: [f32; 4] = [0., 0., 1., 1.];

fn direct(colored: bool) -> MeshData {
    let source: &[usize] = if colored {
        &[0, 1, 2, 3, 0, 2]
    } else {
        &[0, 1, 2, 3]
    };
    let indices = if colored {
        vec![0, 1, 2, 4, 5, 3]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    let vertices = source
        .iter()
        .map(|&i| Vertex {
            position: Vec3::from_array(POS[i]),
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .collect();
    let mut m = MeshData::from_vertices(vertices, indices).unwrap();
    if colored {
        m.set_colors(Some(vec![RED, RED, RED, BLUE, BLUE, BLUE]))
            .unwrap();
    }
    m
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
    let m = s.materials.insert(Material {
        unlit: true,
        ..Material::default()
    });
    let node = s.scene.add_root(Node::new("face color square")).unwrap();
    s.attach(node, mesh, m).unwrap();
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
    let mut fb = SoftwareFramebuffer::new(101, 81).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}
fn coverage(f: &SoftwareFramebuffer) -> usize {
    let n = f.depth().iter().filter(|&&d| d < 1.).count();
    assert!(n > 1000);
    n
}
fn diff(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(p, q)| p != q)
        .count()
}
fn rgb(f: &SoftwareFramebuffer) -> [usize; 2] {
    let mut counts = [0; 2];
    for (&[r, g, b, a], &depth) in f.pixels().iter().zip(f.depth()) {
        if depth < 1. {
            assert_eq!(a, 255);
            if r > 200 && g < 20 && b < 20 {
                counts[0] += 1;
            } else if b > 200 && r < 20 && g < 20 {
                counts[1] += 1;
            } else {
                panic!("unexpected endpoint RGBA: {:?}", [r, g, b, a]);
            }
        }
    }
    assert!(counts.iter().all(|&n| n > 100));
    assert_eq!(counts.iter().sum::<usize>(), coverage(f));
    counts
}
fn glb(s: &Stage, m: &MeshData, reference: &SoftwareFramebuffer) -> usize {
    let bytes = GlbExport::new(s).to_bytes().unwrap();
    assert_eq!(&bytes[..4], b"glTF");
    let a = assets::load_glb(&bytes).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert!(same(&p.mesh, m));
    assert_eq!(p.colors.as_deref(), m.colors());
    assert_eq!(a.nodes.len(), 2);
    assert_eq!(a.nodes[0].name, "face color square");
    assert_eq!(a.nodes[0].mesh, Some(0));
    assert_eq!(a.nodes[1].name, "sun");
    assert_eq!(a.nodes[1].mesh, None);
    assert_eq!(a.nodes[1].light, Some(0));
    let reopened = Imported::glb(&bytes).unwrap();
    assert_eq!(reopened.nodes.len(), 2);
    let geometry = reopened.nodes[0].unwrap();
    let sun = reopened.nodes[1].unwrap();
    assert_ne!(geometry, sun);
    let bindings = reopened.stage.node_bindings(geometry);
    assert_eq!(bindings.len(), 1);
    assert!(reopened.stage.node_bindings(sun).is_empty());
    assert!(same(
        reopened.stage.meshes.get(bindings[0].mesh).unwrap(),
        m
    ));
    assert_eq!(diff(&render(&reopened.stage, 4), reference), 0);
    bytes.len()
}
#[test]
fn r66_prior_plain_ply_cpu_glb() {
    let text = FACE
        .replace(
            "property uchar red\nproperty uchar green\nproperty uchar blue\n",
            "",
        )
        .replace("3 0 1 2 255 0 0\n", "3 0 1 2\n")
        .replace("3 0 2 3 0 0 255\n", "3 0 2 3\n");
    let m = parse_ply(text.as_bytes()).unwrap();
    assert!(same(&m, &direct(false)));
    let s = stage(m.clone());
    let expected = render(&stage(direct(false)), 1);
    assert_eq!(diff(&render(&s, 4), &expected), 0);
    let n = coverage(&expected);
    let bytes = glb(&s, &m, &expected);
    println!(
        "R66_PLY_CPU_PRIOR coverage={n} glb_bytes={bytes} vertices=4 indices=6 colors=false workers_exact=true rgba_depth_exact=true"
    );
}
#[test]
fn r66_desired_face_ply_cpu_glb_matches_independent_bake() {
    let baked = direct(true);
    let expected = render(&stage(baked.clone()), 1);
    let [r, b] = rgb(&expected);
    let plain = direct(false);
    let ordinary = render(&stage(plain.clone()), 4);
    let n = coverage(&expected);
    let old_diff = diff(&ordinary, &expected);
    assert_eq!(old_diff, n);
    println!("R66_PLY_CPU_BAKED coverage={n} red={r} blue={b} plain_diff={old_diff}");
    let m = parse_ply(FACE.as_bytes()).unwrap();
    let s = stage(m.clone());
    let actual = render(&s, 4);
    let d = diff(&actual, &expected);
    let old = same(&m, &plain) && d == n;
    let selected = same(&m, &baked) && d == 0;
    assert!(old ^ selected, "unexpected face RGB import/render behavior");
    println!(
        "R66_PLY_CPU_TARGET old={old} selected={selected} coverage={n} baked_diff={d} geometry_depth_exact=true"
    );
    assert!(
        selected,
        "R66 authored face PLY colors must match independently baked CPU reference"
    );
    assert_eq!(diff(&render(&s, 1), &expected), 0);
    assert_eq!(rgb(&actual), [r, b]);
    let bytes = glb(&s, &m, &expected);
    println!(
        "R66_PLY_CPU_EXACT coverage={n} red={r} blue={b} glb_bytes={bytes} vertices=6 indices=6 workers_exact=true rgba_depth_exact=true"
    );
}
