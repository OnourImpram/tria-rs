//! wasm-bindgen bridge for the bundled demo. Browser applications written
//! in Rust can work directly with Presenter and their own Frame values.

use crate::{
    Options, Presenter,
    demo::{Orbit, Orrery},
};
use wasm_bindgen::prelude::*;
use web_sys::HtmlCanvasElement;

fn js(error: impl std::fmt::Display) -> JsValue {
    JsValue::from_str(&error.to_string())
}

/// An orrery and its canvas-backed WebGPU renderer.
#[wasm_bindgen]
pub struct Viewer {
    surface: Presenter<'static>,
    scene: Orrery,
    instances: u32,
    triangles: u32,
}

#[wasm_bindgen]
impl Viewer {
    /// Open the canvas and asynchronously compile the GPU pipelines.
    pub async fn create(canvas: HtmlCanvasElement) -> Result<Viewer, JsValue> {
        let width = canvas.width();
        let height = canvas.height();
        let surface = Presenter::new(
            wgpu::SurfaceTarget::Canvas(canvas),
            width,
            height,
            Options {
                sample_count: 4,
                ..Default::default()
            },
        )
        .await
        .map_err(js)?;
        let scene = Orrery::new().map_err(js)?;
        Ok(Self {
            surface,
            scene,
            instances: 0,
            triangles: 0,
        })
    }

    /// Resize, animate and present. Returns the number of color draws.
    pub fn draw(
        &mut self,
        width: u32,
        height: u32,
        seconds: f32,
        yaw: f32,
        pitch: f32,
        distance: f32,
    ) -> Result<u32, JsValue> {
        self.surface.resize(width, height).map_err(js)?;
        if width == 0 || height == 0 {
            return Ok(0);
        }
        let view = Orbit {
            yaw,
            pitch,
            distance,
        };
        let frame = self
            .scene
            .frame(width as f32 / height as f32, seconds, view)
            .map_err(js)?;
        if let Some(stats) = self.surface.render(&frame).map_err(js)? {
            self.instances = stats.instances;
            self.triangles = stats.triangles as u32;
            Ok(stats.color_draws)
        } else {
            Ok(0)
        }
    }

    /// Number of submitted mesh instances.
    #[wasm_bindgen(getter)]
    pub fn instances(&self) -> u32 {
        self.instances
    }

    /// Number of triangles before clipping.
    #[wasm_bindgen(getter)]
    pub fn triangles(&self) -> u32 {
        self.triangles
    }
}
