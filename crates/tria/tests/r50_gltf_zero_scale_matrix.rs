//! A glTF affine matrix with explicit zero-scale columns can be equivalent
//! to legal TRS. These independent fixtures isolate local transform data,
//! unlit planar geometry, hierarchy, and strict non-TRS rejection.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, AssetError},
    export::GlbExport,
    prelude::*,
};

const NAMES: [&str; 7] = [
    "flat",
    "reflected",
    "line parent",
    "line child",
    "point parent",
    "point child",
    "peer",
];
const HALF: f32 = std::f32::consts::FRAC_1_SQRT_2;
const POS: [[f32; 3]; 4] = [
    [-0.17, -0.17, 0.],
    [0.17, -0.17, 0.],
    [0.17, 0.17, 0.],
    [-0.17, 0.17, 0.],
];
const IDX: [u16; 6] = [0, 1, 2, 0, 2, 3];
const MATS: [[f32; 16]; 4] = [
    [
        0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 0., 0., -0.35, -0.16, 0.25, 1.,
    ],
    [
        -1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 0., 0., 0.35, -0.16, 0.25, 1.,
    ],
    [
        0., 0., 0., 0., 0., 0., -2., 0., 0., 0., 0., 0., 2., 3., 4., 1.,
    ],
    [
        0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 4., 5., 6., 1.,
    ],
];
const SIZE: [u32; 2] = [123, 93];

fn fixture(matrix: bool) -> Vec<u8> {
    let mut wire = POS
        .into_iter()
        .chain([[0., 0., 1.]; 4])
        .flatten()
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    wire.extend(IDX.into_iter().flat_map(u16::to_le_bytes));
    assert_eq!(wire.len(), 108);
    let trs = [
        format!(
            "\"translation\":[-0.35,-0.16,0.25],\"rotation\":[0,0,{HALF:?},{HALF:?}],\"scale\":[1,1,0]"
        ),
        "\"translation\":[0.35,-0.16,0.25],\"scale\":[-1,1,0]".into(),
        format!(
            "\"translation\":[2,3,4],\"rotation\":[{:?},0,0,{HALF:?}],\"scale\":[0,2,0]",
            -HALF
        ),
        "\"translation\":[4,5,6],\"scale\":[0,0,0]".into(),
    ];
    let transform = |i: usize| {
        if matrix {
            format!("\"matrix\":{:?}", MATS[i])
        } else {
            trs[i].clone()
        }
    };
    let text = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_unlit"],
"buffers":[{{"byteLength":108}}],"bufferViews":[{{"buffer":0,"byteLength":48,"target":34962}},{{"buffer":0,"byteOffset":48,"byteLength":48,"target":34962}},{{"buffer":0,"byteOffset":96,"byteLength":12,"target":34963}}],
"accessors":[{{"bufferView":0,"componentType":5126,"count":4,"type":"VEC3","min":[-0.17,-0.17,0],"max":[0.17,0.17,0]}},{{"bufferView":1,"componentType":5126,"count":4,"type":"VEC3"}},{{"bufferView":2,"componentType":5123,"count":6,"type":"SCALAR"}}],
"materials":[{{"pbrMetallicRoughness":{{"baseColorFactor":[0.18,0.67,0.9,1]}},"doubleSided":true,"extensions":{{"KHR_materials_unlit":{{}}}}}}],
"meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":0}}]}}],
"nodes":[{{"name":"flat","mesh":0,{m0}}},{{"name":"reflected","mesh":0,{m1}}},{{"name":"line parent","children":[3],{m2}}},{{"name":"line child","translation":[0,0.5,0]}},{{"name":"point parent","children":[5],{m3}}},{{"name":"point child","translation":[1,2,3]}},{{"name":"peer","mesh":0,"translation":[0,0.5,0.25]}}],
"scenes":[{{"nodes":[0,1,2,4,6]}}],"scene":0}}"#,
        m0 = transform(0),
        m1 = transform(1),
        m2 = transform(2),
        m3 = transform(3)
    );
    let mut json = text.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let total = 12 + 8 + json.len() + 8 + wire.len();
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend((total as u32).to_le_bytes());
    glb.extend((json.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend((wire.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(wire);
    assert_eq!(glb.len(), total);
    glb
}
fn node(s: &Stage, name: &str) -> NodeId {
    let matches = s
        .scene
        .world_nodes()
        .unwrap()
        .into_iter()
        .filter(|n| s.scene.node(n.id).unwrap().name() == name)
        .collect::<Vec<_>>();
    assert_eq!(matches.len(), 1, "{name}");
    matches[0].id
}
fn near_matrix(a: Mat4, b: Mat4) {
    for (i, (x, y)) in a.elements.into_iter().zip(b.elements).enumerate() {
        assert!(
            (f64::from(x) - f64::from(y)).abs() <= 2e-6 * f64::from(y.abs().max(1.)),
            "matrix element {i}: {x} != {y}"
        );
    }
}
fn check_hierarchy(stage: &Stage) {
    for (name, mat) in [NAMES[0], NAMES[1], NAMES[2], NAMES[4]]
        .into_iter()
        .zip(MATS)
    {
        let local = stage
            .scene
            .node(node(stage, name))
            .unwrap()
            .transform()
            .matrix()
            .unwrap();
        near_matrix(local, Mat4::from_cols(mat));
    }
    // The authoring stage retains all three bindings even though its current
    // extraction policy omits the singular draws. Compare actual transformed
    // vertices against independent planar/world-coordinate arithmetic.
    let mut handles = Vec::new();
    for name in ["flat", "reflected", "peer"] {
        let id = node(stage, name);
        let bindings = stage.node_bindings(id);
        assert_eq!(bindings.len(), 1);
        handles.push(bindings[0].mesh);
        let mesh = stage.meshes.get(bindings[0].mesh).unwrap();
        assert_eq!(mesh.vertices().len(), POS.len());
        let world = stage.scene.world_matrix(id).unwrap();
        for (v, [x, y, _]) in mesh.vertices().iter().zip(POS) {
            let p = world.transform_point(v.position).unwrap();
            let want = match name {
                "flat" => Vec3::new(-y - 0.35, x - 0.16, 0.25),
                "reflected" => Vec3::new(-x + 0.35, y - 0.16, 0.25),
                "peer" => Vec3::new(x, y + 0.5, 0.25),
                _ => unreachable!(),
            };
            assert!(
                (p - want).length() < 1e-6,
                "{name} vertex {p:?} != {want:?}"
            );
        }
    }
    assert_eq!(handles, vec![handles[0]; 3]);
    let origin = |name: &str| {
        stage
            .scene
            .world_matrix(node(stage, name))
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap()
    };
    for (name, expected) in [
        ("line child", Vec3::new(2., 3., 3.)),
        ("point child", Vec3::new(4., 5., 6.)),
    ] {
        let p = origin(name);
        assert!((p - expected).length() < 1e-6, "{name} {p:?}");
    }
}
fn capture(s: &Stage) -> SoftwareFramebuffer {
    let mut f = s.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    // Existing native policy omits draws lacking an invertible normal matrix.
    // The glTF structure/geometry correction deliberately does not change it.
    assert_eq!(f.draws.len(), 1);
    assert_eq!(f.draws[0].node, node(s, "peer"));
    assert_eq!(f.draws[0].mesh.triangle_count(), 2);
    let peer = Ray::new(Vec3::new(0., 0.5, 2.), -Vec3::Z).unwrap();
    assert_eq!(f.pick(peer).unwrap().node, node(s, "peer"));
    for x in [-0.35, 0.35] {
        let ray = Ray::new(Vec3::new(x, -0.16, 2.), -Vec3::Z).unwrap();
        assert!(
            f.pick(ray).is_none(),
            "native singular draw omission unchanged"
        );
    }
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&f, 1).unwrap();
    assert!(im.depth().iter().filter(|&&d| d < 1.).count() > 200);
    im
}
fn diff(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(a, b)| a != b)
        .count()
}
fn matrix_only(matrix: [f32; 16], extra: &str) -> Result<assets::Asset, AssetError> {
    assets::load_gltf(
        format!(r#"{{"asset":{{"version":"2.0"}},"nodes":[{{"matrix":{matrix:?}{extra}}}]}}"#)
            .as_bytes(),
    )
}

#[test]
fn r50_prior_legal_zero_trs_authoring_hierarchy_and_peer_export() {
    let trs = fixture(false);
    let matrix = fixture(true);
    // Optional explicit evidence directory only: emit the identical native
    // fixture bytes for an independently executable Blender import witness.
    if let Some(dir) = std::env::var_os("TRIA_R50_WITNESS_DIR") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::write(dir.join("matrix.glb"), &matrix).unwrap();
        std::fs::write(dir.join("trs.glb"), &trs).unwrap();
    }
    let m = Imported::glb(&trs).unwrap();
    check_hierarchy(&m.stage);
    let a = capture(&m.stage);
    let back = Imported::glb(&GlbExport::new(&m.stage).to_bytes().unwrap()).unwrap();
    check_hierarchy(&back.stage);
    assert_eq!(diff(&a, &capture(&back.stage)), 0);
    // Do not broaden public arbitrary-matrix decomposition.
    assert!(Transform::from_matrix(Mat4::from_cols(MATS[0])).is_none());
    let full = [
        0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ];
    let full_asset = matrix_only(full, "").unwrap();
    near_matrix(
        full_asset.nodes[0].transform.matrix().unwrap(),
        Mat4::from_cols(full),
    );
    println!(
        "R50_MATRIX/positive zero_trs=true hierarchy=true world_vertices=12 bindings=3 singular_draws_omitted=2 peer_pick=true coverage={} export_diff=0 public_decompose_rejects=true full_rank=true",
        a.depth().iter().filter(|&&d| d < 1.).count()
    );
}

#[test]
fn r50_prior_non_trs_matrices_remain_rejected() {
    let mut shear = MATS[0];
    shear[5] = 0.2; // surviving two columns are not perpendicular.
    let mut dependent = MATS[0];
    dependent[4..7].copy_from_slice(&[0., 2., 0.]);
    let mut projective = MATS[0];
    projective[3] = 0.1;
    let mut full_shear = shear;
    full_shear[10] = 1.;
    let mut nonzero_dependent = dependent;
    nonzero_dependent[8..11].copy_from_slice(&[0., 3., 0.]);
    for (i, mat) in [shear, dependent, projective, full_shear, nonzero_dependent]
        .into_iter()
        .enumerate()
    {
        assert!(
            matches!(
                matrix_only(mat, ""),
                Err(AssetError::Invalid("matrix cannot be represented as TRS"))
            ),
            "case {i}"
        );
    }
    assert!(matches!(
        matrix_only(MATS[0], ",\"scale\":[0,0,0]"),
        Err(AssetError::Invalid("matrix and TRS on one node"))
    ));
    println!("R50_MATRIX/positive non_trs_rejected=5 mixed_rejected=true");
}

#[test]
fn r50_desired_zero_scale_matrix_matches_trs_authoring_and_visible_peer() {
    let wanted = Imported::glb(&fixture(false)).unwrap();
    let b = capture(&wanted.stage);
    let actual = match Imported::glb(&fixture(true)) {
        Ok(model) => model,
        Err(error) => {
            println!("R50_MATRIX/desired accepted=false error={error}");
            panic!("R50 desired legal zero-scale node matrices preserve equivalent TRS");
        }
    };
    check_hierarchy(&actual.stage);
    for name in NAMES {
        near_matrix(
            actual
                .stage
                .scene
                .world_matrix(node(&actual.stage, name))
                .unwrap(),
            wanted
                .stage
                .scene
                .world_matrix(node(&wanted.stage, name))
                .unwrap(),
        );
    }
    let a = capture(&actual.stage);
    let back = Imported::glb(&GlbExport::new(&actual.stage).to_bytes().unwrap()).unwrap();
    check_hierarchy(&back.stage);
    let d = diff(&a, &b);
    let r = diff(&capture(&back.stage), &b);
    println!(
        "R50_MATRIX/desired accepted=true world_vertices=12 bindings=3 singular_draws_omitted=2 peer_pick=true desired_diff={d} roundtrip_diff={r} coverage={}",
        a.depth().iter().filter(|&&d| d < 1.).count()
    );
    assert!(
        d == 0 && r == 0,
        "R50 desired legal zero-scale node matrices preserve equivalent TRS"
    );
}

#[test]
fn r50_desired_missing_axis_completion_preserves_arbitrary_surviving_columns() {
    // Axis order, single/rank-two/fully collapsed cases, signed direction,
    // non-axis-aligned columns and exact local translation.
    let cases = [
        [
            0.6, 0.8, 0., 0., -1.6, 1.2, 0., 0., 0., 0., 0., 0., 10000., 2., -3., 1.,
        ],
        [
            0., 0., 0., 0., 0., 1., 0., 0., 0.6, 0., 0.8, 0., 1., 2., 3., 1.,
        ],
        [
            0.6, 0., 0.8, 0., 0., 0., 0., 0., -0.8, 0., 0.6, 0., 1., 2., 3., 1.,
        ],
        [
            0., -2., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 1., 2., 3., 1.,
        ],
        [
            0., 0., 0., 0., 0.6, 0.8, 0., 0., 0., 0., 0., 0., 1., 2., 3., 1.,
        ],
        [
            0., 0., 0., 0., 0., 0., 0., 0., 0., -2., 0., 0., 1., 2., 3., 1.,
        ],
        [
            0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 0., 1., 2., 3., 1.,
        ],
    ];
    let mut count = 0;
    for (i, mat) in cases.into_iter().enumerate() {
        match matrix_only(mat, "") {
            Ok(asset) => {
                let t = asset.nodes[0].transform;
                near_matrix(t.matrix().unwrap(), Mat4::from_cols(mat));
                assert_eq!(
                    t.translation(),
                    Vec3::from_array(mat[12..15].try_into().unwrap())
                );
                count += 1;
            }
            Err(error) => println!("R50_MATRIX/case {i} accepted=false error={error}"),
        }
    }
    println!(
        "R50_MATRIX/arbitrary accepted={count} total={}",
        cases.len()
    );
    assert_eq!(
        count,
        cases.len(),
        "R50 desired legal exact-zero columns reconstruct surviving local axes"
    );
}
