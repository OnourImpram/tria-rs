//! Independent authored static branch and rendering fixtures.
use std::sync::Arc;
use tria::{
    Imported,
    camera::OrthographicCamera,
    export::{ExportError, GlbExport},
    geometry::{MeshData, MorphTarget, Vertex},
    math::{Quat, Vec3},
    render::{
        AddressMode, CompressedFormat, CompressedMip, Handle, Material, ShadingModel,
        SoftwareFramebuffer, Stage, Texture, TextureFilter,
    },
    scene::{Node, NodeId, Transform},
};
pub(crate) const CAP: usize = 64 * 1024 * 1024;
pub(crate) const RED: [f32; 4] = [1., 0., 0., 1.];
const GREEN: [f32; 4] = [0., 1., 0., 1.];
const BLUE: [f32; 4] = [0., 0., 1., 1.];
const PIXELS: [u8; 16] = [
    255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255,
];
pub(crate) fn vertices(x: f32) -> Vec<Vertex> {
    [
        ([-0.25, -0.25, 0.], [0., 0.]),
        ([0.25, -0.25, 0.], [1., 0.]),
        ([0., 0.25, 0.], [0.5, 1.]),
    ]
    .map(|(p, uv)| Vertex {
        position: Vec3::new(p[0] + x, p[1], p[2]),
        normal: Vec3::Z,
        uv,
    })
    .to_vec()
}
pub(crate) fn triangle() -> MeshData {
    MeshData::from_vertices(vertices(0.), vec![0, 1, 2]).unwrap()
}
pub(crate) fn add(
    s: &mut Stage,
    parent: Option<NodeId>,
    name: &str,
    pos: Vec3,
    scale: Vec3,
    visible: bool,
) -> NodeId {
    let mut n = Node::new(name);
    *n.transform_mut() = Transform::new(pos, Quat::IDENTITY, scale);
    n.set_visible(visible);
    match parent {
        Some(p) => s.scene.add_child(p, n),
        None => s.scene.add_root(n),
    }
    .unwrap()
}
pub(crate) fn simple_color(base_color: [f32; 4]) -> Material {
    Material {
        base_color,
        unlit: true,
        ..Default::default()
    }
}
pub(crate) struct Chart {
    pub(crate) stage: Stage,
    pub(crate) ancestor: NodeId,
    pub(crate) selected: NodeId,
    pub(crate) red_a: NodeId,
    pub(crate) masked: NodeId,
    pub(crate) outside: Option<NodeId>,
    pub(crate) mesh: Handle<MeshData>,
    pub(crate) red: Handle<Material>,
}
pub(crate) fn chart(reference: bool, textured: bool) -> Chart {
    let mut s = Stage::default();
    s.layer_mask = 1;
    let g = s.meshes.insert(triangle());
    let red = s.materials.insert(simple_color(RED));
    let mut green = simple_color(GREEN);
    if textured {
        green.base_color = [1.; 4];
        green.texture = Some(Arc::new(
            Texture::new(2, 2, PIXELS.to_vec())
                .unwrap()
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat)
                .with_filter(TextureFilter::Nearest),
        ));
    }
    let green = s.materials.insert(green);
    let excluded = s
        .meshes
        .insert(MeshData::from_vertices(vertices(7.), vec![0, 1, 2]).unwrap());
    let blue = s.materials.insert(simple_color(BLUE));
    let ancestor = add(
        &mut s,
        None,
        "ancestor",
        Vec3::new(1., 0., 0.),
        Vec3::new(2., 1., 1.),
        true,
    );
    let selected = add(
        &mut s,
        Some(ancestor),
        "selected",
        Vec3::new(-0.5, 0., 0.),
        Vec3::ONE,
        true,
    );
    let red_a = add(
        &mut s,
        Some(selected),
        "red-a",
        Vec3::new(-0.5, -0.5, 0.),
        Vec3::ONE,
        true,
    );
    let red_b = add(
        &mut s,
        Some(selected),
        "red-b",
        Vec3::new(0.5, -0.5, 0.),
        Vec3::ONE,
        true,
    );
    let gr = add(
        &mut s,
        Some(selected),
        "green",
        Vec3::new(0., 0.5, 0.),
        Vec3::ONE,
        true,
    );
    let masked = add(
        &mut s,
        Some(selected),
        "masked",
        Vec3::ZERO,
        Vec3::ONE,
        true,
    );
    s.attach(red_a, g, red).unwrap();
    s.attach(red_b, g, red).unwrap();
    s.attach(gr, g, green).unwrap();
    let outside = if reference {
        None
    } else {
        s.attach(ancestor, excluded, blue).unwrap();
        s.attach(masked, excluded, blue).unwrap();
        s.set_node_layer_mask(masked, 2);
        let h = add(
            &mut s,
            Some(selected),
            "hidden",
            Vec3::ZERO,
            Vec3::ONE,
            false,
        );
        let hc = add(&mut s, Some(h), "hidden-child", Vec3::ZERO, Vec3::ONE, true);
        let sib = add(
            &mut s,
            Some(ancestor),
            "sibling",
            Vec3::ZERO,
            Vec3::ONE,
            true,
        );
        let out = add(
            &mut s,
            None,
            "outside",
            Vec3::new(0., -1., 0.),
            Vec3::ONE,
            true,
        );
        for n in [h, hc, sib] {
            s.attach(n, excluded, blue).unwrap();
        }
        s.attach(out, g, red).unwrap();
        Some(out)
    };
    Chart {
        stage: s,
        ancestor,
        selected,
        red_a,
        masked,
        outside,
        mesh: g,
        red,
    }
}
pub(crate) fn whole(s: &Stage) -> Vec<u8> {
    GlbExport::new(s).to_bytes().unwrap()
}
pub(crate) fn legacy(s: &Stage, n: NodeId) -> Vec<u8> {
    GlbExport::visible_branch(s, n).unwrap()
}
pub(crate) fn wire(tag: &str, field: &str, bytes: &[u8]) {
    use std::fmt::Write as _;
    let mut h = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut h, "{b:02x}").unwrap();
    }
    println!("R99_BRANCH_BYTES {tag} {field} {h}");
}
fn frame(s: &Stage) -> SoftwareFramebuffer {
    let c = OrthographicCamera::new(
        Vec3::new(0., 0., 8.),
        Vec3::ZERO,
        Vec3::Y,
        -2.,
        2.,
        -1.5,
        1.5,
        0.25,
        32.,
    )
    .unwrap();
    let mut f = s
        .extract_with_camera(
            c.view_matrix().unwrap(),
            c.projection_matrix().unwrap(),
            c.eye(),
            true,
        )
        .unwrap();
    f.clear = [0., 0., 0., 1.];
    let mut out = SoftwareFramebuffer::new(64, 48).unwrap();
    out.render(&f).unwrap();
    out
}
pub(crate) fn round_trip(b: &[u8], reference: &Stage, tag: &str) {
    let imported = Imported::glb(b).unwrap();
    let expected = frame(reference);
    assert_eq!(frame(&imported.stage), expected);
    assert!(expected.depth().iter().any(|&d| d < 1.));
    wire(tag, "glb", b);
    wire(tag, "rgba", expected.pixels().as_flattened());
    let depth = expected
        .depth()
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect::<Vec<_>>();
    wire(tag, "depth", &depth);
}
pub(crate) fn snapshot(s: &Stage) -> String {
    let nodes = s.scene.world_nodes().unwrap();
    let rows = nodes
        .iter()
        .map(|w| {
            let n = s.scene.node(w.id).unwrap();
            (
                w,
                n.name(),
                n.transform(),
                n.children(),
                n.is_visible(),
                s.node_bindings(w.id),
                s.node_morph_weights(w.id),
            )
        })
        .collect::<Vec<_>>();
    format!(
        "{:?}|{:?}|{:?}|{:?}|{:?}|{:?}",
        s.scene.revision(),
        s.scene.roots(),
        s.layer_mask,
        [s.meshes.len(), s.materials.len(), s.textures.len()],
        s.lights,
        rows
    )
}
pub(crate) fn plain() -> (Stage, NodeId, Handle<MeshData>, Handle<Material>) {
    let mut s = Stage::default();
    let n = add(&mut s, None, "plain", Vec3::ZERO, Vec3::ONE, true);
    let g = s.meshes.insert(triangle());
    let m = s.materials.insert(simple_color(RED));
    s.attach(n, g, m).unwrap();
    (s, n, g, m)
}
pub(crate) fn deny(e: ExportError, field: &str) {
    match e {
        ExportError::Invalid {
            field: actual,
            reason,
            ..
        } => {
            assert_eq!(actual, field);
            assert!(!reason.is_empty());
        }
        ExportError::CompressedTexture(name) if field == "compressed" => assert!(!name.is_empty()),
        _ => panic!("expected typed {field} denial, got {e:?}"),
    }
}
pub(crate) const BAD: [(&str, &str); 16] = [
    ("points", "topology"),
    ("lines", "topology"),
    ("toon", "shading model"),
    ("skin-index", "skin"),
    ("joints", "skin"),
    ("weights", "skin"),
    ("both", "skin"),
    ("morph", "morph targets"),
    ("node-weights", "morph weights"),
    ("compressed-base", "compressed"),
    ("compressed-normal", "compressed"),
    ("compressed-mr", "compressed"),
    ("compressed-ao", "compressed"),
    ("compressed-emissive", "compressed"),
    ("stale-geometry", "bindings"),
    ("stale-material", "bindings"),
];
pub(crate) fn unsupported(s: &mut Stage, n: NodeId, which: &str) {
    let mut mesh = triangle();
    let mut material = simple_color(RED);
    let mut skin = None;
    match which {
        "points" => mesh = MeshData::from_points(vertices(0.), vec![0]).unwrap(),
        "lines" => mesh = MeshData::from_lines(vertices(0.), vec![0, 1]).unwrap(),
        "toon" => material.shading_model = ShadingModel::Toon { steps: 2 },
        "skin-index" => skin = Some(8),
        "joints" => mesh.set_joints(Some(vec![[0; 4]; 3])).unwrap(),
        "weights" => mesh.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap(),
        "both" => {
            mesh.set_joints(Some(vec![[0; 4]; 3])).unwrap();
            mesh.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
        }
        "morph" => mesh
            .set_morph_targets(vec![MorphTarget {
                name: Some("zero".to_owned()),
                position_deltas: vec![[0.; 3]; 3],
                ..Default::default()
            }])
            .unwrap(),
        "node-weights" => s.set_node_morph_weights(n, vec![0.]),
        "stale-geometry" | "stale-material" => {}
        key => {
            let t = Arc::new(
                Texture::from_compressed(
                    4,
                    4,
                    CompressedFormat::Bc7RgbaUnormSrgb,
                    vec![CompressedMip {
                        width: 4,
                        height: 4,
                        data: vec![0; 16],
                    }],
                )
                .unwrap(),
            );
            match key {
                "compressed-base" => material.texture = Some(t),
                "compressed-normal" => material.normal_texture = Some(t),
                "compressed-mr" => material.metallic_roughness_texture = Some(t),
                "compressed-ao" => material.occlusion_texture = Some(t),
                "compressed-emissive" => material.emissive_texture = Some(t),
                _ => panic!("unknown denial {key}"),
            }
        }
    }
    let g = s.meshes.insert(mesh);
    let m = s.materials.insert(material);
    s.attach_skinned(n, g, m, skin).unwrap();
    if which == "stale-geometry" {
        assert!(s.meshes.remove(g).is_some());
    }
    if which == "stale-material" {
        assert!(s.materials.remove(m).is_some());
    }
}
pub(crate) fn empty_mesh() -> MeshData {
    MeshData::from_vertices(Vec::new(), Vec::new()).unwrap()
}
pub(crate) fn count_mesh(v: usize, i: usize) -> MeshData {
    MeshData::from_vertices(
        vertices(0.).into_iter().cycle().take(v).collect(),
        [0, 1, 2].into_iter().cycle().take(i).collect(),
    )
    .unwrap()
}
pub(crate) fn marker(tag: &str, b: &[u8]) {
    let h = b.iter().fold(0xcbf2_9ce4_8422_2325_u64, |h, x| {
        (h ^ u64::from(*x)).wrapping_mul(0x100_0000_01b3)
    });
    println!("R99_BRANCH_CAP {tag} {} {h:016x}", b.len());
}
