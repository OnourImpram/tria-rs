//! Shadows of point and spot lights, and rectangular area lights, in the CPU renderer.
use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    CsmSettings, Frame, FrameError, LightShadow, Material, NodeShadows, PointLight, RectAreaLight,
    SoftwareFramebuffer, SpotLight, Stage, Sun, Texture,
};
use tria_scene::{Node, NodeId};

const SIZE: u32 = 160;

fn add(stage: &mut Stage, mesh: MeshData, material: Material, at: Vec3) -> NodeId {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let mut node = Node::new("object");
    node.transform_mut().set_translation(at);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
    node
}

/// White floor at height 0 without any light.
fn floor() -> Stage {
    let mut stage = Stage::default();
    stage.lights.sun = None;
    add(
        &mut stage,
        MeshData::cuboid(12.0, 1.0, 12.0).unwrap(),
        Material {
            roughness: 1.0,
            ..Default::default()
        },
        Vec3::Y * -0.5,
    );
    stage
}

fn lamp() -> SpotLight {
    SpotLight {
        position: Vec3::new(0.0, 6.0, 0.0),
        direction: -Vec3::Y,
        color: [1.0; 3],
        intensity: 60.0,
        range: 20.0,
        inner_angle: 0.6,
        outer_angle: 0.7,
    }
}

fn bulb() -> PointLight {
    PointLight {
        position: Vec3::new(0.0, 4.0, 0.0),
        color: [1.0; 3],
        intensity: 40.0,
        range: 30.0,
    }
}

/// Looks straight down, so world X and Z map to the image.
fn above(stage: &Stage, half: f32, cull: bool) -> Frame {
    let eye = Vec3::Y * 20.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, -Vec3::Z).unwrap();
    let projection = Mat4::orthographic_rh_zo(-half, half, -half, half, 0.1, 40.0).unwrap();
    let mut frame = stage
        .extract_with_camera(view, projection, eye, cull)
        .unwrap();
    frame.ambient = [0.0; 3];
    frame
}

struct Picture(Vec<[u8; 4]>, f32);

impl Picture {
    fn new(frame: &Frame, half: f32) -> Self {
        let mut image = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        image.render(frame).unwrap();
        Self(image.pixels().to_vec(), half)
    }

    fn at(&self, x: f32, z: f32) -> u8 {
        let to_pixel = |v: f32| ((v / self.1 * 0.5 + 0.5) * SIZE as f32) as usize;
        self.0[to_pixel(z) * SIZE as usize + to_pixel(x)][0]
    }
}

fn shadow(light: usize) -> LightShadow {
    LightShadow {
        light,
        ..Default::default()
    }
}

#[test]
fn a_spot_shadow_is_dark_behind_the_blocker_and_nowhere_else() {
    let mut stage = floor();
    // Two by two at half the height of the lamp shades four by four on the floor. The
    // camera sits above, so test points beside the plate itself.
    add(
        &mut stage,
        MeshData::cuboid(2.0, 0.1, 2.0).unwrap(),
        Material::default(),
        Vec3::new(0.0, 3.0, 0.0),
    );
    stage.lights.spots.push(lamp());
    let open = Picture::new(&above(&stage, 5.0, true), 5.0);
    stage.lights.spot_shadows.push(shadow(0));
    let shaded = Picture::new(&above(&stage, 5.0, true), 5.0);
    for (x, z) in [(1.5, 0.0), (-1.5, 0.3), (0.2, 1.8), (1.8, -1.8)] {
        assert!(open.at(x, z) > 90, "({x}, {z}) was {}", open.at(x, z));
        assert_eq!(shaded.at(x, z), 0, "({x}, {z}) lies behind the plate");
    }
    for (x, z) in [(2.4, 0.0), (0.0, -2.4), (2.4, 2.4), (-3.5, 0.0), (3.0, 1.0)] {
        assert!(open.at(x, z) > 60, "({x}, {z}) was {}", open.at(x, z));
        assert_eq!(shaded.at(x, z), open.at(x, z), "({x}, {z}) is in the open");
    }
    // The lit top of the plate does not shade itself.
    assert_eq!(shaded.at(0.3, 0.3), open.at(0.3, 0.3));
}

#[test]
fn an_unblocked_floor_has_no_stripes() {
    let mut stage = floor();
    stage.lights.spots.push(SpotLight {
        position: Vec3::new(5.0, 1.5, 0.0),
        direction: Vec3::new(-1.0, -0.25, 0.0),
        ..lamp()
    });
    stage.lights.points.push(bulb());
    let open = Picture::new(&above(&stage, 5.0, true), 5.0);
    stage.lights.spot_shadows.push(shadow(0));
    stage.lights.point_shadows.push(shadow(0));
    for csm in [None, Some(128)] {
        stage.csm = csm.map(|resolution| CsmSettings {
            resolution,
            ..Default::default()
        });
        let shaded = Picture::new(&above(&stage, 5.0, true), 5.0);
        assert!(
            shaded.0 == open.0,
            "maps of {csm:?} texels change the floor"
        );
    }
}

#[test]
fn a_point_light_casts_shadows_in_every_direction() {
    let mut stage = floor();
    stage.lights.points.push(PointLight {
        position: Vec3::new(0.0, 2.0, 0.0),
        ..bulb()
    });
    // Posts around the light, one on each side of the cube, and two over the cube edges.
    let posts = [
        (2.0, 0.0),
        (-2.0, 0.0),
        (0.0, 2.0),
        (0.0, -2.0),
        (1.6, 1.6),
        (-1.6, 1.6),
    ];
    for (x, z) in posts {
        add(
            &mut stage,
            MeshData::cuboid(0.6, 1.5, 0.6).unwrap(),
            Material::default(),
            Vec3::new(x, 0.75, z),
        );
    }
    let open = Picture::new(&above(&stage, 5.0, true), 5.0);
    stage.lights.point_shadows.push(shadow(0));
    let shaded = Picture::new(&above(&stage, 5.0, true), 5.0);
    for (x, z) in posts {
        let (bx, bz) = (x * 1.6, z * 1.6);
        assert!(open.at(bx, bz) > 60);
        assert_eq!(shaded.at(bx, bz), 0, "behind the post at ({x}, {z})");
    }
    for (x, z) in [
        (1.0, 0.0),
        (0.0, 0.0),
        (3.0, -3.0),
        (-3.0, -3.0),
        (3.2, 1.3),
    ] {
        assert_eq!(shaded.at(x, z), open.at(x, z), "({x}, {z}) is in the open");
    }
}

#[test]
fn culling_does_not_change_local_shadows() {
    let mut stage = floor();
    stage.lights.spots.push(SpotLight {
        position: Vec3::new(9.0, 5.0, 0.0),
        direction: Vec3::new(-9.0, -5.0, 0.0),
        intensity: 200.0,
        range: 40.0,
        ..lamp()
    });
    stage.lights.points.push(PointLight {
        intensity: 4.0,
        ..bulb()
    });
    // Both stand outside the picture, and only the first one shades it.
    let blocker = add(
        &mut stage,
        MeshData::cuboid(0.4, 2.0, 2.0).unwrap(),
        Material::default(),
        Vec3::new(4.5, 2.5, 0.0),
    );
    add(
        &mut stage,
        MeshData::cuboid(1.0, 1.0, 1.0).unwrap(),
        Material::default(),
        Vec3::new(0.0, 0.5, 30.0),
    );
    assert!(above(&stage, 2.0, true).shadow_casters.is_empty());
    stage.lights.spot_shadows.push(shadow(0));
    let culled = above(&stage, 2.0, true);
    let full = above(&stage, 2.0, false);
    assert_eq!((culled.draws.len(), culled.shadow_casters.len()), (1, 1));
    assert_eq!(full.draws.len(), 3);
    let picture = Picture::new(&culled, 2.0);
    assert!(picture.0 == Picture::new(&full, 2.0).0);

    stage.detach(blocker);
    let open = Picture::new(&above(&stage, 2.0, true), 2.0);
    assert!(u32::from(picture.at(0.0, 0.0)) + 40 < u32::from(open.at(0.0, 0.0)));
}

#[test]
fn fully_masked_blocker_casts_no_local_shadow() {
    let mut stage = floor();
    stage.lights.spots.push(SpotLight {
        position: Vec3::new(9.0, 5.0, 0.0),
        direction: Vec3::new(-9.0, -5.0, 0.0),
        intensity: 200.0,
        range: 40.0,
        ..lamp()
    });
    stage.lights.spot_shadows.push(shadow(0));
    let open = Picture::new(&above(&stage, 2.0, false), 2.0);
    let blocker = add(
        &mut stage,
        MeshData::cuboid(0.4, 2.0, 2.0).unwrap(),
        Material {
            alpha_cutoff: Some(1.0_f32.next_up()),
            ..Default::default()
        },
        Vec3::new(4.5, 2.5, 0.0),
    );
    let masked = above(&stage, 2.0, false);
    assert_eq!(masked.draws.len(), 2);
    assert!(above(&stage, 2.0, true).shadow_casters.is_empty());
    assert_eq!(Picture::new(&masked, 2.0).0, open.0);
    stage.detach(blocker);
    add(
        &mut stage,
        MeshData::cuboid(0.4, 2.0, 2.0).unwrap(),
        Material {
            alpha_cutoff: Some(0.5),
            ..Default::default()
        },
        Vec3::new(4.5, 2.5, 0.0),
    );
    let shaded = Picture::new(&above(&stage, 2.0, false), 2.0);
    assert!(u32::from(shaded.at(0.0, 0.0)) + 40 < u32::from(open.at(0.0, 0.0)));
}

#[test]
fn masked_blockers_let_light_through_their_holes() {
    let mut stage = floor();
    stage.lights.spots.push(lamp());
    stage.lights.spot_shadows.push(shadow(0));
    // The left half of the texture is a hole.
    let texture = Texture::new(2, 1, vec![255, 255, 255, 0, 255, 255, 255, 255])
        .unwrap()
        .with_address_modes(
            tria_render::AddressMode::ClampToEdge,
            tria_render::AddressMode::ClampToEdge,
        );
    let mesh = MeshData::plane(2.0, 2.0)
        .unwrap()
        .transformed(
            Mat4::from_quat(Quat::from_axis_angle(Vec3::X, -1.570_796_4).unwrap()).unwrap(),
        )
        .unwrap();
    add(
        &mut stage,
        mesh,
        Material {
            texture: Some(Arc::new(texture)),
            alpha_cutoff: Some(0.5),
            double_sided: true,
            ..Default::default()
        },
        Vec3::new(0.0, 3.0, 0.0),
    );
    let picture = Picture::new(&above(&stage, 5.0, true), 5.0);
    assert!(picture.at(-1.5, 0.0) > 90, "{}", picture.at(-1.5, 0.0));
    assert_eq!(picture.at(1.5, 0.0), 0);
}

#[test]
fn blockers_that_reach_behind_the_lamp_are_clipped() {
    // A wall from below the lamp to far above it crosses the near plane.
    let mut stage = floor();
    stage.lights.spots.push(lamp());
    stage.lights.spot_shadows.push(shadow(0));
    add(
        &mut stage,
        MeshData::cuboid(0.2, 14.0, 12.0).unwrap(),
        Material::default(),
        Vec3::new(0.6, 8.0, 0.0),
    );
    let picture = Picture::new(&above(&stage, 5.0, true), 5.0);
    assert!(picture.at(-2.0, 0.0) > 60);
    assert_eq!(picture.at(3.0, 0.0), 0);
    assert_eq!(picture.at(4.0, 3.0), 0);
}

#[test]
fn an_area_light_lights_the_floor_by_its_form_factor() {
    let mut stage = floor();
    let light = RectAreaLight {
        position: Vec3::new(0.5, 1.5, 0.0),
        orientation: Quat::from_axis_angle(Vec3::X, -1.570_796_4).unwrap(),
        width: 2.0,
        height: 1.0,
        intensity: 0.8,
        ..Default::default()
    };
    stage.lights.rects.push(light);
    let picture = Picture::new(&above(&stage, 5.0, true), 5.0);
    for (x, z) in [(0.0, 0.0), (1.5, 0.5), (-2.0, 1.0), (3.0, -3.0)] {
        let share = light.form_factor(Vec3::new(x, 0.0, z), Vec3::Y);
        let byte = picture.at(x, z);
        // White, reflectance 0.04 at the surface. Reinhard and sRGB are undone here.
        let encoded = f32::from(byte) / 255.0;
        let mapped = ((encoded + 0.055) / 1.055).powf(2.4);
        let radiance = mapped / (1.0 - mapped);
        let expected = share * 0.8;
        assert!(
            (radiance / expected - 1.0).abs() < 0.08,
            "({x}, {z}) reflects {radiance} instead of about {expected}"
        );
    }
    // The back stays dark.
    stage.lights.rects[0].orientation = Quat::from_axis_angle(Vec3::X, 1.570_796_4).unwrap();
    let back = Picture::new(&above(&stage, 5.0, true), 5.0);
    assert_eq!(back.at(0.0, 0.0), 0);
}

#[test]
fn bad_settings_fail_the_frame() {
    let mut stage = floor();
    stage.lights.spot_shadows.push(shadow(0));
    let error = stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap_err();
    assert!(matches!(error, FrameError::Lighting(_)));
    assert_eq!(
        error.to_string(),
        "invalid lighting: `lights.spot_shadows.light` is 0, expected the index of a light in the same rig"
    );
}

/// A floor and a plate above it, which shades the floor beside itself on all four sides.
fn plate(stage: &mut Stage) -> [NodeId; 2] {
    let floor = stage.scene.roots()[0];
    let plate = MeshData::cuboid(2.0, 0.1, 2.0).unwrap();
    let plate = add(stage, plate, Material::default(), Vec3::Y * 3.0);
    [floor, plate]
}

#[test]
fn a_node_can_stay_out_of_every_kind_of_shadow() {
    type Light = fn(&mut Stage);
    let sun = |stage: &mut Stage| {
        // The shadow of the plate moves by 2.4 along X.
        stage.lights.sun = Some(Sun {
            direction: Vec3::new(-0.8, 1.0, 0.0),
            color: [3.0; 3],
        });
        stage.csm = Some(CsmSettings::default());
    };
    let spot = |stage: &mut Stage| {
        stage.lights.spots.push(lamp());
        stage.lights.spot_shadows.push(shadow(0));
    };
    let point = |stage: &mut Stage| {
        stage.lights.points.push(bulb());
        stage.lights.point_shadows.push(shadow(0));
    };
    let lights: [(_, Light, f32); 3] = [
        ("sun", sun, 2.4),
        ("spot", spot, 1.5),
        ("point", point, 1.5),
    ];
    for (name, light, x) in lights {
        let mut stage = floor();
        let [floor, plate] = plate(&mut stage);
        light(&mut stage);
        let shot = |stage: &Stage| Picture::new(&above(stage, 5.0, true), 5.0);
        assert_eq!(
            shot(&stage).at(x, 0.0),
            0,
            "{name}: the plate shades the floor"
        );
        let mut without = floor_only(&stage);
        let open = shot(&without).at(x, 0.0);
        assert!(open > 60, "{name}");

        let no_cast = NodeShadows {
            cast: false,
            ..Default::default()
        };
        let no_receive = NodeShadows {
            receive: false,
            ..Default::default()
        };
        stage.set_node_shadows(plate, no_cast).unwrap();
        assert_eq!(
            shot(&stage).at(x, 0.0),
            open,
            "{name}: the plate casts none"
        );
        stage.set_node_shadows(plate, no_receive).unwrap();
        assert_eq!(shot(&stage).at(x, 0.0), 0, "{name}: it still casts one");
        stage
            .set_node_shadows(plate, NodeShadows::default())
            .unwrap();
        stage.set_node_shadows(floor, no_receive).unwrap();
        assert_eq!(
            shot(&stage).at(x, 0.0),
            open,
            "{name}: the floor ignores it"
        );
        let alone = without.scene.roots()[0];
        without.set_node_shadows(alone, no_cast).unwrap();
        assert_eq!(shot(&without).at(x, 0.0), open);
    }
}

/// The same lights over the floor alone.
fn floor_only(stage: &Stage) -> Stage {
    let mut copy = floor();
    copy.lights = stage.lights.clone();
    copy.csm = stage.csm;
    copy
}
