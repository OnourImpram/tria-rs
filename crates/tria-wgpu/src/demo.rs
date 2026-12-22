//! Procedural kinetic sculpture shared by the native, browser and still-image examples.
//! Enable the demo feature. No downloaded textures or external model files are required.

use std::{error::Error, f32::consts::TAU, sync::Arc};
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{CsmSettings, Frame, FrameError, Handle, Material, Stage, Texture};
use tria_scene::{Node, NodeId, Transform};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

/// Camera angles are in radians and distance is in scene units.
#[derive(Clone, Copy, Debug)]
pub struct Orbit {
    /// Horizontal angle around +Y.
    pub yaw: f32,
    /// Elevation above the horizon.
    pub pitch: f32,
    /// Distance at a landscape aspect ratio.
    pub distance: f32,
}

impl Default for Orbit {
    fn default() -> Self {
        Self {
            yaw: 0.38,
            pitch: 0.37,
            distance: 9.45,
        }
    }
}

/// A small mechanical orrery with rotating arms, an etched globe, brass rings,
/// a stepped plinth and sixty radial inlays sharing one cuboid mesh.
pub struct Orrery {
    stage: Stage,
    globe: NodeId,
    arms: Vec<(NodeId, f32, f32)>,
}

fn part(
    stage: &mut Stage,
    parent: NodeId,
    name: &str,
    mesh: Handle<MeshData>,
    material: Handle<Material>,
    transform: Transform,
) -> Result<NodeId> {
    let mut node = Node::new(name);
    *node.transform_mut() = transform;
    let id = stage.scene.add_child(parent, node)?;
    stage.attach(id, mesh, material)?;
    Ok(id)
}

fn paint([r, g, b]: [f32; 3], metallic: f32, roughness: f32) -> Material {
    Material {
        base_color: [r, g, b, 1.0],
        metallic,
        roughness,
        ..Default::default()
    }
}

fn etched_globe() -> Result<Texture> {
    let mut rgba = Vec::with_capacity(1024 * 512 * 4);
    for y in 0_i32..512 {
        for x in 0..1024 {
            let u = x as f32 * TAU / 1024.0;
            let v = y as f32 * TAU / 512.0;
            let wave = 0.47 * (4.0 * u + v).sin()
                + 0.32 * (9.0 * u - 2.0 * v).cos()
                + 0.21 * (16.0 * u + 5.0 * v).sin();
            let contour = ((v * 3.0 + wave * 1.75).sin() * 0.5 + 0.5).powf(1.4);
            let y0 = (y - 256).unsigned_abs();
            let ink = if y0 <= 2 || y0 == 10 || y0 == 48 || y0 == 160 {
                [255, 221, 143]
            } else if (x % 64 < 2 && y0 < 220) || y % 64 == 0 {
                [76, 159, 160]
            } else {
                [
                    12 + (12.0 * contour) as u8,
                    69 + (75.0 * contour) as u8,
                    89 + (57.0 * contour) as u8,
                ]
            };
            rgba.extend_from_slice(&ink);
            rgba.push(255);
        }
    }
    Ok(Texture::new(1024, 512, rgba)?)
}

impl Orrery {
    /// Create the indexed meshes, procedural base map and scene hierarchy once.
    pub fn new() -> Result<Self> {
        let mut stage = Stage::default();
        let root = stage.scene.add_root(Node::new("Orrery"))?;
        let brass = stage.materials.insert(paint([1.0, 0.55, 0.19], 0.64, 0.31));
        let midnight = stage
            .materials
            .insert(paint([0.024, 0.058, 0.085], 0.25, 0.42));
        let ivory = stage
            .materials
            .insert(paint([0.79, 0.76, 0.65], 0.08, 0.56));
        let cylinder = stage.meshes.insert(MeshData::cylinder(1.0, 1.0, 144)?);
        let sphere = stage.meshes.insert(MeshData::uv_sphere(1.0, 80, 40)?);
        let marker = stage.meshes.insert(MeshData::cuboid(1.0, 1.0, 1.0)?);
        let ring = stage.meshes.insert(MeshData::torus(1.0, 0.017, 160, 16)?);
        for (radius, height, y, material) in [
            (2.61, 0.17, -0.30, midnight),
            (2.70, 0.045, -0.194, brass),
            (2.79, 0.16, -0.092, ivory),
            (2.69, 0.025, 0.0, brass),
            (2.65, 0.03, 0.012, midnight),
            (2.20, 0.018, 0.03, brass),
            (2.17, 0.025, 0.036, ivory),
            (0.51, 0.14, 0.12, midnight),
            (0.39, 0.05, 0.215, brass),
            (0.16, 0.22, 0.34, midnight),
            (0.075, 1.38, 1.12, brass),
        ] {
            part(
                &mut stage,
                root,
                "Spindle",
                cylinder,
                material,
                Transform::new(
                    Vec3::Y * y,
                    Quat::IDENTITY,
                    Vec3::new(radius, height, radius),
                ),
            )?;
        }
        for i in 0..60 {
            let angle = i as f32 * TAU / 60.0;
            let (sin, cos) = angle.sin_cos();
            let major = i % 5 == 0;
            let scale = if major {
                Vec3::new(0.05, 0.025, 0.24)
            } else {
                Vec3::new(0.022, 0.016, 0.10)
            };
            part(
                &mut stage,
                root,
                "Division",
                marker,
                if major { brass } else { ivory },
                Transform::new(
                    Vec3::new(2.43 * sin, 0.034, 2.43 * cos),
                    Quat::from_axis_angle(Vec3::Y, angle).unwrap(),
                    scale,
                ),
            )?;
        }
        let center = Vec3::Y * 2.42;
        let enamel = stage.materials.insert(Material {
            texture: Some(Arc::new(etched_globe()?)),
            ..paint([1.0; 3], 0.11, 0.34)
        });
        let globe = part(
            &mut stage,
            root,
            "Enamel globe",
            sphere,
            enamel,
            Transform::new(center, Quat::IDENTITY, Vec3::ONE * 0.92),
        )?;
        let mut arms = Vec::new();
        for (radius, slope, azimuth, phase, speed, size, color) in [
            (1.34, 0.50, 0.22, 0.42, 0.68, 0.18, [0.97, 0.55, 0.08]),
            (1.84, -0.91, 0.91, 2.58, -0.43, 0.26, [0.98, 0.17, 0.07]),
            (2.34, 1.20, -0.66, 4.34, 0.26, 0.21, [0.20, 0.79, 0.73]),
        ] {
            let mut orbit = Node::new("Inclination");
            *orbit.transform_mut() = Transform::new(
                center,
                Quat::from_axis_angle(Vec3::Y, azimuth).unwrap()
                    * Quat::from_axis_angle(Vec3::X, slope).unwrap(),
                Vec3::ONE,
            );
            let orbit = stage.scene.add_child(root, orbit)?;
            part(
                &mut stage,
                orbit,
                "Track",
                ring,
                brass,
                Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::ONE * radius),
            )?;
            let arm = stage.scene.add_child(orbit, Node::new("Rotating arm"))?;
            let glaze = stage.materials.insert(paint(color, 0.14, 0.27));
            part(
                &mut stage,
                arm,
                "Planet",
                sphere,
                glaze,
                Transform::new(Vec3::X * radius, Quat::IDENTITY, Vec3::ONE * size),
            )?;
            part(
                &mut stage,
                arm,
                "Counterweight",
                sphere,
                ivory,
                Transform::new(Vec3::X * -radius, Quat::IDENTITY, Vec3::ONE * 0.095),
            )?;
            arms.push((arm, phase, speed));
        }
        Ok(Self { stage, globe, arms })
    }

    /// Animate local rotations and extract a frame including off-camera shadow casters.
    pub fn frame(
        &mut self,
        aspect: f32,
        seconds: f32,
        camera: Orbit,
    ) -> std::result::Result<Frame, FrameError> {
        if !seconds.is_finite()
            || !aspect.is_finite()
            || aspect <= 0.0
            || !camera.yaw.is_finite()
            || !camera.pitch.is_finite()
            || !camera.distance.is_finite()
        {
            return Err(FrameError::InvalidCamera);
        }
        let mut spin = |id, angle| {
            let q = Quat::from_axis_angle(Vec3::Y, angle).ok_or(FrameError::Transform(id))?;
            self.stage
                .scene
                .node_mut(id)
                .ok_or(FrameError::Transform(id))?
                .transform_mut()
                .set_rotation(q);
            Ok::<(), FrameError>(())
        };
        spin(self.globe, seconds * 0.18)?;
        for &(arm, phase, speed) in &self.arms {
            spin(arm, phase + seconds * speed)?;
        }
        let (vertical, horizontal) = camera.pitch.clamp(-1.4, 1.4).sin_cos();
        let (x, z) = camera.yaw.sin_cos();
        let center = Vec3::Y * 1.45;
        let distance = camera.distance.clamp(4.5, 22.0) / aspect.clamp(0.1, 1.0);
        let eye = center + Vec3::new(horizontal * x, vertical, horizontal * z) * distance;
        let view = Mat4::look_at_rh(eye, center, Vec3::Y).ok_or(FrameError::InvalidCamera)?;
        let projection =
            Mat4::perspective_rh_zo(0.79, aspect, 0.1, 300.0).ok_or(FrameError::InvalidCamera)?;
        let mut frame = self
            .stage
            .extract_with_camera(view, projection, eye, false)?;
        frame.clear = [0.006, 0.013, 0.024, 1.0];
        frame.sun.direction = Vec3::new(-0.43, 0.81, 0.52).try_normalize().unwrap();
        frame.sun.color = [5.6, 5.3, 5.0];
        frame.ambient = [0.39, 0.44, 0.54];
        frame.csm = Some(CsmSettings {
            cascade_count: 2,
            resolution: 2048,
            // The model reaches less than six units from its center.
            max_distance: distance + 6.0,
            ..Default::default()
        });
        Ok(frame)
    }
}
