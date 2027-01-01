//! Shared v1.0.0 Studio engine powering the interactive WebGPU/CPU WASM app,
//! native captures, and automated visual/integration tests.

use std::fmt::Write as _;
use std::sync::Arc;

use tria::geometry::Frustum;
use tria::prelude::*;
use tria_animation::{apply_fabrik_to_scene, apply_two_bone_ik_to_scene};
use tria_assets::Limits;
use tria_extras::{
    EditCommand, EditHistory, EditHistoryKind, GizmoMode, GizmoSpace, TransformGizmo, aabb_helper,
    camera_frustum_batch, skeleton_batch, sync_audio_to_stage, sync_gizmo_to_physics,
    sync_particle_system, sync_physics_to_stage, sync_projected_splats,
};
use tria_physics::{PhysicsMaterial, RigidBody};
use tria_splats::SplatCloud;

pub mod scenes;

pub use scenes::{PARTICLE_PRESET_NAMES, SCENE_COUNT, SCENE_SPECS, SHADER_PRESET_NAMES, SceneSpec};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

/// Embedded showcase glTF model (`gallery.glb`).
pub const ATLAS: &[u8] = include_bytes!("../../../crates/tria-assets/fixtures/gallery.glb");
/// Embedded skinned + morphed glTF model (`ribbon.glb`).
pub const RIBBON: &[u8] = include_bytes!("../../../crates/tria-assets/fixtures/ribbon.glb");

/// Interactive material overrides applied from the Studio Inspector.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct MaterialOverride {
    pub active: bool,
    pub roughness: f32,
    pub metallic: f32,
    pub clearcoat: f32,
    pub sheen: f32,
    pub iridescence: f32,
}

/// Interactive lighting & post-processing state controlled by the Studio Inspector.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct InspectorSettings {
    pub sun_azimuth: f32,
    pub sun_elevation: f32,
    pub ibl_intensity: f32,
    pub post: PostProcessConfig,
    pub material: MaterialOverride,
}

impl Default for InspectorSettings {
    fn default() -> Self {
        Self {
            sun_azimuth: -0.28,
            sun_elevation: 0.85,
            ibl_intensity: 1.05,
            post: PostProcessConfig {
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
            },
            material: MaterialOverride {
                active: false,
                roughness: 0.35,
                metallic: 0.5,
                clearcoat: 0.0,
                sheen: 0.0,
                iridescence: 0.0,
            },
        }
    }
}

/// Live subsystem telemetry exported to the Studio HUD.
#[derive(Clone, Copy, Debug, Default)]
pub struct StudioTelemetry {
    pub physics_bodies: usize,
    pub sleeping_bodies: usize,
    pub splat_count: usize,
    pub particle_count: usize,
    pub light_count: usize,
    pub visible_lods: usize,
    pub lod_swaps: usize,
    pub csm_cascades: usize,
}

// Preserve both independent native lighting options before the first local HDR/EXR adoption.
struct OriginalIbl {
    environment: Option<IblData>,
    light: Option<tria::render::EnvironmentLighting>,
}

/// Ordered preflight for Studio's existing visible static GLB writer.
/// No variant promises successful serialization or a result within its size cap.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StaticGlbExportReadiness {
    /// The source is not an admitted unanimated local static binary glTF.
    UnsupportedSource,
    /// The complete hierarchy/world transforms could not be evaluated.
    InvalidHierarchy,
    /// A visible active-layer binding is missing its mesh or material.
    MissingBinding,
    /// A visible active-layer nonempty draw is unsupported by this route.
    UnsupportedDraw,
    /// No eligible visible nonempty mesh exists on an active layer.
    NoVisibleMeshes,
    /// The existing visible static GLB preflight succeeded.
    Ready,
}

/// Persistent scene, simulation, and inspector state shared across frames.
pub struct Exhibit {
    mode: u32,
    // Only admitted local binary glTF triangle meshes may use the static GLB route.
    static_local_glb: bool,
    // Original imported attachment ownership survives undoable detachments.
    // None marks a shared material, even if one binding is later tombstoned.
    #[cfg(target_arch = "wasm32")]
    authored_roughness_owners:
        std::collections::HashMap<tria::render::Handle<Material>, Option<NodeId>>,
    // Exact represented local TRS from the actual admitted imported scene.
    #[cfg(target_arch = "wasm32")]
    original_imported_transforms: std::collections::HashMap<NodeId, Transform>,
    stage: Stage,
    motion: Motion,
    active_clip: usize,
    // Scene-local preview policy; a new Exhibit always starts at PingPong.
    clip_preview_policy: Playback,
    spin: Vec<(NodeId, Vec3, f32, f32)>,
    focus: Vec3,
    distance: f32,
    // One reversible camera-only frame operation, independent of scene history.
    previous_frame_view: Option<(Vec3, f32)>,
    clear: [f32; 4],
    chosen: Option<NodeId>,
    gizmo: TransformGizmo,
    gizmo_visible: bool,
    history: EditHistory,
    original_ibl: Option<OriginalIbl>,
    last_time: Option<f32>,
    last_camera: Option<PerspectiveCamera>,
    /// Live inspector settings (lighting, post-processing, material override).
    pub settings: InspectorSettings,
    /// Loader diagnostics for this asset or scene.
    pub warnings: Vec<String>,
    physics: Option<scenes::PhysicsState>,
    clustered: Option<scenes::ClusteredLightsState>,
    ik_rig: Option<scenes::IkRigState>,
    splats: Option<scenes::SplatState>,
    shader_graph: Option<scenes::ShaderGraphState>,
    particles: Option<scenes::ParticleState>,
    terrain_lod: Option<scenes::TerrainLodState>,
}

impl Exhibit {
    /// Construct one of the 10 built-in Rust-rendered showcase scenes (`0..SCENE_COUNT`).
    pub fn new(mode: u32) -> Result<Self> {
        let built = scenes::build_scene(mode)?;
        let mut settings = InspectorSettings {
            post: built.stage.post_process,
            ..Default::default()
        };
        if let Some(env) = &built.stage.environment {
            settings.ibl_intensity = env.intensity;
        }
        Ok(Self {
            mode,
            static_local_glb: false,
            #[cfg(target_arch = "wasm32")]
            authored_roughness_owners: Default::default(),
            #[cfg(target_arch = "wasm32")]
            original_imported_transforms: Default::default(),
            stage: built.stage,
            motion: built.motion,
            active_clip: 0,
            clip_preview_policy: Playback::PingPong,
            spin: built.spin,
            focus: built.focus,
            distance: built.distance,
            previous_frame_view: None,
            clear: built.clear,
            chosen: None,
            gizmo: TransformGizmo::new(),
            gizmo_visible: false,
            history: EditHistory::new(),
            original_ibl: None,
            last_time: None,
            last_camera: None,
            settings,
            warnings: built.warnings,
            physics: built.physics,
            clustered: built.clustered,
            ik_rig: built.ik_rig,
            splats: built.splats,
            shader_graph: built.shader_graph,
            particles: built.particles,
            terrain_lod: built.terrain_lod,
        })
    }

    /// Open a local binary glTF (`.glb`), JSON glTF (`.gltf`), Wavefront `.obj`, or 3DGS `.ply`.
    /// Embedded glTF resources retain renderer-aware sampling and instance-color metadata.
    /// This single-file route never resolves external sidecars.
    pub fn load(data: &[u8]) -> Result<Self> {
        Self::load_local(data, None)
    }

    /// Open a JSON glTF with one explicitly supplied local binary companion.
    /// The URI must be the same literal, plain basename as the selected file.
    /// No path normalization, filesystem lookup, or external fetch is performed.
    pub fn load_gltf_pair(data: &[u8], name: &str, bytes: &[u8]) -> Result<Self> {
        if data.len().saturating_add(bytes.len()) > 64 * 1024 * 1024 {
            return Err("64 MiB combined file limit exceeded".into());
        }
        if data.iter().find(|v| !v.is_ascii_whitespace()) != Some(&b'{') {
            return Err("Choose a JSON .gltf and its single named .bin companion.".into());
        }
        if !Self::plain_local_bin_name(name) {
            return Err("Use a plain local .bin filename, not a path or URL.".into());
        }
        let limits = Limits {
            allow_duplicate_key_times: true,
            ..Default::default()
        };
        let dependencies = tria_assets::inspect_gltf_buffer_dependencies(data, limits)?;
        match dependencies.as_slice() {
            [expected] if !Self::plain_local_bin_name(expected) => {
                return Err(
                    "The glTF companion must be a plain local .bin filename, not a path or URL."
                        .into(),
                );
            }
            [expected] if expected.as_str() != name => {
                return Err(
                    format!("Choose the named .bin companion {expected:?}, not {name:?}.").into(),
                );
            }
            [_] => {}
            _ => return Err("Choose a .gltf with exactly one named local .bin dependency.".into()),
        }
        Self::load_local(data, Some((name, bytes)))
            .map_err(|error| format!("Companion {name}: {error}").into())
    }

    /// Open a JSON glTF with precisely one named local binary and one named PNG.
    /// This independent, bounded route never resolves paths or fetches resources.
    /// Validate even an unused declared PNG before attempting to construct an Exhibit.
    pub fn load_gltf_trio(
        data: &[u8],
        bin_name: &str,
        bin: &[u8],
        png_name: &str,
        png: &[u8],
    ) -> Result<Self> {
        if data
            .len()
            .saturating_add(bin.len())
            .saturating_add(png.len())
            > 64 * 1024 * 1024
        {
            return Err("64 MiB combined file limit exceeded".into());
        }
        if !Self::plain_local_bin_name(bin_name) || !Self::plain_local_trio_name(png_name, ".png") {
            return Err("Choose plain local .bin and .png filenames, not paths or URLs.".into());
        }
        let limits = Limits {
            allow_duplicate_key_times: true,
            ..Default::default()
        };
        tria_assets::validate_gltf_textured_trio(data, bin_name, png_name, limits)?;
        if !png.starts_with(b"\x89PNG\r\n\x1a\n") {
            return Err("The PNG companion must contain PNG image bytes.".into());
        }
        // Decode even an unused declared image using the existing bounded
        // decoder. The normal importer retains the encoded resource and its
        // actual sampled texture policy; the preflight pixels are discarded.
        tria_assets::decode_image(png, limits)
            .map_err(|error| format!("PNG companion: {error}"))?;
        Self::load_local_with_png(data, Some((bin_name, bin)), Some((png_name, png)))
            .map_err(|error| format!("Textured glTF companions: {error}").into())
    }

    fn plain_local_trio_name(name: &str, extension: &str) -> bool {
        name.len() > extension.len()
            && name.len() <= 255
            && name.to_ascii_lowercase().ends_with(extension)
            && name
                .as_bytes()
                .first()
                .copied()
                .is_some_and(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))
            && name
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-' | b'.'))
    }

    fn plain_local_bin_name(name: &str) -> bool {
        name.len() > 4
            && name.len() <= 255
            && name.to_ascii_lowercase().ends_with(".bin")
            && name
                .as_bytes()
                .first()
                .copied()
                .is_some_and(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))
            && name
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-' | b'.'))
    }

    fn load_local(data: &[u8], companion: Option<(&str, &[u8])>) -> Result<Self> {
        Self::load_local_with_png(data, companion, None)
    }

    fn load_local_with_png(
        data: &[u8],
        companion: Option<(&str, &[u8])>,
        png: Option<(&str, &[u8])>,
    ) -> Result<Self> {
        if data.len() > 64 * 1024 * 1024 {
            return Err("64 MiB file limit exceeded".into());
        }
        if data.starts_with(b"ply\n") || data.starts_with(b"ply\r\n") {
            return Self::load_ply(data, "Local 3DGS PLY");
        }
        let limits = Limits {
            allow_duplicate_key_times: true,
            ..Default::default()
        };
        // Keep the renderer-aware wrapper alive across the same low-level
        // geometry preflight. The wrapping-only Asset conversion intentionally
        // drops its sampling and optional instance-color metadata.
        enum LocalAsset {
            Gltf(tria_assets::ParsedGltf),
            Obj(tria_assets::Asset),
        }
        let source = if data.starts_with(b"glTF")
            || data.iter().find(|v| !v.is_ascii_whitespace()) == Some(&b'{')
        {
            LocalAsset::Gltf(tria_assets::load_gltf_with_sampler_filters(
                data,
                limits,
                |uri| {
                    companion
                        .filter(|(name, _)| *name == uri)
                        .or_else(|| png.filter(|(name, _)| *name == uri))
                        .map(|(_, bytes)| std::borrow::Cow::Borrowed(bytes))
                },
            )?)
        } else {
            let text = std::str::from_utf8(data)?;
            LocalAsset::Obj(tria_assets::load_obj_with(text, limits, |_| None)?)
        };
        let asset = match &source {
            LocalAsset::Gltf(parsed) => parsed.asset(),
            LocalAsset::Obj(asset) => asset,
        };
        // Do not infer static eligibility solely from an empty clip list:
        // skin and morph data can exist without a playable animation.
        let static_local_glb = data.starts_with(b"glTF")
            && asset.animations.is_empty()
            && asset.skins.is_empty()
            && asset
                .nodes
                .iter()
                .all(|node| node.skin.is_none() && node.weights.is_none())
            && !asset.meshes.is_empty()
            && asset.meshes.iter().all(|mesh| {
                mesh.weights.is_empty()
                    && mesh.primitives.iter().all(|primitive| {
                        primitive.mesh.topology() == Topology::TriangleList
                            && primitive.influences.is_none()
                            && primitive.morph_targets.is_empty()
                    })
            });
        let instance = asset.instantiate()?;
        let mut triangles = 0usize;
        let mut draws = 0usize;
        for (_, i) in &instance.bindings {
            for primitive in &asset.meshes[*i].primitives {
                triangles = triangles.saturating_add(primitive.mesh.triangle_count());
                draws += 1;
                if triangles > 1_200_000 || draws > 8192 {
                    return Err("Viewer limit of 1.2M triangles or 8192 primitives exceeded".into());
                }
            }
        }
        let mut model = match &source {
            LocalAsset::Gltf(parsed) => Imported::from_parsed_gltf(parsed)?,
            LocalAsset::Obj(asset) => Imported::from_asset(asset)?,
        };
        #[cfg(target_arch = "wasm32")]
        let original_imported_transforms = {
            let mut originals = std::collections::HashMap::new();
            if static_local_glb {
                // Use the real Imported::stage IDs, never the validation-only
                // instance above. Excluded source nodes have no live ID.
                let count = model
                    .nodes
                    .iter()
                    .flatten()
                    .try_fold(0usize, |count, _| count.checked_add(1))
                    .filter(|&count| count <= limits.max_entries)
                    .ok_or("Imported transform snapshot exceeds the entry limit")?;
                originals.try_reserve(count)?;
                for &id in model.nodes.iter().flatten() {
                    let transform = *model
                        .stage
                        .scene
                        .node(id)
                        .ok_or("Imported transform snapshot node is missing")?
                        .transform();
                    if originals.insert(id, transform).is_some() {
                        return Err("Imported transform snapshot has duplicate node IDs".into());
                    }
                }
            }
            originals
        };
        model.stage.environment = Some(IblData::procedural_studio(1.05));
        model.stage.post_process = InspectorSettings::default().post;
        if model.motion.clips().next().is_some() {
            let _ = model
                .motion
                .sample_gpu(&mut model.stage, 0, 0.0, Playback::PingPong);
        }
        let full = model.stage.extract(Mat4::IDENTITY, Vec3::Z, false)?;
        let bounds = full
            .draws
            .iter()
            .filter_map(|d| d.mesh.bounds()?.transformed(d.model))
            .reduce(Aabb::union)
            .ok_or("No renderable triangles")?;
        let distance = bounds.half_extents().length() * 3.8;
        if !distance.is_finite() || distance < 1e-8 {
            return Err("Degenerate model dimensions".into());
        }
        #[cfg(target_arch = "wasm32")]
        let authored_roughness_owners = {
            let mut owners = std::collections::HashMap::new();
            if static_local_glb {
                for node in model.stage.scene.world_nodes()? {
                    for binding in model.stage.node_bindings(node.id) {
                        owners
                            .entry(binding.material)
                            .and_modify(|owner| *owner = None)
                            .or_insert(Some(node.id));
                    }
                }
            }
            owners
        };
        Ok(Self {
            mode: SCENE_COUNT,
            static_local_glb,
            #[cfg(target_arch = "wasm32")]
            authored_roughness_owners,
            #[cfg(target_arch = "wasm32")]
            original_imported_transforms,
            stage: model.stage,
            motion: model.motion,
            active_clip: 0,
            clip_preview_policy: Playback::PingPong,
            spin: Vec::new(),
            focus: bounds.center(),
            distance,
            previous_frame_view: None,
            clear: [0.008, 0.011, 0.018, 1.0],
            chosen: None,
            gizmo: TransformGizmo::new(),
            gizmo_visible: false,
            history: EditHistory::new(),
            original_ibl: None,
            last_time: None,
            last_camera: None,
            settings: InspectorSettings::default(),
            warnings: model.warnings,
            physics: None,
            clustered: None,
            ik_rig: None,
            splats: None,
            shader_graph: None,
            particles: None,
            terrain_lod: None,
        })
    }

    /// Load a local ASCII or binary little-endian 3D Gaussian Splatting `.ply` file.
    pub fn load_ply(data: &[u8], label: &str) -> Result<Self> {
        let cloud = SplatCloud::parse_ply(data, SplatCloud::DEFAULT_MAX_SPLATS)
            .map_err(|e| format!("Invalid PLY splat cloud: {e}"))?;
        let count = cloud.len();
        if count == 0 {
            return Err("PLY file contains zero valid Gaussian splats".into());
        }
        let built = scenes::build_splat_scene_from_cloud(cloud, label)?;
        let settings = InspectorSettings {
            post: built.stage.post_process,
            ..Default::default()
        };
        Ok(Self {
            mode: SCENE_COUNT,
            static_local_glb: false,
            #[cfg(target_arch = "wasm32")]
            authored_roughness_owners: Default::default(),
            #[cfg(target_arch = "wasm32")]
            original_imported_transforms: Default::default(),
            stage: built.stage,
            motion: Motion::default(),
            active_clip: 0,
            clip_preview_policy: Playback::PingPong,
            spin: Vec::new(),
            focus: built.focus,
            distance: built.distance,
            previous_frame_view: None,
            clear: built.clear,
            chosen: None,
            gizmo: TransformGizmo::new(),
            gizmo_visible: false,
            history: EditHistory::new(),
            original_ibl: None,
            last_time: None,
            last_camera: None,
            settings,
            warnings: vec![format!("Loaded {count} 3D Gaussian splats")],
            physics: None,
            clustered: None,
            ik_rig: None,
            splats: built.splats,
            shader_graph: None,
            particles: None,
            terrain_lod: None,
        })
    }

    /// Decode a local Radiance RGBE `.hdr` or OpenEXR `.exr` image and install it live as the
    /// scene's IBL map. The first successful adoption preserves the original lighting.
    pub fn load_hdr(&mut self, data: &[u8]) -> Result<(u32, u32)> {
        let hdr = if data.len() >= 4 && &data[..4] == b"\x76\x2f\x31\x01" {
            tria_assets::decode_exr(data, Limits::default())?
        } else {
            tria_assets::decode_hdr(data, Limits::default())?
        };
        let (w, h) = (hdr.width, hdr.height);
        let ibl = IblData::from_equirectangular_hdr(w, h, hdr.data, self.settings.ibl_intensity)?;
        // Decode and construct the entire new IBL first. A malformed image
        // does not replace the active source or the original snapshot.
        if self.original_ibl.is_none() {
            self.original_ibl = Some(OriginalIbl {
                environment: self.stage.environment.take(),
                light: self.stage.lights.environment.take(),
            });
        }
        self.stage.lights.environment = Some(ibl.sh9);
        self.stage.environment = Some(ibl);
        Ok((w, h))
    }

    /// Dimensions of the active local HDR/EXR lighting override, if any.
    #[must_use]
    pub fn local_ibl_dimensions(&self) -> Option<(u32, u32)> {
        self.original_ibl.as_ref()?;
        let EnvironmentMap::EquirectangularHdr { width, height, .. } =
            &self.stage.environment.as_ref()?.map
        else {
            return None;
        };
        Some((*width, *height))
    }

    /// Restore the scene's original lighting at the latest IBL intensity.
    /// This is a lighting-only operation, not a scene-history command.
    /// Return false if no local override is active or the intensity is invalid.
    pub fn restore_local_ibl(&mut self) -> bool {
        let intensity = self.settings.ibl_intensity;
        if !intensity.is_finite() || self.local_ibl_dimensions().is_none() {
            return false;
        }
        let Some(original) = self.original_ibl.take() else {
            return false;
        };
        self.stage.environment = original.environment;
        self.stage.lights.environment = original.light;
        self.set_ibl_intensity(intensity);
        true
    }

    /// Extrude 3D beveled metallic typography from a dropped `.ttf` or `.otf` font via `tria::text`.
    pub fn load_font_text(font_bytes: &[u8], text: &str, label: &str) -> Result<Self> {
        let mesh = tria::text::extrude_text(
            font_bytes,
            text,
            tria::text::TextOptions {
                size: 1.8,
                depth: 0.34,
                curve_segments: 6,
                bevel_size: 0.03,
                bevel_segments: 2,
                ..Default::default()
            },
        )
        .map_err(|e| format!("Font extrusion failed: {e}"))?;
        let bounds = mesh.bounds().ok_or("Empty extruded text bounds")?;
        let mut stage = Stage::default();
        stage.environment = Some(IblData::procedural_studio(1.15));
        stage.post_process = InspectorSettings::default().post;
        let mesh_h = stage.meshes.insert(mesh);
        let mat_h = stage.materials.insert(Material {
            base_color: [0.92, 0.66, 0.24, 1.0],
            metallic: 0.88,
            roughness: 0.22,
            clearcoat: 0.4,
            ..Default::default()
        });
        let id = stage.scene.add_root(Node::new(label.to_owned()))?;
        stage.attach(id, mesh_h, mat_h)?;
        let distance = bounds.half_extents().length().max(0.5) * 3.2;
        Ok(Self {
            mode: SCENE_COUNT,
            static_local_glb: false,
            #[cfg(target_arch = "wasm32")]
            authored_roughness_owners: Default::default(),
            #[cfg(target_arch = "wasm32")]
            original_imported_transforms: Default::default(),
            stage,
            motion: Motion::default(),
            active_clip: 0,
            clip_preview_policy: Playback::PingPong,
            spin: vec![(id, Vec3::Y, 0.0, 0.35)],
            focus: bounds.center(),
            distance,
            previous_frame_view: None,
            clear: [0.008, 0.011, 0.018, 1.0],
            chosen: None,
            gizmo: TransformGizmo::new(),
            gizmo_visible: false,
            history: EditHistory::new(),
            original_ibl: None,
            last_time: None,
            last_camera: None,
            settings: InspectorSettings::default(),
            warnings: vec![format!("Extruded 3D text from {label}")],
            physics: None,
            clustered: None,
            ik_rig: None,
            splats: None,
            shader_graph: None,
            particles: None,
            terrain_lod: None,
        })
    }

    /// Returns `true` when the active scene contains live spatial 3D audio emitters.
    #[must_use]
    pub fn has_audio(&self) -> bool {
        self.ik_rig.is_some()
    }

    /// Mix `frames` stereo f32 PCM frames `[L0, R0, ...]` from the active scene's
    /// `SpatialAudioEngine` (synchronized to the live camera listener pose).
    pub fn mix_audio_stereo(&mut self, frames: usize, sample_rate: u32) -> Vec<f32> {
        let n = frames.clamp(1, 4096);
        let mut out = vec![0.0_f32; n * 2];
        if let Some(ik) = &mut self.ik_rig {
            if let Some(cam) = self.last_camera {
                let fwd = (cam.target() - cam.eye())
                    .try_normalize()
                    .unwrap_or(-Vec3::Z);
                ik.audio.listener = tria_audio::AudioListener {
                    position: cam.eye(),
                    forward: fwd,
                    up: Vec3::Y,
                    velocity: Vec3::ZERO,
                };
            }
            ik.audio.mix_stereo_f32(&mut out, n, sample_rate.max(8_000));
        }
        out
    }

    /// Active scene index (`0..SCENE_COUNT`, or `SCENE_COUNT` for a loaded local asset).
    #[must_use]
    pub fn mode(&self) -> u32 {
        self.mode
    }

    /// Borrow the underlying authoring [`Stage`].
    #[must_use]
    pub fn stage(&self) -> &Stage {
        &self.stage
    }

    /// Select an animation clip index when the scene carries glTF animation clips.
    pub fn set_clip(&mut self, clip_index: usize) {
        let count = self.motion.clips().count();
        if count > 0 {
            self.active_clip = clip_index.min(count - 1);
        }
    }

    // This preview is only for a currently playable clip in a local import,
    // never a built-in showcase or a static local asset.
    #[cfg(target_arch = "wasm32")]
    fn local_clip_preview_available(&self) -> bool {
        self.mode == SCENE_COUNT
            && self
                .motion
                .clips()
                .nth(self.active_clip)
                .is_some_and(|(_, duration)| duration.is_finite() && duration > 0.0)
    }

    #[cfg(target_arch = "wasm32")]
    fn clip_preview_label(&self) -> &'static str {
        match self.clip_preview_policy {
            Playback::PingPong => "ping-pong",
            Playback::Repeat => "repeat",
            Playback::Once => "hold",
        }
    }

    /// Authoritative active local preview, or null outside its narrow scope.
    #[cfg(target_arch = "wasm32")]
    fn clip_preview_state_json(&self) -> String {
        if !self.local_clip_preview_available() {
            return "null".to_owned();
        }
        format!(
            r#"{{"clipIndex":{},"mode":"{}"}}"#,
            self.active_clip,
            self.clip_preview_label()
        )
    }

    /// Change only the preview policy, not the animation, global clock,
    /// current pose, selection or history. The next ordinary frame samples
    /// the unchanged clock using the existing Motion implementation.
    #[cfg(target_arch = "wasm32")]
    fn set_clip_preview_policy(&mut self, clip: u64, expected: &str, next: &str) -> bool {
        if !self.local_clip_preview_available()
            || self.gizmo.is_dragging()
            || clip != self.active_clip as u64
            || expected != self.clip_preview_label()
        {
            return false;
        }
        let next = match next {
            "ping-pong" => Playback::PingPong,
            "repeat" => Playback::Repeat,
            "hold" => Playback::Once,
            _ => return false,
        };
        if next == self.clip_preview_policy {
            return false;
        }
        self.clip_preview_policy = next;
        true
    }

    /// Drop a fresh dynamic rigid body into Scene 5 (`0=Sphere`, `1=Box`, `2=Capsule`).
    pub fn drop_physics_body(&mut self, kind: u32) -> Result<usize> {
        let Some(phys) = &mut self.physics else {
            return Err("Current scene does not have an active physics world".into());
        };
        if phys.world.bodies().len() >= 72 {
            return Ok(phys.world.bodies().len());
        }
        let n = phys.spawn_counter;
        phys.spawn_counter = phys.spawn_counter.wrapping_add(1);
        let jitter_x = ((n.wrapping_mul(2_654_435_761) >> 24) as f32 / 255.0 - 0.5) * 1.4;
        let jitter_z = ((n.wrapping_mul(1_013_904_223) >> 24) as f32 / 255.0 - 0.5) * 1.4;
        let spawn_pos = Vec3::new(jitter_x, 5.8, jitter_z);
        let mat = phys.dynamic_materials[(n as usize) % phys.dynamic_materials.len()];
        let (mut body, mesh, name) = match kind {
            0 => (
                RigidBody::dynamic_sphere(spawn_pos, 0.45, 2.2),
                phys.sphere_mesh,
                format!("Dropped Sphere {}", n + 1),
            ),
            2 => (
                RigidBody::dynamic_capsule(spawn_pos, 0.32, 0.38, 1.8),
                phys.capsule_mesh,
                format!("Dropped Capsule {}", n + 1),
            ),
            _ => (
                RigidBody::dynamic_box(spawn_pos, Vec3::new(0.5, 0.5, 0.5), 1.9),
                phys.box_mesh,
                format!("Dropped Box {}", n + 1),
            ),
        };
        body.rotation = Quat::from_axis_angle(
            Vec3::new(0.4, 0.8, 0.3).try_normalize().unwrap(),
            (n as f32) * 0.7,
        )
        .unwrap_or(Quat::IDENTITY);
        body.angular_velocity = Vec3::new(1.1, -0.7, 0.9);
        body.material = PhysicsMaterial {
            restitution: if kind == 0 { 0.55 } else { 0.25 },
            friction: 0.55,
        };
        let bid = phys.world.add_body(body);
        let mut node = Node::new(name);
        *node.transform_mut() = Transform::new(spawn_pos, body.rotation, Vec3::ONE);
        let nid = self.stage.scene.add_child(phys.root, node)?;
        self.stage.attach(nid, mesh, mat)?;
        phys.bridge.bind(bid, nid);
        Ok(phys.world.bodies().len())
    }

    /// Switch the active `tria-shader` preset (`0..7`) in Scene 7 and recompile WGSL live.
    pub fn set_shader_preset(&mut self, preset_index: u32, param0: f32) -> Result<()> {
        let Some(sg) = &mut self.shader_graph else {
            return Ok(());
        };
        let clamped_idx = preset_index.min((SHADER_PRESET_NAMES.len() - 1) as u32);
        let (compiled, source, mut custom_mat, graph_json) =
            scenes::compile_shader_preset(clamped_idx, param0)?;
        let hash = source.hash;
        let shader_handle = self.stage.register_shader(source);
        custom_mat.shading_model = ShadingModel::CustomShader(shader_handle);
        let mat_handle = self.stage.materials.insert(custom_mat);
        for (&node_id, &mesh_handle) in sg.target_nodes.iter().zip(sg.target_meshes.iter()) {
            self.stage.detach(node_id);
            self.stage.attach(node_id, mesh_handle, mat_handle)?;
        }
        sg.preset_index = clamped_idx;
        sg.param0 = param0;
        sg.compiled_wgsl = compiled.wgsl;
        sg.graph_json = graph_json;
        sg.live_nodes = compiled.live_node_count;
        sg.eliminated_nodes = compiled.eliminated_node_count;
        sg.has_vertex_stage = compiled.has_vertex_stage;
        sg.hash = hash;
        Ok(())
    }

    /// Return the canonical deterministic JSON serialization of the active `tria-shader` graph.
    #[must_use]
    pub fn shader_graph_json(&self) -> &str {
        self.shader_graph
            .as_ref()
            .map_or("", |sg| sg.graph_json.as_str())
    }

    /// Transactional live reload of a JSON `tria-shader` graph in Scene 7 (preserves the
    /// previous valid shader on parse, schema, cycle, or port-type validation failure).
    pub fn load_shader_graph_json(&mut self, json: &str, param0: f32) -> Result<()> {
        let Some(sg) = &mut self.shader_graph else {
            return Err("Current scene does not have an active shader graph".into());
        };
        let (compiled, source, mut custom_mat, canonical_json) =
            scenes::compile_shader_graph_json(json, param0)?;
        let hash = source.hash;
        let shader_handle = self.stage.register_shader(source);
        custom_mat.shading_model = ShadingModel::CustomShader(shader_handle);
        let mat_handle = self.stage.materials.insert(custom_mat);
        for (&node_id, &mesh_handle) in sg.target_nodes.iter().zip(sg.target_meshes.iter()) {
            self.stage.detach(node_id);
            self.stage.attach(node_id, mesh_handle, mat_handle)?;
        }
        sg.param0 = param0;
        sg.compiled_wgsl = compiled.wgsl;
        sg.graph_json = canonical_json;
        sg.live_nodes = compiled.live_node_count;
        sg.eliminated_nodes = compiled.eliminated_node_count;
        sg.has_vertex_stage = compiled.has_vertex_stage;
        sg.hash = hash;
        Ok(())
    }

    /// Return the real generated WGSL source text when in Scene 7 (empty otherwise).
    #[must_use]
    pub fn shader_wgsl(&self) -> &str {
        self.shader_graph
            .as_ref()
            .map_or("", |sg| sg.compiled_wgsl.as_str())
    }

    /// Return structured JSON metadata for the active shader preset.
    #[must_use]
    pub fn shader_info_json(&self) -> String {
        let Some(sg) = &self.shader_graph else {
            return "null".to_string();
        };
        let name = SHADER_PRESET_NAMES[sg.preset_index as usize];
        format!(
            r#"{{"preset":{},"name":"{}","liveNodes":{},"eliminatedNodes":{},"hasVertexStage":{},"hash":"{:016x}","param0":{:.3}}}"#,
            sg.preset_index,
            name,
            sg.live_nodes,
            sg.eliminated_nodes,
            sg.has_vertex_stage,
            sg.hash,
            sg.param0
        )
    }

    /// Switch particle preset (`0..6`) or reset deterministic seed in Scene 8.
    pub fn set_particle_preset(&mut self, preset_index: u32, seed: u64) {
        let Some(ps) = &mut self.particles else {
            return;
        };
        let idx = preset_index.min((PARTICLE_PRESET_NAMES.len() - 1) as u32);
        let (system, additive) = scenes::create_particle_preset(idx, seed);
        if let Some(slot) = self.stage.particle_batches.get_mut(ps.batch_index) {
            slot.additive = additive;
        }
        sync_particle_system(&mut self.stage, ps.batch_index, &system);
        ps.preset_index = idx;
        ps.seed = seed;
        ps.system = system;
    }

    /// Set QEM LOD override mode (`0=Auto Octree+QEM`, `1=LOD0`, `2=LOD1`, `3=LOD2`) in Scene 9.
    pub fn set_lod_mode(&mut self, lod_mode: u32) {
        if let Some(tl) = &mut self.terrain_lod {
            tl.lod_mode = lod_mode.min(3);
        }
    }

    /// Toggle `tria-extras` `LineList` debug helpers in Scene 9.
    pub fn set_debug_helpers(&mut self, visible: bool) {
        if let Some(tl) = &mut self.terrain_lod {
            tl.show_helpers = visible;
            for &hid in &tl.helper_nodes {
                if let Some(mut node) = self.stage.scene.node_mut(hid) {
                    node.set_visible(visible);
                }
            }
            if !visible {
                self.stage.debug_lines.clear();
            }
        }
    }

    /// Update inspector material overrides (live PBR controls).
    pub fn set_material_override(&mut self, ov: MaterialOverride) {
        self.settings.material = ov;
    }

    /// Update post-processing parameters (applied live to BOTH WebGPU and CPU).
    pub fn set_post_process(&mut self, post: PostProcessConfig) -> Result<()> {
        post.validate()?;
        self.settings.post = post;
        self.stage.post_process = post;
        Ok(())
    }

    /// Update IBL intensity multiplier (`0.0..=4.0`).
    pub fn set_ibl_intensity(&mut self, intensity: f32) {
        let clamped = intensity.clamp(0.0, 4.0);
        self.settings.ibl_intensity = clamped;
        if let Some(env) = &mut self.stage.environment {
            env.intensity = clamped;
            env.sh9.intensity = clamped;
        }
        if let Some(env) = &mut self.stage.lights.environment {
            env.intensity = clamped;
        }
    }

    /// Generate the camera and validated [`Frame`] for a viewport size and pose.
    #[allow(clippy::too_many_arguments)]
    pub fn frame_sized(
        &mut self,
        width: u32,
        height: u32,
        time: f32,
        yaw: f32,
        pitch: f32,
        zoom: f32,
        light: f32,
    ) -> Result<(Frame, PerspectiveCamera)> {
        let w = width.max(1);
        let h = height.max(1);
        let aspect = w as f32 / h as f32;
        let dt = match self.last_time {
            Some(prev) if time >= prev => (time - prev).clamp(0.0, 0.05),
            _ => 0.0,
        };
        self.last_time = Some(time);
        self.stage.time = time;
        self.settings.sun_azimuth = light;

        // 1. glTF skeletal skinning + morph target sampling via Motion::sample_gpu
        if self.motion.clips().next().is_some() {
            self.motion.sample_gpu(
                &mut self.stage,
                self.active_clip,
                time,
                self.clip_preview_policy,
            )?;
        }

        // 2. Turntable / kinetic node spins (paused for any node currently locked by TransformGizmo)
        for &(id, axis, bias, speed) in &self.spin {
            if self.gizmo.dragged_node() == Some(id) {
                continue;
            }
            if let Some(mut node) = self.stage.scene.node_mut(id) {
                node.transform_mut().set_rotation(
                    Quat::from_axis_angle(axis, bias + time * speed).ok_or("Invalid time")?,
                );
            }
        }

        // 3. Clustered Forward+ 64 live dynamic lights animation (Scene 3)
        if let Some(cl) = &self.clustered {
            for (i, &(nid, bx, bz, phase, _color)) in cl.point_nodes.iter().enumerate() {
                let orbit = time * 0.9 + phase;
                let pos = Vec3::new(
                    bx + orbit.cos() * 0.65,
                    1.1 + ((time * 1.4 + phase).sin() * 0.5 + 0.5) * 2.3,
                    bz + orbit.sin() * 0.65,
                );
                if let Some(mut node) = self.stage.scene.node_mut(nid) {
                    node.transform_mut().set_translation(pos);
                }
                if let Some(pl) = self.stage.lights.points.get_mut(i) {
                    pl.position = pos;
                }
            }
            for (s, &(nid, base_angle, _color)) in cl.spot_nodes.iter().enumerate() {
                let a = base_angle + time * 0.28;
                let pos = Vec3::new(a.cos() * 7.8, 4.8, a.sin() * 7.8);
                let aim = Vec3::new(
                    (time * 0.8 + s as f32).cos() * 1.8,
                    1.2,
                    (time * 0.8 + s as f32).sin() * 1.8,
                );
                let dir = (aim - pos).try_normalize().unwrap_or(-Vec3::Y);
                if let Some(mut node) = self.stage.scene.node_mut(nid) {
                    node.transform_mut().set_translation(pos);
                }
                if let Some(sp) = self.stage.lights.spots.get_mut(s) {
                    sp.position = pos;
                    sp.direction = dir;
                }
            }
        }

        // 4. Analytical Two-Bone IK + 5-joint FABRIK + Spatial Audio (Scene 4)
        if let Some(ik) = &mut self.ik_rig {
            let target_pos = Vec3::new(
                (time * 1.25).sin() * 1.55,
                0.75 + (time * 2.1).cos() * 0.65,
                0.85 + (time * 0.9).sin() * 0.45,
            );
            if let Some(mut node) = self.stage.scene.node_mut(ik.target_node) {
                node.transform_mut().set_translation(target_pos);
            }
            let two_target = Vec3::new(
                (-1.2 + (time * 1.3).cos() * 0.7).clamp(-2.9, -0.6),
                0.65 + (time * 1.7).sin() * 0.55,
                0.65 + (time * 1.1).cos() * 0.4,
            );
            let pole = Vec3::new(-2.1, 0.8, 2.2);
            let _ = apply_two_bone_ik_to_scene(
                &mut self.stage.scene,
                ik.two_bone_nodes[0],
                ik.two_bone_nodes[1],
                ik.two_bone_nodes[2],
                two_target,
                pole,
            );
            let fab_target = Vec3::new(
                (1.1 + (time * 1.2).sin() * 0.85).clamp(0.4, 3.0),
                0.75 + (time * 1.5).cos() * 0.65,
                0.75 + (time * 1.0).sin() * 0.45,
            );
            let _ = apply_fabrik_to_scene(
                &mut self.stage.scene,
                &ik.fabrik_nodes,
                fab_target,
                10,
                1e-3,
            );

            // Draw live skeleton lines over both IK rigs
            let world = self.stage.scene.world_nodes()?;
            let pos_of = |id: NodeId| -> Vec3 {
                world
                    .iter()
                    .find(|n| n.id == id)
                    .and_then(|n| n.world.transform_point(Vec3::ZERO))
                    .unwrap_or(Vec3::ZERO)
            };
            let mut joints = vec![
                pos_of(ik.two_bone_nodes[0]),
                pos_of(ik.two_bone_nodes[1]),
                pos_of(ik.two_bone_nodes[2]),
            ];
            let mut parents = vec![None, Some(0), Some(1)];
            let base_idx = joints.len();
            for (k, &fid) in ik.fabrik_nodes.iter().enumerate() {
                joints.push(pos_of(fid));
                parents.push(if k == 0 { None } else { Some(base_idx + k - 1) });
            }
            self.stage.debug_lines.clear();
            self.stage
                .debug_lines
                .push(skeleton_batch(&joints, &parents, [0.95, 0.68, 0.18, 1.0]));

            if dt > 0.0 {
                sync_audio_to_stage(&mut ik.audio, &self.stage, None, dt);
            }
        }

        // 5. 6-DOF Deterministic Rigid-Body Physics (Scene 5)
        if let Some(phys) = &mut self.physics {
            if self.gizmo.is_dragging() {
                sync_gizmo_to_physics(&self.gizmo, &self.stage, &phys.bridge, &mut phys.world);
            }
            if dt > 0.0 {
                phys.world.step_fixed(dt, 1.0 / 120.0, 4);
            }
            if self.gizmo.is_dragging() {
                sync_gizmo_to_physics(&self.gizmo, &self.stage, &phys.bridge, &mut phys.world);
            }
            sync_physics_to_stage(&phys.bridge, &phys.world, &mut self.stage);
        }

        // 6. Deterministic Particle Systems (Scene 8)
        if let Some(ps) = &mut self.particles
            && dt > 0.0
        {
            ps.system.step(dt);
            sync_particle_system(&mut self.stage, ps.batch_index, &ps.system);
        }

        // Build perspective camera
        let r = self.distance * zoom.clamp(0.22, 3.6) * (1.0 / aspect).max(1.0);
        let eye = self.focus
            + Vec3::new(
                yaw.sin() * pitch.cos(),
                pitch.sin(),
                yaw.cos() * pitch.cos(),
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
        self.last_camera = Some(cam);

        // 7. True Anisotropic EWA 3D Gaussian Splat projection & sorting (Scene 6 / .ply)
        if let Some(sp) = &self.splats {
            sync_projected_splats(
                &mut self.stage,
                sp.batch_index,
                &sp.cloud,
                view,
                proj,
                w,
                h,
                0.02,
            );
        }

        // 8. QEM LOD + Octree culling + Debug Frustum/AABB batches (Scene 9)
        if let Some(tl) = &mut self.terrain_lod {
            if tl.lod_mode == 0 {
                if let Some(frustum) = Frustum::from_view_projection(proj.mul_mat4(view)) {
                    let (vis, swaps) = tl.manager.update(&mut self.stage, eye, &frustum);
                    tl.last_visible = vis;
                    tl.last_swaps = swaps;
                }
            } else {
                let forced = (tl.lod_mode - 1).min(2) as usize;
                let mut vis = 0usize;
                for &(nid, handles, mat, _) in &tl.bindings_meta {
                    if let Some(mut node) = self.stage.scene.node_mut(nid) {
                        node.set_visible(true);
                    }
                    self.stage.detach(nid);
                    let _ = self.stage.attach(nid, handles[forced], mat);
                    vis += 1;
                }
                tl.last_visible = vis;
                tl.last_swaps = 0;
            }

            self.stage.debug_lines.clear();
            if tl.show_helpers {
                // Auxiliary observer camera frustum wireframe illustrating frustum culling volume
                let aux_view =
                    Mat4::look_at_rh(Vec3::new(8.5, 5.2, 10.5), Vec3::new(0.0, 1.5, 0.0), Vec3::Y)
                        .unwrap_or(Mat4::IDENTITY);
                let aux_proj =
                    Mat4::perspective_rh_zo(0.65, 1.5, 1.2, 18.0).unwrap_or(Mat4::IDENTITY);
                self.stage.debug_lines.push(camera_frustum_batch(
                    aux_proj.mul_mat4(aux_view),
                    [0.24, 0.80, 0.90, 0.85],
                ));
                // Active LOD world AABB overlays
                let mut aabb_batch = DebugLineBatch {
                    vertices: Vec::new(),
                    depth_test: true,
                };
                for &(nid, _, _, local_b) in &tl.bindings_meta {
                    if let Ok(wm) = self.stage.scene.world_matrix(nid)
                        && let Some(wb) = local_b.transformed(wm)
                    {
                        let tmp = aabb_helper(wb, [0.91, 0.61, 0.17, 0.7]);
                        aabb_batch.vertices.extend(tmp.vertices);
                    }
                }
                self.stage.debug_lines.push(aabb_batch);
            }
        }

        // Apply sun direction & post-process onto Stage before extracting
        let elev = self.settings.sun_elevation.clamp(0.15, 1.48);
        let sun_dir = Vec3::new(
            light.sin() * elev.cos(),
            elev.sin(),
            light.cos() * elev.cos(),
        )
        .try_normalize()
        .ok_or("Invalid light direction")?;
        let sun_color = if self.mode == 3 {
            [0.35, 0.38, 0.46]
        } else {
            [5.8, 5.55, 5.25]
        };
        self.stage.lights.sun = Some(Sun {
            direction: sun_dir,
            color: sun_color,
        });
        self.stage.post_process = self.settings.post;

        let mut f = self.stage.extract_with_camera(view, proj, eye, false)?;
        let _ = self.stage.record_temporal_history(proj.mul_mat4(view));
        if self.gizmo_visible
            && self.gizmo_target_available()
            && let Some(batch) = self.gizmo.debug_batch(&self.stage, eye)
        {
            f.debug_lines.push(batch);
        }
        f.sun.direction = sun_dir;
        f.sun.color = sun_color;
        f.ambient = if self.mode == 3 {
            [0.05, 0.06, 0.09]
        } else {
            [0.26, 0.30, 0.38]
        };
        f.clear = self.clear;

        // Live inspector material overrides (applies to selected node if any, else scene materials)
        let ov = self.settings.material;
        if ov.active {
            let filter_node = self.chosen;
            for d in &mut f.draws {
                if let Some(sel) = filter_node
                    && d.node != sel
                {
                    continue;
                }
                if matches!(
                    d.material.effective_shading_model(),
                    ShadingModel::CustomShader(_)
                ) || d.material.unlit
                {
                    continue;
                }
                let m = Arc::make_mut(&mut d.material);
                m.roughness = ov.roughness.clamp(0.04, 1.0);
                m.metallic = ov.metallic.clamp(0.0, 1.0);
                m.clearcoat = ov.clearcoat.clamp(0.0, 1.0);
                m.clearcoat_roughness = 0.08;
                m.sheen_color = [ov.sheen * 0.95, ov.sheen * 0.65, ov.sheen * 0.35];
                m.sheen_roughness = 0.45;
                m.iridescence = ov.iridescence.clamp(0.0, 1.0);
                if m.clearcoat > 0.0 || ov.sheen > 0.0 || m.iridescence > 0.0 {
                    m.shading_model = ShadingModel::Physical;
                }
            }
        }

        // Highlight selected node
        if let Some(id) = self.chosen {
            for d in f.draws.iter_mut().filter(|d| d.node == id) {
                if !matches!(
                    d.material.effective_shading_model(),
                    ShadingModel::CustomShader(_)
                ) {
                    let m = Arc::make_mut(&mut d.material);
                    m.emissive = [
                        (m.emissive[0] + 0.38).min(4.0),
                        (m.emissive[1] + 0.22).min(4.0),
                        (m.emissive[2] + 0.04).min(4.0),
                    ];
                }
            }
        }
        Ok((f, cam))
    }

    /// Backwards-compatible camera/frame helper taking aspect ratio.
    pub fn frame(
        &mut self,
        aspect: f32,
        time: f32,
        yaw: f32,
        pitch: f32,
        zoom: f32,
        light: f32,
    ) -> Result<(Frame, PerspectiveCamera)> {
        let h = 600_u32;
        let w = ((aspect.clamp(0.2, 5.0) * h as f32).round() as u32).max(1);
        self.frame_sized(w, h, time, yaw, pitch, zoom, light)
    }

    /// Pick a node using normalized device coordinates `[-1, 1]`.
    pub fn select(&mut self, f: &Frame, cam: PerspectiveCamera, x: f32, y: f32) -> Result<String> {
        let ray = cam.ray_from_ndc(x, y)?;
        self.gizmo.cancel_drag(&mut self.stage);
        self.chosen = f.pick(ray).map(|h| h.node);
        self.gizmo.target = self.chosen;
        Ok(self.selected_name())
    }

    /// Legacy selection entry point: a raw `NodeId::get()` of zero clears selection.
    pub fn select_node_raw(&mut self, raw_id: u64) -> String {
        if raw_id == 0 {
            self.clear_hierarchy_selection();
            return String::new();
        }
        self.select_hierarchy_node_raw(raw_id)
    }

    /// Select an exact hierarchy node, including the valid raw ID zero.
    /// Unknown or tombstoned nodes retain the legacy nonzero miss behavior.
    pub(crate) fn select_hierarchy_node_raw(&mut self, raw_id: u64) -> String {
        self.gizmo.cancel_drag(&mut self.stage);
        let found = self.stage.scene.world_nodes().ok().and_then(|nodes| {
            nodes
                .into_iter()
                .find(|n| n.id.get() == raw_id && !self.history.is_tombstoned(n.id))
                .map(|n| n.id)
        });
        self.chosen = found;
        self.gizmo.target = found;
        self.discard_hidden_gizmo_hover();
        self.selected_name()
    }

    /// Clear selection and the gizmo target without reserving any raw node ID.
    pub(crate) fn clear_hierarchy_selection(&mut self) {
        self.gizmo.cancel_drag(&mut self.stage);
        self.chosen = None;
        self.gizmo.target = None;
    }

    /// Resolve the selected node's visible direct static mesh attachments only.
    /// Descendants, culled layers, tombstones and non-renderable transforms
    /// must never contribute to the camera fit.
    fn selected_frame_view(&self) -> Option<(NodeId, Vec3, f32)> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || self.history.is_tombstoned(id)
            || !self.can_export_static_glb()
        {
            return None;
        }
        let node = self
            .stage
            .scene
            .world_nodes()
            .ok()?
            .into_iter()
            .find(|node| node.id == id && node.visible)?;
        // Frame extraction omits singular normal matrices.
        node.world.inverse_transpose_affine()?;
        let mut bounds: Option<Aabb> = None;
        for binding in self.stage.node_bindings(id) {
            if binding.layer_mask & self.stage.layer_mask == 0 {
                continue;
            }
            let mesh = self.stage.meshes.get(binding.mesh)?;
            if mesh.indices().is_empty() {
                continue;
            }
            let extent = mesh.bounds()?.transformed(node.world)?;
            bounds = Some(bounds.map_or(extent, |prior| prior.union(extent)));
        }
        self.frame_bounds_view(id, bounds?)
    }

    /// Resolve the camera fit of a selected meshless, visible static local
    /// group, following the authoritative parent links rather than the UI's
    /// disclosure or indentation. Only contributing descendant draws count.
    fn selected_group_frame_view(&self) -> Option<(NodeId, Vec3, f32)> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || self.history.is_tombstoned(id)
            || !self.stage.node_bindings(id).is_empty()
            || !self.can_export_static_glb()
        {
            return None;
        }
        // World nodes are in parent-before-child order and include inherited
        // visibility. Membership is only used for ancestry, never iteration
        // order; a hidden or tombstoned parent excludes its whole branch.
        let mut members = std::collections::HashSet::new();
        let mut bounds: Option<Aabb> = None;
        for node in self.stage.scene.world_nodes().ok()? {
            if node.id == id {
                if !node.visible {
                    return None;
                }
                members.insert(id);
                continue;
            }
            if !node.parent.is_some_and(|parent| members.contains(&parent))
                || !node.visible
                || self.history.is_tombstoned(node.id)
            {
                continue;
            }
            members.insert(node.id);
            // Match frame extraction: a singular draw contributes no geometry.
            if node.world.inverse_transpose_affine().is_none() {
                continue;
            }
            for binding in self.stage.node_bindings(node.id) {
                if binding.layer_mask & self.stage.layer_mask == 0 {
                    continue;
                }
                let mesh = self.stage.meshes.get(binding.mesh)?;
                if mesh.indices().is_empty() {
                    continue;
                }
                // An unrepresentable contribution must not silently yield a
                // smaller fit. Reject the complete camera action atomically.
                let extent = mesh.bounds()?.transformed(node.world)?;
                bounds = Some(bounds.map_or(extent, |prior| prior.union(extent)));
            }
        }
        self.frame_bounds_view(id, bounds?)
    }

    // Shared sphere fit for the existing direct mesh and meshless group
    // actions. This does not alter the current camera or saved previous view.
    fn frame_bounds_view(&self, id: NodeId, bounds: Aabb) -> Option<(NodeId, Vec3, f32)> {
        let focus = bounds.center();
        let radius = bounds.half_extents().length();
        // Use the same sphere fit as local asset import, with zoom reset to
        // one. Reject unrepresentable or near-clipped fits atomically.
        let distance = radius * 3.8;
        if !focus.is_finite() || !distance.is_finite() || distance < 1e-8 {
            return None;
        }
        let prior = self.last_camera?;
        let r = distance * (1.0 / prior.aspect()).max(1.0);
        let near = (r * 0.004).max(0.05);
        let far = (r * 24.0).max(80.0);
        if !r.is_finite() || !far.is_finite() || r - radius <= near || r + radius >= far {
            return None;
        }
        let direction = (prior.eye() - prior.target()).try_normalize()?;
        let camera = PerspectiveCamera::new(
            focus + direction * r,
            focus,
            Vec3::Y,
            34f32.to_radians(),
            prior.aspect(),
            near,
            far,
        )
        .ok()?;
        camera.view_projection_matrix().ok()?.inverse()?;
        Some((id, focus, distance))
    }

    /// Studio browser readback uses the exact selected process-local ID.
    #[cfg(target_arch = "wasm32")]
    fn frame_selection_state_json(&self) -> String {
        let node = self.selected_frame_view().map_or_else(
            || "null".to_string(),
            |(id, _, _)| format!(r#""{}""#, id.get()),
        );
        format!(
            r#"{{"nodeId":{node},"active":{}}}"#,
            self.previous_frame_view.is_some()
        )
    }

    /// Studio browser readback of a supported selected meshless group and
    /// the same single camera-frame slot used by direct mesh framing.
    #[cfg(target_arch = "wasm32")]
    fn frame_group_selection_state_json(&self) -> String {
        let node = self.selected_group_frame_view().map_or_else(
            || "null".to_string(),
            |(id, _, _)| format!(r#""{}""#, id.get()),
        );
        format!(
            r#"{{"nodeId":{node},"active":{}}}"#,
            self.previous_frame_view.is_some()
        )
    }

    /// Frame a visible selected direct static local mesh without editing the
    /// scene or touching selection/history. The caller supplies orbit/zoom.
    pub fn frame_selected_local_mesh(&mut self, raw_id: u64) -> bool {
        if self.previous_frame_view.is_some() || self.gizmo.is_dragging() {
            return false;
        }
        let Some((id, focus, distance)) = self.selected_frame_view() else {
            return false;
        };
        if id.get() != raw_id {
            return false;
        }
        self.previous_frame_view = Some((self.focus, self.distance));
        self.focus = focus;
        self.distance = distance;
        true
    }

    /// Frame the visible contributing mesh descendants of the exact selected
    /// meshless static local group, without editing scene, selection or history.
    /// Shares the one previous-view slot with direct mesh framing.
    pub fn frame_selected_local_group(&mut self, raw_id: u64) -> bool {
        if self.previous_frame_view.is_some() || self.gizmo.is_dragging() {
            return false;
        }
        let Some((id, focus, distance)) = self.selected_group_frame_view() else {
            return false;
        };
        if id.get() != raw_id {
            return false;
        }
        self.previous_frame_view = Some((self.focus, self.distance));
        self.focus = focus;
        self.distance = distance;
        true
    }

    /// Restore the one saved camera focus/distance. The browser restores its
    /// saved orbit and zoom; Reset also consumes this camera-only snapshot.
    pub fn restore_previous_view(&mut self) -> bool {
        let Some((focus, distance)) = self.previous_frame_view.take() else {
            return false;
        };
        self.focus = focus;
        self.distance = distance;
        true
    }

    /// Studio-only numeric editing is scoped to a visible selected node of an
    /// admitted static local GLB; the native scene owns the authoritative TRS.
    #[cfg(target_arch = "wasm32")]
    fn selected_static_local_transform(&self) -> Option<(NodeId, Transform)> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || self.history.is_tombstoned(id)
            || !self.can_export_static_glb()
            || !self
                .stage
                .scene
                .world_nodes()
                .ok()?
                .iter()
                .any(|n| n.id == id && n.visible)
        {
            return None;
        }
        let transform = *self.stage.scene.node(id)?.transform();
        transform
            .translation()
            .is_finite()
            .then_some((id, transform))
    }

    /// Browser readback of the exact process-local target and its authored local
    /// translation. An absent or unsupported target uses null, never ID zero.
    #[cfg(target_arch = "wasm32")]
    fn selected_local_translation_json(&self) -> String {
        let Some((id, transform)) = self.selected_static_local_transform() else {
            return "null".to_string();
        };
        // Match the canonical SceneDocument's representation of either signed zero.
        let [x, y, z] = transform
            .translation()
            .to_array()
            .map(|v| if v == 0.0 { 0.0 } else { v });
        format!(r#"{{"nodeId":"{}","translation":[{x},{y},{z}]}}"#, id.get())
    }

    /// Commit one explicit local translation edit. Validate the complete
    /// affected subtree before touching the scene or its undo/redo stacks.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_local_translation(&mut self, raw_id: u64, translation: Vec3) -> Result<bool> {
        if !translation.is_finite() || self.gizmo.is_dragging() {
            return Ok(false);
        }
        let Some((id, before)) = self.selected_static_local_transform() else {
            return Ok(false);
        };
        if id.get() != raw_id || before.translation() == translation {
            return Ok(false);
        }

        let mut after = before;
        after.set_translation(translation);
        let local = after
            .matrix()
            .ok_or("Invalid local translation transform")?;
        let scene = &self.stage.scene;
        let node = scene
            .node(id)
            .ok_or("Selected local node no longer exists")?;
        let world = match node.parent() {
            Some(parent) => scene.world_matrix(parent)?.mul_mat4(local),
            None => local,
        };
        // Match Scene's parent-to-child matrix composition, without staging a
        // mutation or advancing its revision on an unrepresentable descendant.
        let mut pending = vec![(id, world)];
        while let Some((node_id, world)) = pending.pop() {
            if !world.is_finite() {
                return Err("Local translation would produce a non-finite world transform".into());
            }
            let node = scene.node(node_id).ok_or("Local node no longer exists")?;
            for &child in node.children() {
                let child_local = scene
                    .node(child)
                    .ok_or("Local child no longer exists")?
                    .transform()
                    .matrix()
                    .ok_or("Invalid local child transform")?;
                pending.push((child, world.mul_mat4(child_local)));
            }
        }
        self.history.execute(
            &mut self.stage,
            EditCommand::SetTransform {
                node: id,
                before,
                after,
                transaction_id: None,
            },
        )?;
        Ok(true)
    }

    /// Positive finite authored scale on the exact visible static local target.
    /// Reflections and singular source scales remain outside this editor.
    #[cfg(target_arch = "wasm32")]
    fn selected_static_local_scale(&self) -> Option<(NodeId, Transform)> {
        if self.physics.is_some() {
            return None;
        }
        let (id, transform) = self.selected_static_local_transform()?;
        transform
            .scale()
            .to_array()
            .into_iter()
            .all(|value| value.is_finite() && value > 0.0)
            .then_some((id, transform))
    }

    /// Browser readback of the exact selected native ID and authored local scale.
    #[cfg(target_arch = "wasm32")]
    fn selected_local_scale_json(&self) -> String {
        let Some((id, transform)) = self.selected_static_local_scale() else {
            return "null".to_string();
        };
        let [x, y, z] = transform.scale().to_array();
        format!(r#"{{"nodeId":"{}","scale":[{x},{y},{z}]}}"#, id.get())
    }

    /// Commit one positive parent-local scale edit without decomposition.
    /// Check the entire affected subtree, including hidden descendants, before
    /// touching any authored transform or existing undo/redo history.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_local_scale(
        &mut self,
        raw_id: u64,
        expected: Vec3,
        scale: Vec3,
    ) -> Result<bool> {
        if self.gizmo.is_dragging()
            || ![expected, scale].into_iter().all(|value| {
                value
                    .to_array()
                    .into_iter()
                    .all(|axis| axis.is_finite() && axis > 0.0)
            })
        {
            return Ok(false);
        }
        let Some((id, before)) = self.selected_static_local_scale() else {
            return Ok(false);
        };
        if id.get() != raw_id || before.scale() != expected || before.scale() == scale {
            return Ok(false);
        }

        let mut after = before;
        after.set_scale(scale);
        let local = after
            .matrix()
            .ok_or("Local scale would produce an invalid world transform")?;
        let scene = &self.stage.scene;
        let node = scene
            .node(id)
            .ok_or("Selected local node no longer exists")?;
        let world = match node.parent() {
            Some(parent) => scene.world_matrix(parent)?.mul_mat4(local),
            None => local,
        };
        let mut pending = vec![(id, world)];
        while let Some((node_id, world)) = pending.pop() {
            if !world.is_finite() || !world.is_affine() || world.inverse().is_none() {
                return Err(
                    "Local scale would produce a non-finite or non-invertible world subtree".into(),
                );
            }
            let node = scene
                .node(node_id)
                .ok_or("Local subtree node no longer exists")?;
            for &child in node.children() {
                let child_local = scene
                    .node(child)
                    .ok_or("Local subtree child no longer exists")?
                    .transform()
                    .matrix()
                    .ok_or("Invalid local subtree child transform")?;
                pending.push((child, world.mul_mat4(child_local)));
            }
        }
        self.history.execute(
            &mut self.stage,
            EditCommand::SetTransform {
                node: id,
                before,
                after,
                transaction_id: None,
            },
        )?;
        Ok(true)
    }

    /// Accept a unit quaternion with a small squared-norm rounding allowance.
    /// Check every original component before narrowing it to the stored f32.
    #[cfg(target_arch = "wasm32")]
    fn local_rotation_values_are_unit(values: [f64; 4]) -> bool {
        values
            .into_iter()
            .all(|value| (-1.0..=1.0).contains(&value))
            && (values.into_iter().map(|value| value * value).sum::<f64>() - 1.0).abs() <= 1.0e-5
    }

    #[cfg(target_arch = "wasm32")]
    fn local_rotation_is_unit(rotation: Quat) -> bool {
        Self::local_rotation_values_are_unit(
            [rotation.x, rotation.y, rotation.z, rotation.w].map(f64::from),
        )
    }

    /// A visible static local target with positive authored scale and a
    /// finite unit local rotation. Do not decompose its world transform.
    #[cfg(target_arch = "wasm32")]
    fn selected_static_local_rotation(&self) -> Option<(NodeId, Transform)> {
        let (id, transform) = self.selected_static_local_scale()?;
        Self::local_rotation_is_unit(transform.rotation()).then_some((id, transform))
    }

    /// Browser readback of the exact selected ID and authored local
    /// quaternion in glTF XYZW order, rather than world Euler angles.
    #[cfg(target_arch = "wasm32")]
    fn selected_local_rotation_json(&self) -> String {
        let Some((id, transform)) = self.selected_static_local_rotation() else {
            return "null".to_string();
        };
        let rotation = transform.rotation();
        // Return exact represented f32 values without changing quaternion sign.
        // Canonicalize signed zero as in the other local numeric readbacks.
        let [x, y, z, w] = [rotation.x, rotation.y, rotation.z, rotation.w]
            .map(|value| if value == 0.0 { 0.0 } else { f64::from(value) });
        format!(
            r#"{{"nodeId":"{}","rotation":[{x},{y},{z},{w}]}}"#,
            id.get()
        )
    }

    /// Commit one explicit authored parent-local orientation edit. Preserve
    /// the raw prior quaternion, local translation/scale, and existing history
    /// on every denial, including equal or antipodal orientations.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_local_rotation(
        &mut self,
        raw_id: u64,
        expected: Quat,
        rotation: Quat,
    ) -> Result<bool> {
        if self.gizmo.is_dragging()
            || !Self::local_rotation_is_unit(expected)
            || !Self::local_rotation_is_unit(rotation)
        {
            return Ok(false);
        }
        let Some((id, before)) = self.selected_static_local_rotation() else {
            return Ok(false);
        };
        let prior = before.rotation();
        let antipode = |q: Quat| Quat::new(-q.w, -q.x, -q.y, -q.z);
        if id.get() != raw_id
            || prior != expected
            || rotation == prior
            || rotation == antipode(prior)
        {
            return Ok(false);
        }
        let rotation = rotation
            .try_normalize()
            .filter(|&q| Self::local_rotation_is_unit(q))
            .ok_or("Local rotation requires a representable unit quaternion")?;
        let prior_unit = prior
            .try_normalize()
            .ok_or("Invalid prior local rotation quaternion")?;
        if rotation == prior
            || rotation == antipode(prior)
            || rotation == prior_unit
            || rotation == antipode(prior_unit)
        {
            return Ok(false);
        }

        let mut after = before;
        after.set_rotation(rotation);
        let local = after
            .matrix()
            .ok_or("Local rotation would produce an invalid world transform")?;
        let scene = &self.stage.scene;
        let node = scene
            .node(id)
            .ok_or("Selected local node no longer exists")?;
        let world = match node.parent() {
            Some(parent) => scene.world_matrix(parent)?.mul_mat4(local),
            None => local,
        };
        // Test the complete affected subtree, even hidden descendants, before
        // recording the single existing transform command.
        let mut pending = vec![(id, world)];
        while let Some((node_id, world)) = pending.pop() {
            if !world.is_finite() || !world.is_affine() || world.inverse().is_none() {
                return Err(
                    "Local rotation would produce a non-finite or non-invertible world subtree"
                        .into(),
                );
            }
            let node = scene
                .node(node_id)
                .ok_or("Local subtree node no longer exists")?;
            for &child in node.children() {
                let child_local = scene
                    .node(child)
                    .ok_or("Local subtree child no longer exists")?
                    .transform()
                    .matrix()
                    .ok_or("Invalid local subtree child transform")?;
                pending.push((child, world.mul_mat4(child_local)));
            }
        }
        self.history.execute(
            &mut self.stage,
            EditCommand::SetTransform {
                node: id,
                before,
                after,
                transaction_id: None,
            },
        )?;
        Ok(true)
    }

    // Read the actual represented TRS without decomposing or normalizing it.
    // Promote every f32 component to f64 before JSON formatting, canonicalizing
    // signed zero only for this numerical compare-and-apply token.
    #[cfg(target_arch = "wasm32")]
    fn imported_transform_components(transform: Transform) -> [f64; 10] {
        let [tx, ty, tz] = transform.translation().to_array();
        let q = transform.rotation();
        let [sx, sy, sz] = transform.scale().to_array();
        [tx, ty, tz, q.x, q.y, q.z, q.w, sx, sy, sz]
            .map(|value| if value == 0.0 { 0.0 } else { f64::from(value) })
    }

    #[cfg(target_arch = "wasm32")]
    fn imported_transform_changed(original: Transform, current: Transform) -> bool {
        let q = original.rotation();
        original.translation() != current.translation()
            || original.scale() != current.scale()
            || (current.rotation() != q && current.rotation() != Quat::new(-q.w, -q.x, -q.y, -q.z))
    }

    /// A visible selected static local node with both eligible represented TRS
    /// values and an original snapshot from this exact imported scene.
    #[cfg(target_arch = "wasm32")]
    fn selected_imported_transform(&self) -> Option<(NodeId, Transform, Transform)> {
        let (id, current) = self.selected_static_local_rotation()?;
        let original = *self.original_imported_transforms.get(&id)?;
        (original.translation().is_finite()
            && original
                .scale()
                .to_array()
                .into_iter()
                .all(|v| v.is_finite() && v > 0.0)
            && Self::local_rotation_is_unit(original.rotation()))
        .then_some((id, original, current))
    }

    /// Original imported and current local TRS (glTF XYZW), not world values.
    #[cfg(target_arch = "wasm32")]
    fn selected_imported_transform_json(&self) -> String {
        let Some((id, original, current)) = self.selected_imported_transform() else {
            return "null".to_string();
        };
        let encode = |transform| {
            let v = Self::imported_transform_components(transform);
            format!(
                r#"{{"translation":{:?},"rotation":{:?},"scale":{:?}}}"#,
                &v[..3],
                &v[3..7],
                &v[7..]
            )
        };
        format!(
            r#"{{"nodeId":"{}","original":{},"current":{},"changed":{}}}"#,
            id.get(),
            encode(original),
            encode(current),
            Self::imported_transform_changed(original, current)
        )
    }

    /// Compare the exact current represented values, then restore the one
    /// original local transform. All descendants (including hidden ones) must
    /// remain representable before recording the existing history command.
    #[cfg(target_arch = "wasm32")]
    fn restore_selected_imported_transform(
        &mut self,
        raw_id: u64,
        expected: [f64; 10],
    ) -> Result<bool> {
        if self.gizmo.is_dragging() {
            return Ok(false);
        }
        let Some((id, after, before)) = self.selected_imported_transform() else {
            return Ok(false);
        };
        if id.get() != raw_id
            || Self::imported_transform_components(before) != expected
            || !Self::imported_transform_changed(after, before)
        {
            return Ok(false);
        }
        let local = after
            .matrix()
            .ok_or("Imported transform would produce an invalid world transform")?;
        let scene = &self.stage.scene;
        let node = scene
            .node(id)
            .ok_or("Selected imported node no longer exists")?;
        let valid_world =
            |world: Mat4| world.is_finite() && world.is_affine() && world.inverse().is_some();
        let world = match node.parent() {
            Some(parent) => {
                let parent_world = scene.world_matrix(parent)?;
                if !valid_world(parent_world) {
                    return Err("Imported transform requires an invertible parent world".into());
                }
                parent_world.mul_mat4(local)
            }
            None => local,
        };
        let mut pending = vec![(id, world)];
        while let Some((node_id, world)) = pending.pop() {
            if !valid_world(world) {
                return Err(
                    "Imported transform would produce a non-finite or non-invertible world subtree"
                        .into(),
                );
            }
            let node = scene
                .node(node_id)
                .ok_or("Imported subtree node no longer exists")?;
            for &child in node.children() {
                let child_local = scene
                    .node(child)
                    .ok_or("Imported subtree child no longer exists")?
                    .transform()
                    .matrix()
                    .ok_or("Imported subtree child has an invalid world transform")?;
                pending.push((child, world.mul_mat4(child_local)));
            }
        }
        self.history.execute(
            &mut self.stage,
            EditCommand::SetTransform {
                node: id,
                before,
                after,
                transaction_id: None,
            },
        )?;
        Ok(true)
    }

    /// Resolve the exact selected visible node of an admitted static local
    /// binary glTF scene. Names are metadata, never selection identifiers.
    #[cfg(target_arch = "wasm32")]
    fn selected_static_local_name(&self) -> Option<(NodeId, &str)> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || self.history.is_tombstoned(id)
            || !self.can_export_static_glb()
            || !self
                .stage
                .scene
                .world_nodes()
                .ok()?
                .iter()
                .any(|n| n.id == id && n.visible)
        {
            return None;
        }
        Some((id, self.stage.scene.node(id)?.name()))
    }

    /// Authoritative process-local ID and display name for the Studio draft.
    #[cfg(target_arch = "wasm32")]
    fn selected_local_name_json(&self) -> String {
        let Some((id, name)) = self.selected_static_local_name() else {
            return "null".to_string();
        };
        format!(
            r#"{{"nodeId":"{}","name":"{}"}}"#,
            id.get(),
            escape_json(name)
        )
    }

    /// Record one native name-only edit, preserving both history branches on
    /// every denial or no-op. Whitespace/Unicode are never silently rewritten.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_local_name(&mut self, raw_id: u64, name: &str) -> Result<bool> {
        if name.len() > 256
            || name.trim().is_empty()
            || name.chars().any(char::is_control)
            || self.gizmo.is_dragging()
        {
            return Ok(false);
        }
        let Some((id, before)) = self.selected_static_local_name() else {
            return Ok(false);
        };
        if id.get() != raw_id || before == name {
            return Ok(false);
        }
        let before = before.to_owned();
        self.history.execute(
            &mut self.stage,
            EditCommand::SetName {
                node: id,
                before,
                after: name.to_owned(),
            },
        )?;
        Ok(true)
    }

    /// The selected static local node, including an effectively hidden one.
    /// Unlike visible-snapshot export, this route must stay available when
    /// the last mesh or its ancestor is hidden. The authored local flag and
    /// the inherited world flag are independent; tombstones are not targets.
    #[cfg(target_arch = "wasm32")]
    fn selected_static_local_visibility(&self) -> Option<(NodeId, bool, bool)> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || !self.static_local_glb
            || self.physics.is_some()
            || self.history.is_tombstoned(id)
        {
            return None;
        }
        let (local, effective) = self.local_visibility_flags(id)?;
        Some((id, local, effective))
    }

    /// Authoritative selected node's authored and inherited visibility.
    #[cfg(target_arch = "wasm32")]
    fn selected_local_visibility_json(&self) -> String {
        let Some((id, local, effective)) = self.selected_static_local_visibility() else {
            return "null".to_string();
        };
        format!(
            r#"{{"nodeId":"{}","localVisible":{local},"effectiveVisible":{effective}}}"#,
            id.get()
        )
    }

    /// Toggle only the selected node's authored local bit with one native
    /// history command. Refuse stale targets, stale input and active drags;
    /// never detach bindings or rewrite descendant visibility flags.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_local_visibility(
        &mut self,
        raw_id: u64,
        expected: bool,
        visible: bool,
    ) -> Result<bool> {
        if self.gizmo.is_dragging() {
            return Ok(false);
        }
        let Some((id, before, _)) = self.selected_static_local_visibility() else {
            return Ok(false);
        };
        if id.get() != raw_id || before != expected || before == visible {
            return Ok(false);
        }
        self.history.execute(
            &mut self.stage,
            EditCommand::SetVisibility {
                node: id,
                before,
                after: visible,
            },
        )?;
        self.discard_hidden_gizmo_hover();
        Ok(true)
    }

    /// A deliberately narrow authored material edit: a visible selected static
    /// local triangle node with one ordinary opaque, untextured Standard
    /// material binding, uniquely owned at import and still unique now.
    #[cfg(target_arch = "wasm32")]
    fn selected_authored_roughness(
        &self,
    ) -> Option<(NodeId, tria::render::Handle<Material>, &Material)> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || self.history.is_tombstoned(id)
            || self.settings.material.active
            || self.gizmo.is_dragging()
            || !self.can_export_static_glb()
        {
            return None;
        }
        let nodes = self.stage.scene.world_nodes().ok()?;
        let node = nodes.iter().find(|node| node.id == id && node.visible)?;
        node.world.inverse_transpose_affine()?;
        let [binding] = self.stage.node_bindings(id) else {
            return None;
        };
        if binding.layer_mask & self.stage.layer_mask == 0
            || binding.skin_index.is_some()
            || self
                .authored_roughness_owners
                .get(&binding.material)
                .copied()
                .flatten()
                != Some(id)
            || nodes.iter().any(|node| {
                node.id != id
                    && self
                        .stage
                        .node_bindings(node.id)
                        .iter()
                        .any(|other| other.material == binding.material)
            })
        {
            return None;
        }
        let mesh = self.stage.meshes.get(binding.mesh)?;
        if mesh.topology() != Topology::TriangleList
            || mesh.indices().is_empty()
            || mesh.joints().is_some()
            || mesh.weights().is_some()
            || !mesh.morph_targets().is_empty()
        {
            return None;
        }
        let material = self.stage.materials.get(binding.material)?;
        if material.effective_shading_model() != ShadingModel::Standard
            || material.base_color[3] != 1.0
            || material.blend
            || material.alpha_cutoff.is_some()
            || material.double_sided
            || material.transmission != 0.0
            || material.line.is_some()
            || material.point.is_some()
            || [
                &material.texture,
                &material.normal_texture,
                &material.metallic_roughness_texture,
                &material.occlusion_texture,
                &material.emissive_texture,
                &material.matcap_texture,
            ]
            .into_iter()
            .any(Option::is_some)
        {
            return None;
        }
        material.validate().ok()?;
        Some((id, binding.material, material.as_ref()))
    }

    /// Exact native draft source; null when the selected material is unavailable.
    #[cfg(target_arch = "wasm32")]
    fn selected_authored_roughness_json(&self) -> String {
        let Some((id, _, material)) = self.selected_authored_roughness() else {
            return "null".to_string();
        };
        let roughness = if material.roughness == 0.0 {
            0.0
        } else {
            material.roughness
        };
        format!(r#"{{"nodeId":"{}","roughness":{roughness}}}"#, id.get())
    }

    /// One existing undoable material command, not an Inspector preview.
    /// Every stale or invalid request leaves the material and both histories intact.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_authored_roughness(
        &mut self,
        raw_id: u64,
        expected: f32,
        roughness: f32,
    ) -> Result<bool> {
        if !(0.0..=1.0).contains(&expected) || !(0.0..=1.0).contains(&roughness) {
            return Ok(false);
        }
        let Some((id, handle, material)) = self.selected_authored_roughness() else {
            return Ok(false);
        };
        if id.get() != raw_id || material.roughness != expected || material.roughness == roughness {
            return Ok(false);
        }
        let before = material.clone();
        let mut after = before.clone();
        after.roughness = if roughness == 0.0 { 0.0 } else { roughness };
        after.validate()?;
        self.history.execute(
            &mut self.stage,
            EditCommand::SetMaterial {
                handle,
                before: Box::new(before),
                after: Box::new(after),
            },
        )?;
        Ok(true)
    }

    /// Exact selected authored linear RGB, using the same static, uniquely
    /// owned and ordinary untextured Standard material admission as roughness.
    #[cfg(target_arch = "wasm32")]
    fn selected_authored_base_color_json(&self) -> String {
        let Some((id, _, material)) = self.selected_authored_roughness() else {
            return "null".to_string();
        };
        let [r, g, b, _] = material.base_color;
        // Promote the represented f32 values exactly, without sRGB conversion.
        let [r, g, b] = [r, g, b].map(|v| if v == 0.0 { 0.0 } else { f64::from(v) });
        format!(r#"{{"nodeId":"{}","rgb":[{r},{g},{b}]}}"#, id.get())
    }

    /// One existing undoable authored material edit. Compare the original
    /// expected f64 values exactly before narrowing the proposed RGB to f32.
    /// Preserve alpha, every other material field, ownership and both histories
    /// on stale, unavailable or representationally unchanged requests.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_authored_base_color(
        &mut self,
        raw_id: u64,
        expected: [f64; 3],
        rgb: [f64; 3],
    ) -> Result<bool> {
        if !expected
            .into_iter()
            .chain(rgb)
            .all(|v| (0.0..=1.0).contains(&v))
        {
            return Ok(false);
        }
        let Some((id, handle, material)) = self.selected_authored_roughness() else {
            return Ok(false);
        };
        let [r, g, b, _] = material.base_color;
        let prior = [r, g, b];
        let rgb = rgb.map(|v| if v == 0.0 { 0.0 } else { v as f32 });
        if id.get() != raw_id || prior.map(f64::from) != expected || prior == rgb {
            return Ok(false);
        }

        let before = material.clone();
        let mut after = before.clone();
        after.base_color[..3].copy_from_slice(&rgb);
        after.validate()?;
        self.history.execute(
            &mut self.stage,
            EditCommand::SetMaterial {
                handle,
                before: Box::new(before),
                after: Box::new(after),
            },
        )?;
        Ok(true)
    }

    /// Exact selected authored metallic factor, with the same static, uniquely
    /// owned ordinary untextured Standard material admission as roughness.
    #[cfg(target_arch = "wasm32")]
    fn selected_authored_metallic_json(&self) -> String {
        let Some((id, _, material)) = self.selected_authored_roughness() else {
            return "null".to_string();
        };
        // Promote the represented f32 exactly, so stale comparisons precede narrowing.
        let metallic = if material.metallic == 0.0 {
            0.0
        } else {
            f64::from(material.metallic)
        };
        format!(r#"{{"nodeId":"{}","metallic":{metallic}}}"#, id.get())
    }

    /// Apply exactly one ordinary material history command. Reject stale or
    /// invalid original numbers and represented no-ops before any mutation.
    #[cfg(target_arch = "wasm32")]
    fn apply_selected_authored_metallic(
        &mut self,
        raw_id: u64,
        expected: f64,
        metallic: f64,
    ) -> Result<bool> {
        if !(0.0..=1.0).contains(&expected) || !(0.0..=1.0).contains(&metallic) {
            return Ok(false);
        }
        let Some((id, handle, material)) = self.selected_authored_roughness() else {
            return Ok(false);
        };
        let metallic = if metallic == 0.0 {
            0.0
        } else {
            metallic as f32
        };
        if id.get() != raw_id
            || f64::from(material.metallic) != expected
            || material.metallic == metallic
        {
            return Ok(false);
        }
        let before = material.clone();
        let mut after = before.clone();
        after.metallic = metallic;
        after.validate()?;
        self.history.execute(
            &mut self.stage,
            EditCommand::SetMaterial {
                handle,
                before: Box::new(before),
                after: Box::new(after),
            },
        )?;
        Ok(true)
    }

    // Walk exactly the authored ancestor chain, using the same inherited
    // visibility rule as Scene::visit_world without an extra world snapshot.
    fn local_visibility_flags(&self, id: NodeId) -> Option<(bool, bool)> {
        let local = self.stage.scene.node(id)?.is_visible();
        let mut effective = true;
        let mut current = Some(id);
        while let Some(id) = current {
            if self.history.is_tombstoned(id) {
                return None;
            }
            let node = self.stage.scene.node(id)?;
            effective &= node.is_visible();
            current = node.parent();
        }
        Some((local, effective))
    }

    // Keep a hidden local node selected and its requested gizmo settings
    // intact, but do not render or hit-test an invisible manipulation target.
    // Built-in, animated and physics scenes retain their old route.
    fn gizmo_target_available(&self) -> bool {
        let Some(id) = self.gizmo.target else {
            return false;
        };
        if !self.static_local_glb || self.physics.is_some() {
            return true;
        }
        self.local_visibility_flags(id)
            .is_some_and(|(_, effective)| effective)
    }

    fn discard_hidden_gizmo_hover(&mut self) {
        if self.static_local_glb && self.gizmo.target.is_some() && !self.gizmo_target_available() {
            self.gizmo.hovered_axis = None;
        }
    }

    /// Sets the active [`TransformGizmo`] mode (`Translate`, `Rotate`, or `Scale`).
    pub fn set_gizmo_mode(&mut self, mode: GizmoMode) {
        self.gizmo.mode = mode;
    }

    /// Sets the active [`TransformGizmo`] coordinate space (`World` or `Local`).
    pub fn set_gizmo_space(&mut self, space: GizmoSpace) {
        self.gizmo.space = space;
    }

    /// Controls whether the selected node renders an interactive 3D gizmo overlay.
    pub fn set_gizmo_visible(&mut self, visible: bool) {
        self.gizmo_visible = visible;
    }

    /// Internal Studio browser readback; the native gizmo owns effective axes.
    #[cfg(target_arch = "wasm32")]
    fn gizmo_state_json(&self) -> String {
        let mode = match self.gizmo.mode {
            GizmoMode::Translate => "Translate",
            GizmoMode::Rotate => "Rotate",
            GizmoMode::Scale => "Scale",
        };
        let space = |s| match s {
            GizmoSpace::World => "World",
            GizmoSpace::Local => "Local",
        };
        let requested = space(self.gizmo.space);
        let effective = space(self.gizmo.effective_space());
        format!(
            r#"{{"mode":"{mode}","requestedSpace":"{requested}","effectiveSpace":"{effective}","visible":{},"hasTarget":{}}}"#,
            self.gizmo_visible,
            self.gizmo_target_available()
        )
    }

    /// Pointer down on NDC `(x, y)`: returns `true` if a gizmo handle captured the pointer
    /// (preventing orbit-camera capture).
    pub fn gizmo_pointer_down(
        &mut self,
        cam: PerspectiveCamera,
        ndc_x: f32,
        ndc_y: f32,
    ) -> Result<bool> {
        if !self.gizmo_visible || !self.gizmo_target_available() {
            return Ok(false);
        }
        let ray = cam.ray_from_ndc(ndc_x, ndc_y)?;
        Ok(self.gizmo.begin_drag(&self.stage, ray, cam.eye()).is_some())
    }

    /// Pointer move on NDC `(x, y)`: updates drag or hover highlight, returning `true` while dragging.
    pub fn gizmo_pointer_move(
        &mut self,
        cam: PerspectiveCamera,
        ndc_x: f32,
        ndc_y: f32,
    ) -> Result<bool> {
        if !self.gizmo_visible || !self.gizmo_target_available() {
            return Ok(false);
        }
        let ray = cam.ray_from_ndc(ndc_x, ndc_y)?;
        if self.gizmo.is_dragging() {
            let changed = self.gizmo.update_drag(&mut self.stage, ray);
            if changed && let Some(phys) = &mut self.physics {
                sync_gizmo_to_physics(&self.gizmo, &self.stage, &phys.bridge, &mut phys.world);
            }
            return Ok(true);
        }
        self.gizmo.update_hover(&self.stage, ray, cam.eye());
        Ok(false)
    }

    /// Finishes an active gizmo drag and commits one atomic [`EditCommand::SetTransform`] to [`EditHistory`].
    pub fn gizmo_pointer_up(&mut self) -> bool {
        let Some((node, before, after)) = self.gizmo.end_drag(&self.stage) else {
            return false;
        };
        if before != after {
            let tx = self.history.begin_transaction();
            self.history.record_applied(EditCommand::SetTransform {
                node,
                before,
                after,
                transaction_id: Some(tx),
            });
        }
        true
    }

    /// Restore the complete frozen local transform of a static local GLB drag.
    /// No history entry or physics rollback is attempted.
    #[cfg(target_arch = "wasm32")]
    pub(crate) fn gizmo_pointer_cancel(&mut self) -> bool {
        if !self.static_local_glb || self.physics.is_some() {
            return false;
        }
        self.gizmo.cancel_drag(&mut self.stage)
    }

    /// Soft-deletes the currently selected node via tombstone undo/redo.
    pub fn delete_selected(&mut self) -> Result<bool> {
        let Some(node) = self.chosen else {
            return Ok(false);
        };
        self.gizmo.cancel_drag(&mut self.stage);
        let cmd = EditCommand::delete_node(&self.stage, node)?;
        self.history.execute(&mut self.stage, cmd)?;
        self.chosen = None;
        self.gizmo.target = None;
        Ok(true)
    }

    /// Undoes the most recent authoritative `Stage` edit.
    pub fn undo(&mut self) -> Result<bool> {
        self.gizmo.cancel_drag(&mut self.stage);
        let changed = self.history.undo(&mut self.stage)?;
        if changed {
            self.discard_hidden_gizmo_hover();
        }
        Ok(changed)
    }

    // History tombstones retire logical hierarchy identities. In contrast,
    // authored visibility may hide a live node without retiring selection.
    fn selection_target_retired(&self, id: NodeId) -> bool {
        self.history.is_tombstoned(id) || self.stage.scene.node(id).is_none()
    }

    /// Redoes the most recently undone authoritative `Stage` edit.
    pub fn redo(&mut self) -> Result<bool> {
        self.gizmo.cancel_drag(&mut self.stage);
        let changed = self.history.redo(&mut self.stage)?;
        if changed {
            // A re-applied subtree tombstone can retire a node selected after
            // Undo, including any descendant. Match direct deletion instead
            // of leaving an invisible selection to filter temporary PBR
            // overrides. Ordinary authored visibility does not retire a node.
            let chosen_retired = self
                .chosen
                .is_some_and(|id| self.selection_target_retired(id));
            let target_retired = self
                .gizmo
                .target
                .is_some_and(|id| self.selection_target_retired(id));
            if chosen_retired {
                self.chosen = None;
            }
            if chosen_retired || target_retired {
                self.gizmo.target = None;
                self.gizmo.hovered_axis = None;
            }
            self.discard_hidden_gizmo_hover();
        }
        Ok(changed)
    }

    /// Returns `true` if the per-Exhibit undo stack has at least one command.
    #[must_use]
    pub fn can_undo(&self) -> bool {
        self.history.can_undo()
    }

    /// Returns `true` if the per-Exhibit redo stack has at least one command.
    #[must_use]
    pub fn can_redo(&self) -> bool {
        self.history.can_redo()
    }

    /// Deterministic, payload-free readback of the next Undo/Redo categories
    /// and committed stack lengths. Does not mutate the scene or history.
    #[must_use]
    pub fn edit_history_preview_json(&self) -> String {
        let preview = self.history.preview();
        let token = |kind| match kind {
            None => "null",
            Some(EditHistoryKind::Transform) => r#""transform""#,
            Some(EditHistoryKind::Rename) => r#""rename""#,
            Some(EditHistoryKind::Visibility) => r#""visibility""#,
            Some(EditHistoryKind::Material) => r#""material""#,
            Some(EditHistoryKind::HideSubtree) => r#""hide_subtree""#,
            Some(EditHistoryKind::Batch) => r#""batch""#,
        };
        let undo = preview.undo_count;
        let redo = preview.redo_count;
        let next_undo = token(preview.next_undo);
        let next_redo = token(preview.next_redo);
        format!(
            r#"{{"undoCount":{undo},"redoCount":{redo},"nextUndo":{next_undo},"nextRedo":{next_redo}}}"#
        )
    }

    /// Legacy selected node ID (`0` when none or when the selected node has ID zero).
    #[must_use]
    pub fn selected_raw_id(&self) -> u64 {
        self.chosen.map_or(0, NodeId::get)
    }

    /// Currently selected node display name (empty when none).
    #[must_use]
    pub fn selected_name(&self) -> String {
        self.chosen
            .and_then(|id| self.stage.scene.node(id))
            .map(|n| n.name().to_owned())
            .unwrap_or_default()
    }

    /// Serialize the scene hierarchy tree as deterministic JSON for the Studio sidebar.
    #[must_use]
    pub fn scene_tree_json(&self) -> String {
        let Ok(world) = self.stage.scene.world_nodes() else {
            return "[]".to_string();
        };
        let mut out = String::from("[");
        let mut emitted = 0usize;
        for wn in &world {
            if self.history.is_tombstoned(wn.id) {
                continue;
            }
            let Some(node) = self.stage.scene.node(wn.id) else {
                continue;
            };
            let mut depth = 0usize;
            let mut cur = node.parent();
            while let Some(p) = cur {
                depth += 1;
                cur = self.stage.scene.node(p).and_then(|pn| pn.parent());
                if depth > 16 {
                    break;
                }
            }
            if emitted > 0 {
                out.push(',');
            }
            emitted += 1;
            let selected = self.chosen == Some(wn.id);
            let _ = write!(
                out,
                r#"{{"id":{},"name":"{}","depth":{},"visible":{},"selected":{}}}"#,
                wn.id.get(),
                escape_json(node.name()),
                depth,
                node.is_visible(),
                selected,
            );
        }
        out.push(']');
        out
    }

    /// Exact parent identities of the live hierarchy, in native scene preorder.
    ///
    /// IDs are strings so the parent projection preserves the full `NodeId`.
    /// This read-only view is separate from the legacy capped-depth hierarchy.
    #[must_use]
    pub fn scene_tree_parents_json(&self) -> String {
        let Ok(world) = self.stage.scene.world_nodes() else {
            return "[]".to_string();
        };
        let mut out = String::from("[");
        for wn in &world {
            if self.history.is_tombstoned(wn.id) || self.stage.scene.node(wn.id).is_none() {
                continue;
            }
            if out.len() > 1 {
                out.push(',');
            }
            if let Some(parent) = wn.parent {
                let _ = write!(
                    out,
                    r#"{{"nodeId":"{}","parentId":"{}"}}"#,
                    wn.id.get(),
                    parent.get(),
                );
            } else {
                let _ = write!(out, r#"{{"nodeId":"{}","parentId":null}}"#, wn.id.get());
            }
        }
        out.push(']');
        out
    }

    /// Return available glTF animation clips as JSON array `[{"index":0,"name":"...","duration":1.0}]`.
    #[must_use]
    pub fn clips_json(&self) -> String {
        let mut out = String::from("[");
        for (idx, (name, duration)) in self.motion.clips().enumerate() {
            if idx > 0 {
                out.push(',');
            }
            let _ = write!(
                out,
                r#"{{"index":{},"name":"{}","duration":{:.4}}}"#,
                idx,
                escape_json(name),
                duration
            );
        }
        out.push(']');
        out
    }

    /// Return current subsystem telemetry counts.
    #[must_use]
    pub fn telemetry(&self) -> StudioTelemetry {
        let (physics_bodies, sleeping_bodies) = self.physics.as_ref().map_or((0, 0), |p| {
            let total = p.world.bodies().len();
            let sleeping = p.world.bodies().iter().filter(|b| b.is_sleeping).count();
            (total, sleeping)
        });
        let splat_count = self.splats.as_ref().map_or(0, |s| s.cloud.len());
        let particle_count = self
            .particles
            .as_ref()
            .map_or(0, |p| p.system.active_count());
        let light_count = self.stage.lights.points.len()
            + self.stage.lights.spots.len()
            + usize::from(self.stage.lights.sun.is_some());
        let (visible_lods, lod_swaps) = self
            .terrain_lod
            .as_ref()
            .map_or((0, 0), |tl| (tl.last_visible, tl.last_swaps));
        let csm_cascades = self.stage.csm.map_or(0, |c| c.cascade_count);
        StudioTelemetry {
            physics_bodies,
            sleeping_bodies,
            splat_count,
            particle_count,
            light_count,
            visible_lods,
            lod_swaps,
            csm_cascades,
        }
    }

    /// Return Terrain/LOD triangle breakdown JSON when in Scene 9.
    #[must_use]
    pub fn lod_info_json(&self) -> String {
        let Some(tl) = &self.terrain_lod else {
            return "null".to_string();
        };
        format!(
            r#"{{"mode":{},"visible":{},"swaps":{},"helpers":{},"lod0Tris":{},"lod1Tris":{},"lod2Tris":{}}}"#,
            tl.lod_mode,
            tl.last_visible,
            tl.last_swaps,
            tl.show_helpers,
            tl.lod0_tris,
            tl.lod1_tris,
            tl.lod2_tris
        )
    }

    /// Whether the current visible local binary glTF stage is eligible for
    /// Studio's bounded static triangle-mesh snapshot. This is not a lossless
    /// source export or a full project save.
    #[must_use]
    pub fn can_export_static_glb(&self) -> bool {
        self.static_glb_export_readiness() == StaticGlbExportReadiness::Ready
    }

    /// Read the first reason the existing whole static GLB preflight fails.
    /// Observe the complete hierarchy, inherited visibility and active
    /// bindings in their existing order. This never writes or mutates state.
    #[must_use]
    pub fn static_glb_export_readiness(&self) -> StaticGlbExportReadiness {
        if !self.static_local_glb {
            return StaticGlbExportReadiness::UnsupportedSource;
        }
        let Ok(nodes) = self.stage.scene.world_nodes() else {
            return StaticGlbExportReadiness::InvalidHierarchy;
        };
        let mut any = false;
        for node in nodes.into_iter().filter(|node| node.visible) {
            for binding in self.stage.node_bindings(node.id) {
                if binding.layer_mask & self.stage.layer_mask == 0 {
                    continue;
                }
                let (Some(mesh), Some(material)) = (
                    self.stage.meshes.get(binding.mesh),
                    self.stage.materials.get(binding.material),
                ) else {
                    return StaticGlbExportReadiness::MissingBinding;
                };
                if mesh.indices().is_empty() {
                    continue;
                }
                if mesh.topology() != Topology::TriangleList
                    || binding.skin_index.is_some()
                    || mesh.joints().is_some()
                    || mesh.weights().is_some()
                    || !mesh.morph_targets().is_empty()
                    || !matches!(
                        material.shading_model,
                        ShadingModel::Standard | ShadingModel::Physical | ShadingModel::Unlit
                    )
                    || [
                        &material.texture,
                        &material.normal_texture,
                        &material.metallic_roughness_texture,
                        &material.occlusion_texture,
                        &material.emissive_texture,
                    ]
                    .into_iter()
                    .flatten()
                    .any(|texture| texture.compressed_data().is_some())
                {
                    return StaticGlbExportReadiness::UnsupportedDraw;
                }
                any = true;
            }
        }
        if any {
            StaticGlbExportReadiness::Ready
        } else {
            StaticGlbExportReadiness::NoVisibleMeshes
        }
    }

    /// Export the visible supported static local GLB using the existing native
    /// stage writer. Hidden nodes and live rendering effects are omitted.
    /// No scene, history, selection or render state is modified.
    pub fn export_static_glb(&self) -> Result<Vec<u8>> {
        if !self.can_export_static_glb() {
            return Err(
                "Open a supported local static triangle-mesh GLB with visible meshes.".into(),
            );
        }
        let bytes = tria::export::GlbExport::new(&self.stage).to_bytes()?;
        // Result-size cap after serialization, not a bound on the writer's allocations.
        if bytes.len() > 64 * 1024 * 1024 {
            return Err("Export exceeds the Studio 64 MiB local GLB limit.".into());
        }
        Ok(bytes)
    }

    /// Resolve the exact live selection against the existing static local
    /// GLB capability and inherited hierarchy visibility. Disclosure state
    /// does not participate. The selected node or a visible descendant must
    /// have a nonempty ordinary writer mesh on an active layer.
    fn selected_static_branch_export(&self) -> Option<NodeId> {
        let id = self.chosen?;
        if id.get() > 9_007_199_254_740_991
            || self.gizmo.is_dragging()
            || self.history.is_tombstoned(id)
            || !self.can_export_static_glb()
        {
            return None;
        }
        let mut members = std::collections::HashSet::new();
        for node in self.stage.scene.world_nodes().ok()? {
            if node.id != id && !node.parent.is_some_and(|parent| members.contains(&parent)) {
                continue;
            }
            if !node.visible || self.history.is_tombstoned(node.id) {
                continue;
            }
            members.insert(node.id);
            for binding in self.stage.node_bindings(node.id) {
                if binding.layer_mask & self.stage.layer_mask != 0
                    && !self.stage.meshes.get(binding.mesh)?.indices().is_empty()
                {
                    return Some(id);
                }
            }
        }
        None
    }

    /// Exact process-local selection readback; no export or scene mutation.
    #[cfg(target_arch = "wasm32")]
    fn selected_branch_export_state_json(&self) -> String {
        let node = self
            .selected_static_branch_export()
            .map_or_else(|| "null".to_string(), |id| format!(r#""{}""#, id.get()));
        format!(r#"{{"nodeId":{node}}}"#)
    }

    /// Export only the selected visible static branch, preserving ancestor
    /// placement without their geometry, lights or unrelated roots. Reject a
    /// stale caller or an active gizmo edit before serialization. Neither this
    /// action nor its size cap modifies scene, selection, camera or history.
    pub fn export_selected_static_branch_glb(&self, raw_id: u64) -> Result<Vec<u8>> {
        let Some(id) = self
            .selected_static_branch_export()
            .filter(|id| id.get() == raw_id)
        else {
            return Err(
                "Select a visible branch in a supported local static GLB, with no active drag."
                    .into(),
            );
        };
        let bytes = tria::export::GlbExport::visible_branch(&self.stage, id)?;
        // The same result-size cap as whole export, not an allocation bound.
        if bytes.len() > 64 * 1024 * 1024 {
            return Err("Selected branch export exceeds the Studio 64 MiB local GLB limit.".into());
        }
        Ok(bytes)
    }

    fn scene_document_for_export(&self) -> Result<(SceneDocument, Vec<tria::serialize::LeftOut>)> {
        let cam = match self.last_camera {
            Some(c) => c,
            None => PerspectiveCamera::new(
                self.focus + Vec3::new(0.0, 2.0, self.distance),
                self.focus,
                Vec3::Y,
                34f32.to_radians(),
                16.0 / 9.0,
                0.1,
                100.0,
            )?,
        };
        Ok(SceneDocument::from_stage_with_left_out(&self.stage, cam)?)
    }

    /// Export canonical SceneDocument JSON for the supported static scene content.
    pub fn export_scene_json(&self) -> Result<String> {
        let (doc, _) = self.scene_document_for_export()?;
        Ok(doc.to_json()?)
    }

    /// Internal Studio browser packet: the exact canonical document bytes and
    /// native omissions from the same snapshot, not a complete project save.
    #[cfg(target_arch = "wasm32")]
    fn export_scene_json_packet(&self) -> Result<String> {
        let (doc, omitted) = self.scene_document_for_export()?;
        let json = doc.to_json()?;
        let mut packet = format!(r#"{{"document":"{}","omissions":["#, escape_json(&json));
        for (i, item) in omitted.iter().enumerate() {
            if i > 0 {
                packet.push(',');
            }
            let _ = write!(
                packet,
                r#"{{"code":"{}","path":"{}","message":"{}"}}"#,
                escape_json(item.code),
                escape_json(&item.path),
                escape_json(item.message)
            );
        }
        packet.push_str("]}");
        Ok(packet)
    }
}

fn escape_json(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out
}

#[cfg(target_arch = "wasm32")]
mod browser;

#[cfg(test)]
mod tests {
    use super::*;

    fn non_clear_pixels(buf: &SoftwareFramebuffer) -> usize {
        let rgba = buf.rgba8();
        let bg = [rgba[0], rgba[1], rgba[2]];
        rgba.as_chunks::<4>()
            .0
            .iter()
            .filter(|px| {
                px[0].abs_diff(bg[0]) > 6 || px[1].abs_diff(bg[1]) > 6 || px[2].abs_diff(bg[2]) > 6
            })
            .count()
    }

    #[test]
    fn r97_history_preview_readback_is_authoritative_and_nonmutating() {
        fn check(e: &Exhibit, expected: &str) {
            let history = e.history.preview();
            let tree = e.scene_tree_json();
            let chosen = e.chosen;
            for _ in 0..4 {
                assert_eq!(e.edit_history_preview_json(), expected);
            }
            assert_eq!(e.history.preview(), history);
            assert_eq!(e.scene_tree_json(), tree);
            assert_eq!(e.chosen, chosen);
            assert_eq!(e.can_undo(), history.undo_count != 0);
            assert_eq!(e.can_redo(), history.redo_count != 0);
        }
        let mut e = Exhibit::new(0).unwrap();
        e.stage = Stage::default();
        e.history = EditHistory::with_max_depth(2);
        let node = e
            .stage
            .scene
            .add_root(Node::new("Private node label"))
            .unwrap();
        let peer = e.stage.scene.add_root(Node::new("Peer")).unwrap();
        let handle = e.stage.materials.insert(Material::default());
        let empty = r#"{"undoCount":0,"redoCount":0,"nextUndo":null,"nextRedo":null}"#;
        check(&e, empty);
        let before = *e.stage.scene.node(node).unwrap().transform();
        let mut first = before;
        first.set_translation(Vec3::X);
        let mut second = before;
        second.set_translation(Vec3::X * 2.0);
        let tx = e.history.begin_transaction();
        for (before, after) in [(before, first), (first, second)] {
            e.history
                .execute(
                    &mut e.stage,
                    EditCommand::SetTransform {
                        node,
                        before,
                        after,
                        transaction_id: Some(tx),
                    },
                )
                .unwrap();
            check(
                &e,
                r#"{"undoCount":1,"redoCount":0,"nextUndo":"transform","nextRedo":null}"#,
            );
        }
        let rename = |node, before: &str, after: &str| EditCommand::SetName {
            node,
            before: before.into(),
            after: after.into(),
        };
        e.history
            .execute(&mut e.stage, rename(node, "Private node label", "Edited"))
            .unwrap();
        check(
            &e,
            r#"{"undoCount":2,"redoCount":0,"nextUndo":"rename","nextRedo":null}"#,
        );
        e.history
            .execute(
                &mut e.stage,
                EditCommand::SetVisibility {
                    node: peer,
                    before: true,
                    after: false,
                },
            )
            .unwrap();
        check(
            &e,
            r#"{"undoCount":2,"redoCount":0,"nextUndo":"visibility","nextRedo":null}"#,
        );
        assert!(e.undo().unwrap());
        check(
            &e,
            r#"{"undoCount":1,"redoCount":1,"nextUndo":"rename","nextRedo":"visibility"}"#,
        );
        assert!(e.redo().unwrap());
        check(
            &e,
            r#"{"undoCount":2,"redoCount":0,"nextUndo":"visibility","nextRedo":null}"#,
        );
        let old_mat = e.stage.materials.get(handle).unwrap().as_ref().clone();
        let mut new_mat = old_mat.clone();
        new_mat.roughness = 0.75;
        e.history
            .execute(
                &mut e.stage,
                EditCommand::SetMaterial {
                    handle,
                    before: Box::new(old_mat),
                    after: Box::new(new_mat),
                },
            )
            .unwrap();
        check(
            &e,
            r#"{"undoCount":2,"redoCount":0,"nextUndo":"material","nextRedo":null}"#,
        );
        let delete = EditCommand::delete_node(&e.stage, node).unwrap();
        e.history.execute(&mut e.stage, delete).unwrap();
        check(
            &e,
            r#"{"undoCount":2,"redoCount":0,"nextUndo":"hide_subtree","nextRedo":null}"#,
        );
        assert!(e.undo().unwrap());
        check(
            &e,
            r#"{"undoCount":1,"redoCount":1,"nextUndo":"material","nextRedo":"hide_subtree"}"#,
        );
        e.history
            .execute(
                &mut e.stage,
                EditCommand::Batch {
                    label: "Never expose this private label".into(),
                    commands: vec![
                        rename(peer, "Peer", "Grouped peer"),
                        EditCommand::SetVisibility {
                            node: peer,
                            before: false,
                            after: true,
                        },
                    ],
                },
            )
            .unwrap();
        let batch = r#"{"undoCount":2,"redoCount":0,"nextUndo":"batch","nextRedo":null}"#;
        check(&e, batch);
        assert!(e.undo().unwrap());
        check(
            &e,
            r#"{"undoCount":1,"redoCount":1,"nextUndo":"material","nextRedo":"batch"}"#,
        );
        assert!(e.redo().unwrap());
        check(&e, batch);
        let mut foreign = Stage::default();
        let missing = foreign.scene.add_root(Node::new("Other scene")).unwrap();
        assert!(
            e.history
                .execute(&mut e.stage, rename(missing, "Other scene", "Rejected"))
                .is_err()
        );
        check(&e, batch);

        e.history.clear();
        check(&e, empty);
        assert!(!e.undo().unwrap());
        assert!(!e.redo().unwrap());
        check(&e, empty);

        e.history
            .execute(&mut e.stage, rename(peer, "Grouped peer", "Redo candidate"))
            .unwrap();
        assert!(e.undo().unwrap());
        e.stage.scene.remove_subtree(peer).unwrap();
        assert!(e.redo().is_err());
        check(
            &e,
            r#"{"undoCount":0,"redoCount":1,"nextUndo":null,"nextRedo":"rename"}"#,
        );
        e.history
            .execute(&mut e.stage, rename(node, "Edited", "Undo candidate"))
            .unwrap();
        e.stage.scene.remove_subtree(node).unwrap();
        assert!(e.undo().is_err());
        check(
            &e,
            r#"{"undoCount":1,"redoCount":0,"nextUndo":"rename","nextRedo":null}"#,
        );
        println!(
            "R97_HISTORY_PREVIEW_NATIVE six_categories=1 coalesced=1 batch=1 cap=2 rejected=1 failed_undo_redo=1 readonly=1"
        );
    }

    #[test]
    fn hierarchy_selection_retains_legacy_clear_and_missing_behavior() {
        let mut exhibit = Exhibit::new(7).unwrap();
        let id = exhibit
            .stage
            .scene
            .world_nodes()
            .unwrap()
            .into_iter()
            .map(|node| node.id)
            .find(|id| id.get() != 0)
            .unwrap();
        let name = exhibit.stage.scene.node(id).unwrap().name().to_owned();

        assert_eq!(exhibit.select_node_raw(id.get()), name);
        assert_eq!(exhibit.chosen, Some(id));
        assert_eq!(exhibit.gizmo.target, Some(id));
        assert_eq!(exhibit.select_node_raw(0), "");
        assert_eq!(exhibit.chosen, None);
        assert_eq!(exhibit.gizmo.target, None);

        assert_eq!(exhibit.select_hierarchy_node_raw(id.get()), name);
        assert_eq!(exhibit.chosen, Some(id));
        assert_eq!(exhibit.gizmo.target, Some(id));
        exhibit.clear_hierarchy_selection();
        assert_eq!(exhibit.chosen, None);
        assert_eq!(exhibit.gizmo.target, None);
        assert_eq!(exhibit.selected_name(), "");
        assert_eq!(exhibit.selected_raw_id(), 0);

        assert_eq!(exhibit.select_hierarchy_node_raw(id.get()), name);
        assert_eq!(exhibit.select_hierarchy_node_raw(u64::MAX), "");
        assert_eq!(exhibit.chosen, None);
        assert_eq!(exhibit.gizmo.target, None);
    }

    #[test]
    fn all_ten_showcase_scenes_render_non_blank_and_export_json() {
        for spec in SCENE_SPECS {
            let mut exhibit = Exhibit::new(spec.id)
                .unwrap_or_else(|e| panic!("scene {} ({}) failed init: {e}", spec.id, spec.title));
            let (f, cam) = exhibit
                .frame_sized(
                    160,
                    120,
                    0.35,
                    spec.default_yaw,
                    spec.default_pitch,
                    spec.default_zoom,
                    -0.28,
                )
                .unwrap_or_else(|e| panic!("scene {} frame failed: {e}", spec.id));
            let mut buf = SoftwareFramebuffer::new(160, 120).unwrap();
            buf.render(&f).unwrap();
            let lit = non_clear_pixels(&buf);
            assert!(
                lit > 120,
                "scene {} ({}) rendered too few non-background pixels ({lit})",
                spec.id,
                spec.title
            );

            // Hierarchy tree JSON and canonical SceneDocument JSON must both succeed.
            let tree = exhibit.scene_tree_json();
            assert!(tree.starts_with('[') && tree.len() > 4);
            let json = exhibit.export_scene_json().unwrap();
            let roundtrip = SceneDocument::from_json(&json).unwrap();
            assert_eq!(roundtrip.version, "1.0.0");
            assert!(!roundtrip.nodes.is_empty());

            // Picking test on geometry-bearing scenes
            if let Some(depth_idx) = buf.depth().iter().position(|&v| v < 1.0) {
                let [nx, ny] = tria::camera::screen_to_ndc(
                    (depth_idx % 160) as f32 + 0.5,
                    (depth_idx / 160) as f32 + 0.5,
                    160,
                    120,
                )
                .unwrap();
                let picked = exhibit.select(&f, cam, nx, ny).unwrap();
                assert!(
                    !picked.is_empty() || !f.debug_lines.is_empty(),
                    "scene {} picked empty name at covered pixel",
                    spec.id
                );
            }
        }
    }

    #[test]
    fn clustered_64_lights_and_csm_and_gpu_skinning_work() {
        // Scene 2: 4-cascade CSM
        let mut s2 = Exhibit::new(2).unwrap();
        let (f2, _) = s2.frame_sized(128, 96, 0.2, 0.5, 0.4, 1.0, -0.3).unwrap();
        assert_eq!(f2.csm.unwrap().cascade_count, 4);

        // Scene 3: 64 dynamic lights
        let mut s3 = Exhibit::new(3).unwrap();
        let (f3, _) = s3.frame_sized(128, 96, 0.5, 0.48, 0.36, 1.0, 0.0).unwrap();
        assert_eq!(f3.lights.points.len() + f3.lights.spots.len(), 64);

        // Scene 4: GPU skinning + morph weights + IK skeleton lines
        let mut s4 = Exhibit::new(4).unwrap();
        let (f4, _) = s4.frame_sized(128, 96, 0.5, 0.36, 0.24, 1.0, 0.0).unwrap();
        assert!(!f4.skin_palettes.is_empty());
        assert!(!f4.debug_lines.is_empty());
        assert!(s4.clips_json().contains("Lift and billow"));
    }

    #[test]
    fn physics_sandbox_steps_and_drops_bodies() {
        let mut ex = Exhibit::new(5).unwrap();
        let initial = ex.telemetry().physics_bodies;
        assert!(initial >= 10);
        let after_sphere = ex.drop_physics_body(0).unwrap();
        let after_box = ex.drop_physics_body(1).unwrap();
        let after_cap = ex.drop_physics_body(2).unwrap();
        assert_eq!(after_sphere, initial + 1);
        assert_eq!(after_box, initial + 2);
        assert_eq!(after_cap, initial + 3);
        let mut t = 0.0_f32;
        for _ in 0..10 {
            t += 1.0 / 60.0;
            let (f, _) = ex.frame_sized(128, 96, t, 0.6, 0.3, 1.0, -0.2).unwrap();
            assert!(!f.draws.is_empty());
        }
    }

    #[test]
    fn shader_graph_all_seven_presets_and_particles_and_lod_work() {
        // Scene 7: all 7 tria-shader presets compile & switch cleanly
        let mut ex = Exhibit::new(7).unwrap();
        for p in 0..7 {
            ex.set_shader_preset(p, 0.25).unwrap();
            let wgsl = ex.shader_wgsl();
            assert!(wgsl.contains("@fragment") && wgsl.contains("fn fs_main"));
            if p == 6 {
                assert!(wgsl.contains("@vertex") && wgsl.contains("fn vs_main"));
            }
            let (f, _) = ex.frame_sized(96, 72, 0.4, 0.4, 0.25, 1.0, -0.2).unwrap();
            assert!(!f.custom_shaders.is_empty());
        }

        // Scene 8: deterministic particles across presets
        let mut pa = Exhibit::new(8).unwrap();
        let mut pb = Exhibit::new(8).unwrap();
        pa.set_particle_preset(2, 777);
        pb.set_particle_preset(2, 777);
        let (fa, _) = pa.frame_sized(96, 72, 0.2, 0.4, 0.2, 1.0, 0.0).unwrap();
        let (fb, _) = pb.frame_sized(96, 72, 0.2, 0.4, 0.2, 1.0, 0.0).unwrap();
        assert_eq!(
            fa.particle_batches[0].instances.len(),
            fb.particle_batches[0].instances.len()
        );
        assert!(!fa.particle_batches[0].instances.is_empty());

        // Scene 9: QEM LOD mode toggles change triangle count
        let mut lod_ex = Exhibit::new(9).unwrap();
        lod_ex.set_lod_mode(1); // Force LOD0
        let (f_hi, _) = lod_ex.frame_sized(96, 72, 0.1, 0.6, 0.4, 1.0, 0.0).unwrap();
        let tris_hi: usize = f_hi.draws.iter().map(|d| d.mesh.triangle_count()).sum();
        lod_ex.set_lod_mode(3); // Force LOD2
        let (f_lo, _) = lod_ex.frame_sized(96, 72, 0.1, 0.6, 0.4, 1.0, 0.0).unwrap();
        let tris_lo: usize = f_lo.draws.iter().map(|d| d.mesh.triangle_count()).sum();
        assert!(
            tris_hi > tris_lo,
            "LOD0 ({tris_hi}) must exceed LOD2 ({tris_lo})"
        );
        lod_ex.set_debug_helpers(false);
        let (f_no_dbg, _) = lod_ex.frame_sized(96, 72, 0.1, 0.6, 0.4, 1.0, 0.0).unwrap();
        assert!(f_no_dbg.debug_lines.is_empty());
    }

    #[test]
    fn ply_hdr_obj_and_invalid_file_recovery() {
        // Invalid mode & invalid GLB cleanly fail
        assert!(Exhibit::new(99).is_err());
        assert!(Exhibit::load(b"glTF").is_err());

        // Valid minimal OBJ
        let mut obj = Exhibit::load(b"v 10 20 0\nv 12 20 0\nv 11 22 0\nf 1 2 3").unwrap();
        let (f, c) = obj.frame(1.0, 0.0, 0.0, 0.0, 1.0, 0.0).unwrap();
        assert!(f.pick(c.ray_from_ndc(0.0, 0.0).unwrap()).is_some());

        // Valid ASCII 3DGS PLY
        let ply = b"ply\nformat ascii 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nproperty float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\nproperty float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\nproperty float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\nend_header\n0 0 0 1.0 0.5 0.0 2.0 -1.5 -1.5 -1.5 1 0 0 0\n0.5 0.2 0 0.0 1.0 0.5 2.0 -1.5 -1.5 -1.5 1 0 0 0\n";
        let mut sp = Exhibit::load(ply).unwrap();
        assert_eq!(sp.telemetry().splat_count, 2);
        let (fs, _) = sp.frame_sized(128, 96, 0.0, 0.4, 0.2, 1.0, 0.0).unwrap();
        assert_eq!(fs.splat_batches.len(), 1);
        assert_eq!(fs.splat_batches[0].splats.len(), 2);

        // Valid Radiance RGBE .hdr environment map applied live onto any scene
        let mut hdr = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 4\n".to_vec();
        for _ in 0..8 {
            hdr.extend_from_slice(&[140, 120, 100, 129]);
        }
        let (w, h) = obj.load_hdr(&hdr).unwrap();
        assert_eq!((w, h), (4, 2));
        let (f_hdr, _) = obj.frame_sized(96, 72, 0.0, 0.0, 0.0, 1.0, 0.0).unwrap();
        assert!(matches!(
            f_hdr.environment.as_ref().map(|e| &e.map),
            Some(EnvironmentMap::EquirectangularHdr {
                width: 4,
                height: 2,
                ..
            })
        ));
    }

    #[test]
    fn wave_b_editor_gizmo_undo_redo_tombstone_and_shader_json_live_roundtrip() {
        // 1. Live shader graph JSON export + transactional reload in Scene 7
        let mut s7 = Exhibit::new(7).unwrap();
        let json = s7.shader_graph_json().to_owned();
        assert!(json.contains("\"schema_version\":1"));
        let orig_wgsl = s7.shader_wgsl().to_owned();
        // Invalid JSON fails transactionally without corrupting active shader
        assert!(
            s7.load_shader_graph_json("{\"schema_version\":999}", 0.0)
                .is_err()
        );
        assert_eq!(s7.shader_wgsl(), orig_wgsl);
        // Valid JSON reloads with bitwise-identical WGSL
        s7.load_shader_graph_json(&json, 0.25).unwrap();
        assert_eq!(s7.shader_wgsl(), orig_wgsl);

        // 2. TransformGizmo + Tombstone Undo/Redo on Exhibit (Scene 0)
        let mut ex = Exhibit::new(0).unwrap();
        let (f0, cam) = ex
            .frame_sized(160, 120, 0.1, 0.65, 0.28, 1.0, -0.28)
            .unwrap();
        let first_node = f0.draws[0].node;
        ex.select_node_raw(first_node.get());
        ex.set_gizmo_visible(true);
        ex.set_gizmo_mode(GizmoMode::Translate);
        ex.set_gizmo_space(GizmoSpace::World);
        let (f1, _) = ex
            .frame_sized(160, 120, 0.12, 0.65, 0.28, 1.0, -0.28)
            .unwrap();
        assert!(
            !f1.debug_lines.is_empty(),
            "enabled gizmo must emit overlay debug lines"
        );
        // Temporal history tracked across consecutive frames
        assert_eq!(f1.prev_view_projection, f0.view_projection);

        // Tombstone delete + undo restores exact draw count & NodeId
        let draw_count_before = f1.draws.len();
        assert!(ex.delete_selected().unwrap());
        assert!(ex.can_undo());
        let (f_del, _) = ex
            .frame_sized(160, 120, 0.14, 0.65, 0.28, 1.0, -0.28)
            .unwrap();
        assert!(f_del.draws.len() < draw_count_before);
        assert!(ex.undo().unwrap());
        assert!(ex.can_redo());
        let (f_restored, _) = ex
            .frame_sized(160, 120, 0.16, 0.65, 0.28, 1.0, -0.28)
            .unwrap();
        assert_eq!(f_restored.draws.len(), draw_count_before);
        // Verify gizmo_pointer_down returns cleanly on miss
        assert!(!ex.gizmo_pointer_down(cam, -0.99, -0.99).unwrap());
    }
}

#[cfg(test)]
mod r73_scene_json_export_tests;

#[cfg(test)]
mod r74_static_glb_export_tests;

#[cfg(test)]
mod r75_local_gltf_pair_tests;

#[cfg(test)]
mod r76_clip_timeline_tests;

#[cfg(test)]
mod r77_shader_editor_tests;

#[cfg(test)]
mod r78_gizmo_controls_tests;

#[cfg(test)]
mod r79_post_capability_tests;

#[cfg(test)]
mod r80_local_translation_tests;

#[cfg(test)]
mod r81_frame_selected_tests;

#[cfg(test)]
mod r82_node_rename_tests;

#[cfg(test)]
mod r83_authored_roughness_tests;

#[cfg(test)]
mod r84_hierarchy_find_tests;

#[cfg(test)]
mod r85_gizmo_cancel_tests;

#[cfg(test)]
mod r86_local_ibl_tests;

#[cfg(test)]
mod r87_local_visibility_tests;

#[cfg(test)]
mod r88_clip_preview_tests;

#[cfg(test)]
mod r89_local_scale_tests;

#[cfg(test)]
mod r90_local_rotation_tests;

#[cfg(test)]
mod r91_authored_base_color_tests;

#[cfg(test)]
mod r92_hierarchy_disclosure_tests;

#[cfg(test)]
mod r93_frame_group_tests;

#[cfg(test)]
mod r94_selected_branch_glb_tests;

#[cfg(test)]
mod r95_restore_imported_transform_tests;

#[cfg(test)]
mod r97_history_preview_tests;

#[cfg(test)]
mod r98_glb_readiness_tests;

#[cfg(test)]
mod r98_glb_readiness_desired_tests;

#[cfg(test)]
mod r99_textured_gltf_trio_tests;

#[cfg(test)]
mod r99_textured_gltf_trio_desired_tests;

#[cfg(test)]
mod r100_redo_selection_tests;

#[cfg(test)]
mod r109_authored_metallic_tests;
