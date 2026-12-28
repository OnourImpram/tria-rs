//! Synchronous native staging-buffer readback. A browser must yield to its
//! event loop while mapping, so the synchronous API is not built for wasm.
use crate::{
    GpuBakedLightmap, GpuBakedLightmapStatus, GpuError, GpuNativeRenderProfileStatus,
    GpuScreenRefractionStatus, Renderer, Stats,
    cache::check_buffer,
    gpu::{check_extent, extent},
};

/// Tightly packed sRGB RGBA8, top row first with no row padding.
#[derive(Clone, Debug)]
pub struct RenderedImage {
    /// Pixel width.
    pub width: u32,
    /// Pixel height.
    pub height: u32,
    /// Exactly four bytes per pixel.
    pub rgba: Vec<u8>,
    /// Submission statistics for the rendered frame.
    pub stats: Stats,
}

impl Renderer {
    /// Render an offscreen frame and wait for completion before returning RGBA.
    /// BGRA output textures are returned in the same RGBA byte order.
    pub fn render_to_rgba(
        &mut self,
        frame: &tria_render::Frame,
        width: u32,
        height: u32,
    ) -> Result<RenderedImage, GpuError> {
        self.render_to_rgba_inner(width, height, |renderer, target| {
            renderer.render_with_profile(frame, target, tria_render::NativeRenderProfile::default())
        })
        .map(|(image, _)| image)
    }

    /// Native offscreen readback of the explicit screen-space dielectric route
    /// or its typed legacy fallback. Waits for actual GPU completion.
    pub fn render_to_rgba_with_screen_refraction(
        &mut self,
        frame: &tria_render::Frame,
        width: u32,
        height: u32,
        settings: tria_render::ScreenRefractionSettings,
    ) -> Result<(RenderedImage, GpuScreenRefractionStatus), GpuError> {
        self.render_to_rgba_inner(width, height, |renderer, target| {
            renderer.render_with_profile(
                frame,
                target,
                tria_render::NativeRenderProfile {
                    screen_refraction: Some(settings),
                    ..Default::default()
                },
            )
        })
        .map(|(image, status)| {
            (
                image,
                status
                    .screen_refraction
                    .expect("explicit screen refraction request"),
            )
        })
    }

    /// Native offscreen readback of the independently admitted rendering
    /// profile options, waiting for actual GPU completion.
    pub fn render_to_rgba_with_profile(
        &mut self,
        frame: &tria_render::Frame,
        width: u32,
        height: u32,
        profile: tria_render::NativeRenderProfile<'_>,
    ) -> Result<(RenderedImage, GpuNativeRenderProfileStatus), GpuError> {
        self.render_to_rgba_inner(width, height, |renderer, target| {
            renderer.render_with_profile(frame, target, profile)
        })
    }

    /// Native offscreen readback of the explicit bounded baked diffuse
    /// irradiance profile or its typed ordinary fallback. Waits for completion.
    pub fn render_to_rgba_with_baked_lightmaps(
        &mut self,
        frame: &tria_render::Frame,
        width: u32,
        height: u32,
        requests: &[GpuBakedLightmap<'_>],
    ) -> Result<(RenderedImage, GpuBakedLightmapStatus), GpuError> {
        self.render_to_rgba_inner(width, height, |renderer, target| {
            renderer.render_with_baked_lightmaps(frame, target, requests)
        })
    }

    /// Native offscreen readback of the explicit bounded perspective
    /// transparent depth order or its ordinary fallback. Waits for actual
    /// GPU completion, without changing the input frame.
    pub fn render_to_rgba_with_perspective_transparency_depth(
        &mut self,
        frame: &tria_render::Frame,
        width: u32,
        height: u32,
    ) -> Result<
        (
            RenderedImage,
            tria_render::PerspectiveTransparencySortStatus,
        ),
        GpuError,
    > {
        self.render_to_rgba_inner(width, height, |renderer, target| {
            renderer.render_with_perspective_transparency_depth(frame, target)
        })
    }

    pub(crate) fn render_to_rgba_inner<S>(
        &mut self,
        width: u32,
        height: u32,
        render: impl FnOnce(&mut Self, &wgpu::Texture) -> Result<(Stats, S), GpuError>,
    ) -> Result<(RenderedImage, S), GpuError> {
        self.check_errors()?;
        check_extent(self.device(), width, height)?;
        let size = extent(width, height);
        let row = width * 4;
        let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
        let length = u64::from(stride) * u64::from(height);
        check_buffer(self.device(), length)?;
        let target = self.device().create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria offscreen color"),
            size,
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: self.format(),
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        self.one_shot = true;
        #[cfg(all(test, not(target_arch = "wasm32")))]
        {
            self.one_shot = !self.live_readback;
        }
        let rendered = render(self, &target);
        self.one_shot = false;
        let (stats, status) = rendered?;
        let staging = self.device().create_buffer(&wgpu::BufferDescriptor {
            label: Some("Tria readback"),
            size: length,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        let mut encoder = self
            .device()
            .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("Tria readback encoder"),
            });
        encoder.copy_texture_to_buffer(
            target.as_image_copy(),
            wgpu::TexelCopyBufferInfo {
                buffer: &staging,
                layout: wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(stride),
                    rows_per_image: Some(height),
                },
            },
            size,
        );
        self.queue().submit([encoder.finish()]);
        let slice = staging.slice(..);
        let (sender, receiver) = std::sync::mpsc::sync_channel(1);
        slice.map_async(wgpu::MapMode::Read, move |result| {
            let _ = sender.send(result);
        });
        let _ = self.device().poll(wgpu::Maintain::Wait);
        self.check_errors()?;
        receiver
            .try_recv()
            .map_err(|e| GpuError::Readback(e.to_string()))?
            .map_err(|e| GpuError::Readback(e.to_string()))?;
        let mut rgba = Vec::new();
        rgba.try_reserve_exact(row as usize * height as usize)
            .map_err(|e| GpuError::Readback(e.to_string()))?;
        {
            let mapped = slice.get_mapped_range();
            for padded in mapped.chunks_exact(stride as usize) {
                rgba.extend_from_slice(&padded[..row as usize]);
            }
        }
        staging.unmap();
        if self.format().remove_srgb_suffix() == wgpu::TextureFormat::Bgra8Unorm {
            for pixel in rgba.as_chunks_mut::<4>().0 {
                pixel.swap(0, 2);
            }
        }
        Ok((
            RenderedImage {
                width,
                height,
                rgba,
                stats,
            },
            status,
        ))
    }
}
