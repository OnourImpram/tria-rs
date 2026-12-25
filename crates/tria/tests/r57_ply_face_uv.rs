//! Same-backend CPU test of independently authored face-corner PLY charts.
//! Ordinary GLB is a flattened stage exchange, not a PLY container round trip.
#![cfg(feature = "assets")]
use std::sync::Arc;
use tria::{export::GlbExport, geometry::parse_ply, prelude::*};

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
const SIZE: [u32; 2] = [101, 81];
const SITES: [[f32; 2]; 2] = [[0.25, -0.25], [-0.25, 0.25]];
const UV: [[f32; 2]; 2] = [[0.25, 0.25], [0.75, 0.75]];
const RGBA: [u8; 16] = [
    255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 0, 255,
];
const EXPECT: [[u8; 4]; 2] = [[255, 0, 0, 255], [255, 255, 0, 255]];

fn stage(text: &str) -> Stage {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(parse_ply(text.as_bytes()).unwrap());
    let texture = Texture::new(2, 2, RGBA.to_vec())
        .unwrap()
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge);
    let material = stage.materials.insert(Material {
        texture: Some(Arc::new(texture)),
        unlit: true,
        shading_model: ShadingModel::Unlit,
        ..Material::default()
    });
    let node = stage
        .scene
        .add_root(Node::new("two disjoint texture charts"))
        .unwrap();
    stage.attach(node, mesh, material).unwrap();
    stage
}
fn frame(stage: &Stage) -> Frame {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut f = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    f.render_with_workers(&frame(stage), 1).unwrap();
    f
}
fn centers(image: &SoftwareFramebuffer) -> [[u8; 4]; 2] {
    SITES.map(|[x, y]| {
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let py = ((1. - y) * 0.5 * SIZE[1] as f32) as usize;
        let i = py * SIZE[0] as usize + px;
        assert!(image.depth()[i] < 1.);
        image.pixels()[i]
    })
}
fn get_uv(stage: &Stage) -> [[f32; 2]; 2] {
    let f = frame(stage);
    SITES.map(|[x, y]| {
        let hit = f
            .pick(Ray::new(Vec3::new(x, y, 2.), -Vec3::Z).unwrap())
            .unwrap();
        assert!((hit.position - Vec3::new(x, y, 0.25)).length() < 1e-6);
        hit.uv
    })
}
fn uv_matches(actual: [[f32; 2]; 2]) {
    for (a, e) in actual.into_iter().zip(UV) {
        assert!(
            (a[0] - e[0]).abs() < 1e-6 && (a[1] - e[1]).abs() < 1e-6,
            "expected chart UV {e:?}, got {a:?}"
        );
    }
}
fn exact(actual: &SoftwareFramebuffer, expected: &SoftwareFramebuffer, label: &str) {
    let coverage = actual.depth().iter().filter(|&&d| d < 1.).count();
    let diff = actual
        .pixels()
        .iter()
        .zip(expected.pixels())
        .filter(|(a, b)| a != b)
        .count();
    println!(
        "R57 CPU {label}: coverage={coverage} diff={diff} actual={:?} reference={:?}",
        centers(actual),
        centers(expected)
    );
    assert!(coverage > 2000, "fixture needs visible covered geometry");
    assert_eq!(actual.depth(), expected.depth());
    assert_eq!(
        diff, 0,
        "R57 face-corner PLY CPU image must match the independent baked chart reference"
    );
}
fn roundtrip(stage: &Stage, reference: &SoftwareFramebuffer) {
    let glb = GlbExport::new(stage).to_bytes().unwrap();
    assert!(glb.starts_with(b"glTF"));
    let back = Imported::glb(&glb).unwrap();
    let image = render(&back.stage);
    exact(&image, reference, "ordinary GLB reimport");
    uv_matches(get_uv(&back.stage));
    let node = back.nodes[0].unwrap();
    let bindings = back.stage.node_bindings(node);
    assert_eq!(bindings.len(), 1);
    let material = back.stage.materials.get(bindings[0].material).unwrap();
    let texture = material.texture.as_ref().unwrap();
    assert_eq!(texture.filter(), TextureFilter::Nearest);
    assert_eq!(texture.address_modes(), [AddressMode::ClampToEdge; 2]);
    assert_eq!(texture.rgba(), RGBA);
    println!(
        "R57 ordinary GLB bytes={} nearest_clamp=true uv_exact=true",
        glb.len()
    );
}

#[test]
fn r57_prior_independent_baked_chart_reference_renders_and_exports() {
    let baked = stage(BAKED);
    let expected = render(&baked);
    assert_eq!(centers(&expected), EXPECT);
    uv_matches(get_uv(&baked));
    roundtrip(&baked, &expected);
    println!("R57 prior baked analytic colors={EXPECT:?} exact chart picks");
}

#[test]
fn r57_desired_face_corner_charts_match_baked_cpu_and_glb() {
    let source = stage(WEDGE);
    let baked = stage(BAKED);
    let actual = render(&source);
    let expected = render(&baked);
    assert_eq!(centers(&expected), EXPECT);
    uv_matches(get_uv(&baked));
    println!(
        "R57 CPU actual raw picks={:?} desired={UV:?}",
        get_uv(&source)
    );
    exact(&actual, &expected, "face-corner source");
    assert_eq!(centers(&actual), EXPECT);
    uv_matches(get_uv(&source));
    roundtrip(&source, &expected);
}
