//! GPU resource cache (meshes with morph storage buffers, mipmapped anisotropic PBR textures,
//! dynamic storage/vertex buffers, and custom WGSL material pipeline cache).
use std::{
    collections::{HashMap, hash_map::Entry},
    sync::{Arc, Weak},
};

use bytemuck::{Pod, Zeroable};
use tria_geometry::MeshData;
use tria_render::{AddressMode, ColorSpace, CustomShaderSource, Frame, Texture};
use wgpu::util::DeviceExt;

use crate::{
    GpuError, Stats,
    gpu::extent,
    gpu_types_v5::CustomParamsUniformV5,
    pipeline::Pipelines,
    scene::{MaterialTexKey, Prepared, texture_wgpu_format},
};

/// 96-byte full PBR + Skinning + Vertex Color GPU vertex matching `clustered_pbr_v5.wgsl`
/// and `csm_shadow_v5.wgsl`. First 32 bytes (`position`, `normal`, `uv0`) also match
/// the locked Custom Shader vertex ABI directly.
#[derive(Clone, Copy, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct GpuVertex {
    pub position: [f32; 3],
    pub normal: [f32; 3],
    pub uv0: [f32; 2],
    pub tangent: [f32; 4],
    pub color: [f32; 4],
    pub joints: [u16; 4],
    pub weights: [f32; 4],
    pub uv1: [f32; 2],
}

pub(crate) struct GpuMesh {
    source: Weak<MeshData>,
    pub vertices: wgpu::Buffer,
    pub indices: wgpu::Buffer,
    pub morph_group: wgpu::BindGroup,
    pub count: u32,
}

impl GpuMesh {
    fn upload(
        device: &wgpu::Device,
        morph_layout: &wgpu::BindGroupLayout,
        source: &Arc<MeshData>,
    ) -> Result<Self, GpuError> {
        let v_count = source.vertices().len();
        check_buffer(device, v_count as u64 * size_of::<GpuVertex>() as u64)?;
        check_buffer(device, size_of_val(source.indices()) as u64)?;
        let count = u32::try_from(source.indices().len())
            .map_err(|_| GpuError::InvalidFrame("index count exceeds u32"))?;

        let tangents = source.tangents();
        let colors = source.colors();
        let joints = source.joints();
        let weights = source.weights();
        let uv1s = source.uv1();

        let data: Vec<GpuVertex> = source
            .vertices()
            .iter()
            .enumerate()
            .map(|(i, v)| GpuVertex {
                position: v.position.to_array(),
                normal: v.normal.to_array(),
                uv0: v.uv,
                tangent: tangents.map_or([0.0, 0.0, 0.0, 0.0], |ts| ts[i]),
                color: colors.map_or([1.0, 1.0, 1.0, 1.0], |cs| cs[i]),
                joints: joints.map_or([0, 0, 0, 0], |js| js[i]),
                weights: weights.map_or([0.0, 0.0, 0.0, 0.0], |ws| ws[i]),
                uv1: uv1s.map_or(v.uv, |u1| u1[i]),
            })
            .collect();

        let vertices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria GpuVertex buffer"),
            contents: bytemuck::cast_slice(&data),
            usage: wgpu::BufferUsages::VERTEX,
        });
        let indices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria index buffer"),
            contents: bytemuck::cast_slice(source.indices()),
            usage: wgpu::BufferUsages::INDEX,
        });

        // Pack per-vertex morph deltas (3 x vec4 per (target, vertex): pos, norm, tangent)
        let targets = source.morph_targets();
        let morph_data: Vec<[f32; 4]> = if targets.is_empty() || v_count == 0 {
            vec![[0.0; 4]; 3]
        } else {
            let mut packed = Vec::with_capacity(targets.len() * v_count * 3);
            for target in targets {
                for vi in 0..v_count {
                    let dp = target
                        .position_deltas
                        .get(vi)
                        .copied()
                        .unwrap_or([0.0; 3]);
                    let dn = target.normal_deltas.get(vi).copied().unwrap_or([0.0; 3]);
                    let dt = target.tangent_deltas.get(vi).copied().unwrap_or([0.0; 3]);
                    packed.push([dp[0], dp[1], dp[2], 0.0]);
                    packed.push([dn[0], dn[1], dn[2], 0.0]);
                    packed.push([dt[0], dt[1], dt[2], 0.0]);
                }
            }
            packed
        };
        check_buffer(device, size_of_val(morph_data.as_slice()) as u64)?;
        let morph_buf = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria morph target deltas"),
            contents: bytemuck::cast_slice(&morph_data),
            usage: wgpu::BufferUsages::STORAGE,
        });
        let morph_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria mesh morph bind group"),
            layout: morph_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: morph_buf.as_entire_binding(),
            }],
        });

        Ok(Self {
            source: Arc::downgrade(source),
            vertices,
            indices,
            morph_group,
            count,
        })
    }
}

struct GpuTexture {
    source: Weak<Texture>,
    _texture: wgpu::Texture,
    view: wgpu::TextureView,
    modes: [AddressMode; 2],
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct CustomPipelineKey {
    pub hash: u64,
    pub transparent: bool,
    pub double_sided: bool,
    pub sample_count: u32,
    pub format: wgpu::TextureFormat,
}

pub(crate) struct Cache {
    meshes: HashMap<usize, GpuMesh>,
    textures: HashMap<usize, GpuTexture>,
    material_groups: HashMap<MaterialTexKey, wgpu::BindGroup>,
    single_tex_groups: HashMap<usize, wgpu::BindGroup>,
    custom_tex_groups: HashMap<usize, wgpu::BindGroup>,
    custom_pipelines: HashMap<CustomPipelineKey, wgpu::RenderPipeline>,
    samplers: HashMap<[AddressMode; 2], wgpu::Sampler>,
    // Fallback 1x1 textures
    white_view: wgpu::TextureView,
    flat_normal_view: wgpu::TextureView,
    pub black_view: wgpu::TextureView,
    pub white_single_group: wgpu::BindGroup,
    // Dynamic per-frame storage/vertex buffers (auto-grown, retained across frames)
    pub draw_ids: wgpu::Buffer,
    pub draw_records: wgpu::Buffer,
    pub materials: wgpu::Buffer,
    pub skin_matrices: wgpu::Buffer,
    pub morph_weights: wgpu::Buffer,
    pub lights: wgpu::Buffer,
    pub cluster_cells: wgpu::Buffer,
    pub cluster_indices: wgpu::Buffer,
    pub custom_instances: wgpu::Buffer,
    pub custom_params: wgpu::Buffer,
    pub splat_instances: wgpu::Buffer,
    pub particle_instances: wgpu::Buffer,
    pub debug_lines: wgpu::Buffer,
    // Static unit quad buffer for splats and particles
    pub quad_vertices: wgpu::Buffer,
    pub quad_indices: wgpu::Buffer,
}

impl Cache {
    pub fn new(device: &wgpu::Device, queue: &wgpu::Queue, pipe: &Pipelines) -> Self {
        let default_modes = [AddressMode::Repeat; 2];
        let sampler = make_sampler(device, default_modes);
        let (_, white_view) =
            create_1x1_texture(device, queue, wgpu::TextureFormat::Rgba8UnormSrgb, [255; 4]);
        let (_, flat_normal_view) = create_1x1_texture(
            device,
            queue,
            wgpu::TextureFormat::Rgba8Unorm,
            [128, 128, 255, 255],
        );
        let (_, black_view) = create_1x1_texture(
            device,
            queue,
            wgpu::TextureFormat::Rgba8Unorm,
            [0, 0, 0, 255],
        );
        let white_single_group =
            single_texture_group(device, &pipe.single_tex_layout, &white_view, &sampler);

        let quad_corners: [[f32; 2]; 4] = [[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]];
        let quad_idx: [u16; 6] = [0, 1, 2, 0, 2, 3];
        let quad_vertices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria unit quad vertices"),
            contents: bytemuck::cast_slice(&quad_corners),
            usage: wgpu::BufferUsages::VERTEX,
        });
        let quad_indices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria unit quad indices"),
            contents: bytemuck::cast_slice(&quad_idx),
            usage: wgpu::BufferUsages::INDEX,
        });

        let custom_params = make_buffer(
            device,
            "Tria custom params",
            256,
            wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
        );

        Self {
            meshes: HashMap::new(),
            textures: HashMap::new(),
            material_groups: HashMap::new(),
            single_tex_groups: HashMap::new(),
            custom_tex_groups: HashMap::new(),
            custom_pipelines: HashMap::new(),
            samplers: HashMap::from([(default_modes, sampler)]),
            white_view,
            flat_normal_view,
            black_view,
            white_single_group,
            draw_ids: make_buffer(
                device,
                "Tria draw_ids",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            draw_records: make_buffer(
                device,
                "Tria draw_records",
                1024,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            materials: make_buffer(
                device,
                "Tria materials",
                1024,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            skin_matrices: make_buffer(
                device,
                "Tria skin_matrices",
                1024,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            morph_weights: make_buffer(
                device,
                "Tria morph_weights",
                256,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            lights: make_buffer(
                device,
                "Tria lights",
                1024,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            cluster_cells: make_buffer(
                device,
                "Tria cluster_cells",
                1024,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            cluster_indices: make_buffer(
                device,
                "Tria cluster_indices",
                1024,
                wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            ),
            custom_instances: make_buffer(
                device,
                "Tria custom_instances",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            custom_params,
            splat_instances: make_buffer(
                device,
                "Tria splat_instances",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            particle_instances: make_buffer(
                device,
                "Tria particle_instances",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            debug_lines: make_buffer(
                device,
                "Tria debug_lines",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            quad_vertices,
            quad_indices,
        }
    }

    pub fn white_view(&self) -> &wgpu::TextureView {
        &self.white_view
    }

    pub fn clear(&mut self) {
        self.meshes.clear();
        self.textures.clear();
        self.material_groups.clear();
        self.single_tex_groups.clear();
        self.custom_tex_groups.clear();
        self.custom_pipelines.clear();
    }

    pub fn update(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        pipe: &Pipelines,
        frame: &Frame,
        prepared: &mut Prepared,
    ) -> Result<bool, GpuError> {
        let prev_tex_len = self.textures.len();
        self.meshes.retain(|_, m| m.source.strong_count() != 0);
        self.textures.retain(|_, t| t.source.strong_count() != 0);
        if self.textures.len() != prev_tex_len {
            self.material_groups.clear();
            self.single_tex_groups.clear();
            self.custom_tex_groups.clear();
        }

        for draw in &frame.draws {
            if (draw.layer_mask & frame.layer_mask) == 0 || draw.mesh.indices().is_empty() {
                continue;
            }
            let mesh_key = Arc::as_ptr(&draw.mesh) as usize;
            if let Entry::Vacant(slot) = self.meshes.entry(mesh_key) {
                slot.insert(GpuMesh::upload(device, &pipe.morph_layout, &draw.mesh)?);
                prepared.stats.mesh_uploads += 1;
            }
            let m = &draw.material;
            for tex in [
                &m.texture,
                &m.normal_texture,
                &m.metallic_roughness_texture,
                &m.occlusion_texture,
                &m.emissive_texture,
            ]
            .into_iter()
            .flatten()
            {
                self.ensure_texture(device, queue, tex, &mut prepared.stats)?;
            }
        }
        for batch in &frame.particle_batches {
            if let Some(tex) = &batch.texture {
                self.ensure_texture(device, queue, tex, &mut prepared.stats)?;
            }
        }

        // Build material & single-texture bind groups for active batches
        for batch in prepared
            .batches
            .iter()
            .chain(prepared.line_batches.iter())
            .chain(prepared.point_batches.iter())
        {
            self.ensure_material_group(device, &pipe.material_layout, batch.key.textures);
            let base_key = batch.key.textures[0];
            if base_key != 0 {
                self.ensure_single_tex_group(device, &pipe.single_tex_layout, base_key);
            }
        }
        for pb in &prepared.particle_batches {
            if pb.texture_key != 0 {
                self.ensure_single_tex_group(device, &pipe.single_tex_layout, pb.texture_key);
            }
        }

        prepared.stats.resident_meshes = self.meshes.len();
        prepared.stats.resident_textures = self.textures.len();

        // Upload dynamic storage & vertex buffers; track if any storage buffer reallocated
        let draw_ids: Vec<u32> = (0..prepared.draw_records.len() as u32).collect();
        upload_buffer(
            device,
            queue,
            &mut self.draw_ids,
            "Tria draw_ids",
            wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&draw_ids),
        )?;

        let mut reallocated = false;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.draw_records,
            "Tria draw_records",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.draw_records),
        )?;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.materials,
            "Tria materials",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.materials),
        )?;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.skin_matrices,
            "Tria skin_matrices",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.skin_matrices),
        )?;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.morph_weights,
            "Tria morph_weights",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.morph_weights),
        )?;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.lights,
            "Tria lights",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.lights),
        )?;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.cluster_cells,
            "Tria cluster_cells",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.cluster_cells),
        )?;
        reallocated |= upload_buffer(
            device,
            queue,
            &mut self.cluster_indices,
            "Tria cluster_indices",
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            bytemuck::cast_slice(&prepared.cluster_indices),
        )?;

        if !prepared.custom_instances.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.custom_instances,
                "Tria custom_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytemuck::cast_slice(&prepared.custom_instances),
            )?;
            // 256-byte aligned dynamic uniform slots for CustomParamsUniformV5
            let stride = 256usize;
            let mut padded = vec![0u8; prepared.custom_params.len() * stride];
            for (i, params) in prepared.custom_params.iter().enumerate() {
                let bytes = bytemuck::bytes_of(params);
                padded[i * stride..i * stride + bytes.len()].copy_from_slice(bytes);
            }
            let params_reallocated = upload_buffer(
                device,
                queue,
                &mut self.custom_params,
                "Tria custom_params",
                wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
                &padded,
            )?;
            if params_reallocated {
                self.custom_tex_groups.clear();
            }
            for item in &prepared.custom_draws {
                self.ensure_custom_tex_group(device, &pipe.custom_params_layout, item.base_tex_key);
                self.ensure_custom_pipeline(
                    device,
                    pipe,
                    &item.shader,
                    item.transparent,
                    item.double_sided,
                )?;
            }
        }
        if !prepared.splat_instances.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.splat_instances,
                "Tria splat_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytemuck::cast_slice(&prepared.splat_instances),
            )?;
        }
        if !prepared.particle_instances.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.particle_instances,
                "Tria particle_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytemuck::cast_slice(&prepared.particle_instances),
            )?;
        }
        if !prepared.debug_line_vertices.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.debug_lines,
                "Tria debug_lines",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytemuck::cast_slice(&prepared.debug_line_vertices),
            )?;
        }

        Ok(reallocated)
    }

    fn ensure_texture(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        source: &Arc<Texture>,
        stats: &mut Stats,
    ) -> Result<(), GpuError> {
        let key = Arc::as_ptr(source) as usize;
        if let Entry::Vacant(slot) = self.textures.entry(key) {
            let (w, h) = (source.width(), source.height());
            crate::gpu::check_extent(device, w, h)?;
            let modes = source.address_modes();
            self.samplers
                .entry(modes)
                .or_insert_with(|| make_sampler(device, modes));
            let (texture, view) = upload_texture_with_mips(device, queue, source);
            slot.insert(GpuTexture {
                source: Arc::downgrade(source),
                _texture: texture,
                view,
                modes,
            });
            stats.texture_uploads += 1;
        }
        Ok(())
    }

    fn tex_view_and_sampler(
        &self,
        key: usize,
        is_normal_fallback: bool,
    ) -> (&wgpu::TextureView, &wgpu::Sampler) {
        let default_modes = [AddressMode::Repeat; 2];
        if key == 0 {
            let view = if is_normal_fallback {
                &self.flat_normal_view
            } else {
                &self.white_view
            };
            (view, &self.samplers[&default_modes])
        } else {
            let t = &self.textures[&key];
            (&t.view, &self.samplers[&t.modes])
        }
    }

    fn ensure_material_group(
        &mut self,
        device: &wgpu::Device,
        layout: &wgpu::BindGroupLayout,
        key: MaterialTexKey,
    ) {
        if self.material_groups.contains_key(&key) {
            return;
        }
        let (v0, s0) = self.tex_view_and_sampler(key[0], false);
        let (v1, s1) = self.tex_view_and_sampler(key[1], true);
        let (v2, s2) = self.tex_view_and_sampler(key[2], false);
        let (v3, s3) = self.tex_view_and_sampler(key[3], false);
        let (v4, s4) = self.tex_view_and_sampler(key[4], false);
        let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria 5-slot PBR textures"),
            layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: wgpu::BindingResource::TextureView(v0),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::Sampler(s0),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: wgpu::BindingResource::TextureView(v1),
                },
                wgpu::BindGroupEntry {
                    binding: 3,
                    resource: wgpu::BindingResource::Sampler(s1),
                },
                wgpu::BindGroupEntry {
                    binding: 4,
                    resource: wgpu::BindingResource::TextureView(v2),
                },
                wgpu::BindGroupEntry {
                    binding: 5,
                    resource: wgpu::BindingResource::Sampler(s2),
                },
                wgpu::BindGroupEntry {
                    binding: 6,
                    resource: wgpu::BindingResource::TextureView(v3),
                },
                wgpu::BindGroupEntry {
                    binding: 7,
                    resource: wgpu::BindingResource::Sampler(s3),
                },
                wgpu::BindGroupEntry {
                    binding: 8,
                    resource: wgpu::BindingResource::TextureView(v4),
                },
                wgpu::BindGroupEntry {
                    binding: 9,
                    resource: wgpu::BindingResource::Sampler(s4),
                },
            ],
        });
        self.material_groups.insert(key, group);
    }

    fn ensure_single_tex_group(
        &mut self,
        device: &wgpu::Device,
        layout: &wgpu::BindGroupLayout,
        key: usize,
    ) {
        if key == 0 || self.single_tex_groups.contains_key(&key) {
            return;
        }
        let (v, s) = self.tex_view_and_sampler(key, false);
        let g = single_texture_group(device, layout, v, s);
        self.single_tex_groups.insert(key, g);
    }

    fn ensure_custom_tex_group(
        &mut self,
        device: &wgpu::Device,
        layout: &wgpu::BindGroupLayout,
        tex_key: usize,
    ) {
        if self.custom_tex_groups.contains_key(&tex_key) {
            return;
        }
        let (v, s) = self.tex_view_and_sampler(tex_key, false);
        let g = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria custom material params+tex"),
            layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: wgpu::BindingResource::Buffer(wgpu::BufferBinding {
                        buffer: &self.custom_params,
                        offset: 0,
                        size: wgpu::BufferSize::new(size_of::<CustomParamsUniformV5>() as u64),
                    }),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::TextureView(v),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: wgpu::BindingResource::Sampler(s),
                },
            ],
        });
        self.custom_tex_groups.insert(tex_key, g);
    }

    fn ensure_custom_pipeline(
        &mut self,
        device: &wgpu::Device,
        pipe: &Pipelines,
        source: &CustomShaderSource,
        transparent: bool,
        double_sided: bool,
    ) -> Result<(), GpuError> {
        let key = CustomPipelineKey {
            hash: source.hash,
            transparent,
            double_sided,
            sample_count: pipe.samples,
            format: wgpu::TextureFormat::Rgba16Float,
        };
        if self.custom_pipelines.contains_key(&key) {
            return Ok(());
        }
        let pipeline = pipe.compile_custom_pipeline(device, source, transparent, double_sided)?;
        self.custom_pipelines.insert(key, pipeline);
        Ok(())
    }

    pub fn mesh(&self, key: usize) -> &GpuMesh {
        &self.meshes[&key]
    }

    pub fn material_group(&self, key: MaterialTexKey) -> &wgpu::BindGroup {
        &self.material_groups[&key]
    }

    pub fn single_tex_group(&self, key: usize) -> &wgpu::BindGroup {
        if key == 0 {
            &self.white_single_group
        } else {
            &self.single_tex_groups[&key]
        }
    }

    pub fn custom_tex_group(&self, key: usize) -> &wgpu::BindGroup {
        &self.custom_tex_groups[&key]
    }

    pub fn custom_pipeline(&self, key: CustomPipelineKey) -> &wgpu::RenderPipeline {
        &self.custom_pipelines[&key]
    }

    pub fn cached_custom_pipeline_count(&self) -> usize {
        self.custom_pipelines.len()
    }
}

fn make_buffer(
    device: &wgpu::Device,
    label: &str,
    size: u64,
    usage: wgpu::BufferUsages,
) -> wgpu::Buffer {
    device.create_buffer(&wgpu::BufferDescriptor {
        label: Some(label),
        size: size.max(16),
        usage,
        mapped_at_creation: false,
    })
}

fn upload_buffer(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
    buffer: &mut wgpu::Buffer,
    label: &str,
    usage: wgpu::BufferUsages,
    bytes: &[u8],
) -> Result<bool, GpuError> {
    let required = bytes.len() as u64;
    if required == 0 {
        return Ok(false);
    }
    let mut reallocated = false;
    if required > buffer.size() {
        check_buffer(device, required)?;
        let cap = required
            .next_power_of_two()
            .min(device.limits().max_buffer_size);
        *buffer = make_buffer(device, label, cap, usage);
        reallocated = true;
    }
    queue.write_buffer(buffer, 0, bytes);
    Ok(reallocated)
}

pub(crate) fn check_buffer(device: &wgpu::Device, size: u64) -> Result<(), GpuError> {
    let max = device.limits().max_buffer_size;
    if size > max {
        return Err(GpuError::BufferTooLarge { size, max });
    }
    Ok(())
}

fn create_1x1_texture(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
    format: wgpu::TextureFormat,
    pixel: [u8; 4],
) -> (wgpu::Texture, wgpu::TextureView) {
    let tex = device.create_texture(&wgpu::TextureDescriptor {
        label: Some("Tria fallback 1x1 texture"),
        size: extent(1, 1),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    });
    queue.write_texture(
        tex.as_image_copy(),
        &pixel,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(4),
            rows_per_image: Some(1),
        },
        tex.size(),
    );
    let view = tex.create_view(&Default::default());
    (tex, view)
}

fn upload_texture_with_mips(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
    source: &Texture,
) -> (wgpu::Texture, wgpu::TextureView) {
    let format = texture_wgpu_format(source.color_space());
    // Ensure a full mip pyramid is uploaded when dimensions > 1
    let owned_with_mips;
    let tex_ref = if source.mip_levels() == 1 && (source.width() > 1 || source.height() > 1) {
        let mut cloned = source.clone();
        cloned.generate_mipmaps();
        owned_with_mips = Some(cloned);
        owned_with_mips.as_ref().unwrap()
    } else {
        source
    };
    let mip_count = tex_ref.mip_levels();
    let texture = device.create_texture(&wgpu::TextureDescriptor {
        label: Some(match source.color_space() {
            ColorSpace::Srgb => "Tria sRGB texture",
            ColorSpace::Linear => "Tria linear texture",
        }),
        size: extent(source.width(), source.height()),
        mip_level_count: mip_count,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    });
    for level in 0..mip_count {
        if let Some((mw, mh, data)) = tex_ref.mip_level_data(level) {
            queue.write_texture(
                wgpu::TexelCopyTextureInfo {
                    texture: &texture,
                    mip_level: level,
                    origin: wgpu::Origin3d::ZERO,
                    aspect: wgpu::TextureAspect::All,
                },
                data,
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(4 * mw),
                    rows_per_image: Some(mh),
                },
                extent(mw, mh),
            );
        }
    }
    let view = texture.create_view(&Default::default());
    (texture, view)
}

pub(crate) fn single_texture_group(
    device: &wgpu::Device,
    layout: &wgpu::BindGroupLayout,
    view: &wgpu::TextureView,
    sampler: &wgpu::Sampler,
) -> wgpu::BindGroup {
    device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("Tria single texture and sampler"),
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

fn make_sampler(device: &wgpu::Device, modes: [AddressMode; 2]) -> wgpu::Sampler {
    let [u, v] = modes.map(|mode| match mode {
        AddressMode::Repeat => wgpu::AddressMode::Repeat,
        AddressMode::MirrorRepeat => wgpu::AddressMode::MirrorRepeat,
        AddressMode::ClampToEdge => wgpu::AddressMode::ClampToEdge,
    });
    device.create_sampler(&wgpu::SamplerDescriptor {
        label: Some("Tria anisotropic PBR sampler"),
        address_mode_u: u,
        address_mode_v: v,
        mag_filter: wgpu::FilterMode::Linear,
        min_filter: wgpu::FilterMode::Linear,
        mipmap_filter: wgpu::FilterMode::Linear,
        anisotropy_clamp: 8,
        ..Default::default()
    })
}
