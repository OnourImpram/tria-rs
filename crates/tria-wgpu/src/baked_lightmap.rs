//! Explicit bounded native opt-in diffuse baked irradiance.
//! Ordinary material and draw record layouts remain unchanged.
use std::{
    collections::{HashMap, HashSet},
    ops::Range,
    sync::Arc,
};

use tria_render::{
    CpuBakedLightmap, CpuBakedLightmapUv, Draw, Frame, Texture, TextureTransform,
    validate_baked_lightmaps,
};
use wgpu::{Device, Limits, Queue, TextureFormat, util::DeviceExt};

use crate::{
    GpuError, Stats,
    cache::{Cache, GpuVertex},
    gpu::check_extent,
    pipeline::{
        DEPTH_FORMAT, DRAW_ID_ATTRS, GPU_VERTEX_ATTRS, HDR_FORMAT, Pipelines, sampler_entry,
        tex2d_entry,
    },
    scene::{MaterialTexKey, OpaqueFaceCull, Prepared},
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

const MAX_BINDINGS: usize = 256;
const MAX_SOURCE_BYTES: u64 = 64 * 1024 * 1024;
const MAX_UV_DOMAIN: f64 = 65536.0;

/// Explicit linear RGB baked irradiance for an original native GPU frame draw.
/// The Arc is borrowed, so a source already resident as an ordinary texture
/// can reuse that exact GPU texture. Source alpha and sampling-view UV metadata
/// are ignored; the separate chart and transform select level-zero sampling.
#[derive(Clone, Copy, Debug)]
pub struct GpuBakedLightmap<'a> {
    /// Original draw ordinal before the renderer groups or filters draws.
    pub draw_index: usize,
    /// Decoded linear color source.
    pub source: &'a Arc<Texture>,
    /// Explicit primary or complementary chart.
    pub uv: CpuBakedLightmapUv,
    /// Explicit chart transform.
    pub transform: TextureTransform,
    /// Finite multiplier from 0 to 64.
    pub intensity: f32,
}

/// Why the standalone native GPU profile retained ordinary rendering.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuBakedLightmapFallback {
    /// The initial profile is supported only on the full WebGPU tier.
    UnsupportedTier,
    /// The negotiated HDR scene format or sample count cannot use this profile.
    UnsupportedFormat,
    /// The enabled binding limits cannot admit the additional private resources.
    UnsupportedLimits,
    /// The active request count or unique logical level-zero payload exceeds its bound.
    ResourceBudget,
    /// The authored chart or transformed coordinate domain exceeds the GPU bound.
    UnsupportedUvDomain,
    /// The actual packed opaque record stream could not prove the requested draws.
    PreparedScene,
}

/// Submission outcome of an explicitly requested native baked-lightmap profile.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum GpuBakedLightmapStatus {
    /// The opt-in opaque route submitted without an observed backend fault.
    Applied,
    /// No visible nonzero binding was admitted; ordinary rendering is retained.
    NoActiveDraws,
    /// Ordinary rendering is retained for an unsupported valid request.
    LegacyFallback(GpuBakedLightmapFallback),
}
use GpuBakedLightmapFallback as Fallback;
use GpuBakedLightmapStatus as Status;

pub(crate) fn limits_eligible(limits: &Limits) -> bool {
    limits.max_bind_groups >= 4
        && limits.max_bindings_per_bind_group >= 13
        && limits.max_sampled_textures_per_shader_stage >= 9
        && limits.max_samplers_per_shader_stage >= 8
        && limits.max_uniform_buffers_per_shader_stage >= 4
        && limits.max_storage_buffers_per_shader_stage >= 4
        && limits.max_uniform_buffer_binding_size >= 32
        && limits.max_buffer_size >= 32
}

fn visible(draw: &Draw, frame: &Frame) -> bool {
    draw.layer_mask & frame.layer_mask != 0
        && !draw.mesh.indices().is_empty()
        && !draw.material.fully_masked()
}

fn bounded_uv(request: GpuBakedLightmap<'_>, draw: &Draw) -> bool {
    let mut max = [0.0_f64; 2];
    let mut observe = |uv: [f32; 2]| {
        for (a, b) in max.iter_mut().zip(uv) {
            *a = a.max(f64::from(b).abs());
        }
    };
    match request.uv {
        CpuBakedLightmapUv::Primary => draw.mesh.vertices().iter().for_each(|v| observe(v.uv)),
        CpuBakedLightmapUv::Complementary => {
            let Some(uvs) = draw.mesh.secondary_sampling_uv() else {
                return false;
            };
            uvs.iter().copied().for_each(observe);
        }
    }
    let scale = request.transform.scale.map(|v| f64::from(v).abs());
    let offset = request.transform.offset.map(|v| f64::from(v).abs());
    max.iter().all(|&v| v <= MAX_UV_DOMAIN)
        && max[0] * scale[0] + max[1] * scale[1] + offset[0].max(offset[1]) <= MAX_UV_DOMAIN
}

#[derive(Clone, Copy)]
struct Record {
    index: u32,
    request: usize,
    textures: MaterialTexKey,
}

/// Optional sidecar: one entry per requested actually packed color record,
/// never an enlarged hot-path OpaqueItem or public GPU record layout.
pub(crate) struct RecordMap<'a> {
    requests: Vec<GpuBakedLightmap<'a>>,
    by_draw: HashMap<usize, usize>,
    records: Vec<Record>,
}

impl RecordMap<'_> {
    pub(crate) fn observe(&mut self, draw: &Draw, index: u32, textures: MaterialTexKey) {
        if let Some(&request) = self.by_draw.get(&(draw as *const Draw as usize)) {
            self.records.push(Record {
                index,
                request,
                textures,
            });
        }
    }

    pub(crate) fn complete(&self) -> bool {
        self.records.len() == self.requests.len()
            && self.records.windows(2).all(|w| w[0].index < w[1].index)
            && self
                .records
                .iter()
                .map(|r| r.request)
                .collect::<HashSet<_>>()
                .len()
                == self.requests.len()
    }
}

/// Validate every authored request, including zero and filtered draws, before
/// any render resources are uploaded. Then conservatively admit the bounded
/// hardware profile without altering the device or ordinary frame.
pub(crate) fn admit<'a>(
    frame: &Frame,
    requests: &[GpuBakedLightmap<'a>],
    device: &Device,
    tier: RenderTier,
    samples: u32,
    hdr: TextureFormat,
) -> Result<(Option<RecordMap<'a>>, Status), GpuError> {
    if requests.is_empty() {
        return Ok((None, Status::NoActiveDraws));
    }
    let mut cpu = Vec::new();
    cpu.try_reserve_exact(requests.len())
        .map_err(|_| GpuError::InvalidFrame("could not allocate baked-lightmap validation"))?;
    cpu.extend(requests.iter().map(|r| CpuBakedLightmap {
        draw_index: r.draw_index,
        source: r.source.as_ref(),
        uv: r.uv,
        transform: r.transform,
        intensity: r.intensity,
    }));
    validate_baked_lightmaps(frame, &cpu).map_err(GpuError::BakedLightmap)?;
    for r in requests {
        check_extent(device, r.source.width(), r.source.height())?;
    }
    let active = || {
        requests.iter().copied().filter(|r| {
            r.intensity / std::f32::consts::PI != 0.0 && visible(&frame.draws[r.draw_index], frame)
        })
    };
    let count = active().count();
    if count == 0 {
        return Ok((None, Status::NoActiveDraws));
    }
    let fallback = |reason| Ok((None, Status::LegacyFallback(reason)));
    if tier != RenderTier::WebGpuFull {
        return fallback(Fallback::UnsupportedTier);
    }
    if hdr != HDR_FORMAT || !matches!(samples, 1 | 4) {
        return fallback(Fallback::UnsupportedFormat);
    }
    if !limits_eligible(&device.limits()) {
        return fallback(Fallback::UnsupportedLimits);
    }
    if count > MAX_BINDINGS {
        return fallback(Fallback::ResourceBudget);
    }
    let mut seen = HashSet::new();
    let mut bytes = 0_u64;
    for r in active() {
        if !bounded_uv(r, &frame.draws[r.draw_index]) {
            return fallback(Fallback::UnsupportedUvDomain);
        }
        if seen.insert(Arc::as_ptr(r.source) as usize) {
            let Some(size) = u64::from(r.source.width())
                .checked_mul(u64::from(r.source.height()))
                .and_then(|v| v.checked_mul(4))
                .and_then(|v| bytes.checked_add(v))
            else {
                return fallback(Fallback::ResourceBudget);
            };
            bytes = size;
            if bytes > MAX_SOURCE_BYTES {
                return fallback(Fallback::ResourceBudget);
            }
        }
    }
    let requests: Vec<_> = active().collect();
    let by_draw = requests
        .iter()
        .enumerate()
        .map(|(i, r)| (&frame.draws[r.draw_index] as *const Draw as usize, i))
        .collect();
    Ok((
        Some(RecordMap {
            requests,
            by_draw,
            records: Vec::with_capacity(count),
        }),
        Status::Applied,
    ))
}

fn uniform(r: GpuBakedLightmap<'_>) -> [f32; 8] {
    let (s, c) = r.transform.rotation.sin_cos();
    [
        r.transform.offset[0],
        r.transform.offset[1],
        r.transform.scale[0],
        r.transform.scale[1],
        s,
        c,
        r.intensity / std::f32::consts::PI,
        if r.uv == CpuBakedLightmapUv::Complementary {
            1.0
        } else {
            0.0
        },
    ]
}

fn replace_once(source: String, old: &str, new: &str) -> String {
    assert_eq!(
        source.matches(old).count(),
        1,
        "baked lightmap shader seam changed"
    );
    source.replacen(old, new, 1)
}

fn compose() -> String {
    let mut src = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    src = replace_once(
        src,
        "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)",
        "fn fs_baked_lightmap(p: VertexOut, @builtin(front_facing) front_facing: bool)",
    );
    src = replace_once(
        src,
        "    // Primary directional sun + 4-cascade CSM shadow visibility",
        "    linear = baked_diffuse(linear, p.uv, albedo, metallic, ao);\n\n    // Primary directional sun + 4-cascade CSM shadow visibility",
    );
    src.push_str(include_str!("../shaders/baked_lightmap.wgsl"));
    src
}

pub(crate) struct Pipeline {
    layout: wgpu::BindGroupLayout,
    pipelines: [wgpu::RenderPipeline; 3],
}

impl Pipeline {
    pub(crate) fn new(device: &Device, pipe: &Pipelines, samples: u32) -> Self {
        Self::new_variant(
            device,
            pipe,
            samples,
            compose(),
            "fs_baked_lightmap",
            [
                "Tria baked lightmap textures",
                "Tria native baked lightmap pipeline layout",
                "Tria native baked lightmap shader",
                "Tria opaque baked lightmap",
            ],
        )
    }

    // Identical private six-slot chart layout and general opaque state for
    // the separate native profiles; their composed fragment code is distinct.
    pub(crate) fn new_variant(
        device: &Device,
        pipe: &Pipelines,
        samples: u32,
        source: String,
        fragment_entry: &str,
        labels: [&str; 4],
    ) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let mut entries = Vec::with_capacity(13);
        for slot in 0..6 {
            entries.push(tex2d_entry(slot * 2, f));
            entries.push(sampler_entry(slot * 2 + 1, f));
        }
        entries.push(wgpu::BindGroupLayoutEntry {
            binding: 12,
            visibility: f,
            ty: wgpu::BindingType::Buffer {
                ty: wgpu::BufferBindingType::Uniform,
                has_dynamic_offset: false,
                min_binding_size: wgpu::BufferSize::new(32),
            },
            count: None,
        });
        Self::with_entries(
            device,
            pipe,
            samples,
            source,
            ["vs_main", fragment_entry],
            labels,
            &entries,
        )
    }

    /// Native independent dual-chart variant. Existing private one-chart
    /// layouts and all ordinary pipeline state remain unchanged.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn new_dual_variant(
        device: &Device,
        pipe: &Pipelines,
        samples: u32,
        source: String,
        fragment_entry: &str,
        labels: [&str; 4],
    ) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let mut entries = Vec::with_capacity(15);
        for slot in 0..7 {
            entries.push(tex2d_entry(slot * 2, f));
            entries.push(sampler_entry(slot * 2 + 1, f));
        }
        entries.push(wgpu::BindGroupLayoutEntry {
            binding: 14,
            visibility: f,
            ty: wgpu::BindingType::Buffer {
                ty: wgpu::BufferBindingType::Uniform,
                has_dynamic_offset: false,
                min_binding_size: wgpu::BufferSize::new(64),
            },
            count: None,
        });
        Self::with_entries(
            device,
            pipe,
            samples,
            source,
            ["vs_main", fragment_entry],
            labels,
            &entries,
        )
    }

    /// Native private scalar uniform only: five ordinary texture/sampler pairs
    /// and a single 32-byte uniform at binding 10; no extra texture source.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn new_uniform_variant(
        device: &Device,
        pipe: &Pipelines,
        samples: u32,
        source: String,
        fragment_entry: &str,
        labels: [&str; 4],
    ) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let mut entries = Vec::with_capacity(11);
        for slot in 0..5 {
            entries.push(tex2d_entry(slot * 2, f));
            entries.push(sampler_entry(slot * 2 + 1, f));
        }
        entries.push(wgpu::BindGroupLayoutEntry {
            binding: 10,
            visibility: f,
            ty: wgpu::BindingType::Buffer {
                ty: wgpu::BufferBindingType::Uniform,
                has_dynamic_offset: false,
                min_binding_size: wgpu::BufferSize::new(32),
            },
            count: None,
        });
        Self::with_entries(
            device,
            pipe,
            samples,
            source,
            ["vs_main", fragment_entry],
            labels,
            &entries,
        )
    }

    /// Native private section uniform: five ordinary texture/sampler pairs
    /// and a single 112-byte uniform at binding 10; no extra texture source.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn new_world_clip_variant(
        device: &Device,
        pipe: &Pipelines,
        samples: u32,
        source: String,
        fragment_entry: &str,
        labels: [&str; 4],
    ) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let mut entries = Vec::with_capacity(11);
        for slot in 0..5 {
            entries.push(tex2d_entry(slot * 2, f));
            entries.push(sampler_entry(slot * 2 + 1, f));
        }
        entries.push(wgpu::BindGroupLayoutEntry {
            binding: 10,
            visibility: f,
            ty: wgpu::BindingType::Buffer {
                ty: wgpu::BufferBindingType::Uniform,
                has_dynamic_offset: false,
                min_binding_size: wgpu::BufferSize::new(112),
            },
            count: None,
        });
        Self::with_entries(
            device,
            pipe,
            samples,
            source,
            ["vs_main", fragment_entry],
            labels,
            &entries,
        )
    }

    /// Independent native vertex map: five ordinary fragment texture pairs
    /// plus a private vertex texture/sampler and exact 32-byte vertex uniform.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn new_displacement_variant(
        device: &Device,
        pipe: &Pipelines,
        samples: u32,
        source: String,
        labels: [&str; 4],
    ) -> Self {
        let f = wgpu::ShaderStages::FRAGMENT;
        let v = wgpu::ShaderStages::VERTEX;
        let mut entries = Vec::with_capacity(13);
        for slot in 0..5 {
            entries.push(tex2d_entry(slot * 2, f));
            entries.push(sampler_entry(slot * 2 + 1, f));
        }
        entries.push(tex2d_entry(10, v));
        entries.push(sampler_entry(11, v));
        entries.push(wgpu::BindGroupLayoutEntry {
            binding: 12,
            visibility: v,
            ty: wgpu::BindingType::Buffer {
                ty: wgpu::BufferBindingType::Uniform,
                has_dynamic_offset: false,
                min_binding_size: wgpu::BufferSize::new(32),
            },
            count: None,
        });
        Self::with_entries(
            device,
            pipe,
            samples,
            source,
            ["vs_displaced", "fs_main"],
            labels,
            &entries,
        )
    }

    fn with_entries(
        device: &Device,
        pipe: &Pipelines,
        samples: u32,
        source: String,
        entry_points: [&str; 2],
        labels: [&str; 4],
        entries: &[wgpu::BindGroupLayoutEntry],
    ) -> Self {
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some(labels[0]),
            entries,
        });
        let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some(labels[1]),
            bind_group_layouts: &[
                &pipe.pbr_global_layout,
                &pipe.pbr_draw_layout,
                &layout,
                &pipe.morph_layout,
            ],
            push_constant_ranges: &[],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some(labels[2]),
            source: wgpu::ShaderSource::Wgsl(source.into()),
        });
        let pipelines = [
            OpaqueFaceCull::Ccw,
            OpaqueFaceCull::Cw,
            OpaqueFaceCull::Both,
        ]
        .map(|cull| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some(labels[3]),
                layout: Some(&pipeline_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some(entry_points[0]),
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
                    topology: wgpu::PrimitiveTopology::TriangleList,
                    front_face: if cull == OpaqueFaceCull::Cw {
                        wgpu::FrontFace::Cw
                    } else {
                        wgpu::FrontFace::Ccw
                    },
                    cull_mode: (cull != OpaqueFaceCull::Both).then_some(wgpu::Face::Back),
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
                    module: &shader,
                    entry_point: Some(entry_points[1]),
                    compilation_options: Default::default(),
                    targets: &[Some(wgpu::ColorTargetState {
                        format: HDR_FORMAT,
                        blend: None,
                        write_mask: wgpu::ColorWrites::ALL,
                    })],
                }),
                multiview: None,
                cache: None,
            })
        });
        Self { layout, pipelines }
    }

    pub(crate) fn pipeline(&self, cull: OpaqueFaceCull) -> &wgpu::RenderPipeline {
        &self.pipelines[match cull {
            OpaqueFaceCull::Ccw => 0,
            OpaqueFaceCull::Cw => 1,
            OpaqueFaceCull::Both => 2,
        }]
    }

    fn bind_group(
        &self,
        device: &Device,
        cache: &Cache,
        textures: MaterialTexKey,
        source: &Arc<Texture>,
        uniform: [f32; 8],
    ) -> wgpu::BindGroup {
        let buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria immutable baked binding"),
            contents: bytemuck::cast_slice(&uniform),
            usage: wgpu::BufferUsages::UNIFORM,
        });
        let mut entries = Vec::with_capacity(13);
        for (slot, key) in textures.into_iter().enumerate() {
            let (v, s) = cache.tex_view_and_sampler(key, slot == 1);
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2) as u32,
                resource: wgpu::BindingResource::TextureView(v),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2 + 1) as u32,
                resource: wgpu::BindingResource::Sampler(s),
            });
        }
        let (view, sampler) = cache.baked_texture_view_and_sampler(source);
        entries.extend([
            wgpu::BindGroupEntry {
                binding: 10,
                resource: wgpu::BindingResource::TextureView(view),
            },
            wgpu::BindGroupEntry {
                binding: 11,
                resource: wgpu::BindingResource::Sampler(sampler),
            },
            wgpu::BindGroupEntry {
                binding: 12,
                resource: buffer.as_entire_binding(),
            },
        ]);
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame-local baked lightmap group"),
            layout: &self.layout,
            entries: &entries,
        })
    }
    #[cfg(not(target_arch = "wasm32"))]
    fn bind_optional_chart_group(
        &self,
        device: &Device,
        cache: &Cache,
        textures: MaterialTexKey,
        source: Option<&Arc<Texture>>,
        uniform: [f32; 8],
    ) -> wgpu::BindGroup {
        if let Some(source) = source {
            return self.bind_group(device, cache, textures, source, uniform);
        }
        // No source authored in scalar-only mode. Bind the existing white
        // fallback to the disabled slot without allocating a texture.
        let buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria immutable scalar diffuse binding"),
            contents: bytemuck::cast_slice(&uniform),
            usage: wgpu::BufferUsages::UNIFORM,
        });
        let mut entries = Vec::with_capacity(13);
        for (slot, key) in textures.into_iter().enumerate() {
            let (view, sampler) = cache.tex_view_and_sampler(key, slot == 1);
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2) as u32,
                resource: wgpu::BindingResource::TextureView(view),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2 + 1) as u32,
                resource: wgpu::BindingResource::Sampler(sampler),
            });
        }
        let (view, sampler) = cache.tex_view_and_sampler(0, false);
        entries.extend([
            wgpu::BindGroupEntry {
                binding: 10,
                resource: wgpu::BindingResource::TextureView(view),
            },
            wgpu::BindGroupEntry {
                binding: 11,
                resource: wgpu::BindingResource::Sampler(sampler),
            },
            wgpu::BindGroupEntry {
                binding: 12,
                resource: buffer.as_entire_binding(),
            },
        ]);
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame-local scalar diffuse group"),
            layout: &self.layout,
            entries: &entries,
        })
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn bind_uniform_group(
        &self,
        device: &Device,
        cache: &Cache,
        textures: MaterialTexKey,
        uniform: [f32; 8],
    ) -> wgpu::BindGroup {
        let buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria immutable view-depth fog uniform"),
            contents: bytemuck::cast_slice(&uniform),
            usage: wgpu::BufferUsages::UNIFORM,
        });
        let mut entries = Vec::with_capacity(11);
        for (slot, key) in textures.into_iter().enumerate() {
            let (view, sampler) = cache.tex_view_and_sampler(key, slot == 1);
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2) as u32,
                resource: wgpu::BindingResource::TextureView(view),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2 + 1) as u32,
                resource: wgpu::BindingResource::Sampler(sampler),
            });
        }
        entries.push(wgpu::BindGroupEntry {
            binding: 10,
            resource: buffer.as_entire_binding(),
        });
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame-local view-depth fog uniform group"),
            layout: &self.layout,
            entries: &entries,
        })
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn bind_world_clip_group(
        &self,
        device: &Device,
        cache: &Cache,
        textures: MaterialTexKey,
        uniform: [u32; 28],
    ) -> wgpu::BindGroup {
        let buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria immutable world clip uniform"),
            contents: bytemuck::cast_slice(&uniform),
            usage: wgpu::BufferUsages::UNIFORM,
        });
        let mut entries = Vec::with_capacity(11);
        for (slot, key) in textures.into_iter().enumerate() {
            let (view, sampler) = cache.tex_view_and_sampler(key, slot == 1);
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2) as u32,
                resource: wgpu::BindingResource::TextureView(view),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2 + 1) as u32,
                resource: wgpu::BindingResource::Sampler(sampler),
            });
        }
        entries.push(wgpu::BindGroupEntry {
            binding: 10,
            resource: buffer.as_entire_binding(),
        });
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame-local world clip uniform group"),
            layout: &self.layout,
            entries: &entries,
        })
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn bind_dual_group(
        &self,
        device: &Device,
        cache: &Cache,
        textures: MaterialTexKey,
        sources: [Option<&Arc<Texture>>; 2],
        uniform: [f32; 16],
    ) -> wgpu::BindGroup {
        let buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria immutable specular binding"),
            contents: bytemuck::cast_slice(&uniform),
            usage: wgpu::BufferUsages::UNIFORM,
        });
        let mut entries = Vec::with_capacity(15);
        for (slot, key) in textures.into_iter().enumerate() {
            let (view, sampler) = cache.tex_view_and_sampler(key, slot == 1);
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2) as u32,
                resource: wgpu::BindingResource::TextureView(view),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: (slot * 2 + 1) as u32,
                resource: wgpu::BindingResource::Sampler(sampler),
            });
        }
        for (slot, source) in sources.into_iter().enumerate() {
            // Absent slots are disabled in the immutable uniform; bind the
            // ordinary white fallback without allocating a source.
            let (view, sampler) = source.map_or_else(
                || cache.tex_view_and_sampler(0, false),
                |source| cache.baked_texture_view_and_sampler(source),
            );
            entries.push(wgpu::BindGroupEntry {
                binding: 10 + (slot * 2) as u32,
                resource: wgpu::BindingResource::TextureView(view),
            });
            entries.push(wgpu::BindGroupEntry {
                binding: 11 + (slot * 2) as u32,
                resource: wgpu::BindingResource::Sampler(sampler),
            });
        }
        entries.push(wgpu::BindGroupEntry {
            binding: 14,
            resource: buffer.as_entire_binding(),
        });
        device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria frame-local independent specular group"),
            layout: &self.layout,
            entries: &entries,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Hash)]
struct GroupKey {
    textures: MaterialTexKey,
    source: usize,
    uniform: [u32; 8],
}

#[cfg(not(target_arch = "wasm32"))]
#[derive(Clone, Copy, Debug, Eq, PartialEq, Hash)]
struct DualGroupKey {
    textures: MaterialTexKey,
    sources: [Option<usize>; 2],
    uniform: [u32; 16],
}

/// One actually packed original scalar/optional-chart record.
#[cfg(not(target_arch = "wasm32"))]
pub(crate) struct OptionalChartRecord<'a> {
    pub(crate) record: u32,
    pub(crate) textures: MaterialTexKey,
    pub(crate) source: Option<&'a Arc<Texture>>,
    pub(crate) uniform: [f32; 8],
}

/// One actually packed original dual-chart record.
#[cfg(not(target_arch = "wasm32"))]
pub(crate) struct DualChartRecord<'a> {
    pub(crate) record: u32,
    pub(crate) textures: MaterialTexKey,
    pub(crate) sources: [Option<&'a Arc<Texture>>; 2],
    pub(crate) uniform: [f32; 16],
}

pub(crate) type DrawRuns = Vec<(Range<u32>, Option<usize>)>;

/// Frame-local bind groups and exactly ordered active packed record ids.
/// No bind group retains a source texture across the next frame boundary.
pub(crate) struct FrameBindings {
    groups: Vec<wgpu::BindGroup>,
    records: Vec<(u32, usize)>,
}

pub(crate) fn runs(records: &[(u32, usize)], range: Range<u32>) -> Option<DrawRuns> {
    let first = records.partition_point(|r| r.0 < range.start);
    let last = records.partition_point(|r| r.0 < range.end);
    if first == last {
        return None;
    }
    let mut out = DrawRuns::new();
    let mut emit = |range: Range<u32>, group: Option<usize>| {
        if let Some((previous, previous_group)) = out.last_mut()
            && *previous_group == group
            && previous.end == range.start
        {
            previous.end = range.end;
        } else {
            out.push((range, group));
        }
    };
    let mut cursor = range.start;
    for &(index, group) in &records[first..last] {
        if cursor < index {
            emit(cursor..index, None);
        }
        emit(index..index + 1, Some(group));
        cursor = index + 1;
    }
    if cursor < range.end {
        emit(cursor..range.end, None);
    }
    Some(out)
}

impl FrameBindings {
    pub(crate) fn new(
        device: &Device,
        queue: &Queue,
        pipeline: &Pipeline,
        cache: &mut Cache,
        map: &RecordMap<'_>,
        stats: &mut Stats,
    ) -> Result<Self, GpuError> {
        Self::from_chart_records(
            device,
            queue,
            pipeline,
            cache,
            stats,
            map.records.iter().map(|r| {
                let binding = map.requests[r.request];
                (r.index, r.textures, binding.source, uniform(binding))
            }),
        )
    }

    pub(crate) fn from_chart_records<'a>(
        device: &Device,
        queue: &Queue,
        pipeline: &Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
        chart_records: impl ExactSizeIterator<Item = (u32, MaterialTexKey, &'a Arc<Texture>, [f32; 8])>,
    ) -> Result<Self, GpuError> {
        let mut groups = Vec::new();
        let mut records = Vec::with_capacity(chart_records.len());
        let mut keys = HashMap::new();
        for (record, textures, source, u) in chart_records {
            cache.ensure_baked_texture(device, queue, source, stats)?;
            let key = GroupKey {
                textures,
                source: Arc::as_ptr(source) as usize,
                uniform: u.map(f32::to_bits),
            };
            let index = *keys.entry(key).or_insert_with(|| {
                let index = groups.len();
                groups.push(pipeline.bind_group(device, cache, key.textures, source, u));
                index
            });
            records.push((record, index));
        }
        Ok(Self { groups, records })
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn from_optional_chart_records<'a>(
        device: &Device,
        queue: &Queue,
        pipeline: &Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
        chart_records: impl ExactSizeIterator<Item = OptionalChartRecord<'a>>,
    ) -> Result<Self, GpuError> {
        let mut groups = Vec::new();
        let mut records = Vec::with_capacity(chart_records.len());
        let mut keys = HashMap::new();
        for record in chart_records {
            if let Some(source) = record.source {
                cache.ensure_baked_texture(device, queue, source, stats)?;
            }
            // Arc addresses are nonzero; zero is the absent source key.
            // Every scalar/chart bit is part of the frame-local key.
            let key = GroupKey {
                textures: record.textures,
                source: record
                    .source
                    .map_or(0, |source| Arc::as_ptr(source) as usize),
                uniform: record.uniform.map(f32::to_bits),
            };
            let index = *keys.entry(key).or_insert_with(|| {
                let index = groups.len();
                groups.push(pipeline.bind_optional_chart_group(
                    device,
                    cache,
                    record.textures,
                    record.source,
                    record.uniform,
                ));
                index
            });
            records.push((record.record, index));
        }
        Ok(Self { groups, records })
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn from_dual_chart_records<'a>(
        device: &Device,
        queue: &Queue,
        pipeline: &Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
        chart_records: impl ExactSizeIterator<Item = DualChartRecord<'a>>,
    ) -> Result<Self, GpuError> {
        let mut groups = Vec::new();
        let mut records = Vec::with_capacity(chart_records.len());
        let mut keys = HashMap::new();
        for record in chart_records {
            for source in record.sources.into_iter().flatten() {
                // Same Arc across either slot reuses the existing cached
                // level-zero resource. No additional texture clone or upload.
                cache.ensure_baked_texture(device, queue, source, stats)?;
            }
            let key = DualGroupKey {
                textures: record.textures,
                sources: record
                    .sources
                    .map(|s| s.map(|source| Arc::as_ptr(source) as usize)),
                uniform: record.uniform.map(f32::to_bits),
            };
            let index = *keys.entry(key).or_insert_with(|| {
                let index = groups.len();
                groups.push(pipeline.bind_dual_group(
                    device,
                    cache,
                    record.textures,
                    record.sources,
                    record.uniform,
                ));
                index
            });
            records.push((record.record, index));
        }
        Ok(Self { groups, records })
    }

    /// Frame-local scalar records, deduplicated by exact texture keys and all
    /// represented uniform bits. No source upload or cross-frame value cache.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn from_uniform_records(
        device: &Device,
        pipeline: &Pipeline,
        cache: &Cache,
        packed: impl ExactSizeIterator<Item = (u32, MaterialTexKey, [f32; 8])>,
    ) -> Self {
        let mut groups = Vec::new();
        let mut keys = HashMap::new();
        let mut records = Vec::with_capacity(packed.len());
        for (record, textures, uniform) in packed {
            let key = (textures, uniform.map(f32::to_bits));
            let group = *keys.entry(key).or_insert_with(|| {
                let index = groups.len();
                groups.push(pipeline.bind_uniform_group(device, cache, textures, uniform));
                index
            });
            records.push((record, group));
        }
        Self { groups, records }
    }

    /// Frame-local world-clip records, deduplicated by exact texture keys and all
    /// represented uniform bits. No source upload or cross-frame value cache.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn from_world_clip_records(
        device: &Device,
        pipeline: &Pipeline,
        cache: &Cache,
        packed: impl ExactSizeIterator<Item = (u32, MaterialTexKey, [u32; 28])>,
    ) -> Self {
        let mut groups = Vec::new();
        let mut keys = HashMap::new();
        let mut records = Vec::with_capacity(packed.len());
        for (record, textures, uniform) in packed {
            let key = (textures, uniform);
            let group = *keys.entry(key).or_insert_with(|| {
                let index = groups.len();
                groups.push(pipeline.bind_world_clip_group(device, cache, textures, uniform));
                index
            });
            records.push((record, group));
        }
        Self { groups, records }
    }

    pub(crate) fn group(&self, index: usize) -> &wgpu::BindGroup {
        &self.groups[index]
    }

    pub(crate) fn runs(&self, range: Range<u32>) -> Option<DrawRuns> {
        runs(&self.records, range)
    }

    pub(crate) fn extra_color_draws(&self, data: &Prepared) -> u32 {
        data.batches
            .iter()
            .take_while(|b| !b.transparent)
            .flat_map(|b| b.color_runs())
            .filter_map(|(range, _)| self.runs(range))
            .map(|runs| (runs.len() - 1) as u32)
            .sum()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r69_baked_shader_and_limits() {
        let source = compose();
        let module = naga::front::wgsl::parse_str(&source).unwrap();
        let info = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        )
        .validate(&module)
        .unwrap();
        let private: Vec<_> = module
            .global_variables
            .iter()
            .filter_map(|(handle, v)| {
                let binding = v.binding.as_ref()?;
                (binding.group == 2 && binding.binding >= 10).then_some((handle, binding.binding))
            })
            .collect();
        let mut ids: Vec<_> = private.iter().map(|(_, id)| *id).collect();
        ids.sort_unstable();
        assert_eq!(ids, [10, 11, 12]);
        for (i, ep) in module.entry_points.iter().enumerate() {
            for &(handle, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[handle].is_empty(),
                    ep.name == "fs_baked_lightmap"
                );
            }
        }
        let full = Limits::default();
        assert!(limits_eligible(&full));
        assert!(!limits_eligible(&Limits {
            max_bindings_per_bind_group: 12,
            ..full.clone()
        }));
        assert!(!limits_eligible(&Limits {
            max_samplers_per_shader_stage: 7,
            ..full
        }));
    }

    #[test]
    fn r69_baked_contiguous_runs_preserve_record_order() {
        let records = [(2, 0), (3, 0), (5, 1), (6, 1), (7, 0)];
        assert_eq!(runs(&records, 0..2), None);
        assert_eq!(
            runs(&records, 0..9),
            Some(vec![
                (0..2, None),
                (2..4, Some(0)),
                (4..5, None),
                (5..7, Some(1)),
                (7..8, Some(0)),
                (8..9, None),
            ])
        );
        // A reflected color-cull boundary is passed separately by the caller.
        assert_eq!(
            runs(&records, 3..6),
            Some(vec![(3..4, Some(0)), (4..5, None), (5..6, Some(1))])
        );
        assert_eq!(runs(&records, 2..4), Some(vec![(2..4, Some(0))]));
    }
}
