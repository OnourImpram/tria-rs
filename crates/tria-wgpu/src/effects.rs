//! Depth of field, camera motion blur and the mask and lines of outlined objects.
//!
//! Their pipelines are built when a frame first needs them, so programs without these effects do
//! not pay for them at the start.
use bytemuck::{Pod, Zeroable};
use tria_math::Mat4;
use tria_render::{Frame, PassId, RenderGraph, RenderGraphError, RenderPass, ResourceId};
use wgpu::{Device, TextureFormat, TextureView};

use crate::{
    cache::{Cache, GpuVertex},
    pipeline::{
        DEPTH_FORMAT, DRAW_ID_ATTRS, GPU_VERTEX_ATTRS, Pipelines, create_uniform, sampler_entry,
        tex2d_entry, uniform_entry,
    },
    scene::Batch,
    shader_compose::compose_pbr_wgsl,
    transient::{GraphKey, TextureClassDesc, TransientPool},
};

const EFFECTS_V7_WGSL: &str = include_str!("../shaders/effects_v7.wgsl");

const DEPTH_BEGIN: &str = "// === TRIA_DEPTH_BEGIN ===";
const DEPTH_END: &str = "// === TRIA_DEPTH_END ===";
/// Reads the first sample, as the ambient occlusion does. Only WebGPU can bind such a texture.
const MULTISAMPLED_DEPTH: &str = "\
@group(0) @binding(5) var t_depth: texture_depth_multisampled_2d;

fn depth_at(at: vec2<i32>) -> f32 {
    return textureLoad(t_depth, at, 0);
}
";

const MASK_FORMAT: TextureFormat = TextureFormat::Rgba8Unorm;
/// Half-size pixels along one side of a tile, `LENS_TILE` in the shader.
const LENS_TILE: u32 = 32;

fn compose_effects_wgsl(multisampled: bool) -> String {
    if !multisampled {
        return EFFECTS_V7_WGSL.to_owned();
    }
    let (head, rest) = EFFECTS_V7_WGSL.split_once(DEPTH_BEGIN).unwrap_or_default();
    let (_, tail) = rest.split_once(DEPTH_END).unwrap_or_default();
    [head, MULTISAMPLED_DEPTH, tail].concat()
}

/// `Effects` in `effects_v7.wgsl`.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
struct EffectsUniform {
    size: [f32; 4],
    distance: [f32; 4],
    scale: [f32; 4],
    lens: [f32; 4],
    previous: [f32; 16],
    motion: [f32; 4],
    outline: [f32; 4],
}

impl EffectsUniform {
    /// The same numbers as `Lens::new` and `motion_blur` in `tria-render/src/post.rs`.
    fn new(frame: &Frame, width: u32, height: u32) -> Self {
        let pp = &frame.post_process;
        let (w, h) = (width as f32, height as f32);
        let [distance, scale] = frame.view_distance_rows();
        // The depth belongs to the jittered camera, the last frame is kept without jitter.
        let before = frame.prev_view_projection;
        let still = before == frame.unjittered_view_projection() || before == Mat4::IDENTITY;
        let inverse = frame.view_projection.inverse();
        let previous = before.mul_mat4(inverse.unwrap_or(Mat4::IDENTITY));
        let shutter = if still { 0.0 } else { pp.motion_blur_shutter };
        let [jitter_x, jitter_y] = frame.jitter_offset;
        Self {
            size: [w, h, 1.0 / w, 1.0 / h],
            distance,
            scale,
            lens: [
                pp.dof_focus_distance,
                pp.dof_aperture * h,
                (pp.dof_max_blur * h).min(2.0 * LENS_TILE as f32),
                0.0,
            ],
            previous: previous.elements,
            motion: [shutter, h * 0.05, jitter_x, jitter_y],
            outline: [pp.outline_width, 0.0, 0.0, 0.0],
        }
    }
}

/// Which effects a frame uses.
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub(crate) struct EffectKey {
    pub lens: bool,
    pub motion: bool,
    pub outline: bool,
}

impl EffectKey {
    pub fn read_depth(self) -> bool {
        self.lens || self.motion || self.outline
    }
}

#[derive(Clone, Copy, Debug)]
pub(crate) enum EffectPass {
    LensHalf(LensImages),
    LensTiles(LensImages),
    LensGather(LensImages),
    LensBlur(LensImages),
    LensApply(LensImages),
    Motion {
        source: Option<ResourceId>,
        target: ResourceId,
    },
    OutlineMask(OutlineImages),
    OutlineRows(OutlineImages),
    OutlineColumns(OutlineImages),
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct LensImages {
    ao: Option<ResourceId>,
    half: ResourceId,
    tiles: ResourceId,
    /// Background and foreground, first noisy, then blurred.
    noisy: [ResourceId; 2],
    layers: [ResourceId; 2],
    color: ResourceId,
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct OutlineImages {
    multisampled: Option<ResourceId>,
    mask: ResourceId,
    rows: ResourceId,
    columns: ResourceId,
}

/// Passes and images of the effects in one frame graph.
#[derive(Debug, Default)]
pub(crate) struct EffectPlan {
    passes: Vec<(PassId, EffectPass)>,
    resources: Vec<ResourceId>,
    color: Option<ResourceId>,
    outline: Option<ResourceId>,
}

type AddTransient<'a> = &'a mut dyn FnMut(
    &mut RenderGraph,
    &str,
    TextureClassDesc,
) -> Result<ResourceId, RenderGraphError>;

impl EffectPlan {
    /// Adds the passes behind `last`, which wrote the image `color`, and moves both on to the
    /// output of the effects.
    pub fn build(
        key: &GraphKey,
        graph: &mut RenderGraph,
        add: AddTransient<'_>,
        scene: PassId,
        depth: ResourceId,
        ao: Option<ResourceId>,
        (color, last): (&mut ResourceId, &mut PassId),
    ) -> Result<Self, RenderGraphError> {
        let mut plan = Self::default();
        let image = |w: u32, h: u32, format| TextureClassDesc::d2(w, h, format, 1, 1, true);
        let full = image(key.width, key.height, key.hdr_format);
        if key.effects.lens {
            let (w, h) = ((key.width / 2).max(1), (key.height / 2).max(1));
            let half = image(w, h, key.hdr_format);
            let small = image(w.div_ceil(LENS_TILE), h.div_ceil(LENS_TILE), key.hdr_format);
            let images = LensImages {
                ao,
                half: add(graph, "lens_half", half)?,
                tiles: add(graph, "lens_tiles", small)?,
                noisy: [
                    add(graph, "lens_far_noisy", half)?,
                    add(graph, "lens_near_noisy", half)?,
                ],
                layers: [
                    add(graph, "lens_far", half)?,
                    add(graph, "lens_near", half)?,
                ],
                color: add(graph, "lens_color", full)?,
            };
            let with_ao = |pass: RenderPass| match ao {
                Some(ao) => pass.reads(ao),
                None => pass,
            };
            let [far, near] = images.layers;
            let [far_noisy, near_noisy] = images.noisy;
            let steps = [
                (
                    EffectPass::LensHalf(images),
                    with_ao(RenderPass::new("lens_half").reads(depth).reads(*color))
                        .writes(images.half),
                ),
                (
                    EffectPass::LensTiles(images),
                    RenderPass::new("lens_tiles")
                        .reads(images.half)
                        .writes(images.tiles),
                ),
                (
                    EffectPass::LensGather(images),
                    RenderPass::new("lens_gather")
                        .reads(images.half)
                        .reads(images.tiles)
                        .writes(far_noisy)
                        .writes(near_noisy),
                ),
                (
                    EffectPass::LensBlur(images),
                    RenderPass::new("lens_blur")
                        .reads(far_noisy)
                        .reads(near_noisy)
                        .writes(far)
                        .writes(near),
                ),
                (
                    EffectPass::LensApply(images),
                    with_ao(RenderPass::new("lens_apply").reads(depth).reads(*color))
                        .reads(far)
                        .reads(near)
                        .writes(images.color),
                ),
            ];
            for (step, pass) in steps {
                *last = graph.add_pass(pass.after(*last))?;
                plan.passes.push((*last, step));
            }
            plan.resources
                .extend([images.half, images.tiles, images.color]);
            plan.resources.extend(images.noisy);
            plan.resources.extend(images.layers);
            plan.color = Some(images.color);
            *color = images.color;
        }
        if key.effects.motion {
            let target = add(graph, "motion_color", full)?;
            let pass = RenderPass::new("motion_blur")
                .after(*last)
                .reads(depth)
                .reads(*color)
                .writes(target);
            *last = graph.add_pass(pass)?;
            let source = plan.color;
            plan.passes
                .push((*last, EffectPass::Motion { source, target }));
            plan.resources.push(target);
            plan.color = Some(target);
            *color = target;
        }
        if key.effects.outline {
            let mask = image(key.width, key.height, MASK_FORMAT);
            let samples = TextureClassDesc {
                sample_count: key.sample_count,
                usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
                ..mask
            };
            let multisampled = if key.sample_count > 1 {
                Some(add(graph, "outline_mask_msaa", samples)?)
            } else {
                None
            };
            let images = OutlineImages {
                multisampled,
                mask: add(graph, "outline_mask", mask)?,
                rows: add(graph, "outline_rows", mask)?,
                columns: add(graph, "outline_columns", mask)?,
            };
            let mut draw = RenderPass::new("outline_mask")
                .after(scene)
                .reads(depth)
                .writes(images.mask);
            if let Some(samples) = multisampled {
                draw = draw.writes(samples);
            }
            let draw = graph.add_pass(draw)?;
            let rows = RenderPass::new("outline_rows")
                .after(draw)
                .reads(images.mask)
                .writes(images.rows);
            let rows = graph.add_pass(rows)?;
            let columns = RenderPass::new("outline_columns")
                .after(rows)
                .reads(images.rows)
                .writes(images.columns);
            let columns = graph.add_pass(columns)?;
            plan.passes.extend([
                (draw, EffectPass::OutlineMask(images)),
                (rows, EffectPass::OutlineRows(images)),
                (columns, EffectPass::OutlineColumns(images)),
            ]);
            plan.resources
                .extend([images.mask, images.rows, images.columns]);
            plan.resources.extend(multisampled);
            plan.outline = Some(images.columns);
        }
        Ok(plan)
    }

    pub fn pass(&self, id: PassId) -> Option<EffectPass> {
        let found = self.passes.iter().find(|(pass, _)| *pass == id)?;
        Some(found.1)
    }

    pub fn resources(&self) -> impl Iterator<Item = ResourceId> + '_ {
        self.resources.iter().copied()
    }

    /// The image after depth of field and motion blur, if there is one.
    pub fn color(&self) -> Option<ResourceId> {
        self.color
    }

    /// Share of each pixel under an outline.
    pub fn outline_view(&self) -> Option<ResourceId> {
        self.outline
    }
}

struct Lens {
    half: wgpu::RenderPipeline,
    tiles: wgpu::RenderPipeline,
    gather: wgpu::RenderPipeline,
    blur: wgpu::RenderPipeline,
    apply: wgpu::RenderPipeline,
}

struct Outline {
    /// Every selected surface, then those in front, each with and without back face culling.
    marks: [[wgpu::RenderPipeline; 2]; 2],
    rows: wgpu::RenderPipeline,
    columns: wgpu::RenderPipeline,
}

/// Pipelines of the effects that a renderer has used so far.
pub(crate) struct Effects {
    uniform: wgpu::Buffer,
    layout: wgpu::BindGroupLayout,
    pipeline_layout: wgpu::PipelineLayout,
    module: wgpu::ShaderModule,
    lens: Option<Lens>,
    motion: Option<wgpu::RenderPipeline>,
    outline: Option<Outline>,
}

/// What the passes read besides their own images.
pub(crate) struct EffectInputs<'a> {
    pub device: &'a Device,
    pub pipe: &'a Pipelines,
    pub cache: &'a Cache,
    pub pool: &'a TransientPool,
    /// The image before any of these effects.
    pub scene: &'a TextureView,
    pub globals: &'a wgpu::BindGroup,
    pub draws: &'a wgpu::BindGroup,
    pub selected: &'a [Batch],
    pub first_instance: bool,
}

impl Effects {
    pub fn new(device: &Device, pipe: &Pipelines) -> Self {
        let fragment = wgpu::ShaderStages::FRAGMENT;
        let multisampled = pipe.samples > 1;
        let depth = wgpu::BindGroupLayoutEntry {
            binding: 5,
            visibility: fragment,
            ty: wgpu::BindingType::Texture {
                sample_type: if multisampled {
                    wgpu::TextureSampleType::Depth
                } else {
                    wgpu::TextureSampleType::Float { filterable: false }
                },
                view_dimension: wgpu::TextureViewDimension::D2,
                multisampled,
            },
            count: None,
        };
        let size = size_of::<EffectsUniform>() as u64;
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria effects layout"),
            entries: &[
                uniform_entry(0, fragment, size, false),
                tex2d_entry(1, fragment),
                tex2d_entry(2, fragment),
                tex2d_entry(3, fragment),
                sampler_entry(4, fragment),
                depth,
                tex2d_entry(6, fragment),
            ],
        });
        Self {
            uniform: create_uniform(device, "Tria EffectsUniform", size),
            pipeline_layout: device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("Tria effects pipeline layout"),
                bind_group_layouts: &[&layout],
                push_constant_ranges: &[],
            }),
            layout,
            module: device.create_shader_module(wgpu::ShaderModuleDescriptor {
                label: Some("Tria effects shader"),
                source: wgpu::ShaderSource::Wgsl(compose_effects_wgsl(multisampled).into()),
            }),
            lens: None,
            motion: None,
            outline: None,
        }
    }

    /// Builds the missing pipelines and uploads the numbers of this frame.
    #[allow(clippy::too_many_arguments)]
    pub fn prepare(
        &mut self,
        device: &Device,
        queue: &wgpu::Queue,
        pipe: &Pipelines,
        key: EffectKey,
        frame: &Frame,
        width: u32,
        height: u32,
    ) {
        if key.lens && self.lens.is_none() {
            let one = [pipe.hdr_format];
            let two = [pipe.hdr_format; 2];
            self.lens = Some(Lens {
                half: self.fullscreen(device, "fs_lens_half", &one),
                tiles: self.fullscreen(device, "fs_lens_tiles", &one),
                gather: self.fullscreen(device, "fs_lens_gather", &two),
                blur: self.fullscreen(device, "fs_lens_blur", &two),
                apply: self.fullscreen(device, "fs_lens_apply", &one),
            });
        }
        if key.motion && self.motion.is_none() {
            self.motion = Some(self.fullscreen(device, "fs_motion", &[pipe.hdr_format]));
        }
        if key.outline && self.outline.is_none() {
            self.outline = Some(Outline {
                marks: selection_pipelines(device, pipe),
                rows: self.fullscreen(device, "fs_outline_rows", &[MASK_FORMAT]),
                columns: self.fullscreen(device, "fs_outline_columns", &[MASK_FORMAT]),
            });
        }
        let uniform = EffectsUniform::new(frame, width, height);
        queue.write_buffer(&self.uniform, 0, bytemuck::bytes_of(&uniform));
    }

    fn fullscreen(
        &self,
        device: &Device,
        entry: &str,
        targets: &[TextureFormat],
    ) -> wgpu::RenderPipeline {
        let targets: Vec<_> = targets.iter().map(|&f| Some(f.into())).collect();
        device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some(entry),
            layout: Some(&self.pipeline_layout),
            vertex: wgpu::VertexState {
                module: &self.module,
                entry_point: Some("vs_fullscreen"),
                compilation_options: Default::default(),
                buffers: &[],
            },
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: None,
            multisample: wgpu::MultisampleState::default(),
            fragment: Some(wgpu::FragmentState {
                module: &self.module,
                entry_point: Some(entry),
                compilation_options: Default::default(),
                targets: &targets,
            }),
            multiview: None,
            cache: None,
        })
    }

    pub fn run(
        &self,
        pass: EffectPass,
        encoder: &mut wgpu::CommandEncoder,
        inputs: &EffectInputs<'_>,
    ) {
        let view = |r: ResourceId| inputs.pool.view(r);
        let (black, white) = (&inputs.cache.black_view, inputs.cache.white_view());
        let ao = |images: &LensImages| images.ao.map_or(white, view);
        let mut draw = |pipeline: &wgpu::RenderPipeline,
                        [a, b, c, d]: [&TextureView; 4],
                        targets: &[ResourceId]| {
            let texture = |binding, view| wgpu::BindGroupEntry {
                binding,
                resource: wgpu::BindingResource::TextureView(view),
            };
            let group = inputs.device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: Some("Tria effect inputs"),
                layout: &self.layout,
                entries: &[
                    wgpu::BindGroupEntry {
                        binding: 0,
                        resource: self.uniform.as_entire_binding(),
                    },
                    texture(1, a),
                    texture(2, b),
                    texture(3, c),
                    wgpu::BindGroupEntry {
                        binding: 4,
                        resource: wgpu::BindingResource::Sampler(&inputs.pipe.linear_clamp_sampler),
                    },
                    texture(5, view(inputs.pool.plan.res_depth)),
                    texture(6, d),
                ],
            });
            let targets: Vec<_> = targets
                .iter()
                .map(|&r| color_target(view(r), None))
                .collect();
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some("Tria effect"),
                color_attachments: &targets,
                ..Default::default()
            });
            pass.set_pipeline(pipeline);
            pass.set_bind_group(0, &group, &[]);
            pass.draw(0..3, 0..1);
        };
        match (pass, &self.lens, &self.motion, &self.outline) {
            (EffectPass::LensHalf(i), Some(lens), ..) => {
                let textures = [inputs.scene, black, ao(&i), black];
                draw(&lens.half, textures, &[i.half]);
            }
            (EffectPass::LensTiles(i), Some(lens), ..) => {
                draw(&lens.tiles, [view(i.half), black, black, black], &[i.tiles]);
            }
            (EffectPass::LensGather(i), Some(lens), ..) => {
                let textures = [view(i.half), view(i.tiles), black, black];
                draw(&lens.gather, textures, &i.noisy);
            }
            (EffectPass::LensBlur(i), Some(lens), ..) => {
                let [far, near] = i.noisy.map(view);
                draw(&lens.blur, [far, near, black, black], &i.layers);
            }
            (EffectPass::LensApply(i), Some(lens), ..) => {
                let [far, near] = i.layers.map(view);
                draw(&lens.apply, [inputs.scene, far, ao(&i), near], &[i.color]);
            }
            (EffectPass::Motion { source, target }, _, Some(motion), _) => {
                let source = source.map_or(inputs.scene, view);
                draw(motion, [source, black, black, black], &[target]);
            }
            (EffectPass::OutlineRows(i), .., Some(outline)) => {
                draw(
                    &outline.rows,
                    [view(i.mask), black, black, black],
                    &[i.rows],
                );
            }
            (EffectPass::OutlineColumns(i), .., Some(outline)) => {
                let textures = [view(i.rows), black, black, black];
                draw(&outline.columns, textures, &[i.columns]);
            }
            (EffectPass::OutlineMask(i), .., Some(outline)) => {
                mark_selection(outline, i, encoder, inputs);
            }
            // `prepare` built the pipelines of every pass in the plan.
            _ => {}
        }
    }
}

fn color_target<'a>(
    view: &'a TextureView,
    resolve_target: Option<&'a TextureView>,
) -> Option<wgpu::RenderPassColorAttachment<'a>> {
    Some(wgpu::RenderPassColorAttachment {
        view,
        resolve_target,
        ops: wgpu::Operations {
            load: wgpu::LoadOp::Clear(wgpu::Color::TRANSPARENT),
            store: if resolve_target.is_some() {
                wgpu::StoreOp::Discard
            } else {
                wgpu::StoreOp::Store
            },
        },
    })
}

/// Draws the selected objects against the finished depth: red everywhere, green where nothing
/// is in front of them.
fn mark_selection(
    outline: &Outline,
    images: OutlineImages,
    encoder: &mut wgpu::CommandEncoder,
    inputs: &EffectInputs<'_>,
) {
    let mask = inputs.pool.view(images.mask);
    let target = match images.multisampled {
        Some(samples) => color_target(inputs.pool.view(samples), Some(mask)),
        None => color_target(mask, None),
    };
    let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
        label: Some("Tria outline mask"),
        color_attachments: &[target],
        depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
            view: inputs.pool.view(inputs.pool.plan.res_depth),
            depth_ops: Some(wgpu::Operations {
                load: wgpu::LoadOp::Load,
                store: wgpu::StoreOp::Store,
            }),
            stencil_ops: None,
        }),
        ..Default::default()
    });
    pass.set_bind_group(0, inputs.globals, &[]);
    pass.set_bind_group(1, inputs.draws, &[]);
    if inputs.first_instance {
        pass.set_vertex_buffer(1, inputs.cache.draw_ids.slice(..));
    }
    for marks in &outline.marks {
        for batch in inputs.selected {
            let mesh = inputs.cache.mesh(batch.key.mesh);
            pass.set_pipeline(&marks[usize::from(batch.key.double_sided)]);
            pass.set_bind_group(2, inputs.cache.material_group(batch.key.textures), &[]);
            pass.set_bind_group(3, &mesh.morph_group, &[]);
            pass.set_vertex_buffer(0, mesh.vertices().slice(..));
            pass.set_index_buffer(mesh.indices.slice(..), wgpu::IndexFormat::Uint32);
            if inputs.first_instance {
                pass.draw_indexed(0..mesh.count, 0, batch.range.clone());
            } else {
                let offset = u64::from(batch.range.start) * 4;
                pass.set_vertex_buffer(1, inputs.cache.draw_ids.slice(offset..));
                pass.draw_indexed(0..mesh.count, 0, 0..batch.range.len() as u32);
            }
        }
    }
}

fn selection_pipelines(device: &Device, pipe: &Pipelines) -> [[wgpu::RenderPipeline; 2]; 2] {
    let module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("Tria selection shader"),
        source: wgpu::ShaderSource::Wgsl(compose_pbr_wgsl(pipe.tier)),
    });
    let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
        label: Some("Tria selection layout"),
        bind_group_layouts: &[
            &pipe.pbr_global_layout,
            &pipe.pbr_draw_layout,
            &pipe.material_layout,
            &pipe.morph_layout,
        ],
        push_constant_ranges: &[],
    });
    let make = |visible: bool, double_sided: bool| {
        device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Tria selection"),
            layout: Some(&layout),
            vertex: wgpu::VertexState {
                module: &module,
                entry_point: Some("vs_main"),
                compilation_options: Default::default(),
                buffers: &[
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
                ],
            },
            primitive: wgpu::PrimitiveState {
                cull_mode: (!double_sided).then_some(wgpu::Face::Back),
                ..Default::default()
            },
            depth_stencil: Some(wgpu::DepthStencilState {
                format: DEPTH_FORMAT,
                depth_write_enabled: false,
                depth_compare: if visible {
                    wgpu::CompareFunction::LessEqual
                } else {
                    wgpu::CompareFunction::Always
                },
                stencil: Default::default(),
                // A little towards the eye, because the depth it meets there is its own.
                bias: wgpu::DepthBiasState {
                    constant: -4,
                    slope_scale: -0.5,
                    clamp: 0.0,
                },
            }),
            multisample: wgpu::MultisampleState {
                count: pipe.samples,
                ..Default::default()
            },
            fragment: Some(wgpu::FragmentState {
                module: &module,
                entry_point: Some("fs_selection"),
                compilation_options: Default::default(),
                targets: &[Some(wgpu::ColorTargetState {
                    format: MASK_FORMAT,
                    blend: None,
                    write_mask: if visible {
                        wgpu::ColorWrites::GREEN
                    } else {
                        wgpu::ColorWrites::RED
                    },
                })],
            }),
            multiview: None,
            cache: None,
        })
    };
    [false, true].map(|visible| [false, true].map(|double_sided| make(visible, double_sided)))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_shader_is_valid_for_both_kinds_of_depth() {
        for multisampled in [false, true] {
            let source = compose_effects_wgsl(multisampled);
            assert_eq!(source.contains("multisampled_2d"), multisampled);
            let module = naga::front::wgsl::parse_str(&source)
                .unwrap_or_else(|e| panic!("{}", e.emit_to_string(&source)));
            let info = naga::valid::Validator::new(
                naga::valid::ValidationFlags::all(),
                naga::valid::Capabilities::empty(),
            )
            .validate(&module)
            .unwrap_or_else(|e| panic!("{e:?}"));
            assert_eq!(size_of::<EffectsUniform>(), 160);
            if multisampled {
                continue;
            }
            // WebGL2 gets GLSL ES 3.00.
            for entry in &module.entry_points {
                let options = naga::back::glsl::Options {
                    version: naga::back::glsl::Version::new_gles(300),
                    ..Default::default()
                };
                let pipeline = naga::back::glsl::PipelineOptions {
                    shader_stage: entry.stage,
                    entry_point: entry.name.clone(),
                    multiview: None,
                };
                let mut glsl = String::new();
                naga::back::glsl::Writer::new(
                    &mut glsl,
                    &module,
                    &info,
                    &options,
                    &pipeline,
                    naga::proc::BoundsCheckPolicies::default(),
                )
                .and_then(|mut writer| writer.write())
                .unwrap_or_else(|e| panic!("{}: {e}", entry.name));
            }
        }
    }
}
