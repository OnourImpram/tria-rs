//! Self-authored Wavefront line elements and independent topology oracles.
//! OBJ lines are polygonal records, not face edges or tessellated curves.
use tria_assets::{Asset, AssetError, Limits, load_obj, load_obj_with};
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::Vec3;

const CABLE: &str = "o cable
v -0.875 -0.5 0.25 1 0 0
v -0.625 0.5 0.25
v -0.375 -0.5 0.25 0 1 0
v 0.375 0.5 0.25 0 0 1
v 0.875 -0.5 0.25 1 1 0
vt 0 0.25
vt 0.25 0.75
vt 0.5 0.25
vt 0.75 0.75
vt 1 0.25
usemtl Cable
l 1/1 2/2 3/3
l -2/-2 -1/-1
";
const POS: [[f32; 3]; 5] = [
    [-0.875, -0.5, 0.25],
    [-0.625, 0.5, 0.25],
    [-0.375, -0.5, 0.25],
    [0.375, 0.5, 0.25],
    [0.875, -0.5, 0.25],
];
const UV: [[f32; 2]; 5] = [
    [0., 0.75],
    [0.25, 0.25],
    [0.5, 0.75],
    [0.75, 0.25],
    [1., 0.75],
];
const RGBA: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [1.; 4],
    [0., 1., 0., 1.],
    [0., 0., 1., 1.],
    [1., 1., 0., 1.],
];
const SEGMENTS: [u32; 6] = [0, 1, 1, 2, 3, 4];
const TRIANGLE: &str = "v 0 0 0.25\nv 0.5 0 0.25\nv 0 0.5 0.25\nf 1 2 3\n";
const FOLD: &str = "mtllib rails.mtl
o Fold
v 0 0 0.25
v 0.5 0 0.25
v 0 0.5 0.25
v 0 0 0.75
v -0.75 -0.5 0.25
v -0.25 -0.5 0.25
s 7
usemtl A
f 1 2 3
l 5 6
f 2 1 4
usemtl B
l 6 5
g Rail
l 5 6
";
const MTL: &[u8] = b"newmtl A\nKd 1 0 0\nnewmtl B\nKd 0 1 0\n";
const FOLD_WITHOUT_LINES: &str = "mtllib rails.mtl
o Fold
v 0 0 0.25
v 0.5 0 0.25
v 0 0.5 0.25
v 0 0 0.75
v -0.75 -0.5 0.25
v -0.25 -0.5 0.25
s 7
usemtl A
f 1 2 3
f 2 1 4
";

fn parsed(source: &str, limits: Limits) -> Asset {
    let result = load_obj_with(source, limits, |_| None);
    if let Err(ref e) = result {
        println!("R58 OBJ desired import error={e:?}");
    }
    result.expect("R58 explicit OBJ line elements must import")
}

fn assert_vertices(
    mesh: &MeshData,
    positions: &[[f32; 3]],
    uv: &[[f32; 2]],
    indices: &[u32],
    colors: Option<&[[f32; 4]]>,
) {
    assert_eq!(mesh.topology(), Topology::LineList);
    assert_eq!(mesh.indices(), indices);
    assert_eq!(mesh.vertices().len(), positions.len());
    assert_eq!(mesh.colors(), colors);
    for ((v, p), u) in mesh.vertices().iter().zip(positions).zip(uv) {
        assert_eq!(v.position.to_array(), *p);
        assert_eq!(v.normal, Vec3::ZERO);
        assert_eq!(v.uv, *u);
    }
}

fn fold(source: &str) -> Asset {
    let mut calls = Vec::new();
    let asset = load_obj_with(source, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        (uri == "rails.mtl").then_some(MTL)
    })
    .unwrap();
    assert_eq!(calls, ["rails.mtl"]);
    assert!(asset.warnings.is_empty());
    asset
}

fn assert_smooth(mesh: &MeshData) {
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
fn r58_prior_direct_line_and_polygon_controls() {
    let vertices = POS
        .into_iter()
        .zip(UV)
        .map(|(position, uv)| Vertex {
            position: Vec3::new(position[0], position[1], position[2]),
            normal: Vec3::ZERO,
            uv,
        })
        .collect();
    let mut mesh = MeshData::from_lines(vertices, SEGMENTS.to_vec()).unwrap();
    mesh.set_colors(Some(RGBA.to_vec())).unwrap();
    assert_vertices(&mesh, &POS, &UV, &SEGMENTS, Some(&RGBA));
    let asset = load_obj(TRIANGLE).unwrap();
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(p.mesh.topology(), Topology::TriangleList);
    assert_eq!(p.mesh.indices(), &[0, 1, 2]);
    assert!(p.colors.is_none() && p.mesh.colors().is_none());
    let asset = fold(FOLD_WITHOUT_LINES);
    assert_eq!(asset.meshes.len(), 1);
    let m = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(m.indices(), &[0, 1, 2, 1, 0, 3]);
    assert_eq!(m.vertices().len(), 4);
    assert_smooth(m);
    println!(
        "R58 prior independent LineList segments=3 and ordinary triangle/smoothing controls exact"
    );
}

#[test]
fn r58_desired_line_only_order_uv_colors_and_binding() {
    let asset = parsed(CABLE, Limits::default());
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.nodes.len(), 1);
    assert_eq!(asset.nodes[0].name, "cable");
    assert_eq!(asset.materials.len(), 1);
    assert_eq!(asset.materials[0].name, "Cable");
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 1);
    assert!(asset.warnings.is_empty());
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    let p = &asset.meshes[0].primitives[0];
    println!(
        "R58 OBJ line-only topology={:?} vertices={} indices={:?}",
        p.mesh.topology(),
        p.mesh.vertices().len(),
        p.mesh.indices()
    );
    assert_eq!(p.material, Some(0));
    assert_eq!(p.colors.as_deref(), Some(RGBA.as_slice()));
    assert_vertices(&p.mesh, &POS, &UV, &SEGMENTS, Some(&RGBA));
    let positive = CABLE.replace("l -2/-2 -1/-1", "l 4/4 5/5");
    let alias = parsed(&positive, Limits::default());
    assert_vertices(
        &alias.meshes[0].primitives[0].mesh,
        &POS,
        &UV,
        &SEGMENTS,
        Some(&RGBA),
    );
}

#[test]
fn r58_desired_line_seam_reuses_only_matching_corner() {
    let source = format!("{CABLE}l 2/4 4/4\n");
    let asset = parsed(&source, Limits::default());
    let p = &asset.meshes[0].primitives[0];
    let mut pos = POS.to_vec();
    pos.push(POS[1]);
    let mut uv = UV.to_vec();
    uv.push([0.75, 0.25]);
    let mut colors = RGBA.to_vec();
    colors.push([1.; 4]);
    let indices = [0, 1, 1, 2, 3, 4, 5, 3];
    println!(
        "R58 OBJ seam vertices={} indices={:?}",
        p.mesh.vertices().len(),
        p.mesh.indices()
    );
    assert_vertices(&p.mesh, &pos, &uv, &indices, Some(&colors));
    assert_eq!(p.colors.as_deref(), Some(colors.as_slice()));
    // Five source positions and UVs fit; only the sixth emitted seam vertex exceeds the limit.
    assert!(matches!(
        load_obj_with(
            &source,
            Limits {
                max_vertices: 5,
                ..Limits::default()
            },
            |_| None
        ),
        Err(AssetError::Limit(_))
    ));
    let exact = parsed(
        &source,
        Limits {
            max_vertices: 6,
            ..Limits::default()
        },
    );
    assert_vertices(
        &exact.meshes[0].primitives[0].mesh,
        &pos,
        &uv,
        &indices,
        Some(&colors),
    );
}

#[test]
fn r58_desired_mixed_mesh_topologies_smoothing_and_materials() {
    let asset = fold(FOLD);
    let info: Vec<_> = asset
        .meshes
        .iter()
        .map(|m| {
            (
                m.name.as_str(),
                m.primitives
                    .iter()
                    .map(|p| (p.mesh.topology(), p.material, p.mesh.indices().len()))
                    .collect::<Vec<_>>(),
            )
        })
        .collect();
    println!("R58 OBJ mixed topology runs={info:?}");
    assert_eq!(
        info,
        vec![
            (
                "Fold",
                vec![
                    (Topology::TriangleList, Some(0), 3),
                    (Topology::LineList, Some(0), 2),
                    (Topology::TriangleList, Some(0), 3),
                    (Topology::LineList, Some(1), 2)
                ]
            ),
            ("Rail", vec![(Topology::LineList, Some(1), 2)])
        ],
        "R58 mixed face/line runs and line-only group must be retained"
    );
    assert_eq!(asset.materials.len(), 2);
    assert_eq!(asset.materials[0].base_color, [1., 0., 0., 1.]);
    assert_eq!(asset.materials[1].base_color, [0., 1., 0., 1.]);
    // Asset instances bind source mesh objects, not individual primitives.
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 2);
    let p = &asset.meshes[0].primitives;
    assert_smooth(&p[0].mesh);
    assert_smooth(&p[2].mesh);
    assert_eq!(
        p[0].mesh
            .vertices()
            .iter()
            .map(|v| v.position.to_array())
            .collect::<Vec<_>>(),
        [[0., 0., 0.25], [0.5, 0., 0.25], [0., 0.5, 0.25]]
    );
    assert_eq!(
        p[2].mesh
            .vertices()
            .iter()
            .map(|v| v.position.to_array())
            .collect::<Vec<_>>(),
        [[0.5, 0., 0.25], [0., 0., 0.25], [0., 0., 0.75]]
    );
    let a = [-0.75, -0.5, 0.25];
    let b = [-0.25, -0.5, 0.25];
    for (p, positions) in [
        (&p[1], [a, b]),
        (&p[3], [b, a]),
        (&asset.meshes[1].primitives[0], [a, b]),
    ] {
        assert_vertices(&p.mesh, &positions, &[[0.; 2]; 2], &[0, 1], None);
        assert!(p.colors.is_none());
    }
}

#[test]
fn r58_desired_malformed_lines_are_not_silently_ignored() {
    let prefix = format!("{TRIANGLE}vt 0 0\n");
    let malformed = [
        "",
        "1",
        "0 2",
        "4 2",
        "-4 2",
        "1/ 2",
        "1//1 2",
        "1/1/1 2",
        "1/2 2/1",
        "1/-2 2/1",
        "9223372036854775808 2",
        "bad 2",
    ];
    let mut accepted = 0;
    let mut proper = 0;
    for row in malformed {
        let text = format!("{prefix}l {row}\n");
        match load_obj(&text) {
            Ok(asset) => {
                assert_eq!(
                    asset.meshes[0].primitives[0].mesh.topology(),
                    Topology::TriangleList
                );
                accepted += 1;
                println!("R58 OBJ malformed {row:?} silently accepted");
            }
            Err(AssetError::Wavefront { line: 6, reason }) => {
                proper += 1;
                println!("R58 OBJ malformed {row:?} rejected at line6: {reason}");
            }
            Err(other) => panic!("wrong malformed-line error {row:?}: {other:?}"),
        }
    }
    println!("R58 OBJ malformed summary accepted={accepted} proper={proper}");
    assert_eq!(
        (accepted, proper),
        (0, malformed.len()),
        "R58 malformed line statements must reject at their own source line"
    );
}

#[test]
fn r58_desired_global_indices_vertices_and_batch_budgets() {
    let source = format!("{TRIANGLE}l 1 2\n");
    let exact = Limits {
        max_indices: 5,
        max_vertices: 5,
        max_entries: 2,
        ..Limits::default()
    };
    let variants = [
        (
            "indices",
            Limits {
                max_indices: 4,
                ..exact
            },
        ),
        (
            "vertices",
            Limits {
                max_vertices: 4,
                ..exact
            },
        ),
        (
            "entries",
            Limits {
                max_entries: 1,
                ..exact
            },
        ),
    ];
    let mut proper = 0;
    for (kind, limits) in variants {
        match load_obj_with(&source, limits, |_| None) {
            Err(AssetError::Limit(reason)) => {
                proper += 1;
                println!("R58 OBJ budget {kind} rejected: {reason}");
            }
            Ok(asset) => println!(
                "R58 OBJ budget {kind} silently accepted runs={}",
                asset.meshes[0].primitives.len()
            ),
            Err(other) => panic!("wrong limit result {kind}: {other:?}"),
        }
    }
    let asset = parsed(&source, exact);
    let p = &asset.meshes[0].primitives;
    println!(
        "R58 OBJ budget exact topology runs={} proper={proper}",
        p.len()
    );
    assert_eq!(
        proper, 3,
        "R58 line output must consume shared index, vertex and batch budgets"
    );
    assert_eq!(p.len(), 2);
    assert_eq!(p[0].mesh.indices().len(), 3);
    assert_vertices(
        &p[1].mesh,
        &[[0., 0., 0.25], [0.5, 0., 0.25]],
        &[[0.; 2]; 2],
        &[0, 1],
        None,
    );
}

#[test]
fn r58_desired_long_line_linear_expansion_without_polygon_cap() {
    let source = format!("{TRIANGLE}l {}\n", "1 2 ".repeat(150));
    let exact = Limits {
        max_indices: 601,
        max_vertices: 5,
        max_entries: 2,
        ..Limits::default()
    };
    let low = Limits {
        max_indices: 600,
        ..exact
    };
    let low_result = load_obj_with(&source, low, |_| None);
    println!(
        "R58 OBJ long line one-below result={:?}",
        low_result
            .as_ref()
            .map(|a| a.meshes[0].primitives.len())
            .map_err(|e| format!("{e:?}"))
    );
    let asset = parsed(&source, exact);
    let p = &asset.meshes[0].primitives;
    println!(
        "R58 OBJ long line exact runs={} emitted={:?}",
        p.len(),
        p.get(1).map(|p| p.mesh.indices().len())
    );
    assert_eq!(p.len(), 2, "R58 long explicit line must not be discarded");
    assert_eq!(p[1].mesh.topology(), Topology::LineList);
    assert_eq!(p[1].mesh.vertices().len(), 2);
    assert_eq!(p[1].mesh.indices().len(), 598);
    for (i, pair) in p[1].mesh.indices().as_chunks::<2>().0.iter().enumerate() {
        assert_eq!(
            pair,
            if i.is_multiple_of(2) {
                &[0, 1]
            } else {
                &[1, 0]
            }
        );
    }
    assert!(matches!(low_result, Err(AssetError::Limit(_))));
}

#[test]
fn r58_prior_vertex_only_and_freeform_unchanged() {
    let vertices = "v 0 0 0\nv 1 0 0\nv 0 1 0\n";
    assert!(matches!(
        load_obj(vertices),
        Err(AssetError::Invalid("OBJ contains no faces"))
    ));
    assert!(matches!(
        load_obj(&format!("{vertices}curv 0 1 1 2\n")),
        Err(AssetError::Invalid("OBJ contains no faces"))
    ));
    let source = format!("{TRIANGLE}curv 0 1 1 2\n");
    let asset = load_obj(&source).unwrap();
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    assert_eq!(
        asset.meshes[0].primitives[0].mesh.topology(),
        Topology::TriangleList
    );
    assert_eq!(asset.meshes[0].primitives[0].mesh.indices(), &[0, 1, 2]);
    println!("R58 prior vertex-only/freeform omission and face-only semantics exact");
}
