//! Native, explicit lookup-table grading of completed display bytes.
use std::fmt;

use tria_render::DisplayColorLut;
use wgpu::util::DeviceExt;

use crate::{GpuError, RenderTier, Renderer};

const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const WORKGROUP: u32 = 8;
const MAX_SCRATCH_BYTES: u64 = 32 * 1024 * 1024;
const TABLE_PREFIX: u64 = 512;
const PARAM_BYTES: u64 = 32;
const SHADER: &str = include_str!("../shaders/display_lut.wgsl");

#[cfg(test)]
#[path = "r75_display_lut_pipeline_tests.rs"]
mod r75_pipeline_tests;

/// Errors for explicit native GPU display-referred color grading.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuDisplayColorLutError {
    /// The renderer is not a supported native full-tier profile.
    UnsupportedTier,
    /// Intensity must be finite and within the inclusive unit interval.
    InvalidIntensity,
    /// The source must be a single-sample, single-layer, single-mip RGBA8 sRGB copy source.
    InvalidSource,
    /// The destination must be a single-sample, single-layer, single-mip RGBA8 sRGB copy destination.
    InvalidDestination,
    /// Source and destination dimensions differ.
    ExtentMismatch,
    /// In-place application is not supported; source and destination must be distinct.
    Aliased,
    /// The operation exceeds the bounded scratch budget or the negotiated device limits.
    LimitExceeded,
    /// An already observed device/backend error.
    Backend(GpuError),
}

impl fmt::Display for GpuDisplayColorLutError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::UnsupportedTier => {
                f.write_str("display color LUT requires a supported native full tier")
            }
            Self::InvalidIntensity => {
                f.write_str("display color LUT intensity must be finite and in [0, 1]")
            }
            Self::InvalidSource => f.write_str("invalid display color LUT source texture"),
            Self::InvalidDestination => {
                f.write_str("invalid display color LUT destination texture")
            }
            Self::ExtentMismatch => f.write_str("display color LUT texture dimensions differ"),
            Self::Aliased => {
                f.write_str("display color LUT source and destination must be distinct")
            }
            Self::LimitExceeded => {
                f.write_str("display color LUT exceeds the scratch budget or device limits")
            }
            Self::Backend(e) => e.fmt(f),
        }
    }
}

impl std::error::Error for GpuDisplayColorLutError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Backend(e) => Some(e),
            _ => None,
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
struct Layout {
    stride: u32,
    scratch_bytes: u64,
    table_bytes: u64,
    groups: [u32; 2],
}

impl Layout {
    fn checked(width: u32, height: u32, edge: u32, limits: &wgpu::Limits) -> Option<Self> {
        if width == 0
            || height == 0
            || width > limits.max_texture_dimension_2d
            || height > limits.max_texture_dimension_2d
            || !(2..=65).contains(&edge)
            || limits.max_bind_groups < 1
            || limits.max_bindings_per_bind_group < 3
            || limits.max_storage_buffers_per_shader_stage < 2
            || limits.max_uniform_buffers_per_shader_stage < 1
            || limits.max_compute_workgroup_size_x < WORKGROUP
            || limits.max_compute_workgroup_size_y < WORKGROUP
            || limits.max_compute_workgroup_size_z < 1
            || limits.max_compute_invocations_per_workgroup < WORKGROUP * WORKGROUP
        {
            return None;
        }
        let row = width.checked_mul(4)?;
        let alignment = wgpu::COPY_BYTES_PER_ROW_ALIGNMENT;
        let stride = row.checked_add(alignment - 1)? / alignment * alignment;
        let scratch_bytes = u64::from(stride).checked_mul(u64::from(height))?;
        let nodes = u64::from(edge).checked_pow(3)?;
        let table_bytes = TABLE_PREFIX
            .checked_add(nodes.checked_mul(3)?)?
            .checked_mul(4)?;
        let groups = [width.div_ceil(WORKGROUP), height.div_ceil(WORKGROUP)];
        let storage_limit = u64::from(limits.max_storage_buffer_binding_size);
        let buffer_limit = limits.max_buffer_size;
        if scratch_bytes > MAX_SCRATCH_BYTES
            || scratch_bytes > storage_limit
            || scratch_bytes > buffer_limit
            || table_bytes > storage_limit
            || table_bytes > buffer_limit
            || PARAM_BYTES > u64::from(limits.max_uniform_buffer_binding_size)
            || PARAM_BYTES > buffer_limit
            || groups
                .into_iter()
                .any(|n| n > limits.max_compute_workgroups_per_dimension)
        {
            return None;
        }
        Some(Self {
            stride,
            scratch_bytes,
            table_bytes,
            groups,
        })
    }

    fn copy(&self, height: u32) -> wgpu::TexelCopyBufferLayout {
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(self.stride),
            rows_per_image: Some(height),
        }
    }
}

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
struct Params {
    grid: [u32; 4],
    grading: [f32; 4],
}

fn valid_texture(t: &wgpu::Texture, usage: wgpu::TextureUsages) -> bool {
    t.format() == FORMAT
        && t.dimension() == wgpu::TextureDimension::D2
        && t.sample_count() == 1
        && t.mip_level_count() == 1
        && t.depth_or_array_layers() == 1
        && t.width() > 0
        && t.height() > 0
        && t.usage().contains(usage)
}

fn buffer_entry(binding: u32, ty: wgpu::BufferBindingType) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry {
        binding,
        visibility: wgpu::ShaderStages::COMPUTE,
        ty: wgpu::BindingType::Buffer {
            ty,
            has_dynamic_offset: false,
            min_binding_size: None,
        },
        count: None,
    }
}

/// One immutable device-local grading layout and compute pipeline.
pub(crate) struct Pipeline {
    bindings: wgpu::BindGroupLayout,
    compute: wgpu::ComputePipeline,
}

impl Pipeline {
    fn new(device: &wgpu::Device) -> Self {
        let bindings = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("Tria display LUT compute bindings"),
            entries: &[
                buffer_entry(0, wgpu::BufferBindingType::Storage { read_only: false }),
                buffer_entry(1, wgpu::BufferBindingType::Storage { read_only: true }),
                buffer_entry(2, wgpu::BufferBindingType::Uniform),
            ],
        });
        let module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Tria native display LUT WGSL"),
            source: wgpu::ShaderSource::Wgsl(SHADER.into()),
        });
        let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("Tria display LUT compute pipeline layout"),
            bind_group_layouts: &[&bindings],
            push_constant_ranges: &[],
        });
        let pipeline = device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
            label: Some("Tria display LUT compute pipeline"),
            layout: Some(&pipeline_layout),
            module: &module,
            entry_point: Some("cs_display_color_lut"),
            compilation_options: Default::default(),
            cache: None,
        });
        #[cfg(test)]
        r75_pipeline_tests::record_creation();
        Self {
            bindings,
            compute: pipeline,
        }
    }
}

impl Renderer {
    /// Explicitly grade a completed RGBA8 sRGB display image on a native full-tier GPU.
    ///
    /// A distinct source and destination must belong to this renderer's device, have
    /// equal nonzero dimensions, be D2 single-layer/single-mip/single-sample
    /// `Rgba8UnormSrgb` textures and respectively admit COPY_SRC and COPY_DST.
    /// The source is interpreted as already quantized display bytes, not scene HDR.
    /// Submission is ordered on the renderer's queue, after any earlier final
    /// display rendering. No image is mapped or read back to the host. Alpha is
    /// preserved byte-for-byte, even for transparent RGB. Zero intensity is an
    /// exact texture-to-texture copy with no grading scratch allocation.
    /// Nonzero calls lazily reuse the immutable device-local compute pipeline
    /// and layout until `clear_cache` or renderer drop. Per-call buffers and
    /// bind groups are still fresh; zero and portable rejections initialize no
    /// grading pipeline.
    ///
    /// The padded image scratch is capped at 32 MiB and the checked layout must
    /// fit negotiated storage, buffer and compute device limits. Full1/Full4
    /// native little-endian profiles only; Tier1 rejects even zero intensity.
    /// This uses the CPU's exact f32 display transfer tables but WGSL f32
    /// trilinear interpolation, not a promise of CPU f64 byte parity for arbitrary
    /// near-threshold LUT data. The operation does not change rendering defaults,
    /// the source texture, scene textures, depth, or temporal history.
    ///
    /// All portable argument/limit rejections precede allocation and writes.
    /// Caller-provided cross-device resources or later backend/device failures
    /// remain backend validation errors, not a guarantee of synchronous or atomic
    /// device failure reporting. Success means submission, not a completion fence.
    pub fn apply_display_color_lut(
        &mut self,
        source: &wgpu::Texture,
        destination: &wgpu::Texture,
        lut: &DisplayColorLut<'_>,
        intensity: f32,
    ) -> Result<(), GpuDisplayColorLutError> {
        use GpuDisplayColorLutError as E;
        if self.tier() != RenderTier::WebGpuFull
            || !matches!(self.sample_count(), 1 | 4)
            || !cfg!(target_endian = "little")
        {
            return Err(E::UnsupportedTier);
        }
        if !(0.0..=1.0).contains(&intensity) {
            return Err(E::InvalidIntensity);
        }
        if !valid_texture(source, wgpu::TextureUsages::COPY_SRC) {
            return Err(E::InvalidSource);
        }
        if !valid_texture(destination, wgpu::TextureUsages::COPY_DST) {
            return Err(E::InvalidDestination);
        }
        if source == destination {
            return Err(E::Aliased);
        }
        let (width, height) = (source.width(), source.height());
        if (width, height) != (destination.width(), destination.height()) {
            return Err(E::ExtentMismatch);
        }
        let (size, texels) = lut.native_gpu_parts();
        let edge = u32::try_from(size).map_err(|_| E::LimitExceeded)?;
        let layout = Layout::checked(width, height, edge, &self.device().limits())
            .ok_or(E::LimitExceeded)?;
        self.check_errors().map_err(E::Backend)?;

        let device = self.device();
        let extent = wgpu::Extent3d {
            width,
            height,
            depth_or_array_layers: 1,
        };
        if intensity == 0.0 {
            let mut encoder = device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("Tria display color LUT exact copy"),
            });
            encoder.copy_texture_to_texture(
                source.as_image_copy(),
                destination.as_image_copy(),
                extent,
            );
            self.queue().submit([encoder.finish()]);
            return self.check_errors().map_err(E::Backend);
        }

        let (decode, first) = DisplayColorLut::native_gpu_transfer_tables();
        let table_len = usize::try_from(layout.table_bytes / 4).map_err(|_| E::LimitExceeded)?;
        let mut table = Vec::new();
        table
            .try_reserve_exact(table_len)
            .map_err(|_| E::LimitExceeded)?;
        table.extend_from_slice(&decode);
        table.extend_from_slice(&first);
        table.extend_from_slice(texels.as_flattened());
        debug_assert_eq!(table.len(), table_len);

        let pixel_buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("Tria display LUT padded RGBA words"),
            size: layout.scratch_bytes,
            usage: wgpu::BufferUsages::COPY_SRC
                | wgpu::BufferUsages::COPY_DST
                | wgpu::BufferUsages::STORAGE,
            mapped_at_creation: false,
        });
        let table_buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria display LUT transfer and RGB table"),
            contents: bytemuck::cast_slice(&table),
            usage: wgpu::BufferUsages::STORAGE,
        });
        let params = Params {
            grid: [width, height, layout.stride / 4, edge],
            grading: [intensity, 0.0, 0.0, 0.0],
        };
        let params_buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Tria display LUT dimensions and intensity"),
            contents: bytemuck::bytes_of(&params),
            usage: wgpu::BufferUsages::UNIFORM,
        });

        if self.display_lut_pipeline.is_none() {
            let pipeline = Pipeline::new(device);
            // Never publish a new pipeline if creation reports a backend fault.
            self.check_errors().map_err(E::Backend)?;
            self.display_lut_pipeline = Some(pipeline);
        }
        let pipeline = self
            .display_lut_pipeline
            .as_ref()
            .expect("display LUT pipeline initialized");
        let device = self.device();
        let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Tria display LUT compute group"),
            layout: &pipeline.bindings,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: pixel_buffer.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: table_buffer.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: params_buffer.as_entire_binding(),
                },
            ],
        });
        self.check_errors().map_err(E::Backend)?;

        let mut encoder = device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("Tria display color LUT"),
        });
        encoder.copy_texture_to_buffer(
            source.as_image_copy(),
            wgpu::TexelCopyBufferInfo {
                buffer: &pixel_buffer,
                layout: layout.copy(height),
            },
            extent,
        );
        {
            let mut pass = encoder.begin_compute_pass(&wgpu::ComputePassDescriptor {
                label: Some("Tria display LUT in-place independent words"),
                timestamp_writes: None,
            });
            pass.set_pipeline(&pipeline.compute);
            pass.set_bind_group(0, &group, &[]);
            pass.dispatch_workgroups(layout.groups[0], layout.groups[1], 1);
        }
        encoder.copy_buffer_to_texture(
            wgpu::TexelCopyBufferInfo {
                buffer: &pixel_buffer,
                layout: layout.copy(height),
            },
            destination.as_image_copy(),
            extent,
        );
        self.queue().submit([encoder.finish()]);
        self.check_errors().map_err(E::Backend)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r74_display_lut_checked_layout_limits() {
        let limits = wgpu::Limits::default();
        assert_eq!(std::mem::size_of::<Params>(), PARAM_BYTES as usize);
        let odd = Layout::checked(17, 16, 2, &limits).unwrap();
        assert_eq!(
            odd,
            Layout {
                stride: 256,
                scratch_bytes: 4096,
                table_bytes: 2144,
                groups: [3, 2]
            }
        );
        let uhd = Layout::checked(3840, 2160, 65, &limits).unwrap();
        assert_eq!(uhd.scratch_bytes, 33_177_600);
        assert_eq!(uhd.table_bytes, 3_297_548);
        assert_eq!(
            uhd.scratch_bytes + uhd.table_bytes + PARAM_BYTES,
            36_475_180
        );
        assert_eq!(
            Layout::checked(8192, 1024, 65, &limits)
                .unwrap()
                .scratch_bytes,
            MAX_SCRATCH_BYTES
        );
        assert!(Layout::checked(8192, 1025, 65, &limits).is_none());
        assert!(Layout::checked(u32::MAX, 1, 65, &limits).is_none());
        assert!(Layout::checked(0, 1, 2, &limits).is_none());
        assert!(Layout::checked(17, 16, 66, &limits).is_none());
        for (i, smaller) in [
            wgpu::Limits {
                max_storage_buffer_binding_size: 4095,
                ..limits.clone()
            },
            wgpu::Limits {
                max_storage_buffer_binding_size: 3_297_547,
                ..limits.clone()
            },
            wgpu::Limits {
                max_buffer_size: 4095,
                ..limits.clone()
            },
            wgpu::Limits {
                max_compute_workgroups_per_dimension: 2,
                ..limits.clone()
            },
            wgpu::Limits {
                max_compute_workgroup_size_x: 7,
                ..limits.clone()
            },
            wgpu::Limits {
                max_compute_invocations_per_workgroup: 63,
                ..limits.clone()
            },
            wgpu::Limits {
                max_storage_buffers_per_shader_stage: 1,
                ..limits.clone()
            },
            wgpu::Limits {
                max_uniform_buffer_binding_size: 31,
                ..limits.clone()
            },
            wgpu::Limits {
                max_bindings_per_bind_group: 2,
                ..limits.clone()
            },
        ]
        .into_iter()
        .enumerate()
        {
            let edge = if i == 1 { 65 } else { 2 };
            assert!(Layout::checked(17, 16, edge, &smaller).is_none());
        }
    }

    #[test]
    fn r74_display_lut_compute_wgsl_validation() {
        let module = naga::front::wgsl::parse_str(SHADER).unwrap();
        let mut validator = naga::valid::Validator::new(
            naga::valid::ValidationFlags::all(),
            naga::valid::Capabilities::all(),
        );
        validator.validate(&module).unwrap();
        assert_eq!(module.entry_points.len(), 1);
        let entry = &module.entry_points[0];
        assert_eq!(entry.name, "cs_display_color_lut");
        assert_eq!(entry.stage, naga::ShaderStage::Compute);
        assert_eq!(entry.workgroup_size, [WORKGROUP, WORKGROUP, 1]);
    }
}
