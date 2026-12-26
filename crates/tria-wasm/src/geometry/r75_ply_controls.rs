//! Original ordinary PLY wire, direct native and independently authored mesh controls.
use super::*;
use std::sync::Arc;
use tria::geometry::parse_ply;

pub(super) const POS: [[f32; 3]; 3] = [[-0.75, -0.5, 0.], [0.75, -0.5, 0.], [-0.25, 0.75, 0.]];
pub(super) const RAW_UV: [[f32; 2]; 3] = [[0.125, 0.25], [0.75, 0.5], [0.25, 0.875]];
pub(super) const UV: [[f32; 2]; 3] = [[0.125, 0.75], [0.75, 0.5], [0.25, 0.125]];
pub(super) const RGB: [[u8; 3]; 3] = [[255, 0, 0], [0, 255, 0], [0, 0, 255]];
pub(super) const RGBA: [[f32; 4]; 3] = [[1., 0., 0., 1.], [0., 1., 0., 1.], [0., 0., 1., 1.]];
pub(super) const TRI: [u32; 3] = [0, 1, 2];
pub(super) const EDGE: [u32; 8] = [0, 1, 1, 2, 1, 0, 0, 1];
pub(super) const TRS: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];
pub(super) const SEAM:&[u8]=b"ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face 2\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header\n-0.75 -0.5 0 0 0 1\n0.75 -0.5 0 0 0 1\n0.75 0.5 0 0 0 1\n-0.75 0.5 0 0 0 1\n3 0 1 2 6 0 0 1 0 1 1 255 0 0 255\n3 0 2 3 6 0.25 0 1 1 0 1 0 255 0 128\n";
pub(super) const SPAT:&[u8]=b"ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nproperty float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\nproperty float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\nproperty float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\nend_header\n0 0 0 0 0 0 1 -2 -2 -2 1 0 0 0\n";
pub(super) const STL:&[u8]=b"solid prior\nfacet normal 0 0 1\nouter loop\nvertex -0.75 -0.5 0\nvertex 0.75 -0.5 0\nvertex -0.25 0.75 0\nendloop\nendfacet\nendsolid prior\n";

pub(super) fn wire(encoding: &str, topology: &str, aliases: bool) -> Vec<u8> {
    let format = match encoding {
        "ascii" => "ascii",
        "le" => "binary_little_endian",
        "be" => "binary_big_endian",
        _ => panic!("fixture"),
    };
    let names = if aliases {
        [
            "px", "py", "pz", "normalx", "normaly", "normalz", "tx", "ty",
        ]
    } else {
        ["x", "y", "z", "nx", "ny", "nz", "u", "v"]
    };
    let colors = if aliases {
        ["diffuse_r", "diffuse_g", "diffuse_b"]
    } else {
        ["red", "green", "blue"]
    };
    let mut h = format!("ply\nformat {format} 1.0\nelement vertex 3\n");
    for name in names {
        h.push_str(&format!("property float {name}\n"));
    }
    for name in colors {
        h.push_str(&format!("property uchar {name}\n"));
    }
    match topology {
        "triangles" => h.push_str("element face 1\nproperty list uchar int vertex_indices\n"),
        "lines" => h.push_str("element edge 4\nproperty int vertex1\nproperty int vertex2\n"),
        "points" => (),
        _ => panic!("fixture"),
    }
    h.push_str("end_header\n");
    let mut b = h.into_bytes();
    if encoding == "ascii" {
        b.extend_from_slice(b"-0.75 -0.5 0 0 0 1 0.125 0.25 255 0 0\n0.75 -0.5 0 0 0 1 0.75 0.5 0 255 0\n-0.25 0.75 0 0 0 1 0.25 0.875 0 0 255\n");
        match topology {
            "triangles" => b.extend_from_slice(b"3 0 1 2\n"),
            "lines" => b.extend_from_slice(b"0 1\n1 2\n1 0\n0 1\n"),
            _ => (),
        }
    } else {
        for ((pos, uv), rgb) in POS.into_iter().zip(RAW_UV).zip(RGB) {
            for v in pos.into_iter().chain([0., 0., 1.]).chain(uv) {
                b.extend(if encoding == "le" {
                    v.to_le_bytes()
                } else {
                    v.to_be_bytes()
                });
            }
            b.extend(rgb);
        }
        if topology == "triangles" {
            b.push(3);
        }
        let indices: &[u32] = match topology {
            "triangles" => &TRI,
            "lines" => &EDGE,
            _ => &[],
        };
        for &v in indices {
            b.extend(if encoding == "le" {
                v.to_le_bytes()
            } else {
                v.to_be_bytes()
            });
        }
    }
    b
}
pub(super) fn modes() -> [(&'static str, Topology); 3] {
    [
        ("triangles", Topology::TriangleList),
        ("lines", Topology::LineList),
        ("points", Topology::PointList),
    ]
}
pub(super) fn indices(topology: Topology) -> &'static [u32] {
    if topology == Topology::LineList {
        &EDGE
    } else {
        &TRI
    }
}
pub(super) fn analytic(mesh: &MeshData, topology: Topology) {
    assert_eq!(mesh.topology(), topology);
    assert_eq!(mesh.indices(), indices(topology));
    assert_eq!(mesh.vertices().len(), 3);
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(v.position.to_array(), POS[i]);
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, UV[i]);
    }
    assert_eq!(mesh.colors(), Some(RGBA.as_slice()));
    assert!(mesh.uv1().is_none() && mesh.source_uv0().is_none() && mesh.tangents().is_none());
}
pub(super) fn analytic_seam(m: &MeshData) {
    let a = [-0.75, -0.5, 0.];
    let b = [0.75, -0.5, 0.];
    let c = [0.75, 0.5, 0.];
    let d = [-0.75, 0.5, 0.];
    assert_eq!(m.topology(), Topology::TriangleList);
    assert_eq!(m.indices(), [0, 1, 2, 4, 5, 3]);
    let p = [a, b, c, d, a, c];
    let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.], [0.25, 1.], [1., 0.]];
    let green = [0., 1., 0., 128.0f32 / 255.];
    let red = [1., 0., 0., 1.];
    assert_eq!(m.vertices().len(), 6);
    assert_eq!(m.colors().unwrap(), [red, red, red, green, green, green]);
    for (i, v) in m.vertices().iter().enumerate() {
        assert_eq!(v.position.to_array(), p[i]);
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, uv[i]);
    }
}
pub(super) fn owner() -> TriaEngine {
    let mut e = TriaEngine::new(96, 80).unwrap();
    e.set_camera(0., 0., 3., 0., 0., 0., 0.9, 0.1, 20.).unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.stage.post_process.tone_map = tria::render::ToneMapMode::Linear;
    e
}
pub(super) fn mesh(e: &TriaEngine, id: u32) -> Arc<MeshData> {
    let handle = e.geometries.get(id).unwrap().handle;
    Arc::clone(e.stage.meshes.get(handle).unwrap())
}
pub(super) fn literal(e: &mut TriaEngine, topology: &str, mode: Topology) -> u32 {
    e.create_geometry(
        POS.into_iter().flatten().collect(),
        Some(indices(mode).to_vec()),
        Some([0., 0., 1.].repeat(3)),
        Some(UV.into_iter().flatten().collect()),
        None,
        Some(RGBA.into_iter().flatten().collect()),
        None,
        Some(topology.into()),
    )
    .unwrap()
}
pub(super) fn bind(e: &mut TriaEngine, id: u32, name: &str) -> u32 {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(name, None, Some(id), Some(m), &TRS, true)
        .unwrap()
}
pub(super) fn state(e: &TriaEngine) -> ([usize; 6], String) {
    (
        [
            e.geometries.len(),
            e.stage.meshes.len(),
            e.nodes.len(),
            e.materials.len(),
            e.textures.len(),
            e.splat_cloud.as_ref().map_or(0, |s| s.len()),
        ],
        e.export_scene_json().unwrap(),
    )
}
pub(super) fn frame(e: &mut TriaEngine) -> (Vec<u8>, Vec<f32>) {
    let rgba = e.render_cpu().unwrap();
    let depth = e.framebuffer.as_ref().unwrap().depth().to_vec();
    assert_eq!(rgba.len(), 96 * 80 * 4);
    assert_eq!(depth.len(), 96 * 80);
    (rgba, depth)
}
pub(super) fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |hash, v| {
        (hash ^ u64::from(*v)).wrapping_mul(0x100000001b3)
    })
}
pub(super) fn direct(e: &mut TriaEngine, b: &[u8]) -> u32 {
    let handle = e.stage.meshes.insert(parse_ply(b).unwrap());
    e.geometries.insert(Geometry::imported(handle))
}
pub(super) fn bad_files() -> Vec<Vec<u8>> {
    let le = wire("le", "triangles", true);
    let bad_edge = String::from_utf8(wire("ascii", "lines", true))
        .unwrap()
        .replace("1 2\n1 0\n", "1 3\n1 0\n");
    let bad_color = String::from_utf8(wire("ascii", "triangles", true))
        .unwrap()
        .replace("255 0 0\n", "256 0 0\n");
    vec![b"not ply\n".to_vec(),le[..le.len()-1].to_vec(),bad_edge.into_bytes(),bad_color.into_bytes(),b"ply\nformat ascii 1.0\nelement vertex 1\nproperty float px\nproperty float py\nend_header\n0 0\n".to_vec()]
}
#[test]
fn r75_ply_native_existing_formats_and_seams() {
    for enc in ["ascii", "le", "be"] {
        for (name, mode) in modes() {
            analytic(&parse_ply(&wire(enc, name, true)).unwrap(), mode);
        }
    }
    analytic(
        &parse_ply(&wire("ascii", "triangles", false)).unwrap(),
        Topology::TriangleList,
    );
    analytic_seam(&parse_ply(SEAM).unwrap());
    for b in bad_files() {
        assert!(parse_ply(&b).is_err());
    }
    println!(
        "R75_PLY_NATIVE control=formats alias_forms=9 canonical=1 combined_seam_vertices=6 seam_indices=6 malformed=5 exact=true"
    );
}
#[test]
fn r75_ply_native_existing_cpu_and_distinct_splats_stl() {
    let mut a = owner();
    let mut b = owner();
    let ea = literal(&mut a, "triangles", Topology::TriangleList);
    let eb = direct(&mut b, &wire("ascii", "triangles", true));
    analytic(&mesh(&a, ea), Topology::TriangleList);
    assert_eq!(mesh(&a, ea).as_ref(), mesh(&b, eb).as_ref());
    bind(&mut a, ea, "triangle");
    bind(&mut b, eb, "triangle");
    let expected = frame(&mut a);
    let depth = expected.1.iter().filter(|&&z| z < 1.).count();
    assert!(depth > 400);
    assert_eq!(frame(&mut b), expected);
    let glb = a.export_scene_glb(false).unwrap();
    assert_eq!(b.export_scene_glb(false).unwrap(), glb);
    let mut other = owner();
    let s = other.import_stl(STL).unwrap();
    assert_eq!(mesh(&other, s).indices(), TRI);
    assert_eq!(other.load_splats_ply(SPAT, 1).unwrap(), 1);
    assert_eq!(other.splat_sh_degree(), 0);
    assert_eq!(other.project_splats_batch().unwrap(), 1);
    let prior = frame(&mut other);
    let before = state(&other);
    assert!(
        other
            .load_splats_ply(&wire("ascii", "triangles", true), 1)
            .is_err()
    );
    assert_eq!(state(&other), before);
    assert_eq!(frame(&mut other), prior);
    println!(
        "R75_PLY_NATIVE control=cpu rgba={:016x} depth_count={} glb_bytes={} stl=true gaussian=true separate=true",
        fnv(&expected.0),
        depth,
        glb.len()
    );
}
