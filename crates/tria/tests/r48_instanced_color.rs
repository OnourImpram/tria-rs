//! Independently authored exact RGB _COLOR_0 convention used by the Three.js
//! instancing exporter. This is optional custom-attribute interoperability,
//! not a normative EXT_mesh_gpu_instancing core requirement.
#![cfg(feature = "assets")]

use std::sync::Arc;
use tria::{
    ImportError,
    assets::{self, AssetError, Limits},
    export::GlbExport,
    prelude::*,
    render::Handle,
};

const SIZE: [u32; 2] = [121, 81];
const POS: [[f32; 3]; 4] = [
    [-0.17, -0.23, 0.25],
    [0.17, -0.23, 0.25],
    [0.17, 0.23, 0.25],
    [-0.17, 0.23, 0.25],
];
const IDX: [u16; 6] = [0, 1, 2, 0, 2, 3];
const UV: [f32; 2] = [0.25, 0.5];
const VERTEX_COLOR: [f32; 4] = [1., 0.75, 0.5, 1.];
const BASE: [f32; 4] = [0.75, 0.5, 0.875, 0.75];
const TINTS: [[f32; 3]; 4] = [[1., 0., 0.], [0., 1., 0.], [1., 0., 0.], [1.; 3]];
const XS: [f32; 4] = [-0.75, -0.25, 0.25, 0.75];
const GROUP_Y: f32 = -0.36;
const PEER_Y: f32 = 0.45;
const WARN: &str = "custom instance attributes ignored";
const PIXEL: [u8; 4] = [255; 4];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Kind {
    Color,
    None,
    Unknown,
    ColorAndUnknown,
    UnsupportedVec4,
    OutOfRange,
    BadCount,
    NonFinite,
}

fn geometry(kind: Kind) -> Vec<u8> {
    let mut wire = Vec::new();
    wire.extend(POS.into_iter().flatten().flat_map(f32::to_le_bytes));
    wire.extend(
        [[0_f32, 0., 1.]; 4]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    wire.extend(
        [VERTEX_COLOR; 4]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    wire.extend([UV; 4].into_iter().flatten().flat_map(f32::to_le_bytes));
    wire.extend(IDX.into_iter().flat_map(u16::to_le_bytes));
    wire.extend(
        XS.into_iter()
            .flat_map(|x| [x, 0., 0.])
            .flat_map(f32::to_le_bytes),
    );
    let mut t = TINTS;
    if kind == Kind::OutOfRange {
        t[0][0] = 2.;
    }
    if kind == Kind::NonFinite {
        t[0][0] = f32::NAN;
    }
    if kind == Kind::UnsupportedVec4 {
        wire.extend(
            t.into_iter()
                .flat_map(|[r, g, b]| [r, g, b, 0.5])
                .flat_map(f32::to_le_bytes),
        );
    } else {
        wire.extend(t.into_iter().flatten().flat_map(f32::to_le_bytes));
        // Keep the independent custom SCALAR attribute at the same offset.
        wire.extend([0_u8; 16]);
    }
    wire.extend([7_f32, 8., 9., 10.].into_iter().flat_map(f32::to_le_bytes));
    assert_eq!(wire.len(), 332);
    wire
}

fn document(kind: Kind) -> String {
    let attrs = match kind {
        Kind::None => r#""TRANSLATION":5"#,
        Kind::Unknown => r#""TRANSLATION":5,"_ID":7"#,
        Kind::ColorAndUnknown => r#""TRANSLATION":5,"_COLOR_0":6,"_ID":7"#,
        _ => r#""TRANSLATION":5,"_COLOR_0":6"#,
    };
    let (shape, count, len) = match kind {
        Kind::UnsupportedVec4 => ("VEC4", 4, 64),
        Kind::BadCount => ("VEC3", 3, 48),
        _ => ("VEC3", 4, 48),
    };
    format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["EXT_mesh_gpu_instancing","KHR_materials_unlit"],"extensionsRequired":["EXT_mesh_gpu_instancing"],
      "buffers":[{{"uri":"instances.bin","byteLength":332}}],
      "bufferViews":[{{"buffer":0,"byteLength":48}},{{"buffer":0,"byteOffset":48,"byteLength":48}},
      {{"buffer":0,"byteOffset":96,"byteLength":64}},{{"buffer":0,"byteOffset":160,"byteLength":32}},
      {{"buffer":0,"byteOffset":192,"byteLength":12}},{{"buffer":0,"byteOffset":204,"byteLength":48}},
      {{"buffer":0,"byteOffset":252,"byteLength":{len}}},{{"buffer":0,"byteOffset":316,"byteLength":16}}],
      "accessors":[{{"bufferView":0,"type":"VEC3","componentType":5126,"count":4,"min":[-0.17,-0.23,0.25],"max":[0.17,0.23,0.25]}},
      {{"bufferView":1,"type":"VEC3","componentType":5126,"count":4}},{{"bufferView":2,"type":"VEC4","componentType":5126,"count":4}},
      {{"bufferView":3,"type":"VEC2","componentType":5126,"count":4}},{{"bufferView":4,"type":"SCALAR","componentType":5123,"count":6}},
      {{"bufferView":5,"type":"VEC3","componentType":5126,"count":4}},{{"bufferView":6,"type":"{shape}","componentType":5126,"count":{count}}},
      {{"bufferView":7,"type":"SCALAR","componentType":5126,"count":4}}],
      "images":[{{"uri":"white.png"}}],"samplers":[{{"magFilter":9728,"minFilter":9728}}],"textures":[{{"source":0,"sampler":0}}],
      "materials":[{{"name":"Shared tint","pbrMetallicRoughness":{{"baseColorFactor":[0.75,0.5,0.875,0.75],"baseColorTexture":{{"index":0}}}},
      "alphaMode":"MASK","alphaCutoff":0.5,"extensions":{{"KHR_materials_unlit":{{}}}}}}],
      "meshes":[{{"name":"Shared quad","primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,"COLOR_0":2,"TEXCOORD_0":3}},"indices":4,"material":0}}]}}],
      "nodes":[{{"name":"Instances","mesh":0,"translation":[0,{GROUP_Y},0],"extensions":{{"EXT_mesh_gpu_instancing":{{"attributes":{{{attrs}}}}}}}}},
      {{"name":"Ordinary peer","mesh":0,"translation":[0,{PEER_Y},0]}}],"scenes":[{{"nodes":[0,1]}}],"scene":0}}"#
    )
}
fn import(kind: Kind, samples: usize, bytes: usize) -> Result<Imported, ImportError> {
    let png = tria::render::encode_png(1, 1, &PIXEL).unwrap();
    let bin = geometry(kind);
    let limits = Limits {
        max_samples: samples,
        ..Limits::default()
    };
    Imported::gltf_with_limits(&document(kind), limits, bytes, |uri| match uri {
        "instances.bin" => Some(bin.clone()),
        "white.png" => Some(png.clone()),
        _ => panic!("unexpected URI {uri}"),
    })
}
fn base_color(t: [f32; 3]) -> [f32; 4] {
    [BASE[0] * t[0], BASE[1] * t[1], BASE[2] * t[2], BASE[3]]
}
fn reference(colored: bool) -> Stage {
    let vertices = POS
        .into_iter()
        .map(|p| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::Z,
            uv: UV,
        })
        .collect();
    let mut mesh = MeshData::from_vertices_with_topology(
        vertices,
        IDX.map(u32::from).to_vec(),
        Topology::TriangleList,
    )
    .unwrap();
    mesh.set_colors(Some(vec![VERTEX_COLOR; 4])).unwrap();
    let mut s = Stage::default();
    let g = s.meshes.insert(mesh);
    let texture = Arc::new(
        Texture::new(1, 1, PIXEL.to_vec())
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    );
    for i in 0..5 {
        let tint = if i < 4 && colored { TINTS[i] } else { [1.; 3] };
        let m = s.materials.insert(Material {
            base_color: base_color(tint),
            texture: Some(texture.clone()),
            unlit: true,
            alpha_cutoff: Some(0.5),
            ..Default::default()
        });
        let mut n = Node::new(i.to_string());
        *n.transform_mut() = Transform::new(
            if i < 4 {
                Vec3::new(XS[i], GROUP_Y, 0.)
            } else {
                Vec3::new(0., PEER_Y, 0.)
            },
            Quat::IDENTITY,
            Vec3::ONE,
        );
        let n = s.scene.add_root(n).unwrap();
        s.attach(n, g, m).unwrap();
    }
    s
}
fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut im = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    im.render_with_workers(&f, 1).unwrap();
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
fn centers(im: &SoftwareFramebuffer) -> [[u8; 4]; 5] {
    std::array::from_fn(|i| {
        let (x, y) = if i < 4 {
            (XS[i], GROUP_Y)
        } else {
            (0., PEER_Y)
        };
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let py = ((1. - y) * 0.5 * SIZE[1] as f32) as usize;
        let idx = py * SIZE[0] as usize + px;
        assert!(im.depth()[idx] < 1.);
        im.pixels()[idx]
    })
}
fn views(m: &Imported) -> [Handle<Material>; 5] {
    assert_eq!(m.nodes.len(), 6);
    let parent = m.nodes[0].unwrap();
    let peer = m.nodes[1].unwrap();
    assert!(m.stage.node_bindings(parent).is_empty());
    let children = m.stage.scene.node(parent).unwrap().children();
    assert_eq!(children.len(), 4);
    let child_handles: [Handle<Material>; 4] = std::array::from_fn(|i| {
        let n = children[i];
        assert_eq!(Some(n), m.nodes[i + 2]);
        let world = m
            .stage
            .scene
            .world_matrix(n)
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap();
        assert_eq!(world, Vec3::new(XS[i], GROUP_Y, 0.));
        let b = m.stage.node_bindings(n);
        assert_eq!(b.len(), 1);
        let same_mesh = m.stage.node_bindings(peer)[0].mesh;
        assert_eq!(
            b[0].mesh, same_mesh,
            "all expanded instances and ordinary peer share the mesh"
        );
        b[0].material
    });
    assert_eq!(m.stage.meshes.len(), 1);
    let peer = m.stage.node_bindings(peer)[0].material;
    [
        child_handles[0],
        child_handles[1],
        child_handles[2],
        child_handles[3],
        peer,
    ]
}
fn materials(m: &Imported) -> [[f32; 4]; 5] {
    let h = views(m);
    let mats = h.map(|h| m.stage.materials.get(h).unwrap());
    for mat in &mats {
        assert!(mat.is_unlit());
        assert_eq!(mat.alpha_cutoff, Some(0.5));
        assert_eq!(mat.base_color[3], BASE[3]);
        let map = mat.texture.as_ref().unwrap();
        assert_eq!(map.rgba(), PIXEL);
        assert_eq!(map.filter(), TextureFilter::Nearest);
        assert!(Arc::ptr_eq(map, mats[4].texture.as_ref().unwrap()));
    }
    assert_eq!(m.stage.textures.len(), 1);
    mats.map(|mat| mat.base_color)
}
fn assert_analytic(w: &[[u8; 4]; 5]) {
    assert!(w[0][0] > 200 && w[0][1] == 0 && w[0][2] == 0);
    assert!(w[1][1] > 150 && w[1][0] == 0 && w[1][2] == 0);
    assert_eq!(w[0], w[2]);
    assert_eq!(w[3], w[4]);
    assert!(w[3][0] > 200 && w[3][1] > 150 && w[3][2] > 150);
    assert!(w.iter().all(|x| x[3] == 255));
}

#[test]
fn r48_instance_color_prior_transforms_default_and_independent_oracle() {
    let m = import(Kind::None, 0, 4).unwrap();
    assert!(m.warnings.is_empty());
    assert_eq!(materials(&m), [BASE; 5]);
    let actual = render(&m.stage);
    let white = render(&reference(false));
    let wanted = render(&reference(true));
    assert_eq!(diff(&actual, &white), 0);
    assert!(diff(&white, &wanted) > 500);
    assert_analytic(&centers(&wanted));
    let f = m
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2., false)
        .unwrap();
    for i in 0..4 {
        let ray = Ray::new(Vec3::new(XS[i], GROUP_Y, 2.), -Vec3::Z).unwrap();
        let hit = f.pick(ray).unwrap();
        assert_eq!(hit.node, m.nodes[i + 2].unwrap());
        assert!(
            hit.uv
                .into_iter()
                .zip(UV)
                .all(|(a, b)| (a - b).abs() < 1e-6)
        );
    }
    println!(
        "R48_COLOR/positive transforms=4 peer=1 white_equals=true reference_effect={} centers={:?}",
        diff(&white, &wanted),
        centers(&wanted)
    );
}

#[test]
fn r48_instance_color_prior_unknown_and_unsupported_custom_controls() {
    for kind in [Kind::Unknown, Kind::UnsupportedVec4, Kind::OutOfRange] {
        let m = import(kind, 64, 4).unwrap();
        assert_eq!(materials(&m), [BASE; 5]);
        assert!(m.warnings.iter().any(|w| w.contains(WARN)));
        let a = render(&m.stage);
        let b = render(&reference(false));
        assert_eq!(diff(&a, &b), 0);
    }
    assert!(matches!(
        import(Kind::BadCount, 64, 4),
        Err(ImportError::Asset(AssetError::Invalid("instance count")))
    ));
    assert!(matches!(
        import(Kind::None, 0, 3),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    // The public wrapping-only Asset route preserves its old custom-attribute warning.
    let png = tria::render::encode_png(1, 1, &PIXEL).unwrap();
    let bin = geometry(Kind::Color);
    let raw =
        assets::load_gltf_with(
            document(Kind::Color).as_bytes(),
            Limits::default(),
            |uri| match uri {
                "instances.bin" => Some(bin.as_slice()),
                "white.png" => Some(png.as_slice()),
                _ => None,
            },
        )
        .unwrap();
    assert!(raw.warnings.iter().any(|w| w.contains(WARN)));
    let legacy = Imported::from_asset(&raw).unwrap();
    // Wrapping-only assets intentionally lose the explicit nearest filter.
    for handle in views(&legacy) {
        let mat = legacy.stage.materials.get(handle).unwrap();
        assert_eq!(mat.base_color, BASE);
        assert_eq!(
            mat.texture.as_ref().unwrap().filter(),
            TextureFilter::Linear
        );
    }
    assert_eq!(legacy.stage.textures.len(), 1);
    println!(
        "R48_COLOR/positive unsupported=3 count_validation=true texture_budget=true legacy=true"
    );
}

#[test]
fn r48_instance_color_desired_exact_tint_and_shared_material_variants() {
    let m = import(Kind::Color, 4, 4).unwrap();
    let factors = materials(&m);
    let expected = [
        base_color(TINTS[0]),
        base_color(TINTS[1]),
        base_color(TINTS[2]),
        BASE,
        BASE,
    ];
    let handles = views(&m);
    let alias = handles[0] == handles[2]
        && handles[3] == handles[4]
        && handles[0] != handles[1]
        && handles[1] != handles[4]
        && handles[0] != handles[4];
    let actual = render(&m.stage);
    let white = render(&reference(false));
    let wanted = render(&reference(true));
    let old = diff(&actual, &white) == 0;
    let d = diff(&actual, &wanted);
    let effect = diff(&white, &wanted);
    assert!(effect > 500);
    assert_analytic(&centers(&wanted));
    let ignored = m.warnings.iter().any(|w| w.contains(WARN));
    println!(
        "R48_COLOR/tint old_equal={old} desired_diff={d} effect={effect} factors_exact={} variants={} alias={alias} ignored={ignored} geometry={} textures={} actual_centers={:?}",
        factors == expected,
        m.stage.materials.len(),
        m.stage.meshes.len(),
        m.stage.textures.len(),
        centers(&actual)
    );
    assert!(
        factors == expected && d == 0 && !old && alias && m.stage.materials.len() == 3 && !ignored,
        "R48 desired instance RGB tint with independent shared variants"
    );
}

#[test]
fn r48_instance_color_desired_known_color_with_unknown_peer_warning() {
    let m = import(Kind::ColorAndUnknown, 4, 4).unwrap();
    assert!(m.warnings.iter().any(|w| w.contains(WARN)));
    let actual = render(&m.stage);
    let wanted = render(&reference(true));
    let d = diff(&actual, &wanted);
    println!(
        "R48_COLOR/mixed desired_diff={d} variants={} ignored_unknown=true",
        m.stage.materials.len()
    );
    assert_eq!(
        d, 0,
        "R48 desired recognized tint survives unrelated custom attribute"
    );
}

#[test]
fn r48_instance_color_desired_strict_color_sample_budget_and_finite() {
    let at = import(Kind::Color, 4, 4).unwrap();
    assert_eq!(at.stage.meshes.len(), 1);
    let fewer = import(Kind::Color, 3, 4);
    let limited = matches!(
        fewer,
        Err(ImportError::Asset(AssetError::Limit(
            "instance color samples"
        )))
    );
    let invalid = matches!(
        import(Kind::NonFinite, 4, 4),
        Err(ImportError::Asset(AssetError::Invalid(
            "non-finite accessor data"
        )))
    );
    println!("R48_COLOR/budget exact4=true reject3={limited} reject_nonfinite={invalid}");
    assert!(
        limited && invalid,
        "R48 desired decoded instance color samples bounded and finite"
    );
}

#[test]
fn r48_instance_color_desired_flattened_glb_preserves_tinted_render() {
    let m = import(Kind::Color, 4, 4).unwrap();
    let bytes = GlbExport::new(&m.stage).to_bytes().unwrap();
    let raw = assets::load_glb(&bytes).unwrap();
    let factors: Vec<_> = raw.materials.iter().map(|m| m.base_color).collect();
    let red = base_color(TINTS[0]);
    let green = base_color(TINTS[1]);
    let retained = factors.contains(&red) && factors.contains(&green) && factors.contains(&BASE);
    let back = Imported::glb(&bytes).unwrap();
    let actual = render(&back.stage);
    let wanted = render(&reference(true));
    let old = render(&reference(false));
    let rd = diff(&render(&m.stage), &actual);
    let d = diff(&actual, &wanted);
    let old_equal = diff(&actual, &old) == 0;
    println!(
        "R48_COLOR/export retained={retained} materials={} roundtrip_diff={rd} desired_diff={d} old_equal={old_equal}",
        factors.len()
    );
    assert!(
        retained && rd == 0 && d == 0 && !old_equal,
        "R48 desired flattened GLB preserves instance RGB tint"
    );
}
