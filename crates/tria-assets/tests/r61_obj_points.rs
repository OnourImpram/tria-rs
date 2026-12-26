//! Explicit Wavefront point records and independent native topology oracles.
//! The reference is a pinned CC0 glTF topology specimen, not an OBJ model.
use tria_assets::{Asset, AssetError, Limits, Primitive, load_gltf_with, load_obj, load_obj_with};
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::Vec3;

const OFFICIAL: &[u8] = include_bytes!("../fixtures/r61-obj-points/MeshPrimitiveModes.gltf");
const BIN: &[u8] = include_bytes!("../fixtures/r61-obj-points/buffer.bin");
const HEX: &str = include_str!("../fixtures/r61-obj-points/hexagon.obj");
const COLOR_OBJ: &str = include_str!("../fixtures/r61-obj-points/colored.obj");
const MIXED: &str = include_str!("../fixtures/r61-obj-points/mixed.obj");
const MTL: &[u8] = include_bytes!("../fixtures/r61-obj-points/markers.mtl");
const TRIANGLE: &str = "v 0 0 0.25\nv 0.5 0 0.25\nv 0 0.5 0.25\nf 1 2 3\n";
const POS: [[f32; 3]; 4] = [
    [-0.75, 0.25, 0.25],
    [0.25, 0.25, 0.25],
    [0.75, -0.25, 0.25],
    [-0.25, -0.25, 0.25],
];
const RGBA: [[f32; 4]; 4] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 0.5],
    [1.; 4],
];
const INDEX: [u32; 5] = [0, 1, 0, 2, 3];
const HEX_POS: [[f32; 3]; 7] = [
    [0., 0., 0.],
    [0.866, -0.5, 0.],
    [0.866, 0.5, 0.],
    [0., 1., 0.],
    [-0.866, 0.5, 0.],
    [-0.866, -0.5, 0.],
    [0., -1., 0.],
];
const HEX_INDEX: [u32; 7] = [0, 1, 2, 3, 4, 5, 6];
const A: [f32; 3] = [-0.75, -0.5, 0.25];
const B: [f32; 3] = [-0.25, -0.5, 0.25];

fn vertices(mesh: &MeshData) -> Vec<[f32; 3]> {
    mesh.vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect()
}

fn assert_points(
    mesh: &MeshData,
    positions: &[[f32; 3]],
    indices: &[u32],
    colors: Option<&[[f32; 4]]>,
) {
    assert_eq!(mesh.topology(), Topology::PointList);
    assert_eq!(vertices(mesh), positions);
    assert_eq!(mesh.indices(), indices);
    assert_eq!(mesh.colors(), colors);
    assert!(
        mesh.vertices()
            .iter()
            .all(|v| v.normal == Vec3::ZERO && v.uv == [0.; 2])
    );
}

fn check_points(
    p: &Primitive,
    positions: &[[f32; 3]],
    indices: &[u32],
    colors: Option<&[[f32; 4]]>,
) {
    assert_points(&p.mesh, positions, indices, colors);
    assert_eq!(p.colors.as_deref(), colors);
    assert!(p.influences.is_none() && p.morph_targets.is_empty());
}

fn official() -> Asset {
    let mut calls = Vec::new();
    let asset = load_gltf_with(OFFICIAL, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        (uri == "buffer.bin").then_some(BIN)
    })
    .unwrap();
    assert_eq!(calls, ["buffer.bin"]);
    assert!(asset.warnings.is_empty());
    asset
}

fn triangle() -> Asset {
    let asset = load_obj(TRIANGLE).unwrap();
    check_triangle(&asset);
    asset
}

fn check_triangle(asset: &Asset) {
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(p.mesh.topology(), Topology::TriangleList);
    assert_eq!(
        vertices(&p.mesh),
        [[0., 0., 0.25], [0.5, 0., 0.25], [0., 0.5, 0.25]]
    );
    assert_eq!(p.mesh.indices(), &[0, 1, 2]);
    assert!(p.colors.is_none() && p.mesh.colors().is_none());
    assert!(p.mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
}

fn one(asset: &Asset) -> &Primitive {
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.nodes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 1);
    assert!(asset.materials.is_empty());
    assert!(asset.warnings.is_empty());
    let p = &asset.meshes[0].primitives[0];
    assert!(p.material.is_none());
    p
}

fn totals(asset: &Asset) -> (usize, usize, usize) {
    let mut counts = (0, 0, 0);
    for p in asset.meshes.iter().flat_map(|m| &m.primitives) {
        counts.0 += 1;
        counts.1 += p.mesh.vertices().len();
        counts.2 += p.mesh.indices().len();
    }
    counts
}

fn report(label: &str, result: &Result<Asset, AssetError>) {
    match result {
        Ok(asset) => {
            let (b, v, i) = totals(asset);
            println!("R61 OBJ probe {label}: Ok(batches={b}, vertices={v}, indices={i})");
        }
        Err(e) => println!("R61 OBJ probe {label}: Err({e:?})"),
    }
}

fn mixed(limits: Limits) -> Result<Asset, AssetError> {
    let mut calls = Vec::new();
    let result = load_obj_with(MIXED, limits, |uri| {
        calls.push(uri.to_owned());
        (uri == "markers.mtl").then_some(MTL)
    });
    assert_eq!(calls, ["markers.mtl"]);
    result
}

fn smooth(mesh: &MeshData) {
    for v in mesh.vertices() {
        let expected =
            if v.position == Vec3::new(0., 0., 0.25) || v.position == Vec3::new(0.5, 0., 0.25) {
                [
                    0.,
                    std::f32::consts::FRAC_1_SQRT_2,
                    std::f32::consts::FRAC_1_SQRT_2,
                ]
            } else if v.position == Vec3::new(0., 0.5, 0.25) {
                [0., 0., 1.]
            } else if v.position == Vec3::new(0., 0., 0.75) {
                [0., 1., 0.]
            } else {
                panic!("unexpected fold vertex {:?}", v.position);
            };
        assert!(
            v.normal
                .to_array()
                .into_iter()
                .zip(expected)
                .all(|(a, b)| (a - b).abs() < 1e-6)
        );
    }
}

#[test]
fn r61_prior_official_cc0_all_primitive_modes() {
    let asset = official();
    let modes = [
        Topology::PointList,
        Topology::LineList,
        Topology::LineList,
        Topology::LineList,
        Topology::TriangleList,
        Topology::TriangleList,
        Topology::TriangleList,
    ];
    let vs = [7, 7, 7, 7, 18, 12, 18];
    let is = [7, 12, 14, 12, 18, 12, 18];
    assert_eq!(asset.meshes.len(), modes.len());
    assert_eq!(asset.nodes.len(), modes.len());
    assert_eq!(asset.instantiate().unwrap().bindings.len(), modes.len());
    for (i, m) in asset.meshes.iter().enumerate() {
        assert_eq!(m.primitives.len(), 1);
        let p = &m.primitives[0];
        assert_eq!(p.mesh.topology(), modes[i]);
        assert_eq!(p.mesh.vertices().len(), vs[i]);
        assert_eq!(p.mesh.indices().len(), is[i]);
    }
    check_points(&asset.meshes[0].primitives[0], &HEX_POS, &HEX_INDEX, None);
    // Independently decode the source float32 bytes; not derived from the loader.
    for (p, raw) in HEX_POS.iter().zip(BIN[132..].as_chunks::<12>().0) {
        let expected: [u8; 12] = std::array::from_fn(|i| p[i / 4].to_le_bytes()[i % 4]);
        assert_eq!(*raw, expected);
    }
    assert_eq!(totals(&asset), (7, 76, 93));
    println!(
        "R61 prior official CC0 seven modes: vertices=76 indices=93 points=7, exact source positions"
    );
}

#[test]
fn r61_prior_direct_points_faces_lines_and_unknown_records() {
    let vertices = POS
        .iter()
        .map(|p| Vertex {
            position: Vec3::new(p[0], p[1], p[2]),
            normal: Vec3::ZERO,
            uv: [0.; 2],
        })
        .collect();
    let mut mesh = MeshData::from_points(vertices, INDEX.to_vec()).unwrap();
    mesh.set_colors(Some(RGBA.to_vec())).unwrap();
    assert_points(&mesh, &POS, &INDEX, Some(&RGBA));
    triangle();
    let a = load_obj(&format!("{TRIANGLE}l 1 2\ncurv 0 1 1 2\n")).unwrap();
    assert_eq!(totals(&a), (2, 5, 5));
    assert_eq!(
        a.meshes[0].primitives[1].mesh.topology(),
        Topology::LineList
    );
    assert_eq!(a.meshes[0].primitives[1].mesh.indices(), &[0, 1]);
    assert_eq!(
        load_obj("v 0 0 0\nv 1 0 0\n").unwrap_err(),
        AssetError::Invalid("OBJ contains no faces")
    );
    println!(
        "R61 prior direct PointList repeated/color, triangle/line/freeform and vertex-only controls exact"
    );
}

#[test]
fn r61_desired_explicit_hexagon_matches_official_points() {
    let result = load_obj(HEX);
    report("hexagon", &result);
    let asset = result.expect("R61 explicit OBJ hexagon point elements must import");
    let p = one(&asset);
    check_points(p, &HEX_POS, &HEX_INDEX, None);
    let independent = official();
    assert_eq!(
        vertices(&p.mesh),
        vertices(&independent.meshes[0].primitives[0].mesh)
    );
    assert_eq!(
        p.mesh.indices(),
        independent.meshes[0].primitives[0].mesh.indices()
    );
    println!(
        "R61 exact hexagon OBJ and official glTF local PointList: 7 vertices, 7 indices, no colors"
    );
}

#[test]
fn r61_desired_duplicate_relative_color_and_single_point_records() {
    let color = load_obj(COLOR_OBJ);
    let single =
        load_obj("o single\nv 0.5 0.25 0.5\nvt 0.75 0.25\nvn 0 1 0\ns 7\np -1 # one point\n");
    report("colored", &color);
    report("single", &single);
    let asset = color.expect("R61 explicit duplicate and relative OBJ point elements must import");
    check_points(one(&asset), &POS, &INDEX, Some(&RGBA));
    let positive = COLOR_OBJ.replace("p -1 2", "p 4 2");
    let alias = load_obj(&positive).unwrap();
    check_points(one(&alias), &POS, &INDEX, Some(&RGBA));
    check_points(one(&single.unwrap()), &[[0.5, 0.25, 0.5]], &[0], None);
    println!(
        "R61 exact point occurrence order [0, 1, 0, 2, 3], white fill/alpha, relative alias, single point and unused normals/UV"
    );
}

#[test]
fn r61_desired_mixed_runs_materials_and_shared_smoothing() {
    let asset = mixed(Limits::default()).unwrap();
    assert_eq!(asset.materials.len(), 2);
    assert_eq!(asset.materials[0].name, "A");
    assert_eq!(asset.materials[1].name, "B");
    assert_eq!(asset.materials[0].base_color, [1., 0., 0., 1.]);
    assert_eq!(asset.materials[1].base_color, [0., 1., 0., 1.]);
    assert!(asset.warnings.is_empty());
    assert_eq!(asset.meshes[0].name, "Fold");
    let fold = &asset.meshes[0].primitives;
    let nonpoints: Vec<_> = fold
        .iter()
        .filter(|p| p.mesh.topology() != Topology::PointList)
        .collect();
    assert_eq!(nonpoints.len(), 3);
    assert_eq!(nonpoints[0].mesh.topology(), Topology::TriangleList);
    assert_eq!(nonpoints[1].mesh.topology(), Topology::LineList);
    assert_eq!(nonpoints[2].mesh.topology(), Topology::TriangleList);
    for p in &nonpoints {
        assert_eq!(p.material, Some(0));
        assert!(p.colors.is_none() && p.mesh.colors().is_none());
    }
    assert_eq!(
        vertices(&nonpoints[0].mesh),
        [[0., 0., 0.25], [0.5, 0., 0.25], [0., 0.5, 0.25]]
    );
    assert_eq!(
        vertices(&nonpoints[2].mesh),
        [[0.5, 0., 0.25], [0., 0., 0.25], [0., 0., 0.75]]
    );
    smooth(&nonpoints[0].mesh);
    smooth(&nonpoints[2].mesh);
    assert_eq!(nonpoints[0].mesh.indices(), &[0, 1, 2]);
    assert_eq!(nonpoints[2].mesh.indices(), &[0, 1, 2]);
    assert_eq!(vertices(&nonpoints[1].mesh), [A, B]);
    assert_eq!(nonpoints[1].mesh.indices(), &[0, 1]);
    assert!(
        nonpoints[1]
            .mesh
            .vertices()
            .iter()
            .all(|v| v.normal == Vec3::ZERO && v.uv == [0.; 2])
    );
    println!(
        "R61 mixed retained two smooth faces, one line, two MTL materials, literal resolver exact"
    );
    let names: Vec<_> = asset.meshes.iter().map(|m| m.name.as_str()).collect();
    let topology: Vec<_> = asset
        .meshes
        .iter()
        .flat_map(|m| &m.primitives)
        .map(|p| p.mesh.topology())
        .collect();
    println!(
        "R61 OBJ mixed names={names:?} topologies={topology:?} totals={:?}",
        totals(&asset)
    );
    assert_eq!(
        topology,
        [
            Topology::TriangleList,
            Topology::PointList,
            Topology::LineList,
            Topology::TriangleList,
            Topology::PointList,
            Topology::PointList,
        ],
        "R61 mixed topology must retain all three point runs"
    );
    assert_eq!(names, ["Fold", "Peer"]);
    assert_eq!(asset.nodes.len(), 2);
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 2);
    assert_eq!(totals(&asset), (6, 13, 13));
    assert_eq!(fold[1].material, Some(0));
    assert_eq!(fold[4].material, Some(1));
    assert_eq!(asset.meshes[1].primitives[0].material, Some(1));
    check_points(&fold[1], &[A, B], &[0, 1], None);
    check_points(&fold[4], &[B], &[0], None);
    check_points(&asset.meshes[1].primitives[0], &[A, B], &[0, 1], None);
}

#[test]
fn r61_desired_malformed_point_records_reject_at_source_line() {
    let malformed = [
        ("", "point needs at least one corner"),
        ("0", "index out of range"),
        ("4", "index out of range"),
        ("-4", "index out of range"),
        ("bad", "invalid index"),
        ("9223372036854775808", "invalid index"),
        ("1/1", "malformed point corner"),
        ("1//1", "malformed point corner"),
        ("1 0", "index out of range"),
    ];
    let mut accepted = 0;
    let mut proper = 0;
    for (row, reason) in malformed {
        let text = format!("{TRIANGLE}p {row}\n");
        match load_obj(&text) {
            Ok(asset) => {
                check_triangle(&asset);
                accepted += 1;
                println!("R61 OBJ malformed {row:?}: silently accepted healthy triangle");
            }
            Err(AssetError::Wavefront {
                line: 5,
                reason: actual,
            }) => {
                assert_eq!(actual, reason);
                proper += 1;
                println!("R61 OBJ malformed {row:?}: line5 {actual}");
            }
            Err(e) => panic!("wrong malformed point error {row:?}: {e:?}"),
        }
    }
    let empty = load_obj("p 1\n");
    report("no-source-position", &empty);
    println!("R61 OBJ malformed summary accepted={accepted} proper={proper}");
    assert_eq!(
        (accepted, proper),
        (0, malformed.len()),
        "R61 malformed point records must reject at their own source line"
    );
    assert_eq!(
        empty.unwrap_err(),
        AssetError::Wavefront {
            line: 1,
            reason: "index out of range"
        }
    );
}

#[test]
fn r61_desired_point_only_exact_source_index_and_batch_budgets() {
    assert_eq!(COLOR_OBJ.len(), 127);
    let exact = Limits {
        max_file_bytes: 127,
        max_vertices: 4,
        max_indices: 5,
        max_entries: 1,
        ..Limits::default()
    };
    let parse = |limits| load_obj_with(COLOR_OBJ, limits, |_| None);
    let prior_file = parse(Limits {
        max_file_bytes: 126,
        ..exact
    });
    let prior_source = parse(Limits {
        max_vertices: 3,
        ..exact
    });
    let low_index = parse(Limits {
        max_indices: 4,
        ..exact
    });
    let low_batch = parse(Limits {
        max_entries: 0,
        ..exact
    });
    let full = parse(exact);
    for (label, result) in [
        ("point-file126", &prior_file),
        ("point-source3", &prior_source),
        ("point-index4", &low_index),
        ("point-batch0", &low_batch),
        ("point-exact", &full),
    ] {
        report(label, result);
    }
    assert_eq!(prior_file.unwrap_err(), AssetError::Limit("OBJ bytes"));
    assert_eq!(
        prior_source.unwrap_err(),
        AssetError::Limit("source positions")
    );
    let asset = full.expect("R61 point-only exact budgets must import");
    check_points(one(&asset), &POS, &INDEX, Some(&RGBA));
    assert_eq!(low_index.unwrap_err(), AssetError::Limit("point indices"));
    assert_eq!(low_batch.unwrap_err(), AssetError::Limit("OBJ batches"));
}

#[test]
fn r61_desired_global_output_budgets_and_long_point_records() {
    let exact = Limits {
        max_vertices: 13,
        max_indices: 13,
        ..Limits::default()
    };
    let full = mixed(exact);
    let low_v = mixed(Limits {
        max_vertices: 12,
        ..exact
    });
    let low_i = mixed(Limits {
        max_indices: 12,
        ..exact
    });
    for (label, result) in [
        ("mixed-exact", &full),
        ("mixed-vertex12", &low_v),
        ("mixed-index12", &low_i),
    ] {
        report(label, result);
    }
    let source = format!("{TRIANGLE}p {}\n", "1 ".repeat(300));
    let long_exact = Limits {
        max_vertices: 4,
        max_indices: 303,
        max_entries: 2,
        ..Limits::default()
    };
    let parse = |limits| load_obj_with(&source, limits, |_| None);
    let long = parse(long_exact);
    let long_i = parse(Limits {
        max_indices: 302,
        ..long_exact
    });
    let long_v = parse(Limits {
        max_vertices: 3,
        ..long_exact
    });
    let long_b = parse(Limits {
        max_entries: 1,
        ..long_exact
    });
    for (label, result) in [
        ("long-exact", &long),
        ("long-index302", &long_i),
        ("long-vertex3", &long_v),
        ("long-batch1", &long_b),
    ] {
        report(label, result);
    }
    assert_eq!(
        totals(&full.unwrap()),
        (6, 13, 13),
        "R61 mixed aggregate point budgets must retain all runs"
    );
    assert_eq!(low_v.unwrap_err(), AssetError::Limit("vertices"));
    assert_eq!(low_i.unwrap_err(), AssetError::Limit("point indices"));
    let a = long.unwrap();
    assert_eq!(totals(&a), (2, 4, 303));
    check_points(
        &a.meshes[0].primitives[1],
        &[[0., 0., 0.25]],
        &[0; 300],
        None,
    );
    assert_eq!(long_i.unwrap_err(), AssetError::Limit("point indices"));
    assert_eq!(long_v.unwrap_err(), AssetError::Limit("vertices"));
    assert_eq!(long_b.unwrap_err(), AssetError::Limit("OBJ batches"));
}
