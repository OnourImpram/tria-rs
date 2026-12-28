//! Surface negotiation, resize, acquisition and recovery.
use tria_render::Frame;
use wgpu::{SurfaceError, TextureFormat};

#[cfg(target_arch = "wasm32")]
use crate::gpu::Target;
use crate::{
    GpuError, Options, Renderer, Stats,
    gpu::{check_extent, request_adapter},
};

/// A GPU renderer attached to a native window or browser canvas.
///
/// Pass an owned Arc of a winit window for a presenter with static lifetime.
/// On the web, pass wgpu::SurfaceTarget::Canvas with an HTML canvas element.
pub struct Presenter<'window> {
    surface: wgpu::Surface<'window>,
    config: wgpu::SurfaceConfiguration,
    renderer: Renderer,
    suspended: bool,
    #[cfg(target_arch = "wasm32")]
    pending_context: Option<web_sys::js_sys::Object>,
}

impl<'window> Presenter<'window> {
    /// Create a compatible device and FIFO surface using the default backend set.
    /// Zero-size windows start suspended.
    pub async fn new(
        target: impl Into<wgpu::SurfaceTarget<'window>>,
        width: u32,
        height: u32,
        options: Options,
    ) -> Result<Self, GpuError> {
        Self::new_with_backends(
            target,
            width,
            height,
            options,
            wgpu::InstanceDescriptor::from_env_or_default().backends,
        )
        .await
    }

    /// Create a compatible device and FIFO surface constrained to specific `wgpu::Backends`.
    ///
    /// On the web a canvas keeps its first context type for good. WebGPU therefore opens the
    /// device and compiles the pipelines before it touches the canvas, so after an error up to
    /// that point the same canvas still works with `GL` (WebGL2). With both backends given,
    /// WebGL2 is used if the browser has no WebGPU adapter.
    pub async fn new_with_backends(
        target: impl Into<wgpu::SurfaceTarget<'window>>,
        width: u32,
        height: u32,
        options: Options,
        backends: wgpu::Backends,
    ) -> Result<Self, GpuError> {
        let mut desc = wgpu::InstanceDescriptor::from_env_or_default();
        desc.backends = backends;
        let target = target.into();
        #[cfg(target_arch = "wasm32")]
        if backends.contains(wgpu::Backends::BROWSER_WEBGPU) {
            if wgpu::util::is_browser_webgpu_supported().await {
                let instance = wgpu::Instance::new(&desc);
                return Self::new_webgpu(instance, target, width, height, options).await;
            }
            desc.backends.remove(wgpu::Backends::BROWSER_WEBGPU);
            if desc.backends.is_empty() {
                return Err(GpuError::AdapterUnavailable);
            }
        }
        let instance = wgpu::Instance::new(&desc);
        let surface = instance
            .create_surface(target)
            .map_err(GpuError::CreateSurface)?;
        let adapter = request_adapter(&instance, Some(&surface), options).await?;
        let mut config = surface
            .get_default_config(&adapter, width.max(1), height.max(1))
            .ok_or(GpuError::UnsupportedSurface)?;
        let caps = surface.get_capabilities(&adapter);
        config.present_mode = wgpu::PresentMode::Fifo;
        // Prefer a native sRGB target. A WebGL canvas has none: for an sRGB surface wgpu draws the
        // whole picture once more to encode it, which the last pass of the renderer can do itself.
        let native = !cfg!(target_arch = "wasm32");
        if let Some(&format) = caps.formats.iter().find(|f| f.is_srgb() == native) {
            config.format = format;
        }
        if !matches!(
            config.format.remove_srgb_suffix(),
            TextureFormat::Rgba8Unorm | TextureFormat::Bgra8Unorm
        ) {
            return Err(GpuError::UnsupportedSurface);
        }
        let mut renderer =
            Renderer::from_adapter(instance, adapter, config.format, options).await?;
        renderer.target_shows_directly = config.format.is_srgb();
        let mut presenter = Self {
            surface,
            config,
            renderer,
            suspended: true,
            #[cfg(target_arch = "wasm32")]
            pending_context: None,
        };
        presenter.resize(width, height)?;
        Ok(presenter)
    }

    /// Everything that can fail comes before `getContext`, see [`Self::new_with_backends`].
    #[cfg(target_arch = "wasm32")]
    async fn new_webgpu(
        instance: wgpu::Instance,
        target: wgpu::SurfaceTarget<'window>,
        width: u32,
        height: u32,
        options: Options,
    ) -> Result<Self, GpuError> {
        let adapter = request_adapter(&instance, None, options).await?;
        // A canvas takes both formats on every device. A wrong guess costs a copy, not an error.
        let format = preferred_canvas_format().unwrap_or(TextureFormat::Bgra8Unorm);
        let mut renderer =
            Renderer::from_adapter(instance.clone(), adapter.clone(), format, options).await?;
        check_extent(renderer.device(), width.max(1), height.max(1))?;
        let pending_context = match &target {
            wgpu::SurfaceTarget::Canvas(canvas) => canvas.get_context("webgpu").ok().flatten(),
            wgpu::SurfaceTarget::OffscreenCanvas(canvas) => {
                canvas.get_context("webgpu").ok().flatten()
            }
            _ => None,
        };
        let surface = instance
            .create_surface(target)
            .map_err(GpuError::CreateSurface)?;
        let mut config = surface
            .get_default_config(&adapter, width.max(1), height.max(1))
            .ok_or(GpuError::UnsupportedSurface)?;
        config.present_mode = wgpu::PresentMode::Fifo;
        config.format = format;
        // No page shows through: `Target::last_pass()` leaves the opacity at one. With `Opaque`
        // Chromium draws over the canvas once more to make sure of that, about half a millisecond
        // of each frame on an NVIDIA card.
        config.alpha_mode = wgpu::CompositeAlphaMode::PreMultiplied;
        config.view_formats = vec![format.add_srgb_suffix()];
        renderer.target_shows_directly = true;
        let mut presenter = Self {
            surface,
            config,
            renderer,
            suspended: true,
            pending_context,
        };
        presenter.resize(width, height)?;
        Ok(presenter)
    }

    /// Reconfigure after a physical-pixel resize. Zero dimensions suspend presentation.
    pub fn resize(&mut self, width: u32, height: u32) -> Result<(), GpuError> {
        if width == 0 || height == 0 {
            self.suspended = true;
            return Ok(());
        }
        if !self.suspended && self.config.width == width && self.config.height == height {
            return Ok(());
        }
        check_extent(self.renderer.device(), width, height)?;
        // Only the first actual WebGPU configuration needs a device-loss
        // observer. A staged zero-size replacement returns above, before any
        // configuration or context-method changes can affect the current owner.
        #[cfg(target_arch = "wasm32")]
        let observation = self
            .pending_context
            .as_ref()
            .filter(|context| !canvas_loss::has_configuration_getter(context))
            .map(canvas_loss::ConfigureObservation::install)
            .transpose()?;
        self.config.width = width;
        self.config.height = height;
        self.surface.configure(self.renderer.device(), &self.config);
        #[cfg(target_arch = "wasm32")]
        if let Some(context) = self.pending_context.as_ref() {
            if let Some(observation) = observation {
                self.renderer.watch_webgpu_loss(observation.finish()?);
            } else {
                self.renderer.watch_canvas(context)?;
            }
            self.pending_context = None;
        }
        self.renderer.check_errors()?;
        self.suspended = false;
        Ok(())
    }

    /// Underlying renderer for device information and submission diagnostics.
    pub fn renderer(&self) -> &Renderer {
        &self.renderer
    }

    /// The renderer, to change how it works between two frames.
    pub fn renderer_mut(&mut self) -> &mut Renderer {
        &mut self.renderer
    }

    /// Draw the next frames with their first row at the bottom, for a target that counts its rows
    /// that way, such as the framebuffer of a WebGL canvas.
    pub fn set_upside_down(&mut self, upside_down: bool) {
        self.renderer.target_upside_down = upside_down;
    }

    /// Acquire, submit and present. A timeout or minimized window skips the frame.
    /// Lost and outdated surfaces are reconfigured and retried once.
    pub fn render(&mut self, frame: &Frame) -> Result<Option<Stats>, GpuError> {
        self.render_with_temporal_history(frame, true)
    }

    /// Internal bridge for the browser engine owner: do not sample the prior
    /// temporal textures for this submission when it belongs to another engine.
    /// Skipped or rejected portable frames do not eagerly discard valid history.
    #[doc(hidden)]
    pub fn render_with_temporal_history(
        &mut self,
        frame: &Frame,
        reuse_previous_history: bool,
    ) -> Result<Option<Stats>, GpuError> {
        self.renderer.check_errors()?;
        if self.suspended {
            return Ok(None);
        }
        // The canvas of a browser is there whenever it is asked for, so the scene does not wait
        // for it. Another surface can say that there is no picture now, before anything is drawn.
        #[cfg(target_arch = "wasm32")]
        if self.renderer.adapter_info().backend == wgpu::Backend::BrowserWebGpu {
            let device = self.renderer.device().clone();
            let mut image = None;
            let mut ask = |format| {
                let next = next_image(&self.surface, &device, &self.config);
                let next = next.map_err(GpuError::Acquire)?;
                Ok(target_view(&image.insert(next).texture, format))
            };
            let drawn = self.renderer.draw_target(
                frame,
                Target::Late(&mut ask),
                self.config.width,
                self.config.height,
                reuse_previous_history,
            );
            let stats = match drawn {
                Err(GpuError::Acquire(SurfaceError::Timeout)) => return Ok(None),
                other => other?,
            };
            if let Some(image) = image {
                let suboptimal = image.suboptimal;
                image.present();
                if suboptimal {
                    self.surface.configure(self.renderer.device(), &self.config);
                }
            }
            return Ok(Some(stats));
        }
        let image = match next_image(&self.surface, self.renderer.device(), &self.config) {
            Ok(image) => image,
            Err(SurfaceError::Timeout) => return Ok(None),
            Err(other) => return Err(GpuError::Acquire(other)),
        };
        let view = target_view(&image.texture, self.renderer.format());
        let stats = self.renderer.draw_view(
            frame,
            &view,
            self.config.width,
            self.config.height,
            reuse_previous_history,
        )?;
        let suboptimal = image.suboptimal;
        image.present();
        if suboptimal {
            self.surface.configure(self.renderer.device(), &self.config);
        }
        Ok(Some(stats))
    }
}

/// A surface that is lost or has another size by now is configured again and asked once more.
fn next_image(
    surface: &wgpu::Surface<'_>,
    device: &wgpu::Device,
    config: &wgpu::SurfaceConfiguration,
) -> Result<wgpu::SurfaceTexture, SurfaceError> {
    match surface.get_current_texture() {
        Err(SurfaceError::Outdated | SurfaceError::Lost) => {
            surface.configure(device, config);
            surface.get_current_texture()
        }
        other => other,
    }
}

fn target_view(texture: &wgpu::Texture, format: TextureFormat) -> wgpu::TextureView {
    texture.create_view(&wgpu::TextureViewDescriptor {
        format: Some(format),
        ..Default::default()
    })
}

/// `navigator.gpu.getPreferredCanvasFormat()`, on a page or in a worker.
#[cfg(target_arch = "wasm32")]
fn preferred_canvas_format() -> Option<TextureFormat> {
    use wasm_bindgen::{JsCast, JsValue};
    use web_sys::js_sys::{Function, Reflect, global};
    let get = |object: &JsValue, key: &str| Reflect::get(object, &JsValue::from_str(key)).ok();
    let gpu = get(&get(&global(), "navigator")?, "gpu")?;
    let ask = get(&gpu, "getPreferredCanvasFormat")?
        .dyn_into::<Function>()
        .ok()?;
    match ask.call0(&gpu).ok()?.as_string()?.as_str() {
        "rgba8unorm" => Some(TextureFormat::Rgba8Unorm),
        "bgra8unorm" => Some(TextureFormat::Bgra8Unorm),
        _ => None,
    }
}

/// Some WebGPU canvases do not expose `getConfiguration()`. wgpu 24 does not
/// expose its native WebGPU device handle and its browser loss callback does
/// not retain the JS closure. Observe the configuration we actually pass to
/// the native context instead, without touching a prototype or another canvas.
#[cfg(target_arch = "wasm32")]
mod canvas_loss {
    use std::{
        cell::{Cell, RefCell},
        rc::Rc,
    };
    use wasm_bindgen::{JsCast, JsValue, closure::Closure};
    use web_sys::js_sys::{Function, Object, Promise, Reflect};

    use crate::{GpuError, gpu::webgpu_loss_promise};

    fn error(reason: &str) -> GpuError {
        GpuError::Backend(format!("could not observe WebGPU device loss: {reason}"))
    }

    pub fn has_configuration_getter(context: &Object) -> bool {
        Reflect::get(context, &JsValue::from_str("getConfiguration"))
            .is_ok_and(|method| method.is_function())
    }

    fn restore_method(context: &Object, previous: &JsValue) -> bool {
        let key = JsValue::from_str("configure");
        if previous.is_undefined() {
            Reflect::delete_property(context, &key).unwrap_or(false)
        } else if let Some(descriptor) = previous.dyn_ref::<Object>() {
            Reflect::define_property(context, &key, descriptor).unwrap_or(false)
        } else {
            false
        }
    }

    type ConfigureCallback = Closure<dyn FnMut(JsValue) -> Result<JsValue, JsValue>>;

    /// A one-call observer installed on the actual context instance. Its
    /// callback removes itself BEFORE delegating to the original native
    /// method, including when that method throws. The guard also restores the
    /// descriptor if configure never enters the wrapper.
    pub(super) struct ConfigureObservation {
        context: Object,
        previous: JsValue,
        restored: Rc<Cell<bool>>,
        active: Rc<Cell<bool>>,
        loss: Rc<RefCell<Option<Promise>>>,
        callback: Option<ConfigureCallback>,
    }

    impl ConfigureObservation {
        pub fn install(context: &Object) -> Result<Self, GpuError> {
            let key = JsValue::from_str("configure");
            let original = Reflect::get(context, &key)
                .ok()
                .and_then(|method| method.dyn_into::<Function>().ok())
                .ok_or_else(|| error("canvas configure method is unavailable"))?;
            let previous = Reflect::get_own_property_descriptor(context, &key)
                .map_err(|_| error("cannot read canvas configure descriptor"))?;
            let restored = Rc::new(Cell::new(false));
            let active = Rc::new(Cell::new(true));
            let loss = Rc::new(RefCell::new(None));
            let callback: ConfigureCallback = {
                let context = context.clone();
                let previous = previous.clone();
                let restored = restored.clone();
                let active = active.clone();
                let loss = loss.clone();
                Closure::wrap(Box::new(
                    move |config: JsValue| -> Result<JsValue, JsValue> {
                        let observing = active.replace(false);
                        // A synchronous native configure call can throw; restore
                        // the original method before entering it, not afterward.
                        if observing && !restored.get() {
                            restored.set(restore_method(&context, &previous));
                        }
                        let result = original.call1(&context, &config)?;
                        if observing {
                            *loss.borrow_mut() = webgpu_loss_promise(&config);
                        }
                        Ok(result)
                    },
                ))
            };
            let replacement = Object::new();
            let set = |name: &str, value: &JsValue| {
                Reflect::set(&replacement, &JsValue::from_str(name), value).unwrap_or(false)
            };
            if !set("value", callback.as_ref()) {
                return Err(error("cannot build canvas configure observer"));
            }
            if previous.is_undefined()
                && (!set("configurable", &JsValue::TRUE) || !set("writable", &JsValue::TRUE))
            {
                return Err(error("cannot build temporary configure descriptor"));
            }
            // For a pre-existing own method, unspecified descriptor flags are
            // preserved. A non-writable, non-configurable method or a context
            // that cannot accept the property fails explicitly before configure.
            if !Reflect::define_property(context, &key, &replacement).unwrap_or(false) {
                return Err(error("canvas configure method cannot be observed"));
            }
            Ok(Self {
                context: context.clone(),
                previous,
                restored,
                active,
                loss,
                callback: Some(callback),
            })
        }

        fn restore(&self) -> bool {
            if !self.restored.get() {
                self.restored
                    .set(restore_method(&self.context, &self.previous));
            }
            self.restored.get()
        }

        pub fn finish(self) -> Result<Promise, GpuError> {
            self.active.set(false);
            if !self.restore() {
                return Err(error("cannot restore canvas configure descriptor"));
            }
            let loss = self.loss.borrow_mut().take();
            loss.ok_or_else(|| error("native configure did not expose a device loss promise"))
        }
    }

    impl Drop for ConfigureObservation {
        fn drop(&mut self) {
            self.active.set(false);
            if !self.restore()
                && let Some(callback) = self.callback.take()
            {
                // An unusual application-owned context descriptor could be
                // changed synchronously while configuring. If JS refuses to
                // restore it, the renderer fails explicitly; do not leave it
                // referring to a dropped Wasm closure. The disarmed callback
                // only delegates to the original method in that failure case.
                callback.forget();
            }
        }
    }
}
