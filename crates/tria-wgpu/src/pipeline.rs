//! Multi-pass GPU pipeline construction (CSM shadows, Unified Clustered PBR, Line/Point/Debug,
//! Custom Shader ABI compiler, 3D Gaussian Splats, Instanced Particles, and HDR Post-Processing).
use std::sync::Arc;

use tria_render::CustomShaderSource;
use wgpu::{BindGroupLayout, Device, TextureFormat};

use crate::{
    GpuError,
    cache::StillPoint,
    gpu_types_v4::{PARTICLES_V4_WGSL, ParticleCameraV4, PostUniformV4, SsaoUniformV4},
    gpu_types_v5::{
        CsmUniformV5, CustomFrameUniformV5, CustomParamsUniformV5, FLAT_WGSL,
        GAUSSIAN_SPLAT_V5_WGSL, GlobalsV5, IblUniformV5, LOCAL_SHADOW_VIEWS, PRIMITIVES_V5_WGSL,
        SplatViewportV5,
    },
    gpu_types_v6::{ADVANCED_V6_WGSL, AdvancedPassUniformV6},
    pbr_variants::{Late, Lazy, LitModules, LitPipelines, Parts, lazy},
    scene::{
        CustomInstance, DebugLineVertexGpu, FlatVertexGpu, OpaqueFaceCull, ParticleInstanceGpu,
        SplatInstanceGpu,
    },
    shader_compose::{RenderTier, compose_csm_wgsl, compose_pbr_wgsl, compose_post_wgsl, only_for},
    vertex_streams::{MAIN_ATTRS, MainVertex, Shaped, ShapedModule, Streams},
};

pub(crate) const HDR_FORMAT: TextureFormat = TextureFormat::Rgba16Float;
pub(crate) const DEPTH_FORMAT: TextureFormat = TextureFormat::Depth32Float;

const SHADOW_SLOTS: u32 = 4 + LOCAL_SHADOW_VIEWS as u32;

/// Two of the attributes of the lit shader, at the places of [`StillPoint`].
const STILL_POINT_ATTRS: [wgpu::VertexAttribute; 2] =
    wgpu::vertex_attr_array![0 => Float32x3, 4 => Float32x4];

pub(crate) const DRAW_ID_ATTRS: [wgpu::VertexAttribute; 1] = wgpu::vertex_attr_array![8 => Uint32];

const CUSTOM_INSTANCE_ATTRS: [wgpu::VertexAttribute; 7] = wgpu::vertex_attr_array![
    3 => Float32x4,
    4 => Float32x4,
    5 => Float32x4,
    6 => Float32x4,
    7 => Float32x4,
    8 => Float32x4,
    9 => Float32x4
];

const SPLAT_QUAD_ATTRS: [wgpu::VertexAttribute; 1] = wgpu::vertex_attr_array![0 => Float32x2];
const SPLAT_INST_ATTRS: [wgpu::VertexAttribute; 3] = wgpu::vertex_attr_array![
    1 => Float32x4,
    2 => Float32x4,
    3 => Float32x4
];

const PARTICLE_QUAD_ATTRS: [wgpu::VertexAttribute; 1] = wgpu::vertex_attr_array![0 => Float32x2];
const PARTICLE_INST_ATTRS: [wgpu::VertexAttribute; 2] = wgpu::vertex_attr_array![
    1 => Float32x4,
    2 => Float32x4
];

const FLAT_ATTRS: [wgpu::VertexAttribute; 4] = wgpu::vertex_attr_array![
    0 => Float32x4,
    1 => Float32x4,
    2 => Float32x4,
    3 => Float32x2
];

const DEBUG_LINE_ATTRS: [wgpu::VertexAttribute; 2] = wgpu::vertex_attr_array![
    0 => Float32x3,
    1 => Float32x4
];

/// Tier 0 WebGPU advanced pass pipelines (Hi-Z Depth Pyramid, SSR, 3D Volumetric Froxel Fog, TAA).
pub(crate) struct AdvancedPipelines {
    pub uniform_buf: wgpu::Buffer,
    pub common_group: wgpu::BindGroup,
    pub depth_1x_layout: BindGroupLayout,
    pub depth_4x_layout: BindGroupLayout,
    pub hiz_down_layout: BindGroupLayout,
    pub ssr_layout: BindGroupLayout,
    pub froxel_compute_layout: BindGroupLayout,
    pub froxel_apply_layout: BindGroupLayout,
    pub taa_layout: BindGroupLayout,
    pub hiz_copy_1x: Lazy<wgpu::RenderPipeline>,
    pub hiz_copy_4x: Lazy<wgpu::RenderPipeline>,
    pub hiz_downsample: Lazy<wgpu::RenderPipeline>,
    pub velocity_1x: Lazy<wgpu::RenderPipeline>,
    pub velocity_4x: Lazy<wgpu::RenderPipeline>,
    pub ssr: Lazy<wgpu::RenderPipeline>,
    pub froxel_scatter: Lazy<wgpu::ComputePipeline>,
    pub froxel_apply: Lazy<wgpu::RenderPipeline>,
    pub taa_resolve: Lazy<wgpu::RenderPipeline>,
}

/// The two pipelines of one kind of raw lines or points.
pub(crate) struct Primitives {
    pub full: Shaped,
    pub still: Shaped,
}

impl Primitives {
    /// The one for a batch that may or may not be deformed or masked by its vertices.
    pub fn of(&self, still: bool) -> &Shaped {
        if still { &self.still } else { &self.full }
    }
}

/// Samples of a frame of WebGL2 with smooth edges.
pub(crate) const SMOOTH_SAMPLES: u32 = 4;

/// The pipelines of the scene for one format of its picture and one number of samples.
pub(crate) struct ScenePipelines {
    /// Lit triangles in every cull and blend mode.
    pub lit: LitPipelines,
    pub untextured_unlit_opaque_cull: Shaped,
    pub untextured_unlit_opaque_reflected_cull: Shaped,
    pub untextured_unlit_opaque_double: Shaped,
    pub static_unlit_opaque_cull: Shaped,
    pub static_unlit_opaque_reflected_cull: Shaped,
    pub static_unlit_opaque_double: Shaped,
    /// Raw lines and points, for all of them and for those that nothing deforms.
    pub pbr_lines: Primitives,
    pub pbr_points: Primitives,
    pub pbr_lines_transparent: Primitives,
    pub pbr_points_transparent: Primitives,
    /// Raw lines, raw points, and wide lines with sprites that add to the picture or filter it.
    pub add: Mixed,
    pub multiply: Mixed,
    pub flat_opaque: Lazy<wgpu::RenderPipeline>,
    pub flat_transparent: Lazy<wgpu::RenderPipeline>,
    pub debug_lines_depth: Lazy<wgpu::RenderPipeline>,
    pub debug_lines_overlay: Lazy<wgpu::RenderPipeline>,
    pub splats: Lazy<wgpu::RenderPipeline>,
    pub particles_alpha: Lazy<wgpu::RenderPipeline>,
    pub particles_additive: Lazy<wgpu::RenderPipeline>,
}

/// The pipelines of the draws that no light reaches, for one way of mixing with the picture.
pub(crate) struct Mixed {
    lines: Primitives,
    points: Primitives,
    flat: Lazy<wgpu::RenderPipeline>,
}

impl ScenePipelines {
    /// Raw transparent lines or points that mix as `parts` say.
    pub fn primitives(&self, topology: tria_geometry::Topology, parts: Parts) -> &Primitives {
        let points = topology == tria_geometry::Topology::PointList;
        let mixed = if parts.has(Parts::ADD) {
            &self.add
        } else if parts.has(Parts::MULTIPLY) {
            &self.multiply
        } else if points {
            return &self.pbr_points_transparent;
        } else {
            return &self.pbr_lines_transparent;
        };
        if points { &mixed.points } else { &mixed.lines }
    }

    /// Transparent wide lines and sprites that mix as `parts` say.
    pub fn flat(&self, parts: Parts) -> &wgpu::RenderPipeline {
        if parts.has(Parts::ADD) {
            &self.add.flat
        } else if parts.has(Parts::MULTIPLY) {
            &self.multiply.flat
        } else {
            &self.flat_transparent
        }
    }
}

impl std::ops::Deref for Pipelines {
    type Target = ScenePipelines;

    fn deref(&self) -> &ScenePipelines {
        &self.scene
    }
}

pub(crate) struct Pipelines {
    pub tier: RenderTier,
    pub hdr_format: TextureFormat,
    pub samples: u32,
    // Uniform buffers
    pub globals_buf: wgpu::Buffer,
    pub csm_buf: wgpu::Buffer,
    pub cascade_select_buf: wgpu::Buffer,
    pub ibl_buf: wgpu::Buffer,
    pub custom_frame_buf: wgpu::Buffer,
    pub splat_vp_buf: wgpu::Buffer,
    pub particle_cam_plain_buf: wgpu::Buffer,
    pub particle_cam_tex_buf: wgpu::Buffer,
    pub post_buf: wgpu::Buffer,
    pub ssao_buf: wgpu::Buffer,
    // Reusable samplers
    pub shadow_compare_sampler: wgpu::Sampler,
    pub linear_clamp_sampler: wgpu::Sampler,
    // Bind group layouts
    pub csm_global_layout: BindGroupLayout,
    pub pbr_global_layout: BindGroupLayout,
    pub pbr_draw_layout: BindGroupLayout,
    pub static_unlit_draw_layout: BindGroupLayout,
    pub material_layout: BindGroupLayout,
    pub morph_layout: BindGroupLayout,
    pub single_tex_layout: BindGroupLayout,
    pub custom_params_layout: BindGroupLayout,
    pub custom_pipeline_layout: wgpu::PipelineLayout,
    pub post_group_layout: BindGroupLayout,
    pub ssao_1x_layout: BindGroupLayout,
    pub ssao_4x_layout: Option<BindGroupLayout>,
    // Static bind groups
    pub custom_frame_group: wgpu::BindGroup,
    pub splat_vp_group: wgpu::BindGroup,
    pub particle_cam_plain_group: wgpu::BindGroup,
    pub particle_cam_tex_group: wgpu::BindGroup,
    // Shader module kept for built-in `vs_custom`
    pub primitives_module: Late,
    // Render pipelines
    pub csm_depth: Shaped,
    /// The same without holes, morph targets and skins.
    pub csm_plain: Lazy<wgpu::RenderPipeline>,
    /// What draws to the picture that the last passes read.
    pub scene: ScenePipelines,
    /// The same for a frame that the target shows as it is, see `Target::shows()`.
    pub shown: ScenePipelines,
    /// The same with `SMOOTH_SAMPLES`, for the frames of WebGL2 whose depth nothing reads.
    pub smooth: Option<ScenePipelines>,
    pub ssao_1x: Lazy<wgpu::RenderPipeline>,
    pub ssao_4x: Option<Lazy<wgpu::RenderPipeline>>,
    pub ssao_blur: Lazy<wgpu::RenderPipeline>,
    pub bloom_down: Lazy<wgpu::RenderPipeline>,
    pub bloom_up: Lazy<wgpu::RenderPipeline>,
    /// Each of the three that draw to the target, for a target that is the right way up and for one
    /// that counts its rows from the bottom.
    pub post_to_target: [Lazy<wgpu::RenderPipeline>; 3],
    pub plain_post_to_target: [Lazy<wgpu::RenderPipeline>; 3],
    pub post_to_hdr: Lazy<wgpu::RenderPipeline>,
    pub fxaa_to_target: [Lazy<wgpu::RenderPipeline>; 3],
    pub advanced: Option<AdvancedPipelines>,
}

pub(crate) fn uniform_entry(
    binding: u32,
    visibility: wgpu::ShaderStages,
    size: u64,
    dynamic: bool,
) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty: wgpu::BindingType::Buffer {
            ty: wgpu::BufferBindingType::Uniform,
            has_dynamic_offset: dynamic,
            min_binding_size: wgpu::BufferSize::new(size),
        },
        count: None,
    }
}

fn storage_ro_entry(binding: u32, visibility: wgpu::ShaderStages) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty: wgpu::BindingType::Buffer {
            ty: wgpu::BufferBindingType::Storage { read_only: true },
            has_dynamic_offset: false,
            min_binding_size: None,
        },
        count: None,
    }
}

fn unfilterable_tex2d_entry(
    binding: u32,
    visibility: wgpu::ShaderStages,
) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty: wgpu::BindingType::Texture {
            sample_type: wgpu::TextureSampleType::Float { filterable: false },
            view_dimension: wgpu::TextureViewDimension::D2,
            multisampled: false,
        },
        count: None,
    }
}

fn data_stream_entry(
    tier: RenderTier,
    binding: u32,
    visibility: wgpu::ShaderStages,
) -> wgpu::BindGroupLayoutEntry {
    match tier {
        RenderTier::WebGpuFull => storage_ro_entry(binding, visibility),
        RenderTier::WebGl2Downlevel => unfilterable_tex2d_entry(binding, visibility),
    }
}

pub(crate) fn tex2d_entry(
    binding: u32,
    visibility: wgpu::ShaderStages,
) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty: wgpu::BindingType::Texture {
            sample_type: wgpu::TextureSampleType::Float { filterable: true },
            view_dimension: wgpu::TextureViewDimension::D2,
            multisampled: false,
        },
        count: None,
    }
}

fn tex_cube_entry(binding: u32, visibility: wgpu::ShaderStages) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty: wgpu::BindingType::Texture {
            sample_type: wgpu::TextureSampleType::Float { filterable: true },
            view_dimension: wgpu::TextureViewDimension::Cube,
            multisampled: false,
        },
        count: None,
    }
}

pub(crate) fn sampler_entry(
    binding: u32,
    visibility: wgpu::ShaderStages,
) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility,
        ty: wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
        count: None,
    }
}

pub(crate) fn create_uniform(device: &Device, label: &str, size: u64) -> wgpu::Buffer {
    device.create_buffer(&wgpu::BufferDescriptor {
        label: Some(label),
        size,
        usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    })
}

// Match the WGSL lexer's Pattern_White_Space set, not Rust's broader
// char::is_whitespace (which also omits the two direction marks).
fn wgsl_space(ch: char) -> bool {
    matches!(ch, ' ' | '\t' | '\u{200e}' | '\u{200f}') || wgsl_line_comment_end(ch)
}

fn wgsl_line_comment_end(ch: char) -> bool {
    matches!(ch, '\n'..='\r' | '\u{0085}' | '\u{2028}' | '\u{2029}')
}

/// Does this WGSL source declare a vertex-stage attribute? This only selects
/// the module/entry-point pairing. The backend still parses and validates
/// the entire source and enforces the existing `vs_main` ABI.
fn has_custom_vertex_stage(wgsl: &str) -> bool {
    let mut chars = wgsl.chars().peekable();
    let mut after_at = false;
    let mut has_vertex = false;
    while let Some(ch) = chars.next() {
        if wgsl_space(ch) {
            continue;
        }
        if ch == '/' && chars.peek().copied() == Some('/') {
            let _ = chars.next();
            // Direction marks, space and tab do not terminate line comments.
            for comment in chars.by_ref() {
                if wgsl_line_comment_end(comment) {
                    break;
                }
            }
            continue;
        }
        if ch == '/' && chars.peek().copied() == Some('*') {
            let _ = chars.next();
            let mut depth = 1_usize;
            while depth != 0 {
                let Some(comment) = chars.next() else {
                    // Do not infer a stage from an unterminated block comment.
                    // The malformed source is still rejected by the backend.
                    return false;
                };
                if comment == '/' && chars.peek().copied() == Some('*') {
                    let _ = chars.next();
                    depth += 1;
                } else if comment == '*' && chars.peek().copied() == Some('/') {
                    let _ = chars.next();
                    depth -= 1;
                }
            }
            continue;
        }
        if after_at && ch == 'v' {
            // A bounded lookahead is enough: a valid stage attribute has an
            // exact name followed by trivia, another attribute, or EOF. Do
            // not mistake a longer ASCII/Unicode identifier for `vertex`.
            let mut suffix = chars.clone();
            if ['e', 'r', 't', 'e', 'x']
                .into_iter()
                .all(|expected| suffix.next() == Some(expected))
            {
                has_vertex |= match suffix.next() {
                    None | Some('@' | '(') => true,
                    Some('/') => matches!(suffix.peek().copied(), Some('/' | '*')),
                    Some(boundary) => wgsl_space(boundary),
                };
            }
        }
        after_at = ch == '@';
    }
    has_vertex
}

impl Pipelines {
    pub fn new(
        device: &Device,
        queue: &wgpu::Queue,
        output_format: TextureFormat,
        hdr_format: TextureFormat,
        samples: u32,
        tier: RenderTier,
    ) -> Self {
        let vf = wgpu::ShaderStages::VERTEX_FRAGMENT;
        let v_only = wgpu::ShaderStages::VERTEX;
        let f_only = wgpu::ShaderStages::FRAGMENT;

        // Uniform buffers
        let globals_buf = create_uniform(device, "Tria GlobalsV5", size_of::<GlobalsV5>() as u64);
        let csm_buf = create_uniform(
            device,
            "Tria CsmUniformV5",
            size_of::<CsmUniformV5>() as u64,
        );
        // Dynamic uniform slots (256-byte stride): cascade index 0..3, then 4 + local shadow view
        let cascade_select_buf =
            create_uniform(device, "Tria cascade select", 256 * u64::from(SHADOW_SLOTS));
        let mut cascade_bytes = vec![0u8; 256 * SHADOW_SLOTS as usize];
        for c in 0..SHADOW_SLOTS {
            let slot = [c, 0, 0, 0];
            cascade_bytes[(c as usize) * 256..(c as usize) * 256 + 16]
                .copy_from_slice(bytemuck::bytes_of(&slot));
        }
        queue.write_buffer(&cascade_select_buf, 0, &cascade_bytes);
        let ibl_buf = create_uniform(
            device,
            "Tria IblUniformV5",
            size_of::<IblUniformV5>() as u64,
        );
        let custom_frame_buf = create_uniform(
            device,
            "Tria CustomFrameUniformV5",
            size_of::<CustomFrameUniformV5>() as u64,
        );
        let splat_vp_buf = create_uniform(
            device,
            "Tria SplatViewportV5",
            size_of::<SplatViewportV5>() as u64,
        );
        let particle_cam_plain_buf = create_uniform(
            device,
            "Tria ParticleCamera plain",
            size_of::<ParticleCameraV4>() as u64,
        );
        let particle_cam_tex_buf = create_uniform(
            device,
            "Tria ParticleCamera textured",
            size_of::<ParticleCameraV4>() as u64,
        );
        // Dynamic-offset post buffer: up to 16 post/bloom/blur/fxaa passes per frame (256B stride)
        let post_buf = create_uniform(device, "Tria PostUniformV4 ring", 256 * 16);
        let ssao_buf = create_uniform(
            device,
            "Tria SsaoUniformV4",
            size_of::<SsaoUniformV4>() as u64,
        );

        let shadow_compare_sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria CSM comparison sampler"),
            address_mode_u: wgpu::AddressMode::ClampToEdge,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            compare: Some(wgpu::CompareFunction::LessEqual),
            ..Default::default()
        });
        let linear_clamp_sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Tria linear clamp sampler"),
            address_mode_u: wgpu::AddressMode::ClampToEdge,
            address_mode_v: wgpu::AddressMode::ClampToEdge,
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });

        // --- Bind Group Layouts ---
        let morph_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria morph deltas layout"),
            entries: &[data_stream_entry(tier, 0, v_only)],
        });
        let single_tex_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria single tex layout"),
            entries: &[tex2d_entry(0, f_only), sampler_entry(1, f_only)],
        });
        let material_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria 5-slot PBR texture layout"),
            entries: &[
                tex2d_entry(0, f_only),
                sampler_entry(1, f_only),
                tex2d_entry(2, f_only),
                sampler_entry(3, f_only),
                tex2d_entry(4, f_only),
                sampler_entry(5, f_only),
                tex2d_entry(6, f_only),
                sampler_entry(7, f_only),
                tex2d_entry(8, f_only),
                sampler_entry(9, f_only),
            ],
        });
        let csm_global_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria CSM global layout"),
            entries: &[
                uniform_entry(0, v_only, size_of::<CsmUniformV5>() as u64, false),
                uniform_entry(1, v_only, 16, true),
                data_stream_entry(tier, 2, v_only),
                data_stream_entry(tier, 3, v_only),
                data_stream_entry(tier, 4, v_only),
                data_stream_entry(tier, 5, v_only),
            ],
        });
        let pbr_global_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria PBR global+CSM+IBL+cluster layout"),
            entries: &[
                uniform_entry(0, vf, size_of::<GlobalsV5>() as u64, false),
                uniform_entry(1, vf, size_of::<CsmUniformV5>() as u64, false),
                wgpu::BindGroupLayoutEntry {
                    binding: 2,
                    visibility: f_only,
                    ty: wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Depth,
                        view_dimension: wgpu::TextureViewDimension::D2Array,
                        multisampled: false,
                    },
                    count: None,
                },
                wgpu::BindGroupLayoutEntry {
                    binding: 3,
                    visibility: f_only,
                    ty: wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Comparison),
                    count: None,
                },
                uniform_entry(4, f_only, size_of::<IblUniformV5>() as u64, false),
                tex_cube_entry(5, f_only),
                tex2d_entry(6, f_only),
                sampler_entry(7, f_only),
                data_stream_entry(tier, 8, f_only),
                data_stream_entry(tier, 9, f_only),
                data_stream_entry(tier, 10, f_only),
            ],
        });
        let pbr_draw_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria PBR draw+skin+morph layout"),
            entries: &[
                data_stream_entry(tier, 0, v_only),
                data_stream_entry(tier, 1, f_only),
                data_stream_entry(tier, 2, v_only),
                data_stream_entry(tier, 3, v_only),
            ],
        });
        // The generic vertex stage already uses four storage buffers.
        // Do not widen its fragment-only material binding: a separate
        // layout needs just two vertex-visible streams on four-slot devices.
        let static_unlit_draw_layout =
            device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria static unlit draw+material layout"),
                entries: &[
                    data_stream_entry(tier, 0, v_only),
                    data_stream_entry(tier, 1, v_only),
                ],
            });
        let custom_frame_layout =
            device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria custom FrameUniforms layout"),
                entries: &[uniform_entry(
                    0,
                    vf,
                    size_of::<CustomFrameUniformV5>() as u64,
                    false,
                )],
            });
        let custom_params_layout =
            device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria custom CustomParams+tex layout"),
                entries: &[
                    uniform_entry(0, vf, size_of::<CustomParamsUniformV5>() as u64, true),
                    tex2d_entry(1, f_only),
                    sampler_entry(2, f_only),
                ],
            });
        let custom_pipeline_layout =
            device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("Tria custom shader pipeline layout"),
                bind_group_layouts: &[&custom_frame_layout, &custom_params_layout],
                push_constant_ranges: &[],
            });
        let splat_vp_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria splat viewport layout"),
            entries: &[uniform_entry(
                0,
                v_only,
                size_of::<SplatViewportV5>() as u64,
                false,
            )],
        });
        let particle_cam_layout =
            device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria particle camera layout"),
                entries: &[uniform_entry(
                    0,
                    vf,
                    size_of::<ParticleCameraV4>() as u64,
                    false,
                )],
            });
        let post_group_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria post-process group 0 layout"),
            entries: &[
                uniform_entry(0, f_only, size_of::<PostUniformV4>() as u64, true),
                tex2d_entry(1, f_only),
                tex2d_entry(2, f_only),
                tex2d_entry(3, f_only),
                sampler_entry(4, f_only),
                tex2d_entry(5, f_only),
            ],
        });
        let ssao_layout = |multisampled| {
            device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria SSAO layout"),
                entries: &[
                    uniform_entry(0, f_only, size_of::<SsaoUniformV4>() as u64, false),
                    wgpu::BindGroupLayoutEntry {
                        binding: if multisampled { 2 } else { 1 },
                        visibility: f_only,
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
                    },
                ],
            })
        };
        let ssao_1x_layout = ssao_layout(false);
        let ssao_4x_layout = (tier == RenderTier::WebGpuFull).then(|| ssao_layout(true));

        // Static bind groups
        let custom_frame_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria custom frame bind group"),
            layout: &custom_frame_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: custom_frame_buf.as_entire_binding(),
            }],
        });
        let splat_vp_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria splat viewport group"),
            layout: &splat_vp_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: splat_vp_buf.as_entire_binding(),
            }],
        });
        let particle_cam_plain_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria particle cam plain group"),
            layout: &particle_cam_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: particle_cam_plain_buf.as_entire_binding(),
            }],
        });
        let particle_cam_tex_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria particle cam tex group"),
            layout: &particle_cam_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: particle_cam_tex_buf.as_entire_binding(),
            }],
        });

        // Compile all 6 live shader modules (composed for active RenderTier)
        let pbr_wgsl = compose_pbr_wgsl(tier);
        let post_wgsl = compose_post_wgsl(tier);
        let csm_label = "Tria CSM shadow shader";
        let csm_wgsl = compose_csm_wgsl(tier);
        let csm_module = only_for(&csm_wgsl, &["vs_csm_depth", "fs_csm_depth"]);
        let csm_module = ShapedModule::new(device, csm_label, csm_module);
        let csm_plain_module = Late::new(device, csm_label, csm_wgsl, &["vs_csm_plain"]);
        let pbr_modules = LitModules::new(device, pbr_wgsl);
        let primitives_module = Late::new(
            device,
            "Tria primitives & custom VS shader",
            PRIMITIVES_V5_WGSL,
            &[],
        );
        let splat_module = Late::new(
            device,
            "Tria 3D Gaussian Splatting shader",
            GAUSSIAN_SPLAT_V5_WGSL,
            &[],
        );
        let particle_module = Late::new(
            device,
            "Tria billboard particle shader",
            PARTICLES_V4_WGSL,
            &[],
        );
        let post_wgsl: Arc<str> = post_wgsl.into();

        // Pass 1: CSM depth pipeline
        let csm_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria CSM pipeline layout"),
            bind_group_layouts: &[&csm_global_layout, &morph_layout, &single_tex_layout],
            push_constant_ranges: &[],
        });
        let shadow_depth = wgpu::DepthStencilState {
            format: DEPTH_FORMAT,
            depth_write_enabled: true,
            depth_compare: wgpu::CompareFunction::Less,
            stencil: Default::default(),
            bias: wgpu::DepthBiasState {
                constant: 2,
                slope_scale: 1.5,
                clamp: 0.0,
            },
        };
        let csm_depth = {
            let (device, depth) = (device.clone(), shadow_depth.clone());
            Shaped::new(Streams::UNLIT, move |streams| {
                let csm_module = csm_module.get(streams);
                device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some("Tria CSM depth pipeline"),
                    layout: Some(&csm_layout),
                    vertex: wgpu::VertexState {
                        module: csm_module,
                        entry_point: Some("vs_csm_depth"),
                        compilation_options: Default::default(),
                        buffers: &streams.layouts(),
                    },
                    primitive: wgpu::PrimitiveState::default(),
                    depth_stencil: Some(depth.clone()),
                    multisample: wgpu::MultisampleState::default(),
                    fragment: Some(wgpu::FragmentState {
                        module: csm_module,
                        entry_point: Some("fs_csm_depth"),
                        compilation_options: Default::default(),
                        targets: &[],
                    }),
                    multiview: None,
                    cache: None,
                })
            })
        };
        let csm_plain_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria plain shadow pipeline layout"),
            bind_group_layouts: &[&csm_global_layout],
            push_constant_ranges: &[],
        });
        let csm_plain = lazy!((device, csm_plain_layout, csm_plain_module, shadow_depth) device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Tria plain shadow pipeline"),
            layout: Some(&csm_plain_layout),
            vertex: wgpu::VertexState {
                module: &csm_plain_module,
                entry_point: Some("vs_csm_plain"),
                compilation_options: Default::default(),
                buffers: &[
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<MainVertex>() as u64,
                        step_mode: wgpu::VertexStepMode::Vertex,
                        attributes: &MAIN_ATTRS[..1],
                    },
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<u32>() as u64,
                        step_mode: wgpu::VertexStepMode::Instance,
                        attributes: &DRAW_ID_ATTRS,
                    },
                ],
            },
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: Some(shadow_depth.clone()),
            multisample: wgpu::MultisampleState::default(),
            fragment: None,
            multiview: None,
            cache: None,
        }));

        // Pass 3: Clustered Physical PBR pipelines (opaque/transparent x cull/double + lines + points)
        let pbr_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria PBR pipeline layout"),
            bind_group_layouts: &[
                &pbr_global_layout,
                &pbr_draw_layout,
                &material_layout,
                &morph_layout,
            ],
            push_constant_ranges: &[],
        });
        let static_unlit_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria static unlit pipeline layout"),
            bind_group_layouts: &[&pbr_global_layout, &static_unlit_draw_layout],
            push_constant_ranges: &[],
        });
        let flat_module = Late::new(device, "Tria wide line and sprite shader", FLAT_WGSL, &[]);
        let splat_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria splat layout"),
            bind_group_layouts: &[&splat_vp_layout],
            push_constant_ranges: &[],
        });
        let particle_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria particle layout"),
            bind_group_layouts: &[&particle_cam_layout, &single_tex_layout],
            push_constant_ranges: &[],
        });
        let scene_set = |hdr_format: TextureFormat, write_mask: wgpu::ColorWrites, samples: u32| {
            let make_pbr_entries = {
                let (device, modules) = (device.clone(), pbr_modules.clone());
                let still_point_buffers = [
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<StillPoint>() as u64,
                        step_mode: wgpu::VertexStepMode::Vertex,
                        attributes: &STILL_POINT_ATTRS,
                    },
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<u32>() as u64,
                        step_mode: wgpu::VertexStepMode::Instance,
                        attributes: &DRAW_ID_ATTRS,
                    },
                ];
                move |label: &str,
                      topology: wgpu::PrimitiveTopology,
                      transparent: bool,
                      face_cull: OpaqueFaceCull,
                      layout: &wgpu::PipelineLayout,
                      [vs_entry, fs_entry]: [&str; 2],
                      parts: Parts,
                      streams: Streams| {
                    let still_points = topology == wgpu::PrimitiveTopology::PointList
                        && vs_entry == "vs_primitive_static";
                    let streams = if still_points {
                        Streams::COLOR
                    } else {
                        streams
                    };
                    let buffers = streams.layouts();
                    let modules = modules.modules(parts, streams, [vs_entry, fs_entry]);
                    device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                        label: Some(label),
                        layout: Some(layout),
                        vertex: wgpu::VertexState {
                            module: &modules[0],
                            entry_point: Some(vs_entry),
                            compilation_options: Default::default(),
                            buffers: if still_points {
                                &still_point_buffers
                            } else {
                                &buffers
                            },
                        },
                        primitive: wgpu::PrimitiveState {
                            topology,
                            front_face: if face_cull == OpaqueFaceCull::Cw {
                                wgpu::FrontFace::Cw
                            } else {
                                wgpu::FrontFace::Ccw
                            },
                            cull_mode: if face_cull == OpaqueFaceCull::Both
                                || topology != wgpu::PrimitiveTopology::TriangleList
                            {
                                None
                            } else {
                                Some(wgpu::Face::Back)
                            },
                            ..Default::default()
                        },
                        depth_stencil: Some(wgpu::DepthStencilState {
                            format: DEPTH_FORMAT,
                            // A clear pane covers what is behind it, though it is drawn with the glass.
                            depth_write_enabled: !transparent || parts.has(Parts::GLASS),
                            depth_compare: wgpu::CompareFunction::Less,
                            stencil: Default::default(),
                            bias: Default::default(),
                        }),
                        multisample: wgpu::MultisampleState {
                            count: samples,
                            ..Default::default()
                        },
                        fragment: Some(wgpu::FragmentState {
                            module: &modules[1],
                            entry_point: Some(fs_entry),
                            compilation_options: Default::default(),
                            targets: &[Some(wgpu::ColorTargetState {
                                format: hdr_format,
                                // Opaque and MASK raw primitives emit alpha 1; keep
                                // their existing color blending state.
                                blend: (transparent
                                    || topology != wgpu::PrimitiveTopology::TriangleList)
                                    .then_some(parts.blend()),
                                write_mask,
                            })],
                        }),
                        multiview: None,
                        cache: None,
                    })
                }
            };
            let lit = {
                let (make, layout) = (make_pbr_entries.clone(), pbr_layout.clone());
                LitPipelines::new(move |kind, parts| {
                    make(
                        match (kind.transparent, kind.cull) {
                            (false, OpaqueFaceCull::Ccw) => "Tria PBR opaque cull",
                            (false, OpaqueFaceCull::Cw) => "Tria PBR reflected opaque cull",
                            (false, OpaqueFaceCull::Both) => "Tria PBR opaque double",
                            (true, OpaqueFaceCull::Both) => "Tria PBR transparent double",
                            (true, _) => "Tria PBR transparent cull",
                        },
                        wgpu::PrimitiveTopology::TriangleList,
                        kind.transparent,
                        kind.cull,
                        &layout,
                        ["vs_main", "fs_main"],
                        parts,
                        kind.streams,
                    )
                })
            };
            let unlit = |label: &'static str, cull: OpaqueFaceCull, fixed: bool| {
                let make = make_pbr_entries.clone();
                let (layout, entries) = if fixed {
                    (
                        static_unlit_layout.clone(),
                        [
                            "vs_unlit_opaque_untextured_static",
                            "fs_unlit_opaque_untextured_static",
                        ],
                    )
                } else {
                    (
                        pbr_layout.clone(),
                        ["vs_main", "fs_unlit_opaque_untextured"],
                    )
                };
                Shaped::new(
                    if fixed {
                        Streams::COLOR
                    } else {
                        Streams::UNLIT
                    },
                    move |streams| {
                        make(
                            label,
                            wgpu::PrimitiveTopology::TriangleList,
                            false,
                            cull,
                            &layout,
                            entries,
                            Parts::ALL,
                            streams,
                        )
                    },
                )
            };
            let untextured_unlit_opaque_cull = unlit(
                "Tria untextured opaque unlit cull",
                OpaqueFaceCull::Ccw,
                false,
            );
            let untextured_unlit_opaque_reflected_cull = unlit(
                "Tria reflected untextured opaque unlit cull",
                OpaqueFaceCull::Cw,
                false,
            );
            let untextured_unlit_opaque_double = unlit(
                "Tria untextured opaque unlit double",
                OpaqueFaceCull::Both,
                false,
            );
            let static_unlit_opaque_cull = unlit(
                "Tria static untextured opaque unlit cull",
                OpaqueFaceCull::Ccw,
                true,
            );
            let static_unlit_opaque_reflected_cull = unlit(
                "Tria reflected static untextured opaque unlit cull",
                OpaqueFaceCull::Cw,
                true,
            );
            let static_unlit_opaque_double = unlit(
                "Tria static untextured opaque unlit double",
                OpaqueFaceCull::Both,
                true,
            );
            let primitive_as = |label: &'static str, topology, transparent, mix: Parts| {
                let build = |layout: &wgpu::PipelineLayout, entries: [&'static str; 2], reads| {
                    let (make, layout) = (make_pbr_entries.clone(), layout.clone());
                    Shaped::new(reads, move |streams| {
                        make(
                            label,
                            topology,
                            transparent,
                            OpaqueFaceCull::Both,
                            &layout,
                            entries,
                            Parts::ALL.with(mix),
                            streams,
                        )
                    })
                };
                Primitives {
                    full: build(
                        &pbr_layout,
                        ["vs_main", "fs_primitive"],
                        Streams::UNLIT.with(Streams::UV1),
                    ),
                    still: build(
                        &static_unlit_layout,
                        ["vs_primitive_static", "fs_primitive_static"],
                        Streams::COLOR,
                    ),
                }
            };
            let primitive = |label, topology, transparent| {
                primitive_as(label, topology, transparent, Parts::default())
            };
            let pbr_lines = primitive(
                "Tria PBR LineList",
                wgpu::PrimitiveTopology::LineList,
                false,
            );
            let pbr_points = primitive(
                "Tria PBR PointList",
                wgpu::PrimitiveTopology::PointList,
                false,
            );
            let pbr_lines_transparent = primitive(
                "Tria PBR transparent LineList",
                wgpu::PrimitiveTopology::LineList,
                true,
            );
            let pbr_points_transparent = primitive(
                "Tria PBR transparent PointList",
                wgpu::PrimitiveTopology::PointList,
                true,
            );

            // Wide lines, sized points and sprites
            let flat_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("Tria wide line and sprite layout"),
                bind_group_layouts: &[&single_tex_layout],
                push_constant_ranges: &[],
            });
            let make_flat = |label: &'static str, transparent: bool, mix: Parts| {
                lazy!((device, flat_layout, flat_module) device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(label),
                    layout: Some(&flat_layout),
                    vertex: wgpu::VertexState {
                        module: &flat_module,
                        entry_point: Some("vs_flat"),
                        compilation_options: Default::default(),
                        buffers: &[wgpu::VertexBufferLayout {
                            array_stride: size_of::<FlatVertexGpu>() as u64,
                            step_mode: wgpu::VertexStepMode::Vertex,
                            attributes: &FLAT_ATTRS,
                        }],
                    },
                    primitive: wgpu::PrimitiveState::default(),
                    depth_stencil: Some(wgpu::DepthStencilState {
                        format: DEPTH_FORMAT,
                        depth_write_enabled: !transparent,
                        depth_compare: wgpu::CompareFunction::Less,
                        stencil: Default::default(),
                        bias: Default::default(),
                    }),
                    multisample: wgpu::MultisampleState {
                        count: samples,
                        ..Default::default()
                    },
                    fragment: Some(wgpu::FragmentState {
                        module: &flat_module,
                        entry_point: Some(if mix.has(Parts::MULTIPLY) {
                            "fs_flat_multiply"
                        } else {
                            "fs_flat"
                        }),
                        compilation_options: Default::default(),
                        targets: &[Some(wgpu::ColorTargetState {
                            format: hdr_format,
                            blend: transparent.then_some(mix.blend()),
                            write_mask,
                        })],
                    }),
                    multiview: None,
                    cache: None,
                }))
            };
            let flat_opaque = make_flat(
                "Tria wide lines and sprites opaque",
                false,
                Parts::default(),
            );
            let flat_transparent = make_flat(
                "Tria wide lines and sprites transparent",
                true,
                Parts::default(),
            );
            let mixed = |[lines, points, flat]: [&'static str; 3], mix| Mixed {
                lines: primitive_as(lines, wgpu::PrimitiveTopology::LineList, true, mix),
                points: primitive_as(points, wgpu::PrimitiveTopology::PointList, true, mix),
                flat: make_flat(flat, true, mix),
            };
            let add = mixed(
                [
                    "Tria PBR adding LineList",
                    "Tria PBR adding PointList",
                    "Tria wide lines and sprites adding",
                ],
                Parts::ADD,
            );
            let multiply = mixed(
                [
                    "Tria PBR multiplying LineList",
                    "Tria PBR multiplying PointList",
                    "Tria wide lines and sprites multiplying",
                ],
                Parts::MULTIPLY,
            );

            // Debug wireframe lines pipelines (depth-tested & overlay)
            let debug_line_layout =
                device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                    label: Some("Tria debug line layout"),
                    bind_group_layouts: &[&custom_frame_layout],
                    push_constant_ranges: &[],
                });
            let make_debug_line = |label: &'static str, depth_test: bool| {
                lazy!((device, debug_line_layout, primitives_module) device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(label),
                    layout: Some(&debug_line_layout),
                    vertex: wgpu::VertexState {
                        module: &primitives_module,
                        entry_point: Some("vs_debug_line"),
                        compilation_options: Default::default(),
                        buffers: &[wgpu::VertexBufferLayout {
                            array_stride: size_of::<DebugLineVertexGpu>() as u64,
                            step_mode: wgpu::VertexStepMode::Vertex,
                            attributes: &DEBUG_LINE_ATTRS,
                        }],
                    },
                    primitive: wgpu::PrimitiveState {
                        topology: wgpu::PrimitiveTopology::LineList,
                        ..Default::default()
                    },
                    depth_stencil: Some(wgpu::DepthStencilState {
                        format: DEPTH_FORMAT,
                        depth_write_enabled: false,
                        depth_compare: if depth_test {
                            wgpu::CompareFunction::LessEqual
                        } else {
                            wgpu::CompareFunction::Always
                        },
                        stencil: Default::default(),
                        bias: Default::default(),
                    }),
                    multisample: wgpu::MultisampleState {
                        count: samples,
                        ..Default::default()
                    },
                    fragment: Some(wgpu::FragmentState {
                        module: &primitives_module,
                        entry_point: Some("fs_debug_line"),
                        compilation_options: Default::default(),
                        targets: &[Some(wgpu::ColorTargetState {
                            format: hdr_format,
                            blend: Some(wgpu::BlendState::ALPHA_BLENDING),
                            write_mask,
                        })],
                    }),
                    multiview: None,
                    cache: None,
                }))
            };
            let debug_lines_depth = make_debug_line("Tria debug lines depth", true);
            let debug_lines_overlay = make_debug_line("Tria debug lines overlay", false);
            // Pass 5: 3D Gaussian Splatting EWA quads
            let splats = lazy!((device, splat_layout, splat_module) device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("Tria 3D Gaussian Splats"),
                layout: Some(&splat_layout),
                vertex: wgpu::VertexState {
                    module: &splat_module,
                    entry_point: Some("vs_splat"),
                    compilation_options: Default::default(),
                    buffers: &[
                        wgpu::VertexBufferLayout {
                            array_stride: size_of::<[f32; 2]>() as u64,
                            step_mode: wgpu::VertexStepMode::Vertex,
                            attributes: &SPLAT_QUAD_ATTRS,
                        },
                        wgpu::VertexBufferLayout {
                            array_stride: size_of::<SplatInstanceGpu>() as u64,
                            step_mode: wgpu::VertexStepMode::Instance,
                            attributes: &SPLAT_INST_ATTRS,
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
                    module: &splat_module,
                    entry_point: Some("fs_splat"),
                    compilation_options: Default::default(),
                    targets: &[Some(wgpu::ColorTargetState {
                        format: hdr_format,
                        blend: Some(wgpu::BlendState::PREMULTIPLIED_ALPHA_BLENDING),
                        write_mask,
                    })],
                }),
                multiview: None,
                cache: None,
            }));

            // Pass 6: GPU Instanced Billboard Particles (alpha & additive)
            let make_particles = |label: &'static str, blend: wgpu::BlendState| {
                lazy!((device, particle_layout, particle_module) device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(label),
                    layout: Some(&particle_layout),
                    vertex: wgpu::VertexState {
                        module: &particle_module,
                        entry_point: Some("vs_main"),
                        compilation_options: Default::default(),
                        buffers: &[
                            wgpu::VertexBufferLayout {
                                array_stride: size_of::<[f32; 2]>() as u64,
                                step_mode: wgpu::VertexStepMode::Vertex,
                                attributes: &PARTICLE_QUAD_ATTRS,
                            },
                            wgpu::VertexBufferLayout {
                                array_stride: size_of::<ParticleInstanceGpu>() as u64,
                                step_mode: wgpu::VertexStepMode::Instance,
                                attributes: &PARTICLE_INST_ATTRS,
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
                        module: &particle_module,
                        entry_point: Some("fs_main"),
                        compilation_options: Default::default(),
                        targets: &[Some(wgpu::ColorTargetState {
                            format: hdr_format,
                            blend: Some(blend),
                            write_mask,
                        })],
                    }),
                    multiview: None,
                    cache: None,
                }))
            };
            let particles_alpha = make_particles(
                "Tria particles alpha",
                wgpu::BlendState::PREMULTIPLIED_ALPHA_BLENDING,
            );
            let particles_additive = make_particles(
                "Tria particles additive",
                wgpu::BlendState {
                    color: wgpu::BlendComponent {
                        src_factor: wgpu::BlendFactor::One,
                        dst_factor: wgpu::BlendFactor::One,
                        operation: wgpu::BlendOperation::Add,
                    },
                    alpha: wgpu::BlendComponent::OVER,
                },
            );
            ScenePipelines {
                lit,
                untextured_unlit_opaque_cull,
                untextured_unlit_opaque_reflected_cull,
                untextured_unlit_opaque_double,
                static_unlit_opaque_cull,
                static_unlit_opaque_reflected_cull,
                static_unlit_opaque_double,
                pbr_lines,
                pbr_points,
                pbr_lines_transparent,
                pbr_points_transparent,
                add,
                multiply,
                flat_opaque,
                flat_transparent,
                debug_lines_depth,
                debug_lines_overlay,
                splats,
                particles_alpha,
                particles_additive,
            }
        };
        let scene = scene_set(hdr_format, wgpu::ColorWrites::ALL, samples);
        // Nothing shines through a canvas or a window: the pass clears the opacity to one.
        let shown = scene_set(
            output_format.add_srgb_suffix(),
            wgpu::ColorWrites::COLOR,
            samples,
        );
        let smooth = (tier == RenderTier::WebGl2Downlevel)
            .then(|| scene_set(hdr_format, wgpu::ColorWrites::ALL, SMOOTH_SAMPLES));

        // Pass 7: SSAO, Bloom Downsample/Upsample, Post Composite, FXAA
        let post_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria post-process layout"),
            bind_group_layouts: &[&post_group_layout],
            push_constant_ranges: &[],
        });

        let make_fullscreen_as = |label: &'static str,
                                  layout: &wgpu::PipelineLayout,
                                  entry: &'static str,
                                  target_fmt: TextureFormat,
                                  blend: Option<wgpu::BlendState>,
                                  write_mask: wgpu::ColorWrites,
                                  upside_down: bool| {
            lazy!((device, layout, post_wgsl) {
                // A module for each pipeline, which OpenGL needs for the two ways up anyway: there
                // wgpu 24 does not look at the constants when it finds a program again.
                let source = only_for(&post_wgsl, &["vs_fullscreen", entry]);
                let post_module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some("Tria HDR post-process shader"),
                    source: wgpu::ShaderSource::Wgsl(source.into()),
                });
                let constants = [("upside_down".to_owned(), 1.0)].into_iter().filter(|_| upside_down).collect();
                let compilation_options = wgpu::PipelineCompilationOptions {
                    constants: &constants,
                    ..Default::default()
                };
                device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some(label),
                layout: Some(&layout),
                vertex: wgpu::VertexState {
                    module: &post_module,
                    entry_point: Some("vs_fullscreen"),
                    compilation_options: compilation_options.clone(),
                    buffers: &[],
                },
                primitive: wgpu::PrimitiveState::default(),
                depth_stencil: None,
                multisample: wgpu::MultisampleState::default(),
                fragment: Some(wgpu::FragmentState {
                    module: &post_module,
                    entry_point: Some(entry),
                    compilation_options: compilation_options.clone(),
                    targets: &[Some(wgpu::ColorTargetState {
                        format: target_fmt,
                        blend,
                        write_mask,
                    })],
                }),
                multiview: None,
                cache: None,
            })})
        };

        let make_fullscreen = |label, layout: &wgpu::PipelineLayout, entry, target_fmt, blend| {
            make_fullscreen_as(
                label,
                layout,
                entry,
                target_fmt,
                blend,
                wgpu::ColorWrites::ALL,
                false,
            )
        };
        let make_last = |label, entry| {
            let (all, color) = (wgpu::ColorWrites::ALL, wgpu::ColorWrites::COLOR);
            // In the order of `Target::last_pass()`.
            [(all, false), (all, true), (color, false)].map(|(writes, upside_down)| {
                make_fullscreen_as(
                    label,
                    &post_layout,
                    entry,
                    output_format,
                    None,
                    writes,
                    upside_down,
                )
            })
        };

        let make_ssao = |layout: &BindGroupLayout, entry| {
            let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("Tria SSAO pipeline layout"),
                bind_group_layouts: &[&post_group_layout, layout],
                push_constant_ranges: &[],
            });
            make_fullscreen("Tria SSAO", &layout, entry, hdr_format, None)
        };
        let ssao_1x = make_ssao(&ssao_1x_layout, "fs_ssao");
        let ssao_4x = ssao_4x_layout
            .as_ref()
            .map(|l| make_ssao(l, "fs_ssao_msaa"));
        let ssao_blur = make_fullscreen(
            "Tria SSAO blur",
            &post_layout,
            "fs_ssao_blur",
            hdr_format,
            None,
        );
        let bloom_down = make_fullscreen(
            "Tria Bloom downsample",
            &post_layout,
            "fs_bloom_downsample",
            hdr_format,
            None,
        );
        let bloom_up = make_fullscreen(
            "Tria Bloom upsample",
            &post_layout,
            "fs_bloom_upsample",
            hdr_format,
            Some(wgpu::BlendState {
                color: wgpu::BlendComponent {
                    src_factor: wgpu::BlendFactor::One,
                    dst_factor: wgpu::BlendFactor::One,
                    operation: wgpu::BlendOperation::Add,
                },
                alpha: wgpu::BlendComponent::REPLACE,
            }),
        );
        let post_to_target = make_last("Tria Post -> target", "fs_main");
        let plain_post_to_target = make_last(
            "Tria Post plain linear -> target",
            if output_format.is_srgb() {
                "fs_post_linear_plain"
            } else {
                "fs_post_linear_plain_encode"
            },
        );
        let post_to_hdr = make_fullscreen(
            "Tria Post -> LDR pre-FXAA",
            &post_layout,
            "fs_main",
            hdr_format,
            None,
        );
        let fxaa_to_target = make_last("Tria FXAA -> target", "fs_fxaa");

        let advanced = if tier == RenderTier::WebGpuFull && hdr_format == HDR_FORMAT {
            let adv_module = Late::new(
                device,
                "Tria Advanced v6 (Hi-Z/SSR/Froxel/TAA)",
                ADVANCED_V6_WGSL,
                &[],
            );
            let uniform_buf = create_uniform(
                device,
                "Tria AdvancedPassUniformV6",
                size_of::<AdvancedPassUniformV6>() as u64,
            );
            let fc = wgpu::ShaderStages::FRAGMENT | wgpu::ShaderStages::COMPUTE;
            let c_only = wgpu::ShaderStages::COMPUTE;
            let common_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria Adv common layout"),
                entries: &[
                    uniform_entry(0, fc, size_of::<AdvancedPassUniformV6>() as u64, false),
                    sampler_entry(1, fc),
                ],
            });
            let common_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: Some("Tria Adv common group"),
                layout: &common_layout,
                entries: &[
                    wgpu::BindGroupEntry {
                        binding: 0,
                        resource: uniform_buf.as_entire_binding(),
                    },
                    wgpu::BindGroupEntry {
                        binding: 1,
                        resource: wgpu::BindingResource::Sampler(&linear_clamp_sampler),
                    },
                ],
            });
            let depth_1x_layout =
                device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                    label: Some("Tria Adv depth 1x layout"),
                    entries: &[wgpu::BindGroupLayoutEntry {
                        binding: 0,
                        visibility: f_only,
                        ty: wgpu::BindingType::Texture {
                            sample_type: wgpu::TextureSampleType::Depth,
                            view_dimension: wgpu::TextureViewDimension::D2,
                            multisampled: false,
                        },
                        count: None,
                    }],
                });
            let depth_4x_layout =
                device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                    label: Some("Tria Adv depth 4x layout"),
                    entries: &[wgpu::BindGroupLayoutEntry {
                        binding: 1,
                        visibility: f_only,
                        ty: wgpu::BindingType::Texture {
                            sample_type: wgpu::TextureSampleType::Depth,
                            view_dimension: wgpu::TextureViewDimension::D2,
                            multisampled: true,
                        },
                        count: None,
                    }],
                });
            let hiz_down_layout =
                device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                    label: Some("Tria Adv Hi-Z downsample layout"),
                    entries: &[unfilterable_tex2d_entry(2, f_only)],
                });
            let ssr_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria Adv SSR layout"),
                entries: &[unfilterable_tex2d_entry(2, f_only), tex2d_entry(3, f_only)],
            });
            let tex3d_entry =
                |binding: u32, visibility: wgpu::ShaderStages| wgpu::BindGroupLayoutEntry {
                    binding,
                    visibility,
                    ty: wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Float { filterable: true },
                        view_dimension: wgpu::TextureViewDimension::D3,
                        multisampled: false,
                    },
                    count: None,
                };
            let froxel_compute_layout =
                device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                    label: Some("Tria Adv Froxel compute layout"),
                    entries: &[
                        tex3d_entry(6, c_only),
                        wgpu::BindGroupLayoutEntry {
                            binding: 7,
                            visibility: c_only,
                            ty: wgpu::BindingType::StorageTexture {
                                access: wgpu::StorageTextureAccess::WriteOnly,
                                format: TextureFormat::Rgba16Float,
                                view_dimension: wgpu::TextureViewDimension::D3,
                            },
                            count: None,
                        },
                    ],
                });
            let froxel_apply_layout =
                device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                    label: Some("Tria Adv Froxel apply layout"),
                    entries: &[
                        unfilterable_tex2d_entry(2, f_only),
                        tex2d_entry(3, f_only),
                        tex3d_entry(6, f_only),
                    ],
                });
            let taa_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
                label: Some("Tria Adv TAA layout"),
                entries: &[
                    tex2d_entry(3, f_only),
                    tex2d_entry(4, f_only),
                    tex2d_entry(5, f_only),
                ],
            });

            let make_adv_fs = |label: &'static str,
                               g1: &BindGroupLayout,
                               fs_entry: &'static str,
                               target_fmt: TextureFormat| {
                let pl = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                    label: Some(label),
                    bind_group_layouts: &[&common_layout, g1],
                    push_constant_ranges: &[],
                });
                lazy!((device, pl, adv_module) device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(label),
                    layout: Some(&pl),
                    vertex: wgpu::VertexState {
                        module: &adv_module,
                        entry_point: Some("vs_fullscreen"),
                        compilation_options: Default::default(),
                        buffers: &[],
                    },
                    primitive: wgpu::PrimitiveState::default(),
                    depth_stencil: None,
                    multisample: wgpu::MultisampleState::default(),
                    fragment: Some(wgpu::FragmentState {
                        module: &adv_module,
                        entry_point: Some(fs_entry),
                        compilation_options: Default::default(),
                        targets: &[Some(wgpu::ColorTargetState {
                            format: target_fmt,
                            blend: None,
                            write_mask: wgpu::ColorWrites::ALL,
                        })],
                    }),
                    multiview: None,
                    cache: None,
                }))
            };

            let hiz_copy_1x = make_adv_fs(
                "Tria Hi-Z copy 1x",
                &depth_1x_layout,
                "fs_hiz_copy_1x",
                TextureFormat::R32Float,
            );
            let hiz_copy_4x = make_adv_fs(
                "Tria Hi-Z copy 4x",
                &depth_4x_layout,
                "fs_hiz_copy_4x",
                TextureFormat::R32Float,
            );
            let hiz_downsample = make_adv_fs(
                "Tria Hi-Z downsample",
                &hiz_down_layout,
                "fs_hiz_downsample",
                TextureFormat::R32Float,
            );
            let velocity_1x = make_adv_fs(
                "Tria Velocity 1x",
                &depth_1x_layout,
                "fs_velocity_1x",
                TextureFormat::Rg16Float,
            );
            let velocity_4x = make_adv_fs(
                "Tria Velocity 4x",
                &depth_4x_layout,
                "fs_velocity_4x",
                TextureFormat::Rg16Float,
            );
            let ssr = make_adv_fs("Tria Hi-Z SSR", &ssr_layout, "fs_ssr", hdr_format);
            let froxel_comp_pl = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: Some("Tria Froxel scatter pipeline layout"),
                bind_group_layouts: &[&common_layout, &froxel_compute_layout],
                push_constant_ranges: &[],
            });
            let froxel_scatter = lazy!((device, froxel_comp_pl, adv_module) device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
                label: Some("Tria Froxel 3D scatter compute"),
                layout: Some(&froxel_comp_pl),
                module: &adv_module,
                entry_point: Some("cs_froxel_scatter"),
                compilation_options: Default::default(),
                cache: None,
            }));
            let froxel_apply = make_adv_fs(
                "Tria Froxel apply",
                &froxel_apply_layout,
                "fs_froxel_apply",
                hdr_format,
            );
            let taa_resolve = make_adv_fs(
                "Tria TAA resolve",
                &taa_layout,
                "fs_taa_resolve",
                hdr_format,
            );

            Some(AdvancedPipelines {
                uniform_buf,
                common_group,
                depth_1x_layout,
                depth_4x_layout,
                hiz_down_layout,
                ssr_layout,
                froxel_compute_layout,
                froxel_apply_layout,
                taa_layout,
                hiz_copy_1x,
                hiz_copy_4x,
                hiz_downsample,
                velocity_1x,
                velocity_4x,
                ssr,
                froxel_scatter,
                froxel_apply,
                taa_resolve,
            })
        } else {
            None
        };

        Self {
            tier,
            hdr_format,
            samples,
            globals_buf,
            csm_buf,
            cascade_select_buf,
            ibl_buf,
            custom_frame_buf,
            splat_vp_buf,
            particle_cam_plain_buf,
            particle_cam_tex_buf,
            post_buf,
            ssao_buf,
            shadow_compare_sampler,
            linear_clamp_sampler,
            csm_global_layout,
            pbr_global_layout,
            pbr_draw_layout,
            static_unlit_draw_layout,
            material_layout,
            morph_layout,
            single_tex_layout,
            custom_params_layout,
            custom_pipeline_layout,
            post_group_layout,
            ssao_1x_layout,
            ssao_4x_layout,
            custom_frame_group,
            splat_vp_group,
            particle_cam_plain_group,
            particle_cam_tex_group,
            primitives_module,
            csm_depth,
            csm_plain,
            scene,
            shown,
            smooth,
            ssao_1x,
            ssao_4x,
            ssao_blur,
            bloom_down,
            bloom_up,
            post_to_target,
            plain_post_to_target,
            post_to_hdr,
            fxaa_to_target,
            advanced,
        }
    }

    pub fn compile_custom_pipeline(
        &self,
        device: &Device,
        source: &CustomShaderSource,
        transparent: bool,
        double_sided: bool,
        samples: u32,
    ) -> Result<wgpu::RenderPipeline, GpuError> {
        let has_vertex_entry = has_custom_vertex_stage(&source.wgsl);
        let custom_module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some(&source.label),
            source: wgpu::ShaderSource::Wgsl(source.wgsl.as_str().into()),
        });
        let (vs_module, vs_entry) = if has_vertex_entry {
            (&custom_module, "vs_main")
        } else {
            (&*self.primitives_module, "vs_custom")
        };
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some(&source.label),
            layout: Some(&self.custom_pipeline_layout),
            vertex: wgpu::VertexState {
                module: vs_module,
                entry_point: Some(vs_entry),
                compilation_options: Default::default(),
                buffers: &[
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<MainVertex>() as u64,
                        step_mode: wgpu::VertexStepMode::Vertex,
                        attributes: &MAIN_ATTRS,
                    },
                    wgpu::VertexBufferLayout {
                        array_stride: size_of::<CustomInstance>() as u64,
                        step_mode: wgpu::VertexStepMode::Instance,
                        attributes: &CUSTOM_INSTANCE_ATTRS,
                    },
                ],
            },
            primitive: wgpu::PrimitiveState {
                topology: wgpu::PrimitiveTopology::TriangleList,
                front_face: wgpu::FrontFace::Ccw,
                cull_mode: if double_sided {
                    None
                } else {
                    Some(wgpu::Face::Back)
                },
                ..Default::default()
            },
            depth_stencil: Some(wgpu::DepthStencilState {
                format: DEPTH_FORMAT,
                depth_write_enabled: !transparent,
                depth_compare: wgpu::CompareFunction::Less,
                stencil: Default::default(),
                bias: Default::default(),
            }),
            multisample: wgpu::MultisampleState {
                count: samples,
                ..Default::default()
            },
            fragment: Some(wgpu::FragmentState {
                module: &custom_module,
                entry_point: Some("fs_main"),
                compilation_options: Default::default(),
                targets: &[Some(wgpu::ColorTargetState {
                    format: self.hdr_format,
                    blend: transparent.then_some(wgpu::BlendState::ALPHA_BLENDING),
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            multiview: None,
            cache: None,
        });
        Ok(pipeline)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn custom_vertex_stage_uses_exact_wgsl_trivia_and_token_boundaries() {
        // Every legal WGSL whitespace character is accepted on both sides
        // of the attribute name. The independent Naga/native image fixture
        // checks actual valid shader modules, not just these lexical inputs.
        let spaces = " \t\n\u{000b}\u{000c}\r\u{0085}\u{200e}\u{200f}\u{2028}\u{2029}";
        for whitespace in spaces.chars() {
            let source = format!("@{whitespace}vertex{whitespace}fn vs_main() {{}}");
            assert!(has_custom_vertex_stage(&source), "{source:?}");
        }
        let terminators = "\n\u{000b}\u{000c}\r\u{0085}\u{2028}\u{2029}";
        for terminator in terminators.chars() {
            let source = format!("@// comment{terminator}vertex");
            assert!(has_custom_vertex_stage(&source), "{source:?}");
        }
        for source in [
            "@vertex",
            "@vertex @other",
            "@vertex@other",
            "@vertex(/* malformed arguments: the backend validates */)",
            "@/* outer /* nested @fragment */ comment */vertex",
            "@vertex/* after the exact name */",
            "@vertex// after the exact name",
            "@// comment\r\nvertex",
            "// ignored @fragment\u{2029}@vertex",
            "@fragment fn fs_main() {} @vertex fn other_vertex() {}",
        ] {
            assert!(has_custom_vertex_stage(source), "{source:?}");
        }
        for source in [
            "",
            "vertex",
            "@fragment fn fs_main() {}",
            "// Tria supplies @vertex\n@fragment",
            "// still ignored \u{200e}\u{200f}\t @vertex\u{2029}@fragment",
            "/* outer /* nested @vertex */ still @vertex */@fragment",
            "@/* outer /* nested @vertex */ comment */fragment",
            "@// @vertex\nfragment",
            "/* unterminated @vertex",
            "@vertex/* unterminated after valid-looking attribute",
            "@/* outer /* closed inner */vertex",
            "@vertex_extra",
            "@ vertex2",
            "@vertex\u{0301}",
            "@vertexé",
            "@Vertex",
            "@ver/* split identifier */tex",
            "@vertex/not-a-comment",
            // NBSP is Rust whitespace but not WGSL Pattern_White_Space.
            "@\u{00a0}vertex",
            "@vertex\u{00a0}",
        ] {
            assert!(!has_custom_vertex_stage(source), "{source:?}");
        }
    }

    #[test]
    fn vertex_attribute_offsets_match_packed_structs() {
        assert_eq!(MAIN_ATTRS[2].offset + 8, size_of::<MainVertex>() as u64);
        assert_eq!(
            CUSTOM_INSTANCE_ATTRS[6].offset + 16,
            size_of::<CustomInstance>() as u64
        );
        assert_eq!(
            SPLAT_INST_ATTRS[2].offset + 16,
            size_of::<SplatInstanceGpu>() as u64
        );
        assert_eq!(
            PARTICLE_INST_ATTRS[1].offset + 16,
            size_of::<ParticleInstanceGpu>() as u64
        );
        assert_eq!(FLAT_ATTRS[3].offset + 8, size_of::<FlatVertexGpu>() as u64);
        assert_eq!(
            DEBUG_LINE_ATTRS[1].offset + 16,
            size_of::<DebugLineVertexGpu>() as u64
        );
    }
}
