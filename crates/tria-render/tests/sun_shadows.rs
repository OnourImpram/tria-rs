//! Sun shadows of the CPU renderer: none where nothing stands in the way, and none that start
//! away from their object.
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{CsmSettings, Material, SoftwareFramebuffer, Stage, Sun};
use tria_scene::Node;

const SIZE: [u32; 2] = [180, 120];

fn add(stage: &mut Stage, mesh: MeshData, at: Vec3, turn: Quat) {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        roughness: 1.0,
        ..Default::default()
    });
    let mut node = Node::new("");
    node.transform_mut().set_translation(at);
    node.transform_mut().set_rotation(turn);
    let node = stage.scene.add_root(node).unwrap();
    stage.attach(node, mesh, material).unwrap();
}

fn picture(stage: &Stage, eye: Vec3, up: Vec3, far: f32) -> SoftwareFramebuffer {
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, up).unwrap();
    let projection = Mat4::perspective_rh_zo(0.9, 1.5, 0.1, far).unwrap();
    let frame = stage.extract_with_camera(view, projection, eye, true);
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render(&frame.unwrap()).unwrap();
    image
}

#[test]
fn a_lone_plane_has_no_stripes_at_any_sun_height_and_distance() {
    let slanted = Vec3::new(0.4, 0.8, 0.5).try_normalize().unwrap();
    let mut worst = (0, String::new());
    for normal in [Vec3::Y, slanted] {
        let across = Vec3::Z.cross(normal).try_normalize().unwrap();
        let along = normal.cross(across);
        let turn = Quat::from_basis(across, along, normal).unwrap();
        for distance in [5.0_f32, 30.0, 100.0, 1000.0] {
            for degrees in [3.0_f32, 6.0, 9.0, 12.0, 20.0, 40.0, 70.0] {
                for turned in [0.0_f32, 0.8, 2.9] {
                    let mut stage = Stage::default();
                    let side = distance.max(20.0) * 2.0;
                    let plane = MeshData::plane(side, side).unwrap();
                    add(&mut stage, plane, Vec3::ZERO, turn);
                    let height = degrees.to_radians();
                    let flat = across * turned.cos() + along * turned.sin();
                    stage.lights.sun = Some(Sun {
                        direction: normal * height.sin() + flat * height.cos(),
                        color: [1.5 / height.sin(); 3],
                    });
                    let eye = across * 3.0 + along * 5.0 + normal * 1.8;
                    let lit = picture(&stage, eye, normal, distance * 2.0);
                    stage.csm = Some(CsmSettings {
                        max_distance: distance,
                        ..Default::default()
                    });
                    let shaded = picture(&stage, eye, normal, distance * 2.0);
                    let pairs = lit.pixels().iter().zip(shaded.pixels());
                    let dark = pairs.filter(|(a, b)| a[0].abs_diff(b[0]) > 1).count();
                    if dark > worst.0 {
                        let view = format!("{degrees} degrees, distance {distance}, {normal:?}");
                        worst = (dark, view);
                    }
                }
            }
        }
    }
    assert_eq!(worst.0, 0, "pixels in shadow at {}", worst.1);
}

/// A shadow starts at the foot of its box, however long it is.
#[test]
fn a_shadow_touches_its_object() {
    let down = Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap();
    for degrees in [10.0_f32, 25.0, 45.0, 65.0] {
        let mut stage = Stage::default();
        add(
            &mut stage,
            MeshData::plane(40.0, 40.0).unwrap(),
            Vec3::ZERO,
            down,
        );
        let height = degrees.to_radians();
        stage.lights.sun = Some(Sun {
            direction: Vec3::new(-height.cos(), height.sin(), 0.0),
            color: [3.0 / height.sin(); 3],
        });
        stage.csm = Some(CsmSettings::default());
        // Straight from above, so columns are steps along X.
        let eye = Vec3::Y * 8.0;
        let bare = picture(&stage, eye, Vec3::Z, 60.0);
        let cube = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
        add(&mut stage, cube, Vec3::Y * 0.5, Quat::IDENTITY);
        let image = picture(&stage, eye, Vec3::Z, 60.0);
        let row = (SIZE[1] / 2 * SIZE[0]) as usize;
        let scale = SIZE[1] as f32 * 0.5 / (0.45_f32.tan() * 8.0);
        // The view is mirrored or not, so look on the side that got darker.
        let dark = |units: f32| {
            [-1.0, 1.0].iter().any(|side| {
                let column = (SIZE[0] as f32 * 0.5 + side * units * scale) as usize;
                let [now, before] = [&image, &bare].map(|i| i.pixels()[row + column][0]);
                now + 40 < before
            })
        };
        let reach = 0.5 + 1.0 / height.tan();
        // The top of the box hides the floor up to about 0.58 units from the middle.
        for step in 0..20 {
            let at = 0.66 + (reach.min(5.0) - 0.2 - 0.66) * step as f32 / 19.0;
            assert!(dark(at), "light at {at} units, sun at {degrees} degrees");
        }
        assert!(reach > 5.0 || !dark(reach + 0.3), "{degrees} degrees");
    }
}
