//! Original Wavefront fixtures and regression cases.
use tria_assets::{AlphaMode, AssetError, Limits, load_obj, load_obj_with};
use tria_math::Vec3;

const TRIANGLE: &str = "v 0 0 0\nv 1 0 0\nv 0 1 0\n";

#[test]
fn concave_sign_keeps_winding_area_uvs_and_materials() {
    let asset = load_obj_with(
        include_str!("../fixtures/wayfinder.obj"),
        Limits::default(),
        |name| {
            (name == "wayfinder.mtl")
                .then_some(include_bytes!("../fixtures/wayfinder.mtl").as_slice())
        },
    )
    .unwrap();
    assert!(asset.warnings.is_empty());
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 2);
    let mesh = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.triangle_count(), 5);
    assert_eq!(mesh.vertices().len(), 7);
    assert_eq!(mesh.vertices()[0].uv, [0., 0.75]);
    let mut signed_area = 0.;
    for triangle in mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = [0, 1, 2].map(|i| mesh.vertices()[triangle[i] as usize].position);
        let twice = (b - a).cross(c - a);
        assert!(twice.z > 0.);
        signed_area += twice.z * 0.5;
    }
    // A rectangle and a triangle.
    assert!((signed_area - (1.15 * 0.70 + 0.85 * 1.5 * 0.5)).abs() < 1e-5);
    let mast = &asset.meshes[1].primitives[0];
    assert_eq!(mast.mesh.vertices()[0].normal, Vec3::Z);
    let bronze = &asset.materials[mast.material.unwrap()];
    assert_eq!(bronze.name, "Bronze");
    assert_eq!(bronze.metallic, 0.85);
    assert_eq!(bronze.roughness, 0.3);
}

#[test]
fn separate_indices_smoothing_and_color_seams() {
    let text =
        "v 0 0 0 1 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nvt 0 0\nvt 1 1\ns 8\nf 1/1 2 3\nf 2 1/2 4";
    let a = load_obj(text).unwrap();
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh.vertices().len(), 5);
    let seam: Vec<_> = p
        .mesh
        .vertices()
        .iter()
        .filter(|v| v.position == Vec3::ZERO)
        .collect();
    assert_eq!(seam.len(), 2);
    assert_ne!(seam[0].uv, seam[1].uv);
    for v in seam {
        assert!((v.normal - (Vec3::Y + Vec3::Z).try_normalize().unwrap()).length() < 1e-6);
    }
    let colors = p.colors.as_ref().unwrap();
    assert_eq!(colors.len(), p.mesh.vertices().len());
    assert_eq!(colors[0], [1., 0., 0., 1.]);
    assert_eq!(colors[1], [1.; 4]);
    let split = load_obj(&text.replace("s 8", "s off")).unwrap();
    assert_eq!(split.meshes[0].primitives[0].mesh.vertices().len(), 6);
}

#[test]
fn vertex_colors_survive_our_own_writer() {
    let mut mesh = tria_geometry::MeshData::plane(1., 1.).unwrap();
    let written = [0.2, 0.5, 0.05, 1.];
    mesh.set_colors(Some(vec![written; 4])).unwrap();
    let asset = load_obj(&tria_geometry::to_obj(&mesh).unwrap()).unwrap();
    for color in asset.meshes[0].primitives[0].colors.as_ref().unwrap() {
        for (read, expected) in color.iter().zip(written) {
            assert!((read - expected).abs() < 1e-5, "{color:?}");
        }
    }
}

#[test]
fn resolver_is_explicit_and_unresolved_images_remain_opaque() {
    let text = format!("mtllib colors.mtl\n{TRIANGLE}usemtl Amber\nf 1 2 3\nusemtl Ruby\nf 3 2 1");
    let mtl = b"newmtl Amber\nTr .75\nmap_Kd ../untrusted.png\nnewmtl Ruby\nd .8\nKe 1 0 0";
    let mut requested = Vec::new();
    let asset = load_obj_with(&text, Limits::default(), |uri| {
        requested.push(uri.to_string());
        (uri == "colors.mtl").then_some(mtl.as_slice())
    })
    .unwrap();
    assert_eq!(requested, ["colors.mtl", "../untrusted.png"]);
    assert_eq!(asset.meshes[0].primitives.len(), 2);
    assert_eq!(asset.materials[0].base_color[3], 0.25);
    assert_eq!(asset.materials[0].alpha_mode, AlphaMode::Blend);
    assert_eq!(asset.materials[1].emissive, [1., 0., 0.]);
    assert_eq!(asset.materials[1].base_color[3], 0.8);
    assert!(matches!(
        asset.decode_texture(0),
        Err(AssetError::MissingResource(_))
    ));
    assert_eq!(load_obj(&text).unwrap().warnings.len(), 1);
}

#[test]
fn invalid_corner_forms_are_reported_on_their_own_line() {
    for face in [
        "0 2 3",
        "4 2 3",
        "-4 2 3",
        "1/ 2 3",
        "1// 2 3",
        "1/1 2 3",
        "1/2/3/4 2 3",
        "1//1 2 3",
        "1 2",
        "bad 2 3",
        "-9223372036854775808 1 2",
    ] {
        let text = format!("{TRIANGLE}f {face}");
        assert!(
            matches!(load_obj(&text), Err(AssetError::Wavefront { line: 4, .. })),
            "{face}"
        );
    }
    assert!(load_obj("v nan 0 1").is_err());
    assert!(load_obj("v 1e90 1 0").is_err());
    assert!(load_obj(TRIANGLE).is_err());
}

#[test]
fn global_obj_budgets_cover_all_groups_and_all_face_corners() {
    let text = format!("{TRIANGLE}f 1 2 3\ng Other\nf 1 2 3");
    for limits in [
        Limits {
            max_indices: 5,
            ..Default::default()
        },
        Limits {
            max_vertices: 5,
            ..Default::default()
        },
        Limits {
            max_file_bytes: 2,
            ..Default::default()
        },
        Limits {
            max_entries: 1,
            ..Default::default()
        },
    ] {
        assert!(matches!(
            load_obj_with(&text, limits, |_| None),
            Err(AssetError::Limit(_))
        ));
    }
    assert!(matches!(
        load_obj(&format!("{TRIANGLE}f {}", "1 ".repeat(257))),
        Err(AssetError::Limit(_))
    ));
}
