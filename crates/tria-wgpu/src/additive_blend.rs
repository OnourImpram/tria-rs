//! Explicit straight-alpha additive selection of the ordinary native transparent stream.
use std::collections::HashMap;

#[cfg(not(target_arch = "wasm32"))]
use std::collections::HashSet;
use tria_geometry::Topology;
#[cfg(not(target_arch = "wasm32"))]
use tria_render::Draw;
#[cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, ShadingModel, ToneMapMode};

use crate::{GpuError, scene::Prepared};
#[cfg(not(target_arch = "wasm32"))]
use crate::{
    cache::GpuVertex,
    pipeline::{DEPTH_FORMAT, DRAW_ID_ATTRS, GPU_VERTEX_ATTRS, Pipelines},
    shader_compose::compose_pbr_wgsl,
};

/// Rejected native additive request or ordinary rendering failure.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuAdditiveBlendError {
    /// More than 256 original draw ordinals were requested.
    TooManyDraws {
        /// Number of requested ordinals.
        count: usize,
    },
    /// An ordinal is outside the original frame draw list.
    InvalidDraw {
        /// Rejected original draw ordinal.
        draw_index: usize,
    },
    /// An ordinal was requested more than once.
    DuplicateDraw {
        /// Repeated original draw ordinal.
        draw_index: usize,
    },
    /// A requested draw is outside the static untextured unlit blend profile.
    UnsupportedDraw {
        /// Rejected original draw ordinal.
        draw_index: usize,
    },
    /// The negotiated downlevel tier is not supported for nonempty requests.
    UnsupportedTier,
    /// Unsupported target mode, post-processing or overlay profile.
    UnsupportedFrame,
    /// Ordinary target, frame, allocation or backend failure.
    Gpu(GpuError),
}

#[cfg(not(target_arch = "wasm32"))]
impl std::fmt::Display for GpuAdditiveBlendError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::TooManyDraws { count } => {
                write!(
                    f,
                    "native additive blending supports at most 256 draws, got {count}"
                )
            }
            Self::InvalidDraw { draw_index } => {
                write!(f, "additive draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate additive draw {draw_index}")
            }
            Self::UnsupportedDraw { draw_index } => write!(
                f,
                "additive draw {draw_index} requires a supported static untextured unlit blended triangle"
            ),
            Self::UnsupportedTier => {
                f.write_str("native additive blending requires the full GPU tier")
            }
            Self::UnsupportedFrame => f.write_str("unsupported native additive blend profile"),
            Self::Gpu(error) => write!(f, "native additive blending: {error}"),
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl std::error::Error for GpuAdditiveBlendError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(error) => Some(error),
            _ => None,
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl From<GpuError> for GpuAdditiveBlendError {
    fn from(error: GpuError) -> Self {
        Self::Gpu(error)
    }
}

#[cfg(not(target_arch = "wasm32"))]
pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    p.tone_map == ToneMapMode::Linear
        && p.exposure == 1.0
        && !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && !p.fxaa_enabled
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && p.film_grain == 0.0
        && !frame.has_outline()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
}

#[cfg(not(target_arch = "wasm32"))]
fn eligible(draw: &Draw) -> bool {
    let m = &draw.material;
    let determinant = crate::scene::upper3_det(draw.model);
    draw.mesh.topology() == Topology::TriangleList
        && draw.model.is_affine()
        && determinant.is_finite()
        && determinant > 0.0
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && m.is_unlit()
        && m.alpha_blended()
        && m.transmission == 0.0
        && !m.double_sided
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && !draw.selected
        && !draw.shadows.cast
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw.mesh.colors().is_none()
}

// Identity belongs to the original Draw in one immutable Frame, not to its
// shared mesh/material or the request order. Keep a private sorted record map
// separate from every packed GPU row and ordinary BatchKey.
pub(crate) struct RecordMap {
    by_draw: HashMap<usize, usize>,
    records: Vec<(u32, usize)>,
}

impl RecordMap {
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn admit(frame: &Frame, requests: &[usize]) -> Result<Self, GpuAdditiveBlendError> {
        use GpuAdditiveBlendError as E;
        if requests.len() > 256 {
            return Err(E::TooManyDraws {
                count: requests.len(),
            });
        }
        let mut unique = HashSet::with_capacity(requests.len());
        let mut by_draw = HashMap::with_capacity(requests.len());
        for &draw_index in requests {
            let draw = frame
                .draws
                .get(draw_index)
                .ok_or(E::InvalidDraw { draw_index })?;
            if !unique.insert(draw_index) {
                return Err(E::DuplicateDraw { draw_index });
            }
            if !eligible(draw) {
                return Err(E::UnsupportedDraw { draw_index });
            }
            // Even hidden and empty bindings must pass authored admission;
            // visibility itself remains the ordinary renderer's decision.
            if draw.layer_mask & frame.layer_mask != 0 && !draw.mesh.indices().is_empty() {
                by_draw.insert(draw as *const Draw as usize, draw_index);
            }
        }
        Ok(Self {
            records: Vec::with_capacity(by_draw.len()),
            by_draw,
        })
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_empty(&self) -> bool {
        self.by_draw.is_empty()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn ordinal(&self, draw: &Draw) -> Option<usize> {
        self.by_draw.get(&(draw as *const Draw as usize)).copied()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn observe(&mut self, record: u32, ordinal: usize) {
        self.records.push((record, ordinal));
    }

    // Verify the actual sorted packed singleton stream before private GPU
    // staging. A mismatch must not silently turn an explicit request into
    // ordinary alpha blending, or move it to another instance.
    pub(crate) fn verify(&self, prepared: &Prepared) -> Result<(), GpuError> {
        if self.records.len() != self.by_draw.len()
            || self.records.windows(2).any(|p| p[0].0 >= p[1].0)
        {
            return Err(GpuError::InvalidFrame("additive prepared record mismatch"));
        }
        let mut batches = prepared.batches.iter().filter(|b| b.transparent && !b.flat);
        for (i, &(record, ordinal)) in self.records.iter().enumerate() {
            if !self.by_draw.values().any(|&value| value == ordinal)
                || self.records[..i].iter().any(|r| r.1 == ordinal)
            {
                return Err(GpuError::InvalidFrame("additive prepared ordinal mismatch"));
            }
            let eligible_batch = batches.find(|b| b.range.end > record).is_some_and(|b| {
                b.range.start == record
                    && b.range.end.checked_sub(record) == Some(1)
                    && b.key.topology == Topology::TriangleList
                    && !b.key.double_sided
                    && !b.key.casts
                    && b.key.textures == [0; 5]
            });
            let eligible_record = prepared.draw_records.get(record as usize).is_some_and(|r| {
                r.meta[2] == 0
                    && r.morph_meta[0] == 0
                    && r.morph_meta[3] == 0
                    && prepared
                        .materials
                        .get(r.meta[0] as usize)
                        .is_some_and(|m| m.flags[0] & 1 != 0 && m.emissive_cutoff[3] == -1.0)
            });
            if !eligible_batch || !eligible_record {
                return Err(GpuError::InvalidFrame(
                    "unsupported prepared additive batch",
                ));
            }
        }
        Ok(())
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn contains(&self, record: u32) -> bool {
        self.records.binary_search_by_key(&record, |r| r.0).is_ok()
    }
}

// Identical ordinary transparent-cull vertex/fragment entries, layouts,
// depth compare/write and sample count. Only the two blend components differ.
#[cfg(not(target_arch = "wasm32"))]
pub(crate) fn pipeline(device: &wgpu::Device, pipe: &Pipelines) -> wgpu::RenderPipeline {
    let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("Tria native straight-alpha additive shader"),
        source: wgpu::ShaderSource::Wgsl(compose_pbr_wgsl(pipe.tier)),
    });
    let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
        label: Some("Tria native additive blend layout"),
        bind_group_layouts: &[
            &pipe.pbr_global_layout,
            &pipe.pbr_draw_layout,
            &pipe.material_layout,
            &pipe.morph_layout,
        ],
        push_constant_ranges: &[],
    });
    let vertex_buffers = [
        wgpu::VertexBufferLayout {
            array_stride: size_of::<GpuVertex>() as u64,
            step_mode: wgpu::VertexStepMode::Vertex,
            attributes: &GPU_VERTEX_ATTRS,
        },
        wgpu::VertexBufferLayout {
            array_stride: size_of::<u32>() as u64,
            step_mode: wgpu::VertexStepMode::Instance,
            attributes: &DRAW_ID_ATTRS,
        },
    ];
    device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: Some("Tria native straight-alpha additive mesh"),
        layout: Some(&layout),
        vertex: wgpu::VertexState {
            module: &shader,
            entry_point: Some("vs_main"),
            compilation_options: Default::default(),
            buffers: &vertex_buffers,
        },
        primitive: wgpu::PrimitiveState {
            topology: wgpu::PrimitiveTopology::TriangleList,
            front_face: wgpu::FrontFace::Ccw,
            cull_mode: Some(wgpu::Face::Back),
            ..Default::default()
        },
        depth_stencil: Some(wgpu::DepthStencilState {
            format: DEPTH_FORMAT,
            depth_write_enabled: false,
            depth_compare: wgpu::CompareFunction::Less,
            stencil: Default::default(),
            bias: Default::default(),
        }),
        multisample: wgpu::MultisampleState {
            count: pipe.samples,
            ..Default::default()
        },
        fragment: Some(wgpu::FragmentState {
            module: &shader,
            entry_point: Some("fs_main"),
            compilation_options: Default::default(),
            targets: &[Some(wgpu::ColorTargetState {
                format: pipe.hdr_format,
                blend: Some(wgpu::BlendState {
                    color: wgpu::BlendComponent {
                        src_factor: wgpu::BlendFactor::SrcAlpha,
                        dst_factor: wgpu::BlendFactor::One,
                        operation: wgpu::BlendOperation::Add,
                    },
                    alpha: wgpu::BlendComponent {
                        src_factor: wgpu::BlendFactor::One,
                        dst_factor: wgpu::BlendFactor::One,
                        operation: wgpu::BlendOperation::Add,
                    },
                }),
                write_mask: wgpu::ColorWrites::ALL,
            })],
        }),
        multiview: None,
        cache: None,
    })
}
