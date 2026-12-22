//! Ten real Rust-rendered v1.0.0 showcase scene builders for Tria.rs Studio.

use std::{f32::consts::TAU, sync::Arc};

use tria::prelude::*;
use tria::render::{Handle, HemisphereLight};
use tria_audio::{AudioClip, AudioSource, SpatialAudioEngine, SpatialSource};
use tria_extras::{
    LightGizmoDesc, StageLodBinding, StageLodManager, aabb_helper, attach_helper, axes_line_mesh,
    bounding_box_helper, grid_line_mesh, light_gizmo, push_particle_system, push_splat_cloud,
};
use tria_lod::simplify_mesh_qem;
use tria_particles::presets as particle_presets;
use tria_physics::{PhysicsBridge, PhysicsMaterial, PhysicsWorld, RigidBody};
use tria_shader::presets as shader_presets;
use tria_shadows::CsmConfig;
use tria_splats::{SplatCloud, procedural_gallery_cloud};

use crate::{ATLAS, RIBBON, Result};

/// Total number of built-in showcase scenes (`0..SCENE_COUNT`).
pub const SCENE_COUNT: u32 = 10;

/// Static metadata for each built-in showcase scene.
#[derive(Clone, Copy, Debug)]
pub struct SceneSpec {
    pub id: u32,
    pub slug: &'static str,
    pub title: &'static str,
    pub subtitle: &'static str,
    pub default_yaw: f32,
    pub default_pitch: f32,
    pub default_zoom: f32,
}

/// Ordered catalog of all 10 showcase scenes.
pub const SCENE_SPECS: [SceneSpec; SCENE_COUNT as usize] = [
    SceneSpec {
        id: 0,
        slug: "gltf-pbr-gallery",
        title: "glTF PBR Gallery",
        subtitle: "Embedded gallery.glb with 5-map PBR textures, procedural IBL sky, 4-cascade CSM shadows, and HDR bloom.",
        default_yaw: 0.65,
        default_pitch: 0.28,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 1,
        slug: "physical-pbr-matrix",
        title: "Physical PBR Matrix",
        subtitle: "35 Physical PBR spheres sweeping EON rough metal/diffuse, Clearcoat lacquer, Velvet Sheen, thin-film Iridescence, and Glass Transmission.",
        default_yaw: 0.08,
        default_pitch: 0.08,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 2,
        slug: "csm-shadows",
        title: "4-Cascade CSM Shadows",
        subtitle: "Wide architectural colonnade demonstrating texel-snapped 4-cascade Practical Split Scheme shadows across near, mid, and far geometry.",
        default_yaw: 0.56,
        default_pitch: 0.42,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 3,
        slug: "clustered-64-lights",
        title: "Clustered Forward+ (64 Lights)",
        subtitle: "64 live dynamic lights (56 orbiting colored point lights + 8 perimeter spotlights) illuminating brushed metal totems and HDR bloom.",
        default_yaw: 0.48,
        default_pitch: 0.36,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 4,
        slug: "gpu-skin-morph-ik",
        title: "GPU Skinning, Morph & IK",
        subtitle: "glTF skeletal skinning + morph target weights via Motion::sample_gpu alongside live analytical Two-Bone IK, 5-joint FABRIK, and spatial audio.",
        default_yaw: 0.36,
        default_pitch: 0.24,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 5,
        slug: "physics-sandbox",
        title: "6-DOF Physics Sandbox",
        subtitle: "Deterministic rigid-body solver with OBB-OBB SAT face clipping, spheres, capsules, angular impulses, sleeping, and interactive drops.",
        default_yaw: 0.62,
        default_pitch: 0.34,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 6,
        slug: "gaussian-splatting",
        title: "3D Gaussian Splatting",
        subtitle: "2,048 anisotropic 3D Gaussians projected via exact 2D EWA Jacobian conics and depth-sorted every frame. Drop any local .ply cloud.",
        default_yaw: 0.52,
        default_pitch: 0.24,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 7,
        slug: "live-shader-graph",
        title: "Live Shader Graph",
        subtitle: "DAG-to-WGSL compiler running all 7 tria-shader presets live on WebGPU, including vertex-displaced waves and real WGSL inspection.",
        default_yaw: 0.44,
        default_pitch: 0.28,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 8,
        slug: "deterministic-particles",
        title: "Deterministic Particles",
        subtitle: "Seed-deterministic billboard particle simulation with Fire, Fountain, Galaxy, Sparks, Smoke, and Snow presets and HDR additive bloom.",
        default_yaw: 0.45,
        default_pitch: 0.26,
        default_zoom: 1.0,
    },
    SceneSpec {
        id: 9,
        slug: "terrain-lod-octree",
        title: "SDF/fBm Terrain + QEM LOD + Octree",
        subtitle: "Procedural fBm terrain, Surface Nets SDF monolith, 3-level Garland-Heckbert QEM mesh simplification, Octree culling, and LineList helpers.",
        default_yaw: 0.68,
        default_pitch: 0.42,
        default_zoom: 1.0,
    },
];

/// Metadata about all 7 `tria-shader` presets.
pub const SHADER_PRESET_NAMES: [&str; 7] = [
    "hologram",
    "marble",
    "toon",
    "water",
    "dissolve",
    "iridescent_plasma",
    "displaced_waves",
];

/// Metadata about deterministic `tria-particles` presets.
pub const PARTICLE_PRESET_NAMES: [&str; 6] =
    ["fire", "fountain", "galaxy", "sparks", "smoke", "snow"];

/// Per-scene dynamic simulation state owned by [`crate::Exhibit`].
pub struct PhysicsState {
    pub world: PhysicsWorld,
    pub bridge: PhysicsBridge,
    pub sphere_mesh: Handle<MeshData>,
    pub box_mesh: Handle<MeshData>,
    pub capsule_mesh: Handle<MeshData>,
    pub dynamic_materials: Vec<Handle<Material>>,
    pub root: NodeId,
    pub spawn_counter: u32,
}

/// Per-scene clustered-lights orbital descriptors.
pub struct ClusteredLightsState {
    pub point_nodes: Vec<(NodeId, f32, f32, f32, [f32; 3])>,
    pub spot_nodes: Vec<(NodeId, f32, [f32; 3])>,
}

/// Per-scene live IK + FABRIK + audio rig state.
pub struct IkRigState {
    pub two_bone_nodes: [NodeId; 3],
    pub fabrik_nodes: Vec<NodeId>,
    pub target_node: NodeId,
    pub audio: SpatialAudioEngine,
}

/// Per-scene 3DGS splat state.
pub struct SplatState {
    pub cloud: SplatCloud,
    pub batch_index: usize,
    pub bounds: Option<Aabb>,
}

/// Per-scene compiled shader graph state.
pub struct ShaderGraphState {
    pub preset_index: u32,
    pub param0: f32,
    pub compiled_wgsl: String,
    pub graph_json: String,
    pub live_nodes: usize,
    pub eliminated_nodes: usize,
    pub has_vertex_stage: bool,
    pub hash: u64,
    pub target_nodes: Vec<NodeId>,
    pub target_meshes: Vec<Handle<MeshData>>,
}

/// Per-scene particle simulation state.
pub struct ParticleState {
    pub preset_index: u32,
    pub seed: u64,
    pub system: ParticleSystem,
    pub batch_index: usize,
}

/// Cached per-node LOD handles and local bounds for manual LOD inspection.
pub type LodBindingMeta = (NodeId, [Handle<MeshData>; 3], Handle<Material>, Aabb);

/// Per-scene Terrain + QEM LOD + Octree + debug helpers state.
pub struct TerrainLodState {
    pub manager: StageLodManager,
    pub lod_mode: u32, // 0=Auto Octree+QEM, 1=Force LOD0, 2=Force LOD1, 3=Force LOD2
    pub bindings_meta: Vec<LodBindingMeta>,
    pub terrain_bounds: Aabb,
    pub helper_nodes: Vec<NodeId>,
    pub show_helpers: bool,
    pub last_visible: usize,
    pub last_swaps: usize,
    pub lod0_tris: usize,
    pub lod1_tris: usize,
    pub lod2_tris: usize,
}

/// Container returned by each scene builder.
pub struct BuiltSceneState {
    pub stage: Stage,
    pub motion: Motion,
    pub spin: Vec<(NodeId, Vec3, f32, f32)>,
    pub focus: Vec3,
    pub distance: f32,
    pub clear: [f32; 4],
    pub warnings: Vec<String>,
    pub physics: Option<PhysicsState>,
    pub clustered: Option<ClusteredLightsState>,
    pub ik_rig: Option<IkRigState>,
    pub splats: Option<SplatState>,
    pub shader_graph: Option<ShaderGraphState>,
    pub particles: Option<ParticleState>,
    pub terrain_lod: Option<TerrainLodState>,
}

impl BuiltSceneState {
    fn blank(stage: Stage, focus: Vec3, distance: f32) -> Self {
        Self {
            stage,
            motion: Motion::default(),
            spin: Vec::new(),
            focus,
            distance,
            clear: [0.008, 0.011, 0.018, 1.0],
            warnings: Vec::new(),
            physics: None,
            clustered: None,
            ik_rig: None,
            splats: None,
            shader_graph: None,
            particles: None,
            terrain_lod: None,
        }
    }
}

fn csm_from_config(cfg: CsmConfig) -> CsmSettings {
    CsmSettings {
        cascade_count: cfg.cascade_count,
        lambda: cfg.lambda,
        resolution: cfg.resolution,
        max_distance: cfg.max_distance,
        depth_bias: cfg.depth_bias,
        normal_bias: cfg.normal_bias,
    }
}

fn checker_texture(size: u32, a: [u8; 3], b: [u8; 3], tiles: u32) -> Result<Arc<Texture>> {
    let mut rgba = Vec::with_capacity((size * size * 4) as usize);
    let step = (size / tiles.max(1)).max(1);
    for y in 0..size {
        for x in 0..size {
            let parity = ((x / step) + (y / step)) & 1;
            let rgb = if parity == 0 { a } else { b };
            rgba.extend_from_slice(&rgb);
            rgba.push(255);
        }
    }
    let mut tex = Texture::new(size, size, rgba)?;
    tex.generate_mipmaps();
    Ok(Arc::new(tex))
}

fn studio_post() -> PostProcessConfig {
    PostProcessConfig {
        bloom_enabled: true,
        bloom_threshold: 0.95,
        bloom_intensity: 0.28,
        ssao_enabled: true,
        ssao_radius: 0.45,
        ssao_bias: 0.025,
        ssao_intensity: 0.95,
        exposure: 1.05,
        vignette: 0.16,
        chromatic_aberration: 0.0,
        tone_map: ToneMapMode::Aces,
        fxaa_enabled: true,
        ..PostProcessConfig::default()
    }
}

fn base_stage() -> Stage {
    let mut stage = Stage::default();
    stage.environment = Some(IblData::procedural_studio(1.05));
    stage.post_process = studio_post();
    stage.lights.hemisphere = Some(HemisphereLight {
        sky_color: [0.30, 0.36, 0.46],
        ground_color: [0.10, 0.085, 0.07],
        intensity: 0.48,
    });
    stage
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

fn tr(v: Vec3) -> Transform {
    Transform::new(v, Quat::IDENTITY, Vec3::ONE)
}

fn attach_part(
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

/// Build any of the 10 built-in showcase scenes (`0..SCENE_COUNT`).
pub fn build_scene(mode: u32) -> Result<BuiltSceneState> {
    match mode {
        0 => build_gltf_pbr_gallery(),
        1 => build_physical_pbr_matrix(),
        2 => build_csm_shadows(),
        3 => build_clustered_64_lights(),
        4 => build_gpu_skin_morph_ik(),
        5 => build_physics_sandbox(),
        6 => build_gaussian_splats(),
        7 => build_live_shader_graph(0),
        8 => build_deterministic_particles(0, 2026),
        9 => build_terrain_lod_octree(),
        _ => Err(format!("Unknown scene mode {mode} (valid: 0..{})", SCENE_COUNT).into()),
    }
}

/// Scene 0: Embedded `gallery.glb` with 5-map PBR, IBL sky, CSM shadows, and HDR bloom.
fn build_gltf_pbr_gallery() -> Result<BuiltSceneState> {
    let asset = tria_assets::load_gltf(ATLAS)?;
    let mut model = Imported::from_asset(&asset)?;
    model.stage.environment = Some(IblData::procedural_studio(1.1));
    model.stage.csm = Some(csm_from_config(CsmConfig {
        cascade_count: 4,
        lambda: 0.65,
        resolution: 1024,
        max_distance: 40.0,
        depth_bias: 0.0015,
        normal_bias: 0.02,
    }));
    model.stage.post_process = studio_post();

    let mut spin = Vec::new();
    for item in model.stage.scene.world_nodes()? {
        if let Some(node) = model.stage.scene.node(item.id) {
            match node.name() {
                "Atlas" => spin.push((item.id, Vec3::Y, 0.0, 0.33)),
                "Orrery" => spin.push((item.id, Vec3::Y, 0.42, 0.105)),
                _ => {}
            }
        }
    }

    let mut state = BuiltSceneState::blank(model.stage, Vec3::Y * 2.06, 9.65);
    state.motion = model.motion;
    state.spin = spin;
    state.warnings = model.warnings;
    Ok(state)
}

/// Scene 1: 5x7 Physical PBR Matrix (EON Rough/Metal, Clearcoat, Sheen, Iridescence, Transmission).
fn build_physical_pbr_matrix() -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.post_process.bloom_intensity = 0.24;
    stage.lights.points.push(PointLight {
        position: Vec3::new(-4.8, 3.2, 4.2),
        color: [1.0, 0.72, 0.36],
        intensity: 26.0,
        range: 20.0,
    });
    stage.lights.points.push(PointLight {
        position: Vec3::new(4.8, -2.0, 4.6),
        color: [0.35, 0.68, 1.0],
        intensity: 22.0,
        range: 20.0,
    });

    let root = stage.scene.add_root(Node::new("Physical PBR Matrix"))?;
    let sphere = stage.meshes.insert(MeshData::uv_sphere(0.44, 32, 18)?);

    // Textured dark checkered backdrop panel so Glass Transmission & Iridescence refract cleanly.
    let backdrop_mesh = stage.meshes.insert(MeshData::cuboid(9.4, 6.4, 0.14)?);
    let backdrop_tex = checker_texture(256, [24, 30, 42], [44, 52, 66], 16)?;
    let backdrop_mat = stage.materials.insert(Material {
        base_color: [0.85, 0.88, 0.94, 1.0],
        metallic: 0.08,
        roughness: 0.65,
        texture: Some(backdrop_tex),
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Transmission Backdrop",
        backdrop_mesh,
        backdrop_mat,
        tr(Vec3::new(0.0, 0.0, -1.25)),
    )?;

    for row in 0..5 {
        for col in 0..7 {
            let t = col as f32 / 6.0;
            let (name, mat) = match row {
                0 => (
                    format!("EON Copper · Rough {t:.2}"),
                    Material {
                        base_color: [0.91, 0.44, 0.16, 1.0],
                        metallic: 1.0 - t * 0.85,
                        roughness: 0.06 + t * 0.92,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    },
                ),
                1 => (
                    format!("Clearcoat {t:.2}"),
                    Material {
                        base_color: [0.72, 0.11, 0.12, 1.0],
                        metallic: 0.35,
                        roughness: 0.52,
                        clearcoat: t,
                        clearcoat_roughness: 0.04 + (1.0 - t) * 0.25,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    },
                ),
                2 => (
                    format!("Sheen Velvet {t:.2}"),
                    Material {
                        base_color: [0.12, 0.16, 0.26, 1.0],
                        metallic: 0.0,
                        roughness: 0.82,
                        sheen_color: [0.15 + 0.80 * t, 0.12 + 0.62 * t, 0.26 + 0.40 * (1.0 - t)],
                        sheen_roughness: 0.22 + (1.0 - t) * 0.68,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    },
                ),
                3 => {
                    let thickness = 180.0 + t * 520.0;
                    (
                        format!("Iridescence {thickness:.0}nm"),
                        Material {
                            base_color: [0.22, 0.25, 0.32, 1.0],
                            metallic: 0.88,
                            roughness: 0.18,
                            iridescence: 0.25 + 0.75 * t,
                            iridescence_ior: 1.3 + 0.45 * t,
                            iridescence_thickness: thickness,
                            shading_model: ShadingModel::Physical,
                            ..Default::default()
                        },
                    )
                }
                _ => {
                    let ior = 1.15 + t * 0.85;
                    (
                        format!("Transmission · IOR {ior:.2}"),
                        Material {
                            base_color: [0.84, 0.94, 0.98, 0.35 + (1.0 - t) * 0.45],
                            metallic: 0.0,
                            roughness: 0.05 + (1.0 - t) * 0.22,
                            ior,
                            transmission: 0.25 + 0.72 * t,
                            shading_model: ShadingModel::Physical,
                            ..Default::default()
                        },
                    )
                }
            };
            let mat_handle = stage.materials.insert(mat);
            attach_part(
                &mut stage,
                root,
                name,
                sphere,
                mat_handle,
                tr(Vec3::new(
                    (col as f32 - 3.0) * 1.15,
                    (2.0 - row as f32) * 1.12,
                    0.0,
                )),
            )?;
        }
    }

    let mut state = BuiltSceneState::blank(stage, Vec3::ZERO, 12.8);
    state.spin.push((root, Vec3::Y, 0.0, 0.06));
    Ok(state)
}

/// Scene 2: Wide architectural colonnade demonstrating 4-cascade CSM shadows.
fn build_csm_shadows() -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    let cfg = CsmConfig {
        cascade_count: 4,
        lambda: 0.65,
        resolution: 1024,
        max_distance: 68.0,
        depth_bias: 0.0015,
        normal_bias: 0.025,
    };
    stage.csm = Some(csm_from_config(cfg));
    stage.lights.fog = Fog::Exp2 {
        color: [0.014, 0.019, 0.029],
        density: 0.012,
    };

    let root = stage.scene.add_root(Node::new("CSM Courtyard"))?;
    let floor_tex = checker_texture(512, [68, 72, 78], [46, 50, 56], 24)?;
    let floor_mat = stage.materials.insert(Material {
        base_color: [0.92, 0.90, 0.86, 1.0],
        metallic: 0.04,
        roughness: 0.78,
        texture: Some(floor_tex),
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let stone_mat = stage.materials.insert(Material {
        base_color: [0.68, 0.65, 0.60, 1.0],
        metallic: 0.05,
        roughness: 0.68,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let brass_mat = stage.materials.insert(Material {
        base_color: [0.92, 0.60, 0.20, 1.0],
        metallic: 0.88,
        roughness: 0.24,
        clearcoat: 0.35,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let copper_mat = stage.materials.insert(Material {
        base_color: [0.78, 0.38, 0.20, 1.0],
        metallic: 0.75,
        roughness: 0.32,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });

    let floor_mesh = stage.meshes.insert(MeshData::cuboid(48.0, 0.4, 54.0)?);
    attach_part(
        &mut stage,
        root,
        "Courtyard Floor",
        floor_mesh,
        floor_mat,
        tr(Vec3::new(0.0, -0.2, -4.0)),
    )?;

    let pillar_mesh = stage.meshes.insert(MeshData::cylinder(0.42, 6.0, 24)?);
    let cap_mesh = stage.meshes.insert(MeshData::cuboid(1.15, 0.32, 1.15)?);
    let beam_mesh = stage.meshes.insert(MeshData::cuboid(0.85, 0.55, 5.2)?);

    // Two deep colonnade aisles spanning z = +14 to z = -22 (testing all 4 cascades).
    for row in 0..8 {
        let z = 14.0 - row as f32 * 5.0;
        for &side in &[-6.0_f32, 6.0_f32] {
            let tag = if side < 0.0 { "West" } else { "East" };
            attach_part(
                &mut stage,
                root,
                format!("{tag} Pillar {}", row + 1),
                pillar_mesh,
                stone_mat,
                tr(Vec3::new(side, 3.0, z)),
            )?;
            attach_part(
                &mut stage,
                root,
                format!("{tag} Capital {}", row + 1),
                cap_mesh,
                copper_mat,
                tr(Vec3::new(side, 6.1, z)),
            )?;
            if row < 7 {
                attach_part(
                    &mut stage,
                    root,
                    format!("{tag} Lintel {}", row + 1),
                    beam_mesh,
                    stone_mat,
                    tr(Vec3::new(side, 6.45, z - 2.5)),
                )?;
            }
        }
    }

    // Cross-spanning cantilever arches at near, mid, and far depth planes.
    let arch_mesh = stage.meshes.insert(MeshData::cuboid(13.2, 0.65, 0.9)?);
    for (idx, z) in [11.5_f32, -1.0, -13.5].into_iter().enumerate() {
        attach_part(
            &mut stage,
            root,
            format!("Cascade Arch {}", idx + 1),
            arch_mesh,
            copper_mat,
            tr(Vec3::new(0.0, 6.95, z)),
        )?;
    }

    // Central sundial obelisk + rotating shadow rings.
    let plinth_mesh = stage.meshes.insert(MeshData::cuboid(3.6, 0.6, 3.6)?);
    attach_part(
        &mut stage,
        root,
        "Sundial Plinth",
        plinth_mesh,
        stone_mat,
        tr(Vec3::new(0.0, 0.3, 1.5)),
    )?;
    let obelisk_mesh = stage.meshes.insert(tria::geometry::cone(0.55, 5.2, 6)?);
    attach_part(
        &mut stage,
        root,
        "Gnomon Spire",
        obelisk_mesh,
        brass_mat,
        tr(Vec3::new(0.0, 3.1, 1.5)),
    )?;

    let ring_mesh = stage
        .meshes
        .insert(tria::geometry::torus(2.2, 0.14, 48, 16)?);
    let outer_ring = attach_part(
        &mut stage,
        root,
        "Shadow Ring Outer",
        ring_mesh,
        brass_mat,
        tr(Vec3::new(0.0, 3.6, 1.5)),
    )?;
    let inner_ring = attach_part(
        &mut stage,
        root,
        "Shadow Ring Inner",
        ring_mesh,
        copper_mat,
        Transform::new(
            Vec3::new(0.0, 3.6, 1.5),
            Quat::from_axis_angle(Vec3::X, 0.9).unwrap(),
            Vec3::ONE * 0.68,
        ),
    )?;

    // Directional sun gizmo helper showing light direction vector.
    let sun_gizmo = light_gizmo(&LightGizmoDesc::Directional {
        origin: Vec3::new(0.0, 8.2, 1.5),
        direction: Vec3::new(0.35, -0.85, -0.4).try_normalize().unwrap(),
        length: 2.2,
    })?;
    let _ = attach_helper(
        &mut stage,
        "Sun Direction Gizmo",
        sun_gizmo,
        [0.95, 0.68, 0.2, 1.0],
    )?;

    let mut state = BuiltSceneState::blank(stage, Vec3::new(0.0, 2.2, -1.5), 21.0);
    state.spin.push((outer_ring, Vec3::Y, 0.0, 0.35));
    state.spin.push((inner_ring, Vec3::Z, 0.5, -0.55));
    Ok(state)
}

/// Scene 3: Clustered Forward+ with 64 live dynamic lights (56 Point + 8 Spot).
fn build_clustered_64_lights() -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.environment = Some(IblData::procedural_studio(0.28));
    stage.lights.hemisphere = Some(HemisphereLight {
        sky_color: [0.06, 0.08, 0.14],
        ground_color: [0.03, 0.025, 0.03],
        intensity: 0.25,
    });
    stage.post_process.bloom_enabled = true;
    stage.post_process.bloom_threshold = 0.72;
    stage.post_process.bloom_intensity = 0.52;
    stage.post_process.exposure = 1.1;

    let root = stage
        .scene
        .add_root(Node::new("Clustered Hall (64 Lights)"))?;
    let floor_mesh = stage.meshes.insert(MeshData::cuboid(24.0, 0.3, 24.0)?);
    let floor_mat = stage.materials.insert(Material {
        base_color: [0.16, 0.18, 0.22, 1.0],
        metallic: 0.55,
        roughness: 0.32,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Reflective Floor",
        floor_mesh,
        floor_mat,
        tr(Vec3::new(0.0, -0.15, 0.0)),
    )?;

    // Central brushed-steel torus knot catching specular highlights from all 64 lights.
    let knot_mesh = stage
        .meshes
        .insert(tria::geometry::torus_knot(1.35, 0.34, 96, 20, 3, 2)?);
    let chrome_mat = stage.materials.insert(Material {
        base_color: [0.84, 0.86, 0.90, 1.0],
        metallic: 0.92,
        roughness: 0.18,
        clearcoat: 0.5,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let centerpiece = attach_part(
        &mut stage,
        root,
        "Chrome Knot",
        knot_mesh,
        chrome_mat,
        tr(Vec3::new(0.0, 2.2, 0.0)),
    )?;

    // 16 brushed-metal totems in a 4x4 grid.
    let totem_mesh = stage.meshes.insert(MeshData::cylinder(0.36, 3.4, 20)?);
    let totem_mat = stage.materials.insert(Material {
        base_color: [0.42, 0.44, 0.48, 1.0],
        metallic: 0.78,
        roughness: 0.28,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    for gx in 0..4 {
        for gz in 0..4 {
            let x = (gx as f32 - 1.5) * 4.4;
            let z = (gz as f32 - 1.5) * 4.4;
            if x.abs() < 2.5 && z.abs() < 2.5 {
                continue;
            }
            attach_part(
                &mut stage,
                root,
                format!("Metal Totem {gx}-{gz}"),
                totem_mesh,
                totem_mat,
                tr(Vec3::new(x, 1.7, z)),
            )?;
        }
    }

    // 56 PointLights + 8 SpotLights = 64 live clustered lights, each with an emissive orb marker.
    let orb_mesh = stage.meshes.insert(tria::geometry::icosahedron(0.11, 1)?);
    let mut point_nodes = Vec::with_capacity(56);
    for i in 0..56 {
        let col = i % 8;
        let row = i / 8;
        let hue = (i as f32 / 56.0).rem_euclid(1.0);
        let color = hsv_to_rgb(hue, 0.88, 1.0);
        let mat = stage.materials.insert(Material {
            base_color: [color[0], color[1], color[2], 1.0],
            emissive: [color[0] * 3.5, color[1] * 3.5, color[2] * 3.5],
            unlit: true,
            ..Default::default()
        });
        let base_x = (col as f32 - 3.5) * 2.25;
        let base_z = (row as f32 - 3.0) * 2.35;
        let phase = i as f32 * 0.41;
        let pos = Vec3::new(base_x, 1.1 + (phase.sin() * 0.5 + 0.5) * 2.2, base_z);
        let id = attach_part(
            &mut stage,
            root,
            format!("Point Light {:02}", i + 1),
            orb_mesh,
            mat,
            tr(pos),
        )?;
        stage.lights.points.push(PointLight {
            position: pos,
            color,
            intensity: 7.5,
            range: 6.5,
        });
        point_nodes.push((id, base_x, base_z, phase, color));
    }

    let mut spot_nodes = Vec::with_capacity(8);
    for s in 0..8 {
        let angle = s as f32 * TAU / 8.0;
        let color = hsv_to_rgb((s as f32 / 8.0 + 0.08).rem_euclid(1.0), 0.75, 1.0);
        let mat = stage.materials.insert(Material {
            base_color: [color[0], color[1], color[2], 1.0],
            emissive: [color[0] * 4.2, color[1] * 4.2, color[2] * 4.2],
            unlit: true,
            ..Default::default()
        });
        let pos = Vec3::new(angle.cos() * 7.8, 4.8, angle.sin() * 7.8);
        let dir = (Vec3::new(0.0, 1.4, 0.0) - pos)
            .try_normalize()
            .unwrap_or(-Vec3::Y);
        let id = attach_part(
            &mut stage,
            root,
            format!("Spot Light {:02}", s + 1),
            orb_mesh,
            mat,
            Transform::new(pos, Quat::IDENTITY, Vec3::ONE * 1.45),
        )?;
        stage.lights.spots.push(SpotLight {
            position: pos,
            direction: dir,
            color,
            intensity: 28.0,
            range: 16.0,
            inner_angle: 0.24,
            outer_angle: 0.52,
        });
        spot_nodes.push((id, angle, color));
    }

    let mut state = BuiltSceneState::blank(stage, Vec3::new(0.0, 1.6, 0.0), 17.5);
    state.clear = [0.004, 0.006, 0.011, 1.0];
    state.spin.push((centerpiece, Vec3::Y, 0.0, 0.25));
    state.clustered = Some(ClusteredLightsState {
        point_nodes,
        spot_nodes,
    });
    Ok(state)
}

/// Scene 4: GPU Skinning & Morph Targets (`ribbon.glb` via `Motion::sample_gpu`) + Two-Bone IK + FABRIK + Audio.
fn build_gpu_skin_morph_ik() -> Result<BuiltSceneState> {
    let asset = tria_assets::load_gltf(RIBBON)?;
    let mut model = Imported::from_asset(&asset)?;
    model.stage.environment = Some(IblData::procedural_studio(1.0));
    model.stage.post_process = studio_post();

    let stage = &mut model.stage;
    let rig_root = stage.scene.add_root(Node::new("IK & FABRIK Rig"))?;

    let floor_mesh = stage.meshes.insert(MeshData::cuboid(8.0, 0.12, 6.0)?);
    let floor_mat = stage.materials.insert(Material {
        base_color: [0.14, 0.16, 0.20, 1.0],
        metallic: 0.2,
        roughness: 0.72,
        ..Default::default()
    });
    attach_part(
        stage,
        rig_root,
        "Rig Base",
        floor_mesh,
        floor_mat,
        tr(Vec3::new(0.0, -0.76, 0.0)),
    )?;

    let joint_mesh = stage.meshes.insert(MeshData::uv_sphere(0.14, 20, 12)?);
    let limb_mesh = stage.meshes.insert(MeshData::cuboid(0.11, 0.85, 0.11)?);
    let amber_mat = stage.materials.insert(Material {
        base_color: [0.91, 0.61, 0.17, 1.0],
        metallic: 0.72,
        roughness: 0.25,
        clearcoat: 0.4,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let copper_mat = stage.materials.insert(Material {
        base_color: [0.78, 0.39, 0.20, 1.0],
        metallic: 0.65,
        roughness: 0.30,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let cyan_mat = stage.materials.insert(Material {
        base_color: [0.24, 0.74, 0.84, 1.0],
        metallic: 0.58,
        roughness: 0.28,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let target_mat = stage.materials.insert(Material {
        base_color: [1.0, 0.76, 0.28, 1.0],
        emissive: [2.8, 1.6, 0.35],
        ..Default::default()
    });

    // Analytical Two-Bone IK chain on the left (x = -2.1)
    let shoulder = attach_part(
        stage,
        rig_root,
        "IK Shoulder",
        joint_mesh,
        amber_mat,
        tr(Vec3::new(-2.1, -0.55, 0.4)),
    )?;
    let _upper_vis = attach_part(
        stage,
        shoulder,
        "IK Upper Limb",
        limb_mesh,
        copper_mat,
        tr(Vec3::new(0.0, 0.5, 0.0)),
    )?;
    let elbow = attach_part(
        stage,
        shoulder,
        "IK Elbow",
        joint_mesh,
        amber_mat,
        tr(Vec3::new(0.0, 1.0, 0.0)),
    )?;
    let _lower_vis = attach_part(
        stage,
        elbow,
        "IK Lower Limb",
        limb_mesh,
        copper_mat,
        tr(Vec3::new(0.0, 0.48, 0.0)),
    )?;
    let hand = attach_part(
        stage,
        elbow,
        "IK Hand",
        joint_mesh,
        amber_mat,
        tr(Vec3::new(0.0, 0.95, 0.0)),
    )?;

    // 5-Joint FABRIK chain on the right (x = +2.1)
    let mut fabrik_nodes = Vec::with_capacity(5);
    let mut parent = rig_root;
    for j in 0..5 {
        let pos = if j == 0 {
            Vec3::new(2.1, -0.55, 0.4)
        } else {
            Vec3::new(0.0, 0.58, 0.0)
        };
        let jid = attach_part(
            stage,
            parent,
            format!("FABRIK Joint {j}"),
            joint_mesh,
            cyan_mat,
            tr(pos),
        )?;
        fabrik_nodes.push(jid);
        parent = jid;
    }

    // Orbiting IK target orb
    let target_node = attach_part(
        stage,
        rig_root,
        "IK Target Beacon",
        joint_mesh,
        target_mat,
        tr(Vec3::new(0.0, 0.9, 1.0)),
    )?;

    // Wire spatial 3D audio source onto the orbiting IK target beacon.
    let mut audio = SpatialAudioEngine::default();
    let clip = AudioClip::sine(220.0, 0.25, 48_000, 0.3);
    audio.add_source(AudioSource::new(SpatialSource::default(), clip).with_node(target_node));

    // Sample initial GPU skin palette & morph weights right away so frame 0 is live.
    if model.motion.clips().next().is_some() {
        let _ = model
            .motion
            .sample_gpu(&mut model.stage, 0, 0.35, Playback::PingPong);
    }

    let mut state = BuiltSceneState::blank(model.stage, Vec3::new(0.0, 0.45, 0.25), 7.6);
    state.motion = model.motion;
    state.warnings = model.warnings;
    state.ik_rig = Some(IkRigState {
        two_bone_nodes: [shoulder, elbow, hand],
        fabrik_nodes,
        target_node,
        audio,
    });
    Ok(state)
}

/// Scene 5: Deterministic 6-DOF Rigid-Body Physics Sandbox with interactive body drops.
fn build_physics_sandbox() -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.csm = Some(csm_from_config(CsmConfig {
        cascade_count: 4,
        lambda: 0.65,
        resolution: 1024,
        max_distance: 45.0,
        depth_bias: 0.0015,
        normal_bias: 0.02,
    }));

    let root = stage.scene.add_root(Node::new("Physics Sandbox"))?;
    let floor_tex = checker_texture(256, [34, 40, 50], [48, 56, 68], 12)?;
    let floor_mesh = stage.meshes.insert(MeshData::cuboid(18.0, 0.4, 18.0)?);
    let floor_mat = stage.materials.insert(Material {
        base_color: [0.85, 0.88, 0.92, 1.0],
        metallic: 0.08,
        roughness: 0.72,
        texture: Some(floor_tex),
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Arena Floor",
        floor_mesh,
        floor_mat,
        tr(Vec3::new(0.0, -0.2, 0.0)),
    )?;

    let box_mesh = stage.meshes.insert(MeshData::cuboid(1.0, 1.0, 1.0)?);
    let sphere_mesh = stage.meshes.insert(MeshData::uv_sphere(0.45, 24, 14)?);
    let capsule_mesh = stage
        .meshes
        .insert(tria::geometry::capsule(0.32, 0.76, 8, 16)?);

    let dynamic_materials = vec![
        stage.materials.insert(Material {
            base_color: [0.91, 0.61, 0.17, 1.0],
            metallic: 0.35,
            roughness: 0.32,
            clearcoat: 0.45,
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
            clearcoat: 0.6,
            shading_model: ShadingModel::Physical,
            ..Default::default()
        }),
        stage.materials.insert(Material {
            base_color: [0.64, 0.70, 0.76, 1.0],
            metallic: 0.82,
            roughness: 0.22,
            shading_model: ShadingModel::Physical,
            ..Default::default()
        }),
    ];

    let mut world = PhysicsWorld::default();
    world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
    let mut bridge = PhysicsBridge::new();

    // 3-tier pyramid of OBB boxes
    let mut idx = 0usize;
    for layer in 0..3 {
        let count = 3 - layer;
        let y = 0.5 + layer as f32 * 1.02;
        for c in 0..count {
            let x = (c as f32 - (count as f32 - 1.0) * 0.5) * 1.08;
            let mut body =
                RigidBody::dynamic_box(Vec3::new(x, y, 0.0), Vec3::new(0.5, 0.5, 0.5), 1.8);
            body.material = PhysicsMaterial {
                restitution: 0.18,
                friction: 0.65,
            };
            let bid = world.add_body(body);
            let nid = attach_part(
                &mut stage,
                root,
                format!("OBB Crate {}", idx + 1),
                box_mesh,
                dynamic_materials[idx % dynamic_materials.len()],
                tr(body.position),
            )?;
            bridge.bind(bid, nid);
            idx += 1;
        }
    }

    // Dynamic spheres & capsules poised to tumble onto the pyramid
    for (i, pos) in [
        Vec3::new(-2.1, 2.4, 0.6),
        Vec3::new(2.0, 3.1, -0.5),
        Vec3::new(0.15, 4.8, 0.18),
    ]
    .into_iter()
    .enumerate()
    {
        let mut body = RigidBody::dynamic_sphere(pos, 0.45, 2.4);
        body.material = PhysicsMaterial {
            restitution: 0.55,
            friction: 0.42,
        };
        if i == 2 {
            body.velocity = Vec3::new(0.12, -1.2, -0.08);
        }
        let bid = world.add_body(body);
        let nid = attach_part(
            &mut stage,
            root,
            format!("Sphere {}", i + 1),
            sphere_mesh,
            dynamic_materials[(idx + i) % dynamic_materials.len()],
            tr(pos),
        )?;
        bridge.bind(bid, nid);
    }

    for (i, pos) in [Vec3::new(-1.2, 4.4, -0.4), Vec3::new(1.3, 5.2, 0.45)]
        .into_iter()
        .enumerate()
    {
        let mut body = RigidBody::dynamic_capsule(pos, 0.32, 0.38, 1.6);
        body.rotation = Quat::from_axis_angle(Vec3::Z, 0.45 * (i as f32 + 1.0)).unwrap();
        body.angular_velocity = Vec3::new(0.6, 0.4, -0.5);
        body.material = PhysicsMaterial {
            restitution: 0.35,
            friction: 0.5,
        };
        let bid = world.add_body(body);
        let nid = attach_part(
            &mut stage,
            root,
            format!("Capsule {}", i + 1),
            capsule_mesh,
            dynamic_materials[(idx + 3 + i) % dynamic_materials.len()],
            Transform::new(pos, body.rotation, Vec3::ONE),
        )?;
        bridge.bind(bid, nid);
    }

    // Warm-start a few tiny substeps so contact manifold initializes cleanly.
    world.step_fixed(1.0 / 60.0, 1.0 / 120.0, 4);
    tria_extras::sync_physics_to_stage(&bridge, &world, &mut stage);

    let mut state = BuiltSceneState::blank(stage, Vec3::new(0.0, 2.2, 0.0), 12.8);
    state.physics = Some(PhysicsState {
        world,
        bridge,
        sphere_mesh,
        box_mesh,
        capsule_mesh,
        dynamic_materials,
        root,
        spawn_counter: 0,
    });
    Ok(state)
}

/// Scene 6: True Anisotropic EWA 3D Gaussian Splatting (`procedural_gallery_cloud` + `.ply` support).
fn build_gaussian_splats() -> Result<BuiltSceneState> {
    let cloud = procedural_gallery_cloud(2026, 2048);
    build_splat_scene_from_cloud(cloud, "Procedural 3DGS Gallery (2,048)")
}

/// Helper reused both by Scene 6 and local `.ply` drag-and-drop loader.
pub fn build_splat_scene_from_cloud(cloud: SplatCloud, label: &str) -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.post_process.bloom_enabled = false;
    stage.post_process.ssao_enabled = false;

    let root = stage.scene.add_root(Node::new(label))?;
    let bounds = cloud.bounds();
    let (focus, distance) = if let Some(b) = bounds {
        let r = b.half_extents().length().max(0.5);
        (b.center(), (r * 3.4).max(3.2))
    } else {
        (Vec3::ZERO, 6.5)
    };

    // Subtle dark pedestal under the cloud bounds for grounding and picking.
    let base_y = bounds.map_or(-1.2, |b| b.min().y - 0.14);
    let pad_w = bounds.map_or(3.2, |b| {
        (b.half_extents().x.max(b.half_extents().z) * 2.2).max(1.8)
    });
    let plinth_mesh = stage.meshes.insert(MeshData::cuboid(pad_w, 0.16, pad_w)?);
    let plinth_mat = stage.materials.insert(Material {
        base_color: [0.11, 0.14, 0.19, 1.0],
        metallic: 0.35,
        roughness: 0.55,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Splat Plinth",
        plinth_mesh,
        plinth_mat,
        tr(Vec3::new(focus.x, base_y, focus.z)),
    )?;

    if let Some(b) = bounds {
        stage
            .debug_lines
            .push(aabb_helper(b, [0.91, 0.61, 0.17, 0.72]));
    }

    let batch_index = push_splat_cloud(&mut stage, &cloud, Mat4::IDENTITY);
    let mut state = BuiltSceneState::blank(stage, focus, distance);
    state.clear = [0.006, 0.008, 0.014, 1.0];
    state.splats = Some(SplatState {
        cloud,
        batch_index,
        bounds,
    });
    Ok(state)
}

/// Compile one of the 7 `tria-shader` presets into a `(CompiledShader, CustomShaderSource, Material, String)`.
pub fn compile_shader_preset(
    preset_index: u32,
    param0: f32,
) -> Result<(CompiledShader, CustomShaderSource, Material, String)> {
    let idx = preset_index.min((SHADER_PRESET_NAMES.len() - 1) as u32);
    let name = SHADER_PRESET_NAMES[idx as usize];
    let (compiled, graph_json) = match idx {
        0 => {
            let (g, out) = shader_presets::hologram();
            (g.compile_wgsl(out)?, g.to_json(out, None)?)
        }
        1 => {
            let (g, out) = shader_presets::marble();
            (g.compile_wgsl(out)?, g.to_json(out, None)?)
        }
        2 => {
            let (g, out) = shader_presets::toon();
            (g.compile_wgsl(out)?, g.to_json(out, None)?)
        }
        3 => {
            let (g, out) = shader_presets::water();
            (g.compile_wgsl(out)?, g.to_json(out, None)?)
        }
        4 => {
            let (g, out) = shader_presets::dissolve();
            (g.compile_wgsl(out)?, g.to_json(out, None)?)
        }
        5 => {
            let (g, out) = shader_presets::iridescent_plasma();
            (g.compile_wgsl(out)?, g.to_json(out, None)?)
        }
        _ => {
            let (g, out, disp) = shader_presets::displaced_waves();
            (
                g.compile_wgsl_with_displacement(out, disp)?,
                g.to_json(out, Some(disp))?,
            )
        }
    };

    let mut params = [0.0_f32; 16];
    params[0] = param0;
    let source = tria::app::custom_shader_source(name, &compiled, params);

    // Representative PBR fallback factors for CPU preview while WebGPU runs the real WGSL.
    let (base_color, metallic, roughness, emissive, blend, double_sided) = match idx {
        0 => (
            [0.14, 0.85, 0.96, 0.78],
            0.1,
            0.15,
            [0.1, 0.65, 0.8],
            true,
            true,
        ),
        1 => (
            [0.88, 0.85, 0.80, 1.0],
            0.0,
            0.18,
            [0.0, 0.0, 0.0],
            false,
            false,
        ),
        2 => (
            [0.84, 0.44, 0.22, 1.0],
            0.05,
            0.65,
            [0.04, 0.02, 0.0],
            false,
            false,
        ),
        3 => (
            [0.10, 0.44, 0.56, 0.88],
            0.15,
            0.08,
            [0.04, 0.12, 0.18],
            true,
            true,
        ),
        4 => (
            [0.26, 0.28, 0.32, 1.0],
            0.65,
            0.35,
            [0.75, 0.26, 0.06],
            true,
            true,
        ),
        5 => (
            [0.62, 0.40, 0.84, 1.0],
            0.85,
            0.16,
            [0.18, 0.12, 0.28],
            false,
            false,
        ),
        _ => (
            [0.14, 0.52, 0.66, 1.0],
            0.12,
            0.14,
            [0.02, 0.08, 0.14],
            false,
            true,
        ),
    };
    let material = Material {
        base_color,
        metallic,
        roughness,
        emissive,
        blend,
        double_sided,
        ..Default::default()
    };
    Ok((compiled, source, material, graph_json))
}

/// Parses, validates, and compiles a deterministic JSON shader graph document for live Studio reload.
pub fn compile_shader_graph_json(
    json: &str,
    param0: f32,
) -> Result<(CompiledShader, CustomShaderSource, Material, String)> {
    let doc = tria_shader::ShaderGraph::from_json(json)?;
    let compiled = match doc.displacement {
        Some(disp) => doc.graph.compile_wgsl_with_displacement(doc.output, disp)?,
        None => doc.graph.compile_wgsl(doc.output)?,
    };
    let canonical_json = doc.graph.to_json(doc.output, doc.displacement)?;
    let mut params = [0.0_f32; 16];
    params[0] = param0;
    let source = tria::app::custom_shader_source("custom_json_graph", &compiled, params);
    let material = Material {
        base_color: [0.5, 0.7, 0.9, 1.0],
        metallic: 0.25,
        roughness: 0.25,
        double_sided: true,
        ..Default::default()
    };
    Ok((compiled, source, material, canonical_json))
}

/// Scene 7: Live Shader Graph (switchable across all 7 `tria-shader` presets + real WGSL inspector).
fn build_live_shader_graph(preset_index: u32) -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.post_process.bloom_enabled = true;
    stage.post_process.bloom_threshold = 0.82;
    stage.post_process.bloom_intensity = 0.38;

    let root = stage.scene.add_root(Node::new("Live Shader Stage"))?;

    let (compiled, source, mut custom_mat, graph_json) = compile_shader_preset(preset_index, 0.0)?;
    let shader_hash = source.hash;
    let shader_handle = stage.register_shader(source);
    custom_mat.shading_model = ShadingModel::CustomShader(shader_handle);
    let mat_handle = stage.materials.insert(custom_mat);

    let plinth_mesh = stage.meshes.insert(MeshData::cylinder(2.4, 0.28, 48)?);
    let plinth_mat = stage.materials.insert(Material {
        base_color: [0.10, 0.12, 0.17, 1.0],
        metallic: 0.45,
        roughness: 0.45,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Shader Plinth",
        plinth_mesh,
        plinth_mat,
        tr(Vec3::new(0.0, -1.35, 0.0)),
    )?;

    // Centerpiece torus knot + flanking sphere + subdivided grid (so displaced_waves visibly ripples!).
    let knot_mesh = stage
        .meshes
        .insert(tria::geometry::torus_knot(1.0, 0.30, 96, 22, 3, 2)?);
    let sphere_mesh = stage.meshes.insert(MeshData::uv_sphere(0.68, 40, 24)?);
    let flat_heights = vec![0.0_f32; 24 * 24];
    let wave_sheet_mesh = stage.meshes.insert(tria::geometry::terrain_from_heightmap(
        &flat_heights,
        24,
        24,
        3.8,
        3.8,
    )?);

    let knot_node = attach_part(
        &mut stage,
        root,
        "Shader Knot",
        knot_mesh,
        mat_handle,
        tr(Vec3::new(0.0, 0.55, 0.0)),
    )?;
    let sphere_node = attach_part(
        &mut stage,
        root,
        "Shader Sphere",
        sphere_mesh,
        mat_handle,
        tr(Vec3::new(-2.15, 0.15, 0.55)),
    )?;
    let sheet_node = attach_part(
        &mut stage,
        root,
        "Displaced Wave Sheet",
        wave_sheet_mesh,
        mat_handle,
        tr(Vec3::new(0.0, -1.02, 0.0)),
    )?;

    let mut state = BuiltSceneState::blank(stage, Vec3::new(0.0, 0.15, 0.0), 9.8);
    state.spin.push((knot_node, Vec3::Y, 0.0, 0.28));
    state.spin.push((sphere_node, Vec3::Y, 0.4, -0.22));
    state.shader_graph = Some(ShaderGraphState {
        preset_index,
        param0: 0.0,
        compiled_wgsl: compiled.wgsl,
        graph_json,
        live_nodes: compiled.live_node_count,
        eliminated_nodes: compiled.eliminated_node_count,
        has_vertex_stage: compiled.has_vertex_stage,
        hash: shader_hash,
        target_nodes: vec![knot_node, sphere_node, sheet_node],
        target_meshes: vec![knot_mesh, sphere_mesh, wave_sheet_mesh],
    });
    Ok(state)
}

/// Create one of the deterministic `tria-particles` presets and warm-step it.
pub fn create_particle_preset(preset_index: u32, seed: u64) -> (ParticleSystem, bool) {
    let origin = Vec3::new(0.0, 0.45, 0.0);
    let (mut sys, additive) = match preset_index {
        0 => (particle_presets::fire(origin, seed), true),
        1 => (particle_presets::fountain(origin, seed), true),
        2 => (
            particle_presets::galaxy(Vec3::new(0.0, 1.8, 0.0), seed),
            true,
        ),
        3 => (
            particle_presets::sparks(Vec3::new(0.0, 1.1, 0.0), seed),
            true,
        ),
        4 => (particle_presets::smoke(origin, seed), false),
        _ => (
            particle_presets::snow(Vec3::new(0.0, 4.0, 0.0), seed),
            false,
        ),
    };
    // Warm-up deterministically so frame 0 is immediately rich and visible.
    for _ in 0..45 {
        sys.step(1.0 / 60.0);
    }
    (sys, additive)
}

/// Scene 8: Seed-Deterministic Particle Simulation (`fire`, `fountain`, `galaxy`, `sparks`, `smoke`, `snow`).
fn build_deterministic_particles(preset_index: u32, seed: u64) -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.environment = Some(IblData::procedural_studio(0.45));
    stage.post_process.bloom_enabled = true;
    stage.post_process.bloom_threshold = 0.72;
    stage.post_process.bloom_intensity = 0.55;

    let root = stage.scene.add_root(Node::new("Particle Emitter Stage"))?;
    let floor_mesh = stage.meshes.insert(MeshData::cuboid(12.0, 0.24, 12.0)?);
    let floor_mat = stage.materials.insert(Material {
        base_color: [0.10, 0.12, 0.16, 1.0],
        metallic: 0.4,
        roughness: 0.48,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Emitter Floor",
        floor_mesh,
        floor_mat,
        tr(Vec3::new(0.0, -0.12, 0.0)),
    )?;

    let ring_mesh = stage
        .meshes
        .insert(tria::geometry::torus(0.95, 0.10, 48, 16)?);
    let brazier_mat = stage.materials.insert(Material {
        base_color: [0.78, 0.40, 0.18, 1.0],
        metallic: 0.82,
        roughness: 0.28,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Emitter Ring",
        ring_mesh,
        brazier_mat,
        tr(Vec3::new(0.0, 0.22, 0.0)),
    )?;

    let core_mesh = stage.meshes.insert(MeshData::uv_sphere(0.24, 20, 12)?);
    let core_mat = stage.materials.insert(Material {
        base_color: [1.0, 0.62, 0.20, 1.0],
        emissive: [2.6, 1.15, 0.22],
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "Emitter Core",
        core_mesh,
        core_mat,
        tr(Vec3::new(0.0, 0.26, 0.0)),
    )?;

    stage.lights.points.push(PointLight {
        position: Vec3::new(0.0, 1.2, 0.0),
        color: [1.0, 0.62, 0.24],
        intensity: 18.0,
        range: 14.0,
    });

    let (system, additive) = create_particle_preset(preset_index, seed);
    let batch_index = push_particle_system(&mut stage, &system, additive, None);

    let mut state = BuiltSceneState::blank(stage, Vec3::new(0.0, 1.65, 0.0), 9.6);
    state.clear = [0.005, 0.007, 0.012, 1.0];
    state.particles = Some(ParticleState {
        preset_index,
        seed,
        system,
        batch_index,
    });
    Ok(state)
}

/// Scene 9: fBm Terrain + Surface Nets SDF Monolith + QEM LOD + Octree Culling + `tria-extras` LineList helpers.
fn build_terrain_lod_octree() -> Result<BuiltSceneState> {
    let mut stage = base_stage();
    stage.octree_enabled = true;
    stage.csm = Some(csm_from_config(CsmConfig {
        cascade_count: 4,
        lambda: 0.65,
        resolution: 1024,
        max_distance: 64.0,
        depth_bias: 0.0015,
        normal_bias: 0.025,
    }));

    let root = stage
        .scene
        .add_root(Node::new("Terrain + QEM LOD + Octree"))?;

    // 1. fBm heightmap terrain
    let (tw, td) = (40_u32, 40_u32);
    let heights = tria::geometry::fbm_heightmap(tw, td, 0.095, 1.45, 5);
    let terrain_mesh_data = tria::geometry::terrain_from_heightmap(&heights, tw, td, 24.0, 24.0)?;
    let terrain_bounds = terrain_mesh_data.bounds().unwrap_or_else(|| {
        Aabb::new(Vec3::new(-12.0, -2.0, -12.0), Vec3::new(12.0, 2.0, 12.0)).unwrap()
    });
    let terrain_mesh = stage.meshes.insert(terrain_mesh_data);
    let terrain_tex = checker_texture(256, [66, 86, 62], [52, 68, 52], 16)?;
    let terrain_mat = stage.materials.insert(Material {
        base_color: [0.84, 0.88, 0.78, 1.0],
        metallic: 0.04,
        roughness: 0.86,
        texture: Some(terrain_tex),
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    attach_part(
        &mut stage,
        root,
        "fBm Procedural Terrain",
        terrain_mesh,
        terrain_mat,
        Transform::IDENTITY,
    )?;

    // 2. Surface Nets SDF organic metaball monolith hovering at terrain center
    let sdf_mesh_data = tria::geometry::surface_nets_sdf(
        |p| {
            let s1 = (p - Vec3::new(-0.55, 0.15, 0.0)).length() - 0.82;
            let s2 = (p - Vec3::new(0.55, -0.1, 0.25)).length() - 0.75;
            let s3 = (p - Vec3::new(0.0, 0.65, -0.2)).length() - 0.64;
            // Smooth min blend
            let k = 0.45_f32;
            let smin = |a: f32, b: f32| {
                let h = (k - (a - b).abs()).max(0.0) / k;
                a.min(b) - h * h * k * 0.25
            };
            smin(smin(s1, s2), s3)
        },
        Vec3::new(-1.85, -1.85, -1.85),
        Vec3::new(1.85, 1.85, 1.85),
        20,
    )?;
    let sdf_mesh = stage.meshes.insert(sdf_mesh_data);
    let sdf_mat = stage.materials.insert(Material {
        base_color: [0.91, 0.61, 0.17, 1.0],
        metallic: 0.76,
        roughness: 0.22,
        clearcoat: 0.55,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });
    let sdf_node = attach_part(
        &mut stage,
        root,
        "Surface Nets SDF Monolith",
        sdf_mesh,
        sdf_mat,
        tr(Vec3::new(0.0, 3.2, 0.0)),
    )?;

    // 3. Garland-Heckbert QEM LOD chain (LOD0 -> LOD1 -> LOD2) managed by StageLodManager + Octree
    let lod0_data = tria::geometry::icosahedron(0.85, 3)?;
    let lod0_tris = lod0_data.triangle_count();
    let lod1_data = simplify_mesh_qem(&lod0_data, (lod0_tris / 3).max(48))?;
    let lod1_tris = lod1_data.triangle_count();
    let lod2_data = simplify_mesh_qem(&lod0_data, (lod0_tris / 10).max(20))?;
    let lod2_tris = lod2_data.triangle_count();

    let local_bounds = lod0_data.bounds().unwrap();
    let h_lod0 = stage.meshes.insert(lod0_data);
    let h_lod1 = stage.meshes.insert(lod1_data);
    let h_lod2 = stage.meshes.insert(lod2_data);

    let lod_mat = stage.materials.insert(Material {
        base_color: [0.76, 0.42, 0.24, 1.0],
        metallic: 0.52,
        roughness: 0.34,
        shading_model: ShadingModel::Physical,
        ..Default::default()
    });

    let world_bounds = Aabb::new(Vec3::new(-32.0, -16.0, -32.0), Vec3::new(32.0, 24.0, 32.0))
        .ok_or("invalid world bounds")?;
    let mut manager = StageLodManager::new(world_bounds, 4, 5);
    let mut bindings_meta = Vec::new();

    for i in 0..12 {
        let angle = i as f32 * TAU / 12.0;
        let radius = if i % 2 == 0 { 5.8 } else { 9.8 };
        let x = angle.cos() * radius;
        let z = angle.sin() * radius;
        let gx = (((x / 24.0) + 0.5) * (tw - 1) as f32).clamp(0.0, (tw - 1) as f32) as u32;
        let gz = (((z / 24.0) + 0.5) * (td - 1) as f32).clamp(0.0, (td - 1) as f32) as u32;
        let y = heights[(gz * tw + gx) as usize] + 0.95;

        let nid = attach_part(
            &mut stage,
            root,
            format!("QEM LOD Beacon {:02}", i + 1),
            h_lod0,
            lod_mat,
            tr(Vec3::new(x, y, z)),
        )?;
        let group = LodGroup::new(
            vec![
                LodLevel {
                    max_distance: 14.0,
                    payload: h_lod0,
                },
                LodLevel {
                    max_distance: 24.0,
                    payload: h_lod1,
                },
                LodLevel {
                    max_distance: 120.0,
                    payload: h_lod2,
                },
            ],
            1.2,
        );
        manager.add_binding(StageLodBinding {
            node: nid,
            local_bounds,
            levels: group,
            material: lod_mat,
            layer_mask: u32::MAX,
            active_level: Some(0),
        });
        bindings_meta.push((nid, [h_lod0, h_lod1, h_lod2], lod_mat, local_bounds));
    }

    // 4. tria-extras LineList debug helpers: grid, axes, terrain AABB, light gizmo.
    let helper_nodes = vec![
        attach_helper(
            &mut stage,
            "Helper: Ground Grid",
            grid_line_mesh(26.0, 26)?,
            [0.24, 0.30, 0.40, 0.85],
        )?,
        attach_helper(
            &mut stage,
            "Helper: World Axes",
            axes_line_mesh(Vec3::new(0.0, 0.05, 0.0), 3.2)?,
            [1.0, 1.0, 1.0, 1.0],
        )?,
        attach_helper(
            &mut stage,
            "Helper: Terrain AABB",
            bounding_box_helper(terrain_bounds)?,
            [0.91, 0.61, 0.17, 0.9],
        )?,
        attach_helper(
            &mut stage,
            "Helper: Light Gizmo",
            light_gizmo(&LightGizmoDesc::Point {
                position: Vec3::new(0.0, 6.2, 0.0),
                radius: 0.75,
                segments: 16,
            })?,
            [0.98, 0.78, 0.32, 1.0],
        )?,
    ];

    stage.lights.points.push(PointLight {
        position: Vec3::new(0.0, 6.2, 0.0),
        color: [1.0, 0.78, 0.42],
        intensity: 24.0,
        range: 20.0,
    });

    let mut state = BuiltSceneState::blank(stage, Vec3::new(0.0, 1.3, 0.0), 22.5);
    state.spin.push((sdf_node, Vec3::Y, 0.0, 0.35));
    state.terrain_lod = Some(TerrainLodState {
        manager,
        lod_mode: 0,
        bindings_meta,
        terrain_bounds,
        helper_nodes,
        show_helpers: true,
        last_visible: 12,
        last_swaps: 0,
        lod0_tris,
        lod1_tris,
        lod2_tris,
    });
    Ok(state)
}
