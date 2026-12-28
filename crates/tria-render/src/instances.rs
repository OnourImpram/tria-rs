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
}

/// The first three rows of the matrix of a copy, as the graphics card reads them. The fourth is
/// always the same.
type Place = [[f32; 4]; 3];

const fn hidden([x, y, z]: [f32; 3]) -> Place {
    [[0.0, 0.0, 0.0, x], [0.0, 0.0, 0.0, y], [0.0, 0.0, 0.0, z]]
}

/// From values that passed the checks of [`InstanceSet`].
#[inline]
fn place_of_transform(v: &[f32; 10]) -> Place {
    let [tx, ty, tz, mut x, mut y, mut z, mut w, sx, sy, sz] = *v;
    let mut squared = x * x + y * y + z * z + w * w;
    if !squared.is_normal() {
        // Too short or too long to square.
        let Some(q) = Quat::new(w, x, y, z).try_normalize() else {
            return hidden([tx, ty, tz]);
        };
        [x, y, z, w] = [q.x, q.y, q.z, q.w];
        squared = 1.0;
    }
    if !(sx.recip().is_finite() && sy.recip().is_finite() && sz.recip().is_finite()) {
        return hidden([tx, ty, tz]);
    }
    // Twice the products of a quaternion of unit length.
    let two = 2.0 / squared;
    let (x2, y2, z2) = (x * two, y * two, z * two);
    let (xx, xy, xz) = (x * x2, x * y2, x * z2);
    let (yy, yz, zz) = (y * y2, y * z2, z * z2);
    let (wx, wy, wz) = (w * x2, w * y2, w * z2);
    [
        [(1.0 - (yy + zz)) * sx, (xy - wz) * sy, (xz + wy) * sz, tx],
        [(xy + wz) * sx, (1.0 - (xx + zz)) * sy, (yz - wx) * sz, ty],
        [(xz - wy) * sx, (yz + wx) * sy, (1.0 - (xx + yy)) * sz, tz],
    ]
}

/// From values that passed the checks of [`InstanceSet`].
fn place_of_matrix(elements: &[f32; 16]) -> Place {
    let model = Mat4 {
        elements: *elements,
    };
    if model.inverse_transpose_affine().is_none() {
        let [.., x, y, z, _] = *elements;
        return hidden([x, y, z]);
    }
    place(&model)
}

#[inline]
const fn place(model: &Mat4) -> Place {
    let e = &model.elements;
    [
        [e[0], e[4], e[8], e[12]],
        [e[1], e[5], e[9], e[13]],
        [e[2], e[6], e[10], e[14]],
    ]
}

#[inline]
const fn pose([a, b, c]: &Place) -> InstancePose {
    #[rustfmt::skip]
    let elements = [
        a[0], b[0], c[0], 0.0,
        a[1], b[1], c[1], 0.0,
        a[2], b[2], c[2], 0.0,
        a[3], b[3], c[3], 1.0,
    ];
    InstancePose {
        model: Mat4 { elements },
    }
}

/// Below zero for a copy that shows its other side.
#[inline]
fn determinant([a, b, c]: &Place) -> f32 {
    let column = |i: usize| Vec3::new(a[i], b[i], c[i]);
    column(0).cross(column(1)).dot(column(2))
}

/// Whether a copy has to be a draw of its own. A mirrored one shows its other side. And where the
/// axes are close to one plane, 32 bits do not hold the volume between them, so that a shader could
/// tell neither which side that is nor where the normals point.
#[inline]
fn stands_alone(place: &Place) -> bool {
    let [a, b, c] = place;
    let larger = |a: f32, b: f32| if a > b { a } else { b };
    let widest = |i: usize| larger(larger(a[i].abs(), b[i].abs()), c[i].abs());
    let (volume, room) = (determinant(place), widest(0) * widest(1) * widest(2));
    // An axis scaled to nothing leaves no room, and nothing to see.
    (volume < 0.0) | ((volume < room / 1024.0) & (room < f32::INFINITY))
}

impl InstancePose {
    fn is_hidden(&self) -> bool {
        self.model.elements[..12].iter().all(|v| *v == 0.0)
    }

    /// Position, rotation and scale that give the same matrix, for formats that store those.
    /// `None` for a sheared copy.
    #[must_use]
    pub fn transform(&self) -> Option<Transform> {
        let e = self.model.elements;
        if self.is_hidden() {
            let place = Vec3::new(e[12], e[13], e[14]);
            return Some(Transform::new(place, Quat::default(), Vec3::ZERO));
        }
        let transform = Transform::from_matrix(self.model)?;
        let back = transform.matrix()?.elements;
        let size = e[..12].iter().fold(0.0_f32, |most, v| most.max(v.abs()));
        let close = |(a, b): (&f32, &f32)| (a - b).abs() <= size * 1e-4;
        e[..12].iter().zip(&back).all(close).then_some(transform)
    }

    pub(crate) fn stands_alone(&self) -> bool {
        stands_alone(&place(&self.model))
    }
}

fn next_revision() -> u64 {
    static NEXT: AtomicU64 = AtomicU64::new(1);
    NEXT.fetch_add(1, Ordering::Relaxed)
}

/// Placements, and colors if wanted, of the copies of a node's primitives.
///
/// Positions, rotations and sizes are in the space of the node, which still moves, hides and
/// shades all copies at once.
#[derive(Clone, Debug, Default)]
pub struct InstanceSet {
    places: Vec<Place>,
    colors: Option<Vec<[f32; 3]>>,
    /// Whether one of them stands alone.
    apart: bool,
    /// Of the placements, and of the colors.
    placed: u64,
    tinted: u64,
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
    pub(crate) fn from_models<'a>(models: impl Iterator<Item = &'a Mat4>) -> Self {
        let places: Vec<Place> = models.map(place).collect();
        Self {
            apart: places.iter().any(stands_alone),
            places,
            placed: next_revision(),
            ..Self::default()
        }
    }

    /// Takes one copy out of sight. Its number stays taken.
    pub(crate) fn hide(&mut self, instance: usize) {
        let [a, b, c] = self.places[instance];
        self.edit(instance, hidden([a[3], b[3], c[3]]));
    }

    /// Moves one copy, also one out of sight.
    pub(crate) fn put(&mut self, instance: usize, model: &Mat4) {
        self.edit(instance, place(model));
    }

    fn edit(&mut self, instance: usize, place: Place) {
        self.places[instance] = place;
        self.apart |= stands_alone(&place);
        self.bounds = OnceLock::new();
        self.placed = next_revision();
    }

    /// Moves the copies, see [`Self::from_transforms`], without new memory while their number
    /// stays the same. Colors stay as well, and go if the number changes. After an error the
    /// set is as before.
    pub fn set_transforms(&mut self, values: &[f32]) -> Result<(), InstanceError> {
        let turned = |v: &[f32; 10]| {
            let squared = v[3] * v[3] + v[4] * v[4] + v[5] * v[5] + v[6] * v[6];
            squared.is_normal() || Quat::new(v[6], v[3], v[4], v[5]).try_normalize().is_some()
        };
        self.replace(values, turned, place_of_transform)
    }

    /// Moves the copies like [`Self::set_transforms`], by matrices as in [`Self::from_matrices`].
    pub fn set_matrices(&mut self, values: &[f32]) -> Result<(), InstanceError> {
        let affine = |v: &[f32; 16]| [v[3], v[7], v[11], v[15]] == [0.0, 0.0, 0.0, 1.0];
        self.replace(values, affine, place_of_matrix)
    }

    fn replace<const N: usize>(
        &mut self,
        values: &[f32],
        sound: impl Fn(&[f32; N]) -> bool,
        place: impl Fn(&[f32; N]) -> Place,
    ) -> Result<(), InstanceError> {
        let (all, rest) = values.as_chunks::<N>();
        if !rest.is_empty() {
            return Err(InstanceError::Length {
                values: values.len(),
                each: N,
            });
        }
        // Every rejection is found before the first write.
        let whole = |v: &[f32; N]| v.iter().fold(true, |ok, v| ok & (v.abs() <= LARGEST));
        if let Some(instance) = all.iter().position(|v| !(whole(v) && sound(v))) {
            return Err(InstanceError::Value { instance });
        }
        if self.places.len() != all.len() {
            self.colors = None;
            self.tinted = 0;
        }
        self.places.clear();
        self.places.reserve_exact(all.len());
        self.places.extend(all.iter().map(place));
        self.apart = self
            .places
            .iter()
            .fold(false, |some, p| some | stands_alone(p));
        self.bounds = OnceLock::new();
        self.placed = next_revision();
        Ok(())
    }

    /// Process-unique numbers of the placements and of the colors. One of them changes with
    /// everything that is set, so a renderer can compare them instead of the copies. Clones have
    /// the same content and numbers.
    #[must_use]
    pub const fn revisions(&self) -> [u64; 2] {
        [self.placed, self.tinted]
    }

    /// Gives every copy a linear RGB color from 0 to 1 that multiplies the base color of its material, or
    /// takes the colors away with `None`.
    pub fn set_colors(&mut self, colors: Option<&[[f32; 3]]>) -> Result<(), InstanceError> {
        let Some(colors) = colors else {
            self.colors = None;
            self.tinted = 0;
            return Ok(());
        };
        if colors.len() != self.places.len() {
            return Err(InstanceError::Colors {
                colors: colors.len(),
                instances: self.places.len(),
            });
        }
        let valid = |c: &[f32; 3]| c.iter().all(|v| (0.0..=1.0).contains(v));
        if let Some(instance) = colors.iter().position(|c| !valid(c)) {
            return Err(InstanceError::Value { instance });
        }
        self.colors = Some(colors.to_vec());
        self.tinted = next_revision();
        Ok(())
    }

    /// Number of copies.
    #[must_use]
    pub const fn len(&self) -> usize {
        self.places.len()
    }

    /// No copies, so nothing is drawn.
    #[must_use]
    pub const fn is_empty(&self) -> bool {
        self.places.is_empty()
    }

    /// Placements in the order given.
    pub fn poses(&self) -> impl ExactSizeIterator<Item = InstancePose> + Clone + '_ {
        self.places.iter().map(pose)
    }

    /// Placement of the copy with this number.
    #[must_use]
    pub fn pose(&self, instance: usize) -> Option<InstancePose> {
        self.places.get(instance).map(pose)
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
        // One axis after the other, and all three rows of it at once.
        let axes = [(c.x, h.x), (c.y, h.y), (c.z, h.z)];
        for rows in &self.places {
            let mut center = [0.0_f32; 3];
            let mut reach = [0.0_f32; 3];
            for (k, (c, h)) in axes.into_iter().enumerate() {
                for i in 0..3 {
                    center[i] += rows[i][k] * c;
                    reach[i] += rows[i][k].abs() * h;
                }
            }
            for i in 0..3 {
                let center = center[i] + rows[i][3];
                let (from, to) = (center - reach[i], center + reach[i]);
                low[i] = if from < low[i] { from } else { low[i] };
                high[i] = if to > high[i] { to } else { high[i] };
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
/// A frame with any other batch is [no valid one](FrameError::InvalidBatch) until
/// [`Frame::expand_instances`] has made draws of its copies.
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
    /// Copies of one draw, which has to fit as told above.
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
    #[must_use]
    pub fn rows(&self, tail: [[f32; 4]; 2]) -> Vec<[f32; 4]> {
        let colors = self.instances.colors();
        let mut rows = Vec::with_capacity(10 * self.instances.len());
        for (i, pose) in self.instances.poses().enumerate() {
            let model = self.draw.model.mul_mat4(pose.model);
            rows.extend_from_slice(model.elements.as_chunks().0);
            let normal = model.inverse_transpose_affine().map(|n| n.elements);
            let normal = normal.unwrap_or([0.0; 16]);
            rows.extend_from_slice(&normal.as_chunks().0[..3]);
            let last = match colors {
                Some(colors) => [colors[i][0], colors[i][1], colors[i][2], 2.0],
                None => [0.0, 0.0, 0.0, 1.0],
            };
            rows.extend_from_slice(&[last, tail[0], tail[1]]);
        }
        rows
    }

    /// Three vectors for each copy: the first three rows of its matrix, all that a shader needs to
    /// place it, normals included. Nothing is copied where the node does not move them.
    #[must_use]
    pub fn places(&self) -> Cow<'_, [[f32; 4]]> {
        let (node, places) = (self.draw.model, &self.instances.places);
        if node == Mat4::IDENTITY {
            return Cow::Borrowed(places.as_flattened());
        }
        let world = |p: &Place| place(&node.mul_mat4(pose(p).model));
        let all: Vec<Place> = places.iter().map(world).collect();
        Cow::Owned(all.into_flattened())
    }

    /// One vector for each copy with its color, or `None` without any.
    #[must_use]
    pub fn tints(&self) -> Option<Vec<[f32; 4]>> {
        let colors = self.instances.colors()?;
        Some(colors.iter().map(|[r, g, b]| [*r, *g, *b, 0.0]).collect())
    }

    /// Whether the copies of this primitive can be drawn without an order among them.
    pub(crate) fn fits(draw: &Draw, instances: &InstanceSet) -> bool {
        Self::draw_fits(draw)
            && !instances.apart
            && determinant(&place(&draw.model)) > 0.0
            && !stands_alone(&place(&draw.model))
    }

    fn draw_fits(draw: &Draw) -> bool {
        Self::kind_fits(&draw.mesh, &draw.material)
            && draw.skin_index.is_none()
            && draw.morph_weights.is_empty()
            && !draw.selected
    }

    /// The engine only makes batches that fit. One made by hand may not, and would be drawn wrong.
    pub(crate) fn is_sound(&self) -> bool {
        self.is_still() || Self::draw_fits(&self.draw)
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
            .poses()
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
