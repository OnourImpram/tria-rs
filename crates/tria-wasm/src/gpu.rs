//! Draws a [`TriaEngine`] on a browser canvas with `tria-wgpu`.
//!
//! The package wraps this in its own `GpuRenderer`, which picks the backend and brings a
//! lost device back.

use tria_wgpu::{GpuError, Options, Presenter, Renderer, wgpu};
use wasm_bindgen::prelude::*;
use web_sys::{HtmlCanvasElement, OffscreenCanvas, WebGl2RenderingContext, js_sys};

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

/// Whether the card draws the picture of `renderer` and its depth with that many samples. WebGL2
/// promises it for neither of the two formats.
fn takes_samples(gl: &WebGl2RenderingContext, renderer: &Renderer) -> bool {
    use WebGl2RenderingContext as Gl;
    let color = match renderer.hdr_format() {
        wgpu::TextureFormat::Rgba16Float => Gl::RGBA16F,
        _ => Gl::RGBA8,
    };
    [color, Gl::DEPTH_COMPONENT32F].iter().all(|format| {
        gl.get_internalformat_parameter(Gl::RENDERBUFFER, *format, Gl::SAMPLES)
            .ok()
            .and_then(|counts| counts.dyn_into::<js_sys::Int32Array>().ok())
            .is_some_and(|counts| {
                counts
                    .to_vec()
                    .iter()
                    .any(|count| *count >= renderer.sample_count() as i32)
            })
    })
}

/// A canvas with the WebGPU or WebGL2 renderer that draws on it.
#[wasm_bindgen]
pub struct GpuRenderer {
    presenter: Presenter<'static>,
    /// The canvas context, only on WebGL2. WebGPU reports a loss through the presenter.
    webgl: Option<WebGl2RenderingContext>,
    size: (u32, u32),
    asked: Option<tria_wgpu::SplatSort>,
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
        let mut presenter = Presenter::new_with_backends(target, width, height, options, backends)
            .await
            .map_err(gpu_err)?;
        // The presenter has made the context by now, so this returns the same one.
        let webgl = if backends == wgpu::Backends::GL {
            let context = if canvas.is_instance_of::<OffscreenCanvas>() {
                canvas
                    .unchecked_ref::<OffscreenCanvas>()
                    .get_context("webgl2")
            } else {
                canvas
                    .unchecked_ref::<HtmlCanvasElement>()
                    .get_context("webgl2")
            };
            context?.map(JsCast::unchecked_into)
        } else {
            None
        };
        if let Some(gl) = &webgl
            && presenter.renderer().sample_count() > 1
            && !takes_samples(gl, presenter.renderer())
        {
            presenter.renderer_mut().keep_one_sample();
        }
        Ok(Self {
            presenter,
            webgl,
            size: (width, height),
            asked: None,
            temporal_owner: crate::SubmittedTemporalOwner::default(),
        })
    }

    /// Resizes the canvas in physical pixels. A zero side pauses drawing.
    pub fn resize(&mut self, width: u32, height: u32) -> Result<(), JsValue> {
        self.presenter.resize(width, height).map_err(gpu_err)?;
        self.size = (width, height);
        Ok(())
    }

    /// Draws the engine's stage with its camera. The engine takes the size of the canvas.
    ///
    /// Returns `[instances, triangles, draw calls, shadow draw calls, meshes, textures]`,
    /// or an empty vector if the frame was skipped.
    ///
    /// `upside_down` draws the first row at the bottom. The page asks for it when it puts the
    /// WebGL canvas itself in the place of the texture that the frame is drawn to.
    pub fn render(
        &mut self,
        engine: &mut TriaEngine,
        upside_down: Option<bool>,
    ) -> Result<Vec<f64>, JsValue> {
        self.presenter
            .set_upside_down(upside_down.unwrap_or_default());
        if self.webgl.as_ref().is_some_and(|gl| gl.is_context_lost()) {
            return Err(coded("device_lost", "the browser took the WebGL2 context"));
        }
        let (width, height) = self.size;
        if width == 0 || height == 0 {
            return Ok(Vec::new());
        }
        // Reject an already observed WebGPU loss before changing this live
        // engine's viewport or taking its snapshot. Keep one-shot backend
        // diagnostics at the existing presenter/frame admission boundary.
        if self.webgl.is_none() {
            self.presenter
                .renderer()
                .check_device_loss()
                .map_err(gpu_err)?;
        }
        engine.set_viewport(width, height)?;
        let frame = engine.snapshot(true)?;
        let rendered = if self.webgl.is_some() {
            self.presenter.render(&frame)
        } else {
            self.presenter.render_with_temporal_history(
                &frame,
                self.temporal_owner.reuses(&engine.temporal_identity),
            )
        };
        let Some(stats) = rendered.map_err(gpu_err)? else {
            return Ok(Vec::new());
        };
        // Only a submitted/presented frame owns the resulting history. A
        // portable failure, busy surface or zero-size draw does not replace it.
        if self.webgl.is_none() {
            self.temporal_owner.submitted(&engine.temporal_identity);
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
    }

    /// Whether glass shows the scene behind it, see [`tria_wgpu::Renderer::set_glass`].
    pub fn set_glass(&mut self, on: bool) {
        self.presenter.renderer_mut().set_glass(on);
    }

    /// Leaves the sorting of large splat clouds to the page, see [`Self::splat_sort`].
    pub fn sort_splats_elsewhere(&mut self, elsewhere: bool) {
        self.presenter
            .renderer_mut()
            .sort_splats_elsewhere(elsewhere);
    }

    /// The order that the last frame lacked, once: the direction as three numbers. Empty while
    /// the order is current or on its way.
    pub fn splat_sort(&mut self) -> Vec<f32> {
        let Some(sort) = self.presenter.renderer_mut().take_splat_sort() else {
            // The one on its way still belongs to the last question.
            return Vec::new();
        };
        self.asked = Some(sort);
        sort.axis.to_vec()
    }

    /// A number for the cloud of the last [`Self::splat_sort`].
    #[must_use]
    pub fn splat_sort_cloud(&self) -> f64 {
        self.asked.map_or(0.0, |sort| sort.cloud as f64)
    }

    /// The centers of its splats, three numbers each.
    #[must_use]
    pub fn splat_centers(&self) -> Vec<f32> {
        self.presenter.renderer().splat_centers()
    }

    /// Takes the order for the last [`Self::splat_sort`]. False when it is not wanted any more.
    pub fn bring_splat_order(&mut self, order: &[u32]) -> bool {
        self.asked
            .take()
            .is_some_and(|sort| self.presenter.renderer_mut().bring_splat_order(sort, order))
    }

    /// Backend and quality tier in words, such as `WebGPU · 4× MSAA`.
    #[must_use]
    pub fn label(&self) -> String {
        self.presenter.renderer().backend_label()
    }
}

impl Drop for GpuRenderer {
    fn drop(&mut self) {
        // Browsers free a dropped WebGPU device at some later garbage collection.
        if self.webgl.is_none() {
            self.presenter.renderer().device().destroy();
        }
    }
}
