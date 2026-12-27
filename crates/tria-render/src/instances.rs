//! Many copies of one mesh under one scene node.
//!
//! A thousand trees as a thousand nodes cost a walk through the hierarchy, a visibility test,
//! a sort and a matrix inversion each, every frame. [`Stage::set_node_instances`] gives one node
//! a list of placements instead: every primitive of the node is drawn once for each of them.
//! [`Stage::extract_instanced`] hands the list to the GPU renderer as it is. Every other way
//! into a frame writes the copies out as ordinary draws, so the CPU renderer, picking and
//! exports see what a node for each copy would give.
use std::borrow::Cow;
use std::sync::{
    Arc, OnceLock,
    atomic::{AtomicU64, Ordering},
};

use tria_geometry::{Aabb, MeshData, Topology};
use tria_math::{Mat4, Quat, Vec3};
use tria_scene::Transform;

#[cfg(doc)]
use crate::Stage;
use crate::still::StillNodes;
use crate::{Draw, Frame, FrameError, Material, ShadingModel, culling::WorldBounds};

/// Largest value of a placement, so that no product of two of them overflows.
const LARGEST: f32 = 1e18;

/// Why [`InstanceSet`] did not take its data.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InstanceError {
    /// The number of values is no multiple of the values of one instance.
    Length {
        /// Number of values passed.
        values: usize,
        /// Values that one instance takes.
        each: usize,
    },
    /// There is not exactly one color for every instance.
    Colors {
        /// Number of colors passed.
        colors: usize,
        /// Number of instances.
        instances: usize,
    },
    /// A value of this instance is not finite or too large, its rotation is zero, its matrix
    /// is not affine, or its color is not between 0 and 1.
    Value {
        /// Index of the instance.
        instance: usize,
    },
}

impl std::fmt::Display for InstanceError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Length { values, each } => write!(
                f,
                "{values} values are no multiple of the {each} that one instance takes"
            ),
            Self::Colors { colors, instances } => {
                write!(f, "{colors} colors for {instances} instances")
            }
            Self::Value { instance } => write!(
                f,
                "instance {instance} has a value that is not finite or too large, a zero \
                 rotation, a matrix that is not affine or a color outside 0 to 1"
            ),
        }
    }
}

impl std::error::Error for InstanceError {}

/// Placement of one copy, ready for the renderer.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct InstancePose {
    /// Instance-to-node matrix. All of its axes are zero for a copy that is scaled to nothing.
    pub model: Mat4,
    /// Columns that carry normals.
    pub normal: [[f32; 3]; 3],
}

impl InstancePose {
    fn hidden(translation: [f32; 3]) -> Self {
        let mut model = Mat4 {
            elements: [0.0; 16],
        };
        model.elements[12..15].copy_from_slice(&translation);
        model.elements[15] = 1.0;
        Self {
            model,
            normal: [[0.0; 3]; 3],
        }
    }

    fn from_transform(v: &[f32; 10]) -> Option<Self> {
        if !v.iter().all(|value| value.abs() <= LARGEST) {
            return None;
        }
        let [tx, ty, tz, x, y, z, w, sx, sy, sz] = *v;
        let q = Quat::new(w, x, y, z).try_normalize()?;
        let r = Mat4::from_quat(q)?.elements;
        let inverse = [sx, sy, sz].map(f32::recip);
        if !inverse.iter().all(|v| v.is_finite()) {
            return Some(Self::hidden([tx, ty, tz]));
        }
        let column = |i: usize, s: f32| [r[i] * s, r[i + 1] * s, r[i + 2] * s];
        let [a, b, c] = [column(0, sx), column(4, sy), column(8, sz)];
        Some(Self {
            model: Mat4 {
                elements: [
                    a[0], a[1], a[2], 0.0, b[0], b[1], b[2], 0.0, c[0], c[1], c[2], 0.0, tx, ty,
                    tz, 1.0,
                ],
            },
            normal: [
                column(0, inverse[0]),
                column(4, inverse[1]),
                column(8, inverse[2]),
            ],
        })
    }

    fn from_matrix(elements: &[f32; 16]) -> Option<Self> {
        let model = Mat4 {
            elements: *elements,
        };
        if !model.is_affine() || !elements.iter().all(|value| value.abs() <= LARGEST) {
            return None;
        }
        let Some(normal) = model.inverse_transpose_affine() else {
            let [.., x, y, z, _] = *elements;
            return Some(Self::hidden([x, y, z]));
        };
        let n = normal.elements;
        Some(Self {
            model,
            normal: [[n[0], n[1], n[2]], [n[4], n[5], n[6]], [n[8], n[9], n[10]]],
        })
    }

    /// Position, rotation and scale that give the same matrix, for formats that store those.
    /// `None` for a sheared copy.
    #[must_use]
    pub fn transform(&self) -> Option<Transform> {
        let e = self.model.elements;
        if self.normal == [[0.0; 3]; 3] {
            let place = Vec3::new(e[12], e[13], e[14]);
            return Some(Transform::new(place, Quat::default(), Vec3::ZERO));
        }
        let transform = Transform::from_matrix(self.model)?;
        let back = transform.matrix()?.elements;
        let size = e[..12].iter().fold(0.0_f32, |most, v| most.max(v.abs()));
        let close = |(a, b): (&f32, &f32)| (a - b).abs() <= size * 1e-4;
        e[..12].iter().zip(&back).all(close).then_some(transform)
    }

    pub(crate) fn mirrored(&self) -> bool {
        determinant(&self.model) < 0.0
    }
}

fn next_revision() -> u64 {
    static NEXT: AtomicU64 = AtomicU64::new(1);
    NEXT.fetch_add(1, Ordering::Relaxed)
}

fn determinant(m: &Mat4) -> f32 {
    let e = m.elements;
    let column = |i: usize| Vec3::new(e[i], e[i + 1], e[i + 2]);
    column(0).cross(column(4)).dot(column(8))
}

/// Placements, and colors if wanted, of the copies of a node's primitives.
///
/// Positions, rotations and sizes are in the space of the node, which still moves, hides and
/// shades all copies at once.
#[derive(Clone, Debug, Default)]
pub struct InstanceSet {
    poses: Vec<InstancePose>,
    colors: Option<Vec<[f32; 3]>>,
    mirrored: bool,
    revision: u64,
    /// Box around all copies of the last box asked for.
    bounds: OnceLock<(Aabb, Option<Aabb>)>,
}

impl InstanceSet {
    /// Takes ten values for each copy: position XYZ, rotation quaternion XYZW and scale XYZ.
    /// Rotations need not have unit length.
    ///
    /// ```
    /// # use tria_render::InstanceSet;
    /// let row: Vec<f32> = (0..100)
    ///     .flat_map(|i| [i as f32 * 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0])
    ///     .collect();
    /// assert_eq!(InstanceSet::from_transforms(&row)?.len(), 100);
    /// # Ok::<(), tria_render::InstanceError>(())
    /// ```
    pub fn from_transforms(values: &[f32]) -> Result<Self, InstanceError> {
        let mut set = Self::default();
        set.set_transforms(values)?;
        Ok(set)
    }

    /// Takes a column-major affine 4×4 matrix for each copy.
    pub fn from_matrices(values: &[f32]) -> Result<Self, InstanceError> {
        let mut set = Self::default();
        set.set_matrices(values)?;
        Ok(set)
    }

    /// Copies whose placements are known to be sound.
    pub(crate) fn from_poses(poses: Vec<InstancePose>) -> Self {
        Self {
            mirrored: poses.iter().any(InstancePose::mirrored),
            poses,
            revision: next_revision(),
            ..Self::default()
        }
    }

    /// Moves the copies, see [`Self::from_transforms`], without new memory while their number
    /// stays the same. Colors stay as well, and go if the number changes. After an error the
    /// set is as before.
    pub fn set_transforms(&mut self, values: &[f32]) -> Result<(), InstanceError> {
        self.replace::<10>(values, InstancePose::from_transform)
    }

    /// Moves the copies like [`Self::set_transforms`], by matrices as in [`Self::from_matrices`].
    pub fn set_matrices(&mut self, values: &[f32]) -> Result<(), InstanceError> {
        self.replace::<16>(values, InstancePose::from_matrix)
    }

    fn replace<const N: usize>(
        &mut self,
        values: &[f32],
        pose: impl Fn(&[f32; N]) -> Option<InstancePose>,
    ) -> Result<(), InstanceError> {
        let (all, rest) = values.as_chunks::<N>();
        if !rest.is_empty() {
            return Err(InstanceError::Length {
                values: values.len(),
                each: N,
            });
        }
        // Every rejection is found before the first write.
        if let Some(instance) = all.iter().position(|v| {
            let whole = v.iter().all(|value| value.abs() <= LARGEST);
            !whole
                || (N == 10 && Quat::new(v[6], v[3], v[4], v[5]).try_normalize().is_none())
                || (N == 16 && [v[3], v[7], v[11], v[N - 1]] != [0.0, 0.0, 0.0, 1.0])
        }) {
            return Err(InstanceError::Value { instance });
        }
        if self.poses.len() != all.len() {
            self.colors = None;
        }
        self.poses.clear();
        self.poses.reserve_exact(all.len());
        self.mirrored = false;
        for v in all {
            let pose = pose(v).unwrap_or_else(|| InstancePose::hidden([0.0; 3]));
            self.mirrored |= pose.mirrored();
            self.poses.push(pose);
        }
        self.bounds = OnceLock::new();
        self.revision = next_revision();
        Ok(())
    }

    /// Process-unique number of this content. It changes with everything that is set, so a
    /// renderer can compare it instead of the copies. Clones have the same content and number.
    #[must_use]
    pub const fn revision(&self) -> u64 {
        self.revision
    }

    /// Gives every copy a linear RGB color from 0 to 1 that multiplies the base color of its material, or
    /// takes the colors away with `None`.
    pub fn set_colors(&mut self, colors: Option<&[[f32; 3]]>) -> Result<(), InstanceError> {
        let Some(colors) = colors else {
            self.colors = None;
            self.revision = next_revision();
            return Ok(());
        };
        if colors.len() != self.poses.len() {
            return Err(InstanceError::Colors {
                colors: colors.len(),
                instances: self.poses.len(),
            });
        }
        let valid = |c: &[f32; 3]| c.iter().all(|v| (0.0..=1.0).contains(v));
        if let Some(instance) = colors.iter().position(|c| !valid(c)) {
            return Err(InstanceError::Value { instance });
        }
        self.colors = Some(colors.to_vec());
        self.revision = next_revision();
        Ok(())
    }

    /// Number of copies.
    #[must_use]
    pub const fn len(&self) -> usize {
        self.poses.len()
    }

    /// No copies, so nothing is drawn.
    #[must_use]
    pub const fn is_empty(&self) -> bool {
        self.poses.is_empty()
    }

    /// Placements in the order given.
    #[must_use]
    pub fn poses(&self) -> &[InstancePose] {
        &self.poses
    }

    /// Colors in the order given.
    #[must_use]
    pub fn colors(&self) -> Option<&[[f32; 3]]> {
        self.colors.as_deref()
    }

    /// Box around all copies of something with the box `local`.
    #[must_use]
    pub fn bounds(&self, local: Aabb) -> Option<Aabb> {
        let &(known, bounds) = self.bounds.get_or_init(|| (local, self.measure(local)));
        if known == local {
            bounds
        } else {
            self.measure(local)
        }
    }

    fn measure(&self, local: Aabb) -> Option<Aabb> {
        let (c, h) = (local.center(), local.half_extents());
        let mut low = [f32::INFINITY; 3];
        let mut high = [f32::NEG_INFINITY; 3];
        for pose in &self.poses {
            let e = &pose.model.elements;
            for i in 0..3 {
                let center = e[i] * c.x + e[i + 4] * c.y + e[i + 8] * c.z + e[i + 12];
                let reach = e[i].abs() * h.x + e[i + 4].abs() * h.y + e[i + 8].abs() * h.z;
                low[i] = low[i].min(center - reach);
                high[i] = high[i].max(center + reach);
            }
        }
        let [low, high] = [low, high].map(|[x, y, z]| Vec3::new(x, y, z));
        Aabb::new(low, high)
    }
}

/// One primitive of a node with [instances](InstanceSet), for the GPU renderer.
///
/// It means the same as [`Self::draws`] and is only made where the copies need no order among
/// each other: opaque triangles without a skin, morph targets, an outline or a custom shader.
#[derive(Clone, Debug)]
pub struct InstanceBatch {
    /// The primitive placed by its node alone.
    pub draw: Draw,
    /// Placements in the space of the node.
    pub instances: Arc<InstanceSet>,
    /// Set where the copies are nodes of their own.
    pub(crate) still: Option<StillNodes>,
}

impl InstanceBatch {
    /// Copies of one draw.
    #[must_use]
    pub const fn new(draw: Draw, instances: Arc<InstanceSet>) -> Self {
        Self {
            draw,
            instances,
            still: None,
        }
    }

    /// Whether the batch is only here so that a renderer keeps the place of its rows: the camera
    /// sees nothing of it in this frame, and it casts no shadow into view.
    #[must_use]
    pub fn is_hidden(&self) -> bool {
        self.still.as_ref().is_some_and(|still| still.hidden)
    }

    pub(crate) const fn set_hidden(&mut self, hidden: bool) {
        if let Some(still) = &mut self.still {
            still.hidden = hidden;
        }
    }

    /// Whether the copies are nodes that stand still. Such a batch is in every frame, seen or
    /// [not](Self::is_hidden), until one of them changes.
    #[must_use]
    pub const fn is_still(&self) -> bool {
        self.still.is_some()
    }

    /// For nodes that stand still, how many draws there can be beside their copies while these
    /// last, whatever the camera sees. A renderer that leaves that much room in a table does not
    /// have to move their rows when it turns.
    #[must_use]
    pub fn draws_beside(&self) -> usize {
        self.still.as_ref().map_or(0, |still| still.beside as usize)
    }

    /// Whether copies of these parts need no order.
    pub(crate) fn kind_fits(mesh: &MeshData, material: &Material) -> bool {
        mesh.topology() == Topology::TriangleList
            && !material.transparent()
            && !matches!(
                material.effective_shading_model(),
                ShadingModel::CustomShader(_)
            )
    }

    /// Ten vectors for each copy: the columns of its matrix, the three columns that carry
    /// normals with its color behind them, and `tail`. The color ends in 2, and in 1 without one.
    ///
    /// Plain loops over numbers: this runs for every copy that moves in every frame.
    #[must_use]
    pub fn rows(&self, tail: [[f32; 4]; 2]) -> Vec<[f32; 4]> {
        let column = |m: &Mat4, k: usize| {
            let e = &m.elements;
            [e[4 * k], e[4 * k + 1], e[4 * k + 2], e[4 * k + 3]]
        };
        let (model, normal) = (self.draw.model, self.draw.normal);
        let still = model == Mat4::IDENTITY && normal == Mat4::IDENTITY;
        let [a, b, c] = [0, 1, 2].map(|k| column(&normal, k));
        let colors = self.instances.colors();
        let mut rows = Vec::with_capacity(10 * self.instances.len());
        for (i, pose) in self.instances.poses().iter().enumerate() {
            let last = match colors {
                Some(colors) => [colors[i][0], colors[i][1], colors[i][2], 2.0],
                None => [0.0, 0.0, 0.0, 1.0],
            };
            let [x, y, z] = &pose.normal;
            let (m, normal) = if still {
                let wide = |v: &[f32; 3]| [v[0], v[1], v[2], 0.0];
                (pose.model, [wide(x), wide(y), wide(z)])
            } else {
                let turned = |v: &[f32; 3]| {
                    let mut out = [0.0; 4];
                    for k in 0..4 {
                        out[k] = a[k] * v[0] + b[k] * v[1] + c[k] * v[2];
                    }
                    out
                };
                (
                    model.mul_mat4(pose.model),
                    [turned(x), turned(y), turned(z)],
                )
            };
            rows.extend_from_slice(&[
                column(&m, 0),
                column(&m, 1),
                column(&m, 2),
                column(&m, 3),
                normal[0],
                normal[1],
                normal[2],
                last,
                tail[0],
                tail[1],
            ]);
        }
        rows
    }

    /// Whether the copies of this primitive can be drawn without an order among them.
    pub(crate) fn fits(draw: &Draw, instances: &InstanceSet) -> bool {
        Self::kind_fits(&draw.mesh, &draw.material)
            && draw.skin_index.is_none()
            && draw.morph_weights.is_empty()
            && !draw.selected
            // A mirrored copy shows its other side.
            && !instances.mirrored
            && determinant(&draw.model) > 0.0
    }

    /// Box around all copies in the world.
    #[must_use]
    pub fn bounds(&self) -> Option<Aabb> {
        let [low, high] = self.world_bounds()?.corners();
        Aabb::new(low, high)
    }

    pub(crate) fn world_bounds(&self) -> Option<WorldBounds> {
        let local = self.instances.bounds(self.draw.mesh.bounds()?)?;
        Some(WorldBounds::new(local, self.draw.model))
    }

    /// The copies one by one, without those scaled to nothing.
    pub fn draws(&self) -> impl Iterator<Item = Draw> + '_ {
        let materials = tinted(&self.draw.material, &self.instances);
        let nodes = self.still.as_ref().map(|still| &still.nodes);
        let count = if self.is_hidden() { 0 } else { usize::MAX };
        self.instances
            .poses
            .iter()
            .take(count)
            .enumerate()
            .filter_map(move |(i, pose)| {
                let mut draw = self.draw.clone();
                draw.prev_model = draw.prev_model.mul_mat4(pose.model);
                draw.set_model(draw.model.mul_mat4(pose.model)).ok()?;
                if let Some(materials) = &materials {
                    draw.material = materials[i].clone();
                }
                match nodes {
                    Some(nodes) => draw.node = nodes[i],
                    None => draw.instance = Some(i as u32),
                }
                Some(draw)
            })
    }
}

/// A material for every copy of a set with colors. Equal colors share one.
pub(crate) fn tinted(source: &Arc<Material>, set: &InstanceSet) -> Option<Vec<Arc<Material>>> {
    let mut known = std::collections::HashMap::<[u32; 3], Arc<Material>>::new();
    set.colors().map(|colors| {
        colors
            .iter()
            .map(|color| {
                known
                    .entry(color.map(f32::to_bits))
                    .or_insert_with(|| {
                        let mut material = Material::clone(source);
                        for (base, tint) in material.base_color.iter_mut().zip(color) {
                            *base *= tint;
                        }
                        Arc::new(material)
                    })
                    .clone()
            })
            .collect()
    })
}

impl Frame {
    /// This frame without [`Self::instance_batches`]: each copy is a draw of its own. For
    /// everything that knows draws only by itself.
    pub(crate) fn expanded(&self) -> Result<Cow<'_, Self>, FrameError> {
        if self.instance_batches.is_empty() {
            return Ok(Cow::Borrowed(self));
        }
        let mut frame = self.clone();
        frame.expand_instances()?;
        Ok(Cow::Owned(frame))
    }

    /// The same for a call that names draws by their number. The copies would shift the numbers
    /// behind them, so such a call takes no batches unless it names no draw at all.
    pub(crate) fn expanded_unless_numbered(
        &self,
        numbered: bool,
    ) -> Result<Cow<'_, Self>, FrameError> {
        if numbered && !self.instance_batches.is_empty() {
            return Err(FrameError::InvalidBatch);
        }
        self.expanded()
    }

    /// Turns [`Self::instance_batches`] into ordinary [`Self::draws`], behind the other opaque
    /// ones. The picture stays the same.
    pub fn expand_instances(&mut self) -> Result<(), FrameError> {
        if self.instance_batches.is_empty() {
            return Ok(());
        }
        let batches = std::mem::take(&mut self.instance_batches);
        let at = self
            .draws
            .iter()
            .position(|draw| draw.material.transparent())
            .unwrap_or(self.draws.len());
        self.draws
            .splice(at..at, batches.iter().flat_map(InstanceBatch::draws));
        Ok(())
    }
}
