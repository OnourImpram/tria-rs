//! Bounded private render-bundle reuse of pure, static opaque color commands.
//! No draw, material or transform data is cached here: frame uploads remain authoritative.
use std::ops::Range;

use tria_render::Frame;
use wgpu::{BindGroup, Buffer, Device, RenderBundle};

use crate::{
    cache::Cache,
    effects::EffectKey,
    pipeline::{DEPTH_FORMAT, ScenePipelines},
    scene::{Batch, OpaqueFaceCull, Prepared},
    shader_compose::RenderTier,
    transient::GraphKey,
    vertex_streams::{Shaped, Streams},
};

/// What a static unlit vertex reads beside its place.
const STREAMS: Streams = Streams::COLOR;

const MIN_BATCHES: usize = 128;
const MAX_BATCHES: usize = 1024;

// Restrict the initial implementation to an exclusive scene pass. WebGPU
// executeBundles clears render state; no later scene draw may depend on it.
pub(super) fn eligible(
    frame: &Frame,
    data: &Prepared,
    graph: GraphKey,
    tier: RenderTier,
    first_instance: bool,
) -> bool {
    tier == RenderTier::WebGpuFull
        && first_instance
        && !graph.screen_refraction
        && (MIN_BATCHES..=MAX_BATCHES).contains(&data.batches.len())
        && frame.environment.is_none()
        && frame.clip_planes.is_empty()
        && !graph.shadows_enabled
        && !graph.ssao_enabled
        && !graph.ssr_enabled
        && !graph.volumetric_fog_enabled
        && !graph.taa_enabled
        && !graph.bloom_enabled
        && !graph.fxaa_enabled
        && graph.effects == EffectKey::default()
        && data.line_batches.is_empty()
        && data.point_batches.is_empty()
        && data.flat_batches.is_empty()
        && data.custom_draws.is_empty()
        && data.splat_instances.is_empty()
        && frame.splat_clouds.is_empty()
        && data.particle_batches.is_empty()
        && data.debug_line_batches.is_empty()
        && data.caster_batches.is_empty()
        && data.selected_batches.is_empty()
        && data
            .batches
            .iter()
            .all(|b| !b.transparent && !b.flat && b.static_unlit_opaque)
}

/// Borrow the actual current binding and command resources; matching a warm
/// bundle does not allocate or clone a new signature.
pub(super) struct Input<'a> {
    pub cache: &'a Cache,
    pub pipelines: &'a ScenePipelines,
    pub batches: &'a [Batch],
    pub globals: &'a BindGroup,
    pub draws: &'a BindGroup,
    pub graph: GraphKey,
}

struct Command {
    /// The vertices, and their colors where the mesh has any.
    vertices: Vec<Buffer>,
    streams: Streams,
    indices: Buffer,
    count: u32,
    instances: Range<u32>,
    face_cull: OpaqueFaceCull,
}

pub(super) struct Signature {
    graph: GraphKey,
    globals: BindGroup,
    draws: BindGroup,
    // A vertex allocation may change without recreating frame bind groups.
    draw_ids: Buffer,
    cull: Shaped,
    reflected_cull: Shaped,
    double: Shaped,
    commands: Vec<Command>,
}

impl Signature {
    fn capture(input: &Input<'_>) -> Option<Self> {
        let count = input
            .batches
            .iter()
            .map(Batch::color_draw_count)
            .sum::<usize>();
        if !(MIN_BATCHES..=MAX_BATCHES).contains(&count) {
            return None;
        }
        let mut commands = Vec::new();
        // An optional optimization may always fall back to direct encoding.
        commands.try_reserve_exact(count).ok()?;
        if commands.capacity() > MAX_BATCHES {
            return None;
        }
        for batch in input.batches {
            let mesh = input.cache.mesh(batch.key.mesh);
            for (instances, face_cull) in batch.color_runs() {
                commands.push(Command {
                    streams: STREAMS.and(mesh.vertices().streams()),
                    vertices: mesh
                        .vertices()
                        .slots(STREAMS)
                        .map(|(_, b)| b.clone())
                        .collect(),
                    indices: mesh.indices.clone(),
                    count: mesh.count,
                    instances,
                    face_cull,
                });
            }
        }
        Some(Self {
            graph: input.graph,
            globals: input.globals.clone(),
            draws: input.draws.clone(),
            draw_ids: input.cache.draw_ids.clone(),
            cull: input.pipelines.static_unlit_opaque_cull.clone(),
            reflected_cull: input.pipelines.static_unlit_opaque_reflected_cull.clone(),
            double: input.pipelines.static_unlit_opaque_double.clone(),
            commands,
        })
    }

    fn matches(&self, input: &Input<'_>) -> bool {
        // wgpu's handle equality compares the actual backend resource identities.
        // Neither an Arc address nor a hash alone proves a draw command is reusable.
        self.graph == input.graph
            && &self.globals == input.globals
            && &self.draws == input.draws
            && self.draw_ids == input.cache.draw_ids
            && self.cull == input.pipelines.static_unlit_opaque_cull
            && self.reflected_cull == input.pipelines.static_unlit_opaque_reflected_cull
            && self.double == input.pipelines.static_unlit_opaque_double
            && self.commands.len()
                == input
                    .batches
                    .iter()
                    .map(Batch::color_draw_count)
                    .sum::<usize>()
            && self
                .commands
                .iter()
                .zip(input.batches.iter().flat_map(|batch| {
                    batch
                        .color_runs()
                        .map(move |(range, cull)| (batch, range, cull))
                }))
                .all(|(cmd, (batch, range, face_cull))| {
                    let mesh = input.cache.mesh(batch.key.mesh);
                    mesh.vertices()
                        .slots(STREAMS)
                        .map(|(_, b)| b)
                        .eq(&cmd.vertices)
                        && cmd.indices == mesh.indices
                        && cmd.count == mesh.count
                        && cmd.instances == range
                        && cmd.face_cull == face_cull
                })
    }

    fn record(
        &self,
        device: &Device,
        #[cfg(all(test, not(target_arch = "wasm32")))] trace: &mut super::R54BundleTrace,
    ) -> RenderBundle {
        let mut encoder =
            device.create_render_bundle_encoder(&wgpu::RenderBundleEncoderDescriptor {
                label: Some("Tria static opaque color bundle encoder"),
                color_formats: &[Some(self.graph.hdr_format)],
                depth_stencil: Some(wgpu::RenderBundleDepthStencil {
                    format: DEPTH_FORMAT,
                    depth_read_only: false,
                    stencil_read_only: true,
                }),
                sample_count: self.graph.sample_count,
                multiview: None,
            });
        encoder.set_bind_group(0, &self.globals, &[]);
        encoder.set_bind_group(1, &self.draws, &[]);
        encoder.set_vertex_buffer(1, self.draw_ids.slice(..));
        let mut bound = None;
        for cmd in &self.commands {
            if bound != Some((cmd.face_cull, cmd.streams)) {
                let pipelines = match cmd.face_cull {
                    OpaqueFaceCull::Ccw => &self.cull,
                    OpaqueFaceCull::Cw => &self.reflected_cull,
                    OpaqueFaceCull::Both => &self.double,
                };
                encoder.set_pipeline(pipelines.get(cmd.streams));
                bound = Some((cmd.face_cull, cmd.streams));
            }
            // The numbers of the draws are between them.
            for (slot, buffer) in [0, 2].into_iter().zip(&cmd.vertices) {
                encoder.set_vertex_buffer(slot, buffer.slice(..));
            }
            encoder.set_index_buffer(cmd.indices.slice(..), wgpu::IndexFormat::Uint32);
            encoder.draw_indexed(0..cmd.count, 0, cmd.instances.clone());
            #[cfg(all(test, not(target_arch = "wasm32")))]
            {
                trace.recorded += 1;
            }
        }
        let bundle = encoder.finish(&wgpu::RenderBundleDescriptor {
            label: Some("Tria static opaque color bundle"),
        });
        #[cfg(all(test, not(target_arch = "wasm32")))]
        {
            trace.created += 1;
        }
        bundle
    }
}

// Exactly one bounded entry per renderer. First submitted eligible frame is
// direct; only a second identical successful submission records a bundle.
// No unbounded map and no retained second signature/generation.
#[derive(Default)]
pub(super) enum State {
    #[default]
    Empty,
    Pending(Signature),
    Ready {
        signature: Signature,
        bundle: RenderBundle,
    },
}

impl State {
    pub(super) fn next(
        self,
        device: &Device,
        input: Input<'_>,
        #[cfg(all(test, not(target_arch = "wasm32")))] trace: &mut super::R54BundleTrace,
    ) -> Self {
        match self {
            Self::Ready { signature, bundle } if signature.matches(&input) => {
                Self::Ready { signature, bundle }
            }
            Self::Pending(signature) if signature.matches(&input) => {
                let bundle = signature.record(
                    device,
                    #[cfg(all(test, not(target_arch = "wasm32")))]
                    trace,
                );
                Self::Ready { signature, bundle }
            }
            old => {
                // Release stale handles and bundle before capturing a new entry.
                drop(old);
                Signature::capture(&input).map_or(Self::Empty, Self::Pending)
            }
        }
    }

    pub(super) fn bundle(&self) -> Option<&RenderBundle> {
        match self {
            Self::Ready { bundle, .. } => Some(bundle),
            _ => None,
        }
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(super) fn state(&self) -> (usize, bool) {
        match self {
            Self::Empty => (0, false),
            Self::Pending(signature) => (signature.commands.len(), false),
            Self::Ready { signature, .. } => (signature.commands.len(), true),
        }
    }
}
