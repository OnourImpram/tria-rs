//! Bounded explicit native independent green coverage. The ordinary shader,
//! material rows, shadow passes and texture contracts are left intact.
use std::{
    collections::{HashMap, HashSet},
    sync::Arc,
};

#[cfg(not(target_arch = "wasm32"))]
use tria_geometry::Topology;
#[cfg(not(target_arch = "wasm32"))]
use tria_render::{ColorSpace, Frame, ShadingModel, TextureFilter};
use tria_render::{CpuOpacityMaskUv, Draw, Texture, TextureTransform};
use wgpu::{Device, Queue};

use crate::{
    GpuError, Stats, baked_lightmap,
    cache::Cache,
    pipeline::Pipelines,
    scene::MaterialTexKey,
    shader_compose::{RenderTier, compose_pbr_wgsl},
};

/// Independent decoded green opacity for the original native GPU frame draw.
/// The source Arc's wrap modes are retained; red, blue, alpha and its own UV
/// view metadata are ignored. Only nearest explicit level zero is admitted.
#[derive(Clone, Copy, Debug)]
pub struct GpuDrawOpacityMask<'a> {
    /// Original ordinal in Frame::draws before grouping or filtering.
    pub draw_index: usize,
    /// Borrowed decoded linear RGBA8 texture with a single stored level.
    pub source: &'a Arc<Texture>,
    /// Explicit primary or complementary sampling chart.
    pub uv: CpuOpacityMaskUv,
    /// Independent finite, bounded chart transform.
    pub transform: TextureTransform,
}

/// Rejected explicit opacity profile or an ordinary rendering error.
#[cfg(not(target_arch = "wasm32"))]
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuOpacityMaskError {
    /// Nonempty requests require the Full GPU tier.
    UnsupportedTier,
    /// Negotiated HDR/display format, samples, limits or frame profile unsupported.
    UnsupportedProfile,
    /// Request count or unique logical level-zero payload exceeds the bound.
    ResourceBudget,
    /// Requested ordinal absent or not visible in the ordinary color stream.
    InvalidDraw(usize),
    /// Multiple requests bind the same original draw.
    DuplicateDraw(usize),
    /// Requested complementary chart absent.
    MissingSecondaryUv(usize),
    /// Not a nearest decoded linear single stored-level source.
    UnsupportedSource(usize),
    /// Not an admitted static ordinary noncaster, unselected MASK triangle.
    UnsupportedSurface(usize),
    /// Nonfinite or out-of-bound chart arithmetic.
    InvalidTransform(usize),
    /// Ordinary validation, allocation or rendering error.
    Gpu(GpuError),
}

#[cfg(not(target_arch = "wasm32"))]
impl std::fmt::Display for GpuOpacityMaskError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedTier => f.write_str("native opacity masks require the Full tier"),
            Self::UnsupportedProfile => f.write_str("unsupported native opacity mask profile"),
            Self::ResourceBudget => f.write_str("native opacity mask resource budget exceeded"),
            Self::InvalidDraw(i) => write!(f, "absent or filtered opacity mask draw {i}"),
            Self::DuplicateDraw(i) => write!(f, "duplicate opacity mask for draw {i}"),
            Self::MissingSecondaryUv(i) => {
                write!(f, "opacity mask draw {i} has no complementary UV")
            }
            Self::UnsupportedSource(i) => {
                write!(f, "unsupported opacity mask texture for draw {i}")
            }
            Self::UnsupportedSurface(i) => {
                write!(f, "unsupported opacity mask surface for draw {i}")
            }
            Self::InvalidTransform(i) => write!(f, "invalid opacity mask transform for draw {i}"),
            Self::Gpu(e) => write!(f, "native opacity mask rendering: {e}"),
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl std::error::Error for GpuOpacityMaskError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl From<GpuError> for GpuOpacityMaskError {
    fn from(e: GpuError) -> Self {
        Self::Gpu(e)
    }
}

#[cfg(not(target_arch = "wasm32"))]
fn bounded_uv(request: GpuDrawOpacityMask<'_>, draw: &Draw) -> bool {
    const MAX: f64 = 65536.0;
    let t = request.transform;
    if !t.rotation.is_finite() || !t.scale.iter().chain(&t.offset).all(|v| v.is_finite()) {
        return false;
    }
    let mut max = [0.0_f64; 2];
    let mut observe = |uv: [f32; 2]| {
        for (a, b) in max.iter_mut().zip(uv) {
            if !b.is_finite() {
                *a = f64::INFINITY;
            } else {
                *a = a.max(f64::from(b).abs());
            }
        }
    };
    match request.uv {
        CpuOpacityMaskUv::Primary => draw.mesh.vertices().iter().for_each(|v| observe(v.uv)),
        CpuOpacityMaskUv::Complementary => {
            let Some(uvs) = draw.mesh.secondary_sampling_uv() else {
                return false;
            };
            uvs.iter().copied().for_each(observe);
        }
    }
    let scale = t.scale.map(|v| f64::from(v).abs());
    let offset = t.offset.map(|v| f64::from(v).abs());
    max.iter().all(|&v| v <= MAX)
        && max[0] * scale[0] + max[1] * scale[1] + offset[0].max(offset[1]) <= MAX
}

#[derive(Clone, Copy)]
struct Record {
    index: u32,
    request: usize,
    textures: MaterialTexKey,
}

/// A frame-local original-draw sidecar. Never part of a material memo key or
/// the baked plan that suppresses ordinary per-draw MASK/tangent proofs.
pub(crate) struct RecordMap<'a> {
    requests: Vec<GpuDrawOpacityMask<'a>>,
    by_draw: HashMap<usize, usize>,
    records: Vec<Record>,
    #[cfg(not(target_arch = "wasm32"))]
    clearcoat: bool,
    #[cfg(not(target_arch = "wasm32"))]
    anisotropy: bool,
    #[cfg(not(target_arch = "wasm32"))]
    specular: Option<Vec<crate::specular_maps::GpuDrawSpecularMaps<'a>>>,
    #[cfg(not(target_arch = "wasm32"))]
    sheen: Option<Vec<crate::sheen_maps::GpuDrawSheenMaps<'a>>>,
    #[cfg(not(target_arch = "wasm32"))]
    diffuse_roughness: Option<Vec<crate::diffuse_roughness::GpuDrawDiffuseRoughness<'a>>>,
    #[cfg(not(target_arch = "wasm32"))]
    ibl_occlusion: Option<Vec<usize>>,
    #[cfg(not(target_arch = "wasm32"))]
    flat_shading: Option<Vec<usize>>,
    #[cfg(not(target_arch = "wasm32"))]
    view_depth_fog: Option<Vec<crate::view_depth_fog::GpuDrawViewDepthFog>>,
    #[cfg(not(target_arch = "wasm32"))]
    world_clip: Option<Vec<crate::world_clip::GpuDrawClipVolume<'a>>>,
    #[cfg(not(target_arch = "wasm32"))]
    displacement: Option<Vec<crate::vertex_displacement::GpuDrawDisplacementMap<'a>>>,
}

impl<'a> RecordMap<'a> {
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn admit(
        frame: &Frame,
        requests: &[GpuDrawOpacityMask<'a>],
        device: &Device,
    ) -> Result<Self, GpuOpacityMaskError> {
        use GpuOpacityMaskError as E;
        const MAX_BINDINGS: usize = 256;
        const MAX_SOURCE_BYTES: u64 = 64 * 1024 * 1024;
        if requests.len() > MAX_BINDINGS {
            return Err(E::ResourceBudget);
        }
        let mut by_draw = HashMap::with_capacity(requests.len());
        let mut sources = HashSet::new();
        let mut bytes = 0_u64;
        for (i, request) in requests.iter().enumerate() {
            let index = request.draw_index;
            let draw = frame
                .draws
                .get(index)
                .filter(|d| {
                    d.layer_mask & frame.layer_mask != 0
                        && !d.mesh.indices().is_empty()
                        && !d.material.fully_masked()
                })
                .ok_or(E::InvalidDraw(index))?;
            if by_draw.insert(draw as *const Draw as usize, i).is_some() {
                return Err(E::DuplicateDraw(index));
            }
            let m = &draw.material;
            if draw.mesh.topology() != Topology::TriangleList
                || !matches!(
                    m.effective_shading_model(),
                    ShadingModel::Standard | ShadingModel::Unlit
                )
                || m.alpha_cutoff.is_none()
                || m.blend
                || m.transmission != 0.0
                || draw.selected
                || draw.shadows.cast
                || draw.skin_index.is_some()
                || draw.mesh.joints().is_some()
                || draw.mesh.weights().is_some()
                || !draw.morph_weights.is_empty()
                || !draw.mesh.morph_targets().is_empty()
            {
                return Err(E::UnsupportedSurface(index));
            }
            if request.source.color_space() != ColorSpace::Linear
                || request.source.filter() != TextureFilter::Nearest
                || request.source.mip_levels() != 1
                || request.source.compressed_data().is_some()
            {
                return Err(E::UnsupportedSource(index));
            }
            if request.uv == CpuOpacityMaskUv::Complementary
                && draw.mesh.secondary_sampling_uv().is_none()
            {
                return Err(E::MissingSecondaryUv(index));
            }
            if !bounded_uv(*request, draw) {
                return Err(E::InvalidTransform(index));
            }
            crate::gpu::check_extent(device, request.source.width(), request.source.height())?;
            if sources.insert(Arc::as_ptr(request.source) as usize) {
                bytes = u64::from(request.source.width())
                    .checked_mul(u64::from(request.source.height()))
                    .and_then(|n| n.checked_mul(4))
                    .and_then(|n| bytes.checked_add(n))
                    .ok_or(E::ResourceBudget)?;
                if bytes > MAX_SOURCE_BYTES {
                    return Err(E::ResourceBudget);
                }
            }
        }
        Ok(Self {
            requests: requests.to_vec(),
            by_draw,
            records: Vec::with_capacity(requests.len()),
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        })
    }

    // The packed clearcoat profile shares only the immutable original-draw
    // linkage and private chart binding layout, not opacity admission or shader.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_clearcoat(
        requests: Vec<GpuDrawOpacityMask<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests,
            by_draw,
            records,
            clearcoat: true,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_clearcoat(&self) -> bool {
        self.clearcoat
    }

    // The native anisotropy admission shares only immutable chart linkage.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_anisotropy(
        requests: Vec<GpuDrawOpacityMask<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests,
            by_draw,
            records,
            clearcoat: false,
            anisotropy: true,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_anisotropy(&self) -> bool {
        self.anisotropy
    }

    /// Independent two-slot specular map admission shares only original
    /// immutable draw linkage, never the opacity or clearcoat chart payload.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_specular(
        requests: Vec<crate::specular_maps::GpuDrawSpecularMaps<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: Some(requests),
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_specular(&self) -> bool {
        self.specular.is_some()
    }

    /// Independent two-slot sheen maps share original immutable draw linkage,
    /// never another optical material payload.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_sheen(
        requests: Vec<crate::sheen_maps::GpuDrawSheenMaps<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: Some(requests),
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_sheen(&self) -> bool {
        self.sheen.is_some()
    }

    // Explicit independent scalar/optional chart uses original immutable
    // draw linkage but never shares the opacity, clearcoat or specular payload.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_diffuse_roughness(
        requests: Vec<crate::diffuse_roughness::GpuDrawDiffuseRoughness<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: Some(requests),
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_diffuse_roughness(&self) -> bool {
        self.diffuse_roughness.is_some()
    }

    // This variant reuses only the original packed record observer. Its
    // selected pipeline binds the already-resident ordinary material AO.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_ibl_occlusion(requests: Vec<usize>, by_draw: HashMap<usize, usize>) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: Some(requests),
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_ibl_occlusion(&self) -> bool {
        self.ibl_occlusion.is_some()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn ibl_selection(&self) -> crate::ibl_occlusion::Selection {
        crate::ibl_occlusion::Selection::new(self.records.iter().map(|r| r.index))
    }

    // Flat shading reuses the original packed observer, with no chart payload or private binding.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_flat_shading(requests: Vec<usize>, by_draw: HashMap<usize, usize>) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: Some(requests),
            view_depth_fog: None,
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_flat_shading(&self) -> bool {
        self.flat_shading.is_some()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn flat_selection(&self) -> crate::flat_shading::Selection {
        crate::flat_shading::Selection::new(self.records.iter().map(|r| r.index))
    }

    // View-depth fog shares only original packed-draw linkage, with no texture source.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_view_depth_fog(
        requests: Vec<crate::view_depth_fog::GpuDrawViewDepthFog>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: Some(requests),
            world_clip: None,
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_view_depth_fog(&self) -> bool {
        self.view_depth_fog.is_some()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn view_depth_fog_bindings(
        &self,
        device: &Device,
        pipeline: &baked_lightmap::Pipeline,
        cache: &Cache,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        let requests = self.view_depth_fog.as_ref().ok_or(GpuError::InvalidFrame(
            "missing prepared view-depth fog requests",
        ))?;
        Ok(baked_lightmap::FrameBindings::from_uniform_records(
            device,
            pipeline,
            cache,
            self.records.iter().map(|r| {
                (
                    r.index,
                    r.textures,
                    crate::view_depth_fog::uniform(requests[r.request]),
                )
            }),
        ))
    }

    // World clip shares only original packed-draw linkage, with no added texture source.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_world_clip(
        requests: Vec<crate::world_clip::GpuDrawClipVolume<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: Some(requests),
            displacement: None,
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_world_clip(&self) -> bool {
        self.world_clip.is_some()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn world_clip_bindings(
        &self,
        device: &Device,
        pipeline: &baked_lightmap::Pipeline,
        cache: &Cache,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        let requests = self.world_clip.as_ref().ok_or(GpuError::InvalidFrame(
            "missing prepared world clip requests",
        ))?;
        Ok(baked_lightmap::FrameBindings::from_world_clip_records(
            device,
            pipeline,
            cache,
            self.records.iter().map(|r| {
                (
                    r.index,
                    r.textures,
                    crate::world_clip::uniform(requests[r.request]),
                )
            }),
        ))
    }

    // Vertex displacement shares the original packed observer and one-chart
    // resource binding, never an existing fragment profile's request payload.
    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn for_displacement(
        requests: Vec<crate::vertex_displacement::GpuDrawDisplacementMap<'a>>,
        by_draw: HashMap<usize, usize>,
    ) -> Self {
        let records = Vec::with_capacity(requests.len());
        Self {
            requests: Vec::new(),
            by_draw,
            records,
            clearcoat: false,
            anisotropy: false,
            specular: None,
            sheen: None,
            diffuse_roughness: None,
            ibl_occlusion: None,
            flat_shading: None,
            view_depth_fog: None,
            world_clip: None,
            displacement: Some(requests),
        }
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn is_displacement(&self) -> bool {
        self.displacement.is_some()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn displacement_bindings(
        &self,
        device: &Device,
        queue: &Queue,
        pipeline: &baked_lightmap::Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        let requests = self.displacement.as_ref().ok_or(GpuError::InvalidFrame(
            "missing prepared displacement requests",
        ))?;
        baked_lightmap::FrameBindings::from_chart_records(
            device,
            queue,
            pipeline,
            cache,
            stats,
            self.records.iter().map(|r| {
                let q = requests[r.request];
                (
                    r.index,
                    r.textures,
                    q.source,
                    crate::vertex_displacement::uniform(q),
                )
            }),
        )
    }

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
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.displacement {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request].draw_index)
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.world_clip {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request].draw_index)
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.view_depth_fog {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request].draw_index)
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.flat_shading {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request])
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.ibl_occlusion {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request])
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.diffuse_roughness {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request].draw_index)
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.sheen {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request].draw_index)
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        #[cfg(not(target_arch = "wasm32"))]
        if let Some(requests) = &self.specular {
            return self.records.len() == requests.len()
                && self.records.windows(2).all(|w| w[0].index < w[1].index)
                && self.records.iter().all(|r| r.request < requests.len())
                && self
                    .records
                    .iter()
                    .map(|r| requests[r.request].draw_index)
                    .collect::<HashSet<_>>()
                    .len()
                    == requests.len();
        }
        self.records.len() == self.requests.len()
            && self.records.windows(2).all(|w| w[0].index < w[1].index)
            && self
                .records
                .iter()
                .map(|r| self.requests[r.request].draw_index)
                .collect::<HashSet<_>>()
                .len()
                == self.requests.len()
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn specular_bindings(
        &self,
        device: &Device,
        queue: &Queue,
        pipeline: &baked_lightmap::Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        let requests = self.specular.as_ref().ok_or(GpuError::InvalidFrame(
            "missing prepared specular map requests",
        ))?;
        baked_lightmap::FrameBindings::from_dual_chart_records(
            device,
            queue,
            pipeline,
            cache,
            stats,
            self.records.iter().map(|r| {
                let binding = requests[r.request];
                baked_lightmap::DualChartRecord {
                    record: r.index,
                    textures: r.textures,
                    sources: [
                        binding.intensity.map(|m| m.source),
                        binding.color.map(|m| m.source),
                    ],
                    uniform: crate::specular_maps::uniform(binding),
                }
            }),
        )
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn sheen_bindings(
        &self,
        device: &Device,
        queue: &Queue,
        pipeline: &baked_lightmap::Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        let requests = self.sheen.as_ref().ok_or(GpuError::InvalidFrame(
            "missing prepared sheen map requests",
        ))?;
        baked_lightmap::FrameBindings::from_dual_chart_records(
            device,
            queue,
            pipeline,
            cache,
            stats,
            self.records.iter().map(|r| {
                let binding = requests[r.request];
                baked_lightmap::DualChartRecord {
                    record: r.index,
                    textures: r.textures,
                    sources: [
                        binding.roughness.map(|m| m.source),
                        binding.color.map(|m| m.source),
                    ],
                    uniform: crate::sheen_maps::uniform(binding),
                }
            }),
        )
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub(crate) fn diffuse_roughness_bindings(
        &self,
        device: &Device,
        queue: &Queue,
        pipeline: &baked_lightmap::Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        let requests = self
            .diffuse_roughness
            .as_ref()
            .ok_or(GpuError::InvalidFrame(
                "missing prepared diffuse roughness requests",
            ))?;
        baked_lightmap::FrameBindings::from_optional_chart_records(
            device,
            queue,
            pipeline,
            cache,
            stats,
            self.records.iter().map(|r| {
                let request = requests[r.request];
                baked_lightmap::OptionalChartRecord {
                    record: r.index,
                    textures: r.textures,
                    source: request.map.map(|map| map.source),
                    uniform: crate::diffuse_roughness::uniform(request),
                }
            }),
        )
    }

    pub(crate) fn bindings(
        &self,
        device: &Device,
        queue: &Queue,
        pipeline: &baked_lightmap::Pipeline,
        cache: &mut Cache,
        stats: &mut Stats,
    ) -> Result<baked_lightmap::FrameBindings, GpuError> {
        baked_lightmap::FrameBindings::from_chart_records(
            device,
            queue,
            pipeline,
            cache,
            stats,
            self.records.iter().map(|r| {
                let binding = self.requests[r.request];
                let (sin, cos) = binding.transform.rotation.sin_cos();
                let t = binding.transform;
                (
                    r.index,
                    r.textures,
                    binding.source,
                    [
                        t.offset[0],
                        t.offset[1],
                        t.scale[0],
                        t.scale[1],
                        sin,
                        cos,
                        0.0,
                        if binding.uv == CpuOpacityMaskUv::Complementary {
                            1.0
                        } else {
                            0.0
                        },
                    ],
                )
            }),
        )
    }
}

fn compose() -> String {
    let mut source = compose_pbr_wgsl(RenderTier::WebGpuFull).into_owned();
    let signature = "fn fs_main(p: VertexOut, @builtin(front_facing) front_facing: bool)";
    let cutoff = "        if (mask_alpha < cutoff) {";
    assert_eq!(
        source.matches(signature).count(),
        1,
        "opacity shader entry seam changed"
    );
    assert_eq!(
        source.matches(cutoff).count(),
        1,
        "opacity shader cutoff seam changed"
    );
    source = source.replacen(
        signature,
        "fn fs_opacity_mask(p: VertexOut, @builtin(front_facing) front_facing: bool)",
        1,
    );
    source = source.replacen(cutoff,
        "        let green = independent_opacity_green(p.uv);\n        if (green < 0.0 || mask_alpha * green < cutoff) {", 1);
    source.push_str(include_str!("../shaders/opacity_map.wgsl"));
    source
}

pub(crate) fn pipeline(
    device: &Device,
    pipe: &Pipelines,
    samples: u32,
) -> baked_lightmap::Pipeline {
    baked_lightmap::Pipeline::new_variant(
        device,
        pipe,
        samples,
        compose(),
        "fs_opacity_mask",
        [
            "Tria independent opacity textures",
            "Tria native opacity pipeline layout",
            "Tria native opacity shader",
            "Tria opaque independent opacity mask",
        ],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r77_opacity_shader_private_binding_scope() {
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
            .filter_map(|(h, v)| {
                let b = v.binding.as_ref()?;
                (b.group == 2 && b.binding >= 10).then_some((h, b.binding))
            })
            .collect();
        let mut ids: Vec<_> = private.iter().map(|(_, id)| *id).collect();
        ids.sort_unstable();
        assert_eq!(ids, [10, 11, 12]);
        for (i, ep) in module.entry_points.iter().enumerate() {
            for &(h, _) in &private {
                assert_eq!(
                    !info.get_entry_point(i)[h].is_empty(),
                    ep.name == "fs_opacity_mask"
                );
            }
        }
        assert!(source.contains("mask_alpha * green < cutoff"));
    }
}
