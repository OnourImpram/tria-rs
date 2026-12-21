//! Exercise the entire static asset path with the original mechanical globe.
use tria_assets::load_glb;
use tria_math::Vec3;

const GALLERY: &[u8] = include_bytes!("../fixtures/gallery.glb");

#[test]
fn textured_orrery_instantiates_twice_without_duplicating_mesh_resources() {
    let asset = load_glb(GALLERY).unwrap();
    let first = asset.instantiate().unwrap();
    let second = asset.instantiate().unwrap();
    assert_eq!(first.bindings.len(), 9);
    assert_eq!(first.bindings.len(), second.bindings.len());
    assert_ne!(first.bindings[0].0, second.bindings[0].0);
    assert_eq!(asset.materials.len(), 7);
    assert!(asset.warnings.is_empty());
    let &(node, mesh_index) = first
        .bindings
        .iter()
        .find(|&&(n, _)| first.scene.node(n).unwrap().name() == "Atlas")
        .unwrap();
    let world = first.scene.world_matrix(node).unwrap();
    assert!((world.transform_point(Vec3::ZERO).unwrap() - Vec3::Y * 2.45).length() < 0.00001);
    let globe = &asset.meshes[mesh_index].primitives[0];
    let material = &asset.materials[globe.material.unwrap()];
    let image = asset
        .decode_texture(material.base_color_texture.unwrap())
        .unwrap();
    assert_eq!((image.width, image.height), (512, 256));
    assert_eq!(image.pixels.len(), 512 * 256 * 4);
    assert!(image.pixels.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    assert!(globe.mesh.triangle_count() > 4_000);
    for triangle in globe.mesh.indices().as_chunks::<3>().0 {
        let vertices = globe.mesh.vertices();
        let [a, b, c] = [0, 1, 2].map(|i| vertices[triangle[i] as usize].position);
        assert!((b - a).cross(c - a).dot(a) > 0.0);
    }
}

#[test]
fn animated_ribbon_morphs_then_skins_at_known_times() {
    use tria_animation::Playback;
    let asset = load_glb(include_bytes!("../fixtures/ribbon.glb")).unwrap();
    let mut instance = asset.instantiate().unwrap();
    let node = instance.nodes[1].unwrap();
    let source = &asset.meshes[0].primitives[0];
    let skin = asset.skins[0].bind_nodes(&instance.nodes).unwrap();
    let animation = &asset.animations[0];
    let clip = animation.clip_for_nodes(&instance.nodes).unwrap().unwrap();
    for t in [0.0, 0.5, 1.0] {
        clip.apply(&mut instance.scene, t, Playback::Once).unwrap();
        let weights = animation.weights(1, t).unwrap().unwrap();
        assert_eq!(weights, vec![t]);
        let morphed = source.morphed(&weights).unwrap();
        let mesh = skin
            .deform(
                &instance.scene,
                node,
                &morphed,
                source.influences.as_ref().unwrap(),
            )
            .unwrap();
        assert_eq!(mesh.vertices()[0].position, Vec3::new(-1., -0.5, 0.));
        assert_eq!(mesh.vertices()[4].position, Vec3::new(0., 0.5 + 0.5 * t, t));
        assert_eq!(mesh.vertices()[5].position, Vec3::new(1., 0.5 + t, 0.));
    }
    assert_eq!(source.mesh.vertices()[4].position, Vec3::new(0., 0.5, 0.));
    assert!(animation.weights(1, f32::NAN).is_err());
    assert!(source.morphed(&[f32::INFINITY]).is_err());
    assert!(source.morphed(&[]).is_err());
}
