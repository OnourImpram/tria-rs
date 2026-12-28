//! Gaussian clouds that stay on the GPU: two textures, a uniform and a drawing order.
use bytemuck::{Pod, Zeroable};
use tria_math::Vec3;
use tria_render::{Frame, PackedSplats, SplatCloudBatch, SplatSorter};
use wgpu::util::DeviceExt;

use crate::{
    GpuError,
    cache::Cache,
    gpu::{check_extent, extent},
    pipeline::DEPTH_FORMAT,
};

pub(crate) const SPLAT_CLOUD_WGSL: &str = include_str!("../shaders/splat_cloud.wgsl");

/// Texels in a row of the data textures, where the device allows it.
const ROW: u32 = 4096;

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
struct CloudUniform {
    clip_from_local: [f32; 16],
    camera: [f32; 4],
    viewport: [f32; 2],
    degree: u32,
    srgb: u32,
}

/// The one cloud of a frame that is drawn from the GPU. Several clouds, or a cloud among
/// projected batches, need one order for all of their splats and take the way of those batches.
pub(crate) fn resident(frame: &Frame) -> Option<&SplatCloudBatch> {
    match &frame.splat_clouds[..] {
        [cloud] if frame.splat_batches.is_empty() && !cloud.splats.is_empty() => Some(cloud),
        _ => None,
    }
}

/// Whether the textures of this cloud fit a device. If not, it is projected on the CPU.
pub(crate) fn fits(cloud: &SplatCloudBatch, side: u32) -> bool {
    let row = ROW.min(side) as usize;
    let texels = (2 * cloud.splats.len()).max(cloud.splats.harmonics().len());
    texels.div_ceil(row) <= side as usize
}

/// Smaller clouds are sorted here in less time than it takes to ask for it.
const WORTH_ASKING: usize = 1 << 15;
/// Cosine of the largest turn, about 12 degrees, after which an old order may still be shown.
const STALE: f32 = 0.978;

/// A drawing order that a cloud needs, see [`crate::Renderer::take_splat_sort`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SplatSort {
    /// Names the splats. Another cloud, or the same one changed, has another number.
    pub cloud: u64,
    /// Depth grows along this direction, in the space of the cloud. Its length is 1.
    pub axis: [f32; 3],
}

/// When and where the splats of a frame are sorted.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Sorting {
    /// To the end, before the frame is drawn.
    Now,
    /// Before the frame, a large cloud in parts over a few frames.
    Here,
    /// By the program, which brings the order when it has it.
    Elsewhere,
}

/// Pipeline and data of the resident cloud, made with the first one.
pub(crate) struct CloudRenderer {
    pipeline: wgpu::RenderPipeline,
    samples: u32,
    module: wgpu::ShaderModule,
    format: wgpu::TextureFormat,
    layout: wgpu::BindGroupLayout,
    uniform: wgpu::Buffer,
    data: Option<CloudData>,
    /// Uploads of splats and of orders, for tests.
    #[cfg(test)]
    pub(crate) uploads: (u32, u32),
}

struct CloudData {
    revisions: (u64, u64),
    count: u32,
    group: wgpu::BindGroup,
    order: wgpu::Buffer,
    sorter: SplatSorter,
    splats: PackedSplats,
    /// The direction of an order that came from elsewhere, while it is the one that is drawn.
    brought: Option<Vec3>,
    wanted: Option<Vec3>,
    /// What the program was asked for and has not brought yet.
    asked: Option<Vec3>,
}

impl CloudData {
    /// Sorts, or asks for it. Tells whether the sorter has a new order.
    fn sort(&mut self, axis: Vec3, sorting: Sorting) -> bool {
        self.wanted = None;
        if sorting == Sorting::Elsewhere
            && self.splats.len() >= WORTH_ASKING
            && let Some(drawn) = self.brought.or(self.sorter.sorted_along())
            && drawn.dot(axis) > STALE
        {
            self.wanted = (drawn != axis).then_some(axis);
            return false;
        }
        self.asked = None;
        if self.brought.take().is_some() {
            // The order of the sorter is not the one in the buffer.
            self.sorter = SplatSorter::default();
        }
        if sorting == Sorting::Now {
            self.sorter.sort_now(&self.splats, axis)
        } else {
            self.sorter.update(&self.splats, axis)
        }
    }
}

impl CloudRenderer {
    pub(crate) fn new(device: &wgpu::Device, format: wgpu::TextureFormat, samples: u32) -> Self {
        let vertex = wgpu::ShaderStages::VERTEX;
        let texture = |binding| wgpu::BindGroupLayoutEntry {
            binding,
            visibility: vertex,
            ty: wgpu::BindingType::Texture {
                sample_type: wgpu::TextureSampleType::Uint,
                view_dimension: wgpu::TextureViewDimension::D2,
                multisampled: false,
            },
            count: None,
        };
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria splat cloud layout"),
            entries: &[
                wgpu::BindGroupLayoutEntry {
                    binding: 0,
                    visibility: vertex,
                    ty: wgpu::BindingType::Buffer {
                        ty: wgpu::BufferBindingType::Uniform,
                        has_dynamic_offset: false,
                        min_binding_size: None,
                    },
                    count: None,
                },
                texture(1),
                texture(2),
            ],
        });
        let module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria splat cloud shader"),
            source: wgpu::ShaderSource::Wgsl(SPLAT_CLOUD_WGSL.into()),
        });
        let pipeline = cloud_pipeline(device, &layout, &module, format, samples);
        let uniform = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("Tria splat cloud uniform"),
            size: size_of::<CloudUniform>() as u64,
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        Self {
            pipeline,
            samples,
            module,
            format,
            layout,
            uniform,
            data: None,
            #[cfg(test)]
            uploads: (0, 0),
        }
    }

    /// Draws from now on to a picture of so many samples.
    pub(crate) fn set_samples(&mut self, device: &wgpu::Device, samples: u32) {
        if self.samples != samples {
            self.pipeline =
                cloud_pipeline(device, &self.layout, &self.module, self.format, samples);
            self.samples = samples;
        }
    }

    /// Brings the textures, the order and the uniform up to date for this frame.
    pub(crate) fn prepare(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        frame: &Frame,
        cloud: &SplatCloudBatch,
        viewport: [u32; 2],
        sorting: Sorting,
    ) -> Result<(), GpuError> {
        let view = cloud
            .view(frame.view_projection, frame.eye)
            .ok_or(GpuError::InvalidFrame("no view of the splat cloud"))?;
        let splats = &cloud.splats;
        let revisions = (splats.words().revision(), splats.harmonics().revision());
        let mut data = match self.data.take() {
            Some(data) if data.revisions == revisions => data,
            old => {
                // Free the old cloud before the new one is there.
                drop(old);
                #[cfg(test)]
                {
                    self.uploads.0 += 1;
                }
                self.upload(device, queue, cloud, revisions)?
            }
        };
        if data.sort(view.axis, sorting) {
            queue.write_buffer(&data.order, 0, bytemuck::cast_slice(data.sorter.order()));
            #[cfg(test)]
            {
                self.uploads.1 += 1;
            }
        }
        self.data = Some(data);
        let uniform = CloudUniform {
            clip_from_local: view.clip_from_local.elements,
            camera: view.camera,
            viewport: viewport.map(|v| v.max(1) as f32),
            degree: splats.degree().into(),
            srgb: cloud.srgb.into(),
        };
        queue.write_buffer(&self.uniform, 0, bytemuck::bytes_of(&uniform));
        Ok(())
    }

    fn upload(
        &self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        cloud: &SplatCloudBatch,
        revisions: (u64, u64),
    ) -> Result<CloudData, GpuError> {
        let splats = &cloud.splats;
        let words: &[[u32; 4]] = bytemuck::cast_slice(splats.words());
        let words = data_texture(device, queue, "Tria splats", words)?;
        let harmonics = data_texture(device, queue, "Tria splat harmonics", splats.harmonics())?;
        let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria splat cloud group"),
            layout: &self.layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: self.uniform.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::TextureView(&words),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: wgpu::BindingResource::TextureView(&harmonics),
                },
            ],
        });
        let order = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("Tria splat order"),
            size: 4 * splats.len() as u64,
            usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        Ok(CloudData {
            revisions,
            count: splats.len() as u32,
            group,
            order,
            sorter: SplatSorter::default(),
            splats: splats.clone(),
            brought: None,
            wanted: None,
            asked: None,
        })
    }

    /// The order that the last frame could have used, unless one is on its way.
    pub(crate) fn take_sort(&mut self) -> Option<SplatSort> {
        let data = self.data.as_mut()?;
        if data.asked.is_some() {
            return None;
        }
        let axis = data.wanted.take()?;
        data.asked = Some(axis);
        Some(SplatSort {
            cloud: data.revisions.0,
            axis: axis.to_array(),
        })
    }

    pub(crate) fn centers(&self) -> Vec<f32> {
        self.data
            .as_ref()
            .map_or_else(Vec::new, |data| data.splats.centers().flatten().collect())
    }

    pub(crate) fn bring_order(
        &mut self,
        queue: &wgpu::Queue,
        sort: SplatSort,
        order: &[u32],
    ) -> bool {
        let Some(data) = self.data.as_mut() else {
            return false;
        };
        let axis = Vec3::new(sort.axis[0], sort.axis[1], sort.axis[2]);
        // A cut to another view may have made an older question pointless.
        if data.revisions.0 != sort.cloud || data.asked != Some(axis) {
            return false;
        }
        data.asked = None;
        if !is_order(order, data.count as usize) {
            return false;
        }
        queue.write_buffer(&data.order, 0, bytemuck::cast_slice(order));
        data.brought = Some(axis);
        true
    }

    pub(crate) fn draw(&self, pass: &mut wgpu::RenderPass<'_>, cache: &Cache) {
        let Some(data) = &self.data else { return };
        pass.set_pipeline(&self.pipeline);
        pass.set_bind_group(0, &data.group, &[]);
        pass.set_vertex_buffer(0, cache.quad_vertices.slice(..));
        pass.set_vertex_buffer(1, data.order.slice(..));
        pass.set_index_buffer(cache.quad_indices.slice(..), wgpu::IndexFormat::Uint16);
        pass.draw_indexed(0..6, 0, 0..data.count);
    }
}

fn cloud_pipeline(
    device: &wgpu::Device,
    layout: &wgpu::BindGroupLayout,
    module: &wgpu::ShaderModule,
    format: wgpu::TextureFormat,
    samples: u32,
) -> wgpu::RenderPipeline {
    let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
        label: Some("Tria splat cloud pipeline layout"),
        bind_group_layouts: &[layout],
        push_constant_ranges: &[],
    });
    device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: Some("Tria splat cloud"),
        layout: Some(&pipeline_layout),
        vertex: wgpu::VertexState {
            module,
            entry_point: Some("vs_cloud"),
            compilation_options: Default::default(),
            buffers: &[
                wgpu::VertexBufferLayout {
                    array_stride: 8,
                    step_mode: wgpu::VertexStepMode::Vertex,
                    attributes: &wgpu::vertex_attr_array![0 => Float32x2],
                },
                wgpu::VertexBufferLayout {
                    array_stride: 4,
                    step_mode: wgpu::VertexStepMode::Instance,
                    attributes: &wgpu::vertex_attr_array![1 => Uint32],
                },
            ],
        },
        primitive: wgpu::PrimitiveState::default(),
        depth_stencil: Some(wgpu::DepthStencilState {
            format: DEPTH_FORMAT,
            depth_write_enabled: false,
            depth_compare: wgpu::CompareFunction::Less,
            stencil: Default::default(),
            bias: Default::default(),
        }),
        multisample: wgpu::MultisampleState {
            count: samples,
            ..Default::default()
        },
        fragment: Some(wgpu::FragmentState {
            module,
            entry_point: Some("fs_cloud"),
            compilation_options: Default::default(),
            targets: &[Some(wgpu::ColorTargetState {
                format,
                blend: Some(wgpu::BlendState::PREMULTIPLIED_ALPHA_BLENDING),
                write_mask: wgpu::ColorWrites::ALL,
            })],
        }),
        multiview: None,
        cache: None,
    })
}

/// Whether each number below `count` is there once.
fn is_order(order: &[u32], count: usize) -> bool {
    if order.len() != count {
        return false;
    }
    let mut seen = vec![false; count];
    let mut first = |i: &u32| {
        let seen = seen.get_mut(*i as usize);
        seen.is_some_and(|seen| !std::mem::replace(seen, true))
    };
    order.iter().all(&mut first)
}

fn data_texture(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
    label: &str,
    texels: &[[u32; 4]],
) -> Result<wgpu::TextureView, GpuError> {
    let row = ROW.min(device.limits().max_texture_dimension_2d) as usize;
    let height = texels.len().div_ceil(row).max(1);
    check_extent(device, row as u32, height as u32)?;
    let mut padded = Vec::with_capacity(row * height);
    padded.extend_from_slice(texels);
    padded.resize(row * height, [0; 4]);
    let texture = device.create_texture_with_data(
        queue,
        &wgpu::TextureDescriptor {
            label: Some(label),
            size: extent(row as u32, height as u32),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba32Uint,
            usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
            view_formats: &[],
        },
        wgpu::util::TextureDataOrder::LayerMajor,
        bytemuck::cast_slice(&padded),
    );
    Ok(texture.create_view(&Default::default()))
}

#[cfg(test)]
#[path = "splat_cloud_tests.rs"]
mod tests;
