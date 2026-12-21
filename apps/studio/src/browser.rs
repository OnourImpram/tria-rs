use super::*;
use tria_wgpu::{Options, Presenter, wgpu};
use wasm_bindgen::prelude::*;
use web_sys::HtmlCanvasElement;

fn js(e: impl std::fmt::Display) -> JsValue {
    JsValue::from_str(&e.to_string())
}
#[wasm_bindgen]
pub struct Studio {
    exhibit: Exhibit,
    last: Option<(Frame, PerspectiveCamera)>,
    pixels: Option<SoftwareFramebuffer>,
    effects: EffectChain,
    triangles: usize,
    draws: usize,
    instances: usize,
}
#[wasm_bindgen]
impl Studio {
    #[wasm_bindgen(constructor)]
    pub fn new(mode: u32) -> std::result::Result<Studio, JsValue> {
        Ok(Self {
            exhibit: Exhibit::new(mode).map_err(js)?,
            last: None,
            pixels: None,
            effects: EffectChain::default(),
            triangles: 0,
            draws: 0,
            instances: 0,
        })
    }
    pub fn load(&mut self, data: &[u8]) -> std::result::Result<String, JsValue> {
        let fresh = Exhibit::load(data).map_err(js)?;
        let warnings = fresh.warnings.join(" · ");
        self.exhibit = fresh;
        self.last = None;
        Ok(warnings)
    }
    pub fn update(
        &mut self,
        aspect: f32,
        t: f32,
        yaw: f32,
        pitch: f32,
        zoom: f32,
        light: f32,
    ) -> std::result::Result<(), JsValue> {
        let pair = self
            .exhibit
            .frame(aspect, t, yaw, pitch, zoom, light)
            .map_err(js)?;
        self.triangles = pair.0.draws.iter().map(|d| d.mesh.triangle_count()).sum();
        self.instances = pair.0.draws.len();
        self.draws = self.instances;
        self.last = Some(pair);
        Ok(())
    }
    pub fn post(&mut self, mode: u32) -> std::result::Result<(), JsValue> {
        self.effects = EffectChain::new(match mode {
            0 => vec![],
            1 => vec![
                Effect::Exposure(0.3),
                Effect::Bloom {
                    threshold: 0.52,
                    strength: 0.75,
                    radius: 5,
                },
                Effect::Vignette(0.52),
            ],
            2 => vec![Effect::Monochrome(1.), Effect::Vignette(0.54)],
            _ => return Err(js("Unknown display preset")),
        })
        .map_err(js)?;
        Ok(())
    }
    pub fn cpu(&mut self, width: u32, height: u32) -> std::result::Result<Vec<u8>, JsValue> {
        let (f, _) = self.last.as_ref().ok_or_else(|| js("No frame"))?;
        if self
            .pixels
            .as_ref()
            .is_none_or(|s| s.width() != width || s.height() != height)
        {
            self.pixels = SoftwareFramebuffer::new(width, height)
        }
        let buf = self
            .pixels
            .as_mut()
            .ok_or_else(|| js("Invalid dimensions"))?;
        buf.render(f).map_err(js)?;
        self.effects.apply(buf).map_err(js)?;
        Ok(buf.rgba8().to_vec())
    }
    pub fn pick(&mut self, x: f32, y: f32) -> std::result::Result<String, JsValue> {
        let (f, c) = self.last.as_ref().ok_or_else(|| js("No frame"))?;
        self.exhibit.select(f, *c, x, y).map_err(js)
    }
    pub fn triangles(&self) -> usize {
        self.triangles
    }
    pub fn draws(&self) -> usize {
        self.draws
    }
    pub fn instances(&self) -> usize {
        self.instances
    }
}
#[wasm_bindgen]
pub struct GpuCanvas {
    presenter: Presenter<'static>,
    size: (u32, u32),
}
#[wasm_bindgen]
impl GpuCanvas {
    pub async fn create(canvas: HtmlCanvasElement) -> std::result::Result<GpuCanvas, JsValue> {
        let size = (canvas.width(), canvas.height());
        let surface = wgpu::SurfaceTarget::Canvas(canvas);
        let presenter = Presenter::new(
            surface,
            size.0,
            size.1,
            Options {
                sample_count: 4,
                ..Default::default()
            },
        )
        .await
        .map_err(js)?;
        Ok(Self { presenter, size })
    }
    pub fn draw(
        &mut self,
        studio: &mut Studio,
        width: u32,
        height: u32,
    ) -> std::result::Result<(), JsValue> {
        if self.size != (width, height) {
            self.presenter.resize(width, height).map_err(js)?;
            self.size = (width, height)
        }
        let (f, _) = studio.last.as_ref().ok_or_else(|| js("No frame"))?;
        if let Some(stats) = self.presenter.render(f).map_err(js)? {
            studio.draws = stats.color_draws as usize
        }
        Ok(())
    }
}
