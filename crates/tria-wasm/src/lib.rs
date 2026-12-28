//! WebAssembly and JavaScript bindings for Tria.rs v1.0.0.
//!
//! Uses a stateful batch-boundary architecture: `Stage`, `PhysicsWorld`,
//! `ParticleSystem`, `SplatCloud`, and `SoftwareFramebuffer` stay resident in
//! Rust/WASM memory and cross the JS<->WASM boundary via packed typed arrays.
//!
//! The `gpu` feature adds `GpuRenderer`, which draws a [`TriaEngine`] on a canvas.

mod bench;
mod controls;
mod geometry;
#[cfg(all(target_arch = "wasm32", feature = "gpu"))]
mod gpu;
mod graph;
mod ids;
mod lights;
mod materials;
#[cfg(feature = "assets")]
mod models;
mod physics;
mod post;
mod textures;

use std::{
    collections::{HashMap, HashSet},
    fmt::Write as _,
    sync::Arc,
};

use tria::app::custom_shader_source;
use tria::camera::{OrthographicCamera, PerspectiveCamera};
use tria::math::{Mat4, Quat, Vec3};
use tria::particles::{ParticleSystem, presets as particle_presets};
use tria::physics::{BodyId, JointId, PhysicsWorld};
use tria::render::{
    ClipCaps, ClipPlane, Fog, Frame, Handle, IblData, InstanceSet, Material, PackedSplats,
    ParticleBatch, ParticleInstance, PostProcessConfig, ShaderHandle, SharedBuffer,
    SoftwareFramebuffer, SplatBatch, SplatCloudBatch, SplatRecord, Stage, Sun, Texture,
};
#[cfg(feature = "assets")]
use tria::scene::SceneRevision;
use tria::scene::{NodeId, NodeMap, Transform};
use tria::serialize::SceneDocument;
use tria::shader::presets as shader_presets;
use tria::splats::{GaussianSplat, SplatCloud};
use wasm_bindgen::prelude::*;

use controls::Controls;
use geometry::Geometry;
use ids::Ids;
use lights::LightIds;

pub use bench::{
    bench_bezier3d_in_ptr, bench_bezier3d_out_ptr, bench_curve_in_ptr, bench_curve_out_ptr,
    bench_instances_ptr, bezier3d_batch, bezier3d_scratch, reset_particles_100k,
    sample_curves_batch, sample_curves_scratch, step_particles_100k, traverse_flat_10k,
    traverse_hier_10k, update_instances_10k,
};

/// What went wrong, thrown as a JavaScript `Error`. Any error or text turns into one.
#[derive(Debug)]
pub struct Failure(String);

impl<T: std::fmt::Display> From<T> for Failure {
    fn from(error: T) -> Self {
        Self(error.to_string())
    }
}

impl From<Failure> for JsValue {
    fn from(failure: Failure) -> Self {
        JsError::new(&failure.0).into()
    }
}

/// Result of everything that JavaScript can call.
type Result<T> = std::result::Result<T, Failure>;

/// Rejects NaN and infinity where they enter, because a render reports them much later.
fn finite(field: &str, values: &[f32]) -> Result<()> {
    match values.iter().find(|v| !v.is_finite()) {
        Some(v) => Err(Failure(format!(
            "`{field}` is {v}, expected a finite number"
        ))),
        None => Ok(()),
    }
}

fn nonnegative(field: &str, values: &[f32]) -> Result<()> {
    match values.iter().find(|v| !(v.is_finite() && **v >= 0.0)) {
        Some(v) => Err(Failure(format!(
            "`{field}` is {v}, expected a finite number >= 0"
        ))),
        None => Ok(()),
    }
}

fn positive(field: &str, values: &[f32]) -> Result<()> {
    match values.iter().find(|v| !(v.is_finite() && **v > 0.0)) {
        Some(v) => Err(Failure(format!(
            "`{field}` is {v}, expected a finite number > 0"
        ))),
        None => Ok(()),
    }
}

fn direction(field: &str, x: f32, y: f32, z: f32) -> Result<Vec3> {
    Vec3::new(x, y, z).try_normalize().ok_or_else(|| {
        Failure(format!(
            "`{field}` is [{x}, {y}, {z}], expected a finite vector that is not zero"
        ))
    })
}

/// A node transform that cannot make a later render fail.
fn node_transform(position: Vec3, rotation: Quat, scale: Vec3) -> Result<Transform> {
    finite("position", &[position.x, position.y, position.z])?;
    finite("scale", &[scale.x, scale.y, scale.z])?;
    if rotation.try_normalize().is_none() {
        return Err(Failure(format!(
            "`rotation` is [{}, {}, {}, {}], expected a finite [x, y, z, w] that is not zero",
            rotation.x, rotation.y, rotation.z, rotation.w
        )));
    }
    Ok(Transform::new(position, rotation, scale))
}

/// Floats of one packed Gaussian splat: `pos3, scale3, quat4, rgba4`.
const SPLAT_FLOATS: usize = 14;

/// Returns the semantic version string of the compiled `tria-wasm` package.
#[wasm_bindgen]
#[must_use]
pub fn tria_wasm_version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}

/// Exposes the WASM linear memory object so JS/TS wrappers can create zero-copy
/// typed-array views over framebuffers and packed instance buffers.
#[wasm_bindgen(unchecked_return_type = "WebAssembly.Memory")]
#[must_use]
pub fn wasm_memory() -> JsValue {
    wasm_bindgen::memory()
}

/// Evaluates a simple transform round-trip using `tria::math` to verify WASM bridge liveness.
#[wasm_bindgen]
#[must_use]
pub fn transform_point_identity(x: f32, y: f32, z: f32) -> Box<[f32]> {
    let p = Mat4::IDENTITY
        .transform_point(Vec3::new(x, y, z))
        .unwrap_or(Vec3::ZERO);
    Box::new([p.x, p.y, p.z])
}

// A renderer's temporal textures belong to the engine that last submitted a
// frame. Keep only a weak identity, not an engine/scene reference. A retired
// allocation stays distinguishable from a newly created engine until replaced.
#[cfg(any(test, all(target_arch = "wasm32", feature = "gpu")))]
#[derive(Default)]
struct SubmittedTemporalOwner {
    last: Option<std::sync::Weak<()>>,
}

#[cfg(any(test, all(target_arch = "wasm32", feature = "gpu")))]
impl SubmittedTemporalOwner {
    fn reuses(&self, engine: &Arc<()>) -> bool {
        self.last
            .as_ref()
            .is_some_and(|last| std::ptr::eq(last.as_ptr(), Arc::as_ptr(engine)))
    }

    fn submitted(&mut self, engine: &Arc<()>) {
        if !self.reuses(engine) {
            self.last = Some(Arc::downgrade(engine));
        }
    }
}

/// Stateful Rust/WASM 3D engine instance keeping all scene, physics, particle,
/// splat, shader, and software rasterizer state inside WASM linear memory.
#[wasm_bindgen]
pub struct TriaEngine {
    #[cfg(all(target_arch = "wasm32", feature = "gpu"))]
    temporal_identity: Arc<()>,
    stage: Stage,
    // Keep the last perspective setup for explicit lookAt restoration.
    camera: PerspectiveCamera,
    orthographic_camera: Option<OrthographicCamera>,
    width: u32,
    height: u32,
    // Allocated by the first CPU render, so drawing on the GPU does not pay for it.
    framebuffer: Option<SoftwareFramebuffer>,
    clear_color: [f32; 4],
    physics: PhysicsWorld,
    body_ids: Ids<BodyId>,
    joint_ids: Ids<JointId>,
    physics_links: Vec<(u32, BodyId, NodeId)>,
    /// Bodies whose node is gone. New ones take their place.
    free_bodies: Vec<BodyId>,
    particles: Vec<ParticleSystem>,
    splat_cloud: Option<SplatCloud>,
    /// Placement of the cloud and whether its colors are sRGB, while it is shown.
    splat_view: Option<(Mat4, bool)>,
    nodes: Ids<NodeId>,
    node_numbers: NodeMap<u32>,
    geometries: Ids<Geometry>,
    /// Geometry ids of the built-in shapes in use.
    shapes: HashMap<String, u32>,
    textures: Ids<Arc<Texture>>,
    materials: Ids<Handle<Material>>,
    lights: LightIds,
    ambient: Option<[f32; 3]>,
    controls: Option<Controls>,
    #[cfg(feature = "assets")]
    models: Ids<models::Model>,
    #[cfg(feature = "assets")]
    free_palettes: Vec<u32>,
    /// Scene that the skins were last posed for.
    #[cfg(feature = "assets")]
    posed: Option<SceneRevision>,
    shaders: Ids<ShaderHandle>,
    frame_count: u64,
    last_draw_count: u32,
    last_triangle_count: u32,
}

/// The loaded cloud as the renderers keep it.
fn packed_cloud(cloud: &SplatCloud, model: Mat4, srgb: bool) -> Result<SplatCloudBatch> {
    let records = cloud.splats().iter().map(|s| SplatRecord {
        position: s.position.to_array(),
        opacity: s.opacity,
        scale_or_conic: s.scale.to_array(),
        radius_px: 0.0,
        rotation: [s.rotation.x, s.rotation.y, s.rotation.z, s.rotation.w],
        color: [s.color[0], s.color[1], s.color[2], s.opacity],
    });
    let splats = PackedSplats::pack(records, cloud.sh_rest(), cloud.sh_degree())?;
    Ok(SplatCloudBatch {
        splats,
        model,
        srgb,
    })
}

#[wasm_bindgen]
impl TriaEngine {
    /// Creates a new engine with a `width x height` viewport.
    #[wasm_bindgen(constructor)]
    pub fn new(width: u32, height: u32) -> Result<TriaEngine> {
        check_viewport(width, height)?;
        let aspect = width as f32 / height as f32;
        let camera = PerspectiveCamera::new(
            Vec3::new(0.0, 2.0, 6.0),
            Vec3::ZERO,
            Vec3::Y,
            0.9,
            aspect,
            0.1,
            250.0,
        )?;

        Ok(Self {
            #[cfg(all(target_arch = "wasm32", feature = "gpu"))]
            temporal_identity: Arc::new(()),
            stage: Stage::default(),
            camera,
            orthographic_camera: None,
            width,
            height,
            framebuffer: None,
            clear_color: [0.008, 0.014, 0.028, 1.0],
            physics: PhysicsWorld::default(),
            body_ids: Ids::new("bodyId"),
            joint_ids: Ids::new("jointId"),
            physics_links: Vec::new(),
            free_bodies: Vec::new(),
            particles: Vec::new(),
            splat_cloud: None,
            splat_view: None,
            nodes: Ids::new("nodeId"),
            node_numbers: NodeMap::default(),
            geometries: Ids::new("geometryId"),
            shapes: HashMap::new(),
            textures: Ids::new("textureId"),
            materials: Ids::new("materialId"),
            lights: LightIds::default(),
            ambient: None,
            controls: None,
            #[cfg(feature = "assets")]
            models: Ids::new("modelId"),
            #[cfg(feature = "assets")]
            free_palettes: Vec::new(),
            #[cfg(feature = "assets")]
            posed: None,
            shaders: Ids::new("shaderId"),
            frame_count: 0,
            last_draw_count: 0,
            last_triangle_count: 0,
        })
    }

    /// Resizes the viewport. Perspective aspect follows the viewport; authored
    /// orthographic magnifications remain fixed.
    pub fn resize(&mut self, width: u32, height: u32) -> Result<()> {
        check_viewport(width, height)?;
        self.set_viewport(width, height)
    }

    /// Current viewport width in pixels.
    #[must_use]
    pub fn width(&self) -> u32 {
        self.width
    }

    /// Current viewport height in pixels.
    #[must_use]
    pub fn height(&self) -> u32 {
        self.height
    }

    /// Updates the perspective camera pose and projection.
    #[allow(clippy::too_many_arguments)]
    pub fn set_camera(
        &mut self,
        eye_x: f32,
        eye_y: f32,
        eye_z: f32,
        target_x: f32,
        target_y: f32,
        target_z: f32,
        fov_y: f32,
        near: f32,
        far: f32,
    ) -> Result<()> {
        self.set_camera_with_up(
            &[eye_x, eye_y, eye_z],
            &[target_x, target_y, target_z],
            &[0.0, 1.0, 0.0],
            fov_y,
            near,
            far,
        )
    }

    /// Updates and activates the perspective camera with an explicit world-up vector.
    /// Invalid poses or an incompatible active orbit leave the previous
    /// camera and controls intact.
    pub fn set_camera_with_up(
        &mut self,
        eye: &[f32],
        target: &[f32],
        up: &[f32],
        fov_y: f32,
        near: f32,
        far: f32,
    ) -> Result<()> {
        let vector = |name: &str, v: &[f32]| -> Result<Vec3> {
            let &[x, y, z] = v else {
                return Err(Failure(format!("expected three `{name}` values")));
            };
            Ok(Vec3::new(x, y, z))
        };
        let camera = PerspectiveCamera::new(
            vector("eye", eye)?,
            vector("target", target)?,
            vector("up", up)?,
            fov_y,
            self.width as f32 / self.height as f32,
            near,
            far,
        )?;
        let old = std::mem::replace(&mut self.camera, camera);
        self.restart_controls().inspect_err(|_| self.camera = old)?;
        if self.orthographic_camera.take().is_some() {
            self.reset_camera_projection_history();
        }
        Ok(())
    }

    /// Sets the linear RGBA background clear color. Finite values are clamped to `[0, 1]`.
    pub fn set_clear_color(&mut self, r: f32, g: f32, b: f32, a: f32) -> Result<()> {
        finite("clear color", &[r, g, b, a])?;
        self.clear_color = [
            r.clamp(0.0, 1.0),
            g.clamp(0.0, 1.0),
            b.clamp(0.0, 1.0),
            a.clamp(0.0, 1.0),
        ];
        Ok(())
    }

    /// Planes that cut the meshes open, four numbers each: the normal, which points to what is
    /// kept, and the constant. None cuts nothing.
    pub fn set_clip_planes(&mut self, planes: &[f32]) -> Result<()> {
        finite("clipping planes", planes)?;
        let (rows, rest) = planes.as_chunks::<4>();
        if !rest.is_empty() || rows.len() > Frame::MAX_CLIP_PLANES {
            return Err(Failure(
                "clipping planes: at most 6 of four numbers each".into(),
            ));
        }
        if rows.iter().any(|row| row[..3] == [0.0; 3]) {
            return Err(Failure("clipping planes: a normal must not be zero".into()));
        }
        self.stage.clip_planes = rows
            .iter()
            .map(|&[x, y, z, constant]| ClipPlane {
                normal: Vec3::new(x, y, z),
                constant,
            })
            .collect();
        Ok(())
    }

    /// Whether the planes cut shadows too, and how a cut through a solid looks: nothing, no numbers
    /// for the color of its material, or three for a linear color.
    pub fn set_clip_style(&mut self, shadows: bool, caps: Option<Vec<f32>>) -> Result<()> {
        let caps = match caps.as_deref() {
            None => None,
            Some([]) => Some(ClipCaps::Material),
            Some(&[r, g, b]) => {
                nonnegative("caps", &[r, g, b])?;
                Some(ClipCaps::Color([r, g, b]))
            }
            Some(_) => return Err(Failure("caps: expected three numbers".into())),
        };
        self.stage.clip_shadows = shadows;
        self.stage.clip_caps = caps;
        Ok(())
    }

    /// Sets elapsed scene time in seconds for animated shaders.
    pub fn set_time(&mut self, seconds: f32) -> Result<()> {
        finite("time", &[seconds])?;
        self.stage.time = seconds;
        Ok(())
    }

    /// Configures the primary directional sun light. The direction points from the surface
    /// towards the sun and must not be zero.
    pub fn set_sun(&mut self, dx: f32, dy: f32, dz: f32, r: f32, g: f32, b: f32) -> Result<()> {
        let direction = direction("sun direction", dx, dy, dz)?;
        let color = [r, g, b];
        nonnegative("sun color", &color)?;
        #[cfg(feature = "assets")]
        self.lights.clear_model_suns();
        self.stage.lights.sun = Some(Sun { direction, color });
        Ok(())
    }

    /// Enables exponential-squared atmospheric fog.
    pub fn set_fog_exp2(&mut self, r: f32, g: f32, b: f32, density: f32) -> Result<()> {
        nonnegative("fog color", &[r, g, b])?;
        nonnegative("fog density", &[density])?;
        self.stage.lights.fog = Fog::Exp2 {
            color: [r, g, b],
            density,
        };
        Ok(())
    }

    /// Disables atmospheric fog.
    pub fn clear_fog(&mut self) {
        self.stage.lights.fog = Fog::None;
    }

    /// Enables procedural studio Image-Based Lighting.
    pub fn enable_studio_ibl(&mut self, intensity: f32) -> Result<()> {
        nonnegative("IBL intensity", &[intensity])?;
        self.stage.environment = Some(IblData::procedural_studio(intensity));
        Ok(())
    }

    /// Switches between default Reinhard and cinematic (ACES + Bloom + SSAO + FXAA) post-processing.
    pub fn set_post_process_cinematic(&mut self, enabled: bool) {
        self.stage.post_process = if enabled {
            PostProcessConfig::cinematic()
        } else {
            PostProcessConfig::default()
        };
    }

    /// Compiles a built-in `tria-shader` preset (`"hologram"`, `"marble"`, `"toon"`, `"water"`,
    /// `"dissolve"`, `"iridescent_plasma"`, `"displaced_waves"`) to WGSL and registers it on the stage.
    /// `params` holds up to 16 uniform values, the rest are zero.
    pub fn compile_shader_preset(&mut self, preset: &str, params: &[f32]) -> Result<u32> {
        let mut uniform_params = [0.0_f32; 16];
        finite("shader params", params)?;
        uniform_params
            .get_mut(..params.len())
            .ok_or_else(|| format!("got {} shader params, at most 16", params.len()))?
            .copy_from_slice(params);

        let compiled = match preset {
            "hologram" => {
                let (g, o) = shader_presets::hologram();
                g.compile_wgsl(o)
            }
            "marble" => {
                let (g, o) = shader_presets::marble();
                g.compile_wgsl(o)
            }
            "toon" => {
                let (g, o) = shader_presets::toon();
                g.compile_wgsl(o)
            }
            "water" => {
                let (g, o) = shader_presets::water();
                g.compile_wgsl(o)
            }
            "dissolve" => {
                let (g, o) = shader_presets::dissolve();
                g.compile_wgsl(o)
            }
            "iridescent_plasma" => {
                let (g, o) = shader_presets::iridescent_plasma();
                g.compile_wgsl(o)
            }
            "displaced_waves" => {
                let (g, o, d) = shader_presets::displaced_waves();
                g.compile_wgsl_with_displacement(o, d)
            }
            other => return Err(Failure(format!("unknown shader preset `{other}`"))),
        }?;

        let src = custom_shader_source(preset, &compiled, uniform_params);
        let h = self.stage.register_shader(src);
        Ok(self.shaders.insert(h))
    }

    /// Returns the compiled WGSL text for a registered shader handle index.
    #[must_use]
    pub fn get_shader_wgsl(&self, shader_id: u32) -> Option<String> {
        let h = *self.shaders.get(shader_id).ok()?;
        self.stage.custom_shaders.get(h).map(|s| s.wgsl.clone())
    }

    /// Sets the local TRS transform of a node by compact node index.
    #[allow(clippy::too_many_arguments)]
    pub fn set_node_transform(
        &mut self,
        node_idx: u32,
        tx: f32,
        ty: f32,
        tz: f32,
        rx: f32,
        ry: f32,
        rz: f32,
        rw: f32,
        sx: f32,
        sy: f32,
        sz: f32,
    ) -> Result<()> {
        let transform = node_transform(
            Vec3::new(tx, ty, tz),
            Quat::new(rw, rx, ry, rz),
            Vec3::new(sx, sy, sz),
        )?;
        let node = *self.nodes.get(node_idx)?;
        let mut node = self.stage.scene.node_mut(node).ok_or("missing node")?;
        *node.transform_mut() = transform;
        Ok(())
    }

    /// Packed batch transform update: `ids[i]` receives column-major `Mat4` from `matrices[i*16..i*16+16]`.
    /// An unknown id or a matrix that is not translation, rotation and scale changes nothing.
    /// Counts records; if a live id occurs more than once, its last record wins.
    pub fn update_instances_batch(&mut self, ids: &[u32], matrices: &[f32]) -> Result<u32> {
        let (records, trailing) = matrices.as_chunks::<16>();
        if records.len() != ids.len() || !trailing.is_empty() {
            return Err(Failure("matrices length must equal ids.len() * 16".into()));
        }
        let mut updates = Vec::with_capacity(ids.len());
        for (&node_idx, &elements) in ids.iter().zip(records) {
            let node_id = *self.nodes.get(node_idx)?;
            let trs = Transform::from_matrix(Mat4 { elements })
                .ok_or_else(|| format!("singular matrix for node {node_idx}"))?;
            updates.push((node_id, trs));
        }
        self.commit_transforms(updates)
    }

    /// Packed local TRS update. Each id receives 10 floats: position xyz,
    /// rotation xyzw and scale xyz. Unlike decomposing matrices, this preserves
    /// authored components and supports zero scale. A bad record changes
    /// nothing. Counts records; the last record for a duplicate live id wins.
    pub fn update_transforms_batch(&mut self, ids: &[u32], transforms: &[f32]) -> Result<u32> {
        let (records, trailing) = transforms.as_chunks::<10>();
        if records.len() != ids.len() || !trailing.is_empty() {
            return Err(Failure(
                "transforms length must equal ids.len() * 10".into(),
            ));
        }
        let mut updates = Vec::with_capacity(ids.len());
        for (i, (&node_idx, record)) in ids.iter().zip(records).enumerate() {
            let node_id = *self.nodes.get(node_idx)?;
            let trs = graph::transform_from(record).map_err(|error| {
                Failure(format!("transforms[{i}] for node {node_idx}: {}", error.0))
            })?;
            updates.push((node_id, trs));
        }
        self.commit_transforms(updates)
    }

    /// Draws the meshes of a node once for each placement, in the space of the node, or moves
    /// those that it has: `each` 10 for position xyz, rotation xyzw and scale xyz, or 16 for a
    /// column-major matrix. Colors stay while the number of copies does. An error changes
    /// nothing.
    pub fn set_node_instances(&mut self, id: u32, values: &[f32], each: u32) -> Result<()> {
        let node = *self.nodes.get(id)?;
        if self.stage.node_instances(node).is_none() {
            let set = InstanceSet::default();
            self.stage.set_node_instances(node, Some(set))?;
            let filled = self.fill_instances(node, values, each);
            if filled.is_err() {
                self.stage.set_node_instances(node, None)?;
            }
            return filled;
        }
        self.fill_instances(node, values, each)
    }

    fn fill_instances(&mut self, node: NodeId, values: &[f32], each: u32) -> Result<()> {
        let set = self.stage.node_instances_mut(node).ok_or("no instances")?;
        match each {
            10 => set.set_transforms(values)?,
            16 => set.set_matrices(values)?,
            _ => return Err("an instance takes 10 or 16 values".into()),
        }
        Ok(())
    }

    /// Gives every copy of a node a linear RGB color from 0 to 1, times that of the material.
    /// None takes them away.
    pub fn set_node_instance_colors(&mut self, id: u32, colors: &[f32]) -> Result<()> {
        let node = *self.nodes.get(id)?;
        let set = self.stage.node_instances_mut(node);
        let set = set.ok_or_else(|| format!("node {id} has no instances"))?;
        let (colors, rest) = colors.as_chunks::<3>();
        if !rest.is_empty() {
            return Err("a color takes 3 values".into());
        }
        set.set_colors((!colors.is_empty()).then_some(colors))?;
        Ok(())
    }

    /// Number of copies, or `undefined` for a node that is drawn once at its own place.
    pub fn node_instance_count(&self, id: u32) -> Result<Option<u32>> {
        let set = self.stage.node_instances(*self.nodes.get(id)?);
        Ok(set.map(|set| set.len() as u32))
    }

    /// Shows a node once at its own place again.
    pub fn clear_node_instances(&mut self, id: u32) -> Result<()> {
        Ok(self.stage.set_node_instances(*self.nodes.get(id)?, None)?)
    }

    fn commit_transforms(&mut self, updates: Vec<(NodeId, Transform)>) -> Result<u32> {
        let count = u32::try_from(updates.len()).map_err(|_| "too many transform records")?;
        // Check the scene itself before committing, not only the public id
        // table; no callbacks can invalidate these nodes during this borrow.
        if updates
            .iter()
            .any(|(node, _)| self.stage.scene.node(*node).is_none())
        {
            return Err("missing node".into());
        }
        for (node_id, trs) in updates {
            *self
                .stage
                .scene
                .node_mut(node_id)
                .ok_or("missing node")?
                .transform_mut() = trs;
        }
        Ok(count)
    }

    /// Spawns a deterministic particle emitter preset (`"sparks"`, `"fire"`, `"smoke"`, `"snow"`, `"fountain"`).
    pub fn add_particle_preset(
        &mut self,
        preset: &str,
        x: f32,
        y: f32,
        z: f32,
        seed: u64,
    ) -> Result<u32> {
        finite("origin", &[x, y, z])?;
        let origin = Vec3::new(x, y, z);
        let sys = match preset {
            "sparks" => particle_presets::sparks(origin, seed),
            "fire" => particle_presets::fire(origin, seed),
            "smoke" => particle_presets::smoke(origin, seed),
            "snow" => particle_presets::snow(origin, seed),
            "fountain" => particle_presets::fountain(origin, seed),
            other => return Err(Failure(format!("unknown particle preset `{other}`"))),
        };
        let idx = self.particles.len() as u32;
        self.particles.push(sys);
        Ok(idx)
    }

    /// Steps all resident particle emitters by `dt`, updates `Stage::particle_batches`,
    /// and returns total active particles across all emitters.
    pub fn step_particles_batch(&mut self, dt: f32) -> Result<u32> {
        nonnegative("dt", &[dt])?;
        let mut total = 0_u32;
        self.stage.particle_batches.clear();
        for sys in &mut self.particles {
            sys.step(dt);
            let instances: SharedBuffer<ParticleInstance> = sys
                .particles()
                .iter()
                .map(|p| ParticleInstance {
                    position_size: [p.position.x, p.position.y, p.position.z, p.size],
                    color: p.color,
                })
                .collect();
            total += instances.len() as u32;
            self.stage.particle_batches.push(ParticleBatch {
                instances,
                additive: true,
                texture: None,
            });
        }
        Ok(total)
    }

    /// Loads packed 3D Gaussian splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`).
    pub fn load_splats_packed(&mut self, data: &[f32]) -> Result<u32> {
        finite("splats", data)?;
        let (records, rest) = data.as_chunks::<SPLAT_FLOATS>();
        if !rest.is_empty() {
            return Err(Failure(format!(
                "got {} floats, expected a multiple of {SPLAT_FLOATS}",
                data.len()
            )));
        }
        let mut splats = Vec::with_capacity(records.len());
        for c in records {
            splats.push(GaussianSplat {
                position: Vec3::new(c[0], c[1], c[2]),
                scale: Vec3::new(c[3].max(1e-4), c[4].max(1e-4), c[5].max(1e-4)),
                rotation: Quat::new(c[9], c[6], c[7], c[8]),
                color: [c[10], c[11], c[12]],
                opacity: c[13].clamp(0.0, 1.0),
            });
        }
        let cloud = SplatCloud::from_splats(splats);
        let count = cloud.len() as u32;
        self.replace_splats(cloud)?;
        Ok(count)
    }

    /// Loads one strict standard float32 3DGS PLY cloud, retaining spherical harmonics.
    /// Failed input preserves the prior cloud and projected batches. Successful input
    /// clears old batches; explicitly project with the desired camera before drawing.
    pub fn load_splats_ply(&mut self, bytes: &[u8], max_splats: u32) -> Result<u32> {
        let cloud = SplatCloud::parse_3dgs_ply(bytes, max_splats as usize)?;
        let count = cloud.len() as u32;
        self.replace_splats(cloud)?;
        self.stage.splat_batches.clear();
        Ok(count)
    }

    /// Loads one bounded standalone gzip SPZ v3 cloud via the native decoder.
    /// Returns copied metadata: count, source version, and source antialias flag
    /// (0 or 1). The flag is not a renderer mode. Failed input preserves the prior
    /// cloud and projected batches; success clears batches until explicitly projected.
    pub fn load_splats_spz_v3(&mut self, bytes: &[u8], max_splats: u32) -> Result<Vec<u32>> {
        let decoded = SplatCloud::parse_spz_v3(bytes, max_splats as usize)?;
        let metadata = vec![
            decoded.cloud().len() as u32,
            decoded.version(),
            u32::from(decoded.antialiased()),
        ];
        self.replace_splats(decoded.into_cloud())?;
        self.stage.splat_batches.clear();
        Ok(metadata)
    }

    /// Loaded spherical-harmonic degree, even for an empty schema. Zero if no cloud.
    #[must_use]
    pub fn splat_sh_degree(&self) -> u8 {
        self.splat_cloud.as_ref().map_or(0, SplatCloud::sh_degree)
    }

    /// Shows the loaded cloud for every camera from now on, and each cloud that is loaded after
    /// it. A GPU renderer keeps it in its own memory. With `srgb` the colors are read as sRGB.
    /// Batches of `project_splats_batch` make way. An error changes nothing.
    pub fn show_splats(
        &mut self,
        position: &[f32],
        rotation: &[f32],
        scale: &[f32],
        srgb: bool,
    ) -> Result<()> {
        let (&[x, y, z], &[rx, ry, rz, rw], &[sx, sy, sz]) = (position, rotation, scale) else {
            return Err("expected a position, a quaternion and a scale".into());
        };
        let (rotation, scale) = (Quat::new(rw, rx, ry, rz), Vec3::new(sx, sy, sz));
        let placed = node_transform(Vec3::new(x, y, z), rotation, scale)?;
        let model = placed.matrix().filter(|m| m.inverse().is_some());
        let model = model.ok_or("the scale of a splat cloud cannot be zero")?;
        match (&mut self.stage.splat_clouds[..], &self.splat_cloud) {
            ([shown], _) => (shown.model, shown.srgb) = (model, srgb),
            (_, Some(cloud)) => {
                self.stage.splat_clouds = vec![packed_cloud(cloud, model, srgb)?];
            }
            (_, None) => {}
        }
        self.splat_view = Some((model, srgb));
        self.stage.splat_batches.clear();
        Ok(())
    }

    /// Takes the cloud out of the picture, shown or projected. It stays loaded.
    pub fn hide_splats(&mut self) {
        self.splat_view = None;
        self.stage.splat_clouds.clear();
        self.stage.splat_batches.clear();
    }

    /// The new cloud takes the place of the old one, and of its picture while that is shown.
    fn replace_splats(&mut self, cloud: SplatCloud) -> Result<()> {
        if let Some((model, srgb)) = self.splat_view {
            self.stage.splat_clouds = vec![packed_cloud(&cloud, model, srgb)?];
        }
        self.splat_cloud = Some(cloud);
        Ok(())
    }

    /// Projects and depth-sorts loaded Gaussian splats into `Stage::splat_batches`, a picture for
    /// this camera alone, instead of the cloud of [`Self::show_splats`].
    /// A loaded cloud requires perspective; an absent cloud still returns zero.
    pub fn project_splats_batch(&mut self) -> Result<u32> {
        let Some(cloud) = &self.splat_cloud else {
            return Ok(0);
        };
        if self.orthographic_camera.is_some() {
            return Err("Gaussian splat projection requires a perspective camera".into());
        }
        let view = self.camera.view_matrix()?;
        let proj = self.camera.projection_matrix()?;
        let projected = cloud.project_and_sort(view, proj, self.width, self.height, 0.05);
        let count = projected.len() as u32;
        let records = projected
            .into_iter()
            .map(|p| SplatRecord {
                position: p.ndc_pos,
                opacity: p.rgba[3],
                scale_or_conic: p.conic,
                radius_px: p.radius_px,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: p.rgba,
            })
            .collect();
        self.hide_splats();
        self.stage.splat_batches.push(SplatBatch {
            splats: records,
            projected: true,
            model: Mat4::IDENTITY,
        });
        Ok(count)
    }

    /// Takes the viewport size without the pixel limit of the CPU renderer.
    fn set_viewport(&mut self, width: u32, height: u32) -> Result<()> {
        if self.orthographic_camera.is_none() {
            self.camera.set_aspect(width as f32 / height as f32)?;
        }
        if (self.width, self.height) != (width, height) {
            (self.width, self.height) = (width, height);
            self.framebuffer = None;
            // Projected splats are measured in pixels of the old size.
            if !self.stage.splat_batches.is_empty() {
                self.project_splats_batch()?;
            }
        }
        Ok(())
    }

    /// Snapshots the stage for the current camera and counts it in the telemetry. With `batches`
    /// for the GPU renderer, nodes with many copies stay lists.
    fn snapshot(&mut self, batches: bool) -> Result<Frame> {
        self.pose_skins()?;
        self.move_lights()?;
        let (view, proj, eye) = self.active_camera_matrices()?;
        let mut frame = if batches {
            self.stage.extract_instanced(view, proj, eye, true)?
        } else {
            self.stage.extract_with_camera(view, proj, eye, true)?
        };
        let effects = &frame.post_process;
        if effects.taa_enabled || effects.ssr_enabled || effects.motion_blur_enabled {
            self.stage.record_temporal_history(proj.mul_mat4(view))?;
        } else {
            // It would tell of a view from long ago once an effect comes back.
            self.stage.reset_temporal_history();
        }
        frame.clear = self.clear_color;
        if let Some(ambient) = self.ambient {
            frame.ambient = ambient;
        }
        let singles = frame.draws.iter().map(|draw| (draw, 1));
        let copies = frame.instance_batches.iter().filter(|b| !b.is_hidden());
        let copies = copies.map(|batch| (&batch.draw, batch.instances.len() as u32));
        (self.last_draw_count, self.last_triangle_count) =
            singles
                .chain(copies)
                .fold((0, 0_u32), |(draws, triangles), (draw, times)| {
                    let each = draw.mesh.triangle_count() as u32;
                    (
                        draws + times,
                        triangles.saturating_add(each.saturating_mul(times)),
                    )
                });
        Ok(frame)
    }

    /// Brings skinned meshes in line with their joints.
    fn pose_skins(&mut self) -> Result<()> {
        #[cfg(feature = "assets")]
        self.pose_models()?;
        Ok(())
    }

    fn render_internal(&mut self) -> Result<&SoftwareFramebuffer> {
        let frame = self.snapshot(false)?;
        let mut image = match self.framebuffer.take() {
            Some(image) => image,
            None => SoftwareFramebuffer::new(self.width, self.height).ok_or_else(|| {
                format!("no memory for a {}x{} CPU image", self.width, self.height)
            })?,
        };
        image.render(&frame)?;
        self.frame_count += 1;
        Ok(self.framebuffer.insert(image))
    }

    /// Extracts a frame and renders it via the deterministic CPU `SoftwareFramebuffer`,
    /// returning tightly packed RGBA8 bytes (`width * height * 4`).
    pub fn render_cpu(&mut self) -> Result<Vec<u8>> {
        Ok(self.render_internal()?.pixels().as_flattened().to_vec())
    }

    /// Renders a frame and returns the WASM linear memory pointer to the internal RGBA8 pixels
    /// for zero-copy `Uint8ClampedArray` blitting.
    pub fn render_cpu_ptr(&mut self) -> Result<usize> {
        Ok(self.render_internal()?.pixels().as_ptr() as usize)
    }

    /// Exports the current perspective scene state as deterministic canonical JSON.
    /// The scene document does not represent an active orthographic projection.
    pub fn export_scene_json(&self) -> Result<String> {
        if self.orthographic_camera.is_some() {
            return Err("scene JSON export does not support an orthographic camera".into());
        }
        let mut doc = SceneDocument::from_stage(&self.stage, self.camera)?;
        doc.clear = self.clear_color;
        doc.ambient = self.ambient.unwrap_or(doc.ambient);
        // Resolve node-following lights in the document only. Export represents
        // the current world positions even if no frame has been drawn yet.
        self.resolve_document_lights(&mut doc)?;
        // Model placement may have changed since the last draw. Serialize the
        // current sun direction, not the previous frame's lighting.
        #[cfg(feature = "assets")]
        if let Some(sun) = self.current_model_sun() {
            doc.sun = Some(sun.into());
        }
        Ok(doc.to_json()?)
    }

    /// Exports the visible authoring scene as an embedded binary glTF 2.0 snapshot.
    /// Unlike scene JSON, includes supported image textures, morph weights and live skin
    /// bindings. Current world-resolved punctual lights and an optional active camera
    /// are saved without drawing or modifying the stage. Running animation clips, physics,
    /// particles, splats, shadows, environment and post effects are not exported.
    pub fn export_scene_glb(&self, camera: bool) -> Result<Vec<u8>> {
        let rig = self.resolved_export_lights()?;
        let glb = tria::export::GlbExport::new(&self.stage).lighting_rig(&rig);
        let glb = self.with_export_camera(glb, camera);
        #[cfg(feature = "assets")]
        let glb = self.export_model_skins(glb);
        Ok(glb.to_bytes()?)
    }

    /// Explicitly includes retained imported ordinary glTF clips in the GLB
    /// snapshot. Hidden, retired and replaced morph drivers are omitted; source
    /// duration and keys are retained under the writer's usual normalization.
    /// Requires the asset-capable module. Does not bake the live mixer or clock.
    pub fn export_scene_glb_with_animations(&self, camera: bool) -> Result<Vec<u8>> {
        #[cfg(feature = "assets")]
        {
            let rig = self.resolved_export_lights()?;
            let glb = tria::export::GlbExport::new(&self.stage).lighting_rig(&rig);
            let glb = self.with_export_camera(glb, camera);
            let glb = self.export_model_skins(glb);
            Ok(self.export_model_animations(glb)?.to_bytes()?)
        }
        #[cfg(not(feature = "assets"))]
        {
            let _ = camera;
            Err("GLB animation export requires the asset-capable module".into())
        }
    }

    /// Replaces the current stage and camera from a canonical `tria::serialize` JSON document.
    /// The camera keeps the aspect ratio of this viewport. Runtime-only
    /// particle emitters and splat clouds from the previous scene are discarded.
    pub fn import_scene_json(&mut self, json: &str) -> Result<u32> {
        let doc = SceneDocument::from_json(json)?;
        let (stage, mut camera) = doc.into_stage()?;
        camera.set_aspect(self.width as f32 / self.height as f32)?;
        let nodes = stage.scene.world_nodes()?;
        self.clear_color = doc.clear;
        self.ambient = Some(doc.ambient);
        self.stage = stage;
        self.camera = camera;
        if self.orthographic_camera.take().is_some() {
            self.reset_camera_projection_history();
        }
        // Y-up orbit controls go on from the new view unless the imported
        // orientation is incompatible. The SDK also releases DOM listeners.
        if self.restart_controls().is_err() {
            self.controls = None;
        }
        // The serialized stage omits these runtime resources. Drop the
        // authoritative emitter/cloud state as well as the old draw batches,
        // or the next step/project call would resurrect the preceding scene.
        self.particles = Vec::new();
        self.splat_cloud = None;
        self.splat_view = None;
        self.physics = PhysicsWorld::default();
        self.physics_links.clear();
        self.body_ids.clear();
        self.joint_ids.clear();
        self.free_bodies.clear();
        self.nodes.clear();
        self.node_numbers = NodeMap::default();
        self.geometries.clear();
        self.shapes.clear();
        self.textures.clear();
        self.materials.clear();
        self.shaders.clear();
        self.lights.adopt(&self.stage.lights);
        #[cfg(feature = "assets")]
        {
            self.models.clear();
            self.free_palettes.clear();
        }
        let (mut materials, mut meshes) = (HashSet::new(), HashSet::new());
        for node in nodes {
            self.register_node(node.id);
            for part in self.stage.node_bindings(node.id) {
                if materials.insert(part.material) {
                    self.materials.insert(part.material);
                }
                if meshes.insert(part.mesh) {
                    self.geometries.insert(Geometry::imported(part.mesh));
                }
            }
        }
        Ok(self.nodes.len() as u32)
    }

    /// Encodes the latest CPU render into a standards-compliant PNG byte buffer.
    pub fn export_png(&self) -> Result<Vec<u8>> {
        self.framebuffer
            .as_ref()
            .map(SoftwareFramebuffer::to_png)
            .ok_or_else(|| "nothing to export, render on the CPU at this size first".into())
    }

    /// Returns a JSON telemetry snapshot of live engine statistics.
    #[must_use]
    pub fn telemetry_json(&self) -> String {
        let active_particles: usize = self.particles.iter().map(|p| p.active_count()).sum();
        let splat_count = self.splat_cloud.as_ref().map_or(0, SplatCloud::len);
        let mut s = String::with_capacity(256);
        let _ = write!(
            s,
            "{{\"version\":\"{}\",\"frame_count\":{},\"width\":{},\"height\":{},\"nodes\":{},\"draws\":{},\"triangles\":{},\"physics_bodies\":{},\"active_particles\":{},\"splats\":{},\"shaders\":{}}}",
            env!("CARGO_PKG_VERSION"),
            self.frame_count,
            self.width,
            self.height,
            self.nodes.len(),
            self.last_draw_count,
            self.last_triangle_count,
            self.body_ids.len(),
            active_particles,
            splat_count,
            self.shaders.len(),
        );
        s
    }
}

/// The limits of [`SoftwareFramebuffer::new`], checked without allocating the image.
fn check_viewport(width: u32, height: u32) -> Result<()> {
    if width == 0 || height == 0 || u64::from(width) * u64::from(height) > MAX_PIXELS {
        return Err(Failure(format!(
            "invalid {width}x{height} viewport, expected 1 to {MAX_PIXELS} pixels"
        )));
    }
    Ok(())
}

/// Largest image of the CPU renderer.
const MAX_PIXELS: u64 = 16_777_216;

#[cfg(test)]
mod engine_tests;
#[cfg(test)]
mod r53_export_glb_tests;
#[cfg(test)]
mod r54_imported_animation_export_tests;
#[cfg(test)]
mod r76_spz_controls;
#[cfg(test)]
mod r76_spz_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use tria::shader::{PbrSurfaceOutput, ShaderGraph, ShaderNode};

    #[test]
    fn temporal_owner_only_commits_submitted_engines() {
        let a = Arc::new(());
        let b = Arc::new(());
        let mut owner = SubmittedTemporalOwner::default();
        assert!(!owner.reuses(&a));
        assert!(!owner.reuses(&b));
        owner.submitted(&a);
        assert!(owner.reuses(&a));
        assert!(!owner.reuses(&b));
        // Merely deciding whether to use prior history must not commit a
        // skipped or rejected candidate. A can still use its submitted history.
        for _ in 0..2 {
            assert!(!owner.reuses(&b));
            assert!(owner.reuses(&a));
        }
        owner.submitted(&b);
        assert!(owner.reuses(&b));
        assert!(!owner.reuses(&a));
        owner.submitted(&a);
        assert!(owner.reuses(&a));
        assert!(!owner.reuses(&b));
    }

    #[test]
    fn temporal_owner_is_move_stable_and_does_not_keep_engine_alive() {
        let a = Arc::new(());
        let mut owner = SubmittedTemporalOwner::default();
        owner.submitted(&a);
        assert_eq!(Arc::strong_count(&a), 1);
        assert_eq!(Arc::weak_count(&a), 1);
        let moved = a;
        assert!(owner.reuses(&moved));
        owner.submitted(&moved);
        assert_eq!(Arc::weak_count(&moved), 1);
        drop(moved);
        assert!(owner.last.as_ref().unwrap().upgrade().is_none());
        let b = Arc::new(());
        assert!(!owner.reuses(&b));
        owner.submitted(&b);
        assert!(owner.reuses(&b));
        assert_eq!(Arc::strong_count(&b), 1);
        assert_eq!(Arc::weak_count(&b), 1);
    }

    fn validate_wgsl_naga(label: &str, wgsl: &str) {
        let module = naga::front::wgsl::parse_str(wgsl).unwrap_or_else(|e| {
            panic!(
                "naga WGSL parse failed for `{label}`:\n{}\n---WGSL---\n{wgsl}",
                e.emit_to_string(wgsl)
            )
        });
        let mut validator = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        );
        validator.validate(&module).unwrap_or_else(|e| {
            panic!("naga validation failed for `{label}`:\n{e:?}\n---WGSL---\n{wgsl}")
        });
    }

    #[test]
    fn naga_24_validates_all_six_presets_plus_displaced_and_all_nodes() {
        for (name, (graph, out)) in [
            ("hologram", shader_presets::hologram()),
            ("marble", shader_presets::marble()),
            ("toon", shader_presets::toon()),
            ("water", shader_presets::water()),
            ("dissolve", shader_presets::dissolve()),
            ("iridescent_plasma", shader_presets::iridescent_plasma()),
        ] {
            let compiled = graph.compile_wgsl(out).unwrap();
            validate_wgsl_naga(name, &compiled.wgsl);
        }

        // Vertex displacement preset
        let (graph, out, disp) = shader_presets::displaced_waves();
        let compiled_disp = graph.compile_wgsl_with_displacement(out, disp).unwrap();
        validate_wgsl_naga("displaced_waves", &compiled_disp.wgsl);

        // Full node coverage including texture sample, reflect, refract, cross, clamp, pow, div, uniform slots
        let mut g = ShaderGraph::new();
        let uv = g.add_node(ShaderNode::Uv);
        let tex = g.add_node(ShaderNode::SampleTexture2D(uv));
        let r = g.add_node(ShaderNode::SwizzleComponent(tex, 0));
        let gn = g.add_node(ShaderNode::SwizzleComponent(tex, 1));
        let b = g.add_node(ShaderNode::SwizzleComponent(tex, 2));
        let tex_rgb = g.add_node(ShaderNode::ComposeVec3(r, gn, b));
        let wn = g.add_node(ShaderNode::WorldNormal);
        let n = g.add_node(ShaderNode::Normalize(wn));
        let v = g.add_node(ShaderNode::ViewDir);
        let refl = g.add_node(ShaderNode::Reflect(v, n));
        let eta = g.add_node(ShaderNode::ConstFloat(0.75));
        let refr = g.add_node(ShaderNode::Refract {
            incident: v,
            normal: n,
            eta,
        });
        let cr = g.add_node(ShaderNode::Cross(refl, refr));
        let len = g.add_node(ShaderNode::Length(cr));
        let two = g.add_node(ShaderNode::ConstFloat(2.0));
        let div = g.add_node(ShaderNode::Div(len, two));
        let abs_v = g.add_node(ShaderNode::Abs(div));
        let pow_v = g.add_node(ShaderNode::Pow(abs_v, two));
        let u_f = g.add_node(ShaderNode::UniformFloat(7));
        let u_v3 = g.add_node(ShaderNode::UniformVec3(2));
        let u_v4 = g.add_node(ShaderNode::UniformVec4(3));
        let u_w = g.add_node(ShaderNode::SwizzleComponent(u_v4, 3));
        let mn = g.add_node(ShaderNode::Min(pow_v, u_f));
        let mx = g.add_node(ShaderNode::Max(mn, u_w));
        let lo = g.add_node(ShaderNode::ConstFloat(0.05));
        let hi = g.add_node(ShaderNode::ConstFloat(0.95));
        let cl = g.add_node(ShaderNode::Clamp { x: mx, lo, hi });
        let edge = g.add_node(ShaderNode::ConstFloat(0.5));
        let st = g.add_node(ShaderNode::Step { edge, x: cl });
        let base_color = g.add_node(ShaderNode::Mix {
            a: tex_rgb,
            b: u_v3,
            t: st,
        });
        let emissive = g.add_node(ShaderNode::ConstVec3([0.0, 0.0, 0.0]));
        let alpha = g.add_node(ShaderNode::ConstFloat(1.0));
        let compiled_all = g
            .compile_wgsl(PbrSurfaceOutput {
                base_color,
                metallic: st,
                roughness: cl,
                emissive,
                alpha,
            })
            .unwrap();
        validate_wgsl_naga("all_nodes_and_texture", &compiled_all.wgsl);
    }

    #[test]
    fn engine_renders_picks_steps_physics_particles_splats_and_exports_png_json() {
        let mut engine = TriaEngine::new(64, 64).unwrap();
        engine.enable_studio_ibl(0.8).unwrap();
        engine
            .set_csm(4, 512, 80.0, 0.65, 0.0015, 0.02, None)
            .unwrap();
        engine.set_post_process_cinematic(true);
        engine
            .add_light("point", &[2.0, 3.0, 2.0, 1.0, 0.85, 0.6, 8.0, 15.0])
            .unwrap();

        let mat = engine
            .set_material(
                None,
                "baseColor,metallic,roughness,clearcoat,iridescence",
                &[0.85, 0.35, 0.12, 1.0, 0.7, 0.25, 0.4, 0.2],
            )
            .unwrap();
        let ball = engine.primitive_geometry("sphere").unwrap();
        let trs = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.5, 1.5, 1.5];
        let sphere = engine
            .add_node("hero_sphere", None, Some(ball), Some(mat), &trs, true)
            .unwrap();
        engine.add_physics_ground(-2.0).unwrap();
        engine.add_physics_sphere(sphere, 0.75, 1.0).unwrap();

        let shader = engine
            .compile_shader_preset("iridescent_plasma", &[1.0])
            .unwrap();
        assert!(
            engine
                .get_shader_wgsl(shader)
                .unwrap()
                .contains("tria_voronoi2")
        );

        engine
            .add_particle_preset("sparks", 0.0, 0.0, 0.0, 2026)
            .unwrap();
        let active = engine.step_particles_batch(0.05).unwrap();
        assert!(active > 0);

        let splat_data = [
            0.0_f32, 0.0, -2.0, 0.1, 0.1, 0.1, 0.0, 0.0, 0.0, 1.0, 0.9, 0.5, 0.2, 0.9,
        ];
        assert_eq!(engine.load_splats_packed(&splat_data).unwrap(), 1);
        assert_eq!(engine.project_splats_batch().unwrap(), 1);

        let pixels = engine.render_cpu().unwrap();
        assert_eq!(pixels.len(), 64 * 64 * 4);
        assert!(pixels.iter().any(|&b| b > 20));

        let pick = engine.pick_ndc(0.0, 0.0).unwrap();
        assert_eq!(pick.len(), 8);
        assert_eq!(pick[0] as u32, sphere);

        let png_bytes = engine.export_png().unwrap();
        assert_eq!(
            &png_bytes[0..8],
            &[0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A]
        );

        let json = engine.export_scene_json().unwrap();
        assert!(json.contains("\"hero_sphere\""));

        let bodies = engine.step_physics(1.0 / 60.0).unwrap();
        assert_eq!(bodies, 2);

        let telemetry = engine.telemetry_json();
        assert!(telemetry.contains("\"frame_count\":1"));
    }

    #[test]
    fn bad_numbers_are_rejected_where_they_enter() {
        assert_eq!(
            direction("sun direction", 0.0, 0.0, 0.0).unwrap_err().0,
            "`sun direction` is [0, 0, 0], expected a finite vector that is not zero"
        );
        assert!(direction("d", f32::NAN, 1.0, 0.0).is_err());
        assert!((direction("d", 0.0, 9.0, 0.0).unwrap().y - 1.0).abs() < 1e-6);
        assert!(finite("time", &[0.0, f32::INFINITY]).is_err());
        assert!(nonnegative("dt", &[-0.1]).is_err() && nonnegative("dt", &[f32::NAN]).is_err());
        assert!(positive("range", &[0.0]).is_err() && positive("range", &[0.1]).is_ok());
        let still = Quat::new(0.0, 0.0, 0.0, 0.0);
        assert!(node_transform(Vec3::ZERO, still, Vec3::ONE).is_err());
        assert!(node_transform(Vec3::ZERO, Quat::IDENTITY, Vec3::ZERO).is_ok());
    }

    #[test]
    fn viewport_limits_match_the_cpu_image() {
        assert!(check_viewport(4096, 4096).is_ok());
        assert!(SoftwareFramebuffer::new(4096, 4096).is_some());
        for (width, height) in [(0, 4), (4, 0), (4096, 4097), (u32::MAX, u32::MAX)] {
            assert!(check_viewport(width, height).is_err());
            assert!(SoftwareFramebuffer::new(width, height).is_none());
        }
    }

    #[test]
    fn an_imported_scene_keeps_the_viewport_and_projected_splats_follow_a_resize() {
        let wide = TriaEngine::new(64, 16).unwrap();
        let json = wide.export_scene_json().unwrap();
        let mut engine = TriaEngine::new(32, 32).unwrap();
        engine.import_scene_json(&json).unwrap();
        assert_eq!(engine.camera.aspect(), 1.0);

        let radius = |engine: &TriaEngine| engine.stage.splat_batches[0].splats[0].radius_px;
        let with_splat = |width, height| {
            let mut engine = TriaEngine::new(width, height).unwrap();
            let splat = [
                0.0_f32, 0.0, 0.0, 0.5, 0.5, 0.5, 0.0, 0.0, 0.0, 1.0, 0.9, 0.5, 0.2, 0.9,
            ];
            engine.load_splats_packed(&splat).unwrap();
            engine.project_splats_batch().unwrap();
            engine
        };
        let mut resized = with_splat(64, 64);
        let before = radius(&resized);
        resized.resize(256, 128).unwrap();
        assert_eq!(radius(&resized), radius(&with_splat(256, 128)));
        assert!(radius(&resized) > before);
        assert_eq!(resized.render_cpu().unwrap().len(), 256 * 128 * 4);
    }

    #[test]
    fn batch_benchmarks_return_finite_exact_outputs() {
        let curves = sample_curves_batch(&[0.5, 0.25, 0.1, 0.25, 1.0, 0.0, 0.4, 0.0, 0.2, 1.0]);
        assert_eq!(curves.len(), 2);
        assert_eq!(curves[0].to_bits(), 0.802_403_387_584_857_f64.to_bits());
        assert_eq!(curves[1], 0.0);

        let b3 = bezier3d_batch(&[
            0.5, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 0.0,
        ]);
        assert_eq!(b3.len(), 3);
        assert!((b3[0] - 0.5).abs() < 1e-12);
        assert!((b3[1] - 0.75).abs() < 1e-12);

        let flat = traverse_flat_10k();
        assert!((flat - -5000.0).abs() < 1e-3);
        let hier = traverse_hier_10k();
        assert!(hier.is_finite());
        let inst = update_instances_10k(0.16);
        assert!(inst.is_finite());
        let part = step_particles_100k(0.016);
        assert!(part.is_finite() && part > 0.0);
    }
}
