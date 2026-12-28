//! Original caller-owned OBJ crossing fixtures; not a general polygon validity test.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError, Imported,
    assets::{Asset, AssetError, Limits, load_obj, load_obj_with},
    geometry::{MeshData, Topology},
    math::Vec3,
};

const CROSS: [[i32; 2]; 5] = [[0, 0], [1, 1], [0, 1], [1, 0], [2, 3]];
const FORWARD: [u32; 9] = [4, 0, 1, 1, 2, 3, 1, 3, 4];
const REVERSE: [u32; 9] = [1, 2, 3, 0, 1, 3, 0, 3, 4];
const GOOD: &str = "mtllib palette.mtl\no Patch\nv 0 0 0 1 0 0\nv 2 0 0 0 1 0\nv 2 1 0 0 0 1\nv 0 1 0 1 1 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1 4/4/1\nl 1/1 3/3 2/2\np 2 4 2\n";
const MTL: &[u8] = b"newmtl Ink\nKd 0.25 0.5 0.75\nmap_Kd ./tile name.tga\n";
const TGA: &[u8] = &[
    0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 24, 32, 16, 32, 64,
];
const LATE: &str = "mtllib palette.mtl\no Before\nv 0 0 0\nv 2 0 0\nv 0 1 0\nusemtl Ink\nf 1 2 3\no Cross\nv 0 0 0\nv 1 1 0\nv 0 1 0\nv 1 0 0\nv 2 3 0\nvt 0 0\nvt 0.25 0.25\nvt 0.5 0.5\nvt 0.75 0.75\nvt 1 1\nvn 0 0 1\nf -5/-5/1 -4/-4/1 \\\n -3/-3/1 -2/-2/1 -1/-1/1\n";

fn point([u, v]: [i32; 2], axis: usize) -> [i32; 3] {
    let mut p = [0; 3];
    p[(axis + 1) % 3] = u;
    p[(axis + 2) % 3] = v;
    p
}

fn polygon(points: &[[i32; 2]], axis: usize) -> String {
    let mut text = String::new();
    for &p in points {
        let [x, y, z] = point(p, axis);
        writeln!(text, "v {x} {y} {z}").unwrap();
    }
    text.push('f');
    for i in 1..=points.len() {
        write!(text, " {i}").unwrap();
    }
    text.push('\n');
    text
}

fn mesh(asset: &Asset) -> &MeshData {
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.nodes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    &asset.meshes[0].primitives[0].mesh
}

fn hex(bytes: &[u8]) -> String {
    let mut out = String::new();
    for b in bytes {
        write!(out, "{b:02x}").unwrap();
    }
    out
}

fn mesh_wire(mesh: &MeshData) -> String {
    let mut raw = Vec::new();
    raw.extend((mesh.vertices().len() as u32).to_le_bytes());
    raw.extend((mesh.indices().len() as u32).to_le_bytes());
    for vertex in mesh.vertices() {
        for x in vertex
            .position
            .to_array()
            .into_iter()
            .chain(vertex.normal.to_array())
            .chain(vertex.uv)
        {
            raw.extend(x.to_bits().to_le_bytes());
        }
    }
    for &i in mesh.indices() {
        raw.extend(i.to_le_bytes());
    }
    hex(&raw)
}

fn reason(line: usize) -> AssetError {
    AssetError::Wavefront {
        line,
        reason: "self-intersecting polygon",
    }
}

fn resolve(name: &str) -> Option<&'static [u8]> {
    match name {
        "palette.mtl" => Some(MTL),
        "./tile name.tga" => Some(TGA),
        _ => None,
    }
}

#[test]
fn r85_obj_crossing_axes_and_reversed_winding() {
    let mut rejected = 0;
    for axis in 0..3 {
        for reverse in [false, true] {
            let mut points = CROSS;
            if reverse {
                points.reverse();
            }
            let source = polygon(&points, axis);
            match load_obj(&source) {
                Err(e) => {
                    assert_eq!(e, reason(6));
                    rejected += 1;
                    println!(
                        "R85_OBJ_NATIVE axis={axis} reverse={reverse} outcome=denied line=6 source={}",
                        hex(source.as_bytes())
                    );
                }
                Ok(asset) => {
                    // Exact accepted-old wire is a precondition for
                    // classifying a failed desired test, not a valid result.
                    let m = mesh(&asset);
                    assert_eq!(m.topology(), Topology::TriangleList);
                    assert_eq!(m.indices(), if reverse { &REVERSE } else { &FORWARD });
                    assert_eq!(m.vertices().len(), 5);
                    for (v, p) in m.vertices().iter().zip(points) {
                        assert_eq!(v.position.to_array(), point(p, axis).map(|x| x as f32));
                        let mut n = [0.; 3];
                        n[axis] = if reverse { -1. } else { 1. };
                        assert_eq!(v.normal.to_array(), n);
                        assert_eq!(v.uv, [0.; 2]);
                    }
                    println!(
                        "R85_OBJ_NATIVE axis={axis} reverse={reverse} outcome=accepted source={} mesh={}",
                        hex(source.as_bytes()),
                        mesh_wire(m)
                    );
                }
            }
        }
    }
    assert_eq!(rejected, 6, "R85_OBJ_CROSSING_REQUIRED axes");
}

#[test]
fn r85_obj_crossing_late_continued_negative_references() {
    let mut calls = Vec::new();
    let r = load_obj_with(LATE, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        resolve(uri)
    });
    // A caller resolver may already have run. Do not assert rollback of
    // its external side effects; this is a test of returned asset admission.
    assert_eq!(calls, ["palette.mtl", "./tile name.tga"]);
    match r {
        Err(e) => {
            assert_eq!(e, reason(20));
            println!(
                "R85_OBJ_NATIVE late outcome=denied line=20 requests=2 source={}",
                hex(LATE.as_bytes())
            );
        }
        Ok(a) => {
            assert_eq!(a.meshes.len(), 2);
            assert_eq!(a.meshes[0].name, "Before");
            assert_eq!(a.meshes[1].name, "Cross");
            let m = &a.meshes[1].primitives[0].mesh;
            assert_eq!(m.indices(), &FORWARD);
            assert_eq!(m.vertices().len(), 5);
            for (i, (v, p)) in m.vertices().iter().zip(CROSS).enumerate() {
                assert_eq!(v.position.to_array(), point(p, 2).map(|x| x as f32));
                assert_eq!(v.normal, Vec3::Z);
                assert_eq!(v.uv, [i as f32 * 0.25, 1. - i as f32 * 0.25]);
            }
            assert_eq!(a.decode_texture(0).unwrap().pixels, [64, 32, 16, 255]);
            println!(
                "R85_OBJ_NATIVE late outcome=accepted requests=2 source={} before={} cross={}",
                hex(LATE.as_bytes()),
                mesh_wire(&a.meshes[0].primitives[0].mesh),
                mesh_wire(m)
            );
            panic!("R85_OBJ_CROSSING_REQUIRED late");
        }
    }
}

#[test]
fn r85_obj_crossing_facade_import() {
    let source = polygon(&CROSS, 2);
    match Imported::obj(&source) {
        Err(ImportError::Asset(e)) => {
            assert_eq!(e, reason(6));
            println!("R85_OBJ_NATIVE facade outcome=denied line=6");
        }
        Ok(imported) => {
            assert_eq!(imported.nodes.len(), 1);
            let node = imported.nodes[0].unwrap();
            let binding = imported.stage.node_bindings(node);
            assert_eq!(binding.len(), 1);
            let m = imported.stage.meshes.get(binding[0].mesh).unwrap();
            assert_eq!(m.indices(), &FORWARD);
            println!(
                "R85_OBJ_NATIVE facade outcome=accepted mesh={}",
                mesh_wire(m)
            );
            panic!("R85_OBJ_CROSSING_REQUIRED facade");
        }
        Err(e) => panic!("unexpected facade error: {e}"),
    }
}

#[test]
fn r85_obj_healthy_simple_collinear_and_endpoint_contact() {
    // Endpoint-only contact and collinear edges are out of scope; retain
    // the old accepted winding and ordering even for such an authored face.
    type Case = (&'static str, &'static [[i32; 2]], &'static [u32]);
    let cases: [Case; 4] = [
        (
            "convex",
            &[[0, 0], [2, 0], [2, 1], [0, 1]],
            &[3, 0, 1, 1, 2, 3],
        ),
        (
            "concave",
            &[[0, 0], [2, 0], [2, 2], [1, 1], [0, 2]],
            &REVERSE,
        ),
        (
            "collinear",
            &[[0, 0], [1, 0], [2, 0], [2, 1], [0, 1]],
            &[4, 0, 1, 4, 1, 2, 2, 3, 4],
        ),
        (
            "endpoint",
            &[[0, 0], [2, 0], [2, 2], [1, 0], [0, 2]],
            &[1, 2, 3, 3, 4, 0, 0, 1, 3],
        ),
    ];
    for (name, points, indices) in cases {
        let source = polygon(points, 2);
        let asset = load_obj(&source).unwrap();
        let m = mesh(&asset);
        assert_eq!(m.indices(), indices);
        assert_eq!(m.vertices().len(), points.len());
        for (v, p) in m.vertices().iter().zip(points) {
            assert_eq!(v.position.to_array(), point(*p, 2).map(|x| x as f32));
            assert_eq!(v.normal, Vec3::Z);
        }
        println!(
            "R85_OBJ_NATIVE healthy={name} source={} mesh={}",
            hex(source.as_bytes()),
            mesh_wire(m)
        );
    }
}

#[test]
fn r85_obj_healthy_sidecar_topology_and_wire() {
    let mut calls = Vec::new();
    let a = load_obj_with(GOOD, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        resolve(uri)
    })
    .unwrap();
    assert_eq!(calls, ["palette.mtl", "./tile name.tga"]);
    assert!(a.warnings.is_empty());
    assert_eq!(a.meshes.len(), 1);
    let p = &a.meshes[0].primitives;
    assert_eq!(p.len(), 3);
    let pos = [
        Vec3::ZERO,
        Vec3::new(2., 0., 0.),
        Vec3::new(2., 1., 0.),
        Vec3::Y,
    ];
    let uv = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
    let colors = [
        [1., 0., 0., 1.],
        [0., 1., 0., 1.],
        [0., 0., 1., 1.],
        [1.; 4],
    ];
    let expected: [(Topology, &[usize], &[u32]); 3] = [
        (Topology::TriangleList, &[0, 1, 2, 3], &[3, 0, 1, 1, 2, 3]),
        (Topology::LineList, &[0, 2, 1], &[0, 1, 1, 2]),
        (Topology::PointList, &[1, 3], &[0, 1, 0]),
    ];
    for (part, (topology, ids, indices)) in p.iter().zip(expected) {
        let m = &part.mesh;
        assert_eq!(part.material, Some(0));
        assert_eq!(m.topology(), topology);
        assert_eq!(m.indices(), indices);
        assert_eq!(m.vertices().len(), ids.len());
        assert_eq!(part.colors.as_deref(), m.colors());
        for ((v, c), &id) in m.vertices().iter().zip(m.colors().unwrap()).zip(ids) {
            assert_eq!(v.position, pos[id]);
            assert_eq!(
                v.uv,
                if topology == Topology::PointList {
                    [0.; 2]
                } else {
                    uv[id]
                }
            );
            assert_eq!(
                v.normal,
                if topology == Topology::TriangleList {
                    Vec3::Z
                } else {
                    Vec3::ZERO
                }
            );
            assert_eq!(*c, colors[id]);
        }
        println!(
            "R85_OBJ_NATIVE healthy=sidecar-{topology:?} mesh={}",
            mesh_wire(m)
        );
    }
    assert_eq!(a.materials[0].base_color, [0.25, 0.5, 0.75, 1.]);
    let decoded = a.decode_texture(0).unwrap();
    assert_eq!((decoded.width, decoded.height), (1, 1));
    assert_eq!(decoded.pixels, [64, 32, 16, 255]);
    println!(
        "R85_OBJ_NATIVE healthy=sidecar-wire source={} mtl={} tga={} decoded={}",
        hex(GOOD.as_bytes()),
        hex(MTL),
        hex(TGA),
        hex(&decoded.pixels)
    );
}

#[test]
fn r85_obj_healthy_limits_finite_and_legacy_degeneracy() {
    let points: Vec<_> = (0..256).map(|i| [i, i * i]).collect();
    let source = polygon(&points, 2);
    let a = load_obj_with(
        &source,
        Limits {
            max_file_bytes: source.len(),
            max_vertices: 256,
            max_indices: 762,
            ..Limits::default()
        },
        |_| None,
    )
    .unwrap();
    assert_eq!(
        (mesh(&a).vertices().len(), mesh(&a).indices().len()),
        (256, 762)
    );
    let bigger = polygon(&(0..257).map(|i| [i, i * i]).collect::<Vec<_>>(), 2);
    assert_eq!(
        load_obj(&bigger).unwrap_err(),
        AssetError::Limit("256 corners per polygon")
    );
    for (limits, expected) in [
        (
            Limits {
                max_file_bytes: source.len() - 1,
                ..Limits::default()
            },
            AssetError::Limit("OBJ bytes"),
        ),
        (
            Limits {
                max_vertices: 255,
                ..Limits::default()
            },
            AssetError::Limit("source positions"),
        ),
        (
            Limits {
                max_indices: 761,
                ..Limits::default()
            },
            AssetError::Limit("triangle indices"),
        ),
    ] {
        assert_eq!(
            load_obj_with(&source, limits, |_| None).unwrap_err(),
            expected
        );
    }
    assert_eq!(
        load_obj("v NaN 0 0\np 1\n").unwrap_err(),
        AssetError::Wavefront {
            line: 1,
            reason: "expected finite number"
        }
    );
    assert_eq!(
        load_obj("v inf 0 0\np 1\n").unwrap_err(),
        AssetError::Wavefront {
            line: 1,
            reason: "expected finite number"
        }
    );
    assert_eq!(
        load_obj("v 0 0 0\nv 1 0 0\nv 2 0 0\nv 3 0 0\nf 1 2 3 4\n").unwrap_err(),
        AssetError::Wavefront {
            line: 5,
            reason: "zero-area polygon"
        }
    );
    let triangle = load_obj("v 0 0 0\nv 1 0 0\nv 2 0 0\nf 1 2 3\n").unwrap();
    assert_eq!(mesh(&triangle).indices(), &[0, 1, 2]);
    assert_eq!(mesh(&triangle).vertices()[0].normal, Vec3::ZERO);
    println!(
        "R85_OBJ_NATIVE healthy=limits vertex256 index762 face257 bytes vertices indices finite zero-area triangle-legacy mesh={}",
        mesh_wire(mesh(&a))
    );
}
