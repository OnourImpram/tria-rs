//! GPU resources whose lifetime follows shared CPU assets.
use std::{
    collections::{HashMap, hash_map::Entry},
    sync::{Arc, Weak},
};

use bytemuck::{Pod, Zeroable};
use tria_geometry::MeshData;
use tria_render::{Frame, Texture};
use wgpu::util::DeviceExt;

use crate::{
    GpuError, Stats,
    gpu::extent,
    scene::{Instance, Key},
};

#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct Vertex {
    position: [f32; 3],
    normal: [f32; 3],
    uv: [f32; 2],
}

pub(crate) struct GpuMesh {
    source: Weak<MeshData>,
    pub vertices: wgpu::Buffer,
    pub indices: wgpu::Buffer,
    pub count: u32,
}

impl GpuMesh {
    fn upload(device: &wgpu::Device, source: &Arc<MeshData>) -> Result<Self, GpuError> {
        check_buffer(
            device,
            source.vertices().len() as u64 * size_of::<Vertex>() as u64,
        )?;
        check_buffer(device, size_of_val(source.indices()) as u64)?;
        let count = u32::try_from(source.indices().len())
            .map_err(|_| GpuError::InvalidFrame("index count exceeds u32"))?;
        let data = source
            .vertices()
            .iter()
            .map(|v| Vertex {
                position: v.position.to_array(),
                normal: v.normal.to_array(),
                uv: v.uv,
            })
            .collect::<Vec<_>>();
        let vertices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria vertices"),
            contents: bytemuck::cast_slice(&data),
            usage: wgpu::BufferUsages::VERTEX,
        });
        let indices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria indices"),
            contents: bytemuck::cast_slice(source.indices()),
            usage: wgpu::BufferUsages::INDEX,
        });
        Ok(Self {
            source: Arc::downgrade(source),
            vertices,
            indices,
            count,
        })
    }
}

struct GpuTexture {
    source: Weak<Texture>,
    group: wgpu::BindGroup,
}

pub(crate) struct Cache {
    meshes: HashMap<usize, GpuMesh>,
    textures: HashMap<usize, GpuTexture>,
    white: wgpu::BindGroup,
    samplers: HashMap<[tria_render::AddressMode; 2], wgpu::Sampler>,
    pub instances: wgpu::Buffer,
}

impl Cache {
    pub fn new(device: &wgpu::Device, queue: &wgpu::Queue, layout: &wgpu::BindGroupLayout) -> Self {
        let modes = [tria_render::AddressMode::Repeat; 2];
        let sampler = make_sampler(device, modes);
        Self {
            meshes: HashMap::new(),
            textures: HashMap::new(),
            white: upload_texture(device, queue, layout, &sampler, 1, 1, &[255; 4]),
            samplers: HashMap::from([(modes, sampler)]),
            instances: instance_buffer(device, size_of::<Instance>() as u64),
        }
    }

    pub fn clear(&mut self) {
        self.meshes.clear();
        self.textures.clear();
    }

    pub fn update(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        layout: &wgpu::BindGroupLayout,
        frame: &Frame,
        instances: &[Instance],
        stats: &mut Stats,
    ) -> Result<(), GpuError> {
        self.meshes.retain(|_, m| m.source.strong_count() != 0);
        self.textures.retain(|_, t| t.source.strong_count() != 0);
        for draw in &frame.draws {
            if draw.mesh.indices().is_empty() {
                continue;
            }
            let key = Key::from(draw);
            if let Entry::Vacant(slot) = self.meshes.entry(key.mesh) {
                slot.insert(GpuMesh::upload(device, &draw.mesh)?);
                stats.mesh_uploads += 1;
            }
            if let (Some(source), Entry::Vacant(slot)) =
                (&draw.material.texture, self.textures.entry(key.texture))
            {
                let (w, h) = (source.width(), source.height());
                crate::gpu::check_extent(device, w, h)?;
                let modes = source.address_modes();
                let sampler = self
                    .samplers
                    .entry(modes)
                    .or_insert_with(|| make_sampler(device, modes));
                let group = upload_texture(device, queue, layout, sampler, w, h, source.rgba());
                slot.insert(GpuTexture {
                    source: Arc::downgrade(source),
                    group,
                });
                stats.texture_uploads += 1;
            }
        }
        stats.resident_meshes = self.meshes.len();
        stats.resident_textures = self.textures.len();
        let bytes = bytemuck::cast_slice(instances);
        let required = bytes.len() as u64;
        if required > self.instances.size() {
            check_buffer(device, required)?;
            let capacity = required
                .next_power_of_two()
                .min(device.limits().max_buffer_size);
            self.instances = instance_buffer(device, capacity);
        }
        if !bytes.is_empty() {
            queue.write_buffer(&self.instances, 0, bytes);
        }
        Ok(())
    }

    pub fn get(&self, key: Key) -> (&GpuMesh, &wgpu::BindGroup) {
        let texture = if key.texture == 0 {
            &self.white
        } else {
            &self.textures[&key.texture].group
        };
        (&self.meshes[&key.mesh], texture)
    }
}

fn instance_buffer(device: &wgpu::Device, size: u64) -> wgpu::Buffer {
    device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("Tria instance stream"),
        size,
        usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    })
}

pub(crate) fn check_buffer(device: &wgpu::Device, size: u64) -> Result<(), GpuError> {
    let max = device.limits().max_buffer_size;
    if size > max {
        return Err(GpuError::BufferTooLarge { size, max });
    }
    Ok(())
}

fn upload_texture(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
    layout: &wgpu::BindGroupLayout,
    sampler: &wgpu::Sampler,
    width: u32,
    height: u32,
    bytes: &[u8],
) -> wgpu::BindGroup {
    let texture = device.create_texture(&wgpu::TextureDescriptor {
        label: Some("Tria sRGB base color"),
        size: extent(width, height),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: wgpu::TextureFormat::Rgba8UnormSrgb,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    });
    // Queue writes accept tightly packed rows. Only encoder copies need padding.
    queue.write_texture(
        texture.as_image_copy(),
        bytes,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(4 * width),
            rows_per_image: Some(height),
        },
        texture.size(),
    );
    let view = texture.create_view(&Default::default());
    texture_group(device, layout, &view, sampler)
}

pub(crate) fn texture_group(
    device: &wgpu::Device,
    layout: &wgpu::BindGroupLayout,
    view: &wgpu::TextureView,
    sampler: &wgpu::Sampler,
) -> wgpu::BindGroup {
    device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("Tria texture and sampler"),
        layout,
        entries: &[
            wgpu::BindGroupEntry {
                binding: 0,
                resource: wgpu::BindingResource::TextureView(view),
            },
            wgpu::BindGroupEntry {
                binding: 1,
                resource: wgpu::BindingResource::Sampler(sampler),
            },
        ],
    })
}

fn make_sampler(device: &wgpu::Device, modes: [tria_render::AddressMode; 2]) -> wgpu::Sampler {
    use tria_render::AddressMode;
    let [u, v] = modes.map(|mode| match mode {
        AddressMode::Repeat => wgpu::AddressMode::Repeat,
        AddressMode::MirrorRepeat => wgpu::AddressMode::MirrorRepeat,
        AddressMode::ClampToEdge => wgpu::AddressMode::ClampToEdge,
    });
    device.create_sampler(&wgpu::SamplerDescriptor {
        label: Some("Tria base color sampler"),
        address_mode_u: u,
        address_mode_v: v,
        mag_filter: wgpu::FilterMode::Linear,
        min_filter: wgpu::FilterMode::Linear,
        ..Default::default()
    })
}
