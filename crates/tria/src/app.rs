//! Fluent high-level scene and application builder for Tria.rs.
//!
//! Enables constructing a complete PBR scene with camera, multi-light rig,
//! Cascaded Shadow Maps, Image-Based Lighting, post-processing, meshes, and
//! compiled `tria-shader` graphs in under 25 lines of Rust.

use std::fmt;

use tria_camera::{CameraError, PerspectiveCamera};
use tria_geometry::MeshData;
use tria_math::Vec3;
use tria_render::{
    CsmSettings, DirectionalLight, Fog, Frame, FrameError, IblData, Material, PointLight,
    PostProcessConfig, SoftwareFramebuffer, SpotLight, Stage, Sun,
};
use tria_scene::{Node, NodeId, SceneError, Transform};

#[cfg(feature = "shader")]
use tria_render::{CustomShaderSource, ShadingModel};
#[cfg(feature = "shader")]
use tria_shader::{CompiledShader, PbrSurfaceOutput, ShaderError, ShaderGraph};

/// Errors produced while assembling or rendering a scene via [`SceneBuilder`].
#[derive(Clone, Debug, PartialEq)]
pub enum AppError {
    /// Camera configuration failed validation.
    Camera(CameraError),
    /// Scene graph mutation failed.
    Scene(SceneError),
    /// Frame extraction, material, or render configuration failed.
    Frame(FrameError),
    /// Custom shader graph compilation failed.
    #[cfg(feature = "shader")]
    Shader(ShaderError),
    /// Invalid output dimensions or configuration parameter.
    InvalidConfig(&'static str),
}

impl fmt::Display for AppError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Camera(e) => write!(f, "camera error: {e}"),
            Self::Scene(e) => write!(f, "scene error: {e}"),
            Self::Frame(e) => write!(f, "frame error: {e}"),
            #[cfg(feature = "shader")]
            Self::Shader(e) => write!(f, "shader error: {e}"),
            Self::InvalidConfig(msg) => write!(f, "invalid app config: {msg}"),
        }
    }
}

impl std::error::Error for AppError {}

impl From<CameraError> for AppError {
    fn from(err: CameraError) -> Self {
        Self::Camera(err)
    }
}

impl From<SceneError> for AppError {
    fn from(err: SceneError) -> Self {
        Self::Scene(err)
    }
}

impl From<FrameError> for AppError {
    fn from(err: FrameError) -> Self {
        Self::Frame(err)
    }
}

#[cfg(feature = "shader")]
impl From<ShaderError> for AppError {
    fn from(err: ShaderError) -> Self {
        Self::Shader(err)
    }
}

/// Converts a compiled [`tria_shader::CompiledShader`] into a [`tria_render::CustomShaderSource`]
/// ready for registration on a [`Stage`].
#[cfg(feature = "shader")]
#[must_use]
pub fn custom_shader_source(
    label: impl Into<String>,
    compiled: &CompiledShader,
    uniform_params: [f32; 16],
) -> CustomShaderSource {
    CustomShaderSource::new(label, compiled.wgsl.clone()).with_uniform_params(uniform_params)
}

/// Portable viewport and renderer configuration shared between CPU and GPU backends.
#[derive(Clone, Debug, PartialEq)]
pub struct AppConfig {
    /// Window or render session title.
    pub title: String,
    /// Viewport width in pixels (`> 0`).
    pub width: u32,
    /// Viewport height in pixels (`> 0`).
    pub height: u32,
    /// MSAA sample count (`1` or `4`).
    pub msaa_samples: u32,
    /// Linear RGBA clear color.
    pub clear_color: [f32; 4],
    /// Post-processing configuration (bloom, SSAO, exposure, tone map, FXAA).
    pub post_process: PostProcessConfig,
    /// Optional Cascaded Shadow Maps settings.
    pub csm: Option<CsmSettings>,
    /// Optional Image-Based Lighting sky or HDR environment.
    pub environment: Option<IblData>,
}

impl Default for AppConfig {
    fn default() -> Self {
        Self {
            title: "Tria.rs Application".to_string(),
            width: 1280,
            height: 720,
            msaa_samples: 4,
            clear_color: [0.008, 0.014, 0.028, 1.0],
            post_process: PostProcessConfig::default(),
            csm: None,
            environment: None,
        }
    }
}

impl AppConfig {
    /// Creates an application configuration with a custom title and default 1280x720 viewport.
    #[must_use]
    pub fn new(title: impl Into<String>) -> Self {
        Self {
            title: title.into(),
            ..Self::default()
        }
    }

    /// Sets viewport dimensions in pixels.
    #[must_use]
    pub const fn size(mut self, width: u32, height: u32) -> Self {
        self.width = width;
        self.height = height;
        self
    }

    /// Sets the MSAA sample count (`1` or `4`).
    #[must_use]
    pub const fn msaa(mut self, samples: u32) -> Self {
        self.msaa_samples = samples;
        self
    }

    /// Sets the linear RGBA background clear color.
    #[must_use]
    pub const fn clear(mut self, rgba: [f32; 4]) -> Self {
        self.clear_color = rgba;
        self
    }

    /// Configures post-processing parameters.
    #[must_use]
    pub const fn post_process(mut self, config: PostProcessConfig) -> Self {
        self.post_process = config;
        self
    }

    /// Enables cinematic post-processing (ACES + bloom + SSAO + FXAA).
    #[must_use]
    pub const fn cinematic(mut self) -> Self {
        self.post_process = PostProcessConfig::cinematic();
        self
    }

    /// Enables Cascaded Shadow Maps.
    #[must_use]
    pub const fn csm(mut self, settings: CsmSettings) -> Self {
        self.csm = Some(settings);
        self
    }

    /// Enables procedural studio Image-Based Lighting.
    #[must_use]
    pub fn studio_ibl(mut self, intensity: f32) -> Self {
        self.environment = Some(IblData::procedural_studio(intensity));
        self
    }

    /// Validates viewport dimensions, MSAA count, clear color, and optional sub-configs.
    pub fn validate(&self) -> Result<(), AppError> {
        if self.width == 0 || self.height == 0 {
            return Err(AppError::InvalidConfig("viewport dimensions must be > 0"));
        }
        if self.msaa_samples != 1 && self.msaa_samples != 4 {
            return Err(AppError::InvalidConfig("msaa_samples must be 1 or 4"));
        }
        if !self.clear_color.iter().all(|c| (0.0..=1.0).contains(c)) {
            return Err(AppError::InvalidConfig(
                "clear_color channels must be in [0.0, 1.0]",
            ));
        }
        self.post_process.validate()?;
        if let Some(csm) = &self.csm {
            csm.validate()?;
        }
        if let Some(env) = &self.environment {
            env.validate()?;
        }
        Ok(())
    }
}

/// Completed scene bundle produced by [`SceneBuilder::build`].
pub struct BuiltScene {
    /// Validated application and viewport configuration.
    pub config: AppConfig,
    /// Populated authoring stage containing nodes, meshes, materials, lights, and shaders.
    pub stage: Stage,
    /// Active perspective camera matching the configured viewport aspect ratio.
    pub camera: PerspectiveCamera,
    /// Node identifiers created during builder construction in insertion order.
    pub nodes: Vec<NodeId>,
}

impl BuiltScene {
    /// Extracts a validated [`Frame`] with separate `view` and `projection` matrices.
    pub fn frame(&self) -> Result<Frame, AppError> {
        let view = self.camera.view_matrix()?;
        let proj = self.camera.projection_matrix()?;
        let mut frame = self
            .stage
            .extract_with_camera(view, proj, self.camera.eye(), true)?;
        frame.clear = self.config.clear_color;
        Ok(frame)
    }

    /// Renders the current frame into a CPU [`SoftwareFramebuffer`] at the configured size.
    pub fn render_cpu(&self) -> Result<SoftwareFramebuffer, AppError> {
        let frame = self.frame()?;
        let mut fb = SoftwareFramebuffer::new(self.config.width, self.config.height)
            .ok_or(FrameError::Size)?;
        fb.render(&frame)?;
        Ok(fb)
    }
}

/// Ergonomic fluent builder for assembling a complete Tria.rs PBR scene.
pub struct SceneBuilder {
    config: AppConfig,
    stage: Stage,
    eye: Vec3,
    target: Vec3,
    up: Vec3,
    fov_y: f32,
    near: f32,
    far: f32,
    nodes: Vec<NodeId>,
    error: Option<AppError>,
}

impl Default for SceneBuilder {
    fn default() -> Self {
        Self::new()
    }
}

impl SceneBuilder {
    /// Starts a new scene builder with default 1280x720 configuration and a camera at `(0, 2, 6)`.
    #[must_use]
    pub fn new() -> Self {
        Self::with_config(AppConfig::default())
    }

    /// Starts a new scene builder from an explicit [`AppConfig`].
    #[must_use]
    pub fn with_config(config: AppConfig) -> Self {
        let mut stage = Stage::default();
        stage.post_process = config.post_process;
        stage.csm = config.csm;
        stage.environment = config.environment.clone();
        Self {
            config,
            stage,
            eye: Vec3::new(0.0, 2.0, 6.0),
            target: Vec3::ZERO,
            up: Vec3::Y,
            fov_y: 0.9,
            near: 0.1,
            far: 200.0,
            nodes: Vec::new(),
            error: None,
        }
    }

    /// Sets the application title.
    #[must_use]
    pub fn title(mut self, title: impl Into<String>) -> Self {
        self.config.title = title.into();
        self
    }

    /// Sets the target viewport dimensions in pixels.
    #[must_use]
    pub const fn size(mut self, width: u32, height: u32) -> Self {
        self.config.width = width;
        self.config.height = height;
        self
    }

    /// Sets the linear RGBA clear color.
    #[must_use]
    pub const fn clear(mut self, rgba: [f32; 4]) -> Self {
        self.config.clear_color = rgba;
        self
    }

    /// Positions the perspective camera looking from `eye` toward `target`.
    #[must_use]
    pub const fn camera(mut self, eye: Vec3, target: Vec3) -> Self {
        self.eye = eye;
        self.target = target;
        self
    }

    /// Configures camera field-of-view (radians) and clip planes.
    #[must_use]
    pub const fn camera_lens(mut self, fov_y: f32, near: f32, far: f32) -> Self {
        self.fov_y = fov_y;
        self.near = near;
        self.far = far;
        self
    }

    /// Sets the primary directional sun light.
    #[must_use]
    pub fn sun(mut self, direction: Vec3, color: [f32; 3]) -> Self {
        self.stage.lights.sun = Some(Sun { direction, color });
        self
    }

    /// Adds another directional light, without shadows. `direction` points from surfaces
    /// towards it, as that of the sun.
    #[must_use]
    pub fn directional_light(mut self, direction: Vec3, color: [f32; 3], intensity: f32) -> Self {
        self.stage.lights.directionals.push(DirectionalLight {
            direction,
            color,
            intensity,
        });
        self
    }

    /// Adds a dynamic point light to the scene's [`tria_render::LightingRig`].
    #[must_use]
    pub fn point_light(
        mut self,
        position: Vec3,
        color: [f32; 3],
        intensity: f32,
        range: f32,
    ) -> Self {
        self.stage.lights.points.push(PointLight {
            position,
            color,
            intensity,
            range,
        });
        self
    }

    /// Adds a focused spotlight to the scene's [`tria_render::LightingRig`].
    #[must_use]
    #[allow(clippy::too_many_arguments)]
    pub fn spot_light(
        mut self,
        position: Vec3,
        direction: Vec3,
        color: [f32; 3],
        intensity: f32,
        range: f32,
        inner_angle: f32,
        outer_angle: f32,
    ) -> Self {
        self.stage.lights.spots.push(SpotLight {
            position,
            direction,
            color,
            intensity,
            range,
            inner_angle,
            outer_angle,
        });
        self
    }

    /// Configures atmospheric fog.
    #[must_use]
    pub const fn fog(mut self, fog: Fog) -> Self {
        self.stage.lights.fog = fog;
        self
    }

    /// Enables procedural studio IBL at the specified intensity.
    #[must_use]
    pub fn studio_ibl(mut self, intensity: f32) -> Self {
        let ibl = IblData::procedural_studio(intensity);
        self.stage.environment = Some(ibl.clone());
        self.config.environment = Some(ibl);
        self
    }

    /// Sets an explicit [`IblData`] environment map.
    #[must_use]
    pub fn environment(mut self, ibl: IblData) -> Self {
        self.stage.environment = Some(ibl.clone());
        self.config.environment = Some(ibl);
        self
    }

    /// Enables Cascaded Shadow Maps.
    #[must_use]
    pub const fn csm(mut self, settings: CsmSettings) -> Self {
        self.stage.csm = Some(settings);
        self.config.csm = Some(settings);
        self
    }

    /// Sets post-processing configuration.
    #[must_use]
    pub const fn post_process(mut self, config: PostProcessConfig) -> Self {
        self.stage.post_process = config;
        self.config.post_process = config;
        self
    }

    /// Enables cinematic post-processing (ACES + bloom + SSAO + FXAA).
    #[must_use]
    pub const fn cinematic(self) -> Self {
        self.post_process(PostProcessConfig::cinematic())
    }

    /// Sets the scene elapsed time in seconds.
    #[must_use]
    pub const fn time(mut self, seconds: f32) -> Self {
        self.stage.time = seconds;
        self
    }

    /// Adds a mesh node with material and local transform, returning its [`NodeId`].
    pub fn add_mesh(
        &mut self,
        name: impl Into<String>,
        mesh: MeshData,
        material: Material,
        transform: Transform,
    ) -> Result<NodeId, AppError> {
        material.validate()?;
        let mut node = Node::new(name);
        *node.transform_mut() = transform;
        let id = self.stage.scene.add_root(node)?;
        let mesh_h = self.stage.meshes.insert(mesh);
        let mat_h = self.stage.materials.insert(material);
        self.stage.attach(id, mesh_h, mat_h)?;
        self.nodes.push(id);
        Ok(id)
    }

    /// Extrudes 3D typography from OpenType/TrueType font bytes via `tria_text` and adds it to the stage.
    #[cfg(feature = "text")]
    pub fn add_extruded_text(
        &mut self,
        name: impl Into<String>,
        font_bytes: &[u8],
        text: &str,
        options: tria_text::TextOptions,
        material: Material,
        transform: Transform,
    ) -> Result<NodeId, AppError> {
        let mesh = tria_text::extrude_text(font_bytes, text, options)
            .map_err(|_| AppError::InvalidConfig("failed to extrude 3D text geometry"))?;
        self.add_mesh(name, mesh, material, transform)
    }

    /// Fluent variant of [`Self::add_mesh`]; defers any validation error to [`Self::build`].
    #[must_use]
    pub fn with_mesh(
        mut self,
        name: impl Into<String>,
        mesh: MeshData,
        material: Material,
        transform: Transform,
    ) -> Self {
        if self.error.is_none()
            && let Err(e) = self.add_mesh(name, mesh, material, transform)
        {
            self.error = Some(e);
        }
        self
    }

    /// Compiles a `tria-shader` [`ShaderGraph`], registers the resulting [`CustomShaderSource`]
    /// on the stage, and attaches a custom-shaded mesh node.
    #[cfg(feature = "shader")]
    #[must_use]
    pub fn with_shader_mesh(
        mut self,
        name: impl Into<String>,
        mesh: MeshData,
        graph: &ShaderGraph,
        output: PbrSurfaceOutput,
        uniform_params: [f32; 16],
        transform: Transform,
    ) -> Self {
        if self.error.is_none() {
            let label = name.into();
            match graph.compile_wgsl(output) {
                Ok(compiled) => {
                    let source = custom_shader_source(label.clone(), &compiled, uniform_params);
                    let handle = self.stage.register_shader(source);
                    let material = Material {
                        shading_model: ShadingModel::CustomShader(handle),
                        ..Default::default()
                    };
                    if let Err(e) = self.add_mesh(label, mesh, material, transform) {
                        self.error = Some(e);
                    }
                }
                Err(e) => self.error = Some(AppError::Shader(e)),
            }
        }
        self
    }

    /// Finalizes and validates the configuration, camera, and stage.
    pub fn build(self) -> Result<BuiltScene, AppError> {
        if let Some(err) = self.error {
            return Err(err);
        }
        self.config.validate()?;
        let aspect = self.config.width as f32 / self.config.height as f32;
        let camera = PerspectiveCamera::new(
            self.eye,
            self.target,
            self.up,
            self.fov_y,
            aspect,
            self.near,
            self.far,
        )?;
        Ok(BuiltScene {
            config: self.config,
            stage: self.stage,
            camera,
            nodes: self.nodes,
        })
    }
}

/// Portable per-frame player input state for [`GameLoop`] implementations.
///
/// Works identically across native windows (`winit`), browser events (`wasm-bindgen`),
/// and deterministic scripted soak tests.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct InputState {
    /// Planar movement axis `[right, forward]` in `[-1.0, 1.0]`.
    pub move_axis: [f32; 2],
    /// Relative pointer/camera look delta `[dx, dy]` accumulated since the last tick.
    pub look_delta: [f32; 2],
    /// Edge-triggered jump or boost button state.
    pub jump_pressed: bool,
    /// Edge-triggered respawn / reset button state.
    pub reset_pressed: bool,
    /// Edge-triggered secondary action button state.
    pub action_pressed: bool,
}

impl InputState {
    /// Returns `[right, forward]` clamped to the unit disk so diagonal movement
    /// never exceeds unit magnitude.
    #[must_use]
    pub fn normalized_move(&self) -> [f32; 2] {
        let x = if self.move_axis[0].is_finite() {
            self.move_axis[0].clamp(-1.0, 1.0)
        } else {
            0.0
        };
        let y = if self.move_axis[1].is_finite() {
            self.move_axis[1].clamp(-1.0, 1.0)
        } else {
            0.0
        };
        let len_sq = x * x + y * y;
        if len_sq > 1.0 {
            let inv = len_sq.sqrt().recip();
            [x * inv, y * inv]
        } else {
            [x, y]
        }
    }

    /// Clears transient per-frame pointer deltas and one-shot button flags.
    pub fn clear_edges(&mut self) {
        self.look_delta = [0.0, 0.0];
        self.jump_pressed = false;
        self.reset_pressed = false;
        self.action_pressed = false;
    }
}

/// Fixed-timestep game-loop contract decoupled from platform event loops and GPU backends.
pub trait GameLoop {
    /// Advances deterministic simulation state by a constant `fixed_dt` seconds.
    fn fixed_update(&mut self, fixed_dt: f32, input: &InputState);

    /// Extracts an owned [`Frame`] for the current viewport dimensions using
    /// sub-step interpolation factor `alpha` in `[0.0, 1.0]`.
    fn render(&mut self, alpha: f32, width: u32, height: u32) -> Result<Frame, AppError>;
}

/// Deterministic fixed-timestep accumulator driver with spiral-of-death clamping.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LoopRunner {
    fixed_dt: f32,
    max_frame_dt: f32,
    max_substeps: usize,
    accumulator: f32,
    elapsed: f64,
    tick_count: u64,
}

impl Default for LoopRunner {
    fn default() -> Self {
        Self::new(1.0 / 60.0)
    }
}

impl LoopRunner {
    /// Creates a runner targeting `fixed_dt` seconds per simulation substep.
    #[must_use]
    pub fn new(fixed_dt: f32) -> Self {
        let dt = if fixed_dt.is_finite() && fixed_dt > 1e-5 {
            fixed_dt
        } else {
            1.0 / 60.0
        };
        Self {
            fixed_dt: dt,
            max_frame_dt: 0.1,
            max_substeps: 8,
            accumulator: 0.0,
            elapsed: 0.0,
            tick_count: 0,
        }
    }

    /// Configures the maximum wall-clock frame delta accepted per step and maximum substeps.
    #[must_use]
    pub fn with_clamps(mut self, max_frame_dt: f32, max_substeps: usize) -> Self {
        if max_frame_dt.is_finite() && max_frame_dt > 0.0 {
            self.max_frame_dt = max_frame_dt;
        }
        self.max_substeps = max_substeps.max(1);
        self
    }

    /// Configured fixed simulation timestep in seconds.
    #[must_use]
    pub const fn fixed_dt(&self) -> f32 {
        self.fixed_dt
    }

    /// Total simulated time accumulated across all completed fixed updates.
    #[must_use]
    pub const fn elapsed_seconds(&self) -> f64 {
        self.elapsed
    }

    /// Total number of [`GameLoop::fixed_update`] ticks executed.
    #[must_use]
    pub const fn tick_count(&self) -> u64 {
        self.tick_count
    }

    /// Advances `game` by `frame_dt` wall-clock seconds and extracts the rendered [`Frame`].
    ///
    /// Returns `(frame, substeps_executed)`. Non-finite or negative `frame_dt` values are
    /// safely clamped to `0.0`.
    pub fn step_frame<G: GameLoop>(
        &mut self,
        game: &mut G,
        frame_dt: f32,
        input: &InputState,
        width: u32,
        height: u32,
    ) -> Result<(Frame, usize), AppError> {
        let clamped_dt = if frame_dt.is_finite() && frame_dt > 0.0 {
            frame_dt.min(self.max_frame_dt)
        } else {
            0.0
        };
        self.accumulator += clamped_dt;
        let mut steps = 0usize;
        while self.accumulator + 1e-7 >= self.fixed_dt && steps < self.max_substeps {
            game.fixed_update(self.fixed_dt, input);
            self.accumulator = (self.accumulator - self.fixed_dt).max(0.0);
            self.elapsed += f64::from(self.fixed_dt);
            self.tick_count += 1;
            steps += 1;
        }
        if steps == self.max_substeps && self.accumulator > self.fixed_dt {
            // Spiral-of-death guard: discard residual backlog after hitting substep cap.
            self.accumulator = 0.0;
        }
        let alpha = (self.accumulator / self.fixed_dt).clamp(0.0, 1.0);
        let frame = game.render(alpha, width, height)?;
        Ok((frame, steps))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_math::Quat;

    #[test]
    fn builds_full_pbr_scene_in_under_25_lines_and_renders_cpu() {
        let scene = SceneBuilder::new()
            .title("Copper Studio")
            .size(96, 64)
            .camera(Vec3::new(0.0, 1.5, 4.5), Vec3::ZERO)
            .sun(Vec3::new(-0.4, 0.85, 0.35), [4.0, 3.8, 3.5])
            .point_light(Vec3::new(2.0, 2.0, 2.0), [1.0, 0.7, 0.4], 8.0, 12.0)
            .studio_ibl(0.8)
            .csm(CsmSettings::default())
            .cinematic()
            .with_mesh(
                "sphere",
                MeshData::uv_sphere(1.0, 24, 12).unwrap(),
                Material {
                    base_color: [0.85, 0.35, 0.12, 1.0],
                    metallic: 0.8,
                    roughness: 0.25,
                    ..Default::default()
                },
                Transform::new(Vec3::ZERO, Quat::IDENTITY, Vec3::ONE),
            )
            .build()
            .unwrap();

        let frame = scene.frame().unwrap();
        assert_eq!(frame.draws.len(), 1);
        assert!(frame.csm.is_some());
        assert!(frame.environment.is_some());
        assert!(frame.post_process.bloom_enabled);

        let fb = scene.render_cpu().unwrap();
        assert!(fb.depth().iter().any(|&d| d < 1.0));
    }

    #[cfg(feature = "shader")]
    #[test]
    fn attaches_compiled_shader_graph_material() {
        let (graph, out) = tria_shader::presets::iridescent_plasma();
        let scene = SceneBuilder::new()
            .size(64, 64)
            .with_shader_mesh(
                "plasma_orb",
                MeshData::uv_sphere(1.0, 16, 10).unwrap(),
                &graph,
                out,
                [
                    1.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                ],
                Transform::IDENTITY,
            )
            .build()
            .unwrap();
        let frame = scene.frame().unwrap();
        assert_eq!(frame.custom_shaders.len(), 1);
        let shader = frame.custom_shaders.values().next().unwrap();
        assert_eq!(shader.uniform_params[0], 1.25);
        assert!(shader.wgsl.contains("tria_voronoi2"));
    }

    #[test]
    fn loop_runner_enforces_fixed_timestep_and_spiral_clamp() {
        struct CounterGame {
            ticks: u32,
            last_alpha: f32,
        }
        impl GameLoop for CounterGame {
            fn fixed_update(&mut self, _fixed_dt: f32, input: &InputState) {
                let m = input.normalized_move();
                assert!(m[0] * m[0] + m[1] * m[1] <= 1.0001);
                self.ticks += 1;
            }
            fn render(&mut self, alpha: f32, _w: u32, _h: u32) -> Result<Frame, AppError> {
                self.last_alpha = alpha;
                Ok(Frame::new(tria_math::Mat4::IDENTITY, Vec3::Z * 3.0))
            }
        }
        let mut runner = LoopRunner::new(1.0 / 60.0).with_clamps(0.05, 4);
        let mut game = CounterGame {
            ticks: 0,
            last_alpha: -1.0,
        };
        let input = InputState {
            move_axis: [1.0, 1.0],
            jump_pressed: true,
            ..Default::default()
        };
        // Huge 5-second hitch must be clamped to max_frame_dt=0.05 (3 ticks at 60Hz).
        let (_frame, steps) = runner.step_frame(&mut game, 5.0, &input, 64, 64).unwrap();
        assert_eq!(steps, 3);
        assert_eq!(game.ticks, 3);
        assert_eq!(runner.tick_count(), 3);
        assert!((0.0..=1.0).contains(&game.last_alpha));
    }
}
