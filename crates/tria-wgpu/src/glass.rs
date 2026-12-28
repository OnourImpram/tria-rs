//! What is seen through glass: a copy of the picture so far, in levels of half the size each.
//!
//! A material with transmission is drawn over the scene as a thin veil by default. With
//! [`Renderer::set_glass`](crate::Renderer::set_glass) the scene pass stops before the first piece
//! of glass, and the fragments of glass read the picture that is there by then. A rough surface
//! reads it from a smaller level, which is the blur of frosted glass.
use wgpu::{BindGroup, BindGroupLayout, Device, RenderPipeline, TextureFormat, TextureView};

const SHADER: &str = "
@group(0) @binding(0) var t_from: texture_2d<f32>;
@group(0) @binding(1) var s_from: sampler;

struct Corner {
    @builtin(position) place: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs_level(@builtin(vertex_index) i: u32) -> Corner {
    let at = vec2<f32>(f32(i & 1u), f32(i >> 1u)) * 2.0;
    return Corner(vec4<f32>(at.x * 2.0 - 1.0, 1.0 - at.y * 2.0, 0.0, 1.0), at);
}

@fragment
fn fs_same(p: Corner) -> @location(0) vec4<f32> {
    return textureLoad(t_from, vec2<i32>(p.place.xy), 0);
}

// Four soft reads around the middle weigh sixteen texels, and a small light does not flicker.
@fragment
fn fs_half(p: Corner) -> @location(0) vec4<f32> {
    let step = vec2<f32>(0.75) / vec2<f32>(textureDimensions(t_from));
    return (textureSampleLevel(t_from, s_from, p.uv - step, 0.0)
        + textureSampleLevel(t_from, s_from, p.uv + step, 0.0)
        + textureSampleLevel(t_from, s_from, p.uv + vec2<f32>(step.x, -step.y), 0.0)
        + textureSampleLevel(t_from, s_from, p.uv + vec2<f32>(-step.x, step.y), 0.0)) * 0.25;
}
";

/// The smallest level has four to seven rows or columns.
fn level_count([width, height]: [u32; 2]) -> u32 {
    width.min(height).ilog2().saturating_sub(1).max(1)
}

pub(crate) struct Glass {
    size: [u32; 2],
    format: TextureFormat,
    layout: BindGroupLayout,
    sampler: wgpu::Sampler,
    same: RenderPipeline,
    half: RenderPipeline,
    /// All levels, for the glass to read.
    pub view: TextureView,
    levels: Vec<TextureView>,
    /// One for each step to a smaller level.
    groups: Vec<BindGroup>,
}

impl Glass {
    pub fn new(device: &Device, size: [u32; 2], format: TextureFormat) -> Self {
        let stage = wgpu::ShaderStages::FRAGMENT;
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria behind glass layout"),
            entries: &[
                crate::pipeline::tex2d_entry(0, stage),
                crate::pipeline::sampler_entry(1, stage),
            ],
        });
        let module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria behind glass shader"),
            source: wgpu::ShaderSource::Wgsl(SHADER.into()),
        });
        let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria behind glass pipeline layout"),
            bind_group_layouts: &[&layout],
            push_constant_ranges: &[],
        });
        let pipeline = |entry| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("Tria behind glass"),
                layout: Some(&pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &module,
                    entry_point: Some("vs_level"),
                    compilation_options: Default::default(),
                    buffers: &[],
                },
                primitive: Default::default(),
                depth_stencil: None,
                multisample: Default::default(),
                fragment: Some(wgpu::FragmentState {
                    module: &module,
                    entry_point: Some(entry),
                    compilation_options: Default::default(),
                    targets: &[Some(format.into())],
                }),
                multiview: None,
                cache: None,
            })
        };
        let (same, half) = (pipeline("fs_same"), pipeline("fs_half"));
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria behind glass sampler"),
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        let (view, levels) = make_levels(device, size, format);
        let mut made = Self {
            size,
            format,
            layout,
            sampler,
            same,
            half,
            view,
            levels,
            groups: Vec::new(),
        };
        made.group_levels(device);
        made
    }

    /// Takes the size of the picture. True when the levels are new.
    pub fn fit(&mut self, device: &Device, size: [u32; 2]) -> bool {
        let changed = self.size != size;
        if changed {
            self.size = size;
            (self.view, self.levels) = make_levels(device, size, self.format);
            self.group_levels(device);
        }
        changed
    }

    fn group_levels(&mut self, device: &Device) {
        let smaller = self.levels.len() - 1;
        self.groups = self.levels[..smaller]
            .iter()
            .map(|level| self.group(device, level))
            .collect();
    }

    fn group(&self, device: &Device, from: &TextureView) -> BindGroup {
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria behind glass group"),
            layout: &self.layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: wgpu::BindingResource::TextureView(from),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::Sampler(&self.sampler),
                },
            ],
        })
    }

    /// The level that a pass with several samples can resolve to.
    pub fn whole(&self) -> &TextureView {
        &self.levels[0]
    }

    /// Fills the levels, the first from `picture` where no pass has written it.
    pub fn take(
        &self,
        device: &Device,
        encoder: &mut wgpu::CommandEncoder,
        picture: Option<&TextureView>,
    ) {
        let first = picture.map(|picture| self.group(device, picture));
        let steps = first.iter().map(|group| (0, &self.same, group)).chain(
            (1..)
                .zip(&self.groups)
                .map(|(to, group)| (to, &self.half, group)),
        );
        for (to, pipeline, group) in steps {
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some("Tria behind glass"),
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &self.levels[to],
                    resolve_target: None,
                    ops: wgpu::Operations {
                        load: wgpu::LoadOp::Clear(wgpu::Color::TRANSPARENT),
                        store: wgpu::StoreOp::Store,
                    },
                })],
                ..Default::default()
            });
            pass.set_pipeline(pipeline);
            pass.set_bind_group(0, group, &[]);
            pass.draw(0..3, 0..1);
        }
    }
}

fn make_levels(
    device: &Device,
    size: [u32; 2],
    format: TextureFormat,
) -> (TextureView, Vec<TextureView>) {
    let texture = device.create_texture(&wgpu::TextureDescriptor {
        label: Some("Tria behind glass"),
        size: crate::gpu::extent(size[0], size[1]),
        mip_level_count: level_count(size),
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::TEXTURE_BINDING,
        view_formats: &[],
    });
    let levels = (0..texture.mip_level_count())
        .map(|level| {
            texture.create_view(&wgpu::TextureViewDescriptor {
                base_mip_level: level,
                mip_level_count: Some(1),
                ..Default::default()
            })
        })
        .collect();
    (texture.create_view(&Default::default()), levels)
}
