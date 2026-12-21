//! Pipeline and attachment construction. Shadow rendering binds only groups 0
//! and 1 so the depth attachment is never sampled while being written.
use crate::{
    cache::{Vertex, texture_group},
    gpu::extent,
    scene::{Globals, Instance},
};
use wgpu::{BindGroupLayout, Device, TextureFormat, TextureUsages, TextureView};

const SOURCE: &str = include_str!("forward.wgsl");
const PRESENT: &str = include_str!("present.wgsl");

pub(crate) fn color_format(output: TextureFormat) -> TextureFormat {
    if output.is_srgb() {
        output
    } else {
        TextureFormat::Rgba16Float
    }
}

const DEPTH: TextureFormat = TextureFormat::Depth32Float;
const VERTEX: [wgpu::VertexAttribute; 3] = wgpu::vertex_attr_array![
    0 => Float32x3, 1 => Float32x3, 2 => Float32x2
];
const INSTANCE: [wgpu::VertexAttribute; 10] = wgpu::vertex_attr_array![
    3 => Float32x4, 4 => Float32x4, 5 => Float32x4, 6 => Float32x4,
    7 => Float32x4, 8 => Float32x4, 9 => Float32x4,
    10 => Float32x4, 11 => Float32x4, 12 => Float32x4
];

pub(crate) struct Pipelines {
    pub uniform: wgpu::Buffer,
    pub globals: wgpu::BindGroup,
    pub material_layout: BindGroupLayout,
    pub shadow_view: TextureView,
    pub shadow_group: wgpu::BindGroup,
    pub opaque: wgpu::RenderPipeline,
    pub transparent: wgpu::RenderPipeline,
    pub shadow: wgpu::RenderPipeline,
    pub transfer: Option<wgpu::RenderPipeline>,
}

impl Pipelines {
    pub fn new(device: &Device, format: TextureFormat, samples: u32, shadow_size: u32) -> Self {
        let global_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria frame layout"),
            entries: &[wgpu::BindGroupLayoutEntry {
                binding: 0,
                visibility: wgpu::ShaderStages::VERTEX_FRAGMENT,
                ty: wgpu::BindingType::Buffer {
                    ty: wgpu::BufferBindingType::Uniform,
                    has_dynamic_offset: false,
                    min_binding_size: wgpu::BufferSize::new(size_of::<Globals>() as u64),
                },
                count: None,
            }],
        });
        let uniform = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("Tria frame uniform"),
            size: size_of::<Globals>() as u64,
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let globals = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame"),
            layout: &global_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: uniform.as_entire_binding(),
            }],
        });
        let material_layout = texture_layout(device, false);
        let shadow_layout = texture_layout(device, true);
        let shadow_view = attachment(
            device,
            DEPTH,
            shadow_size.max(1),
            shadow_size.max(1),
            1,
            true,
        );
        let compare = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria shadow comparison"),
            compare: Some(wgpu::CompareFunction::LessEqual),
            ..Default::default()
        });
        let shadow_group = texture_group(device, &shadow_layout, &shadow_view, &compare);
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria forward and shadow shaders"),
            source: wgpu::ShaderSource::Wgsl(SOURCE.into()),
        });
        let color_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria color layout"),
            bind_group_layouts: &[&global_layout, &material_layout, &shadow_layout],
            push_constant_ranges: &[],
        });
        let depth_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria shadow layout"),
            bind_group_layouts: &[&global_layout, &material_layout],
            push_constant_ranges: &[],
        });
        let transfer = (!format.is_srgb()).then(|| transfer_pipeline(device, format));
        let format = color_format(format);
        let opaque = pipeline(device, &shader, &color_layout, Some(format), samples, false);
        let transparent = pipeline(device, &shader, &color_layout, Some(format), samples, true);
        let shadow = pipeline(device, &shader, &depth_layout, None, 1, false);
        Self {
            uniform,
            globals,
            material_layout,
            shadow_view,
            shadow_group,
            opaque,
            transparent,
            shadow,
            transfer,
        }
    }
}

fn texture_layout(device: &Device, depth: bool) -> BindGroupLayout {
    let sample_type = if depth {
        wgpu::TextureSampleType::Depth
    } else {
        wgpu::TextureSampleType::Float { filterable: true }
    };
    let sampler = if depth {
        wgpu::SamplerBindingType::Comparison
    } else {
        wgpu::SamplerBindingType::Filtering
    };
    device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
        label: Some(if depth {
            "Tria shadow map layout"
        } else {
            "Tria texture layout"
        }),
        entries: &[
            wgpu::BindGroupLayoutEntry {
                binding: 0,
                visibility: wgpu::ShaderStages::FRAGMENT,
                ty: wgpu::BindingType::Texture {
                    sample_type,
                    view_dimension: wgpu::TextureViewDimension::D2,
                    multisampled: false,
                },
                count: None,
            },
            wgpu::BindGroupLayoutEntry {
                binding: 1,
                visibility: wgpu::ShaderStages::FRAGMENT,
                ty: wgpu::BindingType::Sampler(sampler),
                count: None,
            },
        ],
    })
}

fn pipeline(
    device: &Device,
    shader: &wgpu::ShaderModule,
    layout: &wgpu::PipelineLayout,
    format: Option<TextureFormat>,
    samples: u32,
    transparent: bool,
) -> wgpu::RenderPipeline {
    let depth_only = format.is_none();
    let target = [format.map(|format| wgpu::ColorTargetState {
        format,
        blend: transparent.then_some(wgpu::BlendState::ALPHA_BLENDING),
        write_mask: wgpu::ColorWrites::ALL,
    })];
    device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: Some(if depth_only {
            "Tria shadow"
        } else if transparent {
            "Tria blend"
        } else {
            "Tria opaque"
        }),
        layout: Some(layout),
        vertex: wgpu::VertexState {
            module: shader,
            entry_point: Some(if depth_only { "vs_shadow" } else { "vs_color" }),
            compilation_options: Default::default(),
            buffers: &[
                wgpu::VertexBufferLayout {
                    array_stride: size_of::<Vertex>() as u64,
                    step_mode: wgpu::VertexStepMode::Vertex,
                    attributes: &VERTEX,
                },
                wgpu::VertexBufferLayout {
                    array_stride: size_of::<Instance>() as u64,
                    step_mode: wgpu::VertexStepMode::Instance,
                    attributes: &INSTANCE,
                },
            ],
        },
        // Two-sided triangles also handle negative-determinant transforms.
        primitive: wgpu::PrimitiveState::default(),
        depth_stencil: Some(wgpu::DepthStencilState {
            format: DEPTH,
            depth_write_enabled: !transparent,
            depth_compare: wgpu::CompareFunction::Less,
            stencil: Default::default(),
            bias: if depth_only {
                wgpu::DepthBiasState {
                    constant: 2,
                    slope_scale: 1.5,
                    clamp: 0.0,
                }
            } else {
                Default::default()
            },
        }),
        multisample: wgpu::MultisampleState {
            count: samples,
            ..Default::default()
        },
        fragment: Some(wgpu::FragmentState {
            module: shader,
            entry_point: Some(if depth_only { "fs_shadow" } else { "fs_color" }),
            compilation_options: Default::default(),
            targets: if depth_only { &[] } else { &target },
        }),
        multiview: None,
        cache: None,
    })
}

fn transfer_pipeline(device: &Device, output: TextureFormat) -> wgpu::RenderPipeline {
    let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("Tria linear to sRGB"),
        source: wgpu::ShaderSource::Wgsl(PRESENT.into()),
    });
    device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: Some("Tria presentation"),
        layout: None,
        vertex: wgpu::VertexState {
            module: &shader,
            entry_point: Some("full_screen"),
            compilation_options: Default::default(),
            buffers: &[],
        },
        primitive: Default::default(),
        depth_stencil: None,
        multisample: Default::default(),
        fragment: Some(wgpu::FragmentState {
            module: &shader,
            entry_point: Some("present"),
            compilation_options: Default::default(),
            targets: &[Some(output.into())],
        }),
        multiview: None,
        cache: None,
    })
}

pub(crate) struct Attachments {
    pub size: (u32, u32),
    pub depth: TextureView,
    pub msaa: Option<TextureView>,
    pub linear: Option<(TextureView, wgpu::BindGroup)>,
}

impl Attachments {
    pub fn new(
        device: &Device,
        format: TextureFormat,
        width: u32,
        height: u32,
        samples: u32,
        transfer: Option<&wgpu::RenderPipeline>,
    ) -> Self {
        let format = color_format(format);
        let linear = transfer.map(|pipeline| {
            let view = attachment(device, format, width, height, 1, true);
            let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: Some("Tria linear source"),
                layout: &pipeline.get_bind_group_layout(0),
                entries: &[wgpu::BindGroupEntry {
                    binding: 0,
                    resource: wgpu::BindingResource::TextureView(&view),
                }],
            });
            (view, group)
        });
        Self {
            linear,
            size: (width, height),
            depth: attachment(device, DEPTH, width, height, samples, false),
            msaa: (samples > 1).then(|| attachment(device, format, width, height, samples, false)),
        }
    }
}

fn attachment(
    device: &Device,
    format: TextureFormat,
    width: u32,
    height: u32,
    samples: u32,
    sampled: bool,
) -> TextureView {
    let mut usage = TextureUsages::RENDER_ATTACHMENT;
    if sampled {
        usage |= TextureUsages::TEXTURE_BINDING;
    }
    device
        .create_texture(&wgpu::TextureDescriptor {
            label: Some("Tria render attachment"),
            size: extent(width, height),
            mip_level_count: 1,
            sample_count: samples,
            dimension: wgpu::TextureDimension::D2,
            format,
            usage,
            view_formats: &[],
        })
        .create_view(&Default::default())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn presentation_shader_validates() {
        let module = naga::front::wgsl::parse_str(PRESENT)
            .unwrap_or_else(|e| panic!("{}", e.emit_to_string(PRESENT)));
        naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::empty(),
        )
        .validate(&module)
        .unwrap();
        assert_eq!(module.entry_points.len(), 2);
    }
    #[test]
    fn wgsl_validates_without_an_adapter() {
        let module = naga::front::wgsl::parse_str(SOURCE)
            .unwrap_or_else(|e| panic!("{}", e.emit_to_string(SOURCE)));
        naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::empty(),
        )
        .validate(&module)
        .unwrap();
        assert_eq!(module.entry_points.len(), 4);
        assert_eq!(VERTEX[2].offset + 8, size_of::<Vertex>() as u64);
        assert_eq!(INSTANCE[9].offset + 16, size_of::<Instance>() as u64);
    }
}
