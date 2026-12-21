//! Renderer ownership, scheduling, GPU submission and diagnostics.
use std::{
    fmt,
    sync::{Arc, Mutex},
};

use tria_render::{
    CompiledGraph, Frame, FrameError, PassId, RenderGraph, RenderGraphError, RenderPass,
};
use wgpu::{Device, Queue, TextureFormat};

use crate::{
    cache::Cache,
    pipeline::{Attachments, Pipelines},
    scene::Prepared,
};

/// Device, pipeline and shadow choices fixed when a renderer is created.
#[derive(Clone, Copy, Debug)]
pub struct Options {
    /// Request a fallback adapter, for example Mesa lavapipe in a CI environment.
    pub force_fallback_adapter: bool,
    /// Color and depth sample count. Supported values are 1 and 4.
    pub sample_count: u32,
    /// Width and height of the square directional shadow texture. Zero disables shadows.
    pub shadow_size: u32,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            force_fallback_adapter: false,
            sample_count: 1,
            shadow_size: 1024,
        }
    }
}

/// Per-frame work submitted to the device. Upload counts exclude uniforms,
/// instance data and the built-in white fallback texture.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Stats {
    /// Nonempty source draws.
    pub instances: u32,
    /// Triangles submitted in the color pass, before clipping.
    pub triangles: u64,
    /// Indexed color draws after instancing.
    pub color_draws: u32,
    /// Indexed draws in the shadow pass.
    pub shadow_draws: u32,
    /// Mesh uploads this frame.
    pub mesh_uploads: u32,
    /// Texture uploads this frame.
    pub texture_uploads: u32,
    /// Live cached meshes at submission.
    pub resident_meshes: usize,
    /// Live cached textures at submission.
    pub resident_textures: usize,
}

/// Failures detected during setup, validation, presentation or native readback.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuError {
    /// No adapter satisfies the requested surface and fallback constraints.
    AdapterUnavailable,
    /// The adapter could not open a device.
    Device(wgpu::RequestDeviceError),
    /// The native window or browser canvas rejected surface creation.
    CreateSurface(wgpu::CreateSurfaceError),
    /// The surface did not expose a compatible format.
    UnsupportedSurface,
    /// Surface acquisition failed after any recovery attempt.
    Acquire(wgpu::SurfaceError),
    /// Requested sample count is unsupported.
    SampleCount(u32),
    /// Texture dimensions are zero or exceed the device limit.
    Size {
        /// Requested width.
        width: u32,
        /// Requested height.
        height: u32,
        /// Maximum width and height per axis.
        max: u32,
    },
    /// Vertex, index, instance or readback buffer exceeds the device limit.
    BufferTooLarge {
        /// Required bytes.
        size: u64,
        /// Device limit in bytes.
        max: u64,
    },
    /// An external texture did not match this renderer.
    InvalidTarget,
    /// Invalid portable frame data.
    Frame(FrameError),
    /// A frame cannot be mapped to GPU resources.
    InvalidFrame(&'static str),
    /// Render scheduling failed.
    Graph(RenderGraphError),
    /// A graphics API validation, memory or internal error was observed.
    Backend(String),
    /// A lost device requires a new renderer.
    DeviceLost(String),
    /// Native buffer mapping or allocation failed.
    Readback(String),
}

impl fmt::Display for GpuError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::AdapterUnavailable => f.write_str("no compatible WebGPU adapter"),
            Self::Device(error) => write!(f, "device request failed: {error}"),
            Self::CreateSurface(error) => write!(f, "surface creation failed: {error}"),
            Self::UnsupportedSurface => f.write_str("no compatible presentation format"),
            Self::Acquire(error) => write!(f, "frame acquisition failed: {error}"),
            Self::SampleCount(count) => write!(f, "unsupported sample count {count}"),
            Self::Size { width, height, max } => {
                write!(f, "invalid {width}×{height} texture (limit {max} per axis)")
            }
            Self::BufferTooLarge { size, max } => {
                write!(f, "buffer needs {size} bytes (limit {max})")
            }
            Self::InvalidTarget => f.write_str("incompatible color target"),
            Self::Frame(error) => error.fmt(f),
            Self::InvalidFrame(reason) => write!(f, "invalid GPU frame: {reason}"),
            Self::Graph(error) => write!(f, "invalid GPU schedule: {error:?}"),
            Self::Backend(error) => write!(f, "graphics backend error: {error}"),
            Self::DeviceLost(reason) => write!(f, "graphics device lost: {reason}"),
            Self::Readback(error) => write!(f, "GPU readback failed: {error}"),
        }
    }
}

impl std::error::Error for GpuError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Device(e) => Some(e),
            Self::CreateSurface(e) => Some(e),
            Self::Acquire(e) => Some(e),
            Self::Frame(e) => Some(e),
            _ => None,
        }
    }
}

#[derive(Default)]
struct Faults {
    lost: Option<String>,
    backend: Option<String>,
}

struct Schedule {
    compiled: CompiledGraph,
    shadow: Option<PassId>,
    forward: PassId,
    transfer: Option<PassId>,
}

impl Schedule {
    fn new(shadows: bool, display_transfer: bool) -> Result<Self, RenderGraphError> {
        let mut graph = RenderGraph::new();
        let color = graph.add_resource("color")?;
        let depth = graph.add_resource("depth")?;
        let mut forward = RenderPass::new("forward").writes(color).writes(depth);
        let shadow = if shadows {
            let map = graph.add_resource("shadow depth")?;
            forward = forward.reads(map);
            Some(graph.add_pass(RenderPass::new("directional shadow").writes(map))?)
        } else {
            None
        };
        let forward = graph.add_pass(forward)?;
        let transfer = if display_transfer {
            let output = graph.add_resource("presentation")?;
            Some(
                graph.add_pass(
                    RenderPass::new("linear to sRGB")
                        .reads(color)
                        .writes(output),
                )?,
            )
        } else {
            None
        };
        Ok(Self {
            compiled: graph.compile()?,
            shadow,
            forward,
            transfer,
        })
    }
}

/// A reusable GPU forward renderer. Keep one instance across frames to reuse
/// pipelines, mesh and texture uploads, depth and multisample attachments.
pub struct Renderer {
    device: Device,
    queue: Queue,
    adapter: wgpu::AdapterInfo,
    format: TextureFormat,
    options: Options,
    pipelines: Pipelines,
    cache: Cache,
    attachments: Option<Attachments>,
    schedule: Schedule,
    faults: Arc<Mutex<Faults>>,
    // Retain the platform roots for the complete graphics-device lifetime.
    _adapter: wgpu::Adapter,
    _instance: wgpu::Instance,
}

pub(crate) async fn request_adapter(
    instance: &wgpu::Instance,
    surface: Option<&wgpu::Surface<'_>>,
    options: Options,
) -> Result<wgpu::Adapter, GpuError> {
    if !matches!(options.sample_count, 1 | 4) {
        return Err(GpuError::SampleCount(options.sample_count));
    }
    instance
        .request_adapter(&wgpu::RequestAdapterOptions {
            power_preference: wgpu::PowerPreference::HighPerformance,
            force_fallback_adapter: options.force_fallback_adapter,
            compatible_surface: surface,
        })
        .await
        .ok_or(GpuError::AdapterUnavailable)
}

impl Renderer {
    /// Open a device for sRGB RGBA8 offscreen rendering, without a window.
    pub async fn headless(options: Options) -> Result<Self, GpuError> {
        Self::headless_with_format(options, TextureFormat::Rgba8UnormSrgb).await
    }

    /// Open a renderer targeting 8-bit RGBA or BGRA, with or without an sRGB
    /// format suffix. Plain unorm output receives an explicit sRGB transfer.
    pub async fn headless_with_format(
        options: Options,
        format: TextureFormat,
    ) -> Result<Self, GpuError> {
        if !matches!(
            format.remove_srgb_suffix(),
            TextureFormat::Rgba8Unorm | TextureFormat::Bgra8Unorm
        ) {
            return Err(GpuError::InvalidTarget);
        }
        let instance = wgpu::Instance::new(&wgpu::InstanceDescriptor::from_env_or_default());
        let adapter = request_adapter(&instance, None, options).await?;
        Self::from_adapter(instance, adapter, format, options).await
    }

    pub(crate) async fn from_adapter(
        instance: wgpu::Instance,
        adapter: wgpu::Adapter,
        format: TextureFormat,
        options: Options,
    ) -> Result<Self, GpuError> {
        let schedule =
            Schedule::new(options.shadow_size > 0, !format.is_srgb()).map_err(GpuError::Graph)?;
        for target in [
            crate::pipeline::color_format(format),
            TextureFormat::Depth32Float,
        ] {
            if !adapter
                .get_texture_format_features(target)
                .flags
                .sample_count_supported(options.sample_count)
            {
                return Err(GpuError::SampleCount(options.sample_count));
            }
        }
        let limits = wgpu::Limits::downlevel_defaults().using_resolution(adapter.limits());
        let (device, queue) = adapter
            .request_device(
                &wgpu::DeviceDescriptor {
                    label: Some("Tria device"),
                    required_limits: limits,
                    ..Default::default()
                },
                None,
            )
            .await
            .map_err(GpuError::Device)?;
        if options.shadow_size > 0 {
            check_extent(&device, options.shadow_size, options.shadow_size)?;
        }
        let faults = Arc::new(Mutex::new(Faults::default()));
        let backend = Arc::downgrade(&faults);
        device.on_uncaptured_error(Box::new(move |e| {
            if let Some(backend) = backend.upgrade()
                && let Ok(mut f) = backend.lock()
            {
                f.backend.get_or_insert_with(|| e.to_string());
            }
        }));
        // The 24.0.5 browser backend drops the promise closure immediately.
        // Native backends retain it correctly.
        #[cfg(not(target_arch = "wasm32"))]
        {
            let lost = faults.clone();
            device.set_device_lost_callback(move |reason, details| {
                if let Ok(mut f) = lost.lock() {
                    f.lost = Some(format!("{reason:?} {details}"));
                }
            });
        }
        device.push_error_scope(wgpu::ErrorFilter::Validation);
        let pipelines = Pipelines::new(&device, format, options.sample_count, options.shadow_size);
        let cache = Cache::new(&device, &queue, &pipelines.material_layout);
        if let Some(e) = device.pop_error_scope().await {
            return Err(GpuError::Backend(e.to_string()));
        }
        let renderer = Self {
            device,
            queue,
            adapter: adapter.get_info(),
            _adapter: adapter,
            _instance: instance,
            format,
            options,
            pipelines,
            cache,
            attachments: None,
            schedule,
            faults,
        };
        renderer.check_errors()?;
        Ok(renderer)
    }

    // The wgpu 24 browser device-lost callback drops its JS closure prematurely.
    // Observe the configured canvas device's promise where the API is available.
    #[cfg(target_arch = "wasm32")]
    pub(crate) fn watch_canvas(&self, context: web_sys::js_sys::Object) {
        use wasm_bindgen::{JsCast, JsValue};
        use wasm_bindgen_futures::{JsFuture, spawn_local};
        use web_sys::js_sys::{Function, Promise, Reflect};
        fn get(object: &JsValue, key: &str) -> Option<JsValue> {
            Reflect::get(object, &JsValue::from_str(key)).ok()
        }
        let lost = get(&context, "getConfiguration")
            .and_then(|method| method.dyn_into::<Function>().ok())
            .and_then(|method| method.call0(&context).ok())
            .and_then(|config| get(&config, "device"))
            .and_then(|device| get(&device, "lost"))
            .and_then(|promise| promise.dyn_into::<Promise>().ok());
        if let Some(promise) = lost {
            let state = Arc::downgrade(&self.faults);
            spawn_local(async move {
                if let Ok(info) = JsFuture::from(promise).await
                    && let Some(state) = state.upgrade()
                    && let Ok(mut state) = state.lock()
                {
                    let message = get(&info, "message")
                        .and_then(|message| message.as_string())
                        .filter(|message| !message.is_empty())
                        .unwrap_or_else(|| "browser WebGPU device unavailable".to_owned());
                    state.lost = Some(message);
                }
            });
        }
    }

    /// Device for creating textures or combining this renderer with other GPU code.
    pub fn device(&self) -> &Device {
        &self.device
    }

    /// Submission queue shared with application code.
    pub fn queue(&self) -> &Queue {
        &self.queue
    }

    /// Adapter identifying information, when exposed by the platform.
    pub fn adapter_info(&self) -> &wgpu::AdapterInfo {
        &self.adapter
    }

    /// Color view format used to create the pipelines.
    pub fn format(&self) -> TextureFormat {
        self.format
    }

    /// Graph compiled for this renderer's enabled passes.
    pub fn plan(&self) -> &CompiledGraph {
        &self.schedule.compiled
    }

    /// Release all cached mesh, texture and screen attachment resources.
    /// The next frame uploads its assets again.
    pub fn clear_cache(&mut self) {
        self.cache.clear();
        self.attachments = None;
    }

    /// Report the first asynchronous error observed so far. A lost device
    /// remains lost. Browser errors can arrive after a render call returns.
    pub fn check_errors(&self) -> Result<(), GpuError> {
        let mut faults = self
            .faults
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        if let Some(message) = &faults.lost {
            return Err(GpuError::DeviceLost(message.clone()));
        }
        if let Some(message) = faults.backend.take() {
            return Err(GpuError::Backend(message));
        }
        Ok(())
    }

    /// Submit a frame into a caller-owned 2D color texture from this device.
    /// The texture must be single-sampled, single-layer, with the format from
    /// [Self::format] and RENDER_ATTACHMENT usage. Mip zero is overwritten.
    pub fn render(&mut self, frame: &Frame, target: &wgpu::Texture) -> Result<Stats, GpuError> {
        if target.format() != self.format
            || target.sample_count() != 1
            || target.dimension() != wgpu::TextureDimension::D2
            || target.depth_or_array_layers() != 1
            || !target
                .usage()
                .contains(wgpu::TextureUsages::RENDER_ATTACHMENT)
        {
            return Err(GpuError::InvalidTarget);
        }
        let view = target.create_view(&wgpu::TextureViewDescriptor {
            mip_level_count: Some(1),
            ..Default::default()
        });
        self.draw_view(frame, &view, target.width(), target.height())
    }

    pub(crate) fn draw_view(
        &mut self,
        frame: &Frame,
        target: &wgpu::TextureView,
        width: u32,
        height: u32,
    ) -> Result<Stats, GpuError> {
        self.check_errors()?;
        check_extent(&self.device, width, height)?;
        let mut data = Prepared::new(frame, self.options.shadow_size)?;
        let pipe = &self.pipelines;
        self.cache.update(
            &self.device,
            &self.queue,
            &pipe.material_layout,
            frame,
            &data.instances,
            &mut data.stats,
        )?;
        self.queue
            .write_buffer(&pipe.uniform, 0, bytemuck::bytes_of(&data.globals));
        if self
            .attachments
            .as_ref()
            .is_some_and(|a| a.size != (width, height))
        {
            self.attachments = None;
        }
        let buffers = self.attachments.get_or_insert_with(|| {
            Attachments::new(
                &self.device,
                self.format,
                width,
                height,
                self.options.sample_count,
                pipe.transfer.as_ref(),
            )
        });
        let mut encoder = self
            .device
            .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("Tria frame encoder"),
            });
        for &id in self.schedule.compiled.order() {
            if Some(id) == self.schedule.transfer {
                let pipeline = pipe.transfer.as_ref().ok_or(GpuError::InvalidTarget)?;
                let (_, group) = buffers.linear.as_ref().ok_or(GpuError::InvalidTarget)?;
                let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                    label: Some("Tria sRGB transfer"),
                    color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                        view: target,
                        resolve_target: None,
                        ops: wgpu::Operations {
                            load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                            store: wgpu::StoreOp::Store,
                        },
                    })],
                    ..Default::default()
                });
                pass.set_pipeline(pipeline);
                pass.set_bind_group(0, group, &[]);
                pass.draw(0..3, 0..1);
                continue;
            }
            let shadow = Some(id) == self.schedule.shadow;
            if shadow && data.stats.shadow_draws == 0 {
                continue;
            }
            debug_assert!(shadow || id == self.schedule.forward);
            let target = buffers.linear.as_ref().map_or(target, |(view, _)| view);
            let msaa = buffers.msaa.as_ref();
            let color = [Some(wgpu::RenderPassColorAttachment {
                view: msaa.unwrap_or(target),
                resolve_target: msaa.map(|_| target),
                ops: wgpu::Operations {
                    load: wgpu::LoadOp::Clear(clear_color(frame.clear)),
                    store: if msaa.is_some() {
                        wgpu::StoreOp::Discard
                    } else {
                        wgpu::StoreOp::Store
                    },
                },
            })];
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some(if shadow {
                    "Tria directional shadow"
                } else {
                    "Tria forward"
                }),
                color_attachments: if shadow { &[] } else { &color },
                depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                    view: if shadow {
                        &pipe.shadow_view
                    } else {
                        &buffers.depth
                    },
                    depth_ops: Some(wgpu::Operations {
                        load: wgpu::LoadOp::Clear(1.0),
                        store: if shadow {
                            wgpu::StoreOp::Store
                        } else {
                            wgpu::StoreOp::Discard
                        },
                    }),
                    stencil_ops: None,
                }),
                timestamp_writes: None,
                occlusion_query_set: None,
            });
            pass.set_pipeline(if shadow { &pipe.shadow } else { &pipe.opaque });
            pass.set_bind_group(0, &pipe.globals, &[]);
            if !shadow {
                pass.set_bind_group(2, &pipe.shadow_group, &[]);
            }
            pass.set_vertex_buffer(1, self.cache.instances.slice(..));
            let mut blended = false;
            for batch in &data.batches {
                if batch.transparent && shadow {
                    break;
                }
                if batch.transparent && !blended {
                    pass.set_pipeline(&pipe.transparent);
                    blended = true;
                }
                let (mesh, texture) = self.cache.get(batch.key);
                pass.set_bind_group(1, texture, &[]);
                pass.set_vertex_buffer(0, mesh.vertices.slice(..));
                pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
                pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
            }
        }
        self.queue.submit([encoder.finish()]);
        self.check_errors()?;
        Ok(data.stats)
    }
}

pub(crate) fn extent(width: u32, height: u32) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}

pub(crate) fn check_extent(device: &Device, width: u32, height: u32) -> Result<(), GpuError> {
    let max = device.limits().max_texture_dimension_2d;
    if width == 0 || height == 0 || width > max || height > max {
        return Err(GpuError::Size { width, height, max });
    }
    Ok(())
}

fn clear_color([r, g, b, a]: [f32; 4]) -> wgpu::Color {
    wgpu::Color {
        r: r.into(),
        g: g.into(),
        b: b.into(),
        a: a.into(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn schedule_reflects_enabled_passes() {
        for (enabled, transfer, expected) in [
            (true, false, vec!["directional shadow", "forward"]),
            (false, false, vec!["forward"]),
            (
                true,
                true,
                vec!["directional shadow", "forward", "linear to sRGB"],
            ),
        ] {
            let schedule = Schedule::new(enabled, transfer).unwrap();
            assert_eq!(
                schedule.compiled.ordered_names().collect::<Vec<_>>(),
                expected
            );
        }
    }
}
