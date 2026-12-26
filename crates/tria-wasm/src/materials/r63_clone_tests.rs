//! R63 test-first additive material cloning. Existing Store/texture behavior is the oracle.
use super::*;

fn allocation(e: &TriaEngine, id: u32) -> Arc<Material> {
    Arc::clone(
        e.stage
            .materials
            .get(*e.materials.get(id).unwrap())
            .unwrap(),
    )
}

fn counts(e: &TriaEngine) -> (usize, usize, usize, usize) {
    (
        e.materials.len(),
        e.stage.materials.len(),
        e.textures.len(),
        e.shaders.len(),
    )
}

// This deliberately missing raw call must be the one old compile diagnostic.
fn clone_raw(e: &mut TriaEngine, id: u32) -> Result<u32> {
    e.clone_material(id)
}

fn map(e: &mut TriaEngine, space: &str) -> u32 {
    e.create_texture_with_filter(
        2,
        1,
        vec![32, 64, 96, 255, 192, 128, 224, 255],
        space,
        "clamp",
        "clamp",
        "linear",
    )
    .unwrap()
}

fn install_secondary_view(e: &mut TriaEngine, id: u32) {
    let previous = e.textures.get(id).unwrap().as_ref().clone();
    *e.textures.get_mut(id).unwrap() = Arc::new(
        previous
            .with_secondary_uv(true)
            .with_linear_level_zero(true),
    );
}

const FIELDS: &str = "baseColor,metallic,roughness,texture,normalTexture,metallicRoughnessTexture,occlusionTexture,emissiveTexture,matcapTexture,baseColorUv,shadingModel";

#[test]
fn r63_material_clone_distinct_handles_and_independent_values() {
    let mut e = TriaEngine::new(12, 12).unwrap();
    let color = map(&mut e, "srgb");
    let data = map(&mut e, "linear");
    install_secondary_view(&mut e, data);
    let source = e
        .set_material(
            None,
            "baseColor,metallic,roughness,texture,normalTexture,metallicRoughnessTexture,occlusionTexture,emissiveTexture,matcapTexture,baseColorUv",
            &[
                0.75, 0.5, 0.25, 1.0, 0.5, 0.75,
                f64::from(color), f64::from(data), f64::from(data),
                f64::from(data), f64::from(color), f64::from(color),
                0.125, 0.25, 0.5, 0.75, 0.0,
            ],
        )
        .unwrap();
    let original = allocation(&e, source);
    let values = e.material_values(source, FIELDS).unwrap();
    let prior = counts(&e);
    let source_handle = *e.materials.get(source).unwrap();
    let clone = clone_raw(&mut e, source).unwrap();
    assert_eq!(clone, source + 1);
    let clone_handle = *e.materials.get(clone).unwrap();
    assert_ne!(clone_handle, source_handle);
    assert_eq!(counts(&e), (prior.0 + 1, prior.1 + 1, prior.2, prior.3));
    // Distinct handles may reference the same immutable material until a write.
    assert!(Arc::ptr_eq(&original, &allocation(&e, clone)));
    assert_eq!(e.material_values(clone, FIELDS).unwrap(), values);
    let mut cloned = allocation(&e, clone).as_ref().clone();
    for slot in images(&mut cloned).into_iter().flatten() {
        let expected = if slot.color_space() == ColorSpace::Linear {
            data
        } else {
            color
        };
        assert!(Arc::ptr_eq(slot, e.textures.get(expected).unwrap()));
    }
    assert!(cloned.uses_secondary_pbr_uv());
    assert_eq!(e.texture_users(color).unwrap(), 2);
    assert_eq!(e.texture_users(data).unwrap(), 2);
    assert!(e.remove_texture(data).is_err());
    e.set_material(
        Some(clone),
        "baseColor,baseColorUv",
        &[1.0, 0.0, 1.0, 1.0, -0.25, 0.5, 1.0, 1.0, 0.0],
    )
    .unwrap();
    assert_eq!(*e.materials.get(source).unwrap(), source_handle);
    assert_eq!(*e.materials.get(clone).unwrap(), clone_handle);
    assert!(Arc::ptr_eq(&original, &allocation(&e, source)));
    assert!(!Arc::ptr_eq(&original, &allocation(&e, clone)));
    assert_eq!(e.material_values(source, FIELDS).unwrap(), values);
    let edited = e.material_values(clone, FIELDS).unwrap();
    assert_ne!(edited, values);
    assert_eq!(&edited[..4], &[1.0, 0.0, 1.0, 1.0]);
    assert_eq!(&edited[4..12], &values[4..12]);
    assert_eq!(&edited[12..17], &[-0.25, 0.5, 1.0, 1.0, 0.0]);
    assert_eq!(&edited[17..], &values[17..]);
    e.remove_material(source).unwrap();
    assert!(e.material_values(source, FIELDS).is_err());
    assert_eq!(e.material_values(clone, FIELDS).unwrap(), edited);
    for id in [color, data] {
        assert_eq!(e.texture_users(id).unwrap(), 1);
        assert!(e.remove_texture(id).is_err());
    }
    e.remove_material(clone).unwrap();
    e.remove_texture(color).unwrap();
    e.remove_texture(data).unwrap();
    assert_eq!(counts(&e), (0, 0, 0, 0));
    println!(
        "R63_RAW_CLONE handles=distinct initial_allocation=shared all_six_texture_slots=true independent_values=true source_retired=true texture_lifetime=true"
    );
}

#[test]
fn r63_material_clone_rebinds_shared_texture_and_retains_hidden_view() {
    let mut e = TriaEngine::new(12, 12).unwrap();
    let data = map(&mut e, "linear");
    install_secondary_view(&mut e, data);
    let original_texture = Arc::clone(e.textures.get(data).unwrap());
    let source = e
        .set_material(
            None,
            "metallicRoughnessTexture,occlusionTexture",
            &[f64::from(data), f64::from(data)],
        )
        .unwrap();
    let clone = clone_raw(&mut e, source).unwrap();
    let expected = vec![96, 128, 160, 255, 16, 32, 64, 255];
    e.update_texture(data, 2, 1, expected.clone()).unwrap();
    e.set_texture_sampling(data, Some("repeat".into()), None, None)
        .unwrap();
    let live = e.textures.get(data).unwrap();
    assert!(!Arc::ptr_eq(live, &original_texture));
    assert_eq!(live.rgba(), expected);
    assert!(live.uses_secondary_uv() && live.linear_level_zero());
    assert_ne!(live.address_modes(), original_texture.address_modes());
    for id in [source, clone] {
        let m = allocation(&e, id);
        assert!(Arc::ptr_eq(
            m.metallic_roughness_texture.as_ref().unwrap(),
            live
        ));
        assert!(Arc::ptr_eq(m.occlusion_texture.as_ref().unwrap(), live));
        assert!(m.uses_secondary_pbr_uv());
        assert_eq!(
            e.material_values(id, "metallicRoughnessTexture,occlusionTexture")
                .unwrap(),
            vec![f64::from(data); 2],
        );
    }
    assert_eq!(e.texture_users(data).unwrap(), 2);
    assert!(e.remove_texture(data).is_err());
    e.set_material(
        Some(source),
        "metallicRoughnessTexture,occlusionTexture",
        &[-1.0, -1.0],
    )
    .unwrap();
    assert_eq!(e.texture_users(data).unwrap(), 1);
    assert!(e.remove_texture(data).is_err());
    e.remove_material(clone).unwrap();
    e.remove_texture(data).unwrap();
    assert_eq!(
        e.material_values(source, "metallicRoughnessTexture,occlusionTexture")
            .unwrap(),
        vec![-1.0; 2]
    );
    println!(
        "R63_RAW_CLONE texture_rebind=both shared_aliases=true secondary_uv=true explicit_level_zero=true peer_detach_independent=true"
    );
}

#[test]
fn r63_material_clone_stale_atomic_and_custom_shader_handle() {
    let mut e = TriaEngine::new(12, 12).unwrap();
    let shader = e.compile_shader_preset("toon", &[]).unwrap();
    let wgsl = e.get_shader_wgsl(shader).unwrap();
    assert!(!wgsl.is_empty());
    let source = e
        .set_material(None, "shadingModel", &[7.0, f64::from(shader)])
        .unwrap();
    let original = allocation(&e, source);
    let discarded = e.set_material(None, "", &[]).unwrap();
    e.remove_material(discarded).unwrap();
    let before = counts(&e);
    let source_handle = *e.materials.get(source).unwrap();
    for id in [discarded, u32::MAX] {
        assert!(clone_raw(&mut e, id).unwrap_err().0.contains("materialId"));
        assert_eq!(counts(&e), before);
        assert_eq!(*e.materials.get(source).unwrap(), source_handle);
        assert!(Arc::ptr_eq(&original, &allocation(&e, source)));
    }
    let clone = clone_raw(&mut e, source).unwrap();
    assert_eq!(clone, discarded + 1);
    assert_eq!(counts(&e), (before.0 + 1, before.1 + 1, before.2, before.3));
    assert_eq!(allocation(&e, clone).shading_model, original.shading_model);
    assert_eq!(e.get_shader_wgsl(shader).unwrap(), wgsl);
    e.set_material(Some(source), "shadingModel", &[0.0, 0.0])
        .unwrap();
    assert_eq!(allocation(&e, source).shading_model, ShadingModel::Standard);
    assert_eq!(allocation(&e, clone).shading_model, original.shading_model);
    e.remove_material(source).unwrap();
    assert_eq!(
        e.material_values(clone, "shadingModel").unwrap(),
        vec![7.0, f64::from(shader)]
    );
    assert_eq!(e.get_shader_wgsl(shader).unwrap(), wgsl);
    println!(
        "R63_RAW_CLONE stale_rejections=2 no_id_consumption=true shader_handle=shared no_new_shaders=true source_retired=true"
    );
}
