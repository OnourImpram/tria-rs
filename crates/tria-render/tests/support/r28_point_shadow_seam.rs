//! Shared exact point-light cube-face/receiver oracle (CPU and actual GPU).
use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    CsmSettings, Draw, Frame, LightShadow, Material, NodeShadows, PointLight, SpotLight,
};
use tria_scene::{Node, Scene};

pub const SIZE: u32 = 101;
pub const RESOLUTION: u32 = 64;
pub const LIGHT: Vec3 = Vec3::new(0., 4., 0.);

#[derive(Clone, Copy, Debug)]
pub struct Case {
    pub name: &'static str,
    pub x: f32,
    pub normal: Vec3,
    pub spot: bool,
}

pub const CASES: [Case; 5] = [
    Case {
        name: "tilted seam +X",
        x: 3.95,
        normal: Vec3::new(0.6, 0.8, 0.),
        spot: false,
    },
    Case {
        name: "tilted seam -X",
        x: -3.95,
        normal: Vec3::new(-0.6, 0.8, 0.),
        spot: false,
    },
    Case {
        name: "away from seam",
        x: 3.2,
        normal: Vec3::new(0.6, 0.8, 0.),
        spot: false,
    },
    Case {
        name: "horizontal floor with overscan",
        x: 3.95,
        normal: Vec3::Y,
        spot: false,
    },
    Case {
        name: "same tilted receiver, spot",
        x: 3.95,
        normal: Vec3::new(0.6, 0.8, 0.),
        spot: true,
    },
];

/// The blocker is a camera-culled shadow caster. The earlier real CLI scene
/// with the same material, geometry and camera independently showed it outside
/// the camera viewport and exactly equal unshadowed/open receiver pixels.
pub fn frame(case: Case, blocked: bool, shadow: bool) -> Frame {
    let target = Vec3::new(case.x, 0., 0.);
    let eye = target + case.normal * 3.;
    let view = Mat4::look_at_rh(eye, target, Vec3::Z).unwrap();
    let projection = Mat4::perspective_rh_zo(0.4, 1., 0.1, 40.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 0., 0., 1.];
    frame.ambient = [0.; 3];
    frame.lights.sun = None;
    frame.csm = Some(CsmSettings {
        resolution: RESOLUTION,
        max_distance: 20.,
        ..Default::default()
    });
    let point = PointLight {
        position: LIGHT,
        color: [1.; 3],
        intensity: 800.,
        range: 30.,
    };
    if case.spot {
        frame.lights.spots.push(SpotLight {
            position: LIGHT,
            direction: (target - LIGHT).try_normalize().unwrap(),
            color: point.color,
            intensity: point.intensity,
            range: point.range,
            inner_angle: 0.5,
            outer_angle: 0.7,
        });
        if shadow {
            frame.lights.spot_shadows.push(LightShadow::default());
        }
    } else {
        frame.lights.points.push(point);
        if shadow {
            frame.lights.point_shadows.push(LightShadow::default());
        }
    }
    let mut scene = Scene::new();
    let material = Arc::new(Material {
        roughness: 1.,
        base_color: [1.; 4],
        ..Default::default()
    });
    let receiver = scene.add_root(Node::new("receiver")).unwrap();
    let rotation =
        Quat::from_axis_angle(Vec3::Z.cross(case.normal), std::f32::consts::FRAC_PI_2).unwrap();
    let model = Mat4::from_translation(target)
        .mul_mat4(Mat4::from_quat(rotation).unwrap())
        .mul_mat4(Mat4::from_scale(Vec3::new(0.8, 0.8, 1.)));
    frame.draws.push(
        Draw::new(
            receiver,
            Arc::new(MeshData::plane(2., 2.).unwrap()),
            material.clone(),
            model,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: true,
        }),
    );
    if blocked {
        let blocker = scene.add_root(Node::new("blocker")).unwrap();
        frame.shadow_casters.push(
            Draw::new(
                blocker,
                Arc::new(MeshData::cuboid(1.5, 1.5, 1.5).unwrap()),
                material,
                Mat4::from_translation(Vec3::new(case.x.signum() * 2., 2., 0.)),
            )
            .unwrap()
            .with_shadows(NodeShadows {
                cast: true,
                receive: false,
            }),
        );
    }
    frame
}

/// Collect all red/green controls before failing so a red adapter does not
/// prevent the ordinary controls and mirrored cube face from being measured.
pub fn check_pixels(
    case: Case,
    open: [u8; 4],
    unshadowed: [u8; 4],
    blocked: [u8; 4],
    failures: &mut Vec<String>,
) {
    let result = format!(
        "{}: open={open:?} blocker_no_shadow={unshadowed:?} blocked={blocked:?}",
        case.name
    );
    eprintln!("{result}");
    if open[0] <= 100 || open != unshadowed || blocked != [0, 0, 0, 255] {
        failures.push(result);
    }
}
