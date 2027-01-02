//! GPU resource cache (meshes with morph storage buffers, mipmapped anisotropic PBR textures,
//! dynamic storage/vertex buffers, and custom WGSL material pipeline cache).
use std::{
    borrow::Cow,
    collections::{HashMap, hash_map::Entry},
    sync::{Arc, Weak},
};

use bytemuck::{Pod, Zeroable};
use tria_geometry::{MeshData, Topology};
use tria_render::{
    AddressMode, ColorSpace, CustomShaderSource, Frame, ShadingModel, Texture, TextureFilter,
};
use wgpu::util::DeviceExt;

use crate::{
    GpuError, Stats,
    draw_upload::{DrawRecordMirror, SequentialIds},
    gpu::{check_extent, extent},
    gpu_types_v4::GpuLightV4,
    gpu_types_v5::{CustomParamsUniformV5, DrawRecordV5, PhysicalMaterialUniformV5},
    material_groups::MaterialGroups,
    pipeline::Pipelines,
    scene::{MaterialTexKey, Prepared, texture_wgpu_format},
    shader_compose::{DATA_TEX_WIDTH, RenderTier},
};

// R103 TEST-ONLY observer of actual splat queue-write arguments.
#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) struct R103SplatUpload {
    pub offset: u64,
    pub capacity: u64,
    pub bytes: Vec<u8>,
}

#[cfg(all(test, not(target_arch = "wasm32")))]
thread_local! {
    static R103_SPLAT_UPLOADS: std::cell::RefCell<Option<Vec<R103SplatUpload>>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r103_start_splat_uploads() {
    R103_SPLAT_UPLOADS.with(|slot| assert!(slot.replace(Some(Vec::new())).is_none()));
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r103_take_splat_uploads() -> Vec<R103SplatUpload> {
    R103_SPLAT_UPLOADS.with(|slot| slot.take().expect("R103 active observation"))
}

#[cfg(all(test, not(target_arch = "wasm32")))]
fn r103_record_splat_upload(offset: u64, capacity: u64, bytes: &[u8]) {
    R103_SPLAT_UPLOADS.with(|slot| {
        if let Some(trace) = slot.borrow_mut().as_mut() {
            trace.push(R103SplatUpload {
                offset,
                capacity,
                bytes: bytes.to_vec(),
            });
        }
    });
}

// R102 TEST-ONLY observer of actual particle queue-write arguments.
#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) struct R102ParticleUpload {
    pub offset: u64,
    pub capacity: u64,
    pub bytes: Vec<u8>,
}

#[cfg(all(test, not(target_arch = "wasm32")))]
thread_local! {
    static R102_PARTICLE_UPLOADS: std::cell::RefCell<Option<Vec<R102ParticleUpload>>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r102_start_particle_uploads() {
    R102_PARTICLE_UPLOADS.with(|trace| assert!(trace.replace(Some(Vec::new())).is_none()));
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r102_take_particle_uploads() -> Vec<R102ParticleUpload> {
    R102_PARTICLE_UPLOADS.with(|trace| trace.take().expect("R102 observation active"))
}

#[cfg(all(test, not(target_arch = "wasm32")))]
fn r102_record_particle_upload(offset: u64, capacity: u64, bytes: &[u8]) {
    R102_PARTICLE_UPLOADS.with(|trace| {
        if let Some(calls) = trace.borrow_mut().as_mut() {
            calls.push(R102ParticleUpload {
                offset,
                capacity,
                bytes: bytes.to_vec(),
            });
        }
    });
}

// R101 TEST-ONLY observer. Records the actual Full skin queue-write arguments
// after the queue call, no production counters or behavior changes.
#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) struct R101SkinUpload {
    pub offset: u64,
    pub capacity: u64,
    pub bytes: Vec<u8>,
}

#[cfg(all(test, not(target_arch = "wasm32")))]
thread_local! {
    static R101_SKIN_UPLOADS: std::cell::RefCell<Option<Vec<R101SkinUpload>>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r101_start_skin_uploads() {
    R101_SKIN_UPLOADS.with(|trace| assert!(trace.replace(Some(Vec::new())).is_none()));
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r101_take_skin_uploads() -> Vec<R101SkinUpload> {
    R101_SKIN_UPLOADS.with(|trace| trace.take().expect("R101 observation active"))
}

#[cfg(all(test, not(target_arch = "wasm32")))]
fn r101_record_skin_upload(offset: u64, capacity: u64, bytes: &[u8]) {
    R101_SKIN_UPLOADS.with(|trace| {
        if let Some(calls) = trace.borrow_mut().as_mut() {
            calls.push(R101SkinUpload {
                offset,
                capacity,
                bytes: bytes.to_vec(),
            });
        }
    });
}
// R79 TEST-ONLY observer of the actual native material queue-write calls.
// No production counter, no changes to admission, upload, cache or shaders.
#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) struct R79MaterialUpload {
    pub offset: u64,
    pub capacity: u64,
    pub extent: [u32; 2],
    pub bytes: Vec<u8>,
}

#[cfg(all(test, not(target_arch = "wasm32")))]
thread_local! {
    static R79_MATERIAL_UPLOADS: std::cell::RefCell<Option<Vec<R79MaterialUpload>>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r79_start_material_uploads() {
    R79_MATERIAL_UPLOADS.with(|trace| {
        assert!(trace.replace(Some(Vec::new())).is_none());
    });
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r79_take_material_uploads() -> Vec<R79MaterialUpload> {
    R79_MATERIAL_UPLOADS.with(|trace| trace.take().expect("R79 material observation active"))
}

#[cfg(all(test, not(target_arch = "wasm32")))]
fn r79_record_material_upload(offset: u64, capacity: u64, extent: [u32; 2], bytes: &[u8]) {
    R79_MATERIAL_UPLOADS.with(|trace| {
        if let Some(calls) = trace.borrow_mut().as_mut() {
            calls.push(R79MaterialUpload {
                offset,
                capacity,
                extent,
                bytes: bytes.to_vec(),
            });
        }
    });
}

// R87 TEST-ONLY observation of the actual cluster/light queue-write arguments.
// No production counters, shader, allocation, cache or submission change.
#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) struct R87ClusterUpload {
    pub slot: &'static str,
    pub capacity: u64,
    pub offset: u64,
    pub extent: [u32; 2],
    pub bytes: Vec<u8>,
}

#[cfg(all(test, not(target_arch = "wasm32")))]
thread_local! {
    static R87_CLUSTER_UPLOADS: std::cell::RefCell<Option<Vec<R87ClusterUpload>>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r87_start_cluster_uploads() {
    R87_CLUSTER_UPLOADS.with(|trace| {
        assert!(trace.replace(Some(Vec::new())).is_none());
    });
}

#[cfg(all(test, not(target_arch = "wasm32")))]
pub(crate) fn r87_take_cluster_uploads() -> Vec<R87ClusterUpload> {
    R87_CLUSTER_UPLOADS.with(|trace| trace.take().expect("R87 cluster observation active"))
}

#[cfg(all(test, not(target_arch = "wasm32")))]
fn r87_record_cluster_upload(label: &str, capacity: u64, extent: [u32; 2], bytes: &[u8]) {
    let slot = match label {
        "Tria lights" | "Tria lights tex" => "lights",
        "Tria cluster_cells" | "Tria cluster_cells tex" => "cells",
        "Tria cluster_indices" | "Tria cluster_indices tex" => "indices",
        _ => return,
    };
    R87_CLUSTER_UPLOADS.with(|trace| {
        if let Some(calls) = trace.borrow_mut().as_mut() {
            calls.push(R87ClusterUpload {
                slot,
                capacity,
                offset: 0,
                extent,
                bytes: bytes.to_vec(),
            });
        }
    });
}

/// 2D-wrapped unfilterable `Rgba32Float` data texture backing Tier 1 (`WebGl2Downlevel`)
/// frame tables without storage buffers (`width <= 2048`, `coord = (idx & 2047, idx >> 11)`).
pub(crate) struct DataTexture2D {
    texture: wgpu::Texture,
    pub view: wgpu::TextureView,
    width: u32,
    height: u32,
}

impl DataTexture2D {
    fn alloc(
        device: &wgpu::Device,
        label: &str,
        width: u32,
        height: u32,
    ) -> Result<Self, GpuError> {
        check_extent(device, width, height)?;
        let texture = device.create_texture(&wgpu::TextureDescriptor {
            label: Some(label),
            size: extent(width, height),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba32Float,
            usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
            view_formats: &[],
        });
        let view = texture.create_view(&Default::default());
        Ok(Self {
            texture,
            view,
            width,
            height,
        })
    }

    fn new_from_texels(
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        label: &str,
        texels: &[[f32; 4]],
    ) -> Result<Self, GpuError> {
        let mut dt = Self::alloc(device, label, 16, 1)?;
        dt.upload(device, queue, label, texels)?;
        Ok(dt)
    }

    fn upload(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        label: &str,
        texels: &[[f32; 4]],
    ) -> Result<bool, GpuError> {
        if texels.is_empty() {
            return Ok(false);
        }
        let needed = u32::try_from(texels.len())
            .map_err(|_| GpuError::InvalidFrame("data texture texel count exceeds u32"))?;
        let (req_w, req_h) = if needed <= DATA_TEX_WIDTH {
            (needed.next_power_of_two().clamp(16, DATA_TEX_WIDTH), 1)
        } else {
            (DATA_TEX_WIDTH, needed.div_ceil(DATA_TEX_WIDTH))
        };
        let mut reallocated = false;
        if req_w > self.width || req_h > self.height {
            let new_w = if req_h > 1 {
                DATA_TEX_WIDTH
            } else {
                req_w.max(self.width)
            };
            let new_h = req_h.max(self.height).next_power_of_two();
            *self = Self::alloc(device, label, new_w, new_h)?;
            reallocated = true;
        }
        if req_h == 1 {
            queue.write_texture(
                self.texture.as_image_copy(),
                bytemuck::cast_slice(texels),
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(needed * 16),
                    rows_per_image: Some(1),
                },
                extent(needed, 1),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r87_record_cluster_upload(
                label,
                u64::from(self.width) * u64::from(self.height) * 16,
                [needed, 1],
                bytemuck::cast_slice(texels),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            if label == "Tria materials tex" {
                r79_record_material_upload(
                    0,
                    u64::from(self.width) * u64::from(self.height) * 16,
                    [needed, 1],
                    bytemuck::cast_slice(texels),
                );
            }
        } else {
            let total = (DATA_TEX_WIDTH as usize) * (req_h as usize);
            let mut padded = Vec::with_capacity(total);
            padded.extend_from_slice(texels);
            padded.resize(total, [0.0; 4]);
            queue.write_texture(
                self.texture.as_image_copy(),
                bytemuck::cast_slice(&padded),
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(DATA_TEX_WIDTH * 16),
                    rows_per_image: Some(req_h),
                },
                extent(DATA_TEX_WIDTH, req_h),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            r87_record_cluster_upload(
                label,
                u64::from(self.width) * u64::from(self.height) * 16,
                [DATA_TEX_WIDTH, req_h],
                bytemuck::cast_slice(&padded),
            );
            #[cfg(all(test, not(target_arch = "wasm32")))]
            if label == "Tria materials tex" {
                r79_record_material_upload(
                    0,
                    u64::from(self.width) * u64::from(self.height) * 16,
                    [DATA_TEX_WIDTH, req_h],
                    bytemuck::cast_slice(&padded),
                );
            }
        }
        Ok(reallocated)
    }
}

pub(crate) struct StorageBufferSet {
    pub draw_records: wgpu::Buffer,
    pub materials: wgpu::Buffer,
    pub skin_matrices: wgpu::Buffer,
    pub morph_weights: wgpu::Buffer,
    pub lights: wgpu::Buffer,
    pub cluster_cells: wgpu::Buffer,
    pub cluster_indices: wgpu::Buffer,
}

pub(crate) struct DataTextureSet {
    pub draw_records: DataTexture2D,
    pub materials: DataTexture2D,
    pub skin_matrices: DataTexture2D,
    pub morph_weights: DataTexture2D,
    pub lights: DataTexture2D,
    pub cluster_cells: DataTexture2D,
    pub cluster_indices: DataTexture2D,
}

pub(crate) enum FrameDataStore {
    StorageBuffers(Box<StorageBufferSet>),
    DataTextures(Box<DataTextureSet>),
}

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

// Capture the primary sampling coordinates and the private complementary stream
// for built-in PBR. Custom vertices only consume the unchanged first 32 bytes;
// the optional raw MASK line buffer replaces both raw-unused UVs below.
fn source_vertex(source: &MeshData) -> impl Fn(usize) -> GpuVertex + '_ {
    let vertices = source.vertices();
    let tangents = source.tangents();
    let colors = source.colors();
    let joints = source.joints();
    let weights = source.weights();
    let secondary_uvs = source.secondary_sampling_uv();
    move |i| {
        let v = &vertices[i];
        GpuVertex {
            position: v.position.to_array(),
            normal: v.normal.to_array(),
            uv0: v.uv,
            tangent: tangents.map_or([0.0, 0.0, 0.0, 0.0], |ts| ts[i]),
            color: colors.map_or([1.0, 1.0, 1.0, 1.0], |cs| cs[i]),
            joints: joints.map_or([0, 0, 0, 0], |js| js[i]),
            weights: weights.map_or([0.0, 0.0, 0.0, 0.0], |ws| ws[i]),
            uv1: secondary_uvs.map_or(v.uv, |uvs| uvs[i]),
        }
    }
}

fn raw_mask_line_bytes(count: u64, max_bytes: u64) -> Result<u64, GpuError> {
    if count == 0 || !count.is_multiple_of(2) || count > u64::from(u32::MAX) {
        return Err(GpuError::InvalidFrame("invalid raw MASK line vertex count"));
    }
    let bytes = count
        .checked_mul(size_of::<GpuVertex>() as u64)
        .ok_or(GpuError::InvalidFrame("raw MASK line vertex size overflow"))?;
    check_buffer_size(bytes, max_bytes)?;
    Ok(bytes)
}

fn encode_source_vertex_id(index: u32) -> [f32; 2] {
    [(index & 0xffff) as f32, (index >> 16) as f32]
}

/// One duplicate per index occurrence, not a new geometric tessellation.
/// Bounds are exactly the two authored endpoint alphas, even with shared
/// vertices, signed colors, or reversed segments. The original vertex ID
/// is encoded as two exact f32 halves for full and downlevel morph lookup.
fn raw_mask_line_vertices(source: &MeshData, max_bytes: u64) -> Result<Vec<GpuVertex>, GpuError> {
    if source.topology() != Topology::LineList {
        return Err(GpuError::InvalidFrame(
            "raw MASK line buffer needs LineList",
        ));
    }
    let indices = source.indices();
    raw_mask_line_bytes(indices.len() as u64, max_bytes)?;
    let mut vertices = Vec::new();
    vertices
        .try_reserve_exact(indices.len())
        .map_err(|_| GpuError::InvalidFrame("could not allocate raw MASK line vertices"))?;
    let vertex = source_vertex(source);
    for &[a, b] in indices.as_chunks::<2>().0 {
        if a as usize >= source.vertices().len() || b as usize >= source.vertices().len() {
            return Err(GpuError::InvalidFrame("invalid raw MASK line index"));
        }
        let mut va = vertex(a as usize);
        let mut vb = vertex(b as usize);
        let bounds = [va.color[3].min(vb.color[3]), va.color[3].max(vb.color[3])];
        va.uv0 = bounds;
        vb.uv0 = bounds;
        va.uv1 = encode_source_vertex_id(a);
        vb.uv1 = encode_source_vertex_id(b);
        vertices.extend([va, vb]);
    }
    Ok(vertices)
}

pub(crate) struct GpuMesh {
    source: Weak<MeshData>,
    pub vertices: wgpu::Buffer,
    pub indices: wgpu::Buffer,
    /// Lazily allocated only for varying-alpha raw LineList MASK draws.
    /// Shares the original mesh's weak-source cache lifetime.
    pub raw_mask_lines: Option<wgpu::Buffer>,
    pub morph_group: wgpu::BindGroup,
    pub count: u32,
}

impl GpuMesh {
    // Logical device admission is shared with a cold, unused static caster.
    // It neither allocates nor inserts any resource in the cache.
    fn check_upload_limits(
        device: &wgpu::Device,
        tier: RenderTier,
        source: &MeshData,
    ) -> Result<(u32, usize), GpuError> {
        let v_count = source.vertices().len();
        check_buffer(device, v_count as u64 * size_of::<GpuVertex>() as u64)?;
        check_buffer(device, size_of_val(source.indices()) as u64)?;
        let count = u32::try_from(source.indices().len())
            .map_err(|_| GpuError::InvalidFrame("index count exceeds u32"))?;

        // Each (target, vertex) has three vec4 deltas in one whole storage
        // binding. Check the real device limit before allocating or uploading
        // any part of this mesh, and avoid overflow in large morph products.
        let targets = source.morph_targets();
        let morph_texels = if targets.is_empty() || v_count == 0 {
            3
        } else {
            (targets.len() as u64)
                .checked_mul(v_count as u64)
                .and_then(|n| n.checked_mul(3))
                .ok_or(GpuError::InvalidFrame("morph delta count overflow"))?
        };
        let morph_bytes = morph_texels
            .checked_mul(size_of::<[f32; 4]>() as u64)
            .ok_or(GpuError::InvalidFrame("morph delta byte size overflow"))?;
        if tier == RenderTier::WebGpuFull {
            check_storage_buffer(device, morph_bytes)?;
        }
        let morph_capacity = usize::try_from(morph_texels)
            .map_err(|_| GpuError::InvalidFrame("morph delta count exceeds usize"))?;
        Ok((count, morph_capacity))
    }

    fn upload(
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        tier: RenderTier,
        morph_layout: &wgpu::BindGroupLayout,
        source: &Arc<MeshData>,
    ) -> Result<Self, GpuError> {
        let (count, morph_capacity) = Self::check_upload_limits(device, tier, source)?;
        let v_count = source.vertices().len();
        let targets = source.morph_targets();
        let data: Vec<GpuVertex> = (0..v_count).map(source_vertex(source)).collect();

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
        let morph_data: Vec<[f32; 4]> = if targets.is_empty() || v_count == 0 {
            vec![[0.0; 4]; 3]
        } else {
            let mut packed = Vec::new();
            packed
                .try_reserve_exact(morph_capacity)
                .map_err(|_| GpuError::InvalidFrame("could not allocate morph deltas"))?;
            for target in targets {
                for vi in 0..v_count {
                    let dp = target.position_deltas.get(vi).copied().unwrap_or([0.0; 3]);
                    let dn = target.normal_deltas.get(vi).copied().unwrap_or([0.0; 3]);
                    let dt = target.tangent_deltas.get(vi).copied().unwrap_or([0.0; 3]);
                    packed.push([dp[0], dp[1], dp[2], 0.0]);
                    packed.push([dn[0], dn[1], dn[2], 0.0]);
                    packed.push([dt[0], dt[1], dt[2], 0.0]);
                }
            }
            packed
        };
        let morph_group = match tier {
            RenderTier::WebGpuFull => {
                let morph_buf = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                    label: Some("Tria morph target deltas"),
                    contents: bytemuck::cast_slice(&morph_data),
                    usage: wgpu::BufferUsages::STORAGE,
                });
                device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("Tria mesh morph bind group"),
                    layout: morph_layout,
                    entries: &[wgpu::BindGroupEntry {
                        binding: 0,
                        resource: morph_buf.as_entire_binding(),
                    }],
                })
            }
            RenderTier::WebGl2Downlevel => {
                let morph_tex = DataTexture2D::new_from_texels(
                    device,
                    queue,
                    "Tria morph target deltas tex",
                    &morph_data,
                )?;
                device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("Tria mesh morph tex bind group"),
                    layout: morph_layout,
                    entries: &[wgpu::BindGroupEntry {
                        binding: 0,
                        resource: wgpu::BindingResource::TextureView(&morph_tex.view),
                    }],
                })
            }
        };

        Ok(Self {
            source: Arc::downgrade(source),
            vertices,
            indices,
            raw_mask_lines: None,
            morph_group,
            count,
        })
    }

    fn ensure_raw_mask_lines(&mut self, device: &wgpu::Device) -> Result<bool, GpuError> {
        if self.raw_mask_lines.is_some() {
            return Ok(false);
        }
        let source = self.source.upgrade().ok_or(GpuError::InvalidFrame(
            "raw MASK line mesh retired before upload",
        ))?;
        let data = raw_mask_line_vertices(&source, device.limits().max_buffer_size)?;
        self.raw_mask_lines = Some(
            device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some("Tria raw MASK segment vertices"),
                contents: bytemuck::cast_slice(&data),
                usage: wgpu::BufferUsages::VERTEX,
            }),
        );
        Ok(true)
    }
}

// The final flag distinguishes explicitly authored level-zero bilinear views.
type SamplerKey = ([AddressMode; 2], TextureFilter, bool);
const DEFAULT_SAMPLER: SamplerKey = ([AddressMode::Repeat; 2], TextureFilter::Linear, false);

// Only ordinary, decoded, single-level storage is eligible. Two live Texture
// views expose the same complete immutable RGBA backing at this address; the
// other fields exclude incompatible descriptors. The address alone is never
// authority to reuse an allocation (see the live-source check below).
#[derive(Clone, Copy, Eq, Hash, PartialEq)]
struct DecodedLevelZeroKey {
    backing: usize,
    bytes: usize,
    width: u32,
    height: u32,
    color_space: ColorSpace,
}

impl DecodedLevelZeroKey {
    fn from_source(source: &Texture) -> Option<Self> {
        if source.compressed_data().is_some()
            || source.mip_levels() != 1
            || (source.filter() != TextureFilter::Nearest && !source.linear_level_zero())
            || source.rgba().is_empty()
        {
            return None;
        }
        Some(Self {
            backing: source.rgba().as_ptr() as usize,
            bytes: source.rgba().len(),
            width: source.width(),
            height: source.height(),
            color_space: source.color_space(),
        })
    }
}

struct GpuTexture {
    source: Weak<Texture>,
    _texture: wgpu::Texture,
    view: wgpu::TextureView,
    sampler: SamplerKey,
    // A decoded source first used only by the explicit baked LOD0 profile.
    // Ordinary users may promote it, but resident ordinary textures never demote.
    baked_level_zero_only: bool,
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct CustomPipelineState {
    pub transparent: bool,
    pub double_sided: bool,
    pub sample_count: u32,
    pub format: wgpu::TextureFormat,
}

// Bound only variants not used by the latest successful submission. A frame
// may require any number of distinct current pipelines.
const CUSTOM_PIPELINE_INACTIVE_LIMIT: usize = 32;

struct CustomPipelineEntry {
    pipeline: wgpu::RenderPipeline,
    // Rank zero denotes a pipeline compiled before a trustworthy submission
    // used it. Successful submissions normalize ranks, so they never grow
    // with the number of frames. Larger ranks are more recent.
    last_use: usize,
    active: bool,
}

impl CustomPipelineEntry {
    fn new(pipeline: wgpu::RenderPipeline) -> Self {
        Self {
            pipeline,
            last_use: 0,
            active: false,
        }
    }
}

// A complete native storage packet, not a range mirror. A changed length
// (including a common-prefix shrink) must still issue the ordinary full write.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Default)]
struct ClusterPacketMirror<const LIMIT: usize> {
    previous: Vec<u8>,
}

#[cfg(not(target_arch = "wasm32"))]
impl<const LIMIT: usize> ClusterPacketMirror<LIMIT> {
    fn invalidate(&mut self) {
        self.previous = Vec::new();
    }

    fn reusable(&self, bytes: &[u8], allocated: u64, max: u64) -> bool {
        !bytes.is_empty()
            && bytes.len() as u64 <= allocated
            && allocated <= max
            && self.previous.as_slice() == bytes
    }

    fn remember(&mut self, bytes: &[u8]) {
        if bytes.is_empty()
            || bytes.len() > LIMIT
            || self
                .previous
                .try_reserve_exact(bytes.len().saturating_sub(self.previous.len()))
                .is_err()
            || self.previous.capacity() > LIMIT
        {
            // Exceeding the host mirror bound or allocation failure is only
            // a missed reuse opportunity, never a change in GPU admission.
            self.invalidate();
            return;
        }
        self.previous.clear();
        self.previous.extend_from_slice(bytes);
    }
}

#[cfg(not(target_arch = "wasm32"))]
type ClusterIndexPacketMirror = ClusterPacketMirror<{ 2 * 1024 * 1024 }>;

#[cfg(not(target_arch = "wasm32"))]
type ClusterCellPacketMirror = ClusterPacketMirror<{ 32 * 1024 }>;

pub(crate) struct Cache {
    tier: RenderTier,
    anisotropy_clamp: u16,
    meshes: HashMap<usize, GpuMesh>,
    textures: HashMap<usize, GpuTexture>,
    // Ordinary decoded views retain separate weak source entries/samplers, but
    // may reference the same storage. Track all eligible live view keys so
    // retirement of the first view cannot hide a surviving allocation.
    decoded_level_zero_views: HashMap<DecodedLevelZeroKey, Vec<usize>>,
    material_groups: MaterialGroups<wgpu::BindGroup>,
    single_tex_groups: HashMap<usize, wgpu::BindGroup>,
    custom_tex_groups: HashMap<usize, wgpu::BindGroup>,
    // Exact WGSL text is the outer key: public source.hash may be stale or
    // collide. Retain one owned text per source across pipeline variants.
    custom_pipelines: HashMap<String, HashMap<CustomPipelineState, CustomPipelineEntry>>,
    // A compile can precede backend rejection. Only a trustworthy submission
    // commits recency; avoid an extra scan after a trustworthy submission.
    custom_pipeline_pending: bool,
    samplers: HashMap<SamplerKey, wgpu::Sampler>,
    // Fallback 1x1 textures
    white_view: wgpu::TextureView,
    flat_normal_view: wgpu::TextureView,
    pub black_view: wgpu::TextureView,
    pub white_single_group: wgpu::BindGroup,
    // Dynamic per-frame storage buffers (Tier 0) or Rgba32Float data textures (Tier 1)
    pub draw_ids: wgpu::Buffer,
    draw_id_prefix: SequentialIds,
    draw_record_mirror: DrawRecordMirror,
    // Native Full draw bytes are reusable only after a trustworthy submission.
    #[cfg(not(target_arch = "wasm32"))]
    draw_record_upload_pending: bool,
    // Native full-tier materials have a separate, bounded exact row mirror.
    // Only a trustworthy frame submission commits the attempted upload.
    #[cfg(not(target_arch = "wasm32"))]
    material_row_mirror: DrawRecordMirror<{ 2 * 1024 * 1024 }>,
    #[cfg(not(target_arch = "wasm32"))]
    material_upload_pending: bool,
    // Native Full skin matrices retain one exact, bounded row mirror.
    // A queued write is reusable only after a trustworthy frame submission.
    #[cfg(not(target_arch = "wasm32"))]
    skin_matrix_mirror: DrawRecordMirror<{ 2 * 1024 * 1024 }>,
    #[cfg(not(target_arch = "wasm32"))]
    skin_upload_pending: bool,
    // Native Full morph weights preserve exact authored f32 rows, including
    // signed zero and the no-morph sentinel. Bound the extra host mirror to
    // 64 KiB (16,384 weights); larger frames retain the complete write path.
    #[cfg(not(target_arch = "wasm32"))]
    morph_weight_mirror: DrawRecordMirror<{ 64 * 1024 }>,
    #[cfg(not(target_arch = "wasm32"))]
    morph_upload_pending: bool,
    // Native Full custom transforms keep ordered model and inverse-transpose
    // normal rows byte-exact, separate from the custom uniform-slot stream.
    // Bound additional host memory to 64 KiB (585 complete 112-byte rows);
    // larger frames keep the checked complete vertex-buffer write.
    #[cfg(not(target_arch = "wasm32"))]
    custom_instance_mirror: DrawRecordMirror<{ 64 * 1024 }>,
    #[cfg(not(target_arch = "wasm32"))]
    custom_instance_upload_pending: bool,
    // Native Full particles retain exact complete ordered instance rows.
    // A queued write becomes reusable only after a trustworthy submission.
    #[cfg(not(target_arch = "wasm32"))]
    particle_instance_mirror: DrawRecordMirror<{ 2 * 1024 * 1024 }>,
    #[cfg(not(target_arch = "wasm32"))]
    particle_upload_pending: bool,
    // Native Full Gaussian splats retain exact complete ordered projected
    // instance rows (raw splats have already been projected and sorted).
    // Trust queued bytes only after a successful frame submission.
    #[cfg(not(target_arch = "wasm32"))]
    splat_instance_mirror: DrawRecordMirror<{ 2 * 1024 * 1024 }>,
    #[cfg(not(target_arch = "wasm32"))]
    splat_upload_pending: bool,
    // Native Full cell descriptors (including stable query rows) and indices
    // have independent complete packet identity and submission trust. Lights
    // remain on the original unconditional upload path.
    #[cfg(not(target_arch = "wasm32"))]
    cluster_cell_packet: ClusterCellPacketMirror,
    #[cfg(not(target_arch = "wasm32"))]
    cluster_cell_upload_pending: bool,
    #[cfg(not(target_arch = "wasm32"))]
    cluster_index_packet: ClusterIndexPacketMirror,
    #[cfg(not(target_arch = "wasm32"))]
    cluster_index_upload_pending: bool,
    pub frame_data: FrameDataStore,
    pub custom_instances: wgpu::Buffer,
    pub custom_params: wgpu::Buffer,
    pub splat_instances: wgpu::Buffer,
    pub particle_instances: wgpu::Buffer,
    pub debug_lines: wgpu::Buffer,
    pub flat_vertices: wgpu::Buffer,
    // Static unit quad buffer for splats and particles
    pub quad_vertices: wgpu::Buffer,
    pub quad_indices: wgpu::Buffer,
}

impl Cache {
    pub fn new(
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        pipe: &Pipelines,
        anisotropy_clamp: u16,
    ) -> Result<Self, GpuError> {
        let sampler = make_sampler(device, DEFAULT_SAMPLER, anisotropy_clamp);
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

        let frame_data = match pipe.tier {
            RenderTier::WebGpuFull => FrameDataStore::StorageBuffers(Box::new(StorageBufferSet {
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
            })),
            RenderTier::WebGl2Downlevel => {
                let zero = [[0.0_f32; 4]; 16];
                FrameDataStore::DataTextures(Box::new(DataTextureSet {
                    draw_records: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria draw_records tex",
                        &zero,
                    )?,
                    materials: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria materials tex",
                        &zero,
                    )?,
                    skin_matrices: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria skin_matrices tex",
                        &zero,
                    )?,
                    morph_weights: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria morph_weights tex",
                        &zero,
                    )?,
                    lights: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria lights tex",
                        &zero,
                    )?,
                    cluster_cells: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria cluster_cells tex",
                        &zero,
                    )?,
                    cluster_indices: DataTexture2D::new_from_texels(
                        device,
                        queue,
                        "Tria cluster_indices tex",
                        &zero,
                    )?,
                }))
            }
        };

        Ok(Self {
            tier: pipe.tier,
            anisotropy_clamp,
            meshes: HashMap::new(),
            textures: HashMap::new(),
            decoded_level_zero_views: HashMap::new(),
            material_groups: MaterialGroups::default(),
            single_tex_groups: HashMap::new(),
            custom_tex_groups: HashMap::new(),
            custom_pipelines: HashMap::new(),
            custom_pipeline_pending: false,
            samplers: HashMap::from([(DEFAULT_SAMPLER, sampler)]),
            white_view,
            flat_normal_view,
            black_view,
            white_single_group,
            draw_id_prefix: SequentialIds::default(),
            draw_record_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            draw_record_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            material_row_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            material_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            skin_matrix_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            skin_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            morph_weight_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            morph_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            custom_instance_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            custom_instance_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            particle_instance_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            particle_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            splat_instance_mirror: DrawRecordMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            splat_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            cluster_cell_packet: ClusterCellPacketMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            cluster_cell_upload_pending: false,
            #[cfg(not(target_arch = "wasm32"))]
            cluster_index_packet: ClusterIndexPacketMirror::default(),
            #[cfg(not(target_arch = "wasm32"))]
            cluster_index_upload_pending: false,
            draw_ids: make_buffer(
                device,
                "Tria draw_ids",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            frame_data,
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
            flat_vertices: make_buffer(
                device,
                "Tria flat_vertices",
                256,
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            ),
            quad_vertices,
            quad_indices,
        })
    }

    pub fn white_view(&self) -> &wgpu::TextureView {
        &self.white_view
    }

    pub fn clear(&mut self) {
        self.meshes.clear();
        self.textures.clear();
        self.decoded_level_zero_views.clear();
        self.material_groups.clear();
        self.single_tex_groups.clear();
        self.custom_tex_groups.clear();
        self.custom_pipelines.clear();
        self.custom_pipeline_pending = false;
        self.draw_id_prefix.invalidate();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_draw_record_upload();
        #[cfg(target_arch = "wasm32")]
        self.draw_record_mirror.invalidate();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_material_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_skin_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_morph_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_custom_instance_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_particle_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_splat_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_cluster_index_upload();
        #[cfg(not(target_arch = "wasm32"))]
        self.invalidate_cluster_cell_upload();
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_draw_record_upload(&mut self) {
        self.draw_record_mirror.invalidate();
        self.draw_record_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_draw_record_upload(&mut self) {
        self.draw_record_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_material_upload(&mut self) {
        self.material_row_mirror.invalidate();
        self.material_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_material_upload(&mut self) {
        self.material_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_skin_upload(&mut self) {
        self.skin_matrix_mirror.invalidate();
        self.skin_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_skin_upload(&mut self) {
        self.skin_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_morph_upload(&mut self) {
        self.morph_weight_mirror.invalidate();
        self.morph_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_morph_upload(&mut self) {
        self.morph_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_custom_instance_upload(&mut self) {
        self.custom_instance_mirror.invalidate();
        self.custom_instance_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_custom_instance_upload(&mut self) {
        self.custom_instance_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_particle_upload(&mut self) {
        self.particle_instance_mirror.invalidate();
        self.particle_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_particle_upload(&mut self) {
        self.particle_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_splat_upload(&mut self) {
        self.splat_instance_mirror.invalidate();
        self.splat_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_splat_upload(&mut self) {
        self.splat_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_cluster_cell_upload(&mut self) {
        self.cluster_cell_packet.invalidate();
        self.cluster_cell_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_cluster_cell_upload(&mut self) {
        self.cluster_cell_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn invalidate_cluster_index_upload(&mut self) {
        self.cluster_index_packet.invalidate();
        self.cluster_index_upload_pending = false;
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn commit_cluster_index_upload(&mut self) {
        self.cluster_index_upload_pending = false;
    }

    /// Discard only groups that reference a retired texture. A video/canvas update
    /// replaces one Arc, not the rest of the resident scene.
    fn retire_textures(&mut self) {
        let previous = self.textures.len();
        self.textures.retain(|_, t| t.source.strong_count() != 0);
        if self.textures.len() == previous {
            return;
        }
        // Run before inserting textures for the new frame. A dead Arc's allocation
        // survives while its cache Weak exists; after dropping that Weak the pointer
        // may be recycled. Remove stale groups now, even for a later reused key.
        // Zero denotes a permanent fallback and is never in the texture map.
        let textures = &self.textures;
        self.decoded_level_zero_views.retain(|_, keys| {
            keys.retain(|key| textures.contains_key(key));
            !keys.is_empty()
        });
        let resident = |key: usize| key == 0 || textures.contains_key(&key);
        self.material_groups.retain_resident(resident);
        self.single_tex_groups.retain(|key, _| resident(*key));
        self.custom_tex_groups.retain(|key, _| resident(*key));
    }

    // Run once before this frame's uploads. A retained render bundle may
    // reference the old mesh buffers; release its generation before allocating
    // replacements when any cached mesh source has retired.
    pub fn prune_retired_meshes(&mut self) -> bool {
        let previous = self.meshes.len();
        self.meshes.retain(|_, m| m.source.strong_count() != 0);
        self.meshes.len() != previous
    }

    pub fn update(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        pipe: &Pipelines,
        frame: &Frame,
        prepared: &mut Prepared,
    ) -> Result<bool, GpuError> {
        // An earlier admitted attempt may have queued writes but returned
        // before its trustworthy submission check. Do not reuse those bytes.
        #[cfg(not(target_arch = "wasm32"))]
        if self.draw_record_upload_pending {
            self.invalidate_draw_record_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.material_upload_pending {
            self.invalidate_material_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.skin_upload_pending {
            self.invalidate_skin_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.morph_upload_pending {
            self.invalidate_morph_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.custom_instance_upload_pending {
            self.invalidate_custom_instance_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.particle_upload_pending {
            self.invalidate_particle_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.splat_upload_pending {
            self.invalidate_splat_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.cluster_index_upload_pending {
            self.invalidate_cluster_index_upload();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if self.cluster_cell_upload_pending {
            self.invalidate_cluster_cell_upload();
        }

        // The caller has validated the frame and extent. Drop only pipelines
        // compiled without a trustworthy submission in the previous admitted
        // attempt, before a new attempt can insert more. Rejected portable
        // preflight leaves the cache unchanged; committed ranks never change here.
        if self.custom_pipeline_pending {
            self.custom_pipelines.retain(|_, variants| {
                variants.retain(|_, entry| entry.last_use != 0);
                !variants.is_empty()
            });
            self.custom_pipeline_pending = false;
        }
        self.retire_textures();

        let visible = frame.draws.iter().map(|draw| (draw, false));
        let casters = frame.shadow_casters.iter().map(|draw| (draw, true));
        for (draw, caster_only) in visible.chain(casters) {
            // Mirror Prepared's fully-masked draw exclusion: no color,
            // shadow, selection or custom pass can reference these resources.
            // Still-live resources shared by visible draws remain resident.
            if (draw.layer_mask & frame.layer_mask) == 0
                || draw.mesh.indices().is_empty()
                || draw.material.fully_masked()
            {
                continue;
            }
            let m = &draw.material;
            // Prepared excludes raw custom shaders in the caster-only route:
            // no custom depth variant, color, or selection pass consumes them.
            // Limit this optimization to static triangles without morph targets;
            // visible, styled and morph paths retain their previous behavior.
            let caster_custom_unused = caster_only
                && draw.shadows.cast
                && draw.spread().is_none()
                && draw.mesh.topology() == Topology::TriangleList
                && draw.mesh.morph_targets().is_empty()
                && matches!(m.effective_shading_model(), ShadingModel::CustomShader(_));
            let mesh_key = Arc::as_ptr(&draw.mesh) as usize;
            // Wide lines and sized points come as triangles of their own.
            if draw.spread().is_none()
                && let Entry::Vacant(slot) = self.meshes.entry(mesh_key)
            {
                if caster_custom_unused {
                    GpuMesh::check_upload_limits(device, self.tier, &draw.mesh)?;
                    // A static downlevel mesh's three dummy morph texels use
                    // DataTexture2D's initial 16x1 extent without growing it.
                    if self.tier == RenderTier::WebGl2Downlevel {
                        check_extent(device, 16, 1)?;
                    }
                } else {
                    slot.insert(GpuMesh::upload(
                        device,
                        queue,
                        self.tier,
                        &pipe.morph_layout,
                        &draw.mesh,
                    )?);
                    prepared.stats.mesh_uploads += 1;
                }
            }
            // Off-camera ordinary opaque triangle casters are never submitted
            // to color or selection. CSM reads only base alpha, not their
            // decoded normal/MR/AO/emissive maps. Preserve other upload paths,
            // including opaque custom/alternate material and compressed maps.
            let caster_color_unused = caster_only
                && draw.shadows.cast
                && draw.spread().is_none()
                && draw.mesh.topology() == Topology::TriangleList
                && m.effective_shading_model() == ShadingModel::Standard
                && !m.transparent();
            for (slot, tex) in [
                &m.texture,
                &m.normal_texture,
                &m.metallic_roughness_texture,
                &m.occlusion_texture,
                crate::scene::emissive_slot(m),
            ]
            .into_iter()
            .enumerate()
            {
                let Some(tex) = tex else { continue };
                // Keep the same cold decoded extent admission; compressed and
                // resident paths (including baked promotions) are unchanged.
                if caster_custom_unused
                    && tex.compressed_data().is_none()
                    && !self.textures.contains_key(&(Arc::as_ptr(tex) as usize))
                {
                    check_extent(device, tex.width(), tex.height())?;
                    continue;
                }
                if caster_color_unused && slot != 0 && tex.compressed_data().is_none() {
                    // Match the cold-source extent admission that ensure_texture
                    // would perform, without allocating/uploading a dead slot.
                    // A later visible/base/particle use still uploads normally.
                    if !self.textures.contains_key(&(Arc::as_ptr(tex) as usize)) {
                        check_extent(device, tex.width(), tex.height())?;
                    }
                    continue;
                }
                self.ensure_texture(device, queue, tex, &mut prepared.stats)?;
            }
        }
        // Only color batches marked in Prepared can use the extra buffer.
        // Keep it with its source mesh, so multiple instances reuse one
        // allocation and ordinary/custom/caster users retain original data.
        for batch in &prepared.line_batches {
            if batch.uses_raw_mask_lines(&prepared.draw_records) {
                let mesh = self
                    .meshes
                    .get_mut(&batch.key.mesh)
                    .ok_or(GpuError::InvalidFrame(
                        "raw MASK line mesh was not uploaded",
                    ))?;
                prepared.stats.mesh_uploads += u32::from(mesh.ensure_raw_mask_lines(device)?);
            }
        }
        for batch in &frame.particle_batches {
            if let Some(tex) = &batch.texture {
                // Prepared omits zero-instance draws. Do not admit an unused
                // cold decoded sprite to the identity cache or upload it.
                // Preserve the existing extent error and resident/compressed
                // paths, including ordinary promotion of baked entries.
                if batch.instances.is_empty()
                    && tex.compressed_data().is_none()
                    && !self.textures.contains_key(&(Arc::as_ptr(tex) as usize))
                {
                    crate::gpu::check_extent(device, tex.width(), tex.height())?;
                    continue;
                }
                self.ensure_texture(device, queue, tex, &mut prepared.stats)?;
            }
        }

        // Build groups for actual consumers. Shadow-only batches bind only a
        // single base texture group in CSM; never create or refresh their
        // unused five-slot color group. Visible/selected groups stay exact.
        self.material_groups.begin_frame();
        for (batch, color_group) in prepared
            .batches
            .iter()
            .chain(prepared.line_batches.iter())
            .chain(prepared.point_batches.iter())
            .chain(prepared.flat_batches.iter())
            .map(|batch| (batch, true))
            .chain(prepared.caster_batches.iter().map(|batch| (batch, false)))
            .chain(prepared.selected_batches.iter().map(|batch| (batch, true)))
        {
            if color_group {
                self.ensure_material_group(device, &pipe.material_layout, batch.key.textures);
            }
            let base_key = batch.key.textures[0];
            if base_key != 0 {
                self.ensure_single_tex_group(device, &pipe.single_tex_layout, base_key);
            }
        }
        self.material_groups.finish_frame();
        for pb in &prepared.particle_batches {
            if pb.texture_key != 0 {
                self.ensure_single_tex_group(device, &pipe.single_tex_layout, pb.texture_key);
            }
        }

        prepared.stats.resident_meshes = self.meshes.len();
        prepared.stats.resident_textures = self.textures.len();

        // Upload dynamic storage & vertex buffers; track if any storage buffer reallocated
        self.update_draw_ids(device, queue, prepared.draw_records.len())?;

        let mut reallocated = false;
        match &mut self.frame_data {
            FrameDataStore::StorageBuffers(s) => {
                let draw_bytes = bytemuck::cast_slice(&prepared.draw_records);
                let replaced = ensure_buffer_capacity(
                    device,
                    &mut s.draw_records,
                    "Tria draw_records",
                    wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                    draw_bytes.len() as u64,
                )?;
                if replaced {
                    self.draw_record_mirror.invalidate();
                }
                reallocated |= replaced;
                #[cfg(not(target_arch = "wasm32"))]
                let uploaded = {
                    let pending = &mut self.draw_record_upload_pending;
                    self.draw_record_mirror.upload_sparse_native(
                        draw_bytes,
                        size_of::<DrawRecordV5>(),
                        s.draw_records.size(),
                        |offset, bytes| {
                            // Mark before the actual queue write. A subsequent
                            // fallible frame operation must not make those
                            // bytes trusted without a successful submission.
                            *pending = true;
                            queue.write_buffer(&s.draw_records, offset as u64, bytes);
                        },
                    )
                };
                #[cfg(target_arch = "wasm32")]
                let uploaded = self.draw_record_mirror.upload(
                    draw_bytes,
                    size_of::<DrawRecordV5>(),
                    s.draw_records.size(),
                    |offset, bytes| queue.write_buffer(&s.draw_records, offset as u64, bytes),
                );
                if !uploaded {
                    return Err(GpuError::InvalidFrame(
                        "draw record upload exceeds allocation",
                    ));
                }
                #[cfg(not(target_arch = "wasm32"))]
                {
                    let material_bytes: &[u8] = bytemuck::cast_slice(&prepared.materials);
                    if !material_bytes.is_empty() {
                        let replaced = ensure_buffer_capacity(
                            device,
                            &mut s.materials,
                            "Tria materials",
                            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                            material_bytes.len() as u64,
                        )?;
                        if replaced {
                            self.material_row_mirror.invalidate();
                        }
                        reallocated |= replaced;
                        self.material_upload_pending = true;
                        if !self.material_row_mirror.upload(
                            material_bytes,
                            size_of::<PhysicalMaterialUniformV5>(),
                            s.materials.size(),
                            |offset, bytes| {
                                queue.write_buffer(&s.materials, offset as u64, bytes);
                                #[cfg(test)]
                                r79_record_material_upload(
                                    offset as u64,
                                    s.materials.size(),
                                    [0, 0],
                                    bytes,
                                );
                            },
                        ) {
                            return Err(GpuError::InvalidFrame(
                                "material row upload exceeds allocation",
                            ));
                        }
                    }
                }
                #[cfg(target_arch = "wasm32")]
                {
                    reallocated |= upload_buffer(
                        device,
                        queue,
                        &mut s.materials,
                        "Tria materials",
                        wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                        bytemuck::cast_slice(&prepared.materials),
                    )?;
                }
                #[cfg(not(target_arch = "wasm32"))]
                {
                    let skin_bytes: &[u8] = bytemuck::cast_slice(&prepared.skin_matrices);
                    if !skin_bytes.is_empty() {
                        let replaced = ensure_buffer_capacity(
                            device,
                            &mut s.skin_matrices,
                            "Tria skin_matrices",
                            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                            skin_bytes.len() as u64,
                        )?;
                        if replaced {
                            self.skin_matrix_mirror.invalidate();
                        }
                        reallocated |= replaced;
                        let pending = &mut self.skin_upload_pending;
                        if !self.skin_matrix_mirror.upload(
                            skin_bytes,
                            size_of::<[[f32; 4]; 4]>(),
                            s.skin_matrices.size(),
                            |offset, bytes| {
                                // Mark before the actual write, not just after
                                // the whole frame. Later fallible operations
                                // must not commit unsubmitted palette bytes.
                                *pending = true;
                                queue.write_buffer(&s.skin_matrices, offset as u64, bytes);
                                #[cfg(test)]
                                r101_record_skin_upload(
                                    offset as u64,
                                    s.skin_matrices.size(),
                                    bytes,
                                );
                            },
                        ) {
                            return Err(GpuError::InvalidFrame(
                                "skin matrix upload exceeds allocation",
                            ));
                        }
                    }
                }
                #[cfg(target_arch = "wasm32")]
                {
                    reallocated |= upload_buffer(
                        device,
                        queue,
                        &mut s.skin_matrices,
                        "Tria skin_matrices",
                        wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                        bytemuck::cast_slice(&prepared.skin_matrices),
                    )?;
                }
                #[cfg(not(target_arch = "wasm32"))]
                {
                    let morph_bytes: &[u8] = bytemuck::cast_slice(&prepared.morph_weights);
                    if morph_bytes.is_empty() {
                        // The prepared stream normally supplies a zero sentinel.
                        // Match the original empty-upload behavior defensively.
                        self.morph_weight_mirror.invalidate();
                        self.morph_upload_pending = false;
                    } else {
                        let replaced = ensure_buffer_capacity(
                            device,
                            &mut s.morph_weights,
                            "Tria morph_weights",
                            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                            morph_bytes.len() as u64,
                        )?;
                        if replaced {
                            self.morph_weight_mirror.invalidate();
                        }
                        reallocated |= replaced;
                        let pending = &mut self.morph_upload_pending;
                        if !self.morph_weight_mirror.upload(
                            morph_bytes,
                            size_of::<f32>(),
                            s.morph_weights.size(),
                            |offset, bytes| {
                                // Do not trust queued bytes until the admitted
                                // frame has passed the submission error check.
                                *pending = true;
                                queue.write_buffer(&s.morph_weights, offset as u64, bytes);
                                #[cfg(test)]
                                crate::gpu::r105_morph_upload_tests::record_upload(
                                    offset as u64,
                                    s.morph_weights.size(),
                                    bytes,
                                );
                            },
                        ) {
                            return Err(GpuError::InvalidFrame(
                                "morph weight upload exceeds allocation",
                            ));
                        }
                    }
                }
                #[cfg(target_arch = "wasm32")]
                {
                    reallocated |= upload_buffer(
                        device,
                        queue,
                        &mut s.morph_weights,
                        "Tria morph_weights",
                        wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                        bytemuck::cast_slice(&prepared.morph_weights),
                    )?;
                }
                reallocated |= upload_buffer(
                    device,
                    queue,
                    &mut s.lights,
                    "Tria lights",
                    wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                    bytemuck::cast_slice(&prepared.lights),
                )?;
                let cc = cluster_storage_cells(
                    &prepared.cluster_cells,
                    prepared.cluster_query_rows.as_ref(),
                );
                #[cfg(not(target_arch = "wasm32"))]
                {
                    let cell_bytes: &[u8] = bytemuck::cast_slice(cc.as_ref());
                    if cell_bytes.is_empty() {
                        self.cluster_cell_packet.invalidate();
                    } else if !self.cluster_cell_packet.reusable(
                        cell_bytes,
                        s.cluster_cells.size(),
                        storage_buffer_limit(device),
                    ) {
                        // The complete cell packet includes any appended stable
                        // query rows. Any changed length, bit, or allocation
                        // must take the original checked whole-write path.
                        self.cluster_cell_upload_pending = true;
                        reallocated |= upload_buffer(
                            device,
                            queue,
                            &mut s.cluster_cells,
                            "Tria cluster_cells",
                            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                            cell_bytes,
                        )?;
                        self.cluster_cell_packet.remember(cell_bytes);
                    }
                }
                #[cfg(target_arch = "wasm32")]
                {
                    reallocated |= upload_buffer(
                        device,
                        queue,
                        &mut s.cluster_cells,
                        "Tria cluster_cells",
                        wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                        bytemuck::cast_slice(cc.as_ref()),
                    )?;
                }
                #[cfg(not(target_arch = "wasm32"))]
                {
                    let index_bytes: &[u8] = bytemuck::cast_slice(&prepared.cluster_indices);
                    if index_bytes.is_empty() {
                        // Match the ordinary empty upload (no write), and
                        // forget the packet before any later nonempty frame.
                        self.cluster_index_packet.invalidate();
                    } else if !self.cluster_index_packet.reusable(
                        index_bytes,
                        s.cluster_indices.size(),
                        storage_buffer_limit(device),
                    ) {
                        // A replacement allocation or any changed packet must
                        // go through the original checked complete write.
                        // The next admitted attempt discards this mirror if
                        // the frame exits before committing submission trust.
                        self.cluster_index_upload_pending = true;
                        reallocated |= upload_buffer(
                            device,
                            queue,
                            &mut s.cluster_indices,
                            "Tria cluster_indices",
                            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                            index_bytes,
                        )?;
                        self.cluster_index_packet.remember(index_bytes);
                    }
                }
                #[cfg(target_arch = "wasm32")]
                {
                    reallocated |= upload_buffer(
                        device,
                        queue,
                        &mut s.cluster_indices,
                        "Tria cluster_indices",
                        wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
                        bytemuck::cast_slice(&prepared.cluster_indices),
                    )?;
                }
            }
            FrameDataStore::DataTextures(t) => {
                let dr = pack_draw_records_texels(&prepared.draw_records);
                reallocated |=
                    t.draw_records
                        .upload(device, queue, "Tria draw_records tex", &dr)?;
                let mt = pack_materials_texels(&prepared.materials);
                reallocated |= t
                    .materials
                    .upload(device, queue, "Tria materials tex", &mt)?;
                let sm = pack_skin_matrices_texels(&prepared.skin_matrices);
                reallocated |=
                    t.skin_matrices
                        .upload(device, queue, "Tria skin_matrices tex", &sm)?;
                let mw = pack_morph_weights_texels(&prepared.morph_weights);
                reallocated |=
                    t.morph_weights
                        .upload(device, queue, "Tria morph_weights tex", &mw)?;
                let lt = pack_lights_texels(&prepared.lights);
                reallocated |= t.lights.upload(device, queue, "Tria lights tex", &lt)?;
                let cc = cluster_texture_cells(
                    &prepared.cluster_cells,
                    prepared.cluster_query_rows.as_ref(),
                );
                reallocated |=
                    t.cluster_cells
                        .upload(device, queue, "Tria cluster_cells tex", &cc)?;
                let ci = pack_cluster_indices_texels(&prepared.cluster_indices);
                reallocated |=
                    t.cluster_indices
                        .upload(device, queue, "Tria cluster_indices tex", &ci)?;
            }
        }

        self.update_custom_instances(device, queue, &prepared.custom_instances)?;
        if !prepared.custom_instances.is_empty() {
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
        self.update_splat_instances(device, queue, &prepared.splat_instances)?;
        self.update_particle_instances(device, queue, &prepared.particle_instances)?;
        if !prepared.flat_vertices.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.flat_vertices,
                "Tria flat_vertices",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytemuck::cast_slice(&prepared.flat_vertices),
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

    fn update_custom_instances(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        rows: &[crate::scene::CustomInstance],
    ) -> Result<(), GpuError> {
        let bytes: &[u8] = bytemuck::cast_slice(rows);
        #[cfg(not(target_arch = "wasm32"))]
        if self.tier == RenderTier::WebGpuFull {
            if rows.is_empty() {
                // No inactive transform row remains trusted after an empty
                // frame. Preserve the original no-write behavior.
                self.invalidate_custom_instance_upload();
                return Ok(());
            }
            if ensure_buffer_capacity(
                device,
                &mut self.custom_instances,
                "Tria custom_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytes.len() as u64,
            )? {
                self.invalidate_custom_instance_upload();
            }
            let buffer = &self.custom_instances;
            let pending = &mut self.custom_instance_upload_pending;
            if !self.custom_instance_mirror.upload(
                bytes,
                size_of::<crate::scene::CustomInstance>(),
                buffer.size(),
                |offset, bytes| {
                    // Mark before the actual queue write; only a trustworthy
                    // submission commits these ordered model/normal bytes.
                    *pending = true;
                    queue.write_buffer(buffer, offset as u64, bytes);
                    #[cfg(test)]
                    crate::gpu::r106_custom_instance_tests::record_upload(
                        offset as u64,
                        buffer.size(),
                        bytes,
                    );
                },
            ) {
                return Err(GpuError::InvalidFrame(
                    "custom instance upload exceeds allocation",
                ));
            }
            return Ok(());
        }
        // Tier 1 and Wasm retain the original full vertex-buffer write.
        if !rows.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.custom_instances,
                "Tria custom_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytes,
            )?;
        }
        Ok(())
    }

    fn update_particle_instances(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        rows: &[crate::scene::ParticleInstanceGpu],
    ) -> Result<(), GpuError> {
        let bytes: &[u8] = bytemuck::cast_slice(rows);
        #[cfg(not(target_arch = "wasm32"))]
        if self.tier == RenderTier::WebGpuFull {
            if rows.is_empty() {
                // Empty frames do not write, but no inactive particle row
                // remains trusted on the next nonempty frame.
                self.invalidate_particle_upload();
                return Ok(());
            }
            if ensure_buffer_capacity(
                device,
                &mut self.particle_instances,
                "Tria particle_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytes.len() as u64,
            )? {
                self.invalidate_particle_upload();
            }
            let buffer = &self.particle_instances;
            let pending = &mut self.particle_upload_pending;
            if !self.particle_instance_mirror.upload(
                bytes,
                size_of::<crate::scene::ParticleInstanceGpu>(),
                buffer.size(),
                |offset, bytes| {
                    // Mark before the actual queue write. A later fallible
                    // operation must not commit unsubmitted particle bytes.
                    *pending = true;
                    queue.write_buffer(buffer, offset as u64, bytes);
                    #[cfg(test)]
                    r102_record_particle_upload(offset as u64, buffer.size(), bytes);
                },
            ) {
                return Err(GpuError::InvalidFrame(
                    "particle instance upload exceeds allocation",
                ));
            }
            return Ok(());
        }
        // Tier 1 and Wasm retain the original full vertex-buffer write.
        if !rows.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.particle_instances,
                "Tria particle_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytes,
            )?;
        }
        Ok(())
    }

    fn update_splat_instances(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        rows: &[crate::scene::SplatInstanceGpu],
    ) -> Result<(), GpuError> {
        let bytes: &[u8] = bytemuck::cast_slice(rows);
        #[cfg(not(target_arch = "wasm32"))]
        if self.tier == RenderTier::WebGpuFull {
            if rows.is_empty() {
                // Empty frames do not write, but no inactive splat row
                // remains trusted on the next nonempty frame.
                self.invalidate_splat_upload();
                return Ok(());
            }
            if ensure_buffer_capacity(
                device,
                &mut self.splat_instances,
                "Tria splat_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytes.len() as u64,
            )? {
                self.invalidate_splat_upload();
            }
            let buffer = &self.splat_instances;
            let pending = &mut self.splat_upload_pending;
            if !self.splat_instance_mirror.upload(
                bytes,
                size_of::<crate::scene::SplatInstanceGpu>(),
                buffer.size(),
                |offset, bytes| {
                    // Mark before the actual queue write. A later fallible
                    // operation must not commit unsubmitted splat bytes.
                    *pending = true;
                    queue.write_buffer(buffer, offset as u64, bytes);
                    #[cfg(test)]
                    r103_record_splat_upload(offset as u64, buffer.size(), bytes);
                },
            ) {
                return Err(GpuError::InvalidFrame(
                    "splat instance upload exceeds allocation",
                ));
            }
            return Ok(());
        }
        // Tier 1 and Wasm retain the original full vertex-buffer write.
        if !rows.is_empty() {
            upload_buffer(
                device,
                queue,
                &mut self.splat_instances,
                "Tria splat_instances",
                wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                bytes,
            )?;
        }
        Ok(())
    }

    fn update_draw_ids(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        count: usize,
    ) -> Result<(), GpuError> {
        let count = u32::try_from(count)
            .map_err(|_| GpuError::InvalidFrame("draw ID count exceeds u32"))?;
        let required = u64::from(count) * size_of::<u32>() as u64;
        if ensure_buffer_capacity(
            device,
            &mut self.draw_ids,
            "Tria draw_ids",
            wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
            required,
        )? {
            self.draw_id_prefix.invalidate();
        }
        let missing = self.draw_id_prefix.missing(count);
        if missing.is_empty() {
            return Ok(());
        }
        let mut ids = Vec::new();
        ids.try_reserve_exact(missing.len())
            .map_err(|_| GpuError::InvalidFrame("could not allocate sequential draw IDs"))?;
        let offset = u64::from(missing.start) * size_of::<u32>() as u64;
        ids.extend(missing);
        queue.write_buffer(&self.draw_ids, offset, bytemuck::cast_slice(&ids));
        self.draw_id_prefix.written(count);
        Ok(())
    }

    fn ensure_texture(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        source: &Arc<Texture>,
        stats: &mut Stats,
    ) -> Result<(), GpuError> {
        self.ensure_texture_with_usage(device, queue, source, stats, false)
    }

    fn shared_decoded_level_zero(
        &self,
        storage: DecodedLevelZeroKey,
    ) -> Option<(wgpu::Texture, wgpu::TextureView)> {
        self.decoded_level_zero_views
            .get(&storage)?
            .iter()
            .find_map(|key| {
                let resident = self.textures.get(key)?;
                // A source can die after retirement. Upgrade an actual live
                // view and recompute the complete backing identity; if all
                // sources died, a recycled address must upload a new texture.
                let live = resident.source.upgrade()?;
                if resident.baked_level_zero_only
                    || DecodedLevelZeroKey::from_source(&live) != Some(storage)
                {
                    return None;
                }
                Some((resident._texture.clone(), resident.view.clone()))
            })
    }

    fn ensure_texture_with_usage(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        source: &Arc<Texture>,
        stats: &mut Stats,
        baked_level_zero_only: bool,
    ) -> Result<(), GpuError> {
        let key = Arc::as_ptr(source) as usize;
        // The baked profile admits only decoded linear sources. Keep the
        // ordinary compressed and unsupported-format fallback paths intact.
        let baked_level_zero_only = baked_level_zero_only && source.compressed_data().is_none();
        let promoting = if let Some(resident) = self.textures.get_mut(&key) {
            if baked_level_zero_only || !resident.baked_level_zero_only {
                return Ok(());
            }
            let ordinary_mips = if needs_ordinary_decoded_mips(source) {
                source.max_mip_levels()
            } else {
                source.mip_levels()
            };
            if resident._texture.mip_level_count() == ordinary_mips {
                // Ordinary level-zero sources need no replacement or upload.
                resident.baked_level_zero_only = false;
                return Ok(());
            }
            true
        } else {
            false
        };
        crate::gpu::check_extent(device, source.width(), source.height())?;
        let sampler = (
            source.address_modes(),
            source.filter(),
            source.linear_level_zero(),
        );
        self.samplers
            .entry(sampler)
            .or_insert_with(|| make_sampler(device, sampler, self.anisotropy_clamp));
        // Do not enroll a baked-first entry or a mip-chain promotion in
        // ordinary sharing. A same-Arc ordinary level-zero transition above
        // retains its original allocation and the R70 lifecycle unchanged.
        let storage = if baked_level_zero_only || promoting {
            None
        } else {
            DecodedLevelZeroKey::from_source(source)
        };
        let shared = storage.and_then(|storage| self.shared_decoded_level_zero(storage));
        let uploaded = shared.is_none();
        let (texture, view) = shared.unwrap_or_else(|| {
            upload_texture_with_mips(device, queue, source, baked_level_zero_only)
        });
        if promoting {
            // Ordinary uploads precede group creation. Only groups referring
            // to the replaced view must be rebuilt; previously submitted
            // commands retain their own resources until completion.
            self.material_groups
                .retain_resident(|resident| resident != key);
            self.single_tex_groups.remove(&key);
            self.custom_tex_groups.remove(&key);
        }
        self.textures.insert(
            key,
            GpuTexture {
                source: Arc::downgrade(source),
                _texture: texture,
                view,
                sampler,
                baked_level_zero_only,
            },
        );
        if let Some(storage) = storage {
            self.decoded_level_zero_views
                .entry(storage)
                .or_default()
                .push(key);
        }
        stats.texture_uploads += u32::from(uploaded);
        Ok(())
    }

    // The explicit profile shares the ordinary source Arc and weak lifetime.
    // A baked-only first use needs no mip pyramid; ordinary consumers have
    // already uploaded or promoted their sources before these frame bindings.
    pub(crate) fn ensure_baked_texture(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        source: &Arc<Texture>,
        stats: &mut Stats,
    ) -> Result<(), GpuError> {
        self.ensure_texture_with_usage(device, queue, source, stats, true)?;
        let key = (
            source.address_modes(),
            source.filter(),
            source.filter() == TextureFilter::Linear,
        );
        self.samplers
            .entry(key)
            .or_insert_with(|| make_sampler(device, key, 1));
        stats.resident_textures = self.textures.len();
        Ok(())
    }

    pub(crate) fn baked_texture_view_and_sampler(
        &self,
        source: &Arc<Texture>,
    ) -> (&wgpu::TextureView, &wgpu::Sampler) {
        let key = (
            source.address_modes(),
            source.filter(),
            source.filter() == TextureFilter::Linear,
        );
        (
            &self.textures[&(Arc::as_ptr(source) as usize)].view,
            &self.samplers[&key],
        )
    }

    pub(crate) fn tex_view_and_sampler(
        &self,
        key: usize,
        is_normal_fallback: bool,
    ) -> (&wgpu::TextureView, &wgpu::Sampler) {
        if key == 0 {
            let view = if is_normal_fallback {
                &self.flat_normal_view
            } else {
                &self.white_view
            };
            (view, &self.samplers[&DEFAULT_SAMPLER])
        } else {
            let t = &self.textures[&key];
            (&t.view, &self.samplers[&t.sampler])
        }
    }

    fn ensure_material_group(
        &mut self,
        device: &wgpu::Device,
        layout: &wgpu::BindGroupLayout,
        key: MaterialTexKey,
    ) {
        if self.material_groups.touch(key) {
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
        let state = CustomPipelineState {
            transparent,
            double_sided,
            sample_count: pipe.samples,
            format: pipe.hdr_format,
        };
        // Borrow the source text for hits, including additional pipeline
        // states: neither uniform params nor labels/hints identify a program.
        if let Some(variants) = self.custom_pipelines.get_mut(source.wgsl.as_str()) {
            if let Entry::Vacant(entry) = variants.entry(state) {
                entry.insert(CustomPipelineEntry::new(pipe.compile_custom_pipeline(
                    device,
                    source,
                    transparent,
                    double_sided,
                )?));
                self.custom_pipeline_pending = true;
            }
        } else {
            let pipeline =
                pipe.compile_custom_pipeline(device, source, transparent, double_sided)?;
            self.custom_pipelines.insert(
                source.wgsl.clone(),
                HashMap::from([(state, CustomPipelineEntry::new(pipeline))]),
            );
            self.custom_pipeline_pending = true;
        }
        Ok(())
    }

    /// Commit recency only after the renderer's successful submission check.
    /// The exact prepared shader text/state pairs are the only active keys.
    pub fn retain_submitted_custom_pipelines(&mut self, pipe: &Pipelines, prepared: &Prepared) {
        if self.custom_pipelines.is_empty() {
            self.custom_pipeline_pending = false;
            return;
        }

        // Assign distinct current ranks from draw order. A repeated variant
        // takes its last draw ordinal; all current ranks exceed inactive ranks.
        for (i, item) in prepared.custom_draws.iter().enumerate() {
            let state = CustomPipelineState {
                transparent: item.transparent,
                double_sided: item.double_sided,
                sample_count: pipe.samples,
                format: pipe.hdr_format,
            };
            let entry = self
                .custom_pipelines
                .get_mut(item.shader.wgsl.as_str())
                .unwrap()
                .get_mut(&state)
                .unwrap();
            entry.active = true;
            entry.last_use = CUSTOM_PIPELINE_INACTIVE_LIMIT + i + 1;
        }

        // Previously submitted inactive variants have unique ranks: every
        // successful frame assigns them from deterministic recency order.
        // Never-submitted entries have rank zero and are discarded if inactive.
        let mut inactive: Vec<_> = self
            .custom_pipelines
            .values_mut()
            .flat_map(|variants| variants.values_mut())
            .filter(|entry| !entry.active && entry.last_use != 0)
            .collect();
        inactive.sort_unstable_by_key(|entry| std::cmp::Reverse(entry.last_use));
        for (i, entry) in inactive.into_iter().enumerate() {
            entry.last_use = CUSTOM_PIPELINE_INACTIVE_LIMIT.saturating_sub(i);
        }

        // Encoded commands have already been submitted; dropping our cached
        // handles doesn't retire resources still owned by in-flight commands.
        // Drop empty outer buckets as well, releasing the exact source text.
        self.custom_pipelines.retain(|_, variants| {
            variants.retain(|_, entry| {
                entry.active = false;
                entry.last_use != 0
            });
            !variants.is_empty()
        });
        self.custom_pipeline_pending = false;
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

    pub fn custom_pipeline(&self, wgsl: &str, state: CustomPipelineState) -> &wgpu::RenderPipeline {
        &self.custom_pipelines[wgsl][&state].pipeline
    }

    // R68 test-only inspection of genuine native cached resources.
    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) fn r68_test_texture(&self, key: usize) -> Option<&wgpu::Texture> {
        self.textures.get(&key).map(|t| &t._texture)
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) fn r68_test_group_inventory(&self) -> (usize, usize, usize) {
        (
            self.textures.len(),
            self.material_groups.len(),
            self.single_tex_groups.len(),
        )
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) fn r68_test_has_material_group(&self, key: &MaterialTexKey) -> bool {
        self.material_groups.contains_key(key)
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) fn r59_test_pipeline_inventory(&self) -> (usize, usize, usize) {
        (
            self.custom_pipelines.len(),
            self.custom_pipelines.values().map(HashMap::len).sum(),
            self.custom_pipelines.keys().map(String::len).sum(),
        )
    }

    #[cfg(all(test, not(target_arch = "wasm32")))]
    pub(crate) fn r59_test_has_pipeline(&self, wgsl: &str, state: CustomPipelineState) -> bool {
        self.custom_pipelines
            .get(wgsl)
            .is_some_and(|variants| variants.contains_key(&state))
    }

    pub fn cached_custom_pipeline_count(&self) -> usize {
        self.custom_pipelines.values().map(HashMap::len).sum()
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
    let reallocated = ensure_buffer_capacity(device, buffer, label, usage, required)?;
    queue.write_buffer(buffer, 0, bytes);
    #[cfg(all(test, not(target_arch = "wasm32")))]
    if label == "Tria custom_instances" {
        crate::gpu::r106_custom_instance_tests::record_upload(0, buffer.size(), bytes);
    }
    #[cfg(all(test, not(target_arch = "wasm32")))]
    if label == "Tria morph_weights" {
        crate::gpu::r105_morph_upload_tests::record_upload(0, buffer.size(), bytes);
    }
    #[cfg(all(test, not(target_arch = "wasm32")))]
    if label == "Tria custom_params" {
        crate::gpu::r104_custom_uniform_tests::record_upload(buffer.size(), bytes);
    }
    #[cfg(all(test, not(target_arch = "wasm32")))]
    if label == "Tria particle_instances" {
        r102_record_particle_upload(0, buffer.size(), bytes);
    }
    #[cfg(all(test, not(target_arch = "wasm32")))]
    if label == "Tria splat_instances" {
        r103_record_splat_upload(0, buffer.size(), bytes);
    }
    #[cfg(all(test, not(target_arch = "wasm32")))]
    r87_record_cluster_upload(label, buffer.size(), [0, 0], bytes);
    Ok(reallocated)
}

fn ensure_buffer_capacity(
    device: &wgpu::Device,
    buffer: &mut wgpu::Buffer,
    label: &str,
    usage: wgpu::BufferUsages,
    required: u64,
) -> Result<bool, GpuError> {
    // The storage streams allocated here are bound in their entirety, not
    // through a window into a larger allocation. Their binding limit can be
    // strictly lower than the device's generic maximum buffer size.
    let storage = usage.contains(wgpu::BufferUsages::STORAGE);
    let max = if storage {
        storage_buffer_limit(device)
    } else {
        device.limits().max_buffer_size
    };
    check_buffer_size(required, max)?;
    if required <= buffer.size() && buffer.size() <= max {
        return Ok(false);
    }
    let cap = growth_capacity(required, max, storage)?;
    *buffer = make_buffer(device, label, cap, usage);
    Ok(true)
}

/// Geometric growth may not cross a whole-storage binding limit, including
/// a non-power-of-two limit. The storage binding range must be 4-byte aligned.
fn growth_capacity(required: u64, max: u64, storage: bool) -> Result<u64, GpuError> {
    let max = if storage { max & !3 } else { max };
    check_buffer_size(required, max)?;
    Ok(required.checked_next_power_of_two().unwrap_or(max).min(max))
}

fn storage_buffer_limit(device: &wgpu::Device) -> u64 {
    let limits = device.limits();
    limits
        .max_buffer_size
        .min(u64::from(limits.max_storage_buffer_binding_size))
}

fn check_buffer_size(size: u64, max: u64) -> Result<(), GpuError> {
    if size > max {
        return Err(GpuError::BufferTooLarge { size, max });
    }
    Ok(())
}

fn check_storage_buffer(device: &wgpu::Device, size: u64) -> Result<(), GpuError> {
    check_buffer_size(size, storage_buffer_limit(device))
}

pub(crate) fn check_buffer(device: &wgpu::Device, size: u64) -> Result<(), GpuError> {
    check_buffer_size(size, device.limits().max_buffer_size)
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

fn compressed_wgpu_format(
    device: &wgpu::Device,
    fmt: tria_render::CompressedFormat,
) -> Option<wgpu::TextureFormat> {
    let f = device.features();
    match fmt {
        tria_render::CompressedFormat::Bc7RgbaUnorm
            if f.contains(wgpu::Features::TEXTURE_COMPRESSION_BC) =>
        {
            Some(wgpu::TextureFormat::Bc7RgbaUnorm)
        }
        tria_render::CompressedFormat::Bc7RgbaUnormSrgb
            if f.contains(wgpu::Features::TEXTURE_COMPRESSION_BC) =>
        {
            Some(wgpu::TextureFormat::Bc7RgbaUnormSrgb)
        }
        tria_render::CompressedFormat::Etc2Rgba8Unorm
            if f.contains(wgpu::Features::TEXTURE_COMPRESSION_ETC2) =>
        {
            Some(wgpu::TextureFormat::Etc2Rgba8Unorm)
        }
        tria_render::CompressedFormat::Etc2Rgba8UnormSrgb
            if f.contains(wgpu::Features::TEXTURE_COMPRESSION_ETC2) =>
        {
            Some(wgpu::TextureFormat::Etc2Rgba8UnormSrgb)
        }
        tria_render::CompressedFormat::Astc4x4RgbaUnorm
            if f.contains(wgpu::Features::TEXTURE_COMPRESSION_ASTC) =>
        {
            Some(wgpu::TextureFormat::Astc {
                block: wgpu::AstcBlock::B4x4,
                channel: wgpu::AstcChannel::Unorm,
            })
        }
        tria_render::CompressedFormat::Astc4x4RgbaUnormSrgb
            if f.contains(wgpu::Features::TEXTURE_COMPRESSION_ASTC) =>
        {
            Some(wgpu::TextureFormat::Astc {
                block: wgpu::AstcBlock::B4x4,
                channel: wgpu::AstcChannel::UnormSrgb,
            })
        }
        _ => None,
    }
}

fn needs_ordinary_decoded_mips(source: &Texture) -> bool {
    source.filter() == TextureFilter::Linear
        && !source.linear_level_zero()
        && source.mip_levels() == 1
        && (source.width() > 1 || source.height() > 1)
}

fn upload_texture_with_mips(
    device: &wgpu::Device,
    queue: &wgpu::Queue,
    source: &Texture,
    baked_level_zero_only: bool,
) -> (wgpu::Texture, wgpu::TextureView) {
    if let Some((fmt, mips)) = source.compressed_data() {
        if let Some(wgpu_fmt) = compressed_wgpu_format(device, fmt) {
            let (bw, bh) = fmt.block_dimensions();
            let block_bytes = fmt.block_bytes();
            let texture = device.create_texture(&wgpu::TextureDescriptor {
                label: Some("Tria GPU-compressed texture"),
                size: extent(source.width(), source.height()),
                mip_level_count: mips.len() as u32,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu_fmt,
                usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
                view_formats: &[],
            });
            for (level, mip) in mips.iter().enumerate() {
                let blocks_x = mip.width.div_ceil(bw);
                let blocks_y = mip.height.div_ceil(bh);
                queue.write_texture(
                    wgpu::TexelCopyTextureInfo {
                        texture: &texture,
                        mip_level: level as u32,
                        origin: wgpu::Origin3d::ZERO,
                        aspect: wgpu::TextureAspect::All,
                    },
                    &mip.data,
                    wgpu::TexelCopyBufferLayout {
                        offset: 0,
                        bytes_per_row: Some(blocks_x * block_bytes),
                        rows_per_image: Some(blocks_y),
                    },
                    extent(blocks_x * bw, blocks_y * bh),
                );
            }
            let view = texture.create_view(&Default::default());
            return (texture, view);
        }
        // Adapter lacks this hardware compression feature: fall back safely to 1x1 white
        return create_1x1_texture(
            device,
            queue,
            texture_wgpu_format(source.color_space()),
            [255; 4],
        );
    }
    let format = texture_wgpu_format(source.color_space());
    // Preserve the ordinary stored/generated chain. The explicit baked-only
    // route samples LOD0 and uploads that level without cloning the source.
    let owned_with_mips;
    let tex_ref = if !baked_level_zero_only && needs_ordinary_decoded_mips(source) {
        let mut cloned = source.clone();
        cloned.generate_mipmaps();
        owned_with_mips = Some(cloned);
        owned_with_mips.as_ref().unwrap()
    } else {
        source
    };
    let mip_count = if baked_level_zero_only {
        1
    } else {
        tex_ref.mip_levels()
    };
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

fn pack_draw_records_texels(records: &[DrawRecordV5]) -> Vec<[f32; 4]> {
    let mut out = Vec::with_capacity(records.len() * 10);
    for r in records {
        out.extend_from_slice(&r.model);
        out.extend_from_slice(&r.normal);
        out.push([
            r.meta[0] as f32,
            r.meta[1] as f32,
            r.meta[2] as f32,
            r.meta[3] as f32,
        ]);
        out.push([
            r.morph_meta[0] as f32,
            r.morph_meta[1] as f32,
            r.morph_meta[2] as f32,
            r.morph_meta[3] as f32,
        ]);
    }
    out
}

fn pack_materials_texels(mats: &[PhysicalMaterialUniformV5]) -> Vec<[f32; 4]> {
    let mut out = Vec::with_capacity(mats.len() * 15);
    for m in mats {
        out.push(m.base_color);
        out.push(m.emissive_cutoff);
        out.push(m.pbr_params);
        out.push(m.clearcoat_ior_trans);
        out.push(m.sheen_color_rough);
        out.push(m.iridescence_params);
        out.push([
            m.flags[0] as f32,
            m.flags[1] as f32,
            m.flags[2] as f32,
            m.flags[3] as f32,
        ]);
        out.push(m.uv_base);
        out.push(m.uv_normal);
        out.push(m.uv_mr);
        out.push(m.uv_ao);
        out.push(m.uv_emissive);
        out.push(m.uv_rot0);
        out.push(m.uv_rot1);
        out.push(m.anisotropy);
    }
    out
}

fn pack_skin_matrices_texels(mats: &[[[f32; 4]; 4]]) -> Vec<[f32; 4]> {
    let mut out = Vec::with_capacity(mats.len() * 4);
    for m in mats {
        out.extend_from_slice(m);
    }
    out
}

fn pack_morph_weights_texels(weights: &[f32]) -> Vec<[f32; 4]> {
    let (chunks, rem) = weights.as_chunks::<4>();
    let mut out = Vec::with_capacity(chunks.len() + usize::from(!rem.is_empty()));
    out.extend_from_slice(chunks);
    if !rem.is_empty() {
        let mut tail = [0.0_f32; 4];
        tail[..rem.len()].copy_from_slice(rem);
        out.push(tail);
    }
    out
}

fn pack_lights_texels(lights: &[GpuLightV4]) -> Vec<[f32; 4]> {
    let mut out = Vec::with_capacity(lights.len() * 4);
    for l in lights {
        out.push(l.position_or_dir);
        out.push(l.color_intensity);
        out.push(l.spot_dir_range);
        out.push(l.spot_angles);
    }
    out
}

// Mode 2 uses the same cell binding. Full storage retains the original
// integer cell prefix, then six vec2<u32> words carrying exact f32 bits.
// The old path borrows the original bytes without allocation or copying.
fn cluster_storage_cells<'a>(
    cells: &'a [[u32; 2]],
    query: Option<&[[f32; 4]; 3]>,
) -> Cow<'a, [[u32; 2]]> {
    let Some(rows) = query else {
        return Cow::Borrowed(cells);
    };
    let mut packet = Vec::with_capacity(cells.len() + 6);
    packet.extend_from_slice(cells);
    for row in rows {
        packet.push([row[0].to_bits(), row[1].to_bits()]);
        packet.push([row[2].to_bits(), row[3].to_bits()]);
    }
    Cow::Owned(packet)
}

// Tier 1 packs two integer cells per texel. Stable clip rows are appended
// as three raw Rgba32Float texels (not converted from integer bit patterns).
fn cluster_texture_cells(cells: &[[u32; 2]], query: Option<&[[f32; 4]; 3]>) -> Vec<[f32; 4]> {
    let mut packet = pack_cluster_cells_texels(cells);
    if let Some(rows) = query {
        packet.extend_from_slice(rows);
    }
    packet
}

fn pack_cluster_cells_texels(cells: &[[u32; 2]]) -> Vec<[f32; 4]> {
    let (chunks, rem) = cells.as_chunks::<2>();
    let mut out = Vec::with_capacity(chunks.len() + usize::from(!rem.is_empty()));
    for pair in chunks {
        out.push([
            pair[0][0] as f32,
            pair[0][1] as f32,
            pair[1][0] as f32,
            pair[1][1] as f32,
        ]);
    }
    if let Some(last) = rem.first() {
        out.push([last[0] as f32, last[1] as f32, 0.0, 0.0]);
    }
    out
}

fn pack_cluster_indices_texels(indices: &[u32]) -> Vec<[f32; 4]> {
    let (chunks, rem) = indices.as_chunks::<4>();
    let mut out = Vec::with_capacity(chunks.len() + usize::from(!rem.is_empty()));
    for c in chunks {
        out.push([c[0] as f32, c[1] as f32, c[2] as f32, c[3] as f32]);
    }
    if !rem.is_empty() {
        let mut tail = [0.0_f32; 4];
        for (dst, &src) in tail.iter_mut().zip(rem.iter()) {
            *dst = src as f32;
        }
        out.push(tail);
    }
    out
}

fn make_sampler(
    device: &wgpu::Device,
    (modes, filter, linear_level_zero): SamplerKey,
    anisotropy_clamp: u16,
) -> wgpu::Sampler {
    let [u, v] = modes.map(|mode| match mode {
        AddressMode::Repeat => wgpu::AddressMode::Repeat,
        AddressMode::MirrorRepeat => wgpu::AddressMode::MirrorRepeat,
        AddressMode::ClampToEdge => wgpu::AddressMode::ClampToEdge,
    });
    let nearest = filter == TextureFilter::Nearest;
    let level_zero = nearest || linear_level_zero;
    let mode = if nearest {
        wgpu::FilterMode::Nearest
    } else {
        wgpu::FilterMode::Linear
    };
    device.create_sampler(&wgpu::SamplerDescriptor {
        label: Some(if nearest {
            "Tria nearest level-0 sampler"
        } else if linear_level_zero {
            "Tria linear level-0 sampler"
        } else {
            "Tria anisotropic PBR sampler"
        }),
        address_mode_u: u,
        address_mode_v: v,
        mag_filter: mode,
        min_filter: mode,
        mipmap_filter: mode,
        lod_max_clamp: if level_zero {
            0.0
        } else {
            wgpu::SamplerDescriptor::default().lod_max_clamp
        },
        anisotropy_clamp: if level_zero {
            1
        } else {
            anisotropy_clamp.max(1)
        },
        ..Default::default()
    })
}

#[cfg(test)]
mod buffer_growth_tests {
    use super::*;

    #[test]
    fn r65_cluster_query_rows_append_exactly_in_both_data_tiers() {
        let cells = [[1u32, 2], [3, 4], [5, 6]];
        let rows = [
            [1.25f32, -0.0, -3.5, 17.0],
            [0.0, -1.0, 0.0000001, -0.25],
            [-1.0, 2.0, -4.0, 0.75],
        ];
        let old_storage = cluster_storage_cells(&cells, None);
        assert!(matches!(&old_storage, Cow::Borrowed(_)));
        assert_eq!(old_storage.as_ref(), &cells);
        let storage = cluster_storage_cells(&cells, Some(&rows));
        assert_eq!(storage.len(), cells.len() + 6);
        assert_eq!(&storage[..cells.len()], &cells);
        for (i, row) in rows.iter().enumerate() {
            let words = &storage[cells.len() + 2 * i..cells.len() + 2 * i + 2];
            assert_eq!(
                [words[0][0], words[0][1], words[1][0], words[1][1]],
                row.map(f32::to_bits)
            );
        }
        let old_texture = cluster_texture_cells(&cells, None);
        assert_eq!(old_texture, pack_cluster_cells_texels(&cells));
        let texture = cluster_texture_cells(&cells, Some(&rows));
        assert_eq!(texture.len(), cells.len().div_ceil(2) + 3);
        assert_eq!(&texture[..old_texture.len()], &old_texture);
        for (received, expected) in texture[old_texture.len()..].iter().zip(rows) {
            assert_eq!(received.map(f32::to_bits), expected.map(f32::to_bits));
        }
        assert_eq!(size_of::<[[f32; 4]; 3]>(), 48);
    }

    #[test]
    fn constant_mask_flag_preserves_draw_record_storage_and_data_texture_layout() {
        let record = DrawRecordV5 {
            meta: [3, 5, 7, 9],
            morph_meta: [2, 4, 1, 0],
            ..DrawRecordV5::zeroed()
        };
        assert_eq!(size_of::<DrawRecordV5>(), 160);
        let texels = pack_draw_records_texels(&[record]);
        assert_eq!(texels.len(), 10);
        assert_eq!(texels[8], [3., 5., 7., 9.]);
        assert_eq!(texels[9], [2., 4., 1., 0.]);
    }

    #[test]
    fn exact_mask_texture_alpha_preserves_material_storage_and_data_texture_layout() {
        let alpha = 128.0_f32 / 255.0;
        let mut record = PhysicalMaterialUniformV5::zeroed();
        record.flags[2] = 1;
        record.anisotropy[3] = alpha;
        assert_eq!(size_of::<PhysicalMaterialUniformV5>(), 240);
        let texels = pack_materials_texels(&[record]);
        assert_eq!(texels.len(), 15);
        assert_eq!(texels[6][2], 1.0);
        assert_eq!(texels[14][3].to_bits(), alpha.to_bits());
    }

    #[test]
    fn explicit_raw_mask_flag_preserves_material_storage_and_data_texture_layout() {
        let mut record = PhysicalMaterialUniformV5::zeroed();
        record.flags[3] = 1;
        assert_eq!(size_of::<PhysicalMaterialUniformV5>(), 240);
        let texels = pack_materials_texels(&[record]);
        assert_eq!(texels.len(), 15);
        assert_eq!(texels[6], [0., 0., 0., 1.]);
    }

    #[test]
    fn raw_mask_segments_preserve_exact_source_attributes_and_bounds() {
        use tria_geometry::Vertex;
        use tria_math::Vec3;
        let mesh = MeshData::from_lines(
            vec![
                Vertex {
                    position: Vec3::ZERO,
                    normal: Vec3::Y,
                    uv: [0.1, 0.2],
                },
                Vertex {
                    position: Vec3::X,
                    normal: Vec3::Z,
                    uv: [0.3, 0.4],
                },
                Vertex {
                    position: Vec3::Y,
                    normal: Vec3::X,
                    uv: [0.5, 0.6],
                },
            ],
            vec![0, 1, 2, 0],
        )
        .unwrap()
        .with_colors(vec![[1., 0., 0., 0.2], [0., 1., 0., 0.8], [0., 0., 1., 1.]])
        .unwrap()
        .with_skinning(
            vec![[1, 2, 3, 4], [4, 3, 2, 1], [5, 6, 7, 8]],
            vec![[0.5, 0.5, 0., 0.], [1., 0., 0., 0.], [0., 0., 0.5, 0.5]],
        )
        .unwrap()
        .with_tangents(vec![[1., 0., 0., 1.], [0., 1., 0., -1.], [0., 0., 1., 1.]])
        .unwrap();
        assert_eq!(size_of::<GpuVertex>(), 96);
        assert_eq!(raw_mask_line_bytes(4, 384).unwrap(), 384);
        assert!(matches!(
            raw_mask_line_bytes(4, 383),
            Err(GpuError::BufferTooLarge {
                size: 384,
                max: 383
            })
        ));
        for invalid in [0, 1, u64::from(u32::MAX) + 1, u64::MAX] {
            assert!(raw_mask_line_bytes(invalid, u64::MAX).is_err());
        }
        assert!(raw_mask_line_vertices(&mesh, 383).is_err());
        let expanded = raw_mask_line_vertices(&mesh, 384).unwrap();
        assert_eq!(expanded.len(), 4);
        let vertex = source_vertex(&mesh);
        for (i, (&source, &actual)) in mesh.indices().iter().zip(&expanded).enumerate() {
            let mut expected = vertex(source as usize);
            expected.uv0 = if i < 2 { [0.2, 0.8] } else { [0.2, 1.] };
            expected.uv1 = encode_source_vertex_id(source);
            assert_eq!(bytemuck::bytes_of(&actual), bytemuck::bytes_of(&expected));
        }
        for id in [0, 1, 65535, 65536, 65537, 0x12ab_cdef, u32::MAX] {
            let [lo, hi] = encode_source_vertex_id(id);
            assert_eq!((lo as u32) | ((hi as u32) << 16), id);
        }
    }

    #[test]
    fn raw_mask_draw_id_and_material_markers_fit_existing_data_textures() {
        let record = DrawRecordV5 {
            morph_meta: [2, 65540, 0, 1],
            ..DrawRecordV5::zeroed()
        };
        assert_eq!(size_of::<DrawRecordV5>(), 160);
        assert_eq!(pack_draw_records_texels(&[record])[9], [2., 65540., 0., 1.]);
        for mode in [1, 2, 3] {
            let mut material = PhysicalMaterialUniformV5::zeroed();
            material.flags[3] = mode;
            assert_eq!(size_of::<PhysicalMaterialUniformV5>(), 240);
            assert_eq!(pack_materials_texels(&[material])[6][3], mode as f32);
        }
    }

    #[test]
    fn capacity_never_crosses_binding_limit_or_wraps() {
        assert_eq!(growth_capacity(40_000, 49_152, true).unwrap(), 49_152);
        assert_eq!(growth_capacity(49_152, 49_153, true).unwrap(), 49_152);
        assert_eq!(growth_capacity(640, 49_152, true).unwrap(), 1024);
        assert!(matches!(
            growth_capacity(64_000, 49_152, true),
            Err(GpuError::BufferTooLarge {
                size: 64_000,
                max: 49_152
            })
        ));
        assert_eq!(growth_capacity(64_000, 131_072, false).unwrap(), 65_536);
        // Checked power-of-two growth falls back to the actual cap without
        // overflowing even with hypothetical enormous limits.
        assert_eq!(
            growth_capacity(u64::MAX - 3, u64::MAX, true).unwrap(),
            u64::MAX - 3
        );
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
mod residency_tests {
    use super::*;
    use crate::{Options, Renderer};

    #[test]
    #[ignore = "requires WebGPU adapter"]
    fn custom_pipeline_source_is_retained_once_across_state_variants() {
        const WGSL: &str = r#"
struct CustomParams { params: array<vec4<f32>, 4>, };
@group(1) @binding(0) var<uniform> u_params: CustomParams;
@fragment fn fs_main() -> @location(0) vec4<f32> { return u_params.params[0]; }
"#;
        for force_tier1 in [false, true] {
            let renderer = pollster::block_on(Renderer::headless(Options {
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let device = renderer.device();
            let queue = renderer.queue();
            let pipe = Pipelines::new(
                device,
                queue,
                renderer.format(),
                renderer.hdr_format(),
                renderer.sample_count(),
                renderer.tier(),
            );
            let mut cache = Cache::new(device, queue, &pipe, 1).unwrap();
            let source = CustomShaderSource::new("first label", WGSL);
            let states = [(false, false), (false, true), (true, false), (true, true)].map(
                |(transparent, double_sided)| CustomPipelineState {
                    transparent,
                    double_sided,
                    sample_count: pipe.samples,
                    format: pipe.hdr_format,
                },
            );
            for state in states {
                cache
                    .ensure_custom_pipeline(
                        device,
                        &pipe,
                        &source,
                        state.transparent,
                        state.double_sided,
                    )
                    .unwrap();
            }
            let pipelines = states.map(|state| cache.custom_pipeline(WGSL, state).clone());
            for (i, pipeline) in pipelines.iter().enumerate() {
                assert!(pipelines[..i].iter().all(|previous| previous != pipeline));
            }
            let mut changed_metadata = source.with_uniform_params([0.5; 16]);
            changed_metadata.label = "second label".to_owned();
            changed_metadata.hash ^= 1;
            for (state, pipeline) in states.into_iter().zip(&pipelines) {
                cache
                    .ensure_custom_pipeline(
                        device,
                        &pipe,
                        &changed_metadata,
                        state.transparent,
                        state.double_sided,
                    )
                    .unwrap();
                assert_eq!(cache.custom_pipeline(WGSL, state), pipeline);
            }
            assert_eq!(cache.cached_custom_pipeline_count(), 4);
            assert_eq!(cache.custom_pipelines.len(), 1);
            let retained_source_bytes = cache
                .custom_pipelines
                .keys()
                .map(String::len)
                .sum::<usize>();
            let retained_source_capacity = cache
                .custom_pipelines
                .keys()
                .map(String::capacity)
                .sum::<usize>();
            assert_eq!(retained_source_bytes, WGSL.len());
            println!(
                "tier {:?}: four unique blend/cull pipeline states reuse one {}-byte WGSL key ({} byte capacity) despite changed params, label and hash",
                renderer.tier(),
                retained_source_bytes,
                retained_source_capacity
            );
            cache.clear();
            assert_eq!(cache.cached_custom_pipeline_count(), 0);
            assert!(cache.custom_pipelines.is_empty());
            let _ = device.poll(wgpu::Maintain::Wait);
            renderer.check_errors().unwrap();
        }
    }

    #[test]
    #[ignore = "requires WebGPU adapter"]
    fn texture_replacement_and_resize_preserve_other_pixels_and_residency() {
        use tria_math::{Mat4, Vec3};
        use tria_render::{Draw, Material};
        use tria_scene::{Node, Scene};
        let texture = |rgba: [u8; 4]| Arc::new(Texture::new(1, 1, rgba.to_vec()).unwrap());
        for force_tier1 in [false, true] {
            let mut renderer = pollster::block_on(Renderer::headless(Options {
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let mesh = Arc::new(MeshData::plane(0.8, 1.2).unwrap());
            let fixed = texture([255, 0, 0, 255]);
            let old = texture([0, 0, 255, 255]);
            let mut scene = Scene::new();
            let left = scene.add_root(Node::new("left")).unwrap();
            let right = scene.add_root(Node::new("right")).unwrap();
            let panel = |id, x, image: &Arc<Texture>| {
                Draw::new(
                    id,
                    mesh.clone(),
                    Arc::new(Material {
                        texture: Some(image.clone()),
                        unlit: true,
                        ..Default::default()
                    }),
                    Mat4::from_translation(Vec3::new(x, 0.0, 0.4)),
                )
                .unwrap()
            };
            let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
            frame.draws.push(panel(left, -0.5, &fixed));
            frame.draws.push(panel(right, 0.5, &old));
            let sample = |rgba: &[u8], w: usize, h: usize, x: usize| {
                let i = ((h / 2) * w + x) * 4;
                <[u8; 4]>::try_from(&rgba[i..i + 4]).unwrap()
            };
            let first = renderer.render_to_rgba(&frame, 64, 64).unwrap();
            assert_eq!(first.stats.texture_uploads, 2);
            assert_eq!(first.stats.resident_textures, 2);
            assert_eq!(sample(&first.rgba, 64, 64, 16), [255, 0, 0, 255]);
            assert_eq!(sample(&first.rgba, 64, 64, 48), [0, 0, 255, 255]);
            let warm = renderer.render_to_rgba(&frame, 64, 64).unwrap();
            assert_eq!(warm.stats.texture_uploads, 0);

            let next = texture([0, 255, 0, 255]);
            frame.draws[1] = panel(right, 0.5, &next);
            drop(old);
            let changed = renderer.render_to_rgba(&frame, 64, 64).unwrap();
            assert_eq!(changed.stats.texture_uploads, 1);
            assert_eq!(changed.stats.resident_textures, 2);
            assert_eq!(sample(&changed.rgba, 64, 64, 16), [255, 0, 0, 255]);
            assert_eq!(sample(&changed.rgba, 64, 64, 48), [0, 255, 0, 255]);
            let resized = renderer.render_to_rgba(&frame, 80, 48).unwrap();
            assert_eq!(resized.stats.texture_uploads, 0);
            assert_eq!(resized.stats.resident_textures, 2);
            assert_eq!(sample(&resized.rgba, 80, 48, 20), [255, 0, 0, 255]);
            assert_eq!(sample(&resized.rgba, 80, 48, 60), [0, 255, 0, 255]);
            frame.draws.pop();
            drop(next);
            let retired = renderer.render_to_rgba(&frame, 80, 48).unwrap();
            assert_eq!(retired.stats.texture_uploads, 0);
            assert_eq!(retired.stats.resident_textures, 1);
            assert_eq!(sample(&retired.rgba, 80, 48, 20), [255, 0, 0, 255]);
        }
    }

    #[test]
    #[ignore = "requires WebGPU adapter"]
    fn historical_material_group_retention_is_bounded_on_both_tiers() {
        use tria_math::{Mat4, Vec3};
        use tria_render::{Draw, Material, ShadingModel};
        use tria_scene::{Node, Scene};
        let texture = |rgba: [u8; 4]| Arc::new(Texture::new(1, 1, rgba.to_vec()).unwrap());
        for force_tier1 in [false, true] {
            let mut renderer = pollster::block_on(Renderer::headless(Options {
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let mut base: Vec<_> = (0..17)
                .map(|i| texture([32 + i * 8, 255, 128, 255]))
                .collect();
            let mut cap: Vec<_> = (0..17)
                .map(|i| texture([255, 32 + i * 8, 255, 255]))
                .collect();
            let ptr = |t: &Arc<Texture>| Arc::as_ptr(t) as usize;
            {
                let device = renderer.device();
                let queue = renderer.queue();
                let pipelines = Pipelines::new(
                    device,
                    queue,
                    renderer.format(),
                    renderer.hdr_format(),
                    renderer.sample_count(),
                    renderer.tier(),
                );
                let mut cache = Cache::new(device, queue, &pipelines, 1).unwrap();
                let mut stats = Stats::default();
                for image in base.iter().chain(&cap) {
                    cache
                        .ensure_texture(device, queue, image, &mut stats)
                        .unwrap();
                }
                let all: Vec<_> = base
                    .iter()
                    .flat_map(|a| cap.iter().map(move |b| [ptr(a), 0, 0, 0, ptr(b)]))
                    .collect();
                cache.material_groups.begin_frame();
                for &key in &all {
                    cache.ensure_material_group(device, &pipelines.material_layout, key);
                }
                cache.material_groups.finish_frame();
                assert_eq!(
                    cache.material_groups.len(),
                    289,
                    "active groups are never capped"
                );
                let active = all[0];
                let keep = cache.material_group(active).clone();
                cache.material_groups.begin_frame();
                // The color/caster/outline passes may all request the same group.
                for _ in 0..3 {
                    cache.ensure_material_group(device, &pipelines.material_layout, active);
                }
                cache.material_groups.finish_frame();
                assert_eq!(cache.material_groups.len(), 257);
                assert_eq!(cache.material_group(active), &keep);
                let evicted = all
                    .iter()
                    .copied()
                    .find(|key| !cache.material_groups.contains_key(key))
                    .unwrap();
                cache.material_groups.begin_frame();
                cache.ensure_material_group(device, &pipelines.material_layout, evicted);
                cache.material_groups.finish_frame();
                assert_eq!(cache.material_groups.len(), 257);
                assert!(cache.material_groups.contains_key(&evicted));

                // Immediate retirement is still precise even if the map is at its cap.
                let retire_index = (1..base.len())
                    .find(|&i| {
                        all.iter().any(|key| {
                            key[0] == ptr(&base[i]) && cache.material_groups.contains_key(key)
                        })
                    })
                    .unwrap();
                let old = base.remove(retire_index);
                let old_ptr = ptr(&old);
                let dependent = all
                    .iter()
                    .filter(|key| key[0] == old_ptr && cache.material_groups.contains_key(key))
                    .count();
                assert!(dependent > 0);
                drop(old);
                cache.retire_textures();
                assert_eq!(cache.material_groups.len(), 257 - dependent);
                assert_eq!(cache.textures.len(), 33);
                assert_eq!(cache.material_group(active), &keep);
                assert_eq!(stats.texture_uploads, 34);
                cache.clear();
                assert_eq!(cache.material_groups.len(), 0);
                let _ = device.poll(wgpu::Maintain::Wait);
                renderer.check_errors().unwrap();
            }
            // Render enough distinct visible base+matcap combinations to exceed
            // the budget, then revisit. Exact RGBA against a cache-cleared
            // renderer establishes that evictions never change the picture.
            cap.push(texture([255, 200, 255, 255]));
            let mut reference = pollster::block_on(Renderer::headless(Options {
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let mesh = Arc::new(MeshData::plane(0.4, 0.4).unwrap());
            let mut scene = Scene::new();
            let nodes: Vec<_> = (0..16)
                .map(|_| scene.add_root(Node::new("material cache fixture")).unwrap())
                .collect();
            let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
            let mut original = None;
            for shift in (0..18).chain([0, 17, 17]) {
                frame.draws = (0..16)
                    .map(|i| {
                        Draw::new(
                            nodes[i],
                            mesh.clone(),
                            Arc::new(Material {
                                texture: Some(base[i].clone()),
                                matcap_texture: Some(cap[(i + shift) % cap.len()].clone()),
                                shading_model: ShadingModel::Matcap,
                                ..Default::default()
                            }),
                            Mat4::from_translation(Vec3::new(
                                (i % 4) as f32 * 0.5 - 0.75,
                                (i / 4) as f32 * 0.5 - 0.75,
                                0.4,
                            )),
                        )
                        .unwrap()
                    })
                    .collect();
                let a = renderer.render_to_rgba(&frame, 64, 64).unwrap();
                reference.clear_cache();
                let b = reference.render_to_rgba(&frame, 64, 64).unwrap();
                assert_eq!(a.stats.instances, 16);
                assert_eq!(a.stats.color_draws, b.stats.color_draws);
                assert_eq!(
                    a.rgba, b.rgba,
                    "group churn/revisit must preserve exact pixels"
                );
                if shift == 0 {
                    if let Some(original) = &original {
                        assert_eq!(&a.rgba, original);
                    } else {
                        assert!(
                            a.rgba
                                .as_chunks::<4>()
                                .0
                                .iter()
                                .any(|p| p[0] > 0 && p[1] > 0)
                        );
                        original = Some(a.rgba);
                    }
                } else {
                    assert_ne!(Some(&a.rgba), original.as_ref());
                }
            }
        }
    }

    #[test]
    #[ignore = "requires WebGPU adapter"]
    fn retiring_a_texture_invalidates_only_its_bind_groups() {
        for force_tier1 in [false, true] {
            let renderer = pollster::block_on(Renderer::headless(Options {
                force_tier1,
                ..Default::default()
            }))
            .unwrap();
            let device = renderer.device();
            let queue = renderer.queue();
            let pipelines = Pipelines::new(
                device,
                queue,
                renderer.format(),
                renderer.hdr_format(),
                renderer.sample_count(),
                renderer.tier(),
            );
            let mut cache = Cache::new(device, queue, &pipelines, 1).unwrap();
            let texture = |rgba: [u8; 4]| Arc::new(Texture::new(1, 1, rgba.to_vec()).unwrap());
            let stable = texture([255, 0, 0, 255]);
            let retiring = texture([0, 0, 255, 255]);
            let a = Arc::as_ptr(&stable) as usize;
            let b = Arc::as_ptr(&retiring) as usize;
            let mut stats = Stats::default();
            for image in [&stable, &retiring] {
                cache
                    .ensure_texture(device, queue, image, &mut stats)
                    .unwrap();
            }
            let fallback = [0; 5];
            let live = [a, a, 0, a, 0];
            // Exercise each base/normal/metalness-roughness/AO/emissive slot.
            let dependent: Vec<_> = (0..5)
                .map(|slot| {
                    let mut key = live;
                    key[slot] = b;
                    key
                })
                .collect();
            for key in [fallback, live]
                .into_iter()
                .chain(dependent.iter().copied())
            {
                cache.ensure_material_group(device, &pipelines.material_layout, key);
            }
            for key in [a, b] {
                cache.ensure_single_tex_group(device, &pipelines.single_tex_layout, key);
            }
            for key in [0, a, b] {
                cache.ensure_custom_tex_group(device, &pipelines.custom_params_layout, key);
            }
            let keep_fallback = cache.material_groups[&fallback].clone();
            let keep_live = cache.material_groups[&live].clone();
            let keep_single = cache.single_tex_groups[&a].clone();
            let keep_custom = cache.custom_tex_groups[&a].clone();
            let keep_custom_fallback = cache.custom_tex_groups[&0].clone();
            let old_material = cache.material_groups[&dependent[0]].clone();
            let old_single = cache.single_tex_groups[&b].clone();
            let old_custom = cache.custom_tex_groups[&b].clone();

            cache.retire_textures();
            assert_eq!(cache.material_groups.len(), 7);
            assert_eq!(cache.material_groups[&live], keep_live);
            assert_eq!(cache.single_tex_groups[&b], old_single);

            drop(retiring);
            cache.retire_textures();
            assert_eq!(cache.textures.len(), 1);
            assert!(!cache.textures.contains_key(&b));
            assert_eq!(cache.material_groups.len(), 2);
            assert!(
                dependent
                    .iter()
                    .all(|key| !cache.material_groups.contains_key(key))
            );
            assert_eq!(cache.material_groups[&fallback], keep_fallback);
            assert_eq!(cache.material_groups[&live], keep_live);
            assert_eq!(cache.single_tex_groups.len(), 1);
            assert_eq!(cache.single_tex_groups[&a], keep_single);
            assert_eq!(cache.custom_tex_groups.len(), 2);
            assert_eq!(cache.custom_tex_groups[&a], keep_custom);
            assert_eq!(cache.custom_tex_groups[&0], keep_custom_fallback);

            // The replacement may recycle the old Arc allocation. For a deterministic
            // ABA test, alias the freshly uploaded GPU texture under the retired key.
            // This models a new Arc with the same address without relying on malloc.
            let replacement = texture([0, 255, 0, 255]);
            cache
                .ensure_texture(device, queue, &replacement, &mut stats)
                .unwrap();
            let c = Arc::as_ptr(&replacement) as usize;
            if c != b {
                let entry = cache.textures.remove(&c).unwrap();
                assert!(cache.textures.insert(b, entry).is_none());
            }
            cache.ensure_material_group(device, &pipelines.material_layout, dependent[0]);
            cache.ensure_single_tex_group(device, &pipelines.single_tex_layout, b);
            cache.ensure_custom_tex_group(device, &pipelines.custom_params_layout, b);
            assert_ne!(cache.material_groups[&dependent[0]], old_material);
            assert_ne!(cache.single_tex_groups[&b], old_single);
            assert_ne!(cache.custom_tex_groups[&b], old_custom);
            assert_eq!(cache.material_groups[&live], keep_live);
            assert_eq!(stats.texture_uploads, 3);

            drop(stable);
            drop(replacement);
            cache.retire_textures();
            assert!(cache.textures.is_empty());
            assert!(cache.single_tex_groups.is_empty());
            assert_eq!(cache.material_groups.len(), 1);
            assert_eq!(cache.material_groups[&fallback], keep_fallback);
            assert_eq!(cache.custom_tex_groups.len(), 1);
            assert_eq!(cache.custom_tex_groups[&0], keep_custom_fallback);
            let _ = device.poll(wgpu::Maintain::Wait);
            renderer.check_errors().unwrap();
        }
    }
}
