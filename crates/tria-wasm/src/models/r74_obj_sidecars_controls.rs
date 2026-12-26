//! Original caller-owned Wavefront wire and direct native importer reference.
use super::*;
use tria::assets::{Image, UvTransform, WrapMode, load_obj_with};
use tria::geometry::Topology;
use tria::render::{ColorSpace, Stage, TextureFilter};

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 80;
pub(super) const OBJ: &str = "mtllib ../materials/demo.mtl second.mtl absent.mtl\no Plate\nv -0.75 -0.5 0.25 1 0 0\nv 0.75 -0.5 0.25 0 1 0\nv -0.75 0.5 0.25 0 0 1\nvt 0.125 0.25\nvt 0.75 0.5\nvt 0.25 0.875\nvn 0 0 1\nusemtl Painted\nf 1/1/1 2/2/1 3/3/1\no Rail\nv -0.75 0.75 0.25 1 1 1\nv 0.75 0.75 0.25 1 1 1\nusemtl Plain\nl 4 5\no Marks\nv -0.5 -0.75 0.25 1 1 1\nv 0.5 -0.75 0.25 1 1 1\nusemtl Plain\np 6 7\n";
pub(super) const MTL: &str = "newmtl Painted\nKd 0.75 0.5 0.25\nKe 0.25 0.125 0.0625\nd 1\nPr 0.5\nPm 0\nmap_Kd -s 2 0.5 1 -o 0.125 0.25 0 ./tile image.tga\nmap_Ke -o 0.25 0.125 0 emissive Ç.tga\nnorm -s 1 1 1 normal.tga\n";
pub(super) const SECOND: &str =
    "newmtl Plain\nKd 0.25 0.5 0.75\nPr 0.5\nPm 0\nmap_Kd -clamp on not-present.tga\n";
pub(super) const DIFFUSE: [[u8; 3]; 4] = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 255]];
pub(super) const EMISSIVE: [[u8; 3]; 4] = [[0, 0, 0], [64, 128, 255], [255, 64, 0], [32, 255, 128]];
pub(super) const NORMAL: [[u8; 3]; 4] = [
    [128, 128, 255],
    [160, 128, 250],
    [128, 160, 250],
    [96, 128, 250],
];
pub(super) const POS: [&[[f32; 3]]; 3] = [
    &[[-0.75, -0.5, 0.25], [0.75, -0.5, 0.25], [-0.75, 0.5, 0.25]],
    &[[-0.75, 0.75, 0.25], [0.75, 0.75, 0.25]],
    &[[-0.5, -0.75, 0.25], [0.5, -0.75, 0.25]],
];
pub(super) const NAMES: [&str; 3] = ["Plate", "Rail", "Marks"];
pub(super) const UV: [[f32; 2]; 3] = [[0.125, 0.75], [0.75, 0.5], [0.25, 0.125]];
pub(super) const TOPOLOGIES: [Topology; 3] = [
    Topology::TriangleList,
    Topology::LineList,
    Topology::PointList,
];
pub(super) const RGBA: [[f32; 4]; 3] = [[1., 0., 0., 1.], [0., 1., 0., 1.], [0., 0., 1., 1.]];
pub(super) const TRS: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];
pub(super) fn rgba(colors: [[u8; 3]; 4]) -> Vec<u8> {
    colors
        .into_iter()
        .flat_map(|[r, g, b]| [r, g, b, 255])
        .collect()
}
fn tga(colors: [[u8; 3]; 4]) -> Vec<u8> {
    let mut out = vec![0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 2, 0, 24, 0x20];
    for [r, g, b] in colors {
        out.extend([b, g, r]);
    }
    out
}
pub(super) fn sidecars() -> Vec<(&'static str, Vec<u8>)> {
    vec![
        ("../materials/demo.mtl", MTL.as_bytes().to_vec()),
        ("second.mtl", SECOND.as_bytes().to_vec()),
        ("./tile image.tga", tga(DIFFUSE)),
        ("emissive Ç.tga", tga(EMISSIVE)),
        ("normal.tga", tga(NORMAL)),
        // Deliberately wrong, normalized-looking name, not a valid substitute.
        ("tile image.tga", tga([[0, 0, 0]; 4])),
    ]
}
pub(super) fn direct(files: &[(&str, Vec<u8>)]) -> (Asset, Vec<String>) {
    let mut requests = Vec::new();
    let limits = Limits {
        max_file_bytes: 16 << 20,
        max_buffer_bytes: 32 << 20,
        ..Limits::default()
    };
    let asset = load_obj_with(OBJ, limits, |name| {
        requests.push(name.to_owned());
        files
            .iter()
            .find(|(n, _)| *n == name)
            .map(|(_, b)| b.as_slice())
    })
    .unwrap();
    (asset, requests)
}
pub(super) fn analytic(asset: &Asset, requests: &[String]) {
    assert_eq!(
        requests,
        [
            "../materials/demo.mtl",
            "./tile image.tga",
            "emissive Ç.tga",
            "normal.tga",
            "second.mtl",
            "absent.mtl"
        ]
    );
    assert_eq!(asset.warnings, ["unresolved material library: absent.mtl"]);
    assert!(asset.animations.is_empty() && asset.lights.is_empty() && asset.skins.is_empty());
    assert_eq!(asset.meshes.len(), 3);
    assert_eq!(asset.nodes.len(), 3);
    for (i, (node, mesh)) in asset.nodes.iter().zip(&asset.meshes).enumerate() {
        assert_eq!(node.name, NAMES[i]);
        assert_eq!(node.mesh, Some(i));
        assert_eq!(mesh.name, NAMES[i]);
        assert_eq!(mesh.primitives.len(), 1);
        let p = &mesh.primitives[0];
        assert_eq!(p.material, Some(usize::from(i != 0)));
        assert_eq!(p.mesh.topology(), TOPOLOGIES[i]);
        assert_eq!(
            p.mesh
                .vertices()
                .iter()
                .map(|v| v.position.to_array())
                .collect::<Vec<_>>()
                .as_slice(),
            POS[i]
        );
        let indices: Vec<u32> = (0..POS[i].len() as u32).collect();
        assert_eq!(p.mesh.indices(), indices);
        if i == 0 {
            assert_eq!(
                p.mesh
                    .vertices()
                    .iter()
                    .map(|v| v.normal.to_array())
                    .collect::<Vec<_>>(),
                [[0., 0., 1.]; 3]
            );
            assert_eq!(
                p.mesh.vertices().iter().map(|v| v.uv).collect::<Vec<_>>(),
                UV
            );
            assert_eq!(p.mesh.colors().unwrap(), RGBA);
        }
    }
    assert_eq!(
        asset
            .materials
            .iter()
            .map(|m| m.name.as_str())
            .collect::<Vec<_>>(),
        ["Painted", "Plain"]
    );
    let p = &asset.materials[0];
    let q = &asset.materials[1];
    assert_eq!(p.base_color, [0.75, 0.5, 0.25, 1.]);
    assert_eq!(p.emissive, [0.25, 0.125, 0.0625]);
    assert_eq!(
        p.uv.base_color,
        UvTransform {
            scale: [2., 0.5],
            offset: [0.125, 0.25],
            ..UvTransform::default()
        }
    );
    assert_eq!(
        p.uv.emissive,
        UvTransform {
            offset: [0.25, -0.125],
            ..UvTransform::default()
        }
    );
    assert_eq!(p.uv.normal, UvTransform::default());
    assert_eq!(
        [p.base_color_texture, p.emissive_texture, p.normal_texture],
        [Some(0), Some(1), Some(2)]
    );
    assert!(q.base_color_texture.is_none());
    assert_eq!(q.base_color, [0.25, 0.5, 0.75, 1.]);
    assert_eq!(asset.images.len(), 3);
    assert_eq!(asset.textures.len(), 3);
    for (i, pixels) in [DIFFUSE, EMISSIVE, NORMAL].into_iter().enumerate() {
        assert_eq!(asset.textures[i].wrap_s, WrapMode::Repeat);
        assert_eq!(asset.textures[i].wrap_t, WrapMode::Repeat);
        let data = asset.decode_texture(i).unwrap();
        assert_eq!((data.width, data.height), (2, 2));
        assert_eq!(data.pixels, rgba(pixels));
    }
}
pub(super) fn engine(stage: Option<Stage>) -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    if let Some(stage) = stage {
        e.stage = stage;
    }
    e.set_camera_with_up(&[0., 0., 3.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    e
}
pub(super) fn image(e: &mut TriaEngine) -> (Vec<u8>, Vec<f32>) {
    let rgb = e.render_cpu().unwrap();
    let depth = e.framebuffer.as_ref().unwrap().depth().to_vec();
    assert_eq!(rgb.len(), (W * H * 4) as usize);
    assert_eq!(depth.len(), (W * H) as usize);
    assert!(depth.iter().filter(|&&z| z < 1.).count() > 400);
    assert!(
        rgb.as_chunks::<4>()
            .0
            .iter()
            .any(|p| p[0] > 40 || p[1] > 40 || p[2] > 40)
    );
    (rgb, depth)
}
pub(super) fn texture_data(m: &Material) {
    for (t, pixels, space) in [
        (m.texture.as_ref().unwrap(), DIFFUSE, ColorSpace::Srgb),
        (
            m.emissive_texture.as_ref().unwrap(),
            EMISSIVE,
            ColorSpace::Srgb,
        ),
        (
            m.normal_texture.as_ref().unwrap(),
            NORMAL,
            ColorSpace::Linear,
        ),
    ] {
        assert_eq!((t.width(), t.height()), (2, 2));
        assert_eq!(t.rgba(), rgba(pixels));
        assert_eq!(t.color_space(), space);
        assert_eq!(t.filter(), TextureFilter::Linear);
        assert!(!t.linear_level_zero() && !t.uses_secondary_uv());
    }
}
pub(super) fn state(e: &TriaEngine) -> ([usize; 6], Vec<u8>, Vec<u32>) {
    (
        [
            e.models.len(),
            e.nodes.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len(),
            e.stage.scene.len(),
        ],
        e.export_scene_glb(false).unwrap(),
        e.light_ids(),
    )
}
pub(super) fn fingerprint(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325, |h, &v| {
        (h ^ u64::from(v)).wrapping_mul(0x100000001b3)
    })
}
#[test]
fn r74_obj_native_existing_reference() {
    let (asset, requests) = direct(&sidecars());
    analytic(&asset, &requests);
    let imported = Imported::from_asset_with_texture_budget(&asset, 64 << 20).unwrap();
    assert_eq!(imported.warnings, asset.warnings);
    let plate = imported.nodes[0].unwrap();
    let p = imported.stage.node_bindings(plate)[0];
    texture_data(imported.stage.materials.get(p.material).unwrap());
    let mut e = engine(Some(imported.stage));
    let (rgb, depth) = image(&mut e);
    let glb = e.export_scene_glb(false).unwrap();
    assert!(glb.starts_with(b"glTF"));
    let re = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
    assert!(re.asset().animations.is_empty());
    for (name, top) in NAMES.into_iter().zip(TOPOLOGIES) {
        let node = re.asset().nodes.iter().find(|n| n.name == name).unwrap();
        assert_eq!(
            re.asset().meshes[node.mesh.unwrap()].primitives[0]
                .mesh
                .topology(),
            top
        );
    }
    println!(
        "R74_OBJ_NATIVE control=direct rgba={:016x} depth_count={} glb_bytes={} requests=6 textures=3 geometry=3",
        fingerprint(&rgb),
        depth.iter().filter(|&&z| z < 1.).count(),
        glb.len()
    );
}
#[test]
fn r74_obj_native_existing_literal_and_budget_controls() {
    let mut files = sidecars();
    files.retain(|(k, _)| *k != "./tile image.tga");
    let (a, requests) = direct(&files);
    assert_eq!(requests[1], "./tile image.tga");
    assert!(matches!(&a.images[0],Image::External(name) if name=="./tile image.tga"));
    assert!(Imported::from_asset_with_texture_budget(&a, 64 << 20).is_err());
    let (a, _) = direct(&sidecars());
    assert!(Imported::from_asset_with_texture_budget(&a, 47).is_err());
    assert!(Imported::from_asset_with_texture_budget(&a, 48).is_ok());
    let limits = Limits {
        max_file_bytes: OBJ.len() - 1,
        ..Limits::default()
    };
    let mut requests = 0;
    let err = load_obj_with(OBJ, limits, |_| {
        requests += 1;
        None
    })
    .unwrap_err();
    assert_eq!(err, AssetError::Limit("OBJ bytes"));
    assert_eq!(requests, 0);
    let invalid = load_obj_with("mtllib bad.mtl\nv 0 0 0\np 1\n", Limits::default(), |_| {
        Some(&[0xff][..])
    })
    .unwrap_err();
    assert_eq!(invalid, AssetError::Invalid("MTL UTF-8"));
    let point = "mtllib empty.mtl\nv 0 0 0\np 1\n";
    let present = load_obj_with(point, Limits::default(), |_| Some(&[][..])).unwrap();
    let absent = load_obj_with(point, Limits::default(), |_| None).unwrap();
    assert!(present.warnings.is_empty());
    assert_eq!(absent.warnings, ["unresolved material library: empty.mtl"]);
    assert_eq!(
        present.meshes[0].primitives[0].mesh,
        absent.meshes[0].primitives[0].mesh
    );
    println!(
        "R74_OBJ_NATIVE control=literal alias_not_substituted=true view_budget_47_48=true source_preflight=true invalid_mtl=true empty_distinct=true"
    );
}
