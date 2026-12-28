//! Native completed display-color captures, separate from portable textures.
use std::{collections::HashMap, ops::Range};

#[cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
#[cfg(not(target_arch = "wasm32"))]
use tria_geometry::Topology;
use tria_render::Draw;
#[cfg(not(target_arch = "wasm32"))]
use tria_render::{Fog, Frame, ShadingModel, TextureTransform, ToneMapMode};

use crate::{baked_lightmap, cache::Cache, pipeline::Pipelines, scene::Prepared};

/// Why a native display capture or its explicit draw binding was not admitted.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuDisplayCaptureError {
    /// The renderer is outside the initial Full1 sRGBA display profile.
    UnsupportedProfile,
    /// The frame is outside the bounded ordinary opaque display profile.
    UnsupportedFrame,
    /// More than one capture was bound to the same original draw.
    DuplicateDraw(usize),
    /// The original draw ordinal is absent or filtered out.
    InvalidDraw(usize),
    /// The draw cannot consume this bounded display map.
    UnsupportedDraw(usize),
    /// The capture belongs to another renderer.
    ForeignCapture(usize),
}

impl std::fmt::Display for GpuDisplayCaptureError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedProfile => f.write_str("unsupported native display capture profile"),
            Self::UnsupportedFrame => f.write_str("unsupported native display capture frame"),
            Self::DuplicateDraw(i) => write!(f, "duplicate display map for draw {i}"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered display map draw {i}"),
            Self::UnsupportedDraw(i) => write!(f, "unsupported display map draw {i}"),
            Self::ForeignCapture(i) => write!(f, "foreign display capture for draw {i}"),
        }
    }
}
impl std::error::Error for GpuDisplayCaptureError {}

/// A completed, immutable native sRGBA8 display capture.
///
/// The GPU-only resource belongs to its creating renderer, remains valid
/// across cache clearing/resizing, and exposes neither attachment nor host
/// pixels. It is not a portable material texture.
#[derive(Debug)]
pub struct GpuDisplayCapture {
    _texture: wgpu::Texture,
    view: wgpu::TextureView,
    #[cfg(not(target_arch = "wasm32"))]
    owner: Arc<()>,
}

impl GpuDisplayCapture {
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn new(texture: wgpu::Texture, owner: Arc<()>) -> Self {
        let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
        Self {
            _texture: texture,
            view,
            owner,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) const fn view(&self) -> &wgpu::TextureView {
        &self.view
    }
}

/// A borrowed native display capture replacing the base color map of one
/// eligible original draw. No material fields or source resources are changed.
#[derive(Clone, Copy, Debug)]
pub struct GpuDisplayMap<'a> {
    /// Original draw ordinal, before filtering and GPU batching.
    pub draw_index: usize,
    /// Capture from the same renderer.
    pub capture: &'a GpuDisplayCapture,
}

#[cfg(not(target_arch = "wasm32"))]
fn visible(draw: &Draw, frame: &Frame) -> bool {
    draw.layer_mask & frame.layer_mask != 0
        && !draw.mesh.indices().is_empty()
        && !draw.material.fully_masked()
}

#[cfg(not(target_arch = "wasm32"))]
fn ordinary(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && draw.skin_index.is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && !draw.selected
        && !draw.shadows.cast
        && !m.transparent()
        && m.alpha_cutoff.is_none()
        && m.transmission == 0.0
        && m.base_color[3] == 1.0
        && !matches!(m.effective_shading_model(), ShadingModel::CustomShader(_))
}

#[cfg(not(target_arch = "wasm32"))]
fn admitted_frame(frame: &Frame) -> bool {
    let p = frame.post_process;
    p.tone_map == ToneMapMode::Linear
        && p.exposure == 1.0
        && !p.bloom_enabled
        && !p.ssao_enabled
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && !p.fxaa_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && p.film_grain == 0.0
        && frame.clear[3] == 1.0
        && frame.jitter_offset == [0.0; 2]
        && frame.csm.is_none()
        && frame.lights.spot_shadows.is_empty()
        && frame.lights.point_shadows.is_empty()
        && frame.lights.fog == Fog::None
        && frame.shadow_casters.is_empty()
        && frame.instance_batches.is_empty()
        && frame.skin_palettes.is_empty()
        && frame.custom_shaders.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.splat_clouds.is_empty()
        && frame.debug_lines.is_empty()
}

#[cfg(not(target_arch = "wasm32"))]
fn admitted_draw(draw: &Draw) -> bool {
    let m = &draw.material;
    ordinary(draw)
        && !draw.shadows.receive
        && m.effective_shading_model() == ShadingModel::Unlit
        && m.base_color == [1.0; 4]
        && m.emissive == [0.0; 3]
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && m.base_color_uv == TextureTransform::default()
        && m.line.is_none()
        && m.point.is_none()
        && draw.mesh.source_uv0().is_none()
        && draw
            .mesh
            .colors()
            .is_none_or(|colors| colors.iter().all(|c| *c == [1.0; 4]))
        && draw
            .mesh
            .vertices()
            .iter()
            .all(|v| v.uv.iter().all(|x| x.is_finite() && x.abs() <= 65536.0))
}

/// Optional per-render record identity, not a material/batch key or a
/// renderer-held capture registry. It observes only the existing packed
/// opaque triangle stream.
pub(crate) struct RecordMap<'a> {
    requests: Vec<GpuDisplayMap<'a>>,
    by_draw: HashMap<usize, usize>,
    records: Vec<(u32, usize)>,
}

#[cfg(not(target_arch = "wasm32"))]
impl<'a> RecordMap<'a> {
    pub(crate) fn admit(
        frame: &Frame,
        requests: &[GpuDisplayMap<'a>],
        owner: &Arc<()>,
    ) -> Result<Self, GpuDisplayCaptureError> {
        use GpuDisplayCaptureError as E;
        if !admitted_frame(frame) || requests.len() > 256 {
            return Err(E::UnsupportedFrame);
        }
        let mut by_draw = HashMap::with_capacity(requests.len());
        for (i, request) in requests.iter().enumerate() {
            let index = request.draw_index;
            let draw = frame
                .draws
                .get(index)
                .filter(|d| visible(d, frame))
                .ok_or(E::InvalidDraw(index))?;
            if by_draw.insert(draw as *const Draw as usize, i).is_some() {
                return Err(E::DuplicateDraw(index));
            }
            if !admitted_draw(draw) {
                return Err(E::UnsupportedDraw(index));
            }
            if !Arc::ptr_eq(owner, &request.capture.owner) {
                return Err(E::ForeignCapture(index));
            }
        }
        // Bound requests get their own typed denial above; exclude unrelated
        // nonordinary visible draws before capture or consumption as well.
        if frame
            .draws
            .iter()
            .any(|d| visible(d, frame) && !ordinary(d))
        {
            return Err(E::UnsupportedFrame);
        }
        Ok(Self {
            requests: requests.to_vec(),
            by_draw,
            records: Vec::with_capacity(requests.len()),
        })
    }
}

impl RecordMap<'_> {
    pub(crate) fn observe(&mut self, draw: &Draw, record: u32) {
        if let Some(&request) = self.by_draw.get(&(draw as *const Draw as usize)) {
            self.records.push((record, request));
        }
    }

    pub(crate) fn verify(&self) -> Result<(), GpuDisplayCaptureError> {
        let mut seen = [false; 256];
        for row in self.records.windows(2) {
            if row[0].0 >= row[1].0 {
                return Err(GpuDisplayCaptureError::UnsupportedDraw(
                    self.requests[row[1].1].draw_index,
                ));
            }
        }
        for &(_, request) in &self.records {
            if std::mem::replace(&mut seen[request], true) {
                return Err(GpuDisplayCaptureError::UnsupportedDraw(
                    self.requests[request].draw_index,
                ));
            }
        }
        if let Some(i) = seen[..self.requests.len()].iter().position(|&v| !v) {
            return Err(GpuDisplayCaptureError::UnsupportedDraw(
                self.requests[i].draw_index,
            ));
        }
        Ok(())
    }

    pub(crate) fn is_empty(&self) -> bool {
        self.requests.is_empty()
    }
}

/// Frame-local material groups using the exact existing General layout.
/// No group survives in the ordinary material/texture cache.
pub(crate) struct FrameBindings {
    groups: Vec<wgpu::BindGroup>,
    records: Vec<(u32, usize)>,
}

impl FrameBindings {
    pub(crate) fn new(
        device: &wgpu::Device,
        pipe: &Pipelines,
        cache: &Cache,
        map: &RecordMap<'_>,
    ) -> Self {
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria immutable display capture nearest level zero"),
            address_mode_u: wgpu::AddressMode::ClampToEdge,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
            mag_filter: wgpu::FilterMode::Nearest,
            min_filter: wgpu::FilterMode::Nearest,
            mipmap_filter: wgpu::FilterMode::Nearest,
            lod_max_clamp: 0.0,
            ..Default::default()
        });
        let groups = map
            .requests
            .iter()
            .map(|r| {
                let mut entries = Vec::with_capacity(10);
                for slot in 0..5 {
                    let (v, s) = if slot == 0 {
                        (&r.capture.view, &sampler)
                    } else {
                        cache.tex_view_and_sampler(0, slot == 1)
                    };
                    entries.push(wgpu::BindGroupEntry {
                        binding: slot * 2,
                        resource: wgpu::BindingResource::TextureView(v),
                    });
                    entries.push(wgpu::BindGroupEntry {
                        binding: slot * 2 + 1,
                        resource: wgpu::BindingResource::Sampler(s),
                    });
                }
                device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("Tria frame-local display map"),
                    layout: &pipe.material_layout,
                    entries: &entries,
                })
            })
            .collect();
        Self {
            groups,
            records: map.records.clone(),
        }
    }

    pub(crate) fn group(&self, index: usize) -> &wgpu::BindGroup {
        &self.groups[index]
    }

    pub(crate) fn runs(&self, range: Range<u32>) -> Option<baked_lightmap::DrawRuns> {
        baked_lightmap::runs(&self.records, range)
    }

    pub(crate) fn extra_color_draws(&self, data: &Prepared) -> u32 {
        data.batches
            .iter()
            .take_while(|b| !b.transparent)
            .flat_map(|b| b.color_runs())
            .filter_map(|(range, _)| self.runs(range))
            .map(|runs| (runs.len() - 1) as u32)
            .sum()
    }
}
