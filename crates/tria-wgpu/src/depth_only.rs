//! Ephemeral native depth-only selection of the existing packed static opaque stream.
use std::{collections::HashMap, ops::Range};

#[cfg(not(target_arch = "wasm32"))]
use std::collections::HashSet;
#[cfg(not(target_arch = "wasm32"))]
use tria_geometry::Topology;
use tria_render::Draw;
#[cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, ShadingModel, ToneMapMode};

use crate::{
    GpuError,
    pbr_variants::whole,
    pipeline::{DEPTH_FORMAT, Pipelines},
    scene::{OpaqueFaceCull, Prepared},
    shader_compose::compose_pbr_wgsl,
    vertex_streams::{Shaped, ShapedModule, Streams},
};

/// Rejected native depth-only request or ordinary rendering failure.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuDepthOnlyError {
    /// More than 256 original draw ordinals were requested.
    TooManyDraws {
        /// Number of requested draw ordinals.
        count: usize,
    },
    /// An ordinal is outside the original frame draw list.
    InvalidDraw {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// An ordinal is requested more than once.
    DuplicateDraw {
        /// Repeated original ordinal.
        draw_index: usize,
    },
    /// A requested draw or its existing opaque batch is outside the static plain unlit scope.
    UnsupportedDraw {
        /// Rejected original ordinal.
        draw_index: usize,
    },
    /// Unsupported negotiated render mode or frame post/overlay profile.
    UnsupportedFrame,
    /// Ordinary target, frame, allocation or backend failure.
    Gpu(GpuError),
}

#[cfg(not(target_arch = "wasm32"))]
impl std::fmt::Display for GpuDepthOnlyError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::TooManyDraws { count } => {
                write!(
                    f,
                    "native depth-only rendering supports at most 256 draws, got {count}"
                )
            }
            Self::InvalidDraw { draw_index } => {
                write!(f, "depth-only draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate depth-only draw {draw_index}")
            }
            Self::UnsupportedDraw { draw_index } => write!(
                f,
                "depth-only draw {draw_index} requires an eligible static unlit opaque batch"
            ),
            Self::UnsupportedFrame => f.write_str("unsupported native depth-only render profile"),
            Self::Gpu(error) => write!(f, "native depth-only rendering: {error}"),
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl std::error::Error for GpuDepthOnlyError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(error) => Some(error),
            _ => None,
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl From<GpuError> for GpuDepthOnlyError {
    fn from(error: GpuError) -> Self {
        Self::Gpu(error)
    }
}

#[cfg(not(target_arch = "wasm32"))]
pub(crate) fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && !p.fxaa_enabled
        && p.exposure == 1.0
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && p.film_grain == 0.0
        && matches!(p.tone_map, ToneMapMode::Linear | ToneMapMode::Reinhard)
        && !frame.has_outline()
        && frame.debug_lines.is_empty()
        && frame.clip_planes.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.splat_clouds.is_empty()
        && frame.instance_batches.is_empty()
}

#[cfg(not(target_arch = "wasm32"))]
fn eligible(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Unlit
        )
        && m.is_unlit()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && !m.blend
        && m.transmission == 0.0
        && !m.transparent()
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
        && draw
            .mesh
            .colors()
            .is_none_or(|colors| colors.iter().all(|c| c[3] == 1.0))
}

// Original pointer identity is borrowed from a single immutable Frame only.
// Requests never alter the ordinary BatchKey, material interner or shader.
pub(crate) struct RecordMap {
    by_draw: HashMap<usize, usize>,
    records: Vec<(u32, usize)>,
    rejected_draw: Option<usize>,
}

impl RecordMap {
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn admit(frame: &Frame, requests: &[usize]) -> Result<Self, GpuDepthOnlyError> {
        use GpuDepthOnlyError as E;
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
            // Match existing layer/index filtering. Even filtered bindings
            // must pass authored admission and duplicate checks.
            if draw.layer_mask & frame.layer_mask != 0 && !draw.mesh.indices().is_empty() {
                by_draw.insert(draw as *const Draw as usize, draw_index);
            }
        }
        Ok(Self {
            records: Vec::with_capacity(by_draw.len()),
            by_draw,
            rejected_draw: None,
        })
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_empty(&self) -> bool {
        self.by_draw.is_empty()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn rejected_draw(&self) -> Option<usize> {
        self.rejected_draw
    }

    pub(crate) fn observe(&mut self, draw: &Draw, record: u32) {
        if let Some(&ordinal) = self.by_draw.get(&(draw as *const Draw as usize)) {
            self.records.push((record, ordinal));
        }
    }

    // The actual ordinary static group proof matters: authored eligibility
    // alone cannot certify the specialized lane in a mixed opaque batch.
    // Report the rejected original ordinal through the native caller; this
    // private bridge leaves the existing public GpuError ABI unchanged.
    pub(crate) fn verify(&mut self, prepared: &Prepared) -> Result<(), GpuError> {
        debug_assert!(
            self.rejected_draw.is_none(),
            "a depth-only plan is single-use"
        );
        if self.records.len() != self.by_draw.len()
            || self.records.windows(2).any(|p| p[0].0 >= p[1].0)
        {
            return Err(GpuError::InvalidFrame(
                "depth-only prepared record mismatch",
            ));
        }
        let mut batches = prepared
            .batches
            .iter()
            .take_while(|b| !b.transparent)
            .peekable();
        for &(record, ordinal) in &self.records {
            while batches.peek().is_some_and(|b| b.range.end <= record) {
                batches.next();
            }
            let eligible = batches
                .peek()
                .is_some_and(|b| b.range.contains(&record) && b.static_unlit_opaque);
            if !eligible {
                self.rejected_draw = Some(ordinal);
                return Err(GpuError::InvalidFrame(
                    "unsupported prepared depth-only batch",
                ));
            }
        }
        Ok(())
    }

    // Split only the already ordered opaque color-cull run. Consecutive
    // bound instances coalesce; ordinary positions and winding do not move.
    pub(crate) fn runs(&self, range: Range<u32>) -> Option<Vec<(Range<u32>, bool)>> {
        let start = self.records.partition_point(|r| r.0 < range.start);
        let end = self.records.partition_point(|r| r.0 < range.end);
        if start == end {
            return None;
        }
        let mut runs = Vec::new();
        let mut current = range.start;
        let mut selected = &self.records[start..end];
        while let Some(&(first, _)) = selected.first() {
            if current < first {
                runs.push((current..first, false));
            }
            let mut end = first + 1;
            let mut count = 1;
            while count < selected.len() && selected[count].0 == end {
                end += 1;
                count += 1;
            }
            runs.push((first..end, true));
            current = end;
            selected = &selected[count..];
        }
        if current < range.end {
            runs.push((current..range.end, false));
        }
        Some(runs)
    }

    pub(crate) fn extra_color_draws(&self, prepared: &Prepared) -> usize {
        prepared
            .batches
            .iter()
            .take_while(|b| !b.transparent)
            .flat_map(|b| b.color_runs())
            .filter_map(|(range, _)| self.runs(range))
            .map(|runs| runs.len() - 1)
            .sum()
    }
}

/// The only pipeline difference from the ordinary R46 static lane is the
/// color write mask. Identical vertex and fragment entry points, target
/// format, sample count, strict depth test/write, and three cull states.
pub(crate) struct Pipeline {
    ccw: Shaped,
    cw: Shaped,
    both: Shaped,
}

impl Pipeline {
    pub(crate) fn new(device: &wgpu::Device, pipe: &Pipelines) -> Self {
        const ENTRIES: [&str; 2] = [
            "vs_unlit_opaque_untextured_static",
            "fs_unlit_opaque_untextured_static",
        ];
        let label = "Tria static depth-only shader";
        let shader =
            ShapedModule::new(device, label, whole(&compose_pbr_wgsl(pipe.tier), &ENTRIES));
        let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria static depth-only layout"),
            bind_group_layouts: &[&pipe.pbr_global_layout, &pipe.static_unlit_draw_layout],
            push_constant_ranges: &[],
        });
        let make = |cull: OpaqueFaceCull| {
            let (device, layout, shader) = (device.clone(), layout.clone(), shader.clone());
            let (samples, hdr_format) = (pipe.samples, pipe.hdr_format);
            Shaped::new(Streams::COLOR, move |streams| {
                device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some("Tria static depth-only opaque"),
                    layout: Some(&layout),
                    vertex: wgpu::VertexState {
                        module: shader.get(streams),
                        entry_point: Some(ENTRIES[0]),
                        compilation_options: Default::default(),
                        buffers: &streams.layouts(),
                    },
                    primitive: wgpu::PrimitiveState {
                        topology: wgpu::PrimitiveTopology::TriangleList,
                        front_face: if cull == OpaqueFaceCull::Cw {
                            wgpu::FrontFace::Cw
                        } else {
                            wgpu::FrontFace::Ccw
                        },
                        cull_mode: if cull == OpaqueFaceCull::Both {
                            None
                        } else {
                            Some(wgpu::Face::Back)
                        },
                        ..Default::default()
                    },
                    depth_stencil: Some(wgpu::DepthStencilState {
                        format: DEPTH_FORMAT,
                        depth_write_enabled: true,
                        depth_compare: wgpu::CompareFunction::Less,
                        stencil: Default::default(),
                        bias: Default::default(),
                    }),
                    multisample: wgpu::MultisampleState {
                        count: samples,
                        ..Default::default()
                    },
                    fragment: Some(wgpu::FragmentState {
                        module: shader.get(streams),
                        entry_point: Some(ENTRIES[1]),
                        compilation_options: Default::default(),
                        targets: &[Some(wgpu::ColorTargetState {
                            format: hdr_format,
                            blend: None,
                            write_mask: wgpu::ColorWrites::empty(),
                        })],
                    }),
                    multiview: None,
                    cache: None,
                })
            })
        };
        Self {
            ccw: make(OpaqueFaceCull::Ccw),
            cw: make(OpaqueFaceCull::Cw),
            both: make(OpaqueFaceCull::Both),
        }
    }

    pub(crate) fn pipeline(&self, cull: OpaqueFaceCull) -> &Shaped {
        match cull {
            OpaqueFaceCull::Ccw => &self.ccw,
            OpaqueFaceCull::Cw => &self.cw,
            OpaqueFaceCull::Both => &self.both,
        }
    }
}
