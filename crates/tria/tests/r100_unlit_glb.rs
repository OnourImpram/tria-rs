//! Writer-only regression: native public GLB without the optional importer.
//! These probes also compile with assets and perform an actual round-trip there.
use std::sync::Arc;
use tria::{
    export::{ExportError, GlbExport},
    geometry::{MeshData, Topology, Vertex},
    math::{Mat4, Vec3},
    render::{
        Handle, LineStyle, Material, PointStyle, ShadingModel, SizeUnit, SoftwareFramebuffer,
        Stage, Texture, TextureFilter, TextureTransform, ToneMapMode,
    },
    scene::{Node, NodeId},
};
const CAP: usize = 64 * 1024 * 1024;
const UNLIT: &str = "KHR_materials_unlit";
const EXTENSIONS: [&str; 7] = [
    "KHR_materials_emissive_strength",
    "KHR_materials_clearcoat",
    "KHR_materials_sheen",
    "KHR_materials_iridescence",
    "KHR_materials_specular",
    "KHR_materials_anisotropy",
    "KHR_materials_ior",
];

fn mesh(topology: Topology) -> MeshData {
    let vertices = [
        ([-0.7, -0.7, 0.25], [0., 0.]),
        ([0.7, -0.7, 0.25], [1., 0.]),
        ([0., 0.7, 0.25], [0.5, 1.]),
        ([-0.75, 0., 0.25], [0., 0.5]),
        ([0.75, 0., 0.25], [1., 0.5]),
        ([0., 0., 0.25], [0.5, 0.5]),
    ]
    .map(|(p, uv)| Vertex {
        position: Vec3::new(p[0], p[1], p[2]),
        normal: Vec3::Z,
        uv,
    });
    match topology {
        Topology::TriangleList => MeshData::from_vertices(vertices[..3].to_vec(), vec![0, 1, 2]),
        Topology::LineList => MeshData::from_lines(vertices[3..5].to_vec(), vec![0, 1]),
        Topology::PointList => MeshData::from_points(vertices[5..].to_vec(), vec![0]),
    }
    .unwrap()
}

fn layered() -> Material {
    Material {
        base_color: [0.125, 0.25, 0.5, 1.],
        emissive: [0.25, 0., 0.],
        emissive_strength: 2.,
        clearcoat: 0.5,
        clearcoat_roughness: 0.25,
        sheen_color: [0.25, 0.5, 0.75],
        sheen_roughness: 0.5,
        iridescence: 0.5,
        iridescence_ior: 1.4,
        iridescence_thickness: 300.,
        ior: 1.75,
        specular: 0.5,
        specular_color: [0.5, 0.75, 1.],
        anisotropy: 0.5,
        anisotropy_rotation: 0.25,
        double_sided: true,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    }
}

fn add(
    stage: &mut Stage,
    parent: Option<NodeId>,
    name: &str,
    position: Vec3,
    g: Handle<MeshData>,
    m: Handle<Material>,
) -> NodeId {
    let mut node = Node::new(name);
    node.transform_mut().set_translation(position);
    let id = match parent {
        Some(p) => stage.scene.add_child(p, node),
        None => stage.scene.add_root(node),
    }
    .unwrap();
    stage.attach(id, g, m).unwrap();
    id
}

// The whole writer includes authored lights; branch exports intentionally omit them.
// Test only the material contract in an identical light-free scene.
fn light_free_stage() -> Stage {
    let mut stage = Stage::default();
    stage.lights.sun = None;
    stage
}

fn whole(stage: &Stage) -> Result<Vec<u8>, ExportError> {
    GlbExport::new(stage).to_bytes()
}

fn branch(stage: &Stage, id: NodeId) -> Result<Vec<u8>, ExportError> {
    GlbExport::visible_static_branch_bounded(stage, id, CAP)
}

fn json(bytes: &[u8]) -> &str {
    assert_eq!(&bytes[..4], b"glTF");
    assert_eq!(u32::from_le_bytes(bytes[4..8].try_into().unwrap()), 2);
    assert_eq!(
        u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize,
        bytes.len()
    );
    assert_eq!(&bytes[16..20], b"JSON");
    let n = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    assert_eq!(&bytes[24 + n..28 + n], b"BIN\0");
    assert_eq!(
        u32::from_le_bytes(bytes[20 + n..24 + n].try_into().unwrap()) as usize,
        bytes.len() - 28 - n
    );
    std::str::from_utf8(&bytes[20..20 + n]).unwrap()
}

fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.01, 0.02, 0.03, 1.];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(65, 65).unwrap();
    fb.render_with_workers(&f, 1).unwrap();
    fb
}

fn deny(result: Result<Vec<u8>, ExportError>, name: &str, field: &str) {
    match result {
        Err(ExportError::Invalid {
            node,
            field: actual,
            reason,
        }) => {
            assert_eq!(node, name);
            assert_eq!(actual, field);
            assert!(!reason.is_empty());
        }
        other => panic!("expected typed {name}:{field} failure, got {other:?}"),
    }
}

#[test]
fn effective_unlit_does_not_emit_incompatible_dormant_extensions() {
    for style in [ShadingModel::Physical, ShadingModel::Unlit] {
        let mut s = light_free_stage();
        let g = s.meshes.insert(mesh(Topology::TriangleList));
        let mut authored = layered();
        authored.shading_model = style;
        authored.unlit = style == ShadingModel::Physical;
        let m = s.materials.insert(authored);
        let id = add(&mut s, None, "unlit", Vec3::ZERO, g, m);
        let before = s.materials.get(m).unwrap().clone();
        let pixels = render(&s);
        let b = whole(&s).unwrap();
        assert_eq!(branch(&s, id).unwrap(), b);
        assert_eq!(GlbExport::visible_branch(&s, id).unwrap(), b);
        assert!(Arc::ptr_eq(&before, s.materials.get(m).unwrap()));
        assert_eq!(render(&s), pixels);
        assert!(pixels.depth().iter().any(|&d| d < 1.));
        let j = json(&b);
        assert_eq!(j.matches(UNLIT).count(), 2, "once used, once on material");
        println!(
            "R100_UNLIT_NATIVE {style:?} old_material_extensions={:?}",
            EXTENSIONS.map(|ext| j.matches(ext).count())
        );
        assert!(EXTENSIONS.iter().all(|ext| !j.contains(ext)), "{j}");
        assert!(j.contains(r#""baseColorFactor":[0.125, 0.25, 0.5, 1.0]"#));
        assert!(j.contains(r#""doubleSided":true"#));
        #[cfg(feature = "assets")]
        {
            let roundtrip = tria::Imported::glb(&b).unwrap();
            assert!(roundtrip.warnings.is_empty());
            assert_eq!(render(&roundtrip.stage), pixels);
        }
    }
}

#[test]
fn physical_extensions_and_dormant_neutral_unlit_are_healthy_controls() {
    let mut s = light_free_stage();
    let g = s.meshes.insert(mesh(Topology::TriangleList));
    let m = s.materials.insert(layered());
    let id = add(&mut s, None, "physical", Vec3::ZERO, g, m);
    let b = whole(&s).unwrap();
    assert_eq!(b, branch(&s, id).unwrap());
    let j = json(&b);
    assert!(!j.contains(UNLIT));
    for ext in EXTENSIONS {
        assert_eq!(j.matches(ext).count(), 2, "{ext}");
    }
    let mut neutral = layered();
    neutral.unlit = true;
    neutral.emissive_strength = 1.;
    neutral.clearcoat = 0.;
    neutral.sheen_color = [0.; 3];
    neutral.iridescence = 0.;
    neutral.ior = 1.5;
    neutral.specular = 1.;
    neutral.specular_color = [1.; 3];
    neutral.anisotropy = 0.;
    s.materials.replace(m, neutral).unwrap();
    let b = whole(&s).unwrap();
    assert_eq!(b, branch(&s, id).unwrap());
    assert!(json(&b).contains(UNLIT));
    assert!(EXTENSIONS.iter().all(|e| !json(&b).contains(e)));
}

#[test]
fn mixed_textured_mask_blend_preserves_distinct_extension_union_and_pixels() {
    let mut s = light_free_stage();
    let g = s.meshes.insert(mesh(Topology::TriangleList));
    let root = s.scene.add_root(Node::new("root")).unwrap();
    let texture = Arc::new(
        Texture::new(2, 1, vec![255, 80, 40, 255, 40, 180, 255, 0])
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    );
    let uv = TextureTransform {
        offset: [0.25, 0.125],
        scale: [0.5, 0.75],
        rotation: 0.25,
    };
    let shared = Material {
        base_color: [1.; 4],
        texture: Some(texture),
        base_color_uv: uv,
        clearcoat: 0.5,
        ior: 1.75,
        double_sided: true,
        ..Default::default()
    };
    let unlit = s.materials.insert(Material {
        unlit: true,
        alpha_cutoff: Some(0.5),
        emissive: [0.25, 0., 0.],
        emissive_strength: 2.,
        ..shared.clone()
    });
    let lit = s.materials.insert(Material {
        shading_model: ShadingModel::Physical,
        blend: true,
        ..shared
    });
    let l = add(
        &mut s,
        Some(root),
        "left",
        Vec3::new(-0.35, 0., 0.),
        g,
        unlit,
    );
    let r = add(&mut s, Some(root), "right", Vec3::new(0.35, 0., 0.), g, lit);
    let pixels = render(&s);
    let b = whole(&s).unwrap();
    let left = branch(&s, l).unwrap();
    let right = branch(&s, r).unwrap();
    assert_eq!(b, branch(&s, root).unwrap());
    assert_eq!(render(&s), pixels);
    assert!(json(&left).contains(r#""alphaMode":"MASK","alphaCutoff":0.5"#));
    assert!(json(&right).contains(r#""alphaMode":"BLEND""#));
    assert!(json(&left).contains("KHR_texture_transform"));
    assert!(json(&right).contains("KHR_texture_transform"));
    assert!(json(&left).contains(UNLIT));
    assert!(!json(&right).contains(UNLIT));
    assert!(EXTENSIONS.iter().all(|e| !json(&left).contains(e)));
    for e in ["KHR_materials_clearcoat", "KHR_materials_ior"] {
        assert_eq!(json(&right).matches(e).count(), 2);
        assert_eq!(json(&b).matches(e).count(), 2);
    }
    assert!(!json(&b).contains("KHR_materials_emissive_strength"));
    #[cfg(feature = "assets")]
    {
        let imported = tria::Imported::glb(&b).unwrap();
        assert!(imported.warnings.is_empty());
        assert_eq!(render(&imported.stage), pixels);
    }
    let mut simple = s.materials.get(unlit).unwrap().as_ref().clone();
    simple.emissive_strength = 1.;
    simple.ior = 1.5;
    simple.clearcoat = 0.;
    s.materials.replace(unlit, simple).unwrap();
    assert_eq!(whole(&s).unwrap(), b);
    assert_eq!(branch(&s, r).unwrap(), right);
    assert_eq!(render(&s), pixels);
}

#[test]
fn active_unlit_optical_transmission_is_typed_and_filtered_by_export_scope() {
    for alpha_cutoff in [None, Some(0.5)] {
        let mut s = light_free_stage();
        s.layer_mask = 1;
        let g = s.meshes.insert(mesh(Topology::TriangleList));
        let root = s.scene.add_root(Node::new("root")).unwrap();
        let good = s.materials.insert(Material {
            unlit: true,
            ..Default::default()
        });
        let bad = s.materials.insert(Material {
            unlit: true,
            transmission: 0.75,
            alpha_cutoff,
            ..Default::default()
        });
        let a = add(
            &mut s,
            Some(root),
            "good",
            Vec3::new(-0.35, 0., 0.),
            g,
            good,
        );
        let b = add(
            &mut s,
            Some(root),
            "optical",
            Vec3::new(0.35, 0., 0.),
            g,
            bad,
        );
        let before = s.materials.get(bad).unwrap().clone();
        let pixels = render(&s);
        let safe = branch(&s, a).unwrap();
        deny(whole(&s), "optical", "transmission");
        deny(branch(&s, root), "optical", "transmission");
        deny(branch(&s, b), "optical", "transmission");
        deny(
            GlbExport::visible_branch(&s, root),
            "optical",
            "transmission",
        );
        assert!(Arc::ptr_eq(&before, s.materials.get(bad).unwrap()));
        assert_eq!(render(&s), pixels);
        s.scene.node_mut(b).unwrap().set_visible(false);
        assert_eq!(branch(&s, a).unwrap(), safe);
        assert!(whole(&s).is_ok() && branch(&s, root).is_ok());
        s.scene.node_mut(b).unwrap().set_visible(true);
        s.set_node_layer_mask(b, 2);
        assert_eq!(branch(&s, a).unwrap(), safe);
        assert!(whole(&s).is_ok() && branch(&s, root).is_ok());
        s.set_node_layer_mask(b, 1);
        deny(whole(&s), "optical", "transmission");
        assert_eq!(render(&s), pixels);
    }
}

#[test]
fn flat_emissive_strength_is_visibly_active_and_cannot_be_silently_dropped() {
    for topology in [Topology::LineList, Topology::PointList] {
        for styled in [false, true] {
            let mut s = light_free_stage();
            s.layer_mask = 1;
            let g = s.meshes.insert(mesh(topology));
            let tri = s.meshes.insert(mesh(Topology::TriangleList));
            let mut authored = Material {
                unlit: true,
                base_color: [0.125, 0.25, 0.5, 1.],
                emissive: [0.25, 0., 0.],
                emissive_strength: 2.,
                ..Default::default()
            };
            if styled && topology == Topology::LineList {
                authored.line = Some(LineStyle {
                    width: 6.,
                    units: SizeUnit::Pixels,
                    ..Default::default()
                });
            }
            if styled && topology == Topology::PointList {
                authored.point = Some(PointStyle {
                    size: [8.; 2],
                    units: SizeUnit::Pixels,
                    ..Default::default()
                });
            }
            let m = s.materials.insert(authored.clone());
            let a = add(&mut s, None, "triangle", Vec3::new(0., 0.5, 0.), tri, m);
            let b = add(&mut s, None, "flat", Vec3::ZERO, g, m);
            let safe = branch(&s, a).unwrap();
            s.scene.node_mut(a).unwrap().set_visible(false);
            let active = render(&s);
            let mut plain = authored.clone();
            plain.emissive_strength = 1.;
            s.materials.replace(m, plain).unwrap();
            assert_ne!(render(&s), active);
            assert!(whole(&s).is_ok());
            s.materials.replace(m, authored).unwrap();
            s.scene.node_mut(a).unwrap().set_visible(true);
            let before = s.materials.get(m).unwrap().clone();
            let pixels = render(&s);
            // The same material already belongs to an admitted triangle.
            // A material cache must not allow the active flat contribution.
            deny(whole(&s), "flat", "emissive_strength");
            deny(
                GlbExport::visible_branch(&s, b),
                "flat",
                "emissive_strength",
            );
            deny(branch(&s, b), "flat", "topology");
            assert!(Arc::ptr_eq(&before, s.materials.get(m).unwrap()));
            assert_eq!(render(&s), pixels);
            assert_eq!(branch(&s, a).unwrap(), safe);
            s.set_node_layer_mask(b, 2);
            assert!(whole(&s).is_ok());
            s.set_node_layer_mask(b, 1);
            deny(whole(&s), "flat", "emissive_strength");
            assert_eq!(render(&s), pixels);
        }
    }
}
