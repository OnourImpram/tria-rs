//! Interactive Tria.rs v1.0.0 native WebGPU showcase viewer.
//!
//! Controls:
//! - Keys `1`–`9` & `0`: switch between all 10 showcase scenes
//! - `Space`: drop rigid body in Physics Sandbox (Scene 6) or toggle Play/Pause
//! - `P`: cycle Shader Graph preset (Scene 8) or Particle preset (Scene 9), or toggle Pause
//! - `T`: cycle tone-mapping operator (ACES -> AgX -> Reinhard)
//! - `B`: toggle HDR Bloom
//! - `R`: reset camera / physics stack
//! - Drag or arrows: orbit · Wheel: zoom · `Escape`: close
//! - `TRIA_VIEWER_FRAMES`: optional frame bound for automated tests

use std::{error::Error, f32::consts::TAU, sync::Arc, time::Instant};

use tria::animation::{apply_fabrik_to_scene, apply_two_bone_ik_to_scene};
use tria::extras::{
    LightGizmoDesc, StageLodBinding, StageLodManager, aabb_helper, attach_helper, axes_line_mesh,
    bounding_box_helper, camera_frustum_batch, grid_line_mesh, light_gizmo, push_particle_system,
    push_splat_cloud, skeleton_batch, sync_particle_system, sync_physics_to_stage,
    sync_projected_splats,
};
use tria::geometry::{
    Frustum, capsule, cone, fbm_heightmap, icosahedron, surface_nets_sdf, terrain_from_heightmap,
    torus, torus_knot,
};
use tria::lod::simplify_mesh_qem;
use tria::particles::presets as particle_presets;
use tria::physics::{PhysicsBridge, PhysicsMaterial, PhysicsWorld, RigidBody};
use tria::prelude::*;
use tria::render::{Handle, HemisphereLight};
use tria::shader::presets as shader_presets;
use tria::splats::{SplatCloud, procedural_gallery_cloud};
use tria_wgpu::{Options, Presenter, Stats};
use winit::{
    application::ApplicationHandler,
    dpi::{LogicalSize, PhysicalPosition},
    event::{ElementState, MouseButton, MouseScrollDelta, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode, PhysicalKey},
    window::{Window, WindowId},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

const ATLAS_GLB: &[u8] = include_bytes!("../../tria-assets/fixtures/gallery.glb");
const RIBBON_GLB: &[u8] = include_bytes!("../../tria-assets/fixtures/ribbon.glb");

const SCENE_TITLES: [&str; 10] = [
    "glTF PBR Gallery",
    "Physical PBR Matrix",
    "4-Cascade CSM Shadows",
    "Clustered Forward+ (64 Lights)",
    "GPU Skinning, Morph & IK",
    "6-DOF Physics Sandbox",
    "3D Gaussian Splatting",
    "Live Shader Graph",
    "Deterministic Particles",
    "SDF/fBm Terrain + QEM LOD + Octree",
];

const SHADER_NAMES: [&str; 7] = [
    "hologram",
    "marble",
    "toon",
    "water",
    "dissolve",
    "iridescent_plasma",
    "displaced_waves",
];

fn tr(v: Vec3) -> Transform {
    Transform::new(v, Quat::IDENTITY, Vec3::ONE)
}

fn attach_node(
    stage: &mut Stage,
    parent: NodeId,
    name: impl Into<String>,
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

fn hsv_to_rgb(h: f32, s: f32, v: f32) -> [f32; 3] {
    let h6 = h.rem_euclid(1.0) * 6.0;
    let c = v * s;
    let x = c * (1.0 - (h6.rem_euclid(2.0) - 1.0).abs());
    let m = v - c;
    let (r, g, b) = match h6 as u32 {
        0 => (c, x, 0.0),
        1 => (x, c, 0.0),
        2 => (0.0, c, x),
        3 => (0.0, x, c),
        4 => (x, 0.0, c),
        _ => (c, 0.0, x),
    };
    [r + m, g + m, b + m]
}

fn checker_tex(size: u32, a: [u8; 3], b: [u8; 3], tiles: u32) -> Result<Arc<Texture>> {
    let mut rgba = Vec::with_capacity((size * size * 4) as usize);
    let step = (size / tiles.max(1)).max(1);
    for y in 0..size {
        for x in 0..size {
            let rgb = if ((x / step) + (y / step)) & 1 == 0 {
                a
            } else {
                b
            };
            rgba.extend_from_slice(&rgb);
            rgba.push(255);
        }
    }
    let mut tex = Texture::new(size, size, rgba)?;
    tex.generate_mipmaps();
    Ok(Arc::new(tex))
}

#[derive(Clone, Copy, Debug)]
struct OrbitCam {
    yaw: f32,
    pitch: f32,
    distance: f32,
}

struct PhysicsSim {
    world: PhysicsWorld,
    bridge: PhysicsBridge,
    root: NodeId,
    sphere_mesh: Handle<MeshData>,
    box_mesh: Handle<MeshData>,
    capsule_mesh: Handle<MeshData>,
    materials: Vec<Handle<Material>>,
    spawned: u32,
}

struct ClusteredSim {
    points: Vec<(NodeId, f32, f32, f32)>,
    spots: Vec<(NodeId, f32)>,
}

struct IkSim {
    two_bone: [NodeId; 3],
    fabrik: Vec<NodeId>,
    target: NodeId,
}

struct SplatSim {
    cloud: SplatCloud,
    batch_idx: usize,
}

struct ShaderSim {
    preset: u32,
    nodes: Vec<(NodeId, Handle<MeshData>)>,
}

struct ParticleSim {
    preset: u32,
    system: ParticleSystem,
    batch_idx: usize,
}

struct TerrainSim {
    manager: StageLodManager,
    aabb_nodes: Vec<(NodeId, Aabb)>,
}

struct NativeScene {
    index: usize,
    stage: Stage,
    motion: Motion,
    spin: Vec<(NodeId, Vec3, f32, f32)>,
    focus: Vec3,
    default_orbit: OrbitCam,
    clear: [f32; 4],
    physics: Option<PhysicsSim>,
    clustered: Option<ClusteredSim>,
    ik: Option<IkSim>,
    splat: Option<SplatSim>,
    shader: Option<ShaderSim>,
    particles: Option<ParticleSim>,
    terrain: Option<TerrainSim>,
}

fn base_stage() -> Stage {
    let mut stage = Stage::default();
    stage.environment = Some(IblData::procedural_studio(1.05));
    stage.post_process = PostProcessConfig {
        bloom_enabled: true,
        bloom_threshold: 0.92,
        bloom_intensity: 0.28,
        ssao_enabled: true,
        ssao_radius: 0.45,
        ssao_bias: 0.025,
        ssao_intensity: 0.95,
        exposure: 1.05,
        vignette: 0.14,
        chromatic_aberration: 0.0,
        tone_map: ToneMapMode::Aces,
        fxaa_enabled: true,
        ..PostProcessConfig::default()
    };
    stage.lights.hemisphere = Some(HemisphereLight {
        sky_color: [0.30, 0.36, 0.46],
        ground_color: [0.10, 0.085, 0.07],
        intensity: 0.48,
    });
    stage
}

fn compile_preset(idx: u32) -> Result<(CustomShaderSource, Material)> {
    let i = idx % (SHADER_NAMES.len() as u32);
    let compiled = match i {
        0 => {
            let (g, o) = shader_presets::hologram();
            g.compile_wgsl(o)?
        }
        1 => {
            let (g, o) = shader_presets::marble();
            g.compile_wgsl(o)?
        }
        2 => {
            let (g, o) = shader_presets::toon();
            g.compile_wgsl(o)?
        }
        3 => {
            let (g, o) = shader_presets::water();
            g.compile_wgsl(o)?
        }
        4 => {
            let (g, o) = shader_presets::dissolve();
            g.compile_wgsl(o)?
        }
        5 => {
            let (g, o) = shader_presets::iridescent_plasma();
            g.compile_wgsl(o)?
        }
        _ => {
            let (g, o, d) = shader_presets::displaced_waves();
            g.compile_wgsl_with_displacement(o, d)?
        }
    };
    let src = tria::app::custom_shader_source(SHADER_NAMES[i as usize], &compiled, [0.0; 16]);
    let mat = Material {
        blend: matches!(i, 0 | 3 | 4),
        double_sided: matches!(i, 0 | 3 | 4 | 6),
        ..Default::default()
    };
    Ok((src, mat))
}

fn build_particles(idx: u32) -> (ParticleSystem, bool) {
    let origin = Vec3::new(0.0, 0.45, 0.0);
    let (mut sys, additive) = match idx % 4 {
        0 => (particle_presets::fire(origin, 2026), true),
        1 => (particle_presets::fountain(origin, 2026), true),
        2 => (
            particle_presets::galaxy(Vec3::new(0.0, 1.8, 0.0), 2026),
            true,
        ),
        _ => (
            particle_presets::sparks(Vec3::new(0.0, 1.1, 0.0), 2026),
            true,
        ),
    };
    for _ in 0..45 {
        sys.step(1.0 / 60.0);
    }
    (sys, additive)
}

impl NativeScene {
    fn build(index: usize) -> Result<Self> {
        let idx = index.min(9);
        match idx {
            0 => {
                let asset = tria::assets::load_gltf(ATLAS_GLB)?;
                let mut model = Imported::from_asset(&asset)?;
                model.stage.environment = Some(IblData::procedural_studio(1.1));
                model.stage.csm = Some(CsmSettings {
                    max_distance: 40.0,
                    ..Default::default()
                });
                model.stage.post_process = base_stage().post_process;
                let mut spin = Vec::new();
                for item in model.stage.scene.world_nodes()? {
                    if let Some(n) = model.stage.scene.node(item.id) {
                        match n.name() {
                            "Atlas" => spin.push((item.id, Vec3::Y, 0.0, 0.33)),
                            "Orrery" => spin.push((item.id, Vec3::Y, 0.42, 0.105)),
                            _ => {}
                        }
                    }
                }
                Ok(Self {
                    index: 0,
                    stage: model.stage,
                    motion: model.motion,
                    spin,
                    focus: Vec3::Y * 2.06,
                    default_orbit: OrbitCam {
                        yaw: 0.65,
                        pitch: 0.28,
                        distance: 9.65,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            1 => {
                let mut stage = base_stage();
                let root = stage.scene.add_root(Node::new("Physical Matrix"))?;
                let sphere = stage.meshes.insert(MeshData::uv_sphere(0.44, 32, 18)?);
                let back_mesh = stage.meshes.insert(MeshData::cuboid(9.4, 6.4, 0.14)?);
                let back_mat = stage.materials.insert(Material {
                    base_color: [0.85, 0.88, 0.94, 1.0],
                    roughness: 0.65,
                    texture: Some(checker_tex(256, [24, 30, 42], [44, 52, 66], 16)?),
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                attach_node(
                    &mut stage,
                    root,
                    "Backdrop",
                    back_mesh,
                    back_mat,
                    tr(Vec3::new(0.0, 0.0, -1.25)),
                )?;
                for row in 0..5 {
                    for col in 0..7 {
                        let t = col as f32 / 6.0;
                        let mat = match row {
                            0 => Material {
                                base_color: [0.91, 0.44, 0.16, 1.0],
                                metallic: 1.0 - t * 0.85,
                                roughness: 0.06 + t * 0.92,
                                shading_model: ShadingModel::Physical,
                                ..Default::default()
                            },
                            1 => Material {
                                base_color: [0.72, 0.11, 0.12, 1.0],
                                metallic: 0.35,
                                roughness: 0.52,
                                clearcoat: t,
                                clearcoat_roughness: 0.04 + (1.0 - t) * 0.25,
                                shading_model: ShadingModel::Physical,
                                ..Default::default()
                            },
                            2 => Material {
                                base_color: [0.12, 0.16, 0.26, 1.0],
                                roughness: 0.82,
                                sheen_color: [
                                    0.15 + 0.80 * t,
                                    0.12 + 0.62 * t,
                                    0.26 + 0.40 * (1.0 - t),
                                ],
                                sheen_roughness: 0.22 + (1.0 - t) * 0.68,
                                shading_model: ShadingModel::Physical,
                                ..Default::default()
                            },
                            3 => Material {
                                base_color: [0.22, 0.25, 0.32, 1.0],
                                metallic: 0.88,
                                roughness: 0.18,
                                iridescence: 0.25 + 0.75 * t,
                                iridescence_ior: 1.3 + 0.45 * t,
                                iridescence_thickness: 180.0 + t * 520.0,
                                shading_model: ShadingModel::Physical,
                                ..Default::default()
                            },
                            _ => Material {
                                base_color: [0.84, 0.94, 0.98, 0.35 + (1.0 - t) * 0.45],
                                roughness: 0.05 + (1.0 - t) * 0.22,
                                ior: 1.15 + t * 0.85,
                                transmission: 0.25 + 0.72 * t,
                                shading_model: ShadingModel::Physical,
                                ..Default::default()
                            },
                        };
                        let mh = stage.materials.insert(mat);
                        attach_node(
                            &mut stage,
                            root,
                            format!("Sphere {row}-{col}"),
                            sphere,
                            mh,
                            tr(Vec3::new(
                                (col as f32 - 3.0) * 1.15,
                                (2.0 - row as f32) * 1.12,
                                0.0,
                            )),
                        )?;
                    }
                }
                Ok(Self {
                    index: 1,
                    stage,
                    motion: Motion::default(),
                    spin: vec![(root, Vec3::Y, 0.0, 0.06)],
                    focus: Vec3::ZERO,
                    default_orbit: OrbitCam {
                        yaw: 0.08,
                        pitch: 0.08,
                        distance: 12.8,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            2 => {
                let mut stage = base_stage();
                stage.csm = Some(CsmSettings {
                    cascade_count: 4,
                    lambda: 0.65,
                    resolution: 1024,
                    max_distance: 68.0,
                    depth_bias: 0.0015,
                    normal_bias: 0.025,
                    softness: 0.0,
                });
                let root = stage.scene.add_root(Node::new("CSM Courtyard"))?;
                let floor_mat = stage.materials.insert(Material {
                    base_color: [0.92, 0.90, 0.86, 1.0],
                    roughness: 0.78,
                    texture: Some(checker_tex(512, [68, 72, 78], [46, 50, 56], 24)?),
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let stone = stage.materials.insert(Material {
                    base_color: [0.68, 0.65, 0.60, 1.0],
                    roughness: 0.68,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let brass = stage.materials.insert(Material {
                    base_color: [0.92, 0.60, 0.20, 1.0],
                    metallic: 0.88,
                    roughness: 0.24,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let floor = stage.meshes.insert(MeshData::cuboid(48.0, 0.4, 54.0)?);
                let pillar = stage.meshes.insert(MeshData::cylinder(0.42, 6.0, 24)?);
                let arch = stage.meshes.insert(MeshData::cuboid(13.2, 0.65, 0.9)?);
                attach_node(
                    &mut stage,
                    root,
                    "Floor",
                    floor,
                    floor_mat,
                    tr(Vec3::new(0.0, -0.2, -4.0)),
                )?;
                for r in 0..8 {
                    let z = 14.0 - r as f32 * 5.0;
                    for side in [-6.0_f32, 6.0] {
                        attach_node(
                            &mut stage,
                            root,
                            "Pillar",
                            pillar,
                            stone,
                            tr(Vec3::new(side, 3.0, z)),
                        )?;
                    }
                }
                for z in [11.5_f32, -1.0, -13.5] {
                    attach_node(
                        &mut stage,
                        root,
                        "Arch",
                        arch,
                        brass,
                        tr(Vec3::new(0.0, 6.4, z)),
                    )?;
                }
                let spire = stage.meshes.insert(cone(0.55, 5.2, 6)?);
                let ring = stage.meshes.insert(torus(2.2, 0.14, 48, 16)?);
                attach_node(
                    &mut stage,
                    root,
                    "Spire",
                    spire,
                    brass,
                    tr(Vec3::new(0.0, 2.8, 1.5)),
                )?;
                let ring_node = attach_node(
                    &mut stage,
                    root,
                    "Ring",
                    ring,
                    brass,
                    tr(Vec3::new(0.0, 3.6, 1.5)),
                )?;
                Ok(Self {
                    index: 2,
                    stage,
                    motion: Motion::default(),
                    spin: vec![(ring_node, Vec3::Y, 0.0, 0.35)],
                    focus: Vec3::new(0.0, 2.2, -1.5),
                    default_orbit: OrbitCam {
                        yaw: 0.56,
                        pitch: 0.42,
                        distance: 21.0,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            3 => {
                let mut stage = base_stage();
                stage.environment = Some(IblData::procedural_studio(0.28));
                stage.post_process.bloom_intensity = 0.52;
                let root = stage.scene.add_root(Node::new("Clustered 64 Lights"))?;
                let floor = stage.meshes.insert(MeshData::cuboid(24.0, 0.3, 24.0)?);
                let floor_mat = stage.materials.insert(Material {
                    base_color: [0.16, 0.18, 0.22, 1.0],
                    metallic: 0.55,
                    roughness: 0.32,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                attach_node(
                    &mut stage,
                    root,
                    "Floor",
                    floor,
                    floor_mat,
                    tr(Vec3::new(0.0, -0.15, 0.0)),
                )?;
                let knot_mesh = stage.meshes.insert(torus_knot(1.35, 0.34, 96, 20, 3, 2)?);
                let chrome = stage.materials.insert(Material {
                    base_color: [0.84, 0.86, 0.90, 1.0],
                    metallic: 0.92,
                    roughness: 0.18,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let knot = attach_node(
                    &mut stage,
                    root,
                    "Chrome Knot",
                    knot_mesh,
                    chrome,
                    tr(Vec3::new(0.0, 2.2, 0.0)),
                )?;
                let orb = stage.meshes.insert(icosahedron(0.11, 1)?);
                let mut points = Vec::with_capacity(56);
                for i in 0..56 {
                    let color = hsv_to_rgb((i as f32 / 56.0).rem_euclid(1.0), 0.88, 1.0);
                    let mat = stage.materials.insert(Material {
                        base_color: [color[0], color[1], color[2], 1.0],
                        emissive: [color[0] * 3.5, color[1] * 3.5, color[2] * 3.5],
                        unlit: true,
                        ..Default::default()
                    });
                    let bx = ((i % 8) as f32 - 3.5) * 2.25;
                    let bz = ((i / 8) as f32 - 3.0) * 2.35;
                    let phase = i as f32 * 0.41;
                    let pos = Vec3::new(bx, 1.5, bz);
                    let id = attach_node(&mut stage, root, "Point", orb, mat, tr(pos))?;
                    stage.lights.points.push(PointLight {
                        position: pos,
                        color,
                        intensity: 7.5,
                        range: 6.5,
                    });
                    points.push((id, bx, bz, phase));
                }
                let mut spots = Vec::with_capacity(8);
                for s in 0..8 {
                    let a = s as f32 * TAU / 8.0;
                    let color = hsv_to_rgb((s as f32 / 8.0 + 0.08).rem_euclid(1.0), 0.75, 1.0);
                    let mat = stage.materials.insert(Material {
                        base_color: [color[0], color[1], color[2], 1.0],
                        emissive: [color[0] * 4.0, color[1] * 4.0, color[2] * 4.0],
                        unlit: true,
                        ..Default::default()
                    });
                    let pos = Vec3::new(a.cos() * 7.8, 4.8, a.sin() * 7.8);
                    let id = attach_node(&mut stage, root, "Spot", orb, mat, tr(pos))?;
                    stage.lights.spots.push(SpotLight {
                        position: pos,
                        direction: (Vec3::new(0.0, 1.4, 0.0) - pos)
                            .try_normalize()
                            .unwrap_or(-Vec3::Y),
                        color,
                        intensity: 28.0,
                        range: 16.0,
                        inner_angle: 0.24,
                        outer_angle: 0.52,
                    });
                    spots.push((id, a));
                }
                Ok(Self {
                    index: 3,
                    stage,
                    motion: Motion::default(),
                    spin: vec![(knot, Vec3::Y, 0.0, 0.25)],
                    focus: Vec3::new(0.0, 1.6, 0.0),
                    default_orbit: OrbitCam {
                        yaw: 0.48,
                        pitch: 0.36,
                        distance: 17.5,
                    },
                    clear: [0.004, 0.006, 0.011, 1.0],
                    physics: None,
                    clustered: Some(ClusteredSim { points, spots }),
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            4 => {
                let asset = tria::assets::load_gltf(RIBBON_GLB)?;
                let mut model = Imported::from_asset(&asset)?;
                model.stage.environment = Some(IblData::procedural_studio(1.0));
                model.stage.post_process = base_stage().post_process;
                let rig = model.stage.scene.add_root(Node::new("IK Rig"))?;
                let joint = model
                    .stage
                    .meshes
                    .insert(MeshData::uv_sphere(0.14, 20, 12)?);
                let amber = model.stage.materials.insert(Material {
                    base_color: [0.91, 0.61, 0.17, 1.0],
                    metallic: 0.72,
                    roughness: 0.25,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let cyan = model.stage.materials.insert(Material {
                    base_color: [0.24, 0.74, 0.84, 1.0],
                    metallic: 0.58,
                    roughness: 0.28,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let glow = model.stage.materials.insert(Material {
                    base_color: [1.0, 0.76, 0.28, 1.0],
                    emissive: [2.8, 1.6, 0.35],
                    ..Default::default()
                });
                let s = attach_node(
                    &mut model.stage,
                    rig,
                    "Shoulder",
                    joint,
                    amber,
                    tr(Vec3::new(-2.1, -0.55, 0.4)),
                )?;
                let e = attach_node(
                    &mut model.stage,
                    s,
                    "Elbow",
                    joint,
                    amber,
                    tr(Vec3::new(0.0, 1.0, 0.0)),
                )?;
                let h = attach_node(
                    &mut model.stage,
                    e,
                    "Hand",
                    joint,
                    amber,
                    tr(Vec3::new(0.0, 0.95, 0.0)),
                )?;
                let mut fabrik = Vec::with_capacity(5);
                let mut parent = rig;
                for j in 0..5 {
                    let p = if j == 0 {
                        Vec3::new(2.1, -0.55, 0.4)
                    } else {
                        Vec3::new(0.0, 0.58, 0.0)
                    };
                    let id = attach_node(
                        &mut model.stage,
                        parent,
                        format!("FABRIK {j}"),
                        joint,
                        cyan,
                        tr(p),
                    )?;
                    fabrik.push(id);
                    parent = id;
                }
                let target = attach_node(
                    &mut model.stage,
                    rig,
                    "Target",
                    joint,
                    glow,
                    tr(Vec3::new(0.0, 0.9, 1.0)),
                )?;
                if model.motion.clips().next().is_some() {
                    let _ = model
                        .motion
                        .sample_gpu(&mut model.stage, 0, 0.35, Playback::PingPong);
                }
                Ok(Self {
                    index: 4,
                    stage: model.stage,
                    motion: model.motion,
                    spin: Vec::new(),
                    focus: Vec3::new(0.0, 0.45, 0.25),
                    default_orbit: OrbitCam {
                        yaw: 0.36,
                        pitch: 0.24,
                        distance: 7.6,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: None,
                    clustered: None,
                    ik: Some(IkSim {
                        two_bone: [s, e, h],
                        fabrik,
                        target,
                    }),
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            5 => {
                let mut stage = base_stage();
                stage.csm = Some(CsmSettings {
                    max_distance: 45.0,
                    ..Default::default()
                });
                let root = stage.scene.add_root(Node::new("Physics Sandbox"))?;
                let floor = stage.meshes.insert(MeshData::cuboid(18.0, 0.4, 18.0)?);
                let floor_mat = stage.materials.insert(Material {
                    base_color: [0.85, 0.88, 0.92, 1.0],
                    roughness: 0.72,
                    texture: Some(checker_tex(256, [34, 40, 50], [48, 56, 68], 12)?),
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                attach_node(
                    &mut stage,
                    root,
                    "Floor",
                    floor,
                    floor_mat,
                    tr(Vec3::new(0.0, -0.2, 0.0)),
                )?;
                let box_mesh = stage.meshes.insert(MeshData::cuboid(1.0, 1.0, 1.0)?);
                let sphere_mesh = stage.meshes.insert(MeshData::uv_sphere(0.45, 24, 14)?);
                let capsule_mesh = stage.meshes.insert(capsule(0.32, 0.76, 8, 16)?);
                let materials = vec![
                    stage.materials.insert(Material {
                        base_color: [0.91, 0.61, 0.17, 1.0],
                        metallic: 0.35,
                        roughness: 0.32,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    }),
                    stage.materials.insert(Material {
                        base_color: [0.78, 0.39, 0.20, 1.0],
                        metallic: 0.55,
                        roughness: 0.28,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    }),
                    stage.materials.insert(Material {
                        base_color: [0.22, 0.64, 0.76, 1.0],
                        metallic: 0.25,
                        roughness: 0.30,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    }),
                ];
                let mut world = PhysicsWorld::default();
                world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
                let mut bridge = PhysicsBridge::new();
                let mut k = 0usize;
                for layer in 0..3 {
                    let count = 3 - layer;
                    let y = 0.5 + layer as f32 * 1.02;
                    for c in 0..count {
                        let x = (c as f32 - (count as f32 - 1.0) * 0.5) * 1.08;
                        let mut b = RigidBody::dynamic_box(
                            Vec3::new(x, y, 0.0),
                            Vec3::new(0.5, 0.5, 0.5),
                            1.8,
                        );
                        b.material = PhysicsMaterial {
                            restitution: 0.18,
                            friction: 0.65,
                        };
                        let bid = world.add_body(b);
                        let nid = attach_node(
                            &mut stage,
                            root,
                            "Box",
                            box_mesh,
                            materials[k % materials.len()],
                            tr(b.position),
                        )?;
                        bridge.bind(bid, nid);
                        k += 1;
                    }
                }
                let mut sp = RigidBody::dynamic_sphere(Vec3::new(0.15, 4.8, 0.18), 0.45, 2.4);
                sp.material = PhysicsMaterial {
                    restitution: 0.55,
                    friction: 0.42,
                };
                let sbid = world.add_body(sp);
                let snid = attach_node(
                    &mut stage,
                    root,
                    "Sphere",
                    sphere_mesh,
                    materials[2],
                    tr(sp.position),
                )?;
                bridge.bind(sbid, snid);
                Ok(Self {
                    index: 5,
                    stage,
                    motion: Motion::default(),
                    spin: Vec::new(),
                    focus: Vec3::new(0.0, 1.8, 0.0),
                    default_orbit: OrbitCam {
                        yaw: 0.62,
                        pitch: 0.34,
                        distance: 11.2,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: Some(PhysicsSim {
                        world,
                        bridge,
                        root,
                        sphere_mesh,
                        box_mesh,
                        capsule_mesh,
                        materials,
                        spawned: 0,
                    }),
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            6 => {
                let mut stage = base_stage();
                stage.post_process.bloom_enabled = false;
                stage.post_process.ssao_enabled = false;
                let cloud = procedural_gallery_cloud(2026, 2048);
                let focus = cloud.bounds().map_or(Vec3::ZERO, |b| b.center());
                let dist = cloud
                    .bounds()
                    .map_or(6.5, |b| (b.half_extents().length() * 3.4).max(3.2));
                if let Some(b) = cloud.bounds() {
                    stage
                        .debug_lines
                        .push(aabb_helper(b, [0.91, 0.61, 0.17, 0.72]));
                }
                let batch_idx = push_splat_cloud(&mut stage, &cloud, Mat4::IDENTITY);
                Ok(Self {
                    index: 6,
                    stage,
                    motion: Motion::default(),
                    spin: Vec::new(),
                    focus,
                    default_orbit: OrbitCam {
                        yaw: 0.52,
                        pitch: 0.24,
                        distance: dist,
                    },
                    clear: [0.006, 0.008, 0.014, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: Some(SplatSim { cloud, batch_idx }),
                    shader: None,
                    particles: None,
                    terrain: None,
                })
            }
            7 => {
                let mut stage = base_stage();
                let root = stage.scene.add_root(Node::new("Live Shader Stage"))?;
                let (src, mut mat) = compile_preset(0)?;
                let sh = stage.register_shader(src);
                mat.shading_model = ShadingModel::CustomShader(sh);
                let mh = stage.materials.insert(mat);
                let knot_m = stage.meshes.insert(torus_knot(1.0, 0.30, 96, 22, 3, 2)?);
                let sheet_m = stage.meshes.insert(terrain_from_heightmap(
                    &vec![0.0; 24 * 24],
                    24,
                    24,
                    3.8,
                    3.8,
                )?);
                let kn = attach_node(
                    &mut stage,
                    root,
                    "Shader Knot",
                    knot_m,
                    mh,
                    tr(Vec3::new(0.0, 0.55, 0.0)),
                )?;
                let sn = attach_node(
                    &mut stage,
                    root,
                    "Wave Sheet",
                    sheet_m,
                    mh,
                    tr(Vec3::new(0.0, -1.0, 0.0)),
                )?;
                Ok(Self {
                    index: 7,
                    stage,
                    motion: Motion::default(),
                    spin: vec![(kn, Vec3::Y, 0.0, 0.28)],
                    focus: Vec3::new(0.0, 0.25, 0.0),
                    default_orbit: OrbitCam {
                        yaw: 0.44,
                        pitch: 0.28,
                        distance: 8.2,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: Some(ShaderSim {
                        preset: 0,
                        nodes: vec![(kn, knot_m), (sn, sheet_m)],
                    }),
                    particles: None,
                    terrain: None,
                })
            }
            8 => {
                let mut stage = base_stage();
                stage.post_process.bloom_intensity = 0.55;
                let root = stage.scene.add_root(Node::new("Particles"))?;
                let ring = stage.meshes.insert(torus(0.95, 0.10, 48, 16)?);
                let mat = stage.materials.insert(Material {
                    base_color: [0.78, 0.40, 0.18, 1.0],
                    metallic: 0.82,
                    roughness: 0.28,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                attach_node(
                    &mut stage,
                    root,
                    "Emitter Ring",
                    ring,
                    mat,
                    tr(Vec3::new(0.0, 0.22, 0.0)),
                )?;
                let (system, additive) = build_particles(0);
                let batch_idx = push_particle_system(&mut stage, &system, additive, None);
                Ok(Self {
                    index: 8,
                    stage,
                    motion: Motion::default(),
                    spin: Vec::new(),
                    focus: Vec3::new(0.0, 1.65, 0.0),
                    default_orbit: OrbitCam {
                        yaw: 0.45,
                        pitch: 0.26,
                        distance: 9.6,
                    },
                    clear: [0.005, 0.007, 0.012, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: Some(ParticleSim {
                        preset: 0,
                        system,
                        batch_idx,
                    }),
                    terrain: None,
                })
            }
            _ => {
                let mut stage = base_stage();
                stage.csm = Some(CsmSettings {
                    max_distance: 64.0,
                    ..Default::default()
                });
                let root = stage.scene.add_root(Node::new("Terrain + LOD + Octree"))?;
                let heights = fbm_heightmap(40, 40, 0.095, 1.45, 5);
                let t_data = terrain_from_heightmap(&heights, 40, 40, 24.0, 24.0)?;
                let t_bounds = t_data.bounds().unwrap();
                let t_mesh = stage.meshes.insert(t_data);
                let t_mat = stage.materials.insert(Material {
                    base_color: [0.84, 0.88, 0.78, 1.0],
                    roughness: 0.86,
                    texture: Some(checker_tex(256, [66, 86, 62], [52, 68, 52], 16)?),
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                attach_node(
                    &mut stage,
                    root,
                    "Terrain",
                    t_mesh,
                    t_mat,
                    Transform::IDENTITY,
                )?;
                let sdf_m = stage.meshes.insert(surface_nets_sdf(
                    |p| {
                        ((p - Vec3::new(-0.5, 0.1, 0.0)).length() - 0.8)
                            .min((p - Vec3::new(0.5, -0.1, 0.2)).length() - 0.75)
                    },
                    Vec3::new(-1.8, -1.8, -1.8),
                    Vec3::new(1.8, 1.8, 1.8),
                    20,
                )?);
                let sdf_mat = stage.materials.insert(Material {
                    base_color: [0.91, 0.61, 0.17, 1.0],
                    metallic: 0.76,
                    roughness: 0.22,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let sdf_n = attach_node(
                    &mut stage,
                    root,
                    "SDF Monolith",
                    sdf_m,
                    sdf_mat,
                    tr(Vec3::new(0.0, 3.2, 0.0)),
                )?;
                let lod0 = icosahedron(0.85, 3)?;
                let lod1 = simplify_mesh_qem(&lod0, (lod0.triangle_count() / 3).max(48))?;
                let lod2 = simplify_mesh_qem(&lod0, (lod0.triangle_count() / 10).max(20))?;
                let lb = lod0.bounds().unwrap();
                let h0 = stage.meshes.insert(lod0);
                let h1 = stage.meshes.insert(lod1);
                let h2 = stage.meshes.insert(lod2);
                let lmat = stage.materials.insert(Material {
                    base_color: [0.76, 0.42, 0.24, 1.0],
                    metallic: 0.52,
                    roughness: 0.34,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                });
                let mut manager = StageLodManager::new(
                    Aabb::new(Vec3::new(-32.0, -16.0, -32.0), Vec3::new(32.0, 24.0, 32.0)).unwrap(),
                    4,
                    5,
                );
                let mut aabb_nodes = Vec::new();
                for i in 0..12 {
                    let a = i as f32 * TAU / 12.0;
                    let rad = if i % 2 == 0 { 5.8 } else { 9.8 };
                    let pos = Vec3::new(a.cos() * rad, 1.2, a.sin() * rad);
                    let nid = attach_node(
                        &mut stage,
                        root,
                        format!("LOD Beacon {i}"),
                        h0,
                        lmat,
                        tr(pos),
                    )?;
                    manager.add_binding(StageLodBinding {
                        node: nid,
                        local_bounds: lb,
                        levels: LodGroup::new(
                            vec![
                                LodLevel {
                                    max_distance: 14.0,
                                    payload: h0,
                                },
                                LodLevel {
                                    max_distance: 24.0,
                                    payload: h1,
                                },
                                LodLevel {
                                    max_distance: 120.0,
                                    payload: h2,
                                },
                            ],
                            1.2,
                        ),
                        material: lmat,
                        layer_mask: u32::MAX,
                        active_level: Some(0),
                    });
                    aabb_nodes.push((nid, lb));
                }
                let _ = attach_helper(
                    &mut stage,
                    "Grid",
                    grid_line_mesh(26.0, 26)?,
                    [0.24, 0.30, 0.40, 0.85],
                )?;
                let _ = attach_helper(
                    &mut stage,
                    "Axes",
                    axes_line_mesh(Vec3::new(0.0, 0.05, 0.0), 3.2)?,
                    [1.0; 4],
                )?;
                let _ = attach_helper(
                    &mut stage,
                    "Terrain AABB",
                    bounding_box_helper(t_bounds)?,
                    [0.91, 0.61, 0.17, 0.9],
                )?;
                let _ = attach_helper(
                    &mut stage,
                    "Light Gizmo",
                    light_gizmo(&LightGizmoDesc::Point {
                        position: Vec3::new(0.0, 6.2, 0.0),
                        radius: 0.75,
                        segments: 16,
                    })?,
                    [0.98, 0.78, 0.32, 1.0],
                )?;
                Ok(Self {
                    index: 9,
                    stage,
                    motion: Motion::default(),
                    spin: vec![(sdf_n, Vec3::Y, 0.0, 0.35)],
                    focus: Vec3::new(0.0, 1.3, 0.0),
                    default_orbit: OrbitCam {
                        yaw: 0.68,
                        pitch: 0.42,
                        distance: 22.5,
                    },
                    clear: [0.008, 0.011, 0.018, 1.0],
                    physics: None,
                    clustered: None,
                    ik: None,
                    splat: None,
                    shader: None,
                    particles: None,
                    terrain: Some(TerrainSim {
                        manager,
                        aabb_nodes,
                    }),
                })
            }
        }
    }

    fn drop_body(&mut self) -> Result<()> {
        let Some(p) = &mut self.physics else {
            return Ok(());
        };
        if p.world.bodies().len() >= 72 {
            return Ok(());
        }
        let n = p.spawned;
        p.spawned = p.spawned.wrapping_add(1);
        let jx = ((n.wrapping_mul(2_654_435_761) >> 24) as f32 / 255.0 - 0.5) * 1.4;
        let jz = ((n.wrapping_mul(1_013_904_223) >> 24) as f32 / 255.0 - 0.5) * 1.4;
        let pos = Vec3::new(jx, 5.8, jz);
        let mat = p.materials[(n as usize) % p.materials.len()];
        let (mut body, mesh) = match n % 3 {
            0 => (RigidBody::dynamic_sphere(pos, 0.45, 2.2), p.sphere_mesh),
            1 => (
                RigidBody::dynamic_box(pos, Vec3::new(0.5, 0.5, 0.5), 1.9),
                p.box_mesh,
            ),
            _ => (
                RigidBody::dynamic_capsule(pos, 0.32, 0.38, 1.8),
                p.capsule_mesh,
            ),
        };
        body.angular_velocity = Vec3::new(1.1, -0.7, 0.9);
        let bid = p.world.add_body(body);
        let nid = attach_node(&mut self.stage, p.root, "Dropped Body", mesh, mat, tr(pos))?;
        p.bridge.bind(bid, nid);
        Ok(())
    }

    fn cycle_preset(&mut self) -> Result<()> {
        if let Some(sh) = &mut self.shader {
            sh.preset = (sh.preset + 1) % (SHADER_NAMES.len() as u32);
            let (src, mut mat) = compile_preset(sh.preset)?;
            let handle = self.stage.register_shader(src);
            mat.shading_model = ShadingModel::CustomShader(handle);
            let mh = self.stage.materials.insert(mat);
            for &(nid, mesh) in &sh.nodes {
                self.stage.detach(nid);
                self.stage.attach(nid, mesh, mh)?;
            }
        } else if let Some(ps) = &mut self.particles {
            ps.preset = (ps.preset + 1) % 4;
            let (sys, add) = build_particles(ps.preset);
            if let Some(slot) = self.stage.particle_batches.get_mut(ps.batch_idx) {
                slot.additive = add;
            }
            sync_particle_system(&mut self.stage, ps.batch_idx, &sys);
            ps.system = sys;
        }
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn frame(
        &mut self,
        width: u32,
        height: u32,
        seconds: f32,
        dt: f32,
        orbit: OrbitCam,
        tone_map: ToneMapMode,
        bloom: bool,
    ) -> Result<Frame> {
        self.stage.time = seconds;
        if self.motion.clips().next().is_some() {
            let _ = self
                .motion
                .sample_gpu(&mut self.stage, 0, seconds, Playback::PingPong);
        }
        for &(id, axis, bias, speed) in &self.spin {
            if let Some(mut n) = self.stage.scene.node_mut(id) {
                n.transform_mut().set_rotation(
                    Quat::from_axis_angle(axis, bias + seconds * speed).unwrap_or(Quat::IDENTITY),
                );
            }
        }
        if let Some(cl) = &self.clustered {
            for (i, &(nid, bx, bz, phase)) in cl.points.iter().enumerate() {
                let o = seconds * 0.9 + phase;
                let pos = Vec3::new(
                    bx + o.cos() * 0.65,
                    1.1 + ((seconds * 1.4 + phase).sin() * 0.5 + 0.5) * 2.3,
                    bz + o.sin() * 0.65,
                );
                if let Some(mut n) = self.stage.scene.node_mut(nid) {
                    n.transform_mut().set_translation(pos);
                }
                if let Some(pl) = self.stage.lights.points.get_mut(i) {
                    pl.position = pos;
                }
            }
            for (s, &(nid, ba)) in cl.spots.iter().enumerate() {
                let a = ba + seconds * 0.28;
                let pos = Vec3::new(a.cos() * 7.8, 4.8, a.sin() * 7.8);
                let aim = Vec3::new(
                    (seconds * 0.8 + s as f32).cos() * 1.8,
                    1.2,
                    (seconds * 0.8 + s as f32).sin() * 1.8,
                );
                if let Some(mut n) = self.stage.scene.node_mut(nid) {
                    n.transform_mut().set_translation(pos);
                }
                if let Some(sp) = self.stage.lights.spots.get_mut(s) {
                    sp.position = pos;
                    sp.direction = (aim - pos).try_normalize().unwrap_or(-Vec3::Y);
                }
            }
        }
        if let Some(ik) = &self.ik {
            let tp = Vec3::new(
                (seconds * 1.25).sin() * 1.55,
                0.75 + (seconds * 2.1).cos() * 0.65,
                0.85,
            );
            if let Some(mut n) = self.stage.scene.node_mut(ik.target) {
                n.transform_mut().set_translation(tp);
            }
            let _ = apply_two_bone_ik_to_scene(
                &mut self.stage.scene,
                ik.two_bone[0],
                ik.two_bone[1],
                ik.two_bone[2],
                Vec3::new(
                    (-1.2 + (seconds * 1.3).cos() * 0.7).clamp(-2.9, -0.6),
                    0.65 + (seconds * 1.7).sin() * 0.55,
                    0.65,
                ),
                Vec3::new(-2.1, 0.8, 2.2),
            );
            let _ = apply_fabrik_to_scene(
                &mut self.stage.scene,
                &ik.fabrik,
                Vec3::new(
                    (1.1 + (seconds * 1.2).sin() * 0.85).clamp(0.4, 3.0),
                    0.75 + (seconds * 1.5).cos() * 0.65,
                    0.75,
                ),
                10,
                1e-3,
            );
            let world = self.stage.scene.world_nodes()?;
            let p_of = |id: NodeId| {
                world
                    .iter()
                    .find(|n| n.id == id)
                    .and_then(|n| n.world.transform_point(Vec3::ZERO))
                    .unwrap_or(Vec3::ZERO)
            };
            let mut joints = vec![
                p_of(ik.two_bone[0]),
                p_of(ik.two_bone[1]),
                p_of(ik.two_bone[2]),
            ];
            let mut parents = vec![None, Some(0), Some(1)];
            let base = joints.len();
            for (k, &fid) in ik.fabrik.iter().enumerate() {
                joints.push(p_of(fid));
                parents.push(if k == 0 { None } else { Some(base + k - 1) });
            }
            self.stage.debug_lines.clear();
            self.stage
                .debug_lines
                .push(skeleton_batch(&joints, &parents, [0.95, 0.68, 0.18, 1.0]));
        }
        if let Some(p) = &mut self.physics {
            if dt > 0.0 {
                p.world.step_fixed(dt.min(0.05), 1.0 / 120.0, 4);
            }
            sync_physics_to_stage(&p.bridge, &p.world, &mut self.stage);
        }
        if let Some(ps) = &mut self.particles
            && dt > 0.0
        {
            ps.system.step(dt.min(0.05));
            sync_particle_system(&mut self.stage, ps.batch_idx, &ps.system);
        }

        let aspect = width.max(1) as f32 / height.max(1) as f32;
        let r = orbit.distance.clamp(2.5, 45.0) * (1.0 / aspect).max(1.0);
        let eye = self.focus
            + Vec3::new(
                orbit.yaw.sin() * orbit.pitch.cos(),
                orbit.pitch.sin(),
                orbit.yaw.cos() * orbit.pitch.cos(),
            ) * r;
        let cam = PerspectiveCamera::new(
            eye,
            self.focus,
            Vec3::Y,
            34f32.to_radians(),
            aspect,
            (r * 0.004).max(0.05),
            (r * 24.0).max(80.0),
        )?;
        let view = cam.view_matrix()?;
        let proj = cam.projection_matrix()?;

        if let Some(sp) = &self.splat {
            sync_projected_splats(
                &mut self.stage,
                sp.batch_idx,
                &sp.cloud,
                view,
                proj,
                width,
                height,
                0.02,
            );
        }
        if let Some(tl) = &mut self.terrain {
            if let Some(frustum) = Frustum::from_view_projection(proj.mul_mat4(view)) {
                let _ = tl.manager.update(&mut self.stage, eye, &frustum);
            }
            self.stage.debug_lines.clear();
            let av = Mat4::look_at_rh(Vec3::new(8.5, 5.2, 10.5), Vec3::new(0.0, 1.5, 0.0), Vec3::Y)
                .unwrap_or(Mat4::IDENTITY);
            let ap = Mat4::perspective_rh_zo(0.65, 1.5, 1.2, 18.0).unwrap_or(Mat4::IDENTITY);
            self.stage.debug_lines.push(camera_frustum_batch(
                ap.mul_mat4(av),
                [0.24, 0.80, 0.90, 0.85],
            ));
            let mut ab = DebugLineBatch {
                vertices: Vec::new(),
                depth_test: true,
            };
            for &(nid, lb) in &tl.aabb_nodes {
                if let Ok(wm) = self.stage.scene.world_matrix(nid)
                    && let Some(wb) = lb.transformed(wm)
                {
                    ab.vertices
                        .extend(aabb_helper(wb, [0.91, 0.61, 0.17, 0.7]).vertices);
                }
            }
            self.stage.debug_lines.push(ab);
        }

        self.stage.post_process.tone_map = tone_map;
        self.stage.post_process.bloom_enabled = bloom && self.index != 6;
        let mut frame = self.stage.extract_with_camera(view, proj, eye, false)?;
        frame.clear = self.clear;
        frame.sun.direction = Vec3::new(-0.32, 0.84, 0.44).try_normalize().unwrap();
        frame.sun.color = if self.index == 3 {
            [0.35, 0.38, 0.46]
        } else {
            [5.8, 5.55, 5.25]
        };
        frame.ambient = if self.index == 3 {
            [0.05, 0.06, 0.09]
        } else {
            [0.26, 0.30, 0.38]
        };
        Ok(frame)
    }
}

struct View {
    window: Arc<Window>,
    presenter: Presenter<'static>,
    scene: NativeScene,
    camera: OrbitCam,
    tone_map: ToneMapMode,
    bloom: bool,
    dragging: bool,
    cursor: Option<PhysicalPosition<f64>>,
    paused: bool,
    seconds: f32,
    previous: Instant,
    title_stamp: Instant,
    fps_frames: u32,
    fps_value: f32,
    presented: u64,
}

impl View {
    fn open(event_loop: &ActiveEventLoop) -> Result<Self> {
        let window = Arc::new(
            event_loop.create_window(
                Window::default_attributes()
                    .with_title("Tria.rs v1.0.0 | [01/10] glTF PBR Gallery")
                    .with_inner_size(LogicalSize::new(1280, 760)),
            )?,
        );
        let size = window.inner_size();
        let presenter = pollster::block_on(Presenter::new(
            window.clone(),
            size.width,
            size.height,
            Options {
                sample_count: 4,
                shadow_size: 1024,
                ..Default::default()
            },
        ))?;
        println!("Surface adapter {:?}", presenter.renderer().adapter_info());
        let scene = NativeScene::build(0)?;
        let camera = scene.default_orbit;
        window.request_redraw();
        let now = Instant::now();
        Ok(Self {
            window,
            presenter,
            scene,
            camera,
            tone_map: ToneMapMode::Aces,
            bloom: true,
            dragging: false,
            cursor: None,
            paused: false,
            seconds: 0.0,
            previous: now,
            title_stamp: now,
            fps_frames: 0,
            fps_value: 0.0,
            presented: 0,
        })
    }

    fn switch_scene(&mut self, idx: usize) -> Result<()> {
        self.scene = NativeScene::build(idx)?;
        self.camera = self.scene.default_orbit;
        self.seconds = 0.0;
        self.previous = Instant::now();
        self.update_title(None);
        Ok(())
    }

    fn tone_label(&self) -> &'static str {
        match self.tone_map {
            ToneMapMode::Aces => "ACES",
            ToneMapMode::AgX => "AgX",
            ToneMapMode::Reinhard => "Reinhard",
            ToneMapMode::Linear => "Linear",
            ToneMapMode::Cineon => "Cineon",
            ToneMapMode::Neutral => "Neutral",
        }
    }

    fn update_title(&self, stats: Option<Stats>) {
        let idx = self.scene.index;
        let name = SCENE_TITLES[idx];
        let extra = match (&self.scene.shader, &self.scene.particles) {
            (Some(s), _) => format!(" [{}]", SHADER_NAMES[s.preset as usize]),
            (_, Some(p)) => format!(" [preset {}]", p.preset + 1),
            _ => String::new(),
        };
        let stat_str = stats.map_or_else(String::new, |s| {
            format!(" | {} draws · {} tris", s.color_draws, s.triangles)
        });
        let title = format!(
            "Tria.rs v1.0.0 | [{:02}/10] {}{} | {} | {:.1} FPS{} | 1-0 Scenes · Space Act · T ToneMap · R Reset",
            idx + 1,
            name,
            extra,
            self.tone_label(),
            self.fps_value,
            stat_str
        );
        self.window.set_title(&title);
    }

    fn event(
        &mut self,
        event_loop: &ActiveEventLoop,
        event: WindowEvent,
        limit: Option<u64>,
    ) -> Result<()> {
        match event {
            WindowEvent::CloseRequested => event_loop.exit(),
            WindowEvent::Resized(size) => {
                self.presenter.resize(size.width, size.height)?;
                if size.width > 0 && size.height > 0 {
                    self.window.request_redraw();
                }
            }
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left,
                ..
            } => {
                self.dragging = state == ElementState::Pressed;
            }
            WindowEvent::Focused(false) | WindowEvent::CursorLeft { .. } => {
                self.dragging = false;
                self.cursor = None;
            }
            WindowEvent::CursorMoved { position, .. } => {
                if self.dragging
                    && let Some(last) = self.cursor
                {
                    self.camera.yaw -= (position.x - last.x) as f32 * 0.007;
                    self.camera.pitch = (self.camera.pitch + (position.y - last.y) as f32 * 0.007)
                        .clamp(-1.45, 1.45);
                    self.window.request_redraw();
                }
                self.cursor = Some(position);
            }
            WindowEvent::MouseWheel { delta, .. } => {
                let steps = match delta {
                    MouseScrollDelta::LineDelta(_, y) => y,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32 / 80.0,
                };
                self.camera.distance =
                    (self.camera.distance * (-steps * 0.12).exp()).clamp(2.5, 45.0);
                self.window.request_redraw();
            }
            WindowEvent::KeyboardInput { event, .. } if event.state.is_pressed() => {
                match event.physical_key {
                    PhysicalKey::Code(KeyCode::Escape) => event_loop.exit(),
                    PhysicalKey::Code(KeyCode::Digit1) if !event.repeat => self.switch_scene(0)?,
                    PhysicalKey::Code(KeyCode::Digit2) if !event.repeat => self.switch_scene(1)?,
                    PhysicalKey::Code(KeyCode::Digit3) if !event.repeat => self.switch_scene(2)?,
                    PhysicalKey::Code(KeyCode::Digit4) if !event.repeat => self.switch_scene(3)?,
                    PhysicalKey::Code(KeyCode::Digit5) if !event.repeat => self.switch_scene(4)?,
                    PhysicalKey::Code(KeyCode::Digit6) if !event.repeat => self.switch_scene(5)?,
                    PhysicalKey::Code(KeyCode::Digit7) if !event.repeat => self.switch_scene(6)?,
                    PhysicalKey::Code(KeyCode::Digit8) if !event.repeat => self.switch_scene(7)?,
                    PhysicalKey::Code(KeyCode::Digit9) if !event.repeat => self.switch_scene(8)?,
                    PhysicalKey::Code(KeyCode::Digit0) if !event.repeat => self.switch_scene(9)?,
                    PhysicalKey::Code(KeyCode::KeyR) if !event.repeat => {
                        if self.scene.index == 5 {
                            self.switch_scene(5)?;
                        } else {
                            self.camera = self.scene.default_orbit;
                            self.seconds = 0.0;
                            self.previous = Instant::now();
                        }
                    }
                    PhysicalKey::Code(KeyCode::Space) if !event.repeat => {
                        if self.scene.index == 5 {
                            self.scene.drop_body()?;
                        } else {
                            self.paused = !self.paused;
                            self.previous = Instant::now();
                        }
                    }
                    PhysicalKey::Code(KeyCode::KeyP) if !event.repeat => {
                        if self.scene.shader.is_some() || self.scene.particles.is_some() {
                            self.scene.cycle_preset()?;
                            self.update_title(None);
                        } else {
                            self.paused = !self.paused;
                            self.previous = Instant::now();
                        }
                    }
                    PhysicalKey::Code(KeyCode::KeyT) if !event.repeat => {
                        self.tone_map = match self.tone_map {
                            ToneMapMode::Aces => ToneMapMode::AgX,
                            ToneMapMode::AgX => ToneMapMode::Reinhard,
                            ToneMapMode::Reinhard => ToneMapMode::Cineon,
                            ToneMapMode::Cineon => ToneMapMode::Neutral,
                            _ => ToneMapMode::Aces,
                        };
                        self.update_title(None);
                    }
                    PhysicalKey::Code(KeyCode::KeyB) if !event.repeat => {
                        self.bloom = !self.bloom;
                    }
                    PhysicalKey::Code(KeyCode::ArrowLeft) => self.camera.yaw -= 0.08,
                    PhysicalKey::Code(KeyCode::ArrowRight) => self.camera.yaw += 0.08,
                    PhysicalKey::Code(KeyCode::ArrowUp) => {
                        self.camera.pitch = (self.camera.pitch + 0.08).min(1.45)
                    }
                    PhysicalKey::Code(KeyCode::ArrowDown) => {
                        self.camera.pitch = (self.camera.pitch - 0.08).max(-1.45)
                    }
                    _ => {}
                }
                self.window.request_redraw();
            }
            WindowEvent::RedrawRequested => {
                let size = self.window.inner_size();
                if size.width == 0 || size.height == 0 {
                    return Ok(());
                }
                let now = Instant::now();
                let dt = if self.paused {
                    0.0
                } else {
                    (now - self.previous).as_secs_f32()
                };
                self.seconds += dt;
                self.previous = now;
                let frame = self.scene.frame(
                    size.width,
                    size.height,
                    self.seconds,
                    dt,
                    self.camera,
                    self.tone_map,
                    self.bloom,
                )?;
                self.window.pre_present_notify();
                if let Some(stats) = self.presenter.render(&frame)? {
                    self.presented += 1;
                    self.fps_frames += 1;
                    let elapsed = (now - self.title_stamp).as_secs_f32();
                    if elapsed >= 0.45 {
                        self.fps_value = self.fps_frames as f32 / elapsed;
                        self.fps_frames = 0;
                        self.title_stamp = now;
                        self.update_title(Some(stats));
                    }
                    if limit.is_some_and(|max| self.presented >= max) {
                        println!("Presented {} frames, final frame {stats:?}", self.presented);
                        event_loop.exit();
                        return Ok(());
                    }
                }
                if !self.paused {
                    self.window.request_redraw();
                }
            }
            _ => {}
        }
        Ok(())
    }
}

#[derive(Default)]
struct App {
    view: Option<View>,
    limit: Option<u64>,
    error: Option<Box<dyn Error>>,
}

impl ApplicationHandler for App {
    fn resumed(&mut self, event_loop: &ActiveEventLoop) {
        if self.view.is_none() {
            match View::open(event_loop) {
                Ok(view) => self.view = Some(view),
                Err(error) => {
                    self.error = Some(error);
                    event_loop.exit();
                }
            }
        }
    }

    fn suspended(&mut self, _: &ActiveEventLoop) {
        self.view = None;
    }

    fn window_event(&mut self, event_loop: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        if let Some(view) = &mut self.view
            && view.window.id() == id
            && let Err(error) = view.event(event_loop, event, self.limit)
        {
            self.error = Some(error);
            event_loop.exit();
        }
    }
}

fn main() -> Result<()> {
    let limit = std::env::var("TRIA_VIEWER_FRAMES")
        .ok()
        .map(|v| v.parse::<u64>())
        .transpose()?;
    let mut app = App {
        limit,
        ..Default::default()
    };
    EventLoop::new()?.run_app(&mut app)?;
    app.error.map_or(Ok(()), Err)
}
