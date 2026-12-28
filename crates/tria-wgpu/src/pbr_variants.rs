//! Pipelines that compile on first use, and lighter variants of the lit pipeline.
//!
//! The lit shader can do everything a material may ask for, and a fragment pays for all of it:
//! fifteen material rows, five texture reads and every lobe, also for a plain colored box. The
//! `override` constants at the top of `clustered_pbr_v5.wgsl` switch whole parts off. Here every
//! batch gets the set of parts its draws need, and its pipeline is compiled from a text without the rest. A
//! part is only left out where the full shader would have skipped it or read a neutral value, so
//! the picture stays the same.
use std::{
    borrow::Cow,
    collections::HashMap,
    ops::Deref,
    sync::{Arc, Mutex, OnceLock, PoisonError},
};

use tria_render::{Blending, Draw, Frame};

use crate::{
    gpu_types_v5::PhysicalMaterialUniformV5,
    scene::{BatchKey, OpaqueFaceCull, Prepared},
    shader_compose::{only_for, switched, without_unread},
    vertex_streams::Streams,
};

#[cfg(not(target_arch = "wasm32"))]
type Build<T> = Box<dyn Fn() -> T + Send + Sync>;
#[cfg(target_arch = "wasm32")]
type Build<T> = Box<dyn Fn() -> T>;

struct Unbuilt<T> {
    ready: OnceLock<T>,
    build: Build<T>,
}

#[cfg(test)]
thread_local! {
    /// Pipelines that this thread compiled at their first use.
    pub(crate) static BUILT: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

/// A pipeline that is compiled when it is first used. Most programs use a few of the many the
/// renderer knows, and compiling all of them is most of its start time in a browser.
pub(crate) struct Lazy<T>(Arc<Unbuilt<T>>);

impl<T> Lazy<T> {
    #[cfg(not(target_arch = "wasm32"))]
    pub fn new(build: impl Fn() -> T + Send + Sync + 'static) -> Self {
        Self::from_box(Box::new(build))
    }

    #[cfg(target_arch = "wasm32")]
    pub fn new(build: impl Fn() -> T + 'static) -> Self {
        Self::from_box(Box::new(build))
    }

    fn from_box(build: Build<T>) -> Self {
        Self(Arc::new(Unbuilt {
            ready: OnceLock::new(),
            build,
        }))
    }

    #[cfg(test)]
    pub fn is_built(&self) -> bool {
        self.0.ready.get().is_some()
    }
}

impl<T> Deref for Lazy<T> {
    type Target = T;

    fn deref(&self) -> &T {
        self.0.ready.get_or_init(|| {
            #[cfg(test)]
            BUILT.set(BUILT.get() + 1);
            (self.0.build)()
        })
    }
}

impl<T> Clone for Lazy<T> {
    fn clone(&self) -> Self {
        Self(self.0.clone())
    }
}

/// The same pipeline, compiled or not.
impl<T> PartialEq for Lazy<T> {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }
}

/// Moves clones of the named values into a [`Lazy`] pipeline.
macro_rules! lazy {
    (($($value:ident),*) $build:expr) => {{
        $(let $value = $value.clone();)*
        $crate::pbr_variants::Lazy::new(move || $build)
    }};
}
pub(crate) use lazy;

/// A shader that is read and checked when its first pipeline is compiled, as far as `entries` use
/// it, or all of it when they are none. In a browser that takes longer than all the rest of the
/// start.
#[derive(Clone)]
pub(crate) struct Late {
    device: wgpu::Device,
    label: &'static str,
    source: Cow<'static, str>,
    entries: &'static [&'static str],
    module: Arc<OnceLock<wgpu::ShaderModule>>,
}

impl Late {
    pub fn new(
        device: &wgpu::Device,
        label: &'static str,
        source: impl Into<Cow<'static, str>>,
        entries: &'static [&'static str],
    ) -> Self {
        Self {
            device: device.clone(),
            label,
            source: source.into(),
            entries,
            module: Arc::default(),
        }
    }
}

impl Deref for Late {
    type Target = wgpu::ShaderModule;

    fn deref(&self) -> &wgpu::ShaderModule {
        self.module.get_or_init(|| {
            let source = match self.entries {
                [] => self.source.to_string(),
                entries => only_for(&self.source, entries),
            };
            self.device
                .create_shader_module(wgpu::ShaderModuleDescriptor {
                    label: Some(self.label),
                    source: wgpu::ShaderSource::Wgsl(source.into()),
                })
        })
    }
}

/// The modules of the lit shader, one for each entry point and what [`Parts`] leave of it.
///
/// They could be one module and `override` constants. But then OpenGL gets the text of the whole
/// file for each pipeline, 100 kB of it. And of two pipelines that differ in constants, wgpu 24
/// draws the second there with the program of the first, which it finds by module and entry point.
#[derive(Clone)]
pub(crate) struct LitModules {
    device: wgpu::Device,
    source: Arc<str>,
    made: Arc<Mutex<Vec<(String, wgpu::ShaderModule)>>>,
}

impl LitModules {
    pub fn new(device: &wgpu::Device, source: impl Into<Arc<str>>) -> Self {
        Self {
            device: device.clone(),
            source: source.into(),
            made: Arc::default(),
        }
    }

    /// The vertex and the fragment shader of one pipeline.
    pub fn modules(
        &self,
        parts: Parts,
        streams: Streams,
        entries: [&str; 2],
    ) -> [wgpu::ShaderModule; 2] {
        lit_text(&self.source, parts, streams, entries).map(|text| self.module(text))
    }

    fn module(&self, source: String) -> wgpu::ShaderModule {
        let mut made = self.made.lock().unwrap_or_else(PoisonError::into_inner);
        if let Some((_, module)) = made.iter().find(|(known, _)| *known == source) {
            return module.clone();
        }
        let module = self
            .device
            .create_shader_module(wgpu::ShaderModuleDescriptor {
                label: Some("Tria Clustered Physical PBR shader"),
                source: wgpu::ShaderSource::Wgsl(source.as_str().into()),
            });
        made.push((source, module.clone()));
        module
    }
}

/// The vertex and the fragment half of `source` for a pipeline with these parts and streams.
fn lit_text(source: &str, parts: Parts, streams: Streams, entries: [&str; 2]) -> [String; 2] {
    let source = switched(source, &parts.switches());
    let [vertex, mut fragment] = entries.map(|entry| streams.wgsl(&only_for(&source, &[entry])));
    if streams.and(Streams::COLOR) == Streams::NONE && !parts.has(Parts::TINT) {
        // Every vertex is white, and what lies between them, too.
        fragment = fragment.replace("p.vertex_color", "vec4<f32>(1.0)");
    }
    without_unread([vertex, fragment])
}

/// The lit shader with all its parts, or one that is made from it, as far as `entries` use it.
pub(crate) fn whole(source: &str, entries: &[&str]) -> String {
    only_for(&switched(source, &Parts::ALL.switches()), entries)
}

/// Parts of the lit shader, one bit for each `override` of `clustered_pbr_v5.wgsl`.
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub(crate) struct Parts(u32);

impl Parts {
    pub const LIT: Self = Self(1);
    pub const UNLIT: Self = Self(1 << 1);
    pub const BASE_MAP: Self = Self(1 << 2);
    pub const NORMAL_MAP: Self = Self(1 << 3);
    pub const SURFACE_MAPS: Self = Self(1 << 4);
    pub const EMISSIVE_MAP: Self = Self(1 << 5);
    pub const MASK: Self = Self(1 << 6);
    pub const LAYERS: Self = Self(1 << 7);
    pub const POSE: Self = Self(1 << 8);
    pub const ENVIRONMENT: Self = Self(1 << 9);
    pub const SHADOWS: Self = Self(1 << 10);
    pub const LIGHTS: Self = Self(1 << 11);
    /// Colors of single copies of a mesh.
    pub const TINT: Self = Self(1 << 12);
    pub const SUN: Self = Self(1 << 13);
    pub const HEMISPHERE: Self = Self(1 << 14);
    /// Light of a probe, without an environment map.
    pub const PROBE: Self = Self(1 << 15);
    pub const FOG: Self = Self(1 << 16);
    /// A camera with parallel rays.
    pub const PARALLEL: Self = Self(1 << 17);
    /// More than one shadow map of the sun.
    pub const CASCADES: Self = Self(1 << 18);
    /// Shadows of the sun that get softer away from what casts them.
    pub const SOFT: Self = Self(1 << 22);
    /// Planes that cut the meshes open.
    pub const CUT: Self = Self(1 << 23);
    /// Cuts through solids that are filled.
    pub const CAPS: Self = Self(1 << 24);
    pub const ALL: Self = Self(((1 << 19) - 1) | Self::SOFT.0 | Self::CUT.0 | Self::CAPS.0);
    /// Glass that shows the picture behind it. Not one of all, because it wants that picture, and
    /// without it a material that lets light through is shaded in another way.
    pub const GLASS: Self = Self(1 << 19);
    /// Adds its light to the picture. This and the next one say how a pipeline blends, too.
    pub const ADD: Self = Self(1 << 20);
    /// Filters the picture.
    pub const MULTIPLY: Self = Self(1 << 21);
    /// What a pipeline has or has not, but never has in vain.
    const OWN: Self = Self(Self::GLASS.0 | Self::ADD.0 | Self::MULTIPLY.0);

    const NAMES: [&'static str; 25] = [
        "tria_lit",
        "tria_unlit",
        "tria_base_map",
        "tria_normal_map",
        "tria_surface_maps",
        "tria_emissive_map",
        "tria_mask",
        "tria_layers",
        "tria_pose",
        "tria_environment",
        "tria_shadows",
        "tria_lights",
        "tria_tint",
        "tria_sun",
        "tria_hemisphere",
        "tria_probe",
        "tria_fog",
        "tria_parallel",
        "tria_cascades",
        "tria_glass",
        "tria_add",
        "tria_multiply",
        "tria_soft",
        "tria_cut",
        "tria_caps",
    ];
    /// What only light reads.
    const OF_LIGHT: Self = Self(
        Self::NORMAL_MAP.0
            | Self::SURFACE_MAPS.0
            | Self::EMISSIVE_MAP.0
            | Self::LAYERS.0
            | Self::ENVIRONMENT.0
            | Self::SHADOWS.0
            | Self::LIGHTS.0
            | Self::SUN.0
            | Self::HEMISPHERE.0
            | Self::PROBE.0
            | Self::FOG.0
            | Self::PARALLEL.0
            | Self::CASCADES.0
            | Self::SOFT.0
            | Self::GLASS.0,
    );

    pub const fn has(self, other: Self) -> bool {
        self.0 & other.0 == other.0
    }

    pub const fn any(self, of: Self) -> bool {
        self.0 & of.0 != 0
    }

    #[must_use]
    pub const fn with(self, other: Self) -> Self {
        Self(self.0 | other.0)
    }

    #[must_use]
    pub const fn without(self, other: Self) -> Self {
        Self(self.0 & !other.0)
    }

    fn when(self, needed: bool) -> Self {
        if needed { self } else { Self(0) }
    }

    /// What a draw asks of the shader, from the packed rows the shader is going to read.
    pub fn of_draw(
        draw: &Draw,
        key: &BatchKey,
        mat: &PhysicalMaterialUniformV5,
        posed: bool,
    ) -> Self {
        // An opaque draw ends a fragment only below alpha zero, which its mesh can still ask for.
        let mask = draw.material.alpha_cutoff.is_some()
            || draw.mesh.colors().is_some_and(|colors| {
                !draw.mesh.has_constant_vertex_alpha()
                    || !colors.first().is_some_and(|color| color[3] >= 0.0)
            });
        let unlit = mat.flags[0] & 1 != 0;
        let parts = Self::LIT
            .when(!unlit)
            .with(Self::UNLIT.when(unlit))
            .with(Self::BASE_MAP.when(key.textures[0] != 0))
            .with(Self::NORMAL_MAP.when(key.textures[1] != 0))
            .with(Self::SURFACE_MAPS.when(key.textures[2] != 0 || key.textures[3] != 0))
            .with(Self::EMISSIVE_MAP.when(key.textures[4] != 0))
            .with(Self::MASK.when(mask))
            .with(Self::LAYERS.when(has_layers(mat)))
            .with(Self::POSE.when(posed))
            .with(Self::GLASS.when(
                mat.clearcoat_ior_trans[3] > 0.0
                    && mat.emissive_cutoff[3] < 0.0
                    && draw.material.blending == Blending::Normal,
            ))
            .with(Self::of_blending(&draw.material));
        parts.settled()
    }

    /// How a material mixes with the picture. A mask covers it or does not.
    fn of_blending(material: &tria_render::Material) -> Self {
        match material.blending {
            _ if material.alpha_cutoff.is_some() => Self::default(),
            Blending::Normal => Self::default(),
            Blending::Add => Self::ADD,
            Blending::Multiply => Self::MULTIPLY,
        }
    }

    /// The factors of the source and of the picture for a transparent draw.
    pub fn blend(self) -> wgpu::BlendState {
        let color = |src_factor, dst_factor| wgpu::BlendComponent {
            src_factor,
            dst_factor,
            operation: wgpu::BlendOperation::Add,
        };
        if self.has(Self::ADD) {
            wgpu::BlendState {
                color: color(wgpu::BlendFactor::SrcAlpha, wgpu::BlendFactor::One),
                alpha: wgpu::BlendComponent::OVER,
            }
        } else if self.has(Self::MULTIPLY) {
            // The shader has multiplied the color by its opacity.
            wgpu::BlendState {
                color: color(wgpu::BlendFactor::Dst, wgpu::BlendFactor::OneMinusSrcAlpha),
                alpha: color(wgpu::BlendFactor::Zero, wgpu::BlendFactor::One),
            }
        } else {
            wgpu::BlendState::ALPHA_BLENDING
        }
    }

    /// What the lights, the fog and the camera of a frame add.
    ///
    /// A graphics card skips a part whose number in a uniform says no. A processor that draws in
    /// its place works through it for every pixel: the two lights from all sides took a third of
    /// the time of a scene that has neither.
    pub fn of_frame(data: &Prepared) -> Self {
        let lights = data.globals.light_counts;
        let environment = data.ibl.flags[0] != 0;
        Self::ENVIRONMENT
            .when(environment)
            .with(Self::HEMISPHERE.when(!environment && data.ibl.flags[1] != 0))
            .with(Self::PROBE.when(!environment && data.ibl.flags[2] != 0))
            .with(Self::SUN.when(data.globals.sun_dir[3] > 0.5))
            .with(Self::FOG.when(data.globals.fog_color[3] >= 0.5))
            .with(Self::PARALLEL.when(lights[3] != 0))
            .with(Self::SHADOWS.when(data.csm.bias_params[3] >= 0.5))
            .with(Self::CASCADES.when(data.csm.bias_params[3] >= 1.5))
            .with(Self::SOFT.when(data.csm.local_params[3] > 0.0))
            .with(Self::LIGHTS.when(lights[0] | lights[1] | lights[2] != 0))
            .with(Self::CAPS.when(data.csm.clip_cap[3] > 0.0))
            .with(Self::CUT.when(data.csm.clip_planes != [[0.0; 4]; Frame::MAX_CLIP_PLANES]))
    }

    /// Which streams of a mesh these parts read.
    pub fn reads(self, mesh: Streams) -> Streams {
        let mut streams = mesh;
        if !self.has(Self::POSE) {
            streams = streams.without(Streams::SKIN);
        }
        let shaped = Self::NORMAL_MAP.with(Self::LAYERS);
        if !self.any(shaped) {
            streams = streams.without(Streams::TANGENT);
        }
        // The picture of the base color is always at the first coordinates.
        if !self.any(shaped.with(Self::SURFACE_MAPS).with(Self::EMISSIVE_MAP)) {
            streams = streams.without(Streams::UV1);
        }
        streams
    }

    /// Without the parts that no draw of the pipeline can reach.
    #[must_use]
    pub fn settled(self) -> Self {
        if self.has(Self::LIT) {
            self
        } else {
            Self(self.0 & !Self::OF_LIGHT.0)
        }
    }

    /// The switches of the shader, and whether each is on.
    pub fn switches(self) -> [(&'static str, bool); Self::NAMES.len()] {
        std::array::from_fn(|bit| (Self::NAMES[bit], self.0 & (1 << bit) != 0))
    }
}

/// Anything that `plain_material()` of the shader does not say.
fn has_layers(mat: &PhysicalMaterialUniformV5) -> bool {
    const MODELS: u32 = 2 | 8 | 32 | 64 | 128 | 256;
    mat.flags[0] & MODELS != 0
        || mat.flags[1] != 0
        || mat.clearcoat_ior_trans[0] != 0.0
        || mat.clearcoat_ior_trans[2] != 1.5
        || mat.clearcoat_ior_trans[3] != 0.0
        || mat.iridescence_params[0] != 0.0
        || mat.iridescence_params[3] != 1.0
        || mat.uv_rot1[1..] != [1.0; 3]
        || mat.anisotropy[0] != 0.0
}

/// Which of the lit pipelines, apart from its parts.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub(crate) struct LitKind {
    pub cull: OpaqueFaceCull,
    pub transparent: bool,
    /// What the vertices have beside place, normal and texture coordinates.
    pub streams: Streams,
}

/// Compiled variants beyond this many for vertices of one kind share the pipelines that are there,
/// and at last the full one.
const MOST_VARIANTS: usize = 48;

/// The lit pipelines, compiled as scenes ask for them.
pub(crate) struct LitPipelines {
    #[cfg(not(target_arch = "wasm32"))]
    build: Box<dyn Fn(LitKind, Parts) -> wgpu::RenderPipeline + Send + Sync>,
    #[cfg(target_arch = "wasm32")]
    build: Box<dyn Fn(LitKind, Parts) -> wgpu::RenderPipeline>,
    ready: Mutex<HashMap<(LitKind, Parts), wgpu::RenderPipeline>>,
}

impl LitPipelines {
    #[cfg(not(target_arch = "wasm32"))]
    pub fn new(
        build: impl Fn(LitKind, Parts) -> wgpu::RenderPipeline + Send + Sync + 'static,
    ) -> Self {
        Self {
            build: Box::new(build),
            ready: Mutex::default(),
        }
    }

    #[cfg(target_arch = "wasm32")]
    pub fn new(build: impl Fn(LitKind, Parts) -> wgpu::RenderPipeline + 'static) -> Self {
        Self {
            build: Box::new(build),
            ready: Mutex::default(),
        }
    }

    pub fn get(&self, kind: LitKind, parts: Parts) -> wgpu::RenderPipeline {
        let mut ready = self
            .ready
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let parts = choose(&ready, kind, parts);
        ready
            .entry((kind, parts))
            .or_insert_with(|| {
                #[cfg(test)]
                BUILT.set(BUILT.get() + 1);
                (self.build)(kind, parts)
            })
            .clone()
    }

    #[cfg(test)]
    pub fn built(&self) -> Vec<(LitKind, Parts)> {
        self.ready.lock().unwrap().keys().copied().collect()
    }
}

/// The parts of the pipeline to draw with: the wanted ones, or past the limit the fewest that
/// are ready and cover them.
fn choose<P>(ready: &HashMap<(LitKind, Parts), P>, kind: LitKind, wanted: Parts) -> Parts {
    let alike = ready.keys().filter(|(k, _)| k.streams == kind.streams);
    if alike.count() < MOST_VARIANTS || ready.contains_key(&(kind, wanted)) {
        return wanted;
    }
    ready
        .keys()
        .filter(|(k, parts)| {
            *k == kind && parts.has(wanted) && parts.0 & Parts::OWN.0 == wanted.0 & Parts::OWN.0
        })
        .map(|&(_, parts)| parts)
        .min_by_key(|parts| (parts.0.count_ones(), parts.0))
        .unwrap_or(Parts::ALL.with(wanted))
}

#[cfg(test)]
mod tests {
    use super::*;

    const KIND: LitKind = LitKind {
        cull: OpaqueFaceCull::Ccw,
        transparent: false,
        streams: Streams::NONE,
    };

    #[test]
    fn the_switches_are_those_of_the_shader() {
        let all = Parts::ALL.with(Parts::OWN);
        assert!(all.switches().iter().all(|(_, on)| *on));
        assert!(!Parts::default().switches().iter().any(|(_, on)| *on));
        // A shader whose switches nobody sets has all the common parts and none of its own.
        for (name, common) in Parts::ALL.switches() {
            assert!(
                crate::gpu_types_v5::CLUSTERED_PBR_V5_WGSL
                    .contains(&format!("override {name}: bool = {common};")),
                "{name}"
            );
        }
        let declared = crate::gpu_types_v5::CLUSTERED_PBR_V5_WGSL
            .matches("\noverride ")
            .count();
        assert_eq!(declared, Parts::NAMES.len());
    }

    #[test]
    fn every_set_of_switches_is_a_sound_shader_and_shorter_for_it() {
        use wgpu::naga;
        let entries = [
            "vs_main",
            "fs_main",
            "vs_primitive_static",
            "fs_primitive",
            "fs_primitive_static",
            "vs_unlit_opaque_untextured_static",
            "fs_unlit_opaque_untextured",
            "fs_unlit_opaque_untextured_static",
        ];
        let single = (0..Parts::NAMES.len()).flat_map(|bit| {
            let all = Parts::ALL.with(Parts::OWN);
            [Parts(1 << bit), all.without(Parts(1 << bit))]
        });
        let mixed =
            (1..60_u32).map(|i| Parts(i.wrapping_mul(0x9e37_79b9) >> (32 - Parts::NAMES.len())));
        let sets: Vec<_> = [Parts::ALL, Parts::default()]
            .into_iter()
            .chain(single)
            .chain(mixed)
            .collect();
        for tier in [
            crate::RenderTier::WebGpuFull,
            crate::RenderTier::WebGl2Downlevel,
        ] {
            let source = crate::compose_pbr_wgsl(tier);
            let text =
                |parts: Parts, entry| only_for(&switched(&source, &parts.switches()), &[entry]);
            for (i, parts) in sets.iter().enumerate() {
                for entry in &entries[..if i < 2 { entries.len() } else { 2 }] {
                    let text = text(*parts, entry);
                    assert!(!text.contains("override"));
                    let module = naga::front::wgsl::parse_str(&text).unwrap_or_else(|e| {
                        panic!("{parts:?} {entry}: {}", e.emit_to_string(&text))
                    });
                    let caps = naga::valid::Capabilities::all();
                    naga::valid::Validator::new(naga::valid::ValidationFlags::all(), caps)
                        .validate(&module)
                        .unwrap_or_else(|e| panic!("{parts:?} {entry}: {e:?}"));
                    assert_eq!(module.entry_points.len(), 1);
                }
            }
            // A plain lit box, and a texture without light.
            let plain = text(Parts::LIT.with(Parts::SUN), "fs_main");
            let unlit = text(Parts::UNLIT.with(Parts::BASE_MAP), "fs_main");
            println!("{} of {}, {}", plain.len(), source.len(), unlit.len());
            assert!(plain.len() * 3 < source.len() && unlit.len() * 5 < source.len());
        }
    }

    /// The locations an entry point takes or gives.
    fn handed(module: &wgpu::naga::Module, output: bool) -> Vec<u32> {
        use wgpu::naga::{Binding, TypeInner};
        let function = &module.entry_points[0].function;
        let types: Vec<_> = if output {
            function.result.iter().map(|result| result.ty).collect()
        } else {
            function.arguments.iter().map(|given| given.ty).collect()
        };
        let mut at = Vec::new();
        if !output {
            let given = function.arguments.iter();
            at.extend(given.filter_map(|given| match given.binding {
                Some(Binding::Location { location, .. }) => Some(location),
                _ => None,
            }));
        }
        for ty in types {
            if let TypeInner::Struct { members, .. } = &module.types[ty].inner {
                for member in members {
                    if let Some(Binding::Location { location, .. }) = member.binding {
                        at.push(location);
                    }
                }
            }
        }
        at
    }

    #[test]
    fn a_vertex_shader_hands_over_what_the_fragments_read() {
        use wgpu::naga;
        let parse = |text: &str| {
            let module = naga::front::wgsl::parse_str(text)
                .unwrap_or_else(|e| panic!("{}", e.emit_to_string(text)));
            let caps = naga::valid::Capabilities::all();
            naga::valid::Validator::new(naga::valid::ValidationFlags::all(), caps)
                .validate(&module)
                .unwrap_or_else(|e| panic!("{e:?}\n{text}"));
            module
        };
        let pairs = [
            ["vs_main", "fs_main"],
            ["vs_main", "fs_primitive"],
            ["vs_main", "fs_unlit_opaque_untextured"],
            ["vs_primitive_static", "fs_primitive_static"],
            [
                "vs_unlit_opaque_untextured_static",
                "fs_unlit_opaque_untextured_static",
            ],
        ];
        for tier in [
            crate::RenderTier::WebGpuFull,
            crate::RenderTier::WebGl2Downlevel,
        ] {
            let source = crate::compose_pbr_wgsl(tier);
            let locations = |parts: Parts, streams, entries| {
                let [vertex, fragment] =
                    lit_text(&source, parts, streams, entries).map(|t| parse(&t));
                let given = handed(&vertex, true);
                assert_eq!(given, handed(&fragment, false), "{parts:?} {entries:?}");
                given
            };
            for entries in pairs {
                for streams in [Streams::NONE, Streams::ALL] {
                    locations(Parts::ALL, streams, entries);
                }
            }
            for bits in
                (0..80_u32).map(|i| i.wrapping_mul(0x9e37_79b9) >> (32 - Parts::NAMES.len()))
            {
                let streams = [Streams::NONE, Streams::COLOR, Streams::ALL][bits as usize % 3];
                locations(Parts(bits), Parts(bits).reads(streams), pairs[0]);
            }
            // Place, normal and material of a plain lit mesh, and coordinates for a picture alone.
            let plain = Parts::LIT.with(Parts::SUN);
            assert_eq!(locations(plain, Streams::NONE, pairs[0]), [0, 1, 6]);
            assert_eq!(locations(plain, Streams::COLOR, pairs[0]), [0, 1, 4, 6]);
            let picture = Parts::UNLIT.with(Parts::BASE_MAP);
            assert_eq!(locations(picture, Streams::NONE, pairs[0]), [3, 6]);
        }
    }

    #[test]
    fn unlit_batches_drop_everything_light_reads() {
        let parts = Parts::UNLIT
            .with(Parts::BASE_MAP)
            .with(Parts::NORMAL_MAP)
            .with(Parts::SHADOWS)
            .with(Parts::MASK)
            .settled();
        assert_eq!(parts, Parts::UNLIT.with(Parts::BASE_MAP).with(Parts::MASK));
        let mixed = Parts::UNLIT.with(Parts::LIT).with(Parts::SHADOWS);
        assert_eq!(mixed.settled(), mixed);
    }

    #[test]
    fn past_the_limit_the_smallest_ready_cover_is_used() {
        let mut ready = HashMap::new();
        let wanted = Parts::LIT.with(Parts::MASK);
        assert_eq!(choose(&ready, KIND, wanted), wanted);
        for bits in 0..MOST_VARIANTS as u32 {
            // None of these has both LIT and MASK.
            ready.insert((KIND, Parts(bits << 1)), ());
        }
        assert_eq!(choose(&ready, KIND, wanted), Parts::ALL);
        let big = wanted.with(Parts::LAYERS).with(Parts::POSE);
        let small = wanted.with(Parts::POSE);
        ready.insert((KIND, big), ());
        ready.insert((KIND, small), ());
        assert_eq!(choose(&ready, KIND, wanted), small);
        // One that mixes in another way does not cover it, and is not covered.
        for own in [Parts::GLASS, Parts::ADD, Parts::MULTIPLY] {
            ready.insert((KIND, wanted.with(own)), ());
            assert_eq!(choose(&ready, KIND, wanted), small);
            let more = wanted.with(own).with(Parts::BASE_MAP);
            assert_eq!(choose(&ready, KIND, more), Parts::ALL.with(own));
        }
        let other = LitKind {
            transparent: true,
            ..KIND
        };
        assert_eq!(choose(&ready, other, wanted), Parts::ALL);
        // Vertices of another kind can share none of these.
        let colored = LitKind {
            streams: Streams::COLOR,
            ..KIND
        };
        assert_eq!(choose(&ready, colored, wanted), wanted);
        ready.insert((KIND, wanted), ());
        assert_eq!(choose(&ready, KIND, wanted), wanted);
    }
}
