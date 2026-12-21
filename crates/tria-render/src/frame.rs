//! Compile a mutable scene and typed resources into owned draw records.
use crate::{Handle, Store, WorldExtractError};
use std::{collections::HashMap, sync::Arc};
use tria_geometry::{BoundsBvh, MeshBvh, MeshData, MeshHit, Ray};
use tria_math::{Mat4, Vec3};
use tria_scene::{NodeId, Scene};

/// Errors when validating scene and frame data.
#[derive(Clone, Debug, PartialEq)]
pub enum FrameError {
    /// Zero, oversized or inconsistent pixel data.
    InvalidTexture,
    /// Post-processing parameters out of range.
    InvalidEffect,
    /// Invalid camera matrix or eye.
    InvalidCamera,
    /// Invalid color or material factor.
    InvalidMaterial,
    /// Singular or non-affine instance transform.
    Transform(NodeId),
    /// Absent mesh or material for this visible node.
    StaleResource(NodeId),
    /// Scene traversal could not produce a consistent snapshot.
    Scene(WorldExtractError),
    /// Invalid attachment dimensions or allocation failure.
    Size,
    /// Invalid sun or ambient radiance.
    Lighting,
}
impl std::fmt::Display for FrameError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "invalid render input: {self:?}")
    }
}
impl std::error::Error for FrameError {}

/// UV edge handling per texture axis. Bilinear filtering addresses each texel separately.
#[derive(Clone, Copy, Debug, Default, Hash, PartialEq, Eq)]
pub enum AddressMode {
    /// Wrap at integral coordinates.
    #[default]
    Repeat,
    /// Reflect alternating tiles at their boundary.
    MirrorRepeat,
    /// Extend the closest edge texel.
    ClampToEdge,
}
impl AddressMode {
    fn coord(self, t: f32, n: u32) -> f32 {
        let t = match self {
            Self::Repeat => t.rem_euclid(1.),
            Self::MirrorRepeat => 1. - (t.rem_euclid(2.) - 1.).abs(),
            Self::ClampToEdge => t.clamp(0., 1.),
        };
        t * n as f32 - 0.5
    }
    fn index(self, i: i32, n: u32) -> usize {
        (match self {
            Self::Repeat => i.rem_euclid(n as i32),
            _ => i.clamp(0, n as i32 - 1),
        }) as usize
    }
}

/// Tightly packed, top-left origin sRGB8 base color with linear alpha.
#[derive(Debug)]
pub struct Texture {
    width: u32,
    height: u32,
    rgba: Vec<u8>,
    modes: [AddressMode; 2],
}
impl Texture {
    /// Validates layout and a maximum of 64 Mi pixels.
    pub fn new(width: u32, height: u32, rgba: Vec<u8>) -> Result<Self, FrameError> {
        let count = u64::from(width) * u64::from(height);
        if count == 0 || count > 64 * 1024 * 1024 || count * 4 != rgba.len() as u64 {
            return Err(FrameError::InvalidTexture);
        }
        Ok(Self {
            width,
            height,
            rgba,
            modes: [AddressMode::Repeat; 2],
        })
    }
    /// Configure independent horizontal and vertical wrapping.
    pub fn with_address_modes(mut self, u: AddressMode, v: AddressMode) -> Self {
        self.modes = [u, v];
        self
    }
    /// Return horizontal and vertical wrapping.
    pub fn address_modes(&self) -> [AddressMode; 2] {
        self.modes
    }
    /// Width in texels.
    pub fn width(&self) -> u32 {
        self.width
    }
    /// Height in texels.
    pub fn height(&self) -> u32 {
        self.height
    }
    /// Original sRGB bytes.
    pub fn rgba(&self) -> &[u8] {
        &self.rgba
    }
    /// Bilinear sampling. Interpolation occurs in linear space.
    pub fn sample(&self, uv: [f32; 2]) -> [f32; 4] {
        let x = self.modes[0].coord(uv[0], self.width);
        let y = self.modes[1].coord(uv[1], self.height);
        let mut out = [0.; 4];
        let fx = x - x.floor();
        let fy = y - y.floor();
        let lut = linear_lut();
        for (dx, wx) in [(0, 1. - fx), (1, fx)] {
            for (dy, wy) in [(0, 1. - fy), (1, fy)] {
                let u = self.modes[0].index(x.floor() as i32 + dx, self.width);
                let v = self.modes[1].index(y.floor() as i32 + dy, self.height);
                let offset = 4 * (v * self.width as usize + u);
                for (k, c) in out.iter_mut().enumerate() {
                    let value = self.rgba[offset + k];
                    *c += wx
                        * wy
                        * if k == 3 {
                            value as f32 / 255.
                        } else {
                            lut[value as usize]
                        }
                }
            }
        }
        out
    }
}
fn linear_lut() -> &'static [f32; 256] {
    static LUT: std::sync::OnceLock<[f32; 256]> = std::sync::OnceLock::new();
    LUT.get_or_init(|| {
        std::array::from_fn(|i| {
            let s = i as f32 / 255.;
            if s <= 0.04045 {
                s / 12.92
            } else {
                ((s + 0.055) / 1.055).powf(2.4)
            }
        })
    })
}
/// Linear metallic-roughness surface. Colors are straight-alpha.
#[derive(Debug, Clone)]
pub struct Material {
    /// Linear RGBA tint.
    pub base_color: [f32; 4],
    /// Metal contribution from zero to one.
    pub metallic: f32,
    /// Perceptual roughness from zero to one.
    pub roughness: f32,
    /// Additive linear RGB radiance.
    pub emissive: [f32; 3],
    /// Bypass lighting and tone mapping for flat, color-critical surfaces.
    pub unlit: bool,
    /// Optional sRGB color map.
    pub texture: Option<Arc<Texture>>,
    /// Discard fragments below this alpha. A cutoff overrides blending and
    /// surviving fragments are fully opaque, even for an unlit material.
    pub alpha_cutoff: Option<f32>,
    /// Enable sorted transparency even for an opaque tint.
    pub blend: bool,
}
impl Default for Material {
    fn default() -> Self {
        Self {
            base_color: [1.; 4],
            metallic: 0.,
            roughness: 0.55,
            emissive: [0.; 3],
            unlit: false,
            texture: None,
            alpha_cutoff: None,
            blend: false,
        }
    }
}
impl Material {
    /// True when draw order can change the final color.
    pub fn transparent(&self) -> bool {
        self.alpha_cutoff.is_none() && (self.blend || self.base_color[3] < 1.)
    }
    /// Validate factors before submitting a frame.
    pub fn validate(&self) -> Result<(), FrameError> {
        if !self
            .base_color
            .into_iter()
            .chain([self.metallic, self.roughness])
            .chain(self.alpha_cutoff)
            .all(|v| (0.0..=1.).contains(&v))
            || !radiance(self.emissive)
        {
            return Err(FrameError::InvalidMaterial);
        }
        Ok(())
    }
}
fn radiance(c: [f32; 3]) -> bool {
    c.iter().all(|v| v.is_finite() && *v >= 0.)
}
/// Directional light, with the direction pointing towards the source.
#[derive(Clone, Copy, Debug)]
pub struct Sun {
    /// World direction from surface to light.
    pub direction: Vec3,
    /// Linear RGB radiance.
    pub color: [f32; 3],
}
impl Default for Sun {
    fn default() -> Self {
        Self {
            direction: Vec3::new(-0.5, 0.8, 0.46).try_normalize().unwrap(),
            color: [4.5, 4.25, 3.9],
        }
    }
}
/// One indexed mesh instance. Data remains valid across later scene edits.
#[derive(Debug, Clone)]
pub struct Draw {
    /// Source node.
    pub node: NodeId,
    /// Shared immutable geometry.
    pub mesh: Arc<MeshData>,
    /// Shared immutable material.
    pub material: Arc<Material>,
    /// Object-to-world matrix. Use [`Draw::set_model`] to edit this and the
    /// derived normal matrix together.
    pub model: Mat4,
    /// Inverse-transpose for normals.
    pub normal: Mat4,
}
impl Draw {
    /// Construct an instance with validated normal transform.
    pub fn new(
        node: NodeId,
        mesh: Arc<MeshData>,
        material: Arc<Material>,
        model: Mat4,
    ) -> Result<Self, FrameError> {
        material.validate()?;
        let normal = model
            .inverse()
            .filter(|_| model.is_affine())
            .ok_or(FrameError::Transform(node))?
            .transpose();
        Ok(Self {
            node,
            mesh,
            material,
            model,
            normal,
        })
    }
    /// Atomically updates the model and its inverse transpose. Invalid
    /// transforms leave the original draw intact.
    pub fn set_model(&mut self, model: Mat4) -> Result<(), FrameError> {
        let normal = model
            .inverse()
            .filter(|_| model.is_affine())
            .ok_or(FrameError::Transform(self.node))?
            .transpose();
        self.model = model;
        self.normal = normal;
        Ok(())
    }
    fn center(&self) -> Vec3 {
        self.mesh
            .bounds()
            .and_then(|b| self.model.transform_point(b.center()))
            .unwrap_or(Vec3::ZERO)
    }
}
/// Nearest visible triangle in a frame.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Pick {
    /// Source node.
    pub node: NodeId,
    /// Draw index within this snapshot.
    pub draw: usize,
    /// Local triangle index.
    pub triangle: usize,
    /// World position of the hit.
    pub position: Vec3,
    /// Ray distance in world units.
    pub distance: f32,
    /// Interpolated texture coordinates.
    pub uv: [f32; 2],
}
/// Portable backend input, independent of the mutable stage.
#[derive(Clone, Debug)]
pub struct Frame {
    /// WebGPU projection times view.
    pub view_projection: Mat4,
    /// Camera world position.
    pub eye: Vec3,
    /// Linear background.
    pub clear: [f32; 4],
    /// Ambient light in linear RGB.
    pub ambient: [f32; 3],
    /// Directional light.
    pub sun: Sun,
    /// Opaque then transparent instances.
    pub draws: Vec<Draw>,
}
impl Frame {
    /// Empty frame with a warm key light and a cool ambient fill.
    pub fn new(view_projection: Mat4, eye: Vec3) -> Self {
        Self {
            view_projection,
            eye,
            clear: [0.006, 0.012, 0.025, 1.],
            ambient: [0.24, 0.275, 0.34],
            sun: Sun::default(),
            draws: vec![],
        }
    }
    /// Validate projection, lighting, material factors and world transforms.
    pub fn validate(&self) -> Result<(), FrameError> {
        if !self.eye.is_finite() || self.view_projection.inverse().is_none() {
            return Err(FrameError::InvalidCamera);
        }
        if !radiance(self.sun.color)
            || !radiance(self.ambient)
            || self.sun.direction.try_normalize().is_none()
            || !self.clear.iter().all(|v| (0.0..=1.).contains(v))
        {
            return Err(FrameError::Lighting);
        }
        for d in &self.draws {
            d.material.validate()?;
            if !d.model.is_affine() || d.model.inverse().map(Mat4::transpose) != Some(d.normal) {
                return Err(FrameError::Transform(d.node));
            }
        }
        Ok(())
    }
    /// Stable front-to-back opaque and back-to-front transparent order, measured from the eye.
    pub fn sort(&mut self) {
        let eye = self.eye;
        self.draws.sort_by(|a, b| {
            let ta = a.material.transparent();
            let tb = b.material.transparent();
            ta.cmp(&tb).then_with(|| {
                let cmp = (a.center() - eye)
                    .length_squared()
                    .total_cmp(&(b.center() - eye).length_squared());
                if ta { cmp.reverse() } else { cmp }
            })
        })
    }
    /// One-off nearest triangle query. Ignores alpha and accepts both
    /// windings. Equal distances prefer the earlier draw, then triangle.
    /// For repeated queries, build a [`FramePicker`] once using [`Self::picker`].
    #[must_use]
    pub fn pick(&self, ray: Ray) -> Option<Pick> {
        let mut best: Option<Pick> = None;
        for (index, draw) in self.draws.iter().enumerate() {
            if let Some(hit) = draw.mesh.intersect_world(ray, draw.model)
                && best.is_none_or(|current| hit.distance < current.distance)
            {
                best = Some(Pick::from_hit(draw.node, index, hit));
            }
        }
        best
    }

    /// Builds a reusable two-level spatial index for this snapshot.
    pub fn picker(&self) -> Result<FramePicker<'_>, FrameError> {
        FramePicker::new(self)
    }
}

impl Pick {
    fn from_hit(node: NodeId, draw: usize, hit: MeshHit) -> Self {
        Self {
            node,
            draw,
            triangle: hit.triangle,
            position: hit.position,
            distance: hit.distance,
            uv: hit.uv,
        }
    }
}

/// Allocation-free repeated geometry queries over an immutable frame.
///
/// The top-level BVH partitions world-space instance bounds. Each distinct
/// shared mesh has one object-space triangle BVH, even when referenced by
/// multiple draws. Borrowing the frame prevents stale indices after edits.
/// The picker sees only retained draws. Use [`Stage::extract`] with culling
/// disabled to include geometry outside the camera.
#[derive(Debug)]
pub struct FramePicker<'a> {
    frame: &'a Frame,
    instances: BoundsBvh,
    meshes: Vec<MeshBvh<'a>>,
    mesh_for_draw: Vec<usize>,
}

impl<'a> FramePicker<'a> {
    /// Checks the frame, builds shared triangle trees and indexes world bounds.
    /// Rejects models whose transformed bounds overflow.
    pub fn new(frame: &'a Frame) -> Result<Self, FrameError> {
        frame.validate()?;
        let mut shared = HashMap::new();
        let mut meshes = Vec::new();
        let mut mesh_for_draw = Vec::with_capacity(frame.draws.len());
        let mut bounds = Vec::with_capacity(frame.draws.len());
        for (index, draw) in frame.draws.iter().enumerate() {
            let tree = *shared.entry(Arc::as_ptr(&draw.mesh)).or_insert_with(|| {
                meshes.push(MeshBvh::new(&draw.mesh));
                meshes.len() - 1
            });
            mesh_for_draw.push(tree);
            if let Some(local) = draw.mesh.bounds() {
                let world = local
                    .transformed(draw.model)
                    .ok_or(FrameError::Transform(draw.node))?;
                bounds.push((index, world));
            }
        }
        Ok(Self {
            frame,
            instances: BoundsBvh::new(bounds),
            meshes,
            mesh_for_draw,
        })
    }

    /// Number of distinct shared mesh allocations indexed by this picker.
    #[must_use]
    pub fn mesh_count(&self) -> usize {
        self.meshes.len()
    }

    /// Nearest double-sided geometric hit, independent of material alpha.
    /// Ties are resolved identically to [`Frame::pick`].
    #[must_use]
    pub fn pick(&self, ray: Ray) -> Option<Pick> {
        let (_, hit) = self.instances.nearest(ray, |index| {
            let draw = &self.frame.draws[index];
            let mesh = &self.meshes[self.mesh_for_draw[index]];
            // Frame validation guarantees normal = transpose(inverse(model)).
            let hit = mesh.intersect_with_inverse(ray, draw.normal.transpose())?;
            Some((hit.distance, Pick::from_hit(draw.node, index, hit)))
        })?;
        Some(hit)
    }
}

type Binding = (Handle<MeshData>, Handle<Material>);
/// Authoring container with typed mesh/material ownership. Nodes can own multiple primitives.
#[derive(Default)]
pub struct Stage {
    /// Hierarchy and local transforms.
    pub scene: Scene,
    /// Geometry resources.
    pub meshes: Store<MeshData>,
    /// Material resources.
    pub materials: Store<Material>,
    /// Image resources. Materials retain their shared allocation.
    pub textures: Store<Texture>,
    bindings: HashMap<NodeId, Vec<Binding>>,
}
impl Stage {
    /// Wrap an existing hierarchy.
    pub fn new(scene: Scene) -> Self {
        Self {
            scene,
            ..Self::default()
        }
    }
    /// Attach one primitive. Invalid references do not change existing bindings.
    pub fn attach(
        &mut self,
        node: NodeId,
        mesh: Handle<MeshData>,
        material: Handle<Material>,
    ) -> Result<(), FrameError> {
        if self.scene.node(node).is_none()
            || self.meshes.get(mesh).is_none()
            || self.materials.get(material).is_none()
        {
            return Err(FrameError::StaleResource(node));
        }
        self.bindings
            .entry(node)
            .or_default()
            .push((mesh, material));
        Ok(())
    }
    /// Remove all draw bindings at this node.
    pub fn detach(&mut self, node: NodeId) {
        self.bindings.remove(&node);
    }
    /// Remove bindings whose source nodes have been deleted.
    pub fn prune(&mut self) {
        self.bindings
            .retain(|node, _| self.scene.node(*node).is_some())
    }
    /// Take a scene snapshot, cull bounds and sort draws.
    pub fn frame(&self, vp: Mat4, eye: Vec3) -> Result<Frame, FrameError> {
        self.extract(vp, eye, true)
    }
    /// Disable culling to retain off-camera shadow casters or perform full-scene queries.
    pub fn extract(&self, vp: Mat4, eye: Vec3, cull: bool) -> Result<Frame, FrameError> {
        let world = self
            .scene
            .world_nodes()
            .map_err(|source| FrameError::Scene(WorldExtractError::InvalidScene { source }))?;
        let mut frame = Frame::new(vp, eye);
        frame.validate()?;
        for n in world.iter().filter(|n| n.visible) {
            let Some(bindings) = self.bindings.get(&n.id) else {
                continue;
            };
            for &(mesh, mat) in bindings {
                let err = FrameError::StaleResource(n.id);
                let mesh = self.meshes.get(mesh).ok_or(err.clone())?;
                let mat = self.materials.get(mat).ok_or(err)?;
                if mesh.indices().is_empty() || cull && outside(mesh, vp.mul_mat4(n.world)) {
                    continue;
                }
                frame
                    .draws
                    .push(Draw::new(n.id, mesh.clone(), mat.clone(), n.world)?);
            }
        }
        frame.sort();
        Ok(frame)
    }
}
// Reject only when all eight corners violate the same homogeneous plane.
fn outside(mesh: &MeshData, m: Mat4) -> bool {
    let Some(b) = mesh.bounds() else { return true };
    let lo = b.min();
    let hi = b.max();
    let mut mask = 63u8;
    for x in [lo.x, hi.x] {
        for y in [lo.y, hi.y] {
            for z in [lo.z, hi.z] {
                let [a, b, c, w] = m.transform_vec4([x, y, z, 1.]);
                mask &= u8::from(a < -w)
                    | (u8::from(a > w) << 1)
                    | (u8::from(b < -w) << 2)
                    | (u8::from(b > w) << 3)
                    | (u8::from(c < 0.) << 4)
                    | (u8::from(c > w) << 5);
                if mask == 0 {
                    return false;
                }
            }
        }
    }
    true
}
