//! Surface negotiation, resize, acquisition and recovery.
use tria_render::Frame;
use wgpu::{SurfaceError, TextureFormat};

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
    /// On the web, this allows a clean `BROWSER_WEBGPU` -> `GL` (WebGL2) cascade using
    /// separate `<canvas>` elements without ever calling `canvas.getContext("webgpu")` on a
    /// canvas destined for WebGL2.
    pub async fn new_with_backends(
        target: impl Into<wgpu::SurfaceTarget<'window>>,
        width: u32,
        height: u32,
        options: Options,
        backends: wgpu::Backends,
    ) -> Result<Self, GpuError> {
        let mut desc = wgpu::InstanceDescriptor::from_env_or_default();
        desc.backends = backends;
        let instance = wgpu::Instance::new(&desc);
        let target = target.into();
        #[cfg(target_arch = "wasm32")]
        let pending_context = if backends.contains(wgpu::Backends::BROWSER_WEBGPU) {
            match &target {
                wgpu::SurfaceTarget::Canvas(canvas) => canvas.get_context("webgpu").ok().flatten(),
                wgpu::SurfaceTarget::OffscreenCanvas(canvas) => {
                    canvas.get_context("webgpu").ok().flatten()
                }
                _ => None,
            }
        } else {
            None
        };
        let surface = instance
            .create_surface(target)
            .map_err(GpuError::CreateSurface)?;
        let adapter = request_adapter(&instance, Some(&surface), options).await?;
        let mut config = surface
            .get_default_config(&adapter, width.max(1), height.max(1))
            .ok_or(GpuError::UnsupportedSurface)?;
        let caps = surface.get_capabilities(&adapter);
        config.present_mode = wgpu::PresentMode::Fifo;
        // Prefer a native sRGB target. Plain unorm uses an explicit transfer pass.
        if let Some(&srgb) = caps.formats.iter().find(|f| f.is_srgb()) {
            config.format = srgb;
        }
        if !matches!(
            config.format.remove_srgb_suffix(),
            TextureFormat::Rgba8Unorm | TextureFormat::Bgra8Unorm
        ) {
            return Err(GpuError::UnsupportedSurface);
        }
        let renderer = Renderer::from_adapter(instance, adapter, config.format, options).await?;
        let mut presenter = Self {
            surface,
            config,
            renderer,
            suspended: true,
            #[cfg(target_arch = "wasm32")]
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
        self.config.width = width;
        self.config.height = height;
        self.surface.configure(self.renderer.device(), &self.config);
        self.renderer.check_errors()?;
        #[cfg(target_arch = "wasm32")]
        if let Some(context) = self.pending_context.take() {
            self.renderer.watch_canvas(context);
        }
        self.suspended = false;
        Ok(())
    }

    /// Underlying renderer for device information and submission diagnostics.
    pub fn renderer(&self) -> &Renderer {
        &self.renderer
    }

    /// Acquire, submit and present. A timeout or minimized window skips the frame.
    /// Lost and outdated surfaces are reconfigured and retried once.
    pub fn render(&mut self, frame: &Frame) -> Result<Option<Stats>, GpuError> {
        self.renderer.check_errors()?;
        if self.suspended {
            return Ok(None);
        }
        let next = match self.surface.get_current_texture() {
            Err(SurfaceError::Outdated | SurfaceError::Lost) => {
                self.surface.configure(self.renderer.device(), &self.config);
                self.surface.get_current_texture()
            }
            other => other,
        };
        let image = match next {
            Ok(image) => image,
            Err(SurfaceError::Timeout) => return Ok(None),
            Err(other) => return Err(GpuError::Acquire(other)),
        };
        let view = image.texture.create_view(&wgpu::TextureViewDescriptor {
            format: Some(self.renderer.format()),
            ..Default::default()
        });
        let stats = self
            .renderer
            .draw_view(frame, &view, self.config.width, self.config.height)?;
        let suboptimal = image.suboptimal;
        image.present();
        if suboptimal {
            self.surface.configure(self.renderer.device(), &self.config);
        }
        Ok(Some(stats))
    }
}
