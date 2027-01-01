//! Draws a [`TriaEngine`] on a browser canvas with `tria-wgpu`.
//!
//! The package wraps this in its own `GpuRenderer`, which picks the backend and brings a
//! lost device back.

use std::{cell::RefCell, rc::Rc};
use tria_wgpu::{GpuError, Options, Presenter, wgpu};
use wasm_bindgen::prelude::*;
use web_sys::{
    Event, EventTarget, HtmlCanvasElement, OffscreenCanvas, WebGl2RenderingContext, js_sys,
};

use crate::TriaEngine;

#[wasm_bindgen]
extern "C" {
    #[wasm_bindgen(js_namespace = console)]
    fn error(message: &str);
}

/// Prints a panic, which would otherwise be a bare `RuntimeError: unreachable`, or nothing
/// at all while a renderer is being created.
#[wasm_bindgen(start)]
fn report_panics() {
    std::panic::set_hook(Box::new(|panic| error(&format!("Tria.rs {panic}"))));
}

/// A JS `Error` with a stable `code` to branch on.
fn coded(code: &str, message: &str) -> JsValue {
    let error = js_sys::Error::new(message);
    // Setting a property on a fresh Error cannot fail.
    let _ = js_sys::Reflect::set(&error, &"code".into(), &code.into());
    error.into()
}

fn gpu_err(error: GpuError) -> JsValue {
    let code = match &error {
        GpuError::AdapterUnavailable => "adapter_unavailable",
        GpuError::Device(_) => "device_unavailable",
        GpuError::CreateSurface(_) | GpuError::UnsupportedSurface => "canvas_unavailable",
        GpuError::SampleCount(_) => "invalid_options",
        GpuError::Size { .. } => "invalid_size",
        GpuError::DeviceLost(_) => "device_lost",
        GpuError::Frame(error) => error.code(),
        _ => "gpu_error",
    };
    coded(code, &error.to_string())
}

fn webgl_lost() -> JsValue {
    coded("device_lost", "the browser took the WebGL2 context")
}

// A native raw renderer can finish creating its Presenter before the JS owner
// receives the factory result. Invalidation therefore belongs to the native
// owner as well as the JS publication generation. GLES resources from a lost
// context must be dropped while it is lost, not after a later restoration.
struct WebGlPresenter {
    presenter: Rc<RefCell<Option<Presenter<'static>>>>,
    context: WebGl2RenderingContext,
    target: EventTarget,
    on_loss: Closure<dyn FnMut(Event)>,
    label: String,
}

impl WebGlPresenter {
    fn new(
        presenter: Presenter<'static>,
        context: WebGl2RenderingContext,
        target: EventTarget,
    ) -> Result<Self, JsValue> {
        let label = presenter.renderer().backend_label();
        let presenter = Rc::new(RefCell::new(Some(presenter)));
        let weak = Rc::downgrade(&presenter);
        let gl = context.clone();
        let on_loss = Closure::wrap(Box::new(move |event: Event| {
            if event.is_trusted()
                && gl.is_context_lost()
                && let Some(owner) = weak.upgrade()
            {
                // A real browser loss event runs between synchronous raw
                // calls. Release the slot borrow before destructors run.
                let retired = owner.borrow_mut().take();
                drop(retired);
            }
        }) as Box<dyn FnMut(Event)>);
        target
            .add_event_listener_with_callback("webglcontextlost", on_loss.as_ref().unchecked_ref())
            .map_err(|error| {
                coded(
                    "canvas_unavailable",
                    &format!("could not observe WebGL2 context loss: {error:?}"),
                )
            })?;
        let owner = Self {
            presenter,
            context,
            target,
            on_loss,
            label,
        };
        if owner.context.is_context_lost() {
            owner.retire();
            return Err(webgl_lost());
        }
        Ok(owner)
    }

    fn retire(&self) {
        let retired = self.presenter.borrow_mut().take();
        drop(retired);
    }

    fn with_mut<R>(
        &mut self,
        f: impl FnOnce(&mut Presenter<'static>) -> Result<R, JsValue>,
    ) -> Result<R, JsValue> {
        if self.context.is_context_lost() {
            self.retire();
        }
        let mut slot = self.presenter.borrow_mut();
        f(slot.as_mut().ok_or_else(webgl_lost)?)
    }
}

impl Drop for WebGlPresenter {
    fn drop(&mut self) {
        // Remove the listener before its Closure is dropped, including ordinary
        // user disposal. The callback only holds a Weak Presenter slot.
        let _ = self.target.remove_event_listener_with_callback(
            "webglcontextlost",
            self.on_loss.as_ref().unchecked_ref(),
        );
        self.retire();
    }
}

// Keep the existing inline WebGPU Presenter: the smaller WebGL owner needs
// indirection for its loss callback; boxing WebGPU would add an unrelated allocation.
#[allow(clippy::large_enum_variant)]
enum PresenterOwner {
    WebGpu(Presenter<'static>),
    WebGl(WebGlPresenter),
}

impl PresenterOwner {
    fn is_webgl(&self) -> bool {
        matches!(self, Self::WebGl(_))
    }

    fn with_mut<R>(
        &mut self,
        f: impl FnOnce(&mut Presenter<'static>) -> Result<R, JsValue>,
    ) -> Result<R, JsValue> {
        match self {
            Self::WebGpu(presenter) => f(presenter),
            Self::WebGl(owner) => owner.with_mut(f),
        }
    }

    fn label(&self) -> String {
        match self {
            Self::WebGpu(presenter) => presenter.renderer().backend_label(),
            Self::WebGl(owner) => owner.label.clone(),
        }
    }
}

/// A canvas with the WebGPU or WebGL2 renderer that draws on it.
#[wasm_bindgen]
pub struct GpuRenderer {
    presenter: PresenterOwner,
    size: (u32, u32),
    temporal_owner: crate::SubmittedTemporalOwner,
}

#[wasm_bindgen]
impl GpuRenderer {
    /// Opens `canvas` with `"webgpu"` or `"webgl2"` and compiles the pipelines.
    ///
    /// If WebGPU is not usable the canvas is untouched, so the same one can be opened
    /// with WebGL2. `shadow_size` 0 draws no shadow for scenes without cascades.
    /// Positive `shadow_size` values below 16 use 16 texels.
    pub async fn create(
        #[wasm_bindgen(unchecked_param_type = "HTMLCanvasElement | OffscreenCanvas")]
        canvas: JsValue,
        backend: String,
        width: u32,
        height: u32,
        sample_count: u32,
        shadow_size: u32,
    ) -> Result<GpuRenderer, JsValue> {
        let backends = match backend.as_str() {
            "webgpu" => wgpu::Backends::BROWSER_WEBGPU,
            "webgl2" => wgpu::Backends::GL,
            other => {
                let message = format!("unknown backend `{other}`, use webgpu or webgl2");
                return Err(coded("invalid_options", &message));
            }
        };
        let target = if canvas.is_instance_of::<OffscreenCanvas>() {
            wgpu::SurfaceTarget::OffscreenCanvas(canvas.clone().unchecked_into())
        } else {
            wgpu::SurfaceTarget::Canvas(canvas.clone().unchecked_into())
        };
        let options = Options {
            sample_count,
            shadow_size,
            ..Default::default()
        };
        let presenter = Presenter::new_with_backends(target, width, height, options, backends)
            .await
            .map_err(gpu_err)?;
        // The presenter has made the context by now, so this returns the same one.
        let presenter = if backends == wgpu::Backends::GL {
            let context = if canvas.is_instance_of::<OffscreenCanvas>() {
                canvas
                    .unchecked_ref::<OffscreenCanvas>()
                    .get_context("webgl2")
            } else {
                canvas
                    .unchecked_ref::<HtmlCanvasElement>()
                    .get_context("webgl2")
            };
            let context = context?
                .map(JsCast::unchecked_into)
                .ok_or_else(|| coded("canvas_unavailable", "the WebGL2 context is unavailable"))?;
            PresenterOwner::WebGl(WebGlPresenter::new(
                presenter,
                context,
                canvas.unchecked_into(),
            )?)
        } else {
            PresenterOwner::WebGpu(presenter)
        };
        Ok(Self {
            presenter,
            size: (width, height),
            temporal_owner: crate::SubmittedTemporalOwner::default(),
        })
    }

    /// Resizes the canvas in physical pixels. A zero side pauses drawing.
    pub fn resize(&mut self, width: u32, height: u32) -> Result<(), JsValue> {
        self.presenter
            .with_mut(|presenter| presenter.resize(width, height).map_err(gpu_err))?;
        self.size = (width, height);
        Ok(())
    }

    /// Draws the engine's stage with its camera. The engine takes the size of the canvas.
    ///
    /// Returns `[instances, triangles, draw calls, shadow draw calls, meshes, textures]`,
    /// or an empty vector if the frame was skipped.
    pub fn render(&mut self, engine: &mut TriaEngine) -> Result<Vec<f64>, JsValue> {
        let (width, height) = self.size;
        let webgl = self.presenter.is_webgl();
        let temporal_owner = &mut self.temporal_owner;
        self.presenter.with_mut(|presenter| {
            if width == 0 || height == 0 {
                return Ok(Vec::new());
            }
            // Reject an already observed WebGPU loss before changing this live
            // engine's viewport or taking its snapshot. Keep one-shot backend
            // diagnostics at the existing presenter/frame admission boundary.
            if !webgl {
                presenter.renderer().check_device_loss().map_err(gpu_err)?;
            }
            engine.set_viewport(width, height)?;
            let frame = engine.snapshot()?;
            let rendered = if webgl {
                presenter.render(&frame)
            } else {
                presenter.render_with_temporal_history(
                    &frame,
                    temporal_owner.reuses(&engine.temporal_identity),
                )
            };
            let Some(stats) = rendered.map_err(gpu_err)? else {
                return Ok(Vec::new());
            };
            // Only a submitted/presented frame owns the resulting history. A
            // portable failure, busy surface or zero-size draw does not replace it.
            if !webgl {
                temporal_owner.submitted(&engine.temporal_identity);
            }
            engine.frame_count += 1;
            Ok(vec![
                f64::from(stats.instances),
                stats.triangles as f64,
                f64::from(stats.color_draws),
                f64::from(stats.shadow_draws),
                stats.resident_meshes as f64,
                stats.resident_textures as f64,
            ])
        })
    }

    /// Backend and quality tier in words, such as `WebGPU · 4× MSAA`.
    #[must_use]
    pub fn label(&self) -> String {
        self.presenter.label()
    }
}

impl Drop for GpuRenderer {
    fn drop(&mut self) {
        // Browsers free a dropped WebGPU device at some later garbage collection.
        if let PresenterOwner::WebGpu(presenter) = &self.presenter {
            presenter.renderer().device().destroy();
        }
    }
}
