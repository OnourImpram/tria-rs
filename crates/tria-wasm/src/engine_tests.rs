//! Geometry, textures, materials, lights, the node tree, controls and models without a browser.
use std::f32::consts::{FRAC_PI_2, PI};

use super::*;

const STILL: [f32; 10] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0];

fn engine() -> TriaEngine {
    let mut engine = TriaEngine::new(64, 64).unwrap();
    engine
        .set_camera(0.0, 0.0, 4.0, 0.0, 0.0, 0.0, 0.9, 0.1, 100.0)
        .unwrap();
    engine
}

/// A quad of side 2 that faces the camera.
fn quad(engine: &mut TriaEngine) -> u32 {
    let corners = [
        -1.0, -1.0, 0.0, 1.0, -1.0, 0.0, 1.0, 1.0, 0.0, -1.0, 1.0, 0.0,
    ];
    let uvs = [0.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0];
    engine
        .create_geometry(
            corners.to_vec(),
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            Some(uvs.to_vec()),
            None,
            None,
            None,
            None,
        )
        .unwrap()
}

fn at(position: [f32; 3]) -> [f32; 10] {
    let mut trs = STILL;
    trs[..3].copy_from_slice(&position);
    trs
}

fn center(engine: &mut TriaEngine) -> [u8; 3] {
    let pixels = engine.render_cpu().unwrap();
    let at = (32 * 64 + 32) * 4;
    [pixels[at], pixels[at + 1], pixels[at + 2]]
}

fn unlit(engine: &mut TriaEngine, color: [f64; 3]) -> u32 {
    let [r, g, b] = color;
    engine
        .set_material(None, "unlit,baseColor", &[1.0, r, g, b, 1.0])
        .unwrap()
}

#[test]
fn own_geometry_is_drawn_updated_and_removed() {
    let mut engine = engine();
    let red = unlit(&mut engine, [1.0, 0.0, 0.0]);
    let quad = quad(&mut engine);
    let node = engine
        .add_node("quad", None, Some(quad), Some(red), &STILL, true)
        .unwrap();
    assert_eq!(center(&mut engine), [255, 0, 0]);
    let geometry = engine.geometries.get(quad).unwrap().handle;
    let normal = |engine: &TriaEngine| {
        let mesh = engine.stage.meshes.get(geometry).unwrap();
        mesh.vertices()[0].normal
    };
    assert_eq!(normal(&engine), Vec3::Z, "computed from the triangles");

    // Same vertices elsewhere: UVs stay, normals follow.
    let moved = [
        5.0, -1.0, 1.0, 5.0, -1.0, -1.0, 5.0, 1.0, -1.0, 5.0, 1.0, 1.0,
    ];
    let update = |engine: &mut TriaEngine, positions: &[f32], indices: Option<Vec<u32>>| {
        engine.update_geometry(
            quad,
            Some(positions.to_vec()),
            indices,
            None,
            None,
            None,
            None,
            None,
            None,
        )
    };
    update(&mut engine, &moved, None).unwrap();
    assert_eq!(normal(&engine), Vec3::X);
    assert_ne!(center(&mut engine), [255, 0, 0]);
    let info = engine.geometry_info(quad).unwrap();
    assert_eq!(info, [4.0, 6.0, 5.0, -1.0, -1.0, 5.0, 1.0, 1.0]);

    // Another number of vertices needs the lists that it had.
    let error = update(&mut engine, &moved[..9], Some(vec![0, 1, 2])).unwrap_err();
    assert_eq!(
        error.0,
        "the geometry goes from 4 to 3 vertices, so pass `uvs` as well"
    );
    assert_eq!(engine.geometry_info(quad).unwrap()[0], 4.0);

    let error = engine.remove_geometry(quad).unwrap_err();
    assert!(error.0.contains("still used by 1 node"), "{error:?}");
    assert_eq!(engine.remove_node(node).unwrap(), 1);
    engine.remove_geometry(quad).unwrap();
    assert!(engine.stage.meshes.is_empty());
    assert!(engine.geometry_info(quad).is_err());
}

#[test]
fn geometry_errors_name_the_list() {
    let mut engine = engine();
    let mut fail = |positions: &[f32],
                    indices: Option<Vec<u32>>,
                    normals: Option<Vec<f32>>,
                    colors: Option<Vec<f32>>,
                    topology: Option<&str>| {
        engine
            .create_geometry(
                positions.to_vec(),
                indices,
                normals,
                None,
                None,
                colors,
                None,
                topology.map(str::to_string),
            )
            .unwrap_err()
            .0
    };
    let p = [0.0; 9];
    assert!(fail(&p[..4], None, None, None, None).starts_with("`positions` has 4 numbers"));
    assert!(fail(&[], None, None, None, None).starts_with("`positions` has 0 numbers"));
    assert!(fail(&[f32::NAN; 3], None, None, None, None).starts_with("`positions` is NaN"));
    assert!(fail(&p, Some(vec![0, 1]), None, None, None).contains("expected 3 for each triangle"));
    assert!(fail(&p, Some(vec![0, 1, 3]), None, None, None).starts_with("`indices` has 3, but"));
    assert_eq!(
        fail(&p, None, Some(vec![0.0; 5]), None, None),
        "`normals` has 5 numbers, expected 9, which is 3 for each of 3 vertices"
    );
    assert!(fail(&p, None, None, Some(vec![0.0; 5]), None).contains("9 for RGB or 12 for RGBA"));
    assert!(fail(&p, None, None, None, Some("strip")).contains("use triangles, lines or points"));
    assert!(fail(&p, None, None, None, Some("lines")).contains("expected 2 for each line"));
    assert!(engine.stage.meshes.is_empty());
}

#[test]
fn vertex_colors_and_lines_reach_the_mesh() {
    let mut engine = engine();
    let id = engine
        .create_geometry(
            vec![0.0; 6],
            None,
            None,
            None,
            None,
            Some(vec![1.0, 0.5, 0.0, 0.0, 0.5, 1.0]),
            None,
            Some("lines".into()),
        )
        .unwrap();
    let mesh = engine
        .stage
        .meshes
        .get(engine.geometries.get(id).unwrap().handle)
        .unwrap();
    assert_eq!(mesh.colors().unwrap()[1], [0.0, 0.5, 1.0, 1.0]);
    assert_eq!(mesh.primitive_count(), 1);
}

#[test]
fn a_texture_shows_updates_and_is_freed() {
    let mut engine = engine();
    let quad = quad(&mut engine);
    let red = [255, 0, 0, 255];
    let id = engine
        .create_texture(1, 1, red.to_vec(), "srgb", "repeat", "clamp")
        .unwrap();
    let material = engine
        .set_material(None, "unlit,texture", &[1.0, f64::from(id)])
        .unwrap();
    engine
        .add_node("quad", None, Some(quad), Some(material), &STILL, true)
        .unwrap();
    assert_eq!(center(&mut engine), [255, 0, 0]);
    // A new size is fine, and the choices of the texture stay.
    engine
        .update_texture(id, 2, 1, [0, 255, 0, 255].repeat(2))
        .unwrap();
    assert_eq!(center(&mut engine), [0, 255, 0]);
    assert_eq!(engine.texture_size(id).unwrap(), [2, 1]);
    let texture = engine.textures.get(id).unwrap();
    assert_eq!(
        texture.address_modes()[1],
        tria::render::AddressMode::ClampToEdge
    );
    assert_eq!(
        engine.material_values(material, "texture").unwrap(),
        [f64::from(id)]
    );

    assert!(
        engine
            .remove_texture(id)
            .unwrap_err()
            .0
            .contains("1 material")
    );
    engine
        .set_material(Some(material), "texture", &[-1.0])
        .unwrap();
    let weak = Arc::downgrade(engine.textures.get(id).unwrap());
    engine.remove_texture(id).unwrap();
    assert!(weak.upgrade().is_none(), "the pixels are gone");

    let fail = |engine: &mut TriaEngine, bytes, space, wrap| {
        let made = engine.create_texture(1, 1, vec![0; bytes], space, wrap, "repeat");
        made.unwrap_err().0
    };
    assert!(fail(&mut engine, 3, "srgb", "repeat").starts_with("`data` has 3 bytes, expected 4"));
    assert!(fail(&mut engine, 4, "rgb", "repeat").contains("use srgb or linear"));
    assert!(fail(&mut engine, 4, "srgb", "clip").starts_with("`wrapU` is \"clip\""));
    // A color image in a slot for numbers would light the surface wrongly without a word.
    let color = engine
        .create_texture(1, 1, vec![0; 4], "srgb", "repeat", "repeat")
        .unwrap();
    let error = engine.set_material(None, "normalTexture", &[f64::from(color)]);
    assert!(error.unwrap_err().0.contains("colorSpace: \"linear\""));
}

#[test]
fn signed_normal_scale_can_be_created_and_updated_but_nonfinite_changes_are_atomic() {
    let mut engine = engine();
    let id = engine
        .set_material(None, "normalScale,roughness", &[-0.5, 0.25])
        .unwrap();
    assert_eq!(
        engine.material_values(id, "normalScale,roughness").unwrap(),
        [-0.5, 0.25]
    );
    for value in [-2.0, 0.0, 0.5, -1.0] {
        assert_eq!(
            engine
                .set_material(Some(id), "normalScale", &[value])
                .unwrap(),
            id
        );
        assert_eq!(
            engine.material_values(id, "normalScale,roughness").unwrap(),
            [value, 0.25]
        );
    }
    for invalid in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, 1e100, -1e100] {
        for existing in [Some(id), None] {
            let error = engine
                .set_material(existing, "roughness,normalScale", &[0.75, invalid])
                .unwrap_err();
            assert!(error.0.contains("`normalScale`"));
            assert!(error.0.contains("finite number"));
        }
        assert_eq!(
            engine.material_values(id, "normalScale,roughness").unwrap(),
            [-1.0, 0.25]
        );
    }
}

#[test]
fn legacy_zero_ior_roundtrips_and_invalid_declared_values_are_atomic() {
    let mut engine = engine();
    let id = engine
        .set_material(None, "ior,roughness", &[0., 0.25])
        .unwrap();
    assert_eq!(
        engine.material_values(id, "ior,roughness").unwrap(),
        [0., 0.25]
    );
    for ior in [1., 1.5, 1.0e10, 0.] {
        assert_eq!(engine.set_material(Some(id), "ior", &[ior]).unwrap(), id);
        assert_eq!(
            engine.material_values(id, "ior,roughness").unwrap(),
            [ior, 0.25]
        );
    }
    for invalid in [
        -1.,
        0.5,
        0.999999999,
        1e-100,
        -1e-100,
        1e100,
        f64::NAN,
        f64::INFINITY,
        f64::NEG_INFINITY,
    ] {
        for existing in [Some(id), None] {
            let result = engine.set_material(existing, "roughness,ior", &[0.75, invalid]);
            let error = result.unwrap_err();
            assert!(error.0.contains("`ior`"));
        }
        assert_eq!(
            engine.material_values(id, "ior,roughness").unwrap(),
            [0., 0.25]
        );
    }
    assert!(
        engine
            .set_material(Some(id), "iridescenceIor", &[0.])
            .is_err()
    );
}

/// Every option with a value unlike the default, in the form of `set_material`.
const EVERY_FIELD: [(&str, &[f64]); 36] = [
    ("baseColor", &[0.125, 0.25, 0.375, 0.5]),
    ("metallic", &[0.5]),
    ("roughness", &[0.25]),
    ("emissive", &[1.0, 2.0, 3.0]),
    ("emissiveStrength", &[4.0]),
    ("unlit", &[1.0]),
    ("texture", &[0.0]),
    ("alphaCutoff", &[0.5]),
    ("blend", &[1.0]),
    ("normalTexture", &[1.0]),
    ("normalScale", &[0.5]),
    ("metallicRoughnessTexture", &[1.0]),
    ("occlusionTexture", &[1.0]),
    ("occlusionStrength", &[0.5]),
    ("emissiveTexture", &[0.0]),
    ("baseColorUv", &[0.5, 0.25, 2.0, 3.0, 1.0]),
    ("normalUv", &[0.5, 0.25, 2.0, 3.0, 2.0]),
    ("metallicRoughnessUv", &[0.5, 0.25, 2.0, 3.0, 3.0]),
    ("occlusionUv", &[0.5, 0.25, 2.0, 3.0, 4.0]),
    ("emissiveUv", &[0.5, 0.25, 2.0, 3.0, 5.0]),
    ("clearcoat", &[0.5]),
    ("clearcoatRoughness", &[0.5]),
    ("sheenColor", &[0.5, 0.25, 0.125]),
    ("sheenRoughness", &[0.5]),
    ("iridescence", &[0.5]),
    ("iridescenceIor", &[1.5]),
    ("iridescenceThickness", &[300.0]),
    ("ior", &[2.0]),
    ("specular", &[0.5]),
    ("specularColor", &[0.5, 0.25, 2.0]),
    ("anisotropy", &[0.5]),
    ("anisotropyRotation", &[-1.0]),
    ("transmission", &[0.5]),
    ("matcapTexture", &[0.0]),
    ("doubleSided", &[1.0]),
    ("shadingModel", &[6.0, 4.0]),
];

#[test]
fn every_material_field_is_written_and_read_by_its_own_name() {
    let mut engine = engine();
    for space in ["srgb", "linear"] {
        engine
            .create_texture(1, 1, vec![0; 4], space, "repeat", "repeat")
            .unwrap();
    }
    let names = EVERY_FIELD.map(|(name, _)| name).join(",");
    let values: Vec<f64> = EVERY_FIELD.iter().flat_map(|(_, v)| *v).copied().collect();
    let all = engine.set_material(None, &names, &values).unwrap();
    assert_eq!(engine.material_values(all, &names).unwrap(), values);

    let plain = engine.set_material(None, "", &[]).unwrap();
    let default = engine.material_values(plain, &names).unwrap();
    for (name, value) in EVERY_FIELD {
        // Alone it changes this one and nothing else.
        let one = engine.set_material(None, name, value).unwrap();
        let mut at = 0;
        for (other, numbers) in EVERY_FIELD {
            let read = engine.material_values(one, other).unwrap();
            let expected = if other == name {
                value
            } else {
                &default[at..at + numbers.len()]
            };
            let same = |(a, b): (&f64, &f64)| a == b || a.is_nan() && b.is_nan();
            assert!(
                read.iter().zip(expected).all(same),
                "{name} changed {other}"
            );
            if other == name {
                assert_ne!(
                    read,
                    default[at..at + numbers.len()],
                    "{name} needs another value"
                );
            }
            at += numbers.len();
        }
    }
}

#[test]
fn a_rejected_material_keeps_its_old_values_and_names_the_option() {
    let mut engine = engine();
    let id = engine.set_material(None, "metallic", &[0.5]).unwrap();
    let mut fail = |names: &str, values: &[f64]| {
        let error = engine.set_material(Some(id), names, values).unwrap_err().0;
        assert_eq!(engine.material_values(id, "metallic").unwrap(), [0.5]);
        error
    };
    assert_eq!(
        fail("metallic,clearcoatRoughness", &[1.0, 1.5]),
        "invalid material: `clearcoatRoughness` is 1.5, expected a number from 0 to 1"
    );
    assert!(fail("metallic,shine", &[1.0, 1.0]).contains("unknown material option `shine`"));
    assert!(fail("metallic,shadingModel", &[1.0, 6.0, 0.0]).starts_with("`toon` is 0"));
    assert!(fail("metallic,shadingModel", &[1.0, 7.0, 0.0]).starts_with("`shader` is 0"));
    assert!(fail("metallic,texture", &[1.0, 9.0]).starts_with("`textureId` is 9"));
    assert!(fail("metallic,texture", &[1.0]).contains("needs 1 numbers"));
}

const SPOT: [f32; 13] = [
    0.0, 3.0, 0.0, 0.0, -1.0, 0.0, 1.0, 1.0, 1.0, 5.0, 9.0, 0.3, 0.5,
];
const POINT: [f32; 8] = [1.0, 2.0, 3.0, 1.0, 1.0, 1.0, 5.0, 9.0];

#[test]
fn shadows_stay_with_their_light_when_others_go() {
    let mut engine = engine();
    let spots: Vec<u32> = (0..5)
        .map(|_| engine.add_light("spot", &SPOT).unwrap())
        .collect();
    for (i, id) in spots[1..].iter().enumerate() {
        let near = 0.1 + i as f32;
        engine.set_light_shadow(*id, true, near, 0.0).unwrap();
    }
    let error = engine.set_light_shadow(spots[0], true, 0.1, 0.0);
    assert!(
        error
            .unwrap_err()
            .0
            .starts_with("4 spot lights cast shadows already")
    );
    engine.remove_light(spots[2]).unwrap();
    engine.remove_light(spots[0]).unwrap();
    let rig = &engine.stage.lights;
    let shadows: Vec<_> = rig.spot_shadows.iter().map(|s| (s.light, s.near)).collect();
    assert_eq!(shadows, [(0, 0.1), (1, 2.1), (2, 3.1)]);
    assert_eq!(engine.light_ids(), [spots[1], spots[3], spots[4]]);
    engine.render_cpu().unwrap();

    let point = engine.add_light("point", &POINT).unwrap();
    engine.set_light_shadow(point, true, 0.1, 0.0).unwrap();
    engine.set_light_shadow(point, true, 0.5, 0.0).unwrap();
    assert_eq!(engine.stage.lights.point_shadows.len(), 1);
    engine.set_light_shadow(point, false, 0.1, 0.0).unwrap();
    assert!(engine.stage.lights.point_shadows.is_empty());
    let mut far = POINT;
    far[7] = 0.0;
    assert_eq!(
        engine.set_light(point, &far).unwrap_err().0,
        "`range` is 0, expected a finite number > 0"
    );
    assert_eq!(engine.light_values(point).unwrap(), POINT);
    assert!(
        engine
            .light_values(spots[0])
            .unwrap_err()
            .0
            .contains("`lightId` is 0")
    );

    let rect = [
        0.0, 3.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 2.0, 3.0, 4.0,
    ];
    let rect = engine.add_light("rect", &rect).unwrap();
    assert!(engine.set_light_shadow(rect, true, 0.1, 0.0).is_err());
    assert_eq!(engine.stage.lights.rects[0].height, 4.0);
    engine.render_cpu().unwrap();
}

#[test]
fn a_light_follows_its_node_and_leaves_with_it() {
    let mut engine = engine();
    let group = engine
        .add_node("arm", None, None, None, &at([5.0, 0.0, 0.0]), true)
        .unwrap();
    let lamp = engine
        .add_node("lamp", Some(group), None, None, &at([0.0, 1.0, 0.0]), true)
        .unwrap();
    // -Z of the node looks down now.
    let turn = engine.euler_rotation(-FRAC_PI_2, 0.0, 0.0, "XYZ").unwrap();
    engine
        .set_node_rotation(lamp, turn[0], turn[1], turn[2], turn[3])
        .unwrap();
    let light = engine.add_light("spot", &SPOT).unwrap();
    engine.attach_light(light, Some(lamp)).unwrap();
    engine.render_cpu().unwrap();
    let spot = engine.stage.lights.spots[0];
    assert!((spot.position - Vec3::new(5.0, 1.0, 0.0)).length() < 1e-5);
    assert!((spot.direction - Vec3::new(0.0, -1.0, 0.0)).length() < 1e-5);
    assert_eq!(engine.remove_node(group).unwrap(), 2);
    assert!(engine.light_ids().is_empty());
}

#[test]
fn attached_light_export_resolves_pose_without_drawing_or_mutating() {
    let mut e = engine();
    let root = e
        .add_node("root", None, None, None, &at([2., 3., 4.]), true)
        .unwrap();
    let node = e
        .add_node("lamp", Some(root), None, None, &at([1., 0., 0.]), true)
        .unwrap();
    let directional = e
        .add_light("directional", &[1., 0., 0., 1., 1., 1., 1.])
        .unwrap();
    let point = e.add_light("point", &POINT).unwrap();
    let spot = e.add_light("spot", &SPOT).unwrap();
    let rect = e
        .add_light(
            "rect",
            &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1., 2., 1., 2.],
        )
        .unwrap();
    let attached = [directional, point, spot, rect];
    for id in attached {
        e.attach_light(id, Some(node)).unwrap();
    }
    e.set_light_shadow(point, true, 0.1, 0.01).unwrap();
    let fixed = e.add_light("point", &POINT).unwrap();
    let values = |e: &TriaEngine| {
        [directional, point, spot, rect, fixed].map(|id| e.light_values(id).unwrap())
    };
    let live = values(&e);
    let before = e.export_scene_json().unwrap();
    let doc = SceneDocument::from_json(&before).unwrap();
    assert_eq!(doc.directionals[0].direction, Vec3::Z);
    for position in [
        doc.points[0].position,
        doc.spots[0].position,
        doc.rects[0].position,
    ] {
        assert_eq!(position, Vec3::new(3., 3., 4.));
    }
    assert_eq!(doc.spots[0].direction, -Vec3::Z);
    assert_eq!(doc.points[1].position, Vec3::new(1., 2., 3.));
    assert_eq!(
        values(&e),
        live,
        "export must not change the live light rig"
    );
    assert_eq!(e.frame_count, 0);
    e.render_cpu().unwrap();
    assert_eq!(e.export_scene_json().unwrap(), before);

    let other = e
        .add_node("other", None, None, None, &at([5., 6., 7.]), true)
        .unwrap();
    e.set_node_parent(node, Some(other), false).unwrap();
    e.set_node_position(node, 0., 0., 0.).unwrap();
    let turn = e.euler_rotation(0., FRAC_PI_2, 0., "XYZ").unwrap();
    e.set_node_rotation(node, turn[0], turn[1], turn[2], turn[3])
        .unwrap();
    let live = values(&e);
    let count = e.frame_count;
    let before = e.export_scene_json().unwrap();
    let doc = SceneDocument::from_json(&before).unwrap();
    for position in [
        doc.points[0].position,
        doc.spots[0].position,
        doc.rects[0].position,
    ] {
        assert_eq!(position, Vec3::new(5., 6., 7.));
    }
    assert!((doc.directionals[0].direction - Vec3::X).length() < 1e-5);
    assert!((doc.spots[0].direction + Vec3::X).length() < 1e-5);
    assert_eq!(values(&e), live);
    assert_eq!(e.frame_count, count);
    e.render_cpu().unwrap();
    assert_eq!(e.export_scene_json().unwrap(), before, "no stale pose");
    // Keep the same fallback for a collapsed directional basis as a draw.
    e.set_node_scale(node, 0., 1., 1.).unwrap();
    e.set_node_position(node, 1., 2., 3.).unwrap();
    let before = e.export_scene_json().unwrap();
    e.render_cpu().unwrap();
    assert_eq!(e.export_scene_json().unwrap(), before);

    e.attach_light(point, None).unwrap();
    let mut standalone = POINT;
    standalone[..3].copy_from_slice(&[9., 8., 7.]);
    e.set_light(point, &standalone).unwrap();
    e.set_node_scale(node, 1., 1., 1.).unwrap();
    e.set_node_position(other, -3., -2., -1.).unwrap();
    let doc = SceneDocument::from_json(&e.export_scene_json().unwrap()).unwrap();
    assert_eq!(doc.points[0].position, Vec3::new(9., 8., 7.));
    assert_eq!(doc.points[1].position, Vec3::new(1., 2., 3.));
    e.remove_node(node).unwrap();
    assert_eq!(e.light_ids(), [point, fixed]);
}

#[test]
fn attached_light_export_roundtrips_pixels_and_rejects_invalid_world() {
    let mut e = engine();
    let mut imported = engine();
    e.clear_sun();
    e.set_ambient(0., 0., 0.).unwrap();
    let material = e
        .set_material(
            None,
            "baseColor,roughness,metallic",
            &[1., 1., 1., 1., 1., 0.],
        )
        .unwrap();
    let sphere = e.primitive_geometry("sphere").unwrap();
    e.add_node("sphere", None, Some(sphere), Some(material), &STILL, true)
        .unwrap();
    let node = e
        .add_node("lamp", None, None, None, &at([0., 0., 3.]), true)
        .unwrap();
    let point = e
        .add_light("point", &[0., 0., 0., 1., 1., 1., 10., 4.])
        .unwrap();
    e.attach_light(point, Some(node)).unwrap();
    let bright = e.render_cpu().unwrap();
    e.set_node_position(node, 10., 0., 3.).unwrap();
    let saved = e.export_scene_json().unwrap();
    imported.import_scene_json(&saved).unwrap();
    let dark = e.render_cpu().unwrap();
    assert_ne!(bright, dark);
    assert!(
        imported.render_cpu().unwrap() == dark,
        "the imported picture used a stale light pose"
    );
    assert_eq!(e.export_scene_json().unwrap(), saved);

    let previous = e.light_values(point).unwrap();
    let count = e.frame_count;
    let mut large = STILL;
    large[7..10].fill(1e30);
    let parent = e.add_node("large", None, None, None, &large, true).unwrap();
    let child = e
        .add_node(
            "overflow",
            Some(parent),
            None,
            None,
            &at([1e30, 0., 0.]),
            true,
        )
        .unwrap();
    e.set_node_parent(node, Some(child), false).unwrap();
    assert!(e.export_scene_json().is_err());
    assert_eq!(e.frame_count, count);
    assert_eq!(e.light_values(point).unwrap(), previous);
    assert_eq!(e.node_parent(node).unwrap(), Some(child));
    e.set_node_parent(node, None, false).unwrap();
    e.remove_node(parent).unwrap();
    assert_eq!(e.export_scene_json().unwrap(), saved);
    assert_eq!(e.render_cpu().unwrap(), dark);
}

#[test]
fn one_light_resolved_values_match_the_draw_without_mutating_the_rig() {
    let mut e = engine();
    let node = e
        .add_node("lamp", None, None, None, &at([0., 0., 3.]), true)
        .unwrap();
    let directional = e
        .add_light("directional", &[0., 1., 0., 1., 1., 1., 1.])
        .unwrap();
    let point = e.add_light("point", &POINT).unwrap();
    let spot = e.add_light("spot", &SPOT).unwrap();
    let rect = e
        .add_light(
            "rect",
            &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1., 2., 1., 2.],
        )
        .unwrap();
    let ids = [directional, point, spot, rect];
    for id in ids {
        e.attach_light(id, Some(node)).unwrap();
    }
    e.render_cpu().unwrap();
    let old = ids.map(|id| e.light_values(id).unwrap());
    e.set_node_position(node, 4., 5., 6.).unwrap();
    let turn = e.euler_rotation(0., FRAC_PI_2, 0., "XYZ").unwrap();
    e.set_node_rotation(node, turn[0], turn[1], turn[2], turn[3])
        .unwrap();
    let count = e.frame_count;
    let resolved = ids.map(|id| e.light_resolved_values(id).unwrap());
    assert_ne!(resolved, old);
    assert!((Vec3::new(resolved[0][0], resolved[0][1], resolved[0][2]) - Vec3::X).length() < 1e-5);
    for values in &resolved[1..] {
        assert_eq!(values[..3], [4., 5., 6.]);
    }
    assert!((Vec3::new(resolved[2][3], resolved[2][4], resolved[2][5]) + Vec3::X).length() < 1e-5);
    assert_eq!(ids.map(|id| e.light_values(id).unwrap()), old);
    assert_eq!(e.frame_count, count);
    e.render_cpu().unwrap();
    assert_eq!(ids.map(|id| e.light_values(id).unwrap()), resolved);
    // Keep the same collapsed-pose fallback as a draw.
    e.set_node_scale(node, 0., 1., 1.).unwrap();
    e.set_node_position(node, -1., -2., -3.).unwrap();
    assert_eq!(ids.map(|id| e.light_resolved_values(id).unwrap()), resolved);

    // Detached values are already in world space.
    e.attach_light(point, None).unwrap();
    e.set_light(point, &POINT).unwrap();
    assert_eq!(e.light_resolved_values(point).unwrap(), POINT);
    e.remove_node(node).unwrap();
    assert_eq!(e.light_ids(), [point]);
    assert!(e.light_resolved_values(spot).is_err());
}

#[test]
fn one_light_resolved_values_reject_only_the_target_nodes_invalid_pose() {
    let mut e = engine();
    let good = e
        .add_node("good", None, None, None, &at([1., 2., 3.]), true)
        .unwrap();
    let bad = e
        .add_node("bad", None, None, None, &at([0., 0., 0.]), true)
        .unwrap();
    let good_light = e.add_light("point", &POINT).unwrap();
    let bad_light = e.add_light("point", &POINT).unwrap();
    e.attach_light(good_light, Some(good)).unwrap();
    e.attach_light(bad_light, Some(bad)).unwrap();
    let live = e.light_values(bad_light).unwrap();

    let mut large = STILL;
    large[7..10].fill(1e30);
    let parent = e.add_node("large", None, None, None, &large, true).unwrap();
    let child = e
        .add_node(
            "overflow",
            Some(parent),
            None,
            None,
            &at([1e30, 0., 0.]),
            true,
        )
        .unwrap();
    e.set_node_parent(bad, Some(child), false).unwrap();
    e.set_node_position(good, 4., 5., 6.).unwrap();
    assert_eq!(
        e.light_resolved_values(good_light).unwrap()[..3],
        [4., 5., 6.]
    );
    assert!(e.light_resolved_values(bad_light).is_err());
    assert_eq!(e.light_values(bad_light).unwrap(), live);
    assert_eq!(e.frame_count, 0);
    assert_eq!(e.light_ids(), [good_light, bad_light]);

    // A supplied world pose can be set and detached without sampling the
    // invalid source node. The standalone light then survives node removal.
    e.set_light(bad_light, &POINT).unwrap();
    e.attach_light(bad_light, None).unwrap();
    assert_eq!(e.light_resolved_values(bad_light).unwrap(), POINT);
    e.remove_node(parent).unwrap();
    assert_eq!(e.light_ids(), [good_light, bad_light]);
}

#[test]
fn r100_light_binding_matches_exact_authored_ownership_without_draw() {
    let mut e = engine();
    let first = e
        .add_node("first", None, None, None, &at([1., 2., 3.]), true)
        .unwrap();
    let peer = e
        .add_node("peer", None, None, None, &at([1., 2., 3.]), true)
        .unwrap();
    assert_eq!((first, peer), (0, 1));
    let mut short_point = POINT;
    short_point[7] = 1.;
    let p0 = e.add_light("point", &short_point).unwrap();
    let d = e
        .add_light("directional", &[0., 0., 1., 1., 1., 1., 1.])
        .unwrap();
    let p1 = e.add_light("point", &short_point).unwrap();
    let s0 = e.add_light("spot", &SPOT).unwrap();
    let r = e
        .add_light(
            "rect",
            &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1., 2., 1., 2.],
        )
        .unwrap();
    let free = e.add_light("point", &short_point).unwrap();
    let s1 = e.add_light("spot", &SPOT).unwrap();
    e.attach_light(p0, Some(first)).unwrap();
    e.attach_light(d, Some(peer)).unwrap();
    e.attach_light(p1, Some(peer)).unwrap();
    e.attach_light(s0, Some(first)).unwrap();
    e.attach_light(r, Some(first)).unwrap();
    // Reverse the ordinal order of shadow insertion, with interleaved kinds
    // and public IDs. The authored near exceeds the rendered half-range.
    e.set_light_shadow(free, true, 3.3, -0.).unwrap();
    e.set_light_shadow(p0, true, 0.8, 0.02).unwrap();
    e.set_light_shadow(s1, true, 0.7, 0.03).unwrap();
    e.set_light_shadow(s0, true, 0.6, 0.04).unwrap();
    let p0_expected = [1., 0., 1., f64::from(0.8_f32), f64::from(0.02_f32)];
    let free_expected = [0., 0., 1., f64::from(3.3_f32), -0.];
    let s1_expected = [0., 0., 1., f64::from(0.7_f32), f64::from(0.03_f32)];
    let equal_bits = |actual: Vec<f64>, expected: [f64; 5]| {
        assert_eq!(actual.len(), expected.len());
        assert_eq!(
            actual.into_iter().map(f64::to_bits).collect::<Vec<_>>(),
            expected.map(f64::to_bits)
        );
    };
    let before = e.export_scene_json().unwrap();
    let revision = e.stage.scene.revision();
    let values = e.light_values(p0).unwrap();
    assert_eq!(
        e.light_resolved_values(p0).unwrap(),
        e.light_resolved_values(p1).unwrap()
    );
    assert_eq!(
        e.light_resolved_values(p0).unwrap(),
        e.light_resolved_values(free).unwrap()
    );
    equal_bits(e.light_binding(p0).unwrap(), p0_expected);
    equal_bits(e.light_binding(d).unwrap(), [1., 1., 0., 0., 0.]);
    equal_bits(e.light_binding(p1).unwrap(), [1., 1., 0., 0., 0.]);
    equal_bits(
        e.light_binding(s0).unwrap(),
        [1., 0., 1., f64::from(0.6_f32), f64::from(0.04_f32)],
    );
    equal_bits(e.light_binding(r).unwrap(), [1., 0., 0., 0., 0.]);
    equal_bits(e.light_binding(free).unwrap(), free_expected);
    equal_bits(e.light_binding(s1).unwrap(), s1_expected);
    assert_eq!(e.export_scene_json().unwrap(), before);
    assert_eq!(e.stage.scene.revision(), revision);
    assert_eq!(e.light_values(p0).unwrap(), values);
    assert_eq!(e.frame_count, 0);
    let owned = e.light_binding(p0).unwrap();
    e.remove_light(p1).unwrap();
    equal_bits(e.light_binding(free).unwrap(), free_expected);
    e.remove_light(p0).unwrap();
    equal_bits(e.light_binding(free).unwrap(), free_expected);
    e.remove_light(s0).unwrap();
    equal_bits(e.light_binding(s1).unwrap(), s1_expected);
    for retired in [p0, p1, s0] {
        assert!(e.light_binding(retired).is_err());
    }
    e.set_light_shadow(free, false, 0.1, 0.).unwrap();
    equal_bits(e.light_binding(free).unwrap(), [0.; 5]);
    e.set_light_shadow(free, true, 0.1, 0.).unwrap();
    e.attach_light(free, Some(first)).unwrap();
    equal_bits(
        e.light_binding(free).unwrap(),
        [1., 0., 1., f64::from(0.1_f32), 0.],
    );
    e.attach_light(free, None).unwrap();
    e.remove_node(first).unwrap();
    assert!(e.light_binding(r).is_err());
    equal_bits(
        e.light_binding(free).unwrap(),
        [0., 0., 1., f64::from(0.1_f32), 0.],
    );
    equal_bits(owned, p0_expected);
    assert_eq!(e.frame_count, 0);
}

#[test]
fn r100_light_binding_rejects_inconsistent_registry_without_resolving_pose() {
    let mut e = engine();
    let n0 = e
        .add_node("first", None, None, None, &at([1., 2., 3.]), true)
        .unwrap();
    let n1 = e
        .add_node("peer", None, None, None, &at([1., 2., 3.]), true)
        .unwrap();
    let p0 = e.add_light("point", &POINT).unwrap();
    let p1 = e.add_light("point", &POINT).unwrap();
    let free = e.add_light("point", &POINT).unwrap();
    e.attach_light(p0, Some(n0)).unwrap();
    e.attach_light(p1, Some(n1)).unwrap();
    let native0 = *e.nodes.get(n0).unwrap();
    let native1 = *e.nodes.get(n1).unwrap();
    let before = e.export_scene_json().unwrap();
    let revision = e.stage.scene.revision();
    let expect_bad = |e: &TriaEngine| {
        assert!(e.light_binding(p0).unwrap_err().0.contains("binding node"));
        assert_eq!(e.light_binding(p1).unwrap(), [1., 1., 0., 0., 0.]);
        assert_eq!(e.light_binding(free).unwrap(), [0.; 5]);
        assert_eq!(e.frame_count, 0);
    };
    assert_eq!(e.node_numbers.remove(&native0), Some(n0));
    // Existing pose inspection does not identify the broken public mapping.
    assert!(e.light_resolved_values(p0).is_ok());
    expect_bad(&e);
    assert_eq!(e.node_numbers.insert(native0, n1), None);
    expect_bad(&e);
    assert_eq!(e.node_numbers.insert(native0, n0), Some(n1));
    *e.nodes.get_mut(n0).unwrap() = native1;
    expect_bad(&e);
    *e.nodes.get_mut(n0).unwrap() = native0;
    assert_eq!(e.light_binding(p0).unwrap(), [1., 0., 0., 0., 0.]);
    assert_eq!(e.stage.scene.revision(), revision);
    assert_eq!(e.export_scene_json().unwrap(), before);
    // Even a stale generational node with intact forward/reverse registration
    // is not a valid attachment. Deliberately bypass facade cleanup in this
    // final corruption control; a replacement scene slot cannot repair it.
    e.stage.scene.remove_subtree(native0).unwrap();
    assert!(e.stage.scene.node(native0).is_none());
    expect_bad(&e);
}

#[test]
fn r100_light_binding_rejects_corrupt_shadow_registry_and_keeps_metadata_on_overflow() {
    let mut e = engine();
    let point = e.add_light("point", &POINT).unwrap();
    let spot = e.add_light("spot", &SPOT).unwrap();
    let directional = e
        .add_light("directional", &[0., 0., 1., 1., 1., 1., 1.])
        .unwrap();
    e.set_light_shadow(point, true, 3.3, -0.).unwrap();
    e.set_light_shadow(spot, true, 0.8, 0.02).unwrap();
    let good = e.light_binding(point).unwrap();
    let spot_good = e.light_binding(spot).unwrap();
    let saved = e.stage.lights.point_shadows[0];
    e.stage.lights.point_shadows.push(saved);
    assert!(e.light_binding(point).unwrap_err().0.contains("shadow"));
    assert_eq!(e.light_binding(spot).unwrap(), spot_good);
    assert_eq!(e.light_binding(directional).unwrap(), [0.; 5]);
    assert_eq!(e.stage.lights.point_shadows.pop(), Some(saved));
    for invalid in [
        tria::render::LightShadow {
            light: usize::MAX,
            ..saved
        },
        tria::render::LightShadow {
            near: f32::NAN,
            ..saved
        },
        tria::render::LightShadow {
            bias: -1.,
            ..saved
        },
    ] {
        e.stage.lights.point_shadows[0] = invalid;
        assert!(e.light_binding(point).unwrap_err().0.contains("shadow"));
        assert_eq!(e.light_binding(spot).unwrap(), spot_good);
    }
    e.stage.lights.point_shadows[0] = saved;
    let stored_point = e.stage.lights.points.pop().unwrap();
    assert!(e.light_binding(point).unwrap_err().0.contains("registry"));
    e.stage.lights.points.push(stored_point);
    assert_eq!(e.light_binding(point).unwrap(), good);
    assert!(e.light_binding(point).unwrap()[4].is_sign_negative());

    let mut large = STILL;
    large[7..10].fill(1e30);
    let parent = e.add_node("large", None, None, None, &large, true).unwrap();
    let child = e
        .add_node(
            "overflow",
            Some(parent),
            None,
            None,
            &at([1e30, 0., 0.]),
            true,
        )
        .unwrap();
    e.attach_light(point, Some(child)).unwrap();
    assert!(e.light_resolved_values(point).is_err());
    let before = e.stage.scene.revision();
    let binding = e.light_binding(point).unwrap();
    assert_eq!(
        binding[0..4],
        [1., f64::from(child), 1., f64::from(3.3_f32)]
    );
    assert_eq!(binding[4].to_bits(), (-0.0_f64).to_bits());
    assert_eq!(e.stage.scene.revision(), before);
    assert_eq!(e.frame_count, 0);
    e.attach_light(point, None).unwrap();
    assert_eq!(e.light_binding(point).unwrap(), good);
    e.remove_node(parent).unwrap();
    assert_eq!(e.light_binding(point).unwrap(), good);
}

#[test]
fn the_tree_moves_hides_finds_and_removes_whole_branches() {
    let mut engine = engine();
    let red = unlit(&mut engine, [1.0, 0.0, 0.0]);
    let ball = engine.primitive_geometry("sphere").unwrap();
    assert_eq!(engine.primitive_geometry("sphere").unwrap(), ball);
    let car = engine
        .add_node("car", None, None, None, &at([1.0, 0.0, 0.0]), true)
        .unwrap();
    let wheels: Vec<u32> = (0..2)
        .map(|i| {
            let place = at([0.0, i as f32, 0.0]);
            engine
                .add_node("wheel", Some(car), Some(ball), Some(red), &place, true)
                .unwrap()
        })
        .collect();
    assert_eq!(
        engine.find_nodes(Some("wheel".into()), None).unwrap(),
        wheels
    );
    assert_eq!(engine.node_children(Some(car)).unwrap(), wheels);
    assert_eq!(engine.node_children(None).unwrap(), [car]);
    assert_eq!(engine.node_parent(wheels[0]).unwrap(), Some(car));
    let bounds = engine.world_bounds(Some(car)).unwrap();
    for (value, expected) in bounds.iter().zip([0.5, -0.5, -0.5, 1.5, 1.5, 0.5]) {
        assert!((value - expected).abs() < 0.02, "{bounds:?}");
    }

    engine.set_node_visible(car, false).unwrap();
    engine.render_cpu().unwrap();
    assert_eq!(engine.last_draw_count, 0);
    engine.set_node_visible(car, true).unwrap();

    engine.set_node_parent(wheels[0], None, true).unwrap();
    assert_eq!(
        &engine.node_values(wheels[0]).unwrap()[..3],
        [1.0, 0.0, 0.0]
    );
    assert!(engine.set_node_parent(car, Some(wheels[1]), false).is_err());
    assert_eq!(engine.remove_node(car).unwrap(), 2);
    assert_eq!(engine.find_nodes(None, None).unwrap(), [wheels[0]]);
    assert!(engine.node_name(wheels[1]).is_err());
    assert!(
        engine
            .set_node_position(wheels[0], f32::NAN, 0.0, 0.0)
            .is_err()
    );
    engine.render_cpu().unwrap();
}

#[test]
fn euler_angles_are_those_of_three_js() {
    let engine = engine();
    // new THREE.Quaternion().setFromEuler(new THREE.Euler(0.3, -0.7, 1.1, order)), by its formula.
    let ([c1, c2, c3], [s1, s2, s3]) = (
        [0.15_f32.cos(), 0.35_f32.cos(), 0.55_f32.cos()],
        [0.15_f32.sin(), -0.35_f32.sin(), 0.55_f32.sin()],
    );
    let (a, b, c, d) = (s1 * c2 * c3, c1 * s2 * s3, c1 * s2 * c3, s1 * c2 * s3);
    let (e, f, g, h) = (c1 * c2 * s3, s1 * s2 * c3, c1 * c2 * c3, s1 * s2 * s3);
    for (order, [x, y, z, w]) in [
        ("XYZ", [a + b, c - d, e + f, g - h]),
        ("YXZ", [a + b, c - d, e - f, g + h]),
        ("ZXY", [a - b, c + d, e + f, g - h]),
        ("ZYX", [a - b, c + d, e - f, g + h]),
        ("YZX", [a + b, c + d, e - f, g - h]),
        ("XZY", [a - b, c - d, e + f, g + h]),
    ] {
        let q = engine.euler_rotation(0.3, -0.7, 1.1, order).unwrap();
        for (value, expected) in q.iter().zip([x, y, z, w]) {
            assert!((value - expected).abs() < 1e-6, "{order}: {q:?}");
        }
    }
    assert!(engine.euler_rotation(0.0, 0.0, 0.0, "xyz").is_err());
}

#[test]
fn bodies_of_removed_nodes_make_room_for_new_ones() {
    let mut engine = engine();
    let group = engine
        .add_node("group", None, None, None, &at([10.0, 0.0, 0.0]), true)
        .unwrap();
    for _ in 0..50 {
        let node = engine
            .add_node("ball", Some(group), None, None, &at([0.0, 5.0, 0.0]), true)
            .unwrap();
        engine.add_physics_sphere(node, 0.5, 1.0).unwrap();
        engine.step_physics(0.1).unwrap();
        let place = engine.node_values(node).unwrap();
        assert!(place[0].abs() < 1e-4, "relative to the group: {place:?}");
        assert!(place[1] < 5.0, "it falls");
        engine.remove_node(node).unwrap();
        assert_eq!(engine.step_physics(0.1).unwrap(), 0);
    }
    assert_eq!(engine.physics.bodies().len(), 1);
}

#[test]
fn points_go_to_pixels_and_back() {
    let mut engine = TriaEngine::new(200, 100).unwrap();
    engine
        .set_camera(0.0, 0.0, 4.0, 0.0, 0.0, 0.0, FRAC_PI_2, 1.0, 10.0)
        .unwrap();
    let middle = engine.project_point(0.0, 0.0, 0.0).unwrap();
    assert_eq!(middle[..2], [100.0, 50.0]);
    let up = engine.project_point(0.0, 2.0, 0.0).unwrap();
    assert!((up[1] - 25.0).abs() < 1e-3, "up is a smaller y: {up:?}");
    assert!(engine.project_point(0.0, 0.0, 5.0).unwrap().is_empty());
    let red = unlit(&mut engine, [1.0, 0.0, 0.0]);
    let quad = quad(&mut engine);
    let node = engine
        .add_node("quad", None, Some(quad), Some(red), &STILL, true)
        .unwrap();
    let hit = engine.pick_ndc(0.1, 0.2).unwrap();
    assert_eq!(hit[0], f64::from(node));
    assert!(
        (hit[3] - 0.8).abs() < 1e-4 && (hit[2] - 0.8).abs() < 1e-4,
        "{hit:?}"
    );
    assert!(engine.pick_ndc(0.9, 0.0).unwrap().is_empty());
}

#[test]
fn fit_shows_the_whole_box_from_the_same_side() {
    let mut engine = TriaEngine::new(50, 200).unwrap();
    assert!(!engine.fit_camera(None, 1.0).unwrap());
    let red = unlit(&mut engine, [1.0, 0.0, 0.0]);
    let ball = engine.primitive_geometry("box").unwrap();
    let mut trs = at([30.0, 4.0, 0.0]);
    trs[7] = 8.0;
    let node = engine
        .add_node("beam", None, Some(ball), Some(red), &trs, true)
        .unwrap();
    assert!(engine.fit_camera(Some(node), 1.0).unwrap());
    assert_eq!(engine.camera.target(), Vec3::new(30.0, 4.0, 0.0));
    for x in [26.0, 34.0] {
        for y in [3.5, 4.5] {
            for z in [-0.5, 0.5] {
                let p = engine.project_point(x, y, z).unwrap();
                assert!((0.0..=50.0).contains(&p[0]) && (0.0..=200.0).contains(&p[1]));
                assert!((0.0..=1.0).contains(&p[2]));
            }
        }
    }
}

#[test]
fn controls_turn_zoom_and_follow_a_new_view() {
    let mut engine = engine();
    engine
        .start_controls(0.0, 0.0, false, 1.0, 10.0, -PI, PI)
        .unwrap();
    engine.rotate_controls(16.0, 0.0, 64.0).unwrap();
    assert_eq!(engine.camera.eye(), Vec3::Z * 4.0, "moves in update only");
    engine.update(0.016).unwrap();
    assert!((engine.camera.eye() - Vec3::X * -4.0).length() < 1e-4);
    engine.zoom_controls(0.01, 0.0, 0.0).unwrap();
    engine.update(0.016).unwrap();
    assert!((engine.camera.eye().length() - 1.0).abs() < 1e-4, "limit");
    // A view that the page sets counts, and the limits stay.
    engine
        .set_camera(0.0, 0.0, 6.0, 0.0, 0.0, 0.0, 0.9, 0.1, 100.0)
        .unwrap();
    engine.zoom_controls(100.0, 0.0, 0.0).unwrap();
    while engine.update(0.016).unwrap() {}
    assert!((engine.camera.eye() - Vec3::Z * 10.0).length() < 1e-3);
    engine.stop_controls();
    engine.rotate_controls(16.0, 0.0, 64.0).unwrap();
    assert!(!engine.update(1.0).unwrap());
    assert!((engine.camera.eye() - Vec3::Z * 10.0).length() < 1e-3);
    let bad = engine.start_controls(0.0, 0.0, false, 5.0, 1.0, -PI, PI);
    assert!(
        bad.unwrap_err()
            .0
            .starts_with("distance limits are 5 and 1")
    );
}

#[test]
fn an_imported_document_has_ids_for_everything() {
    let mut engine = engine();
    let red = unlit(&mut engine, [1.0, 0.0, 0.0]);
    let quad = quad(&mut engine);
    engine
        .add_node("quad", None, Some(quad), Some(red), &STILL, true)
        .unwrap();
    engine.add_light("point", &POINT).unwrap();
    let json = engine.export_scene_json().unwrap();
    assert_eq!(engine.import_scene_json(&json).unwrap(), 1);
    assert!(engine.node_name(0).is_err(), "old ids are not valid");
    let node = engine.find_nodes(Some("quad".into()), None).unwrap()[0];
    let material = engine.node_materials(node).unwrap()[0];
    assert!(engine.node_geometries(node).unwrap()[0] != quad);
    engine
        .set_material(Some(material), "baseColor", &[0.0, 0.0, 1.0, 1.0])
        .unwrap();
    assert_eq!(center(&mut engine), [0, 0, 255]);
    let light = engine.light_ids()[0];
    engine.remove_light(light).unwrap();
    assert!(engine.stage.lights.points.is_empty());
}

#[cfg(feature = "assets")]
mod models {
    use super::*;
    use tria::{Imported, animation::Playback};

    const RIBBON: &[u8] = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    const GALLERY: &[u8] = include_bytes!("../../tria-assets/fixtures/gallery.glb");

    fn image(engine: &mut TriaEngine) -> Vec<u8> {
        engine.render_cpu().unwrap()
    }

    /// The same view of the same file through the importer of the core.
    fn reference(time: f32) -> Vec<u8> {
        let mut model = Imported::glb(RIBBON).unwrap();
        let play = Playback::Repeat;
        model
            .motion
            .sample(&mut model.stage, 0, time, play)
            .unwrap();
        let mut engine = engine();
        engine.stage = model.stage;
        image(&mut engine)
    }

    fn different(a: &[u8], b: &[u8]) -> usize {
        a.iter().zip(b).filter(|(a, b)| a.abs_diff(**b) > 2).count()
    }

    #[test]
    fn a_skinned_and_morphed_clip_looks_like_the_core_importer() {
        let mut engine = engine();
        let model = engine.load_glb(RIBBON, "ribbon", true).unwrap();
        assert_eq!(engine.model_clips(model).unwrap(), ["Lift and billow"]);
        assert_eq!(engine.model_durations(model).unwrap(), [1.0]);
        let still = image(&mut engine);
        engine.play_clip(model, 0, "repeat", 1.0, 0.0, 0.0).unwrap();
        for step in 1..=3 {
            assert!(engine.update(0.3).unwrap());
            let (seen, expected) = (image(&mut engine), reference(0.3 * step as f32));
            let wrong = different(&seen, &expected);
            assert!(wrong < 40, "{wrong} channels differ at step {step}");
            assert!(different(&seen, &still) > 200, "it moves");
        }
        engine.stop_clips(model, 0.0).unwrap();
        assert_eq!(image(&mut engine), still, "back in the pose of the file");
    }

    #[test]
    fn picking_and_bounds_follow_the_pose() {
        let mut engine = engine();
        let model = engine.load_glb(RIBBON, "ribbon", true).unwrap();
        engine.play_clip(model, 0, "once", 1.0, 1.0, 0.0).unwrap();
        // The right corner of the pose is at (1, 1.5, 0) and at (1, 0.5, 0) at rest.
        let top = engine.project_point(0.9, 1.3, 0.0).unwrap();
        let ndc = |v: f32| v / 64.0 * 2.0 - 1.0;
        let hit = engine.pick_ndc(ndc(top[0]), -ndc(top[1])).unwrap();
        let ribbon = engine.find_nodes(Some("Ribbon".into()), None).unwrap()[0];
        assert_eq!(hit.first(), Some(&f64::from(ribbon)));
        let root = engine.model_root(model).unwrap();
        assert!(engine.world_bounds(Some(root)).unwrap()[4] >= 1.5);
        assert!(!engine.update(1.0).unwrap(), "a clip that plays once ends");
        engine.stop_clips(model, 0.0).unwrap();
        assert!(
            engine
                .pick_ndc(ndc(top[0]), -ndc(top[1]))
                .unwrap()
                .is_empty()
        );
    }

    #[test]
    fn clips_fade_into_each_other_and_out() {
        let mut engine = engine();
        let model = engine.load_glb(RIBBON, "ribbon", true).unwrap();
        let lift = engine.find_nodes(Some("Lift".into()), None).unwrap()[0];
        let height = |engine: &TriaEngine| engine.node_values(lift).unwrap()[1];
        let rest = height(&engine);
        engine.play_clip(model, 0, "once", 0.0, 1.0, 0.0).unwrap();
        let full = height(&engine);
        assert_ne!(rest, full);
        engine.stop_clips(model, 1.0).unwrap();
        assert!(engine.update(0.25).unwrap());
        let part = height(&engine);
        assert!((part - (rest + (full - rest) * 0.75)).abs() < 1e-4);
        while engine.update(0.25).unwrap() {}
        engine.update(0.25).unwrap();
        assert_eq!(height(&engine), rest);
        assert!(engine.clip_state(model).unwrap().is_empty());
        assert!(engine.set_clip_state(model, 0.0, 1.0).is_err());
        assert!(engine.play_clip(model, 5, "once", 1.0, 0.0, 0.0).is_err());
        assert!(engine.play_clip(model, 0, "twice", 1.0, 0.0, 0.0).is_err());
    }

    #[test]
    fn two_models_and_own_nodes_share_one_scene() {
        let mut engine = engine();
        let first = engine.load_glb(RIBBON, "first", true).unwrap();
        let second = engine.load_glb(RIBBON, "second", true).unwrap();
        let [a, b] = [first, second].map(|id| engine.model_root(id).unwrap());
        engine.set_node_position(b, 0.5, 0.0, 0.0).unwrap();
        let hand = engine.find_nodes(Some("Lift".into()), Some(b)).unwrap()[0];
        let red = unlit(&mut engine, [1.0, 0.0, 0.0]);
        let ball = engine.primitive_geometry("sphere").unwrap();
        let held = engine
            .add_node("held", Some(hand), Some(ball), Some(red), &STILL, true)
            .unwrap();
        let before = engine.node_world(held).unwrap();
        engine.play_clip(second, 0, "once", 0.0, 1.0, 0.0).unwrap();
        assert_ne!(
            engine.node_world(held).unwrap(),
            before,
            "it hangs on the bone"
        );
        engine.render_cpu().unwrap();
        assert_eq!(engine.last_draw_count, 3);
        assert_eq!(engine.stage.skin_palettes.len(), 2);

        // Without one of its joints a mesh stands in its rest pose.
        engine.remove_node(hand).unwrap();
        engine.play_clip(second, 0, "once", 1.0, 0.5, 0.0).unwrap();
        engine.update(0.1).unwrap();
        engine.render_cpu().unwrap();
        engine.remove_node(a).unwrap();
        assert!(engine.model_clips(first).is_err());
        engine.remove_node(b).unwrap();
        assert!(engine.stage.skin_palettes.is_empty() && engine.free_palettes.is_empty());
        // The shared ball and its material were not part of a model.
        assert_eq!(engine.geometries.len(), 1);
        assert_eq!(engine.materials.len(), 1);
        assert_eq!(engine.stage.meshes.len(), 1);
    }

    #[test]
    fn a_large_file_keeps_names_and_goes_away_completely() {
        let mut engine = engine();
        let model = engine.load_glb(GALLERY, "orrery", true).unwrap();
        let root = engine.model_root(model).unwrap();
        assert_eq!(engine.find_nodes(None, None).unwrap().len(), 13);
        let pedestal = engine
            .find_nodes(Some("Graduated pedestal".into()), Some(root))
            .unwrap()[0];
        assert_eq!(engine.node_materials(pedestal).unwrap().len(), 4);
        let names = engine.model_material_names(model).unwrap();
        assert_eq!(names.len(), 7);
        let brass = names.iter().position(|n| n == "Satin brass").unwrap();
        let brass = engine.model_materials(model).unwrap()[brass];
        engine
            .set_material(Some(brass), "roughness", &[1.0])
            .unwrap();
        assert_eq!(engine.textures.len(), 1);
        engine.fit_camera(Some(root), 1.0).unwrap();
        engine.render_cpu().unwrap();
        assert!(engine.last_triangle_count > 1000);

        // What another node shows stays.
        let copy = engine.node_geometries(pedestal).unwrap()[0];
        engine
            .add_node("copy", None, Some(copy), Some(brass), &STILL, true)
            .unwrap();
        assert_eq!(engine.remove_node(root).unwrap(), 13);
        assert_eq!((engine.geometries.len(), engine.materials.len()), (1, 1));
        assert_eq!(engine.textures.len(), 0);
        engine.render_cpu().unwrap();
    }

    #[test]
    fn a_broken_file_leaves_no_trace() {
        let mut engine = engine();
        assert!(engine.load_glb(b"glTF", "x", true).is_err());
        let missing = r#"{"asset": {"version": "2.0"}, "scenes": [{}],
            "buffers": [{"uri": "shape.bin", "byteLength": 4}]}"#;
        let error = engine.gltf_from(missing, "x", true, |_| None).unwrap_err();
        assert_eq!(error.0, "missing resource \"shape.bin\"");
        assert!(engine.find_nodes(None, None).unwrap().is_empty());
        let id = engine
            .gltf_from(missing, "x", true, |uri| {
                (uri == "shape.bin").then(|| vec![0; 4])
            })
            .unwrap();
        assert!(engine.model_warnings(id).unwrap().is_empty());
    }

    #[test]
    fn lights_of_a_file_move_with_its_nodes() {
        let json = r#"{"asset": {"version": "2.0"}, "scenes": [{"nodes": [0, 1, 2, 3]}],
            "extensionsUsed": ["KHR_lights_punctual"],
            "extensions": {"KHR_lights_punctual": {"lights": [
                {"type": "spot", "spot": {}}, {"type": "point"}, {"type": "directional"}]}},
            "nodes": [
                {"extensions": {"KHR_lights_punctual": {"light": 0}}, "translation": [1, 0, 0]},
                {"extensions": {"KHR_lights_punctual": {"light": 1}}, "translation": [0, 2, 0]},
                {"extensions": {"KHR_lights_punctual": {"light": 2}}},
                {"extensions": {"KHR_lights_punctual": {"light": 2}}}]}"#;
        let mut engine = engine();
        engine.clear_sun();
        let id = engine.gltf_from(json, "lamps", true, |_| None).unwrap();
        let root = engine.model_root(id).unwrap();
        engine.set_node_position(root, 0.0, 0.0, 7.0).unwrap();
        engine.render_cpu().unwrap();
        assert_eq!(
            engine.stage.lights.spots[0].position,
            Vec3::new(1.0, 0.0, 7.0)
        );
        assert_eq!(
            engine.stage.lights.points[0].position,
            Vec3::new(0.0, 2.0, 7.0)
        );
        assert!(engine.stage.lights.sun.is_some());
        // The second directional light turns with the model. Half a turn about Y sends it to +Z.
        engine.set_node_rotation(root, 0.0, 1.0, 0.0, 0.0).unwrap();
        engine.render_cpu().unwrap();
        let [second] = engine.stage.lights.directionals[..] else {
            panic!("expected one more directional light");
        };
        assert!((second.direction + Vec3::Z).length() < 1e-6);
        engine.remove_node(root).unwrap();
        assert!(engine.light_ids().is_empty());
        engine.gltf_from(json, "dark", false, |_| None).unwrap();
        assert!(engine.light_ids().is_empty());
    }
}

/// Motion blur kept the view from when it was last on.
#[test]
fn motion_blur_does_not_remember_a_view_from_long_ago() {
    let mut engine = engine();
    let color = unlit(&mut engine, [1.0, 0.5, 0.0]);
    let quad = quad(&mut engine);
    engine
        .add_node("quad", None, Some(quad), Some(color), &STILL, true)
        .unwrap();
    let blur = |engine: &mut TriaEngine, on: f64| {
        engine.set_post_process("motionBlurEnabled", &[on]).unwrap();
    };
    blur(&mut engine, 1.0);
    engine.render_cpu().unwrap();
    blur(&mut engine, 0.0);
    engine
        .set_camera(1.0, 0.5, 4.0, 0.0, 0.0, 0.0, 0.9, 0.1, 100.0)
        .unwrap();
    for _ in 0..3 {
        engine.render_cpu().unwrap();
    }
    blur(&mut engine, 1.0);
    let first = engine.render_cpu().unwrap();
    assert_eq!(first, engine.render_cpu().unwrap());
}

#[test]
fn even_light_survives_a_scene_file() {
    let mut engine = engine();
    let clay = engine
        .set_material(None, "baseColor", &[1.0, 1.0, 1.0, 1.0])
        .unwrap();
    let quad = quad(&mut engine);
    engine
        .add_node("quad", None, Some(quad), Some(clay), &STILL, true)
        .unwrap();
    let plain = engine.export_scene_json().unwrap();
    assert!(!plain.contains("ambient"));
    engine.set_ambient(1.5, 0.2, 0.0).unwrap();
    let before = engine.render_cpu().unwrap();
    let json = engine.export_scene_json().unwrap();
    let mut other = TriaEngine::new(64, 64).unwrap();
    other.import_scene_json(&json).unwrap();
    assert_eq!(before, other.render_cpu().unwrap());
    other.import_scene_json(&plain).unwrap();
    assert_ne!(before, other.render_cpu().unwrap());
}

#[test]
fn web_physics_joints_release_removed_bodies_without_retargeting() {
    let mut e = engine();
    let node = |e: &mut TriaEngine, x: f32| {
        e.add_node("ball", None, None, None, &at([x, 2., 0.]), true)
            .unwrap()
    };
    let fixed = node(&mut e, 0.);
    let bob = node(&mut e, 1.);
    let a = e.add_physics_sphere(fixed, 0.1, 0.).unwrap();
    let b = e.add_physics_sphere(bob, 0.1, 1.).unwrap();
    let j = e
        .join_physics_distance(a, b, &[0., 2., 0.], &[1., 2., 0.])
        .unwrap();
    for _ in 0..180 {
        e.step_physics(1. / 60.).unwrap();
    }
    let p = e.node_values(bob).unwrap();
    assert!((p[0].hypot(p[1] - 2.) - 1.).abs() < 0.025, "{p:?}");
    e.remove_node(fixed).unwrap();
    let replacement = node(&mut e, 10.);
    let c = e.add_physics_sphere(replacement, 0.2, 1.).unwrap();
    assert_ne!(a, c);
    assert!(e.join_physics_ball(a, b, &[0.; 3]).is_err());
    assert!(e.remove_physics_joint(j).is_err());
    assert!(e.join_physics_hinge(b, c, &[0.; 3], &[0.; 3]).is_err());
    let hinge = e.join_physics_hinge(b, c, &[0.; 3], &[0., 0., 1.]).unwrap();
    e.remove_physics_joint(hinge).unwrap();
    let new_joint = e.join_physics_ball(b, c, &[0.; 3]).unwrap();
    e.import_scene_json(r#"{"nodes":[]}"#).unwrap();
    assert!(e.remove_physics_joint(new_joint).is_err());
    assert_ne!(e.add_physics_ground(0.).unwrap(), a);
}

#[test]
fn web_physics_triangle_collider_keeps_geometry_snapshot() {
    let mut e = engine();
    let geom = quad(&mut e);
    let h = 0.5_f32.sqrt();
    assert!(e.add_physics_mesh(geom, &[0.; 3], &[0.; 4]).is_err());
    assert!(
        e.add_physics_mesh(geom, &[0.; 2], &[0., 0., 0., 1.])
            .is_err()
    );
    let floor = e
        .add_physics_mesh(geom, &[0., 1., 0.], &[-h, 0., 0., h])
        .unwrap();
    e.remove_geometry(geom).unwrap();
    let node = e
        .add_node("ball", None, None, None, &at([0., 3., 0.]), true)
        .unwrap();
    let body = e.add_physics_sphere(node, 0.25, 1.).unwrap();
    assert_ne!(floor, body);
    for _ in 0..240 {
        assert_eq!(e.step_physics(1. / 60.).unwrap(), 2);
    }
    let y = e.node_values(node).unwrap()[1];
    assert!((y - 1.25).abs() < 0.02, "{y}");
}

#[test]
fn physics_raycast_maps_live_handles_and_ignores_retired_bodies() {
    let mut e = engine();
    let node = |e: &mut TriaEngine| {
        e.add_node("capsule", None, None, None, &at([0., 2., 0.]), true)
            .unwrap()
    };
    let old = node(&mut e);
    let dead = e.add_physics_capsule(old, 0.25, 0.5, 0.).unwrap();
    let cast = |e: &TriaEngine| {
        e.raycast_physics(&[0., 5., 0.], &[0., -2., 0.], 10.)
            .unwrap()
    };
    let before = cast(&e);
    assert_eq!(before[0], f64::from(dead));
    assert!((before[1] - 2.25).abs() < 1e-5);
    e.remove_node(old).unwrap();
    assert!(cast(&e).is_empty());
    // A retired slot is an internal sensor: even a ray aimed directly at it cannot hit it.
    assert!(
        e.raycast_physics(&[1e9, 1e9, 1e9], &[0., 1., 0.], 100.)
            .unwrap()
            .is_empty()
    );
    let ground = e.add_physics_ground(0.).unwrap();
    let live = node(&mut e);
    let body = e.add_physics_capsule(live, 0.25, 0.5, 1.).unwrap();
    assert_ne!(dead, body);
    assert_eq!(cast(&e)[0], f64::from(body));
    assert!(
        e.raycast_physics(&[0., 5., 0.], &[0., -1., 0.], 2.)
            .unwrap()
            .is_empty()
    );
    for _ in 0..180 {
        e.step_physics(1. / 60.).unwrap();
    }
    let values = cast(&e);
    assert_eq!(values[0], f64::from(body));
    assert!((values[1] - 3.5).abs() < 0.04, "{values:?}");
    assert!((values[3] - 1.5).abs() < 0.04, "{values:?}");
    assert!((values[6] - 1.).abs() < 1e-5, "{values:?}");
    e.remove_node(live).unwrap();
    assert_eq!(cast(&e)[0], f64::from(ground));
    e.import_scene_json(r#"{"nodes":[]}"#).unwrap();
    assert!(cast(&e).is_empty());
    let new_ground = e.add_physics_ground(0.).unwrap();
    assert_ne!(ground, new_ground);
    assert_eq!(cast(&e)[0], f64::from(new_ground));
    assert!(e.raycast_physics(&[0.; 3], &[0.; 3], 10.).is_err());
    assert!(
        e.raycast_physics(&[f32::NAN, 0., 0.], &[0., 1., 0.], 10.)
            .is_err()
    );
    assert!(
        e.raycast_physics(&[0.; 3], &[0., 1., 0.], f32::INFINITY)
            .is_err()
    );
}

#[test]
fn scene_replacement_does_not_recycle_shader_ids() {
    let mut e = engine();
    let old = e.compile_shader_preset("toon", &[]).unwrap();
    e.import_scene_json(r#"{"nodes":[]}"#).unwrap();
    assert!(e.get_shader_wgsl(old).is_none());
    let new = e.compile_shader_preset("water", &[]).unwrap();
    assert_ne!(old, new);
    assert!(e.get_shader_wgsl(new).is_some());
    assert!(e.get_shader_wgsl(old).is_none());
    assert!(
        e.set_material(None, "shadingModel", &[7.0, f64::from(old)])
            .is_err()
    );
    assert!(
        e.set_material(None, "shadingModel", &[7.0, f64::from(new)])
            .is_ok()
    );
}

#[test]
fn retiring_a_selected_node_forgets_its_selection_not_other_nodes() {
    let mut e = engine();
    let parent = e
        .add_node("parent", None, None, None, &STILL, true)
        .unwrap();
    let child = e
        .add_node("child", Some(parent), None, None, &STILL, true)
        .unwrap();
    e.set_node_selected(parent, true).unwrap();
    e.set_node_selected(child, true).unwrap();
    let parent_native = *e.nodes.get(parent).unwrap();
    e.stage.detach(parent_native);
    assert!(
        e.stage.is_node_selected(parent_native),
        "selection of live node is independent of its mesh"
    );
    e.remove_node(child).unwrap();
    assert_eq!(
        e.stage.selected_nodes().collect::<Vec<_>>(),
        [parent_native]
    );
    e.remove_node(parent).unwrap();
    assert_eq!(e.stage.selected_nodes().count(), 0);
}

#[test]
fn physics_syncs_ancestor_before_descendant_even_across_unbound_groups() {
    for child_first in [true, false] {
        let mut e = engine();
        let parent = e
            .add_node("parent", None, None, None, &at([0.0, 6.0, 0.0]), true)
            .unwrap();
        let middle = e
            .add_node("middle", Some(parent), None, None, &STILL, true)
            .unwrap();
        let child = e
            .add_node(
                "child",
                Some(middle),
                None,
                None,
                &at([5.0, 0.0, 0.0]),
                true,
            )
            .unwrap();
        let body = if child_first {
            let body = e.add_physics_capsule(child, 0.5, 0.5, 0.0).unwrap();
            e.add_physics_sphere(parent, 0.5, 1.0).unwrap();
            body
        } else {
            e.add_physics_sphere(parent, 0.5, 1.0).unwrap();
            e.add_physics_capsule(child, 0.5, 0.5, 0.0).unwrap()
        };
        for _ in 0..4 {
            e.step_physics(0.1).unwrap();
            let hit = e
                .raycast_physics(&[5.0, 10.0, 0.0], &[0.0, -1.0, 0.0], 10.0)
                .unwrap();
            assert_eq!(hit[0], f64::from(body));
            let node = e.node_world(child).unwrap();
            assert!((f64::from(node[13]) - (hit[3] - 1.0)).abs() < 1e-5);
            assert!(e.node_world(parent).unwrap()[13] < 6.0);
        }
    }
}

#[test]
fn physics_syncs_position_through_invertible_shear_and_retains_local_rotation() {
    for initially_parented in [true, false] {
        let mut e = engine();
        let mut non_uniform = STILL;
        non_uniform[7] = 2.0;
        let scaled = e
            .add_node("scaled", None, None, None, &non_uniform, true)
            .unwrap();
        let rotated = e
            .add_node("rotated", Some(scaled), None, None, &STILL, true)
            .unwrap();
        let turn = e.euler_rotation(0., 0., FRAC_PI_2 * 0.5, "XYZ").unwrap();
        e.set_node_rotation(rotated, turn[0], turn[1], turn[2], turn[3])
            .unwrap();
        let parent = Mat4::from_cols(e.node_world(rotated).unwrap().try_into().unwrap());
        assert!(parent.inverse().is_some());
        assert!(
            Transform::from_matrix(parent).is_none(),
            "genuine affine shear"
        );

        let mut trs = at([0., 2., 0.]);
        let local_turn = e.euler_rotation(0.2, 0.1, 0.3, "XYZ").unwrap();
        trs[3..7].copy_from_slice(&local_turn);
        trs[7..].fill(0.1);
        let node = e
            .add_node(
                "ball",
                initially_parented.then_some(rotated),
                None,
                None,
                &trs,
                true,
            )
            .unwrap();
        let body = e.add_physics_sphere(node, 0.1, 1.).unwrap();
        let native = *e.body_ids.get(body).unwrap();
        let initial = e.physics.body(native).unwrap().position;
        let local = e.node_values(node).unwrap();
        if !initially_parented {
            e.set_node_parent(node, Some(rotated), false).unwrap();
        }
        e.physics.body_mut(native).unwrap().rotation = Quat::from_axis_angle(Vec3::Y, 0.7).unwrap();
        assert_eq!(e.step_physics(0.1).unwrap(), 1);
        let current = e.physics.body(native).unwrap().position;
        assert!(current.y < initial.y - 0.01);
        let world = e.node_world(node).unwrap();
        let position = Vec3::new(world[12], world[13], world[14]);
        assert!(
            (position - current).length() < 1e-5,
            "visible center must match collider"
        );
        assert_eq!(
            e.node_values(node).unwrap()[3..],
            local[3..],
            "no arbitrary shear rotation or scale"
        );
        let hit = e
            .raycast_physics(&[current.x, current.y + 2., current.z], &[0., -1., 0.], 5.)
            .unwrap();
        assert_eq!(hit[0], f64::from(body));
        assert!((f64::from(position.y) - (hit[3] - 0.1)).abs() < 1e-5);

        // Reparent to an ordinary uniform-scale TRS and confirm the previous
        // position *and rotation* mapping resumes for the same live body.
        let mut uniform = STILL;
        uniform[7..].fill(2.0);
        uniform[3..7].copy_from_slice(&turn);
        let pure = e
            .add_node("pure", None, None, None, &uniform, true)
            .unwrap();
        e.set_node_parent(node, Some(pure), false).unwrap();
        assert_eq!(e.step_physics(0.1).unwrap(), 1);
        let current = e.physics.body(native).unwrap();
        let world = Transform::from_matrix(Mat4::from_cols(
            e.node_world(node).unwrap().try_into().unwrap(),
        ))
        .unwrap();
        assert!((world.translation() - current.position).length() < 1e-5);
        assert!((world.rotation().dot(current.rotation).abs() - 1.).abs() < 1e-5);
        let previous_y = current.position.y;

        // Once inverse mapping is impossible, preserve the existing local pose.
        e.set_node_scale(pure, 0., 2., 2.).unwrap();
        let singular = e.node_values(node).unwrap();
        assert_eq!(e.step_physics(0.1).unwrap(), 1);
        assert!(e.physics.body(native).unwrap().position.y < previous_y);
        assert_eq!(e.node_values(node).unwrap(), singular);
    }
}

#[test]
fn departing_support_wakes_and_syncs_load_through_sheared_ancestor_in_both_orders() {
    const DT: f32 = 1. / 60.;
    for load_first in [false, true] {
        let mut e = engine();
        let support_position = Vec3::new(0., -0.5, 0.);
        let support = e
            .add_node(
                "support",
                None,
                None,
                None,
                &at(support_position.to_array()),
                true,
            )
            .unwrap();
        let mut non_uniform = STILL;
        non_uniform[7] = 2.;
        let scaled = e
            .add_node("scaled", Some(support), None, None, &non_uniform, true)
            .unwrap();
        let rotated = e
            .add_node("rotated", Some(scaled), None, None, &STILL, true)
            .unwrap();
        let turn = e.euler_rotation(0., 0., FRAC_PI_2 * 0.5, "XYZ").unwrap();
        e.set_node_rotation(rotated, turn[0], turn[1], turn[2], turn[3])
            .unwrap();
        let parent = Mat4::from_cols(e.node_world(rotated).unwrap().try_into().unwrap());
        assert!(
            Transform::from_matrix(parent).is_none(),
            "genuine affine shear"
        );
        let local_center = parent
            .inverse()
            .unwrap()
            .transform_point(Vec3::Y * 0.5)
            .unwrap();
        let mut local = at(local_center.to_array());
        let local_turn = e.euler_rotation(0.2, 0.1, 0.3, "XYZ").unwrap();
        local[3..7].copy_from_slice(&local_turn);
        local[7..].fill(0.5);
        let mesh = e.primitive_geometry("sphere").unwrap();
        let material = unlit(&mut e, [1., 1., 1.]);
        let load = e
            .add_node(
                "load",
                Some(rotated),
                Some(mesh),
                Some(material),
                &local,
                true,
            )
            .unwrap();
        let local_rotation_scale = e.node_values(load).unwrap()[3..].to_vec();

        let (support_id, load_id) = if load_first {
            let load_id = e.add_physics_sphere(load, 0.5, 1.).unwrap();
            (
                e.add_physics_box(support, 2., 0.5, 2., 0.).unwrap(),
                load_id,
            )
        } else {
            let support_id = e.add_physics_box(support, 2., 0.5, 2., 0.).unwrap();
            (support_id, e.add_physics_sphere(load, 0.5, 1.).unwrap())
        };
        let support_body = *e.body_ids.get(support_id).unwrap();
        let load_body = *e.body_ids.get(load_id).unwrap();

        // Private native test setup only: the Web API exposes static/dynamic
        // bodies, not a kinematic velocity setter. Keep both public IDs and
        // scene links while making the support a native scripted collider.
        let deck = e.physics.body_mut(support_body).unwrap();
        *deck = tria::physics::RigidBody::kinematic_box(support_position, Vec3::new(2., 0.5, 2.));
        deck.material.restitution = 0.;
        deck.material.friction = 0.;
        let ball = e.physics.body_mut(load_body).unwrap();
        ball.material.restitution = 0.;
        ball.material.friction = 0.;
        assert!((ball.position - Vec3::Y * 0.5).length() < 1e-5);

        let assert_synced = |e: &TriaEngine| {
            let support_world = e.node_world(support).unwrap();
            let load_world = e.node_world(load).unwrap();
            let deck_position = e.physics.body(support_body).unwrap().position;
            let ball_position = e.physics.body(load_body).unwrap().position;
            let node_position = Vec3::new(load_world[12], load_world[13], load_world[14]);
            assert!(
                (Vec3::new(support_world[12], support_world[13], support_world[14])
                    - deck_position)
                    .length()
                    < 1e-5
            );
            assert!(
                (node_position - ball_position).length() < 1e-5,
                "support ancestor must sync before sheared load"
            );
            assert_eq!(
                &e.node_values(load).unwrap()[3..],
                local_rotation_scale.as_slice()
            );
            let ray = e
                .raycast_physics(
                    &[ball_position.x, ball_position.y + 2., ball_position.z],
                    &[0., -1., 0.],
                    5.,
                )
                .unwrap();
            assert_eq!(ray[0], f64::from(load_id), "stable public load ID");
            assert!((f64::from(node_position.y) - (ray[3] - 0.5)).abs() < 1e-5);
        };
        for _ in 0..360 {
            assert_eq!(e.step_physics(DT).unwrap(), 2);
        }
        let resting = *e.physics.body(load_body).unwrap();
        assert!(resting.is_sleeping);
        assert_synced(&e);
        // The departing support's first step opens a gap; the old-pose
        // prewake must activate the load before integration.
        let penetration = 0.5 - resting.position.y;
        assert!(penetration > 0. && penetration < 2. * DT);
        e.physics.body_mut(support_body).unwrap().velocity = -Vec3::Y * 2.;
        let mut explicitly_woken = e.physics.clone();
        explicitly_woken.body_mut(load_body).unwrap().wake();
        for step in 0..60 {
            assert_eq!(e.step_physics(DT).unwrap(), 2);
            explicitly_woken.step(DT);
            if step == 0 {
                let current = e.physics.body(load_body).unwrap();
                assert!(!current.is_sleeping);
                assert!(current.position.y < resting.position.y);
            }
            assert_eq!(e.physics.bodies(), explicitly_woken.bodies());
            assert_eq!(e.physics.last_contacts(), explicitly_woken.last_contacts());
            assert_synced(&e);
        }
        assert!(e.physics.body(load_body).unwrap().position.y < resting.position.y - 1.9);
    }
}

#[cfg(feature = "assets")]
#[test]
fn detached_skin_does_not_reuse_palette_of_removed_model() {
    let mut e = engine();
    let ribbon = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let a = e.load_glb(ribbon, "first", true).unwrap();
    let root = e.model_root(a).unwrap();
    let cloth = e.find_nodes(Some("Ribbon".into()), Some(root)).unwrap()[0];
    e.set_node_parent(cloth, None, true).unwrap();
    e.remove_node(root).unwrap();
    let cloth_native = *e.nodes.get(cloth).unwrap();
    assert!(
        e.stage
            .node_bindings(cloth_native)
            .iter()
            .all(|part| part.skin_index.is_none())
    );
    assert!(e.stage.skin_palettes.is_empty());
    let b = e.load_glb(ribbon, "second", true).unwrap();
    let before = e.world_bounds(Some(cloth)).unwrap();
    e.play_clip(b, 0, "once", 0.0, 1.0, 0.0).unwrap();
    assert_eq!(e.world_bounds(Some(cloth)).unwrap(), before);
}

#[cfg(feature = "assets")]
#[test]
fn imported_suns_restore_only_live_owners_and_never_override_explicit_sun() {
    let json = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_lights_punctual"],
      "extensions":{"KHR_lights_punctual":{"lights":[{"type":"directional"}]}},
      "nodes":[{"name":"light","extensions":{"KHR_lights_punctual":{"light":0}}}],
      "scenes":[{"nodes":[0]}],"scene":0}"#;
    let mut e = engine();
    e.clear_sun();
    let first = e.gltf_from(json, "first", true, |_| None).unwrap();
    let first_root = e.model_root(first).unwrap();
    let second = e.gltf_from(json, "second", true, |_| None).unwrap();
    let second_root = e.model_root(second).unwrap();
    e.set_node_rotation(second_root, 0., 1., 0., 0.).unwrap();
    e.move_lights().unwrap();
    assert_eq!(e.stage.lights.sun.unwrap().direction, -Vec3::Z);
    e.remove_node(second_root).unwrap();
    assert_eq!(e.stage.lights.sun.unwrap().direction, Vec3::Z);
    e.remove_node(first_root).unwrap();
    assert!(e.stage.lights.sun.is_none());

    let third = e.gltf_from(json, "third", true, |_| None).unwrap();
    e.set_sun(1., 0., 0., 1., 1., 1.).unwrap();
    e.remove_node(e.model_root(third).unwrap()).unwrap();
    assert_eq!(e.stage.lights.sun.unwrap().direction, Vec3::X);
}

#[test]
fn web_pixel_pick_maps_styled_geometry_to_live_nodes_without_rendering() {
    let mut e = engine();
    let geom = e
        .create_geometry(
            vec![-1., 0., 0., 1., 0., 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            Some("lines".into()),
        )
        .unwrap();
    let material = e
        .set_material(None, "unlit,line", &[1., 8., 0., 0., 0., 0.])
        .unwrap();
    let node = e
        .add_node("line", None, Some(geom), Some(material), &STILL, true)
        .unwrap();
    let hit = e.pick_pixel(32, 32).unwrap();
    assert_eq!(hit.len(), 9);
    assert_eq!(hit[0], f64::from(node));
    assert_eq!(hit[1], 1., "flat triangle");
    assert!((0.0..1.0).contains(&hit[3]));
    let projection = e
        .project_point(hit[4] as f32, hit[5] as f32, hit[6] as f32)
        .unwrap();
    assert!((projection[0] - 32.5).abs() < 1e-3);
    assert!((projection[1] - 32.5).abs() < 1e-3);
    assert!(
        e.pick_ndc(0., 0.).unwrap().is_empty(),
        "legacy ray query unchanged"
    );
    assert!(e.pick_pixel(32, 15).unwrap().is_empty());
    assert!(e.pick_pixel(64, 32).unwrap().is_empty());
    assert_eq!(e.frame_count, 0);
    assert!(e.export_png().is_err(), "query is not a CPU render");

    let quad = quad(&mut e);
    let material = unlit(&mut e, [0., 1., 0.]);
    let front = e
        .add_node(
            "triangle",
            None,
            Some(quad),
            Some(material),
            &at([0., 0., 1.]),
            true,
        )
        .unwrap();
    let front_hit = e.pick_pixel(32, 32).unwrap();
    assert_eq!(front_hit[0], f64::from(front));
    assert_eq!(front_hit[1], 0.);
    assert!(front_hit[3] < hit[3]);
    e.set_node_visible(front, false).unwrap();
    assert_eq!(e.pick_pixel(32, 32).unwrap()[0], f64::from(node));
    e.remove_node(node).unwrap();
    assert!(e.pick_pixel(32, 32).unwrap().is_empty());
}

#[test]
fn nearest_texture_filter_keeps_default_abi_and_persists_through_shared_updates() {
    use tria::render::{AddressMode, ColorSpace, TextureFilter};
    let mut e = engine();
    let pixels = vec![255, 0, 0, 255, 0, 0, 255, 255];
    let linear = e
        .create_texture(2, 1, pixels.clone(), "srgb", "clamp", "mirror")
        .unwrap();
    let nearest = e
        .create_texture_with_filter(2, 1, pixels.clone(), "srgb", "clamp", "mirror", "nearest")
        .unwrap();
    assert_eq!(
        e.textures.get(linear).unwrap().filter(),
        TextureFilter::Linear
    );
    assert_eq!(
        e.textures.get(nearest).unwrap().filter(),
        TextureFilter::Nearest
    );
    let count = e.textures.len();
    assert!(
        e.create_texture_with_filter(2, 1, pixels, "srgb", "clamp", "mirror", "wrong")
            .is_err()
    );
    assert_eq!(e.textures.len(), count);
    let a = e
        .set_material(None, "unlit,texture", &[1., f64::from(nearest)])
        .unwrap();
    let b = e
        .set_material(None, "unlit,texture", &[1., f64::from(nearest)])
        .unwrap();
    let geom = e
        .create_geometry(
            vec![-1., -1., 0., 1., -1., 0., 0., 1., 0.],
            None,
            None,
            Some(vec![0.5, 0.5, 0.5, 0.5, 0.5, 0.5]),
            None,
            None,
            None,
            None,
        )
        .unwrap();
    e.add_node("probe", None, Some(geom), Some(a), &STILL, true)
        .unwrap();
    assert_eq!(center(&mut e), [0, 0, 255]);
    e.set_material(Some(a), "texture", &[f64::from(linear)])
        .unwrap();
    assert_eq!(center(&mut e), [188, 0, 188]);
    e.set_material(Some(a), "texture", &[f64::from(nearest)])
        .unwrap();
    e.update_texture(
        nearest,
        3,
        1,
        vec![255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255],
    )
    .unwrap();
    let tex = e.textures.get(nearest).unwrap();
    assert_eq!(tex.filter(), TextureFilter::Nearest);
    assert_eq!(tex.color_space(), ColorSpace::Srgb);
    assert_eq!(
        tex.address_modes(),
        [AddressMode::ClampToEdge, AddressMode::MirrorRepeat]
    );
    for id in [a, b] {
        let material = e
            .stage
            .materials
            .get(*e.materials.get(id).unwrap())
            .unwrap();
        assert!(Arc::ptr_eq(material.texture.as_ref().unwrap(), tex));
    }
    assert_eq!(center(&mut e), [0, 255, 0]);
    assert_eq!(e.texture_users(nearest).unwrap(), 2);
    assert!(e.remove_texture(nearest).is_err());
}

#[cfg(feature = "assets")]
#[test]
fn viewport_query_deforms_current_model_pose_without_baking_it_twice() {
    let mut e = engine();
    let ribbon = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let model = e.load_glb(ribbon, "ribbon", true).unwrap();
    let root = e.model_root(model).unwrap();
    let cloth = e.find_nodes(Some("Ribbon".into()), Some(root)).unwrap()[0];
    let material = e.node_materials(cloth).unwrap()[0];
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_material(
        Some(material),
        "unlit,baseColor,texture",
        &[1., 0., 0., 1., 1., -1.],
    )
    .unwrap();
    let before = e.render_cpu().unwrap();
    e.play_clip(model, 0, "once", 0., 1., 0.).unwrap();
    let after = e.render_cpu().unwrap();
    let blue = |pixels: &[u8], x: usize, y: usize| {
        pixels[(y * 64 + x) * 4..(y * 64 + x) * 4 + 3] == [0, 0, 255]
    };
    let (x, y) = (1..63)
        .flat_map(|y| (1..63).map(move |x| (x, y)))
        .find(|&(x, y)| {
            !blue(&before, x, y)
                && (-1..=1).all(|dy| {
                    (-1..=1).all(|dx| {
                        blue(
                            &after,
                            (x as isize + dx) as usize,
                            (y as isize + dy) as usize,
                        )
                    })
                })
        })
        .expect("ribbon animation reveals a new interior pixel");
    let hit = e.pick_pixel(x as u32, y as u32).unwrap();
    assert_eq!(hit[0], f64::from(cloth));
    assert_eq!(hit[1], 0.);
    e.stop_clips(model, 0.).unwrap();
    assert!(e.pick_pixel(x as u32, y as u32).unwrap().is_empty());
}

#[test]
fn explicit_camera_up_and_screen_ray_preserve_scene_and_physics_handles() {
    let mut e = engine();
    let floor = e.add_physics_ground(0.0).unwrap();
    let geometry = e.primitive_geometry("box").unwrap();
    let material = unlit(&mut e, [0., 1., 0.]);
    let node = e
        .add_node(
            "map object",
            None,
            Some(geometry),
            Some(material),
            &STILL,
            true,
        )
        .unwrap();
    e.set_camera_with_up(&[0., 4., 0.], &[0.; 3], &[0., 0., -1.], 0.9, 0.1, 50.)
        .unwrap();
    assert_eq!(e.camera_values().len(), 9, "legacy packed camera state");
    assert_eq!(e.camera_up(), [0., 0., -1.]);
    let ray = e.camera_ray(0., 0.).unwrap();
    assert!((ray[1] - 3.9).abs() < 1e-5);
    assert!((Vec3::new(ray[3], ray[4], ray[5]) + Vec3::Y).length() < 1e-6);
    let world = [0.75, 0., -0.75];
    let screen = e.project_point(world[0], world[1], world[2]).unwrap();
    let ray = e
        .camera_ray(screen[0] / 32. - 1., 1. - screen[1] / 32.)
        .unwrap();
    let hit = e.raycast_physics(&ray[..3], &ray[3..], 10.).unwrap();
    assert_eq!(hit[0], f64::from(floor));
    for (actual, expected) in hit[2..5].iter().zip(world) {
        assert!((*actual - f64::from(expected)).abs() < 1e-4);
    }
    assert_eq!(e.pick_ndc(0., 0.).unwrap()[0], f64::from(node));
    let camera = e.camera;
    for up in [
        &[0., 0., 0.][..],
        &[0., 1., 0.],
        &[f32::NAN, 0., 1.],
        &[0., 1.],
    ] {
        assert!(
            e.set_camera_with_up(&[0., 4., 0.], &[0.; 3], up, 0.9, 0.1, 50.)
                .is_err()
        );
        assert_eq!(e.camera, camera);
    }
    assert!(e.camera_ray(f32::NAN, 0.).is_err());
    assert!(e.camera_ray(2., 0.).is_ok(), "off-screen dragging ray");
    e.resize(128, 96).unwrap();
    assert_eq!(e.camera_up(), [0., 0., -1.]);
    assert!(e.fit_camera(Some(node), 1.1).unwrap());
    assert_eq!(e.camera_up(), [0., 0., -1.]);
    // Legacy raw setter still has its original Y-up semantics.
    e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 50.).unwrap();
    assert_eq!(e.camera_up(), [0., 1., 0.]);
    assert_eq!(e.find_nodes(None, None).unwrap(), [node]);
    assert_eq!(
        e.raycast_physics(&[0., 4., 0.], &[0., -1., 0.], 10.)
            .unwrap()[0],
        f64::from(floor)
    );
}

#[test]
fn incompatible_camera_orbit_changes_are_atomic_and_import_disables_native_controls() {
    let mut e = engine();
    let start = |e: &mut TriaEngine| e.start_controls(0., 0., false, 0.1, 100., -PI, PI);
    start(&mut e).unwrap();
    let old = e.camera;
    assert!(
        e.set_camera_with_up(&[0., 0., 4.], &[0.; 3], &[1., 0., 0.], 0.9, 0.1, 50.)
            .is_err()
    );
    assert_eq!(e.camera, old);
    assert!(e.camera_controls_active());
    e.rotate_controls(16., 0., 64.).unwrap();
    e.update(0.016).unwrap();
    assert!(
        (e.camera.eye() + Vec3::X * 4.).length() < 1e-4,
        "old orbit still works"
    );
    let normal = e.export_scene_json().unwrap();
    e.import_scene_json(&normal).unwrap();
    assert!(e.camera_controls_active(), "compatible import keeps orbit");
    let rolled = r#"{"nodes":[],"camera":{"eye":[0,0,4],"target":[0,0,0],"up":[1,0,0]}}"#;
    e.import_scene_json(rolled).unwrap();
    assert!(!e.camera_controls_active());
    assert_eq!(e.camera_up(), [1., 0., 0.]);
    let old = e.camera;
    assert!(start(&mut e).is_err());
    assert!(!e.camera_controls_active());
    assert!(!e.update(0.).unwrap());
    assert_eq!(e.camera, old);
    e.set_camera_with_up(&[0., 4., 0.], &[0.; 3], &[0., 0., -1.], 0.9, 0.1, 50.)
        .unwrap();
    assert!(start(&mut e).is_err());
    assert!(!e.camera_controls_active());
    assert_eq!(e.camera_up(), [0., 0., -1.]);
}

#[test]
fn packed_trs_preserves_authored_components_and_is_atomic() {
    let mut e = engine();
    let parent = e
        .add_node("parent", None, None, None, &STILL, true)
        .unwrap();
    let child = e
        .add_node("child", Some(parent), None, None, &STILL, true)
        .unwrap();
    let other = e.add_node("other", None, None, None, &STILL, true).unwrap();
    let mut p = at([2., 0., 0.]);
    let mut c = at([3., 0., 0.]);
    c[6] = 2.0; // retain the same authored quaternion as set_node_transform
    c[7..].copy_from_slice(&[1., 0., -2.]);
    let mut b = at([7., 1., 0.]);
    b[7..].copy_from_slice(&[1., -2., 1.]);
    let records = [p, c, b].concat();
    assert_eq!(
        e.update_transforms_batch(&[parent, child, other], &records)
            .unwrap(),
        3
    );
    assert_eq!(e.node_values(parent).unwrap(), p);
    assert_eq!(e.node_values(child).unwrap(), c);
    assert_eq!(e.node_values(other).unwrap(), b);
    assert_eq!(&e.node_world(child).unwrap()[12..15], &[5., 0., 0.]);

    // A failed later record must not modify any preceding record.
    let mut next = at([99., 0., 0.]);
    let mut invalid = b;
    invalid[3..7].fill(0.);
    let bad = [next, invalid].concat();
    let error = e
        .update_transforms_batch(&[parent, other], &bad)
        .unwrap_err()
        .0;
    assert!(
        error.contains("transforms[1]") && error.contains("rotation"),
        "{error}"
    );
    assert_eq!(e.node_values(parent).unwrap(), p);
    assert_eq!(e.node_values(other).unwrap(), b);
    for invalid_number in [f32::NAN, f32::INFINITY] {
        invalid = b;
        invalid[7] = invalid_number;
        assert!(
            e.update_transforms_batch(&[parent, other], &[next, invalid].concat())
                .is_err()
        );
        assert_eq!(e.node_values(parent).unwrap(), p);
        assert_eq!(e.node_values(other).unwrap(), b);
    }
    assert!(
        e.update_transforms_batch(&[parent, u32::MAX], &[next, b].concat())
            .is_err()
    );
    assert_eq!(e.node_values(parent).unwrap(), p);
    assert!(e.update_transforms_batch(&[parent], &next[..9]).is_err());
    assert!(e.update_transforms_batch(&[], &[0.]).is_err());
    assert_eq!(e.node_values(parent).unwrap(), p);
    assert_eq!(e.update_transforms_batch(&[], &[]).unwrap(), 0);

    // The old matrix path still rejects a singular matrix, without changing the scene.
    let matrix = e.node_world(child).unwrap();
    assert!(e.update_instances_batch(&[child], &matrix).is_err());
    assert_eq!(e.node_values(child).unwrap(), c);
    // Repeated id semantics are deterministic and count records in both paths.
    p[0] = 5.;
    next[0] = 10.;
    assert_eq!(
        e.update_transforms_batch(&[parent, parent], &[p, next].concat())
            .unwrap(),
        2
    );
    assert_eq!(e.node_values(parent).unwrap(), next);
    let first = Mat4::from_translation(Vec3::new(11., 0., 0.)).elements;
    let last = Mat4::from_translation(Vec3::new(12., 0., 0.)).elements;
    assert_eq!(
        e.update_instances_batch(&[parent, parent], &[first, last].concat())
            .unwrap(),
        2
    );
    assert_eq!(e.node_values(parent).unwrap()[0], 12.);
    e.import_scene_json(r#"{"nodes":[]}"#).unwrap();
    assert!(e.update_transforms_batch(&[parent], &next).is_err());
}

#[cfg(feature = "assets")]
fn overflowing_morph_gltf() -> (&'static str, Vec<u8>) {
    // Finite authored cubic tangents exceed the representable range at t=8,
    // while the independent translation channel is perfectly valid.
    let values: [f32; 32] = [
        -0.5, -0.5, 0., 0.5, -0.5, 0., 0., 0.5, 0., 0., 0., 1., 0., 0., 1., 0., 0., 1., 0., 16.,
        0., 0., 0., 0., 1., 0., 0., 0., 3e38, -3e38, 0., 0.,
    ];
    let json = r#"{
      "asset":{"version":"2.0"},
      "buffers":[{"uri":"anim.bin","byteLength":128}],
      "bufferViews":[
        {"buffer":0,"byteOffset":0,"byteLength":36},
        {"buffer":0,"byteOffset":36,"byteLength":36},
        {"buffer":0,"byteOffset":72,"byteLength":8},
        {"buffer":0,"byteOffset":80,"byteLength":24},
        {"buffer":0,"byteOffset":104,"byteLength":24}],
      "accessors":[
        {"bufferView":0,"type":"VEC3","componentType":5126,"count":3,"min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},
        {"bufferView":1,"type":"VEC3","componentType":5126,"count":3,"min":[0,0,1],"max":[0,0,1]},
        {"bufferView":2,"type":"SCALAR","componentType":5126,"count":2,"min":[0],"max":[16]},
        {"bufferView":3,"type":"VEC3","componentType":5126,"count":2},
        {"bufferView":4,"type":"SCALAR","componentType":5126,"count":6}],
      "meshes":[{"weights":[0],"primitives":[{"attributes":{"POSITION":0},"targets":[{"POSITION":1}]}]}],
      "nodes":[{"name":"Morpher","mesh":0}],
      "scenes":[{"nodes":[0]}],"scene":0,
      "animations":[{"name":"Overflow morph",
        "samplers":[{"input":2,"output":3,"interpolation":"LINEAR"},{"input":2,"output":4,"interpolation":"CUBICSPLINE"}],
        "channels":[{"sampler":0,"target":{"node":0,"path":"translation"}},{"sampler":1,"target":{"node":0,"path":"weights"}}]}]
    }"#;
    (
        json,
        values.into_iter().flat_map(f32::to_le_bytes).collect(),
    )
}

#[cfg(feature = "assets")]
#[test]
fn model_animation_clock_maps_f64_before_sampling() {
    let mut e = engine();
    let ribbon = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let id = e.load_glb(ribbon, "clock", true).unwrap();
    let lift = e
        .find_nodes(Some("Lift".into()), Some(e.model_root(id).unwrap()))
        .unwrap()[0];
    let height = |e: &TriaEngine| e.node_values(lift).unwrap()[1];
    let check = |e: &TriaEngine, time: f64, y: f32| {
        assert!((e.clip_state(id).unwrap()[1] - time).abs() < 1e-9);
        assert!((height(e) - y).abs() < 1e-5);
    };

    e.play_clip_at(id, 0, "repeat", 0., 16_777_216.25, 0.)
        .unwrap();
    check(&e, 0.25, 0.25);
    assert!(!e.update(0.).unwrap());
    check(&e, 0.25, 0.25);
    e.set_clip_state(id, 1e100, 0.).unwrap();
    check(&e, 0., 0.);
    e.set_clip_state(id, -0.25, 0.).unwrap();
    check(&e, 0.75, 0.75);
    let near_end = 1.0 - 2f64.powi(-30);
    e.set_clip_state(id, near_end, 0.).unwrap();
    check(&e, near_end, 1.);
    e.play_clip_at(id, 0, "pingpong", 0., 16_777_217.25, 0.)
        .unwrap();
    check(&e, 1.25, 0.75);
    e.set_clip_state(id, -0.25, 0.).unwrap();
    check(&e, 1.75, 0.25);
    e.play_clip_at(id, 0, "once", 0., 1e100, 0.).unwrap();
    check(&e, 1., 1.);
    assert!(e.set_clip_state(id, f64::NAN, 0.).is_err());
    check(&e, 1., 1.);
    assert!(
        e.play_clip_at(id, 0, "once", 0., f64::INFINITY, 0.)
            .is_err()
    );
    check(&e, 1., 1.);
    // The old raw f32-start method remains supported.
    e.play_clip(id, 0, "repeat", 0., 0.5, 0.).unwrap();
    check(&e, 0.5, 0.5);
    e.stop_clips(id, 0.).unwrap();

    // A positive subnormal f32 fade must not jump on update(0).
    e.play_clip_at(id, 0, "once", 0., 0.75, 1e-40).unwrap();
    check(&e, 0.75, 0.);
    assert!(e.update(0.).unwrap());
    check(&e, 0.75, 0.);
    assert!(!e.update(1e-6).unwrap());
    check(&e, 0.75, 0.75);
    e.stop_clips(id, 0.).unwrap();

    // A legitimate single-frame animation has no advancing clock, even at
    // extreme finite speed/delta values whose product cannot fit in f32.
    let still = r#"{"asset":{"version":"2.0"},"buffers":[{"uri":"still.bin","byteLength":16}],
      "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":4},{"buffer":0,"byteOffset":4,"byteLength":12}],
      "accessors":[{"bufferView":0,"type":"SCALAR","componentType":5126,"count":1,"min":[0],"max":[0]},
      {"bufferView":1,"type":"VEC3","componentType":5126,"count":1}],
      "nodes":[{"name":"Still"}],"scenes":[{"nodes":[0]}],"scene":0,
      "animations":[{"samplers":[{"input":0,"output":1}],
      "channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}]}"#;
    let bytes: Vec<_> = [0.0_f32, 0., 1., 0.]
        .into_iter()
        .flat_map(f32::to_le_bytes)
        .collect();
    let still = e
        .gltf_from(still, "still", false, |_| Some(bytes.clone()))
        .unwrap();
    let node = e
        .find_nodes(Some("Still".into()), Some(e.model_root(still).unwrap()))
        .unwrap()[0];
    assert_eq!(e.model_durations(still).unwrap(), [0.]);
    e.play_clip_at(still, 0, "repeat", f32::MAX, 1e100, 0.)
        .unwrap();
    assert_eq!(e.clip_state(still).unwrap()[1], 0.);
    assert!(!e.update(f32::MAX).unwrap());
    assert_eq!(e.clip_state(still).unwrap()[1], 0.);
    assert_eq!(e.node_values(node).unwrap()[1], 1.);
}

#[cfg(feature = "assets")]
#[test]
fn failed_animation_samples_leave_actions_and_all_model_poses_unchanged() {
    let mut e = engine();
    let (json, bytes) = overflowing_morph_gltf();
    let bad = e
        .gltf_from(json, "overflow", false, |_| Some(bytes.clone()))
        .unwrap();
    let node = e
        .find_nodes(Some("Morpher".into()), Some(e.model_root(bad).unwrap()))
        .unwrap()[0];
    let native = *e.nodes.get(node).unwrap();
    e.play_clip_at(bad, 0, "once", 0., 0., 0.).unwrap();
    let state = e.clip_state(bad).unwrap();
    let old = e.node_values(node).unwrap();
    let weights = e.stage.node_morph_weights(native).unwrap().to_vec();
    let rendered = e.render_cpu().unwrap();

    let err = e.set_clip_state(bad, 8., 0.).unwrap_err().0;
    assert!(err.contains("morph interpolation overflow"), "{err}");
    assert_eq!(e.clip_state(bad).unwrap(), state);
    assert_eq!(e.node_values(node).unwrap(), old);
    assert_eq!(e.stage.node_morph_weights(native).unwrap(), weights);
    assert_eq!(e.render_cpu().unwrap(), rendered);
    assert!(
        !e.update(0.016).unwrap(),
        "a rejected seek does not poison a paused clip"
    );
    assert!(e.play_clip_at(bad, 0, "once", 0., 8., 0.).is_err());
    assert_eq!(e.clip_state(bad).unwrap(), state);
    assert_eq!(e.node_values(node).unwrap(), old);

    // A fading-in zero-weight clip is dormant. Its invalid sample is rejected
    // only when it would contribute; that tick must not advance the fade.
    e.stop_clips(bad, 0.).unwrap();
    e.play_clip_at(bad, 0, "once", 0., 8., 1.).unwrap();
    assert_eq!(e.node_values(node).unwrap(), old);
    assert!(e.update(0.).unwrap());
    assert!(e.update(0.1).is_err());
    assert_eq!(e.node_values(node).unwrap(), old);
    assert_eq!(e.stage.node_morph_weights(native).unwrap(), weights);
    assert!(
        e.update(0.).unwrap(),
        "failed update left fade weight at zero"
    );
    e.stop_clips(bad, 0.).unwrap();

    let good = e
        .load_glb(
            include_bytes!("../../tria-assets/fixtures/ribbon.glb"),
            "good",
            true,
        )
        .unwrap();
    let lift = e
        .find_nodes(Some("Lift".into()), Some(e.model_root(good).unwrap()))
        .unwrap()[0];
    e.play_clip_at(good, 0, "once", 1., 0., 0.).unwrap();
    e.play_clip_at(bad, 0, "once", 1., 0., 0.).unwrap();
    let before_good = e.clip_state(good).unwrap();
    let before_bad = e.clip_state(bad).unwrap();
    let old_good = e.node_values(lift).unwrap();
    let pixels = e.render_cpu().unwrap();
    assert!(e.update(8.).is_err());
    assert_eq!(e.clip_state(good).unwrap(), before_good);
    assert_eq!(e.clip_state(bad).unwrap(), before_bad);
    assert_eq!(e.node_values(lift).unwrap(), old_good);
    assert_eq!(e.node_values(node).unwrap(), old);
    assert_eq!(e.stage.node_morph_weights(native).unwrap(), weights);
    assert_eq!(e.render_cpu().unwrap(), pixels);
    e.stop_clips(bad, 0.).unwrap();
    e.update(0.25).unwrap();
    assert!((e.node_values(lift).unwrap()[1] - 0.25).abs() < 1e-5);
}

/// All SDK-writable streams for a replacement triangle. Skin/joint and morph
/// streams cannot be supplied by the web geometry API.
fn resize_to_triangle(e: &mut TriaEngine, geometry: u32) -> Result<()> {
    e.update_geometry(
        geometry,
        Some(vec![-1., -0.5, 0., 1., -0.5, 0., 0., 0.5, 0.]),
        Some(vec![0, 1, 2]),
        Some([[0., 0., 1.]; 3].concat()),
        Some(vec![0., 0., 1., 0., 0.5, 1.]),
        Some(vec![0., 0., 1., 0., 0.5, 1.]),
        Some(vec![1.; 12]),
        Some([[1., 0., 0., 1.]; 3].concat()),
        None,
    )
}

#[test]
fn geometry_cardinality_change_rejects_each_hidden_stream_only() {
    use tria::geometry::{MeshData, MorphTarget};
    let mut e = engine();
    // Ordinary complete updates are not restricted.
    let plain = quad(&mut e);
    resize_to_triangle(&mut e, plain).unwrap();
    assert_eq!(e.geometry_info(plain).unwrap()[0], 3.);
    for hidden in 0..3 {
        let id = quad(&mut e);
        let handle = e.geometries.get(id).unwrap().handle;
        let mut mesh = MeshData::clone(e.stage.meshes.get(handle).unwrap());
        match hidden {
            0 => mesh.set_joints(Some(vec![[0; 4]; 4])).unwrap(),
            1 => mesh.set_weights(Some(vec![[1., 0., 0., 0.]; 4])).unwrap(),
            _ => mesh
                .set_morph_targets(vec![MorphTarget {
                    position_deltas: vec![[0., 0., 1.]; 4],
                    ..Default::default()
                }])
                .unwrap(),
        }
        e.stage.meshes.replace(handle, mesh);
        let before = e.geometry_info(id).unwrap();
        let err = resize_to_triangle(&mut e, id).unwrap_err();
        assert!(err.0.contains("skin or morph streams"), "{err:?}");
        assert_eq!(e.geometry_info(id).unwrap(), before);
    }
}

#[cfg(feature = "assets")]
#[test]
fn imported_geometry_updates_preserve_deformation_and_rejected_resize_is_atomic() {
    let mut e = engine();
    let model = e
        .load_glb(
            include_bytes!("../../tria-assets/fixtures/ribbon.glb"),
            "ribbon",
            true,
        )
        .unwrap();
    let cloth = e.find_nodes(Some("Ribbon".into()), None).unwrap()[0];
    let geometry = e.node_geometries(cloth).unwrap()[0];
    let handle = e.geometries.get(geometry).unwrap().handle;
    let old = e.stage.meshes.get(handle).unwrap();
    let joints = old.joints().unwrap().to_vec();
    let weights = old.weights().unwrap().to_vec();
    let morphs = old.morph_targets().to_vec();
    e.play_clip(model, 0, "once", 0., 1., 0.).unwrap();
    let pose = e.world_bounds(Some(cloth)).unwrap();
    assert_eq!(&pose[3..], &[1., 1.5, 1.]);

    e.update_geometry(
        geometry,
        None,
        None,
        None,
        None,
        None,
        Some(vec![1.; 6 * 4]),
        None,
        None,
    )
    .unwrap();
    let error = resize_to_triangle(&mut e, geometry).unwrap_err();
    assert!(error.0.contains("skin or morph streams"));
    let mesh = e.stage.meshes.get(handle).unwrap();
    assert_eq!(mesh.vertices().len(), 6);
    assert_eq!(mesh.joints(), Some(joints.as_slice()));
    assert_eq!(mesh.weights(), Some(weights.as_slice()));
    assert_eq!(mesh.morph_targets(), &morphs);
    assert_eq!(e.world_bounds(Some(cloth)).unwrap(), pose);
    e.set_clip_state(model, 0.5, 0.).unwrap();
    assert_eq!(e.world_bounds(Some(cloth)).unwrap()[5], 0.5);
}

#[cfg(feature = "assets")]
#[test]
fn explicit_model_mesh_replacement_releases_only_its_deformation_driver() {
    let mut e = engine();
    let bytes = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let a = e.load_glb(bytes, "a", true).unwrap();
    let b = e.load_glb(bytes, "b", true).unwrap();
    let (a_root, b_root) = (e.model_root(a).unwrap(), e.model_root(b).unwrap());
    let find =
        |e: &TriaEngine, name: &str, root| e.find_nodes(Some(name.into()), Some(root)).unwrap()[0];
    let (an, bn, lift) = (
        find(&e, "Ribbon", a_root),
        find(&e, "Ribbon", b_root),
        find(&e, "Lift", a_root),
    );
    let node = *e.nodes.get(an).unwrap();
    let (ag, bg) = (
        e.node_geometries(an).unwrap()[0],
        e.node_geometries(bn).unwrap()[0],
    );
    let (am, bm) = (
        e.node_materials(an).unwrap()[0],
        e.node_materials(bn).unwrap()[0],
    );
    let a_palette = e.stage.node_bindings(node)[0].skin_index.unwrap();
    let old_bindings = e.stage.node_bindings(node).to_vec();
    let stale_g = quad(&mut e);
    e.remove_geometry(stale_g).unwrap();
    let stale_m = unlit(&mut e, [1., 1., 1.]);
    e.remove_material(stale_m).unwrap();
    e.play_clip(a, 0, "once", 0., 1., 0.).unwrap();
    let pose = e.world_bounds(Some(an)).unwrap();
    assert!(e.set_node_mesh(an, stale_g, bm).is_err());
    assert!(e.set_node_mesh(an, bg, stale_m).is_err());
    assert_eq!(e.node_geometries(an).unwrap(), vec![ag]);
    assert_eq!(e.node_materials(an).unwrap(), vec![am]);
    assert_eq!(
        e.stage.node_bindings(node)[0].skin_index,
        old_bindings[0].skin_index
    );
    assert_eq!(e.world_bounds(Some(an)).unwrap(), pose);
    assert_eq!(e.stage.skin_palettes.len(), 2);
    assert!(e.free_palettes.is_empty());

    let material = unlit(&mut e, [1., 1., 1.]);
    e.set_node_material(an, material).unwrap();
    assert_eq!(e.world_bounds(Some(an)).unwrap(), pose);
    e.set_node_mesh(an, bg, bm).unwrap();
    assert_eq!(e.node_geometries(an).unwrap(), vec![bg]);
    assert_eq!(e.node_materials(an).unwrap(), vec![bm]);
    assert!(e.stage.node_bindings(node)[0].skin_index.is_none());
    assert!(e.stage.node_morph_weights(node).is_none());
    let replacement = e.world_bounds(Some(an)).unwrap();
    assert_eq!(&replacement[3..], &[1., 0.5, 0.]);
    // The first slot is free but the second skin remains live.
    assert_eq!(e.free_palettes, vec![a_palette]);
    e.set_clip_state(a, 0.25, 0.).unwrap();
    assert_eq!(e.node_values(lift).unwrap()[1], 0.25);
    assert!(e.stage.node_morph_weights(node).is_none());
    assert_eq!(e.world_bounds(Some(an)).unwrap(), replacement);

    // A new model can use the freed slot without affecting the replacement.
    let c = e.load_glb(bytes, "c", true).unwrap();
    let cn = find(&e, "Ribbon", e.model_root(c).unwrap());
    let c_node = *e.nodes.get(cn).unwrap();
    assert_eq!(e.stage.node_bindings(c_node)[0].skin_index, Some(a_palette));
    e.play_clip(b, 0, "once", 0., 1., 0.).unwrap();
    e.play_clip(c, 0, "once", 0., 1., 0.).unwrap();
    assert_eq!(e.world_bounds(Some(bn)).unwrap()[5], 1.);
    assert_eq!(e.world_bounds(Some(cn)).unwrap()[5], 1.);
    assert_eq!(e.world_bounds(Some(an)).unwrap(), replacement);
    e.remove_node(a_root).unwrap();
    assert_eq!(e.world_bounds(Some(cn)).unwrap()[5], 1.);
    e.remove_node(b_root).unwrap();
    e.remove_node(e.model_root(c).unwrap()).unwrap();
    assert!(e.stage.skin_palettes.is_empty() && e.free_palettes.is_empty());
}

#[cfg(feature = "assets")]
#[test]
fn co_retired_imported_models_free_cross_referenced_textures() {
    let gallery = include_bytes!("../../tria-assets/fixtures/gallery.glb");
    for retained in [false, true] {
        let mut e = engine();
        let group = e
            .add_node("imports", None, None, None, &STILL, true)
            .unwrap();
        let a = e.load_glb(gallery, "a", false).unwrap();
        let b = e.load_glb(gallery, "b", false).unwrap();
        for model in [a, b] {
            let root = e.model_root(model).unwrap();
            e.set_node_parent(root, Some(group), false).unwrap();
        }
        let painted = |e: &TriaEngine, model| {
            let names = e.model_material_names(model).unwrap();
            let index = names
                .iter()
                .position(|name| name == "Painted atlas")
                .unwrap();
            e.model_materials(model).unwrap()[index]
        };
        let am = painted(&e, a);
        let bm = painted(&e, b);
        let texture = |e: &TriaEngine, id| {
            let v = e.material_values(id, "texture").unwrap()[0];
            assert!(v >= 0.0 && v.fract() == 0.0);
            v as u32
        };
        let at = texture(&e, am);
        let bt = texture(&e, bm);
        assert_ne!(at, bt);
        assert_eq!(e.texture_size(at).unwrap(), [512, 256]);
        assert_eq!(e.texture_size(bt).unwrap(), [512, 256]);
        e.set_material(Some(am), "texture", &[f64::from(bt)])
            .unwrap();
        e.set_material(Some(bm), "texture", &[f64::from(at)])
            .unwrap();
        assert_eq!([texture(&e, am), texture(&e, bm)], [bt, at]);
        let kept = retained.then(|| e.set_material(None, "texture", &[f64::from(at)]).unwrap());
        e.remove_node(group).unwrap();
        assert!(e.nodes.iter().next().is_none() && e.models.iter().next().is_none());
        assert!(e.materials.get(am).is_err() && e.materials.get(bm).is_err());
        assert!(e.texture_size(bt).is_err());
        if let Some(kept) = kept {
            assert_eq!(texture(&e, kept), at);
            assert_eq!(e.texture_size(at).unwrap(), [512, 256]);
            assert!(e.remove_texture(at).is_err());
            e.remove_material(kept).unwrap();
            e.remove_texture(at).unwrap();
        }
        assert!(e.texture_size(at).is_err());
    }
}

#[cfg(feature = "assets")]
#[test]
fn retired_model_material_is_removed_from_both_name_and_id_lists() {
    let mut e = engine();
    let model = e
        .load_glb(
            include_bytes!("../../tria-assets/fixtures/gallery.glb"),
            "gallery",
            true,
        )
        .unwrap();
    let before: Vec<_> = e
        .model_material_names(model)
        .unwrap()
        .into_iter()
        .zip(e.model_materials(model).unwrap())
        .collect();
    let gone = before
        .iter()
        .find(|(name, _)| name == "Midnight enamel")
        .unwrap()
        .1;
    assert!(e.remove_material(gone).is_err());
    assert_eq!(e.model_material_names(model).unwrap().len(), before.len());
    let pedestal = e
        .find_nodes(Some("Graduated pedestal".into()), None)
        .unwrap()[0];
    let replacement = unlit(&mut e, [1., 1., 1.]);
    e.set_node_material(pedestal, replacement).unwrap();
    e.remove_material(gone).unwrap();
    assert!(e.materials.get(gone).is_err());
    let after: Vec<_> = e
        .model_material_names(model)
        .unwrap()
        .into_iter()
        .zip(e.model_materials(model).unwrap())
        .collect();
    assert_eq!(
        after,
        before
            .into_iter()
            .filter(|(_, id)| *id != gone)
            .collect::<Vec<_>>()
    );
    e.remove_node(e.model_root(model).unwrap()).unwrap();
    assert!(e.materials.get(replacement).is_ok());
}

#[test]
fn scene_replacement_discards_transient_particle_and_splat_resources() {
    let mut e = engine();
    let mut empty = engine();
    let json = empty.export_scene_json().unwrap();
    let blank = empty.render_cpu().unwrap();
    let cloud = [0., 0., 0., 0.3, 0.3, 0.3, 0., 0., 0., 1., 0., 1., 0., 1.];
    let add_effects = |e: &mut TriaEngine| {
        assert_eq!(
            e.add_particle_preset("fountain", 0., 0., 0., 123).unwrap(),
            0
        );
        let count = e.step_particles_batch(0.1).unwrap();
        assert!(count > 0);
        assert_eq!(e.load_splats_packed(&cloud).unwrap(), 1);
        assert_eq!(e.project_splats_batch().unwrap(), 1);
        count
    };
    let active = add_effects(&mut e);
    let effected = e.render_cpu().unwrap();
    assert_ne!(effected, blank);

    // Bad input must not drop either the runtime source state or its batches.
    assert!(e.import_scene_json("{ invalid JSON").is_err());
    assert_eq!(e.particles.len(), 1);
    assert_eq!(e.splat_cloud.as_ref().unwrap().len(), 1);
    assert_eq!(e.step_particles_batch(0.).unwrap(), active);
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    assert_eq!(e.render_cpu().unwrap(), effected);

    assert_eq!(e.import_scene_json(&json).unwrap(), 0);
    for _ in 0..6 {
        assert!(e.particles.is_empty());
        assert!(e.splat_cloud.is_none());
        assert!(e.stage.particle_batches.is_empty());
        assert!(e.stage.splat_batches.is_empty());
        assert_eq!(e.step_particles_batch(0.25).unwrap(), 0);
        assert_eq!(e.project_splats_batch().unwrap(), 0);
        assert_eq!(e.render_cpu().unwrap(), blank);
        assert_eq!(add_effects(&mut e), active);
        assert_eq!(e.render_cpu().unwrap(), effected);
        e.import_scene_json(&json).unwrap();
    }
    assert!(e.particles.is_empty() && e.splat_cloud.is_none());
    let stats = e.telemetry_json();
    assert!(stats.contains("\"active_particles\":0"));
    assert!(stats.contains("\"splats\":0"));
}

#[test]
fn texture_dimensions_are_bounded_before_byte_count_multiplication() {
    let mut e = engine();
    let invalid = [(u32::MAX, u32::MAX), (4097, 16384), (0, 1)];
    for (w, h) in invalid {
        // No allocation of the requested giant texture, and no u64 overflow.
        let error = e
            .create_texture(w, h, Vec::new(), "srgb", "repeat", "repeat")
            .unwrap_err();
        assert!(error.0.contains("67108864 pixels"), "{error:?}");
    }
    let id = e
        .create_texture_with_filter(
            2,
            1,
            [255, 0, 0, 255].repeat(2),
            "srgb",
            "repeat",
            "clamp",
            "nearest",
        )
        .unwrap();
    assert_eq!(id, 0, "a failed allocation consumed no id");
    let material = e
        .set_material(None, "unlit,texture", &[1., f64::from(id)])
        .unwrap();
    let geometry = quad(&mut e);
    e.add_node("image", None, Some(geometry), Some(material), &STILL, true)
        .unwrap();
    let before = e.render_cpu().unwrap();
    let old = e.textures.get(id).unwrap().clone();
    for (w, h) in invalid {
        let error = e.update_texture(id, w, h, Vec::new()).unwrap_err();
        assert!(error.0.contains("67108864 pixels"), "{error:?}");
        assert_eq!(e.texture_size(id).unwrap(), vec![2, 1]);
        assert!(std::sync::Arc::ptr_eq(&old, e.textures.get(id).unwrap()));
        assert_eq!(e.render_cpu().unwrap(), before);
    }
    let mismatch = e.update_texture(id, 2, 1, vec![0; 4]).unwrap_err();
    assert!(mismatch.0.contains("has 4 bytes, expected 8"));
    e.update_texture(id, 1, 1, vec![0, 255, 0, 255]).unwrap();
    assert_eq!(e.texture_size(id).unwrap(), vec![1, 1]);
    assert_ne!(e.render_cpu().unwrap(), before);
}

#[test]
fn checked_sdk_body_creation_preserves_slots_handles_and_scene_on_rejection() {
    let mut e = engine();
    let seed = e
        .add_node("retired", None, None, None, &at([10., 0., 0.]), true)
        .unwrap();
    let retired = e.add_physics_sphere(seed, 0.25, 1.).unwrap();
    let native = *e.body_ids.get(retired).unwrap();
    e.remove_node(seed).unwrap();
    assert_eq!(e.free_bodies, vec![native]);

    let geometry = quad(&mut e);
    let material = unlit(&mut e, [1., 0., 0.]);
    let node = e
        .add_node(
            "candidate",
            None,
            Some(geometry),
            Some(material),
            &STILL,
            true,
        )
        .unwrap();
    let before = e.node_values(node).unwrap();
    let pixels = e.render_cpu().unwrap();
    let slots = e.physics.bodies().len();
    for (mass, size, expected) in [
        (f32::from_bits(1), 0.25, "inverse mass"),
        (f32::MAX, 2., "inertia"),
    ] {
        for kind in 0..3 {
            let old_slot = *e.physics.body(native).unwrap();
            let result = match kind {
                0 => e.add_physics_sphere(node, size, mass),
                1 => e.add_physics_box(node, size, size, size, mass),
                _ => e.add_physics_capsule(node, size, size, mass),
            };
            let error = result.unwrap_err();
            assert!(error.0.contains(expected), "{error:?}");
            assert_eq!(e.physics.bodies().len(), slots, "no allocation");
            assert_eq!(
                e.physics.body(native),
                Some(&old_slot),
                "no slot replacement"
            );
            assert_eq!(e.free_bodies, vec![native]);
            assert!(e.physics_links.is_empty());
            assert_eq!(e.body_ids.len(), 0);
            assert_eq!(e.step_physics(1. / 60.).unwrap(), 0);
            assert_eq!(e.node_values(node).unwrap(), before);
            assert_eq!(e.render_cpu().unwrap(), pixels);
        }
    }
    let admitted = e.add_physics_capsule(node, 0.25, 0.25, 1.).unwrap();
    assert_eq!(admitted, retired + 1);
    assert_eq!(e.body_ids.get(admitted).unwrap(), &native);
    assert!(e.free_bodies.is_empty());
    assert_eq!(e.step_physics(1. / 60.).unwrap(), 1);
    assert!(e.node_values(node).unwrap()[1] < before[1]);
    assert_eq!(&e.node_values(node).unwrap()[3..7], &[0., 0., 0., 1.]);
    assert!(e.render_cpu().is_ok());
}

#[test]
fn checked_sdk_primitive_bodies_keep_static_and_representable_mass_behavior() {
    for kind in 0..3 {
        for mass in [0., 1., 1e-18, 1e18] {
            let mut e = engine();
            let node = e
                .add_node("body", None, None, None, &at([0., 2., 0.]), true)
                .unwrap();
            let result = match kind {
                0 => e.add_physics_sphere(node, 0.25, mass),
                1 => e.add_physics_box(node, 0.25, 0.25, 0.25, mass),
                _ => e.add_physics_capsule(node, 0.25, 0.25, mass),
            };
            assert_eq!(result.unwrap(), 0);
            assert_eq!(e.step_physics(1. / 60.).unwrap(), 1);
            let pose = e.node_values(node).unwrap();
            assert!(pose.iter().all(|v| v.is_finite()));
            if mass == 0. {
                assert_eq!(&pose[..3], &[0., 2., 0.]);
            } else {
                assert!(pose[1] < 2.);
            }
            assert_eq!(&pose[3..7], &[0., 0., 0., 1.]);
        }
    }
}

#[test]
fn orbit_nan_maximum_rejects_without_replacing_pending_native_motion() {
    let mut e = engine();
    e.start_controls(0., 0., false, 0.001, f32::INFINITY, -FRAC_PI_2, FRAC_PI_2)
        .unwrap();
    let before = e.camera_values();
    e.rotate_controls(20., 5., 100.).unwrap();
    let error = e
        .start_controls(0., 0., false, 0.001, f32::NAN, -FRAC_PI_2, FRAC_PI_2)
        .unwrap_err();
    assert!(error.0.contains("maxDistance"));
    assert!(e.camera_controls_active());
    assert_eq!(e.camera_values(), before);
    assert!(e.update(1. / 60.).unwrap());
    assert_ne!(e.camera_values(), before);
}

#[test]
fn strict_splat_ply_raw_load_is_transactional_and_preserves_sh() {
    let mut e = engine();
    let blank = e.render_cpu().unwrap();
    let mut bytes = b"ply\nformat binary_little_endian 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nproperty float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\n".to_vec();
    for i in 0..9 {
        bytes.extend(format!("property float f_rest_{i}\n").as_bytes());
    }
    bytes.extend(b"property float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\nproperty float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\nend_header\n");
    let values: [f32; 23] = [
        0.,
        0.,
        0.,
        0.,
        0.,
        0.,
        0.,
        0.3,
        0.,
        0.,
        0.,
        0.,
        0.,
        0.,
        0.,
        9.0_f32.ln(),
        0.25_f32.ln(),
        0.25_f32.ln(),
        0.25_f32.ln(),
        1.,
        0.,
        0.,
        0.,
    ];
    for v in values {
        bytes.extend(v.to_le_bytes());
    }
    assert_eq!(e.load_splats_ply(&bytes, 1).unwrap(), 1);
    assert_eq!(e.splat_sh_degree(), 1);
    assert_eq!(e.render_cpu().unwrap(), blank);
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    let front = e.render_cpu().unwrap();
    assert_ne!(front, blank);
    for (bad, cap) in [
        (&bytes[..bytes.len() - 1], 1),
        (&bytes[..], 0),
        (&bytes[..], u32::MAX),
    ] {
        assert!(e.load_splats_ply(bad, cap).is_err());
        assert_eq!(e.splat_sh_degree(), 1);
        assert_eq!(e.render_cpu().unwrap(), front);
        assert_eq!(e.project_splats_batch().unwrap(), 1);
        assert_eq!(e.render_cpu().unwrap(), front);
    }
    e.set_camera(0., 0., -4., 0., 0., 0., 0.9, 0.1, 100.)
        .unwrap();
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    assert_ne!(e.render_cpu().unwrap(), front);
    assert_eq!(e.load_splats_ply(&bytes, 1).unwrap(), 1);
    assert!(e.stage.splat_batches.is_empty());
    assert_eq!(e.render_cpu().unwrap(), blank);
}

#[cfg(feature = "assets")]
#[test]
fn r35_exact_nearest_raw_model_adoption() {
    use std::sync::Arc;
    use tria::{export::GlbExport, render::TextureFilter};

    // Same independently authored 96-byte wire and 74-byte PNG as the facade
    // test, embedded here so the standalone WASM crate needs no external test file.
    const FIXTURE: &str = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{"byteLength":96,"uri":"data:application/octet-stream;base64,AAAAvwAAAL8AAAAAAAAAPwAAAL8AAAAAAAAAAAAAAD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/zczMPgAAgD7NzMw+AACAPs3MzD4AAIA+"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC2"}],"images":[{"uri":"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEUlEQVR4nGP4z8AAQv8ZYAwAQ84H+VjtZqAAAAAASUVORK5CYII="}],"samplers":[{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071},{"magFilter":9729,"minFilter":9987,"wrapS":33071,"wrapT":33071}],"textures":[{"source":0,"sampler":0},{"source":0,"sampler":1}],"materials":[{"name":"Exact nearest","pbrMetallicRoughness":{"baseColorTexture":{"index":0}},"extensions":{"KHR_materials_unlit":{}}},{"name":"Default linear","pbrMetallicRoughness":{"baseColorTexture":{"index":1}},"extensions":{"KHR_materials_unlit":{}}}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"material":1}]}],"nodes":[{"name":"Nearest","mesh":0,"translation":[-1,0,0]},{"name":"Linear","mesh":1,"translation":[1,0,0]}],"scenes":[{"nodes":[0,1]}],"scene":0}"#;
    let check = |e: &TriaEngine, model| {
        assert!(
            !e.model_warnings(model)
                .unwrap()
                .iter()
                .any(|w| w.contains("non-default sampler filter"))
        );
        ["Nearest", "Linear"].map(|name| {
            let root = e.model_root(model).unwrap();
            let id = e.find_nodes(Some(name.into()), Some(root)).unwrap()[0];
            let node = *e.nodes.get(id).unwrap();
            let binding = &e.stage.node_bindings(node)[0];
            e.stage
                .materials
                .get(binding.material)
                .unwrap()
                .texture
                .as_ref()
                .unwrap()
                .clone()
        })
    };
    let assert_views = |views: &[Arc<tria::render::Texture>; 2]| {
        let [nearest, linear] = views;
        assert_eq!(nearest.filter(), TextureFilter::Nearest);
        assert_eq!(linear.filter(), TextureFilter::Linear);
        assert!(!Arc::ptr_eq(nearest, linear));
        assert_eq!(nearest.sample([0.4, 0.25]), [1., 0., 0., 1.]);
        let sample = linear.sample([0.4, 0.25]);
        for (a, b) in sample.into_iter().zip([0.7, 0., 0.3, 1.]) {
            assert!((a - b).abs() < 1e-6, "linear peer {sample:?}");
        }
    };

    let mut e = engine();
    let model = e
        .gltf_from(FIXTURE, "nearest", false, |uri| {
            panic!("embedded fixture must not resolve {uri}")
        })
        .unwrap();
    let views = check(&e, model);
    assert_views(&views);
    assert!(std::ptr::eq(views[0].rgba(), views[1].rgba()));

    let glb = GlbExport::new(&e.stage).to_bytes().unwrap();
    let mut back = engine();
    let model = back.load_glb(&glb, "roundtrip", false).unwrap();
    assert_views(&check(&back, model));
}

#[test]
fn r40_secondary_uv_view_survives_raw_texture_and_geometry_updates() {
    use tria::render::{AddressMode, ColorSpace, TextureFilter, ToneMapMode};

    let mut e = engine();
    e.set_sun(0.0, 0.0, 1.0, 0.0, 0.0, 0.0).unwrap();
    e.clear_hemisphere();
    e.clear_ibl();
    e.set_ambient(0.0, 0.0, 0.0).unwrap();
    e.stage.post_process.tone_map = ToneMapMode::Linear;
    let primary = [255, 0, 0, 255, 0, 255, 0, 255].to_vec();
    let shared = Texture::new(2, 1, primary.clone())
        .unwrap()
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat);
    let ordinary = e.textures.insert(Arc::new(shared.clone()));
    let alternate = e.textures.insert(Arc::new(shared.with_secondary_uv(true)));
    assert!(!e.textures.get(ordinary).unwrap().uses_secondary_uv());
    let material = e
        .set_material(
            None,
            "baseColor,emissive,emissiveTexture",
            &[0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, f64::from(alternate)],
        )
        .unwrap();
    let peer = e
        .set_material(None, "emissiveTexture", &[f64::from(alternate)])
        .unwrap();
    let positions = vec![
        -1.0, -1.0, 0.0, 1.0, -1.0, 0.0, 1.0, 1.0, 0.0, -1.0, 1.0, 0.0,
    ];
    let indices = vec![0, 1, 2, 0, 2, 3];
    let primary_uv = [0.25, 0.5].repeat(4);
    let other_uv = vec![[0.75, 0.5]; 4];
    let geometry = e
        .create_geometry(
            positions.clone(),
            Some(indices.clone()),
            None,
            Some(primary_uv.clone()),
            Some(primary_uv),
            None,
            None,
            None,
        )
        .unwrap();
    let handle = e.geometries.get(geometry).unwrap().handle;
    // Emulate the native importer choosing authored UV1: the old UV1 side
    // stream repeats the primary coordinates, and source_uv0 is complementary.
    let mut mesh = e.stage.meshes.get(handle).unwrap().as_ref().clone();
    mesh.set_source_uv0(Some(other_uv.clone())).unwrap();
    e.stage.meshes.replace(handle, mesh);
    e.add_node(
        "secondary",
        None,
        Some(geometry),
        Some(material),
        &STILL,
        true,
    )
    .unwrap();
    assert_eq!(center(&mut e), [0, 255, 0]);

    // Invalid pixel updates cannot retire the old view or its users.
    let previous = e.textures.get(alternate).unwrap().clone();
    assert!(e.update_texture(alternate, 2, 1, vec![0; 4]).is_err());
    assert!(Arc::ptr_eq(e.textures.get(alternate).unwrap(), &previous));
    assert_eq!(center(&mut e), [0, 255, 0]);
    e.update_texture(alternate, 2, 1, vec![255, 0, 0, 255, 0, 0, 255, 255])
        .unwrap();
    let updated = e.textures.get(alternate).unwrap();
    assert!(updated.uses_secondary_uv());
    assert_eq!(updated.filter(), TextureFilter::Nearest);
    assert_eq!(updated.color_space(), ColorSpace::Srgb);
    assert_eq!(
        updated.address_modes(),
        [AddressMode::ClampToEdge, AddressMode::MirrorRepeat]
    );
    assert_eq!(e.textures.get(ordinary).unwrap().rgba(), primary.as_slice());
    for id in [material, peer] {
        let m = e
            .stage
            .materials
            .get(*e.materials.get(id).unwrap())
            .unwrap();
        assert!(Arc::ptr_eq(m.emissive_texture.as_ref().unwrap(), updated));
    }
    assert_eq!(center(&mut e), [0, 0, 255]);

    // Same-cardinality geometry reconstruction preserves hidden source UV0.
    e.update_geometry(
        geometry,
        Some(positions),
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
    let snapshot = e.stage.meshes.get(handle).unwrap().clone();
    assert_eq!(snapshot.source_uv0(), Some(other_uv.as_slice()));
    assert_eq!(center(&mut e), [0, 0, 255]);

    // Every public stream is supplied for a different vertex count. There is
    // no way to supply the hidden UV0; rejecting must preserve the live mesh.
    let err = e
        .update_geometry(
            geometry,
            Some(vec![-1.0, -1.0, 0.0, 1.0, -1.0, 0.0, 0.0, 1.0, 0.0]),
            Some(vec![0, 1, 2]),
            Some([0.0, 0.0, 1.0].repeat(3)),
            Some([0.25, 0.5].repeat(3)),
            Some([0.25, 0.5].repeat(3)),
            None,
            None,
            None,
        )
        .unwrap_err();
    assert!(
        err.0.starts_with("invalid material: `secondary_uv`"),
        "{err:?}"
    );
    assert!(Arc::ptr_eq(e.stage.meshes.get(handle).unwrap(), &snapshot));
    assert_eq!(e.texture_users(alternate).unwrap(), 2);
    assert_eq!(center(&mut e), [0, 0, 255]);

    // The same legacy cardinality update after unbinding the flagged view is
    // admitted as before; the hidden source UV0 is no longer meaningful.
    e.set_material(Some(material), "emissiveTexture", &[-1.0])
        .unwrap();
    e.update_geometry(
        geometry,
        Some(vec![-1.0, -1.0, 0.0, 1.0, -1.0, 0.0, 0.0, 1.0, 0.0]),
        Some(vec![0, 1, 2]),
        Some([0.0, 0.0, 1.0].repeat(3)),
        Some([0.25, 0.5].repeat(3)),
        Some([0.25, 0.5].repeat(3)),
        None,
        None,
        None,
    )
    .unwrap();
    assert_eq!(e.stage.meshes.get(handle).unwrap().vertices().len(), 3);
    assert!(e.stage.meshes.get(handle).unwrap().source_uv0().is_none());
}

#[test]
fn r46_sampler_edit_preserves_texture_data_views_and_all_material_users() {
    use tria::render::{AddressMode, ColorSpace, TextureFilter, ToneMapMode};

    let mut e = engine();
    e.stage.post_process.tone_map = ToneMapMode::Linear;
    let pixels = vec![
        255, 0, 0, 255, 0, 0, 255, 255, 0, 255, 0, 255, 255, 255, 255, 255,
    ];
    let source = Texture::new(2, 2, pixels.clone())
        .unwrap()
        .with_address_modes(AddressMode::Repeat, AddressMode::MirrorRepeat)
        .with_mipmaps()
        .with_cpu_mip_sampling(true);
    let peer = e.textures.insert(Arc::new(source.clone()));
    let id = e.textures.insert(Arc::new(source.with_secondary_uv(true)));
    let original = e.textures.get(id).unwrap().clone();
    let independent = e.textures.get(peer).unwrap().clone();
    assert!(!Arc::ptr_eq(&original, &independent));
    assert!(std::ptr::eq(original.rgba(), independent.rgba()));
    assert!(original.uses_secondary_uv());
    assert!(!independent.uses_secondary_uv());
    assert!(original.cpu_mip_sampling());
    assert_eq!(original.mip_levels(), 2);
    assert_eq!(original.rgba(), pixels.as_slice());
    let a = e
        .set_material(None, "unlit,texture", &[1., f64::from(id)])
        .unwrap();
    // A second material uses this view in multiple slots. It need not be
    // attached to a mesh to remain a live texture user.
    let b = e
        .set_material(
            None,
            "texture,emissiveTexture",
            &[f64::from(id), f64::from(id)],
        )
        .unwrap();
    let ah = *e.materials.get(a).unwrap();
    let bh = *e.materials.get(b).unwrap();
    let ma = e.stage.materials.get(ah).unwrap().clone();
    let mb = e.stage.materials.get(bh).unwrap().clone();
    let geom = e
        .create_geometry(
            vec![-1., -1., 0., 1., -1., 0., 0., 1., 0.],
            None,
            None,
            Some([0.4, 0.25].repeat(3)),
            None,
            None,
            None,
            None,
        )
        .unwrap();
    e.add_node("sampler probe", None, Some(geom), Some(a), &STILL, true)
        .unwrap();
    let before = e.render_cpu().unwrap();
    let p = (32 * 64 + 32) * 4;
    assert!((i32::from(before[p]) - 218).abs() <= 2);
    assert_eq!(before[p + 1], 0);
    assert!((i32::from(before[p + 2]) - 149).abs() <= 2);
    assert_eq!(before[p + 3], 255);
    assert_eq!(e.texture_users(id).unwrap(), 2);

    // Compound rejection and exact no-op must preserve actual resident
    // identities (texture, both materials and all rendered pixels).
    for (u, v, f) in [
        (Some("clamp"), Some("bad"), None),
        (Some("mirror"), None, Some("bad")),
    ] {
        assert!(
            e.set_texture_sampling(
                id,
                u.map(str::to_string),
                v.map(str::to_string),
                f.map(str::to_string),
            )
            .is_err()
        );
        assert!(Arc::ptr_eq(e.textures.get(id).unwrap(), &original));
        assert!(Arc::ptr_eq(e.stage.materials.get(ah).unwrap(), &ma));
        assert!(Arc::ptr_eq(e.stage.materials.get(bh).unwrap(), &mb));
        assert_eq!(e.render_cpu().unwrap(), before);
    }
    for (u, v, f) in [
        (None, None, None),
        (Some("repeat"), Some("mirror"), Some("linear")),
    ] {
        e.set_texture_sampling(
            id,
            u.map(str::to_string),
            v.map(str::to_string),
            f.map(str::to_string),
        )
        .unwrap();
        assert!(Arc::ptr_eq(e.textures.get(id).unwrap(), &original));
        assert!(Arc::ptr_eq(e.stage.materials.get(ah).unwrap(), &ma));
        assert!(Arc::ptr_eq(e.stage.materials.get(bh).unwrap(), &mb));
        assert_eq!(e.render_cpu().unwrap(), before);
    }

    e.set_texture_sampling(
        id,
        Some("mirror".into()),
        Some("clamp".into()),
        Some("nearest".into()),
    )
    .unwrap();
    let changed = e.textures.get(id).unwrap().clone();
    assert!(!Arc::ptr_eq(&changed, &original));
    assert!(Arc::ptr_eq(e.textures.get(peer).unwrap(), &independent));
    assert!(std::ptr::eq(changed.rgba(), original.rgba()));
    assert!(std::ptr::eq(changed.rgba(), independent.rgba()));
    assert_eq!(e.texture_size(id).unwrap(), [2, 2]);
    assert_eq!(changed.color_space(), ColorSpace::Srgb);
    assert!(changed.uses_secondary_uv());
    assert_eq!(changed.filter(), TextureFilter::Nearest);
    assert_eq!(
        changed.address_modes(),
        [AddressMode::MirrorRepeat, AddressMode::ClampToEdge]
    );
    assert_eq!(changed.mip_levels(), original.mip_levels());
    for level in 0..changed.mip_levels() {
        assert_eq!(
            changed.mip_level_data(level),
            original.mip_level_data(level)
        );
    }
    assert!(!changed.cpu_mip_sampling());
    assert_eq!(changed.sample([1.25, 0.25]), [0., 0., 1., 1.]);
    assert_eq!(changed.sample([2.25, 0.25]), [1., 0., 0., 1.]);
    assert_eq!(changed.sample([0.25, 1.25]), [0., 1., 0., 1.]);
    assert_eq!(changed.sample([0.25, 2.25]), [0., 1., 0., 1.]);
    let ra = e.stage.materials.get(ah).unwrap();
    let rb = e.stage.materials.get(bh).unwrap();
    for view in [&ra.texture, &rb.texture, &rb.emissive_texture] {
        assert!(Arc::ptr_eq(view.as_ref().unwrap(), &changed));
    }
    assert_ne!(e.render_cpu().unwrap(), before);
    assert_eq!(center(&mut e), [255, 0, 0]);
    assert_eq!(e.texture_users(id).unwrap(), 2);
    assert!(e.remove_texture(id).is_err());

    // The latent CPU mip opt-in survives a temporary nearest view.
    e.set_texture_sampling(id, None, None, Some("linear".into()))
        .unwrap();
    assert!(e.textures.get(id).unwrap().cpu_mip_sampling());
    assert_eq!(
        e.textures.get(id).unwrap().address_modes(),
        [AddressMode::MirrorRepeat, AddressMode::ClampToEdge]
    );
    e.set_texture_sampling(id, None, None, Some("nearest".into()))
        .unwrap();
    e.update_texture(id, 2, 2, pixels).unwrap();
    let updated = e.textures.get(id).unwrap();
    assert_eq!(updated.filter(), TextureFilter::Nearest);
    assert_eq!(updated.color_space(), ColorSpace::Srgb);
    assert!(updated.uses_secondary_uv());
    assert_eq!(
        updated.address_modes(),
        [AddressMode::MirrorRepeat, AddressMode::ClampToEdge]
    );
    assert_eq!(e.texture_users(id).unwrap(), 2);
    e.set_material(Some(a), "texture", &[-1.]).unwrap();
    e.set_material(Some(b), "texture,emissiveTexture", &[-1., -1.])
        .unwrap();
    e.remove_texture(id).unwrap();
    assert!(e.set_texture_sampling(id, None, None, None).is_err());
    assert!(Arc::ptr_eq(e.textures.get(peer).unwrap(), &independent));
}

#[test]
fn r46_sampler_edit_preserves_wrapping_oracle_and_linear_data_interpretation() {
    use tria::render::{AddressMode, ColorSpace, TextureFilter};

    let mut e = engine();
    let pixels = vec![
        255, 0, 0, 255, 0, 0, 255, 255, 0, 255, 0, 255, 255, 255, 255, 255,
    ];
    let id = e
        .create_texture_with_filter(2, 2, pixels, "linear", "repeat", "repeat", "nearest")
        .unwrap();
    let red = [1., 0., 0., 1.];
    let blue = [0., 0., 1., 1.];
    let green = [0., 1., 0., 1.];
    for (name, mode, u, v) in [
        ("repeat", AddressMode::Repeat, [red, red], [red, red]),
        (
            "mirror",
            AddressMode::MirrorRepeat,
            [blue, red],
            [green, red],
        ),
        (
            "clamp",
            AddressMode::ClampToEdge,
            [blue, blue],
            [green, green],
        ),
    ] {
        e.set_texture_sampling(id, Some(name.into()), Some(name.into()), None)
            .unwrap();
        let sampled = e.textures.get(id).unwrap();
        assert_eq!(sampled.color_space(), ColorSpace::Linear);
        assert_eq!(sampled.filter(), TextureFilter::Nearest);
        assert_eq!(sampled.address_modes(), [mode, mode]);
        assert_eq!(
            [sampled.sample([1.25, 0.25]), sampled.sample([2.25, 0.25])],
            u
        );
        assert_eq!(
            [sampled.sample([0.25, 1.25]), sampled.sample([0.25, 2.25])],
            v
        );
    }
}

#[test]
fn r46_sampler_edit_retains_complementary_mr_alias_and_geometry_rejection() {
    use tria::render::{AddressMode, ColorSpace, TextureFilter, ToneMapMode};

    let mut e = engine();
    e.set_sun(0.2, 0.15, 1.0, 0.8, 0.8, 0.8).unwrap();
    e.set_ambient(0.18, 0.18, 0.18).unwrap();
    e.clear_hemisphere();
    e.clear_ibl();
    e.stage.post_process.tone_map = ToneMapMode::Linear;
    let source = Texture::new(2, 1, vec![64, 64, 0, 255, 192, 204, 255, 255])
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest);
    let peer = e.textures.insert(Arc::new(source.clone()));
    let shared = e.textures.insert(Arc::new(source.with_secondary_uv(true)));
    let peer_view = e.textures.get(peer).unwrap().clone();
    let original = e.textures.get(shared).unwrap().clone();
    let material = e
        .set_material(
            None,
            "baseColor,metallic,roughness,metallicRoughnessTexture,occlusionTexture",
            &[
                0.8,
                0.9,
                1.,
                1.,
                0.75,
                0.8,
                f64::from(shared),
                f64::from(shared),
            ],
        )
        .unwrap();
    let mh = *e.materials.get(material).unwrap();
    let geometry = e
        .create_geometry(
            vec![-1., -1., 0., 1., -1., 0., 1., 1., 0., -1., 1., 0.],
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            Some([0.25, 0.5].repeat(4)),
            Some([0.25, 0.5].repeat(4)),
            None,
            None,
            None,
        )
        .unwrap();
    let gh = e.geometries.get(geometry).unwrap().handle;
    // Model the importer's primary-UV1 convention: complementary authored
    // UV0 is hidden from public GeometryOptions, not another alias for UV1.
    let mut mesh = e.stage.meshes.get(gh).unwrap().as_ref().clone();
    mesh.set_source_uv0(Some(vec![[1.25, 0.5]; 4])).unwrap();
    e.stage.meshes.replace(gh, mesh);
    e.add_node(
        "packed ORM",
        None,
        Some(geometry),
        Some(material),
        &STILL,
        true,
    )
    .unwrap();
    let before = e.render_cpu().unwrap();
    e.set_texture_sampling(shared, Some("clamp".into()), None, None)
        .unwrap();
    let changed = e.textures.get(shared).unwrap().clone();
    assert!(changed.uses_secondary_uv());
    assert_eq!(changed.color_space(), ColorSpace::Linear);
    assert_eq!(changed.filter(), TextureFilter::Nearest);
    assert_eq!(
        changed.address_modes(),
        [AddressMode::ClampToEdge, AddressMode::Repeat]
    );
    assert!(std::ptr::eq(changed.rgba(), original.rgba()));
    assert!(Arc::ptr_eq(e.textures.get(peer).unwrap(), &peer_view));
    let bound = e.stage.materials.get(mh).unwrap().clone();
    assert!(Arc::ptr_eq(
        bound.metallic_roughness_texture.as_ref().unwrap(),
        &changed
    ));
    assert!(Arc::ptr_eq(
        bound.occlusion_texture.as_ref().unwrap(),
        &changed
    ));
    assert_eq!(e.texture_users(shared).unwrap(), 1);
    let after = e.render_cpu().unwrap();
    assert_ne!(
        after, before,
        "complementary UV sampling must actually change"
    );
    let old_mesh = e.stage.meshes.get(gh).unwrap().clone();
    let change = |e: &mut TriaEngine| {
        e.update_geometry(
            geometry,
            Some(vec![-1., -1., 0., 1., -1., 0., 0., 1., 0.]),
            Some(vec![0, 1, 2]),
            Some([0., 0., 1.].repeat(3)),
            Some([0.25, 0.5].repeat(3)),
            Some([0.25, 0.5].repeat(3)),
            None,
            None,
            None,
        )
    };
    assert!(change(&mut e).unwrap_err().0.contains("secondary_uv"));
    assert!(Arc::ptr_eq(e.stage.meshes.get(gh).unwrap(), &old_mesh));
    assert!(Arc::ptr_eq(e.stage.materials.get(mh).unwrap(), &bound));
    assert!(Arc::ptr_eq(e.textures.get(shared).unwrap(), &changed));
    assert_eq!(e.render_cpu().unwrap(), after);
    e.set_material(
        Some(material),
        "metallicRoughnessTexture,occlusionTexture",
        &[-1., -1.],
    )
    .unwrap();
    change(&mut e).unwrap();
    e.remove_texture(shared).unwrap();
    assert!(Arc::ptr_eq(e.textures.get(peer).unwrap(), &peer_view));
}

#[test]
fn r47_attachment_material_edit_preserves_deformation_metadata_and_ownership() {
    use tria::geometry::MorphTarget;
    use tria::render::{ColorSpace, SkinPalette, ToneMapMode};

    let mut e = engine();
    e.stage.post_process.tone_map = ToneMapMode::Linear;
    let make = |e: &mut TriaEngine, x: f32| {
        e.create_geometry(
            vec![x - 0.4, -0.35, 0., x + 0.4, -0.35, 0., x, 0.45, 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap()
    };
    let left = make(&mut e, -0.65);
    let right = make(&mut e, 0.65);
    let left_handle = e.geometries.get(left).unwrap().handle;
    let right_handle = e.geometries.get(right).unwrap().handle;
    let mut deformed = e.stage.meshes.get(right_handle).unwrap().as_ref().clone();
    deformed.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    deformed
        .set_weights(Some(vec![[1., 0., 0., 0.]; 3]))
        .unwrap();
    deformed
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0., 0.2, 0.]; 3],
            ..Default::default()
        }])
        .unwrap();
    e.stage.meshes.replace(right_handle, deformed);
    let texture = e
        .create_texture(1, 1, vec![255; 4], "srgb", "repeat", "repeat")
        .unwrap();
    let red = unlit(&mut e, [1., 0., 0.]);
    let green = unlit(&mut e, [0., 1., 0.]);
    let blue = unlit(&mut e, [0., 0., 1.]);
    for id in [green, blue] {
        e.set_material(Some(id), "texture", &[f64::from(texture)])
            .unwrap();
    }
    let green_handle = *e.materials.get(green).unwrap();
    let blue_handle = *e.materials.get(blue).unwrap();
    let a = e
        .add_node("multipart", None, Some(left), Some(red), &STILL, true)
        .unwrap();
    let an = *e.nodes.get(a).unwrap();
    e.stage
        .attach_skinned(an, right_handle, green_handle, Some(0))
        .unwrap();
    let mut bindings = e.stage.node_bindings(an).to_vec();
    assert_eq!(bindings[0].mesh, left_handle);
    assert_eq!(bindings[1].mesh, right_handle);
    bindings[0].layer_mask = 1;
    bindings[1].layer_mask = 2;
    e.stage.restore_node_bindings(an, bindings.clone()).unwrap();
    e.stage
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(Vec3::new(
            0., 0.2, 0.,
        ))]));
    e.stage.set_node_morph_weights(an, vec![0.5]);
    let peer = e
        .add_node(
            "shared",
            None,
            Some(left),
            Some(green),
            &at([0., 0.9, 0.]),
            true,
        )
        .unwrap();
    let pn = *e.nodes.get(peer).unwrap();
    let peer_bindings = e.stage.node_bindings(pn).to_vec();
    let group = e.add_node("group", None, None, None, &STILL, true).unwrap();
    let retired = unlit(&mut e, [1., 1., 0.]);
    e.remove_material(retired).unwrap();

    // Existing validators know when an imported complementary view cannot
    // be sampled on a triangle mesh, independent of the proposed setter.
    let secondary = e.textures.insert(Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_secondary_uv(true),
    ));
    let incompatible = e
        .set_material(None, "occlusionTexture", &[f64::from(secondary)])
        .unwrap();
    let incompatible_handle = *e.materials.get(incompatible).unwrap();
    assert!(
        e.stage
            .materials
            .get(incompatible_handle)
            .unwrap()
            .validate_secondary_uv(e.stage.meshes.get(right_handle).unwrap())
            .is_err()
    );

    let sample = |pixels: &[u8], x: usize, y: usize| {
        let offset = (y * 64 + x) * 4;
        <[u8; 4]>::try_from(&pixels[offset..offset + 4]).unwrap()
    };
    let before = e.render_cpu().unwrap();
    assert_eq!(sample(&before, 21, 32), [255, 0, 0, 255]);
    assert_eq!(sample(&before, 42, 27), [0, 255, 0, 255]);
    assert_eq!(sample(&before, 21, 17), [0, 255, 0, 255]);
    let mesh = e.stage.meshes.get(right_handle).unwrap().clone();
    let tex = e.textures.get(texture).unwrap().clone();
    let green_arc = e.stage.materials.get(green_handle).unwrap().clone();
    let blue_arc = e.stage.materials.get(blue_handle).unwrap().clone();
    let palette = e.stage.skin_palettes.clone();
    let bounds = e.world_bounds(Some(a)).unwrap();
    assert!((bounds[4] - 0.75).abs() < 1e-5, "{bounds:?}");

    // Independent already-supported native stage binding restoration gives
    // the desired full image, including preserved actual skin and morph.
    let mut desired_bindings = bindings.clone();
    desired_bindings[1].material = blue_handle;
    e.stage
        .restore_node_bindings(an, desired_bindings.clone())
        .unwrap();
    let desired = e.render_cpu().unwrap();
    assert_eq!(sample(&desired, 21, 32), [255, 0, 0, 255]);
    assert_eq!(sample(&desired, 42, 27), [0, 0, 255, 255]);
    assert_eq!(sample(&desired, 21, 17), [0, 255, 0, 255]);
    assert_ne!(before, desired);
    e.stage.restore_node_bindings(an, bindings.clone()).unwrap();

    let old_telemetry = e.telemetry_json();
    for (node, part, material, message) in [
        (a, 2, blue, "partIndex"),
        (a, u32::MAX, blue, "partIndex"),
        (group, 0, blue, "partIndex"),
        (u32::MAX, 0, blue, "nodeId"),
        (a, 1, retired, "materialId"),
        (a, 1, incompatible, "secondary_uv"),
    ] {
        let err = e.set_node_material_at(node, part, material).unwrap_err();
        assert!(err.0.contains(message), "{err:?}");
        assert_eq!(e.stage.node_bindings(an), bindings);
        assert_eq!(e.stage.node_bindings(pn), peer_bindings);
        assert_eq!(e.telemetry_json(), old_telemetry);
    }
    e.set_node_material_at(a, 1, green).unwrap();
    assert_eq!(e.stage.node_bindings(an), bindings);
    assert_eq!(e.render_cpu().unwrap(), before);
    let frame = e.telemetry_json();
    e.set_node_material_at(a, 1, blue).unwrap();
    assert_eq!(e.telemetry_json(), frame);
    assert_eq!(e.stage.node_bindings(an), desired_bindings);
    assert_eq!(e.stage.node_bindings(pn), peer_bindings);
    assert_eq!(e.node_geometries(a).unwrap(), [left, right]);
    assert_eq!(e.node_materials(a).unwrap(), [red, blue]);
    assert_eq!(e.node_materials(peer).unwrap(), [green]);
    assert_eq!(e.stage.node_morph_weights(an), Some([0.5].as_slice()));
    assert_eq!(e.stage.skin_palettes, palette);
    assert_eq!(e.world_bounds(Some(a)).unwrap(), bounds);
    assert!(Arc::ptr_eq(
        e.stage.meshes.get(right_handle).unwrap(),
        &mesh
    ));
    assert!(Arc::ptr_eq(
        e.stage.materials.get(green_handle).unwrap(),
        &green_arc
    ));
    assert!(Arc::ptr_eq(
        e.stage.materials.get(blue_handle).unwrap(),
        &blue_arc
    ));
    assert!(Arc::ptr_eq(e.textures.get(texture).unwrap(), &tex));
    assert_eq!(e.render_cpu().unwrap(), desired);
    assert_eq!(e.texture_users(texture).unwrap(), 2);
    assert!(e.remove_texture(texture).is_err());
    assert!(e.remove_material(green).is_err());

    // Existing whole-node operation continues changing both parts, not
    // indexed semantics, and never detaches skin/morph/layer metadata.
    e.set_node_material(a, red).unwrap();
    assert_eq!(e.node_materials(a).unwrap(), [red, red]);
    assert_eq!(e.stage.node_bindings(an)[1].skin_index, Some(0));
    assert_eq!(e.stage.node_bindings(an)[1].layer_mask, 2);
    assert_eq!(e.stage.node_morph_weights(an), Some([0.5].as_slice()));
    e.remove_node(peer).unwrap();
    e.remove_material(green).unwrap();
    e.remove_material(blue).unwrap();
    e.remove_texture(texture).unwrap();
    assert_eq!(e.node_geometries(a).unwrap(), [left, right]);
}
