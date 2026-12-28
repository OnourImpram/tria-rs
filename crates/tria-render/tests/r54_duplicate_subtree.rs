//! R54: transactionally duplicate unskinned authoring subtrees and retain shared live resources.
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Ray};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, Frame, Material, NodeBinding, NodeShadows, ShadingModel, SkinPalette,
    SoftwareFramebuffer, Stage,
};
use tria_scene::{Node, NodeId};

fn at(s: &mut Stage, parent: Option<NodeId>, name: &str, t: Vec3) -> NodeId {
    let mut n = Node::new(name);
    n.transform_mut().set_translation(t);
    match parent {
        Some(p) => s.scene.add_child(p, n),
        None => s.scene.add_root(n),
    }
    .unwrap()
}
fn extract(s: &Stage) -> Frame {
    s.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap()
}
fn ray(x: f32, y: f32) -> Ray {
    Ray::new(Vec3::new(x, y, 1.), -Vec3::Z).unwrap()
}
fn render(f: &Frame) -> SoftwareFramebuffer {
    let mut r = SoftwareFramebuffer::new(64, 64).unwrap();
    r.render_with_workers(f, 1).unwrap();
    r
}

#[test]
fn copying_renderable_group_preserves_order_independent_pose_and_shared_assets() {
    let mut s = Stage::default();
    s.post_process.outline_width = 0.;
    let source = at(&mut s, None, "prop", Vec3::new(-0.625, 0., 0.25));
    let a = at(&mut s, Some(source), "upper", Vec3::Y * 0.25);
    let b = at(&mut s, Some(source), "lower", -Vec3::Y * 0.25);
    let hidden = at(&mut s, Some(b), "hidden details", Vec3::ZERO);
    s.scene.node_mut(hidden).unwrap().set_visible(false);
    let plane = MeshData::plane(0.25, 0.25).unwrap();
    let count = plane.vertices().len();
    let mesh = s.meshes.insert(
        plane
            .with_skinning(vec![[0; 4]; count], vec![[1., 0., 0., 0.]; count])
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.0625, 0., 0.]; count],
                ..Default::default()
            }])
            .unwrap(),
    );
    let red = s.materials.insert(Material {
        unlit: true,
        base_color: [1., 0., 0., 1.],
        ..Default::default()
    });
    let blue = s.materials.insert(Material {
        unlit: true,
        base_color: [0., 0., 1., 1.],
        ..Default::default()
    });
    let shader = s.register_shader(CustomShaderSource::new(
        "hidden live shared shader",
        "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
    ));
    let custom = s.materials.insert(Material {
        shading_model: ShadingModel::CustomShader(shader),
        ..Default::default()
    });
    s.attach(a, mesh, red).unwrap();
    s.attach(b, mesh, blue).unwrap();
    s.restore_node_bindings(
        hidden,
        vec![
            NodeBinding {
                mesh,
                material: custom,
                skin_index: None,
                layer_mask: 0b1010,
            },
            NodeBinding {
                mesh,
                material: red,
                skin_index: None,
                layer_mask: 0b0101,
            },
        ],
    )
    .unwrap();
    s.set_node_layer_mask(a, 0b10);
    s.set_node_layer_mask(b, 0b01);
    s.set_node_morph_weights(a, vec![0.5]);
    s.set_node_shadows(
        a,
        NodeShadows {
            cast: false,
            receive: true,
        },
    )
    .unwrap();
    s.set_node_shadows(
        hidden,
        NodeShadows {
            cast: true,
            receive: false,
        },
    )
    .unwrap();
    s.set_node_selected(source, true).unwrap();
    let old = extract(&s);
    let old_image = render(&old);
    let old_hit = old.pick(ray(-0.60, 0.25)).unwrap();
    assert_eq!(old_hit.node, a);
    s.record_temporal_history(Mat4::IDENTITY).unwrap();
    s.scene
        .node_mut(source)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(-0.5, 0., 0.25));
    let old_a = s.node_bindings(a).to_vec();
    let old_b = s.node_bindings(b).to_vec();
    let old_hidden = s.node_bindings(hidden).to_vec();
    let map = s.duplicate_unskinned_subtree(source, None).unwrap();
    assert_eq!(
        map.iter().map(|e| e.0).collect::<Vec<_>>(),
        [source, a, b, hidden]
    );
    let [copy, ca, cb, ch]: [NodeId; 4] = map
        .iter()
        .map(|e| e.1)
        .collect::<Vec<_>>()
        .try_into()
        .unwrap();
    assert!(map.iter().all(|(x, y)| x != y));
    assert_eq!(s.scene.roots(), &[source, copy]);
    assert_eq!(s.node_bindings(ca), old_a);
    assert_eq!(s.node_bindings(cb), old_b);
    assert_eq!(s.node_bindings(ch), old_hidden);
    assert_eq!(s.node_morph_weights(ca), Some(&[0.5][..]));
    assert_eq!(s.node_shadows(ca), s.node_shadows(a));
    assert_eq!(s.node_shadows(ch), s.node_shadows(hidden));
    assert!(!s.scene.node(ch).unwrap().is_visible());
    assert!(s.is_node_selected(source));
    assert!(!s.is_node_selected(copy));
    assert_eq!(
        (s.meshes.len(), s.materials.len(), s.custom_shaders.len()),
        (1, 3, 1)
    );
    s.scene
        .node_mut(copy)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::new(0.5, 0., 0.25));
    s.set_node_morph_weights(ca, vec![1.5]);
    assert_eq!(s.node_morph_weights(a), Some(&[0.5][..]));
    assert_eq!(
        s.scene.node(source).unwrap().transform().translation(),
        Vec3::new(-0.5, 0., 0.25)
    );
    let frame = extract(&s);
    assert_eq!(frame.draws.len(), 4);
    let find = |id| frame.draws.iter().find(|d| d.node == id).unwrap();
    for (original, new) in [(a, ca), (b, cb)] {
        let x = find(original);
        let y = find(new);
        assert!(Arc::ptr_eq(&x.mesh, &y.mesh));
        assert!(Arc::ptr_eq(&x.material, &y.material));
        assert!(x.selected);
        assert!(!y.selected);
        assert_eq!(x.layer_mask, y.layer_mask);
        assert_eq!(x.shadows, y.shadows);
        assert_eq!(y.prev_model, y.model);
    }
    assert_eq!(
        find(a).prev_model,
        old.draws.iter().find(|d| d.node == a).unwrap().model
    );
    assert_ne!(find(a).prev_model, find(a).model);
    let image = render(&frame);
    let prepared = frame.picker().unwrap();
    let pixel_picker = frame.pixel_picker([64, 64]).unwrap();
    for (id, pix, color) in [
        (a, [17u32, 24u32], [255, 0, 0, 255]),
        (ca, [50, 24], [255, 0, 0, 255]),
        (b, [16, 40], [0, 0, 255, 255]),
        (cb, [48, 40], [0, 0, 255, 255]),
    ] {
        let [x, y] = pix;
        let hit_ray = ray((x as f32 + 0.5) / 32. - 1., 1. - (y as f32 + 0.5) / 32.);
        let one = frame.pick(hit_ray).unwrap();
        assert_eq!(one.node, id);
        assert_eq!(prepared.pick(hit_ray), Some(one));
        assert!((one.position.z - 0.25).abs() < 1e-6);
        let p = frame.pick_pixel(pix, [64, 64]).unwrap().unwrap();
        assert_eq!(p.node, id);
        assert_eq!(pixel_picker.pick_pixel(pix).unwrap(), Some(p));
        let index = (y * 64 + x) as usize;
        assert_eq!(image.pixels()[index], color);
        assert_eq!(image.depth()[index], 0.25);
    }
    // Original snapshot and future material sharing are separate contracts.
    s.materials
        .replace(
            red,
            Material {
                unlit: true,
                base_color: [0., 1., 0., 1.],
                ..Default::default()
            },
        )
        .unwrap();
    let hot = extract(&s);
    let hot_image = render(&hot);
    for pix in [[17, 24], [50, 24]] {
        let idx = pix[1] * 64 + pix[0];
        assert_eq!(hot_image.pixels()[idx], [0, 255, 0, 255]);
        assert_eq!(image.pixels()[idx], [255, 0, 0, 255]);
    }
    let again = render(&old);
    assert_eq!(again.pixels(), old_image.pixels());
    assert_eq!(again.depth(), old_image.depth());
    assert_eq!(old.pick(ray(-0.60, 0.25)), Some(old_hit));
    // A renderer still sees the live custom shader handle when hidden authoring data is later made visible.
    s.scene.node_mut(ch).unwrap().set_visible(true);
    let exposed = extract(&s);
    assert!(exposed.custom_shaders.contains_key(&shader));
    assert_eq!(s.node_bindings(ch), old_hidden);
    // Removing just the copy and pruning its state never disposes shared resources.
    assert_eq!(s.scene.remove_subtree(copy).unwrap(), [copy, ca, cb, ch]);
    s.prune();
    assert_eq!(s.node_bindings(a), old_a);
    assert_eq!(s.meshes.len(), 1);
    assert_eq!(s.materials.len(), 3);
    assert_eq!(s.custom_shaders.len(), 1);
    let dest = at(&mut s, None, "selected destination", Vec3::ZERO);
    s.set_node_selected(dest, true).unwrap();
    let inherited = s.duplicate_unskinned_subtree(source, Some(dest)).unwrap();
    assert!(!s.is_node_selected(inherited[0].1));
    assert!(
        extract(&s)
            .draws
            .iter()
            .any(|d| d.node == inherited[1].1 && d.selected)
    );
    println!(
        "R54_STAGE_COPY nodes=4 bindings=4 visible_draws=4 picks=4 shared=true history=true independent_morph=true old_frame_exact=true prune=true"
    );
}

#[test]
fn unsupported_or_stale_subtree_state_is_rejected_before_any_visible_or_hidden_copy() {
    for mode in 0..10 {
        let mut s = Stage::default();
        let root = at(&mut s, None, "root", Vec3::X * 2.);
        let good = at(&mut s, Some(root), "first live", Vec3::ZERO);
        let bad = at(&mut s, Some(root), "hidden", Vec3::ZERO);
        s.scene.node_mut(bad).unwrap().set_visible(false);
        let dest = at(&mut s, None, "destination", Vec3::ZERO);
        let mesh = s.meshes.insert(MeshData::plane(1., 1.).unwrap());
        let stale_mesh = s.meshes.insert(MeshData::plane(1., 1.).unwrap());
        let mat = s.materials.insert(Material::default());
        let stale_mat = s.materials.insert(Material::default());
        s.attach(good, mesh, mat).unwrap();
        s.set_node_morph_weights(good, vec![0.5]);
        s.set_node_shadows(
            good,
            NodeShadows {
                cast: false,
                receive: false,
            },
        )
        .unwrap();
        s.set_node_selected(good, true).unwrap();
        s.record_temporal_history(Mat4::IDENTITY).unwrap();
        let expected = match mode {
            0 => {
                s.attach(bad, stale_mesh, mat).unwrap();
                s.meshes.remove(stale_mesh).unwrap();
                s.meshes.insert(MeshData::plane(1., 1.).unwrap());
                "stale_resource"
            }
            1 => {
                s.attach(bad, mesh, stale_mat).unwrap();
                s.materials.remove(stale_mat).unwrap();
                s.materials.insert(Material::default());
                "stale_resource"
            }
            2 => {
                s.skin_palettes.push(SkinPalette::new(vec![Mat4::IDENTITY]));
                s.attach_skinned(bad, mesh, mat, Some(0)).unwrap();
                "skinned_binding"
            }
            3 => {
                s.attach_skinned(bad, mesh, mat, Some(100)).unwrap();
                "skinned_binding"
            }
            4 => {
                let h = s.register_shader(CustomShaderSource::new("retired shader", "nonempty"));
                let m = s.materials.insert(Material {
                    shading_model: ShadingModel::CustomShader(h),
                    ..Default::default()
                });
                s.attach(bad, mesh, m).unwrap();
                s.custom_shaders.remove(h).unwrap();
                s.register_shader(CustomShaderSource::new("replacement", "nonempty"));
                "stale_resource"
            }
            5 => {
                s.set_node_morph_weights(bad, vec![f32::NAN]);
                "invalid_morph_weights"
            }
            6 => {
                s.scene
                    .node_mut(bad)
                    .unwrap()
                    .transform_mut()
                    .set_translation(Vec3::new(f32::NAN, 0., 0.));
                "invalid_scene"
            }
            7 => {
                s.scene
                    .node_mut(dest)
                    .unwrap()
                    .transform_mut()
                    .set_scale(Vec3::ONE * f32::MAX);
                "invalid_scene"
            }
            8 | 9 => "invalid_scene",
            _ => unreachable!(),
        };
        let foreign = Stage::default()
            .scene
            .add_root(Node::new("foreign"))
            .unwrap();
        let nodes = [root, good, bad, dest];
        let bindings = nodes.map(|id| s.node_bindings(id).to_vec());
        let weights = nodes.map(|id| {
            s.node_morph_weights(id)
                .map(|w| w.iter().map(|v| v.to_bits()).collect::<Vec<_>>())
        });
        let shadows = nodes.map(|id| s.node_shadows(id));
        let len = s.scene.len();
        let rev = s.scene.revision();
        let counts = (
            s.meshes.len(),
            s.materials.len(),
            s.custom_shaders.len(),
            s.skin_palettes.len(),
        );
        let parents = nodes.map(|id| s.scene.node(id).unwrap().parent());
        let err = s
            .duplicate_unskinned_subtree(
                if mode == 9 { foreign } else { root },
                Some(if mode == 8 { foreign } else { dest }),
            )
            .unwrap_err();
        assert_eq!(err.code(), expected, "mode {mode}: {err:?}");
        if mode <= 5 {
            assert_eq!(err.node(), Some(bad));
        }
        assert_eq!(s.scene.len(), len);
        assert_eq!(s.scene.revision(), rev);
        assert_eq!(s.scene.roots(), &[root, dest]);
        assert_eq!(s.scene.node(root).unwrap().children(), &[good, bad]);
        assert!(s.scene.node(dest).unwrap().children().is_empty());
        assert_eq!(nodes.map(|id| s.node_bindings(id).to_vec()), bindings);
        assert_eq!(
            nodes.map(|id| s
                .node_morph_weights(id)
                .map(|w| w.iter().map(|v| v.to_bits()).collect::<Vec<_>>())),
            weights
        );
        assert_eq!(nodes.map(|id| s.node_shadows(id)), shadows);
        assert_eq!(nodes.map(|id| s.scene.node(id).unwrap().parent()), parents);
        assert_eq!(s.selected_nodes().collect::<Vec<_>>(), [good]);
        assert_eq!(
            (
                s.meshes.len(),
                s.materials.len(),
                s.custom_shaders.len(),
                s.skin_palettes.len()
            ),
            counts
        );
    }
    println!(
        "R54_STAGE_REJECT rows=10 atomic=true skin=true stale=true hidden=true no_resource_leak=true"
    );
}

#[test]
fn a_skinned_copy_gets_the_palettes_that_the_caller_names() {
    let mut s = Stage::default();
    let root = at(&mut s, None, "root", Vec3::ZERO);
    let body = at(&mut s, Some(root), "body", Vec3::ZERO);
    let extra = at(&mut s, Some(root), "extra", Vec3::ZERO);
    let mesh = s.meshes.insert(MeshData::plane(1., 1.).unwrap());
    let mat = s.materials.insert(Material::default());
    s.skin_palettes = vec![SkinPalette::new(vec![Mat4::IDENTITY]); 3];
    s.attach(body, mesh, mat).unwrap();
    s.attach_skinned(body, mesh, mat, Some(0)).unwrap();
    s.attach_skinned(extra, mesh, mat, Some(1)).unwrap();
    let own = |id, index| ((id, index) == (body, 0)).then_some(2);
    let (len, revision) = (s.scene.len(), s.scene.revision());
    let error = s.duplicate_subtree_with(root, None, |_| false, own);
    assert_eq!(error.unwrap_err().node(), Some(extra));
    assert_eq!((s.scene.len(), s.scene.revision()), (len, revision));

    let map = s
        .duplicate_subtree_with(root, None, |id| id == extra, own)
        .unwrap();
    assert_eq!(map.iter().map(|x| x.0).collect::<Vec<_>>(), [root, body]);
    let skins = |id| -> Vec<_> { s.node_bindings(id).iter().map(|b| b.skin_index).collect() };
    assert_eq!(skins(map[1].1), [None, Some(2)]);
    assert_eq!(skins(body), [None, Some(0)]);
}
