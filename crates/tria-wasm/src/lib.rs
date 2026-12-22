//! WebAssembly and JavaScript bindings for Tria.rs v1.0.0.
//!
//! Uses a stateful batch-boundary architecture: `Stage`, `PhysicsWorld`,
//! `ParticleSystem`, `SplatCloud`, and `SoftwareFramebuffer` stay resident in
//! Rust/WASM memory and cross the JS<->WASM boundary via packed typed arrays.

mod bench;
mod png;

use std::fmt::Write as _;

use tria::app::custom_shader_source;
use tria::camera::PerspectiveCamera;
use tria::geometry::{MeshData, capsule, cone, icosahedron, torus};
use tria::math::{Mat4, Quat, Vec3};
use tria::particles::{ParticleSystem, presets as particle_presets};
use tria::physics::{PhysicsWorld, RigidBody};
use tria::render::{
    CsmSettings, Fog, Handle, IblData, Material, ParticleBatch, ParticleInstance, PointLight,
    PostProcessConfig, ShaderHandle, ShadingModel, SharedBuffer, SoftwareFramebuffer, SplatBatch,
    SplatRecord, SpotLight, Stage, Sun,
};
use tria::scene::{Node, NodeId, Transform};
use tria::serialize::SceneDocument;
use tria::shader::presets as shader_presets;
use tria::splats::{GaussianSplat, SplatCloud};
use wasm_bindgen::prelude::*;

pub use bench::{
    bench_bezier3d_in_ptr, bench_bezier3d_out_ptr, bench_curve_in_ptr, bench_curve_out_ptr,
    bench_instances_ptr, bezier3d_batch, bezier3d_scratch, reset_particles_100k,
    sample_curves_batch, sample_curves_scratch, step_particles_100k, traverse_flat_10k,
    traverse_hier_10k, update_instances_10k,
};

fn js_err(msg: impl ToString) -> JsValue {
    JsValue::from_str(&msg.to_string())
}

/// Returns the semantic version string of the compiled `tria-wasm` package.
#[wasm_bindgen]
#[must_use]
pub fn tria_wasm_version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}

/// Exposes the WASM linear memory object so JS/TS wrappers can create zero-copy
/// typed-array views over framebuffers and packed instance buffers.
#[wasm_bindgen]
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

/// Stateful Rust/WASM 3D engine instance keeping all scene, physics, particle,
/// splat, shader, and software rasterizer state inside WASM linear memory.
#[wasm_bindgen]
pub struct TriaEngine {
    stage: Stage,
    camera: PerspectiveCamera,
    framebuffer: SoftwareFramebuffer,
    clear_color: [f32; 4],
    physics: PhysicsWorld,
    physics_links: Vec<(usize, NodeId)>,
    particles: Vec<ParticleSystem>,
    splat_cloud: Option<SplatCloud>,
    nodes: Vec<NodeId>,
    materials: Vec<Handle<Material>>,
    shaders: Vec<ShaderHandle>,
    frame_count: u64,
    last_draw_count: u32,
    last_triangle_count: u32,
}

#[wasm_bindgen]
impl TriaEngine {
    /// Creates a new engine with an internal `width x height` software framebuffer.
    #[wasm_bindgen(constructor)]
    pub fn new(width: u32, height: u32) -> Result<TriaEngine, JsValue> {
        let framebuffer = SoftwareFramebuffer::new(width, height)
            .ok_or_else(|| js_err("invalid viewport dimensions"))?;
        let aspect = width as f32 / height as f32;
        let camera = PerspectiveCamera::new(
            Vec3::new(0.0, 2.0, 6.0),
            Vec3::ZERO,
            Vec3::Y,
            0.9,
            aspect,
            0.1,
            250.0,
        )
        .map_err(js_err)?;

        Ok(Self {
            stage: Stage::default(),
            camera,
            framebuffer,
            clear_color: [0.008, 0.014, 0.028, 1.0],
            physics: PhysicsWorld::default(),
            physics_links: Vec::new(),
            particles: Vec::new(),
            splat_cloud: None,
            nodes: Vec::new(),
            materials: Vec::new(),
            shaders: Vec::new(),
            frame_count: 0,
            last_draw_count: 0,
            last_triangle_count: 0,
        })
    }

    /// Resizes the internal framebuffer and updates the camera aspect ratio.
    pub fn resize(&mut self, width: u32, height: u32) -> Result<(), JsValue> {
        self.framebuffer = SoftwareFramebuffer::new(width, height)
            .ok_or_else(|| js_err("invalid viewport dimensions"))?;
        self.camera
            .set_aspect(width as f32 / height as f32)
            .map_err(js_err)?;
        Ok(())
    }

    /// Current viewport width in pixels.
    #[must_use]
    pub fn width(&self) -> u32 {
        self.framebuffer.width()
    }

    /// Current viewport height in pixels.
    #[must_use]
    pub fn height(&self) -> u32 {
        self.framebuffer.height()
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
    ) -> Result<(), JsValue> {
        let aspect = self.framebuffer.width() as f32 / self.framebuffer.height() as f32;
        self.camera = PerspectiveCamera::new(
            Vec3::new(eye_x, eye_y, eye_z),
            Vec3::new(target_x, target_y, target_z),
            Vec3::Y,
            fov_y,
            aspect,
            near,
            far,
        )
        .map_err(js_err)?;
        Ok(())
    }

    /// Sets the linear RGBA background clear color.
    pub fn set_clear_color(&mut self, r: f32, g: f32, b: f32, a: f32) {
        self.clear_color = [
            r.clamp(0.0, 1.0),
            g.clamp(0.0, 1.0),
            b.clamp(0.0, 1.0),
            a.clamp(0.0, 1.0),
        ];
    }

    /// Sets elapsed scene time in seconds for animated shaders.
    pub fn set_time(&mut self, seconds: f32) {
        if seconds.is_finite() {
            self.stage.time = seconds;
        }
    }

    /// Configures the primary directional sun light.
    pub fn set_sun(&mut self, dx: f32, dy: f32, dz: f32, r: f32, g: f32, b: f32) {
        let dir = Vec3::new(dx, dy, dz)
            .try_normalize()
            .unwrap_or_else(|| Vec3::new(-0.5, 0.8, 0.46).try_normalize().unwrap());
        self.stage.lights.sun = Some(Sun {
            direction: dir,
            color: [r.max(0.0), g.max(0.0), b.max(0.0)],
        });
    }

    /// Appends a point light and returns its index.
    #[allow(clippy::too_many_arguments)]
    pub fn add_point_light(
        &mut self,
        x: f32,
        y: f32,
        z: f32,
        r: f32,
        g: f32,
        b: f32,
        intensity: f32,
        range: f32,
    ) -> u32 {
        let idx = self.stage.lights.points.len() as u32;
        self.stage.lights.points.push(PointLight {
            position: Vec3::new(x, y, z),
            color: [r.max(0.0), g.max(0.0), b.max(0.0)],
            intensity: intensity.max(0.0),
            range: range.max(0.01),
        });
        idx
    }

    /// Appends a spotlight and returns its index.
    #[allow(clippy::too_many_arguments)]
    pub fn add_spot_light(
        &mut self,
        px: f32,
        py: f32,
        pz: f32,
        dx: f32,
        dy: f32,
        dz: f32,
        r: f32,
        g: f32,
        b: f32,
        intensity: f32,
        range: f32,
        inner_angle: f32,
        outer_angle: f32,
    ) -> u32 {
        let idx = self.stage.lights.spots.len() as u32;
        self.stage.lights.spots.push(SpotLight {
            position: Vec3::new(px, py, pz),
            direction: Vec3::new(dx, dy, dz).try_normalize().unwrap_or(-Vec3::Y),
            color: [r.max(0.0), g.max(0.0), b.max(0.0)],
            intensity: intensity.max(0.0),
            range: range.max(0.01),
            inner_angle,
            outer_angle,
        });
        idx
    }

    /// Enables exponential-squared atmospheric fog.
    pub fn set_fog_exp2(&mut self, r: f32, g: f32, b: f32, density: f32) {
        self.stage.lights.fog = Fog::Exp2 {
            color: [r.max(0.0), g.max(0.0), b.max(0.0)],
            density: density.max(0.0),
        };
    }

    /// Disables atmospheric fog.
    pub fn clear_fog(&mut self) {
        self.stage.lights.fog = Fog::None;
    }

    /// Enables procedural studio Image-Based Lighting.
    pub fn enable_studio_ibl(&mut self, intensity: f32) {
        self.stage.environment = Some(IblData::procedural_studio(intensity.max(0.0)));
    }

    /// Enables Cascaded Shadow Maps.
    pub fn enable_csm(&mut self, cascade_count: u32, resolution: u32, max_distance: f32) {
        self.stage.csm = Some(CsmSettings {
            cascade_count: (cascade_count as usize).clamp(1, 4),
            resolution: resolution.max(16),
            max_distance: max_distance.max(1.0),
            ..CsmSettings::default()
        });
    }

    /// Switches between default Reinhard and cinematic (ACES + Bloom + SSAO + FXAA) post-processing.
    pub fn set_post_process_cinematic(&mut self, enabled: bool) {
        self.stage.post_process = if enabled {
            PostProcessConfig::cinematic()
        } else {
            PostProcessConfig::default()
        };
    }

    /// Registers a physical PBR material and returns its compact handle index.
    #[allow(clippy::too_many_arguments)]
    pub fn create_material(
        &mut self,
        r: f32,
        g: f32,
        b: f32,
        a: f32,
        metallic: f32,
        roughness: f32,
        clearcoat: f32,
        iridescence: f32,
    ) -> Result<u32, JsValue> {
        let mat = Material {
            base_color: [r, g, b, a],
            metallic,
            roughness,
            clearcoat,
            iridescence,
            shading_model: if clearcoat > 0.0 || iridescence > 0.0 {
                ShadingModel::Physical
            } else {
                ShadingModel::Standard
            },
            ..Default::default()
        };
        mat.validate().map_err(js_err)?;
        let h = self.stage.materials.insert(mat);
        let idx = self.materials.len() as u32;
        self.materials.push(h);
        Ok(idx)
    }

    /// Compiles a built-in `tria-shader` preset (`"hologram"`, `"marble"`, `"toon"`, `"water"`,
    /// `"dissolve"`, `"iridescent_plasma"`, `"displaced_waves"`) to WGSL and registers it on the stage.
    pub fn compile_shader_preset(&mut self, preset: &str, params: &[f32]) -> Result<u32, JsValue> {
        let mut uniform_params = [0.0_f32; 16];
        let copy_len = params.len().min(16);
        uniform_params[..copy_len].copy_from_slice(&params[..copy_len]);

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
            other => return Err(js_err(format!("unknown shader preset `{other}`"))),
        }
        .map_err(js_err)?;

        let src = custom_shader_source(preset, &compiled, uniform_params);
        let h = self.stage.register_shader(src);
        let idx = self.shaders.len() as u32;
        self.shaders.push(h);
        Ok(idx)
    }

    /// Returns the compiled WGSL text for a registered shader handle index.
    #[must_use]
    pub fn get_shader_wgsl(&self, shader_id: u32) -> Option<String> {
        let h = *self.shaders.get(shader_id as usize)?;
        self.stage.custom_shaders.get(h).map(|s| s.wgsl.clone())
    }

    /// Creates a material backed by a registered custom shader handle index.
    pub fn create_shader_material(&mut self, shader_id: u32) -> Result<u32, JsValue> {
        let h = *self
            .shaders
            .get(shader_id as usize)
            .ok_or_else(|| js_err("invalid shader_id"))?;
        let mat = Material {
            shading_model: ShadingModel::CustomShader(h),
            ..Default::default()
        };
        let mh = self.stage.materials.insert(mat);
        let idx = self.materials.len() as u32;
        self.materials.push(mh);
        Ok(idx)
    }

    /// Adds a procedural primitive mesh node to the scene and returns its compact node index.
    #[allow(clippy::too_many_arguments)]
    pub fn add_primitive(
        &mut self,
        name: &str,
        kind: &str,
        material_id: u32,
        tx: f32,
        ty: f32,
        tz: f32,
        sx: f32,
        sy: f32,
        sz: f32,
    ) -> Result<u32, JsValue> {
        let mesh = match kind {
            "box" => MeshData::cuboid(1.0, 1.0, 1.0),
            "sphere" => MeshData::uv_sphere(0.5, 24, 12),
            "plane" => MeshData::plane(2.0, 2.0),
            "cylinder" => MeshData::cylinder(0.5, 1.0, 24),
            "torus" => torus(0.7, 0.25, 16, 24),
            "cone" => cone(0.5, 1.2, 20),
            "capsule" => capsule(0.35, 0.8, 6, 12),
            "icosahedron" => icosahedron(0.6, 1),
            other => return Err(js_err(format!("unknown primitive `{other}`"))),
        }
        .map_err(js_err)?;

        let mat_h = *self
            .materials
            .get(material_id as usize)
            .ok_or_else(|| js_err("invalid material_id"))?;

        let mut node = Node::new(name);
        *node.transform_mut() =
            Transform::new(Vec3::new(tx, ty, tz), Quat::IDENTITY, Vec3::new(sx, sy, sz));
        let node_id = self.stage.scene.add_root(node).map_err(js_err)?;
        let mesh_h = self.stage.meshes.insert(mesh);
        self.stage.attach(node_id, mesh_h, mat_h).map_err(js_err)?;

        let idx = self.nodes.len() as u32;
        self.nodes.push(node_id);
        Ok(idx)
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
    ) -> Result<(), JsValue> {
        let id = *self
            .nodes
            .get(node_idx as usize)
            .ok_or_else(|| js_err("invalid node_idx"))?;
        let mut node = self
            .stage
            .scene
            .node_mut(id)
            .ok_or_else(|| js_err("missing node"))?;
        *node.transform_mut() = Transform::new(
            Vec3::new(tx, ty, tz),
            Quat::new(rw, rx, ry, rz),
            Vec3::new(sx, sy, sz),
        );
        Ok(())
    }

    /// Packed batch transform update: `ids[i]` receives column-major `Mat4` from `matrices[i*16..i*16+16]`.
    pub fn update_instances_batch(
        &mut self,
        ids: &[u32],
        matrices: &[f32],
    ) -> Result<u32, JsValue> {
        if matrices.len() != ids.len() * 16 {
            return Err(js_err("matrices length must equal ids.len() * 16"));
        }
        let mut updated = 0_u32;
        for (i, &node_idx) in ids.iter().enumerate() {
            let Some(&node_id) = self.nodes.get(node_idx as usize) else {
                continue;
            };
            let mut elems = [0.0_f32; 16];
            elems.copy_from_slice(&matrices[i * 16..(i + 1) * 16]);
            let mat = Mat4 { elements: elems };
            let trs = Transform::from_matrix(mat)
                .ok_or_else(|| js_err(format!("singular matrix for node {node_idx}")))?;
            if let Some(mut node) = self.stage.scene.node_mut(node_id) {
                *node.transform_mut() = trs;
                updated += 1;
            }
        }
        Ok(updated)
    }

    /// Adds a static horizontal ground plane at `y` to the physics world.
    pub fn add_physics_ground(&mut self, y: f32) -> u32 {
        let body = self.physics.add_body(RigidBody::static_plane(Vec3::Y, y));
        body.0 as u32
    }

    /// Binds a dynamic sphere rigid body to an existing scene node.
    pub fn add_physics_sphere(
        &mut self,
        node_idx: u32,
        radius: f32,
        mass: f32,
    ) -> Result<u32, JsValue> {
        let node_id = *self
            .nodes
            .get(node_idx as usize)
            .ok_or_else(|| js_err("invalid node_idx"))?;
        let pos = self
            .stage
            .scene
            .node(node_id)
            .ok_or_else(|| js_err("missing node"))?
            .transform()
            .translation();
        let body = self
            .physics
            .add_body(RigidBody::dynamic_sphere(pos, radius, mass));
        self.physics_links.push((body.0, node_id));
        Ok(body.0 as u32)
    }

    /// Binds a dynamic box rigid body to an existing scene node.
    pub fn add_physics_box(
        &mut self,
        node_idx: u32,
        hx: f32,
        hy: f32,
        hz: f32,
        mass: f32,
    ) -> Result<u32, JsValue> {
        let node_id = *self
            .nodes
            .get(node_idx as usize)
            .ok_or_else(|| js_err("invalid node_idx"))?;
        let pos = self
            .stage
            .scene
            .node(node_id)
            .ok_or_else(|| js_err("missing node"))?
            .transform()
            .translation();
        let body = self
            .physics
            .add_body(RigidBody::dynamic_box(pos, Vec3::new(hx, hy, hz), mass));
        self.physics_links.push((body.0, node_id));
        Ok(body.0 as u32)
    }

    /// Advances physics simulation by `dt` seconds and syncs body transforms to linked scene nodes.
    pub fn step_physics(&mut self, dt: f32) -> u32 {
        self.physics.step(dt);
        let bodies = self.physics.bodies();
        for &(body_idx, node_id) in &self.physics_links {
            if let Some(body) = bodies.get(body_idx)
                && let Some(mut node) = self.stage.scene.node_mut(node_id)
            {
                node.transform_mut().set_translation(body.position);
                node.transform_mut().set_rotation(body.rotation);
            }
        }
        bodies.len() as u32
    }

    /// Spawns a deterministic particle emitter preset (`"sparks"`, `"fire"`, `"smoke"`, `"snow"`, `"fountain"`).
    pub fn add_particle_preset(
        &mut self,
        preset: &str,
        x: f32,
        y: f32,
        z: f32,
        seed: u64,
    ) -> Result<u32, JsValue> {
        let origin = Vec3::new(x, y, z);
        let sys = match preset {
            "sparks" => particle_presets::sparks(origin, seed),
            "fire" => particle_presets::fire(origin, seed),
            "smoke" => particle_presets::smoke(origin, seed),
            "snow" => particle_presets::snow(origin, seed),
            "fountain" => particle_presets::fountain(origin, seed),
            other => return Err(js_err(format!("unknown particle preset `{other}`"))),
        };
        let idx = self.particles.len() as u32;
        self.particles.push(sys);
        Ok(idx)
    }

    /// Steps all resident particle emitters by `dt`, updates `Stage::particle_batches`,
    /// and returns total active particles across all emitters.
    pub fn step_particles_batch(&mut self, dt: f32) -> u32 {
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
        total
    }

    /// Loads packed 3D Gaussian splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`).
    pub fn load_splats_packed(&mut self, data: &[f32]) -> u32 {
        let mut splats = Vec::with_capacity(data.len() / 14);
        for c in data.as_chunks::<14>().0 {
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
        self.splat_cloud = Some(cloud);
        count
    }

    /// Projects and depth-sorts loaded Gaussian splats into `Stage::splat_batches`.
    pub fn project_splats_batch(&mut self) -> Result<u32, JsValue> {
        let Some(cloud) = &self.splat_cloud else {
            return Ok(0);
        };
        let view = self.camera.view_matrix().map_err(js_err)?;
        let proj = self.camera.projection_matrix().map_err(js_err)?;
        let projected = cloud.project_and_sort(
            view,
            proj,
            self.framebuffer.width(),
            self.framebuffer.height(),
            0.05,
        );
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
        self.stage.splat_batches.clear();
        self.stage.splat_batches.push(SplatBatch {
            splats: records,
            projected: true,
            model: Mat4::IDENTITY,
        });
        Ok(count)
    }

    fn render_internal(&mut self) -> Result<(), JsValue> {
        let view = self.camera.view_matrix().map_err(js_err)?;
        let proj = self.camera.projection_matrix().map_err(js_err)?;
        let mut frame = self
            .stage
            .extract_with_camera(view, proj, self.camera.eye(), true)
            .map_err(js_err)?;
        frame.clear = self.clear_color;
        self.last_draw_count = frame.draws.len() as u32;
        self.last_triangle_count = frame
            .draws
            .iter()
            .map(|d| d.mesh.triangle_count() as u32)
            .sum();
        self.framebuffer.render(&frame).map_err(js_err)?;
        self.frame_count += 1;
        Ok(())
    }

    /// Extracts a frame and renders it via the deterministic CPU `SoftwareFramebuffer`,
    /// returning tightly packed RGBA8 bytes (`width * height * 4`).
    pub fn render_cpu(&mut self) -> Result<Vec<u8>, JsValue> {
        self.render_internal()?;
        let mut out = Vec::with_capacity(self.framebuffer.pixels().len() * 4);
        for px in self.framebuffer.pixels() {
            out.extend_from_slice(px);
        }
        Ok(out)
    }

    /// Renders a frame and returns the WASM linear memory pointer to the internal RGBA8 pixels
    /// for zero-copy `Uint8ClampedArray` blitting.
    pub fn render_cpu_ptr(&mut self) -> Result<usize, JsValue> {
        self.render_internal()?;
        Ok(self.framebuffer.pixels().as_ptr() as usize)
    }

    /// Performs raycast picking at NDC coordinates `(ndc_x, ndc_y)` in `[-1, 1]`.
    ///
    /// Returns `[node_idx, distance, hit_x, hit_y, hit_z, u, v]` on hit, or an empty vector on miss.
    pub fn pick_ndc(&self, ndc_x: f32, ndc_y: f32) -> Result<Vec<f32>, JsValue> {
        let ray = self.camera.ray_from_ndc(ndc_x, ndc_y).map_err(js_err)?;
        let vp = self.camera.view_projection_matrix().map_err(js_err)?;
        let frame = self
            .stage
            .extract(vp, self.camera.eye(), false)
            .map_err(js_err)?;
        let Some(hit) = frame.pick(ray) else {
            return Ok(Vec::new());
        };
        let node_idx = self
            .nodes
            .iter()
            .position(|&id| id == hit.node)
            .map(|i| i as f32)
            .unwrap_or(-1.0);
        Ok(vec![
            node_idx,
            hit.distance,
            hit.position.x,
            hit.position.y,
            hit.position.z,
            hit.uv[0],
            hit.uv[1],
        ])
    }

    /// Exports the current scene state as deterministic canonical JSON via `tria::serialize`.
    pub fn export_scene_json(&self) -> Result<String, JsValue> {
        let mut doc = SceneDocument::from_stage(&self.stage, self.camera).map_err(js_err)?;
        doc.clear = self.clear_color;
        doc.to_json().map_err(js_err)
    }

    /// Replaces the current stage and camera from a canonical `tria::serialize` JSON document.
    pub fn import_scene_json(&mut self, json: &str) -> Result<u32, JsValue> {
        let doc = SceneDocument::from_json(json).map_err(js_err)?;
        let (stage, camera) = doc.into_stage().map_err(js_err)?;
        let world = stage.scene.world_nodes().map_err(js_err)?;
        self.nodes = world.iter().map(|w| w.id).collect();
        self.clear_color = doc.clear;
        self.stage = stage;
        self.camera = camera;
        self.physics = PhysicsWorld::default();
        self.physics_links.clear();
        self.materials.clear();
        self.shaders.clear();
        Ok(self.nodes.len() as u32)
    }

    /// Encodes the current framebuffer into a standards-compliant PNG byte buffer.
    pub fn export_png(&self) -> Result<Vec<u8>, JsValue> {
        let mut rgba = Vec::with_capacity(self.framebuffer.pixels().len() * 4);
        for px in self.framebuffer.pixels() {
            rgba.extend_from_slice(px);
        }
        png::encode_rgba_png(self.framebuffer.width(), self.framebuffer.height(), &rgba)
            .ok_or_else(|| js_err("failed to encode PNG"))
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
            self.framebuffer.width(),
            self.framebuffer.height(),
            self.nodes.len(),
            self.last_draw_count,
            self.last_triangle_count,
            self.physics.bodies().len(),
            active_particles,
            splat_count,
            self.shaders.len(),
        );
        s
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria::shader::{PbrSurfaceOutput, ShaderGraph, ShaderNode};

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
        engine.enable_studio_ibl(0.8);
        engine.enable_csm(4, 512, 80.0);
        engine.set_post_process_cinematic(true);
        engine.add_point_light(2.0, 3.0, 2.0, 1.0, 0.85, 0.6, 8.0, 15.0);

        let mat = engine
            .create_material(0.85, 0.35, 0.12, 1.0, 0.7, 0.25, 0.4, 0.2)
            .unwrap();
        let sphere = engine
            .add_primitive("hero_sphere", "sphere", mat, 0.0, 0.0, 0.0, 1.5, 1.5, 1.5)
            .unwrap();
        engine.add_physics_ground(-2.0);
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
        let active = engine.step_particles_batch(0.05);
        assert!(active > 0);

        let splat_data = [
            0.0_f32, 0.0, -2.0, 0.1, 0.1, 0.1, 0.0, 0.0, 0.0, 1.0, 0.9, 0.5, 0.2, 0.9,
        ];
        assert_eq!(engine.load_splats_packed(&splat_data), 1);
        assert_eq!(engine.project_splats_batch().unwrap(), 1);

        let pixels = engine.render_cpu().unwrap();
        assert_eq!(pixels.len(), 64 * 64 * 4);
        assert!(pixels.iter().any(|&b| b > 20));

        let pick = engine.pick_ndc(0.0, 0.0).unwrap();
        assert_eq!(pick.len(), 7);
        assert_eq!(pick[0] as u32, sphere);

        let png_bytes = engine.export_png().unwrap();
        assert_eq!(
            &png_bytes[0..8],
            &[0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A]
        );

        let json = engine.export_scene_json().unwrap();
        assert!(json.contains("\"hero_sphere\""));

        let bodies = engine.step_physics(1.0 / 60.0);
        assert_eq!(bodies, 2);

        let telemetry = engine.telemetry_json();
        assert!(telemetry.contains("\"frame_count\":1"));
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
