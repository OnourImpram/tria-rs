//! The vertices of a mesh on the graphics card, without what the mesh does not have.
//!
//! Every mesh has places, normals and texture coordinates, 32 bytes a vertex. Tangents, colors,
//! joints, weights and second coordinates lie in buffers of their own, and only where a mesh has
//! them: most have none, and filling them up made 96 bytes of each vertex. A pipeline is compiled
//! for the streams it gets, from a text that has the neutral value in the place of the others.
use std::sync::{Arc, OnceLock};

/// Counts who shares pipelines, which stay on one thread in a browser.
#[cfg(target_arch = "wasm32")]
use std::rc::Rc as Shared;
#[cfg(not(target_arch = "wasm32"))]
use std::sync::Arc as Shared;

use bytemuck::{Pod, Zeroable};
use tria_geometry::MeshData;

use crate::{GpuError, pipeline::DRAW_ID_ATTRS};

/// What every mesh has. Custom shaders read these 32 bytes, too.
#[derive(Clone, Copy, Debug, PartialEq, Pod, Zeroable)]
#[repr(C)]
pub(crate) struct MainVertex {
    pub position: [f32; 3],
    pub normal: [f32; 3],
    pub uv: [f32; 2],
}

pub(crate) const MAIN_ATTRS: [wgpu::VertexAttribute; 3] =
    wgpu::vertex_attr_array![0 => Float32x3, 1 => Float32x3, 2 => Float32x2];

struct Stream {
    attributes: [wgpu::VertexAttribute; 1],
    bytes: u64,
    /// The field of `VertexIn`, as the shaders declare it, and what stands for it without a stream.
    field: &'static str,
    declared: &'static str,
    neutral: &'static str,
}

const COUNT: usize = 5;
const LIST: [Stream; COUNT] = [
    Stream {
        attributes: wgpu::vertex_attr_array![3 => Float32x4],
        bytes: 16,
        field: "v.tangent",
        declared: "@location(3) tangent: vec4<f32>,",
        neutral: "vec4<f32>(0.0)",
    },
    Stream {
        attributes: wgpu::vertex_attr_array![4 => Float32x4],
        bytes: 16,
        field: "v.color",
        declared: "@location(4) color: vec4<f32>,",
        neutral: "vec4<f32>(1.0)",
    },
    Stream {
        attributes: wgpu::vertex_attr_array![5 => Uint16x4],
        bytes: 8,
        field: "v.joints",
        declared: "@location(5) joints: vec4<u32>,",
        neutral: "vec4<u32>(0u)",
    },
    Stream {
        attributes: wgpu::vertex_attr_array![6 => Float32x4],
        bytes: 16,
        field: "v.weights",
        declared: "@location(6) weights: vec4<f32>,",
        neutral: "vec4<f32>(0.0)",
    },
    Stream {
        attributes: wgpu::vertex_attr_array![7 => Float32x2],
        bytes: 8,
        field: "v.uv1",
        declared: "@location(7) uv1: vec2<f32>,",
        neutral: "v.uv",
    },
];

/// A set of the streams beside [`MainVertex`].
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub(crate) struct Streams(u8);

impl Streams {
    pub const NONE: Self = Self(0);
    pub const TANGENT: Self = Self(1);
    pub const COLOR: Self = Self(1 << 1);
    pub const JOINTS: Self = Self(1 << 2);
    pub const WEIGHTS: Self = Self(1 << 3);
    pub const UV1: Self = Self(1 << 4);
    pub const ALL: Self = Self((1 << COUNT) - 1);
    /// What a skin takes.
    pub const SKIN: Self = Self::JOINTS.with(Self::WEIGHTS);
    /// What counts where nothing is lit: the pose and the color.
    pub const UNLIT: Self = Self::COLOR.with(Self::SKIN);

    pub const fn with(self, other: Self) -> Self {
        Self(self.0 | other.0)
    }

    pub const fn without(self, other: Self) -> Self {
        Self(self.0 & !other.0)
    }

    /// Those that are in both.
    pub const fn and(self, other: Self) -> Self {
        Self(self.0 & other.0)
    }

    const fn has(self, stream: usize) -> bool {
        self.0 & (1 << stream) != 0
    }

    pub fn of(mesh: &MeshData) -> Self {
        let mut streams = Self::NONE;
        for (stream, bytes) in stream_bytes(mesh).iter().enumerate() {
            streams.0 |= u8::from(bytes.is_some()) << stream;
        }
        streams
    }

    /// The buffers of a pipeline: the vertices, the numbers of the draws, then each stream.
    pub fn layouts(self) -> Vec<wgpu::VertexBufferLayout<'static>> {
        let fixed = [
            wgpu::VertexBufferLayout {
                array_stride: size_of::<MainVertex>() as u64,
                step_mode: wgpu::VertexStepMode::Vertex,
                attributes: &MAIN_ATTRS,
            },
            wgpu::VertexBufferLayout {
                array_stride: size_of::<u32>() as u64,
                step_mode: wgpu::VertexStepMode::Instance,
                attributes: &DRAW_ID_ATTRS,
            },
        ];
        let streams = LIST.iter().enumerate().filter(|&(i, _)| self.has(i));
        let streams = streams.map(|(_, stream)| wgpu::VertexBufferLayout {
            array_stride: stream.bytes,
            step_mode: wgpu::VertexStepMode::Vertex,
            attributes: &stream.attributes,
        });
        fixed.into_iter().chain(streams).collect()
    }

    /// `source` for vertices with these streams alone.
    pub fn wgsl(self, source: &str) -> String {
        let mut text = source.to_owned();
        for (i, stream) in LIST.iter().enumerate() {
            if self.has(i) {
                continue;
            }
            text = text.replace(stream.declared, "");
            let (mut out, mut rest) = (String::with_capacity(text.len()), text.as_str());
            while let Some(at) = rest.find(stream.field) {
                let part = |c: char| c.is_ascii_alphanumeric() || c == '_' || c == '.';
                let after = &rest[at + stream.field.len()..];
                let inside = rest[..at].ends_with(part)
                    || after.starts_with(|c: char| c.is_ascii_alphanumeric() || c == '_');
                out.push_str(&rest[..at]);
                out.push_str(if inside { stream.field } else { stream.neutral });
                rest = after;
            }
            out.push_str(rest);
            text = out;
        }
        text
    }
}

fn stream_bytes(mesh: &MeshData) -> [Option<&[u8]>; COUNT] {
    [
        mesh.tangents().map(bytemuck::cast_slice),
        mesh.colors().map(bytemuck::cast_slice),
        mesh.joints().map(bytemuck::cast_slice),
        mesh.weights().map(bytemuck::cast_slice),
        mesh.secondary_sampling_uv().map(bytemuck::cast_slice),
    ]
}

/// The most bytes that one buffer of this many vertices takes.
pub(crate) const fn largest_buffer(vertices: u64) -> Option<u64> {
    vertices.checked_mul(size_of::<MainVertex>() as u64)
}

/// The vertex buffers of a mesh.
pub(crate) struct VertexBuffers {
    main: wgpu::Buffer,
    streams: [Option<wgpu::Buffer>; COUNT],
    has: Streams,
}

impl VertexBuffers {
    pub fn new(device: &wgpu::Device, mesh: &MeshData) -> Self {
        let vertices = mesh.vertices();
        Self {
            main: buffer_of(device, "Tria vertices", vertices.len(), |i| MainVertex {
                position: vertices[i].position.to_array(),
                normal: vertices[i].normal.to_array(),
                uv: vertices[i].uv,
            }),
            streams: stream_bytes(mesh)
                .map(|bytes| bytes.map(|bytes| copied(device, "Tria vertex stream", bytes))),
            has: Streams::of(mesh),
        }
    }

    /// The vertices `ids` of a mesh one after the other, with other texture coordinates.
    pub fn picked(
        device: &wgpu::Device,
        mesh: &MeshData,
        ids: &[u32],
        uvs: impl Fn(usize) -> [[f32; 2]; 2],
    ) -> Result<Self, GpuError> {
        let vertices = mesh.vertices();
        let label = "Tria raw MASK segment stream";
        let source = stream_bytes(mesh);
        let mut streams = [const { None }; COUNT];
        let mut picked: Vec<u8> = Vec::new();
        for (i, bytes) in source.iter().enumerate() {
            let Some(bytes) = bytes.filter(|_| !Streams::UV1.has(i)) else {
                continue;
            };
            let size = LIST[i].bytes as usize;
            picked.clear();
            picked
                .try_reserve_exact(ids.len() * size)
                .map_err(|_| GpuError::InvalidFrame("could not allocate raw MASK line vertices"))?;
            for &id in ids {
                let at = id as usize * size;
                picked.extend_from_slice(&bytes[at..at + size]);
            }
            streams[i] = Some(copied(device, label, &picked));
        }
        streams[COUNT - 1] = Some(buffer_of(device, label, ids.len(), |i| uvs(i)[1]));
        Ok(Self {
            main: buffer_of(device, "Tria raw MASK segment vertices", ids.len(), |i| {
                let vertex = &vertices[ids[i] as usize];
                MainVertex {
                    position: vertex.position.to_array(),
                    normal: vertex.normal.to_array(),
                    uv: uvs(i)[0],
                }
            }),
            streams,
            has: Streams::of(mesh).with(Streams::UV1),
        })
    }

    pub const fn streams(&self) -> Streams {
        self.has
    }

    /// Bytes on the graphics card.
    #[cfg(test)]
    pub fn size(&self) -> u64 {
        let streams = self.streams.iter().flatten();
        self.main.size() + streams.map(wgpu::Buffer::size).sum::<u64>()
    }

    /// The buffers for a pipeline that is made for the streams `reads`, and their slots.
    pub fn slots(&self, reads: Streams) -> impl Iterator<Item = (u32, &wgpu::Buffer)> {
        let streams = (self.streams.iter().enumerate())
            .filter(move |&(i, _)| reads.has(i))
            .filter_map(|(_, stream)| stream.as_ref());
        std::iter::once((0, &self.main)).chain((2..).zip(streams))
    }

    /// Sets them for a pipeline that is made for `streams`, out of [`Self::streams`].
    pub fn bind(&self, pass: &mut wgpu::RenderPass<'_>, streams: Streams) {
        for (slot, buffer) in self.slots(streams) {
            pass.set_vertex_buffer(slot, buffer.slice(..));
        }
    }
}

/// A buffer of `count` items, written in its own mapped memory a few at a time, so that a large
/// mesh does not need a second copy of all its vertices on the way.
pub(crate) fn buffer_of<T: Pod>(
    device: &wgpu::Device,
    label: &str,
    count: usize,
    item: impl Fn(usize) -> T,
) -> wgpu::Buffer {
    const ITEMS: usize = 4096;
    // Copies and maps go by 4 bytes, and WebGPU also wants offsets of maps that 8 divides.
    const { assert!((size_of::<T>() * ITEMS).is_multiple_of(8) && size_of::<T>().is_multiple_of(4)) };
    let mut part = Vec::with_capacity(ITEMS.min(count));
    let size = size_of::<T>();
    filled(device, label, size * count, size * ITEMS, |at, bytes| {
        part.clear();
        part.extend((at / size..(at + bytes.len()) / size).map(&item));
        bytes.copy_from_slice(bytemuck::cast_slice(&part));
    })
}

/// A buffer of these bytes.
fn copied(device: &wgpu::Device, label: &str, bytes: &[u8]) -> wgpu::Buffer {
    filled(device, label, bytes.len(), 1 << 18, |at, part| {
        part.copy_from_slice(&bytes[at..at + part.len()]);
    })
}

/// A buffer whose bytes `write` fills, from the place it gets, at most `step` at a time.
fn filled(
    device: &wgpu::Device,
    label: &str,
    size: usize,
    step: usize,
    mut write: impl FnMut(usize, &mut [u8]),
) -> wgpu::Buffer {
    let buffer = device.create_buffer(&wgpu::BufferDescriptor {
        label: Some(label),
        size: size as u64,
        usage: wgpu::BufferUsages::VERTEX,
        mapped_at_creation: size > 0,
    });
    if size > 0 {
        for at in (0..size).step_by(step) {
            let part = at as u64..size.min(at + step) as u64;
            write(at, &mut buffer.slice(part).get_mapped_range_mut());
        }
        buffer.unmap();
    }
    buffer
}

/// A shader that is made from its text for each set of streams a pipeline of it gets.
#[derive(Clone)]
pub(crate) struct ShapedModule {
    device: wgpu::Device,
    label: String,
    source: Arc<str>,
    made: Shared<[OnceLock<wgpu::ShaderModule>; 1 << COUNT]>,
}

impl ShapedModule {
    pub fn new(device: &wgpu::Device, label: &str, source: impl Into<Arc<str>>) -> Self {
        Self {
            device: device.clone(),
            label: label.to_owned(),
            source: source.into(),
            made: Shared::new(std::array::from_fn(|_| OnceLock::new())),
        }
    }

    pub fn get(&self, streams: Streams) -> &wgpu::ShaderModule {
        self.made[usize::from(streams.0)].get_or_init(|| {
            self.device
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some(&self.label),
                    source: wgpu::ShaderSource::Wgsl(streams.wgsl(&self.source).into()),
                })
        })
    }
}

#[cfg(not(target_arch = "wasm32"))]
type Build = Box<dyn Fn(Streams) -> wgpu::RenderPipeline + Send + Sync>;
#[cfg(target_arch = "wasm32")]
type Build = Box<dyn Fn(Streams) -> wgpu::RenderPipeline>;

struct Unbuilt {
    ready: [OnceLock<wgpu::RenderPipeline>; 1 << COUNT],
    build: Build,
}

/// A pipeline that is compiled for each set of streams when a mesh with it is first drawn.
#[derive(Clone)]
pub(crate) struct Shaped {
    reads: Streams,
    pipelines: Shared<Unbuilt>,
}

impl Shaped {
    /// `reads` are the streams that the vertex shader knows. It gets no others.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn new(
        reads: Streams,
        build: impl Fn(Streams) -> wgpu::RenderPipeline + Send + Sync + 'static,
    ) -> Self {
        Self::from_box(reads, Box::new(build))
    }

    #[cfg(target_arch = "wasm32")]
    pub fn new(reads: Streams, build: impl Fn(Streams) -> wgpu::RenderPipeline + 'static) -> Self {
        Self::from_box(reads, Box::new(build))
    }

    fn from_box(reads: Streams, build: Build) -> Self {
        let ready = std::array::from_fn(|_| OnceLock::new());
        Self {
            reads,
            pipelines: Shared::new(Unbuilt { ready, build }),
        }
    }

    /// The streams to bind for a mesh that has these.
    pub const fn reads(&self, streams: Streams) -> Streams {
        self.reads.and(streams)
    }

    /// The pipeline for a mesh with these streams.
    pub fn get(&self, streams: Streams) -> &wgpu::RenderPipeline {
        let streams = self.reads(streams);
        self.pipelines.ready[usize::from(streams.0)].get_or_init(|| {
            #[cfg(test)]
            crate::pbr_variants::BUILT.set(crate::pbr_variants::BUILT.get() + 1);
            (self.pipelines.build)(streams)
        })
    }

    #[cfg(test)]
    pub fn is_built(&self) -> bool {
        self.pipelines.ready.iter().any(|one| one.get().is_some())
    }
}

impl std::fmt::Debug for Shaped {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Shaped({:p}, {:?})", self.pipelines, self.reads)
    }
}

/// The same pipelines, compiled or not.
impl PartialEq for Shaped {
    fn eq(&self, other: &Self) -> bool {
        self.reads == other.reads && Shared::ptr_eq(&self.pipelines, &other.pipelines)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{RenderTier, pbr_variants::Parts};

    #[test]
    fn a_shader_is_sound_for_every_set_of_streams_and_reads_no_others() {
        use wgpu::naga;
        for tier in [RenderTier::WebGpuFull, RenderTier::WebGl2Downlevel] {
            let lit = crate::compose_pbr_wgsl(tier);
            let shadow = crate::shader_compose::compose_csm_wgsl(tier);
            for bits in 0..1 << COUNT {
                let streams = Streams(bits);
                for (source, entries) in [
                    (&lit, ["vs_main", "vs_primitive_static"]),
                    (&shadow, ["vs_csm_depth", "vs_csm_plain"]),
                ] {
                    let text = streams.wgsl(source);
                    let module = naga::front::wgsl::parse_str(&text)
                        .unwrap_or_else(|e| panic!("{streams:?}: {}", e.emit_to_string(&text)));
                    let caps = naga::valid::Capabilities::all();
                    naga::valid::Validator::new(naga::valid::ValidationFlags::all(), caps)
                        .validate(&module)
                        .unwrap_or_else(|e| panic!("{streams:?}: {e:?}"));
                    let has = |name: &str| {
                        let entry = module.entry_points.iter().find(|e| e.name == name);
                        let arguments = &entry.unwrap().function.arguments;
                        let mut read: Vec<u32> = Vec::new();
                        for argument in arguments {
                            let mut add = |binding: &Option<naga::Binding>| {
                                if let Some(naga::Binding::Location { location, .. }) = binding {
                                    read.push(*location);
                                }
                            };
                            add(&argument.binding);
                            if let naga::TypeInner::Struct { members, .. } =
                                &module.types[argument.ty].inner
                            {
                                members.iter().for_each(|member| add(&member.binding));
                            }
                        }
                        read.sort_unstable();
                        read
                    };
                    let given: Vec<u32> = (3..)
                        .take(COUNT)
                        .filter(|l| streams.has(*l as usize - 3))
                        .collect();
                    let whole: Vec<u32> = (0..3).chain(given.iter().copied()).chain([8]).collect();
                    assert_eq!(has(entries[0]), whole, "{streams:?}");
                    let color = given.iter().copied().filter(|&at| at == 4);
                    let still = match entries[1] {
                        "vs_csm_plain" => vec![0, 8],
                        _ => std::iter::once(0).chain(color).chain([8]).collect(),
                    };
                    assert_eq!(has(entries[1]), still, "{streams:?}");
                }
            }
        }
    }

    #[test]
    fn the_buffers_of_a_pipeline_are_those_a_mesh_binds() {
        let some = Streams::COLOR.with(Streams::UV1);
        let layouts = some.layouts();
        let strides: Vec<u64> = layouts.iter().map(|layout| layout.array_stride).collect();
        assert_eq!(strides, [32, 4, 16, 8]);
        assert_eq!(layouts[2].attributes[0].shader_location, 4);
        assert_eq!(layouts[3].attributes[0].shader_location, 7);
        assert_eq!(Streams::ALL.layouts().len(), 7);
        assert_eq!(Streams::NONE.layouts().len(), 2);
        assert_eq!(MAIN_ATTRS[2].offset + 8, size_of::<MainVertex>() as u64);
        for stream in &LIST {
            assert_eq!(stream.bytes, stream.attributes[0].format.size());
            assert!(stream.bytes <= size_of::<MainVertex>() as u64);
        }
    }

    #[test]
    fn a_mesh_has_the_streams_it_was_given() {
        let plain = MeshData::uv_sphere(1.0, 8, 4).unwrap();
        assert_eq!(Streams::of(&plain), Streams::NONE);
        let count = plain.vertices().len();
        let colored = plain.clone().with_colors(vec![[1.0; 4]; count]).unwrap();
        assert_eq!(Streams::of(&colored), Streams::COLOR);
        let skinned = plain
            .with_skinning(vec![[0; 4]; count], vec![[1.0, 0.0, 0.0, 0.0]; count])
            .unwrap()
            .with_tangents(vec![[1.0, 0.0, 0.0, 1.0]; count])
            .unwrap();
        let skin = Streams::SKIN;
        assert_eq!(Streams::of(&skinned), skin.with(Streams::TANGENT));
        let reads = |parts: Parts| parts.reads(Streams::of(&skinned));
        assert_eq!(reads(Parts::LIT), Streams::NONE);
        assert_eq!(reads(Parts::POSE), skin);
        assert_eq!(reads(Parts::NORMAL_MAP), Streams::TANGENT);
        assert_eq!(reads(Parts::LAYERS), Streams::TANGENT);
        assert_eq!(reads(Parts::ALL), Streams::of(&skinned));
        let plain = Parts::LIT.with(Parts::BASE_MAP);
        assert_eq!(plain.reads(Streams::ALL), Streams::COLOR);
        let shiny = plain.with(Parts::SURFACE_MAPS);
        assert_eq!(shiny.reads(Streams::ALL), Streams::COLOR.with(Streams::UV1));
    }
}
