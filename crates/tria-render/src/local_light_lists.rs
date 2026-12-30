//! Bounded, conservative local-light lists for an explicit ordinary CPU pass.
//! The certificate starts from the actual clipped/snapped raster triangle,
//! not from an authored mesh box, tile-centre estimate or reconstructed depth.
use std::{cell::Cell, iter::Enumerate, slice};

use tria_geometry::Topology;
use tria_math::{Mat4, Vec3};

use crate::{Draw, Frame, ShadingModel, bump_map, frustum_culling, lighting::SpotCone};

const MIN_LIGHTS: usize = 16;
const MAX_LIGHTS: usize = 256;
const MIN_BOX_PIXELS: usize = 256;
const CLASSIFICATION_BUDGET: u64 = 65_536;
const MAX_COMPONENT: f32 = 65_536.0;
const MIN_RANGE: f32 = 1.0 / 65_536.0;
const MAX_VIEWPORT: usize = 4096;
const MAX_SNAP: i64 = 1 << 29;
const POSITION_MARGIN: f64 = 512.0 * f32::EPSILON as f64;

/// Actual main-color local-light traversal work for a successful explicit
/// conservative-list render. Counts are occurrences (not unique lights),
/// summed over actual shaded samples and prepared clipped triangle/bands.
/// Auxiliary shadow, selection-mask and overlay work is not included.
/// Counters saturate at `u64::MAX`; this is not a timing or memory metric.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CpuLocalLightCullReport {
    /// Original point-light slots actually visited before their range test.
    pub visited_point_slots: u64,
    /// Original spot-light slots actually visited before their range test.
    pub visited_spot_slots: u64,
    /// Actual prepared-spot distance evaluations, before their range test.
    pub prepared_spot_distances: u64,
    /// Original source slots actually classified during complete list attempts.
    pub classification_slots: u64,
    /// Committed restricted clipped-triangle/band lists, including empty lists.
    pub restricted_lists: u64,
}

impl CpuLocalLightCullReport {
    pub(crate) fn accumulate(&mut self, rhs: Self) {
        self.visited_point_slots = self
            .visited_point_slots
            .saturating_add(rhs.visited_point_slots);
        self.visited_spot_slots = self
            .visited_spot_slots
            .saturating_add(rhs.visited_spot_slots);
        self.prepared_spot_distances = self
            .prepared_spot_distances
            .saturating_add(rhs.prepared_spot_distances);
        self.classification_slots = self
            .classification_slots
            .saturating_add(rhs.classification_slots);
        self.restricted_lists = self.restricted_lists.saturating_add(rhs.restricted_lists);
    }
}

fn count(slot: &Cell<u64>, n: u64) {
    slot.set(slot.get().saturating_add(n));
}

/// Owned by one actual color strip of one original vertex batch. No shared
/// per-sample atomics or initiating-thread TLS; each worker publishes once.
#[derive(Default)]
pub(crate) struct BandWork {
    point: Cell<u64>,
    spot: Cell<u64>,
    prepared_spot: Cell<u64>,
    classified: Cell<u64>,
    restricted: Cell<u64>,
}

impl BandWork {
    #[inline]
    pub(crate) fn visit_point(&self) {
        count(&self.point, 1);
    }

    #[inline]
    pub(crate) fn visit_spot(&self) {
        count(&self.spot, 1);
    }

    #[inline]
    pub(crate) fn prepared_spot(&self) {
        count(&self.prepared_spot, 1);
    }

    pub(crate) fn report(&self) -> CpuLocalLightCullReport {
        CpuLocalLightCullReport {
            visited_point_slots: self.point.get(),
            visited_spot_slots: self.spot.get(),
            prepared_spot_distances: self.prepared_spot.get(),
            classification_slots: self.classified.get(),
            restricted_lists: self.restricted.get(),
        }
    }

    /// Called lazily once for a clipped triangle/band with actual shading.
    /// Check the full budget before scanning any slot; never publish a partial
    /// list. Keep the ordinary traversal for dense or uncertain lists.
    pub(crate) fn prepare(
        &self,
        frame: &Frame,
        spot_cones: &[Option<SpotCone>],
        bounds: &Bounds,
    ) -> Option<Candidates> {
        let total = frame
            .lights
            .points
            .len()
            .checked_add(frame.lights.spots.len())?;
        if !(MIN_LIGHTS..=MAX_LIGHTS).contains(&total)
            || spot_cones.len() != frame.lights.spots.len()
            || CLASSIFICATION_BUDGET.saturating_sub(self.classified.get()) < total as u64
        {
            return None;
        }
        let mut candidates = Candidates {
            indices: [0; MAX_LIGHTS],
            points: 0,
            len: 0,
        };
        // Exact original ordinal order in each group. No alternate BRDF,
        // light summation, spatial sorting or spot-cone reconstruction.
        for (i, p) in frame.lights.points.iter().enumerate() {
            if !bounds.outside(p.position, p.range, p.color, p.intensity) {
                candidates.indices[candidates.len] = i as u8;
                candidates.len += 1;
            }
        }
        candidates.points = candidates.len;
        for (i, s) in frame.lights.spots.iter().enumerate() {
            // A genuine None may use the ordinary attenuation fallback,
            // including its default direction. Its slot must remain.
            if spot_cones[i].is_none() || !bounds.outside(s.position, s.range, s.color, s.intensity)
            {
                candidates.indices[candidates.len] = i as u8;
                candidates.len += 1;
            }
        }
        count(&self.classified, total as u64);
        if (total - candidates.len) * 4 < total {
            return None;
        }
        count(&self.restricted, 1);
        Some(candidates)
    }
}

pub(crate) struct Candidates {
    // Source-index namespaces are separate. At most 256 original slots in
    // total; a single fixed stack array is enough, including indices 0..255.
    indices: [u8; MAX_LIGHTS],
    points: usize,
    len: usize,
}

impl Candidates {
    pub(crate) fn points(&self) -> &[u8] {
        &self.indices[..self.points]
    }

    pub(crate) fn spots(&self) -> &[u8] {
        &self.indices[self.points..self.len]
    }
}

pub(crate) enum Slots<'a, T> {
    All(Enumerate<slice::Iter<'a, T>>),
    Restricted {
        sources: &'a [T],
        indices: slice::Iter<'a, u8>,
    },
}

impl<'a, T> Iterator for Slots<'a, T> {
    type Item = (usize, &'a T);

    #[inline]
    fn next(&mut self) -> Option<Self::Item> {
        match self {
            Self::All(it) => it.next(),
            Self::Restricted { sources, indices } => {
                let i = usize::from(*indices.next()?);
                let sources = *sources;
                Some((i, &sources[i]))
            }
        }
    }
}

#[inline]
pub(crate) fn slots<'a, T, const LOCAL_LISTS: bool>(
    sources: &'a [T],
    indices: Option<&'a [u8]>,
) -> Slots<'a, T> {
    if LOCAL_LISTS && let Some(indices) = indices {
        return Slots::Restricted {
            sources,
            indices: indices.iter(),
        };
    }
    Slots::All(sources.iter().enumerate())
}

/// Only the ordinary unjittered main-color profile is eligible. Any excluded
/// frame or draw is still rendered (and ordinarily validated) as before.
pub(crate) fn frame_eligible(frame: &Frame, vp: Mat4, size: [usize; 2]) -> bool {
    size.into_iter().all(|v| (1..=MAX_VIEWPORT).contains(&v))
        && frame
            .lights
            .points
            .len()
            .checked_add(frame.lights.spots.len())
            .is_some_and(|n| (MIN_LIGHTS..=MAX_LIGHTS).contains(&n))
        && frustum_culling::frame_eligible(frame, vp)
}

fn bounded(x: f32) -> bool {
    x.is_finite() && x.abs() <= MAX_COMPONENT
}

pub(crate) fn draw_eligible(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Physical
        )
        && !m.transparent()
        && m.alpha_cutoff.is_none()
        && m.transmission == 0.0
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && m.line.is_none()
        && m.point.is_none()
        && !draw.selected
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw.model.elements.into_iter().all(bounded)
        && bump_map::positive_static_model(draw)
}

#[derive(Clone, Copy)]
pub(crate) struct Bounds {
    low: [f64; 3],
    high: [f64; 3],
    scale: f64,
}

impl Bounds {
    pub(crate) fn new(
        corners: [Vec3; 3],
        iw: [f32; 3],
        snap: [[i64; 2]; 3],
        size: [usize; 2],
        box_pixels: usize,
    ) -> Option<Self> {
        if box_pixels < MIN_BOX_PIXELS
            || !size.into_iter().all(|v| (1..=MAX_VIEWPORT).contains(&v))
            || !iw
                .into_iter()
                .all(|v| (MIN_RANGE..=MAX_COMPONENT).contains(&v))
            || !snap
                .into_iter()
                .flatten()
                .all(|v| (-MAX_SNAP..=MAX_SNAP).contains(&v))
            || !corners
                .into_iter()
                .all(|v| v.to_array().into_iter().all(bounded))
        {
            return None;
        }
        let c = corners.map(|v| v.to_array().map(f64::from));
        let low = std::array::from_fn(|i| c[0][i].min(c[1][i]).min(c[2][i]));
        let high = std::array::from_fn(|i| c[0][i].max(c[1][i]).max(c[2][i]));
        let scale = c.into_iter().flatten().fold(1.0_f64, |m, v| m.max(v.abs()));
        Some(Self { low, high, scale })
    }

    /// Necessary old finite-range rejection, never a contribution estimate.
    ///
    /// Covered restored integer edge values are nonnegative, differences of
    /// products bounded by 2^61 with the admitted snap/viewport. A nonzero
    /// represented e*iw lies in [2^-16, 2^77]; its exact sum of three terms
    /// is normal and less than 2^79. The two rounded additions and division
    /// change each normalized nonnegative weight by less than four unit
    /// roundoffs relative to its exact convex weight of the represented
    /// products. Three rounded world products and two additions, including
    /// subnormal absolute errors and cancellation, put each actual position
    /// component within 32 f32 eps times M of these actual corner bounds.
    /// M is max(1, |world corners|, |light position|, range).
    ///
    /// A strict outward-rounded single-axis gap greater than
    /// range + 512 eps M exceeds that error, the original represented
    /// subtraction error (<2 eps M), and the squared-component/sqrt error
    /// (<3 eps M). All deltas/squared sums are finite in these bounds, and
    /// the separating component's square is normal. Thus the actual old
    /// finite f32 distance necessarily exceeds range. Equality, unknown
    /// values, nonpositive/tiny ranges and any unproved slot stay ordinary.
    fn outside(&self, position: Vec3, range: f32, color: [f32; 3], intensity: f32) -> bool {
        if !(MIN_RANGE..=MAX_COMPONENT).contains(&range)
            || !position.to_array().into_iter().all(bounded)
            || !color.into_iter().all(f32::is_finite)
            || !intensity.is_finite()
        {
            return false;
        }
        let p = position.to_array().map(f64::from);
        let range = f64::from(range);
        let scale = p
            .into_iter()
            .fold(self.scale.max(range), |m, v| m.max(v.abs()));
        let limit = (range + POSITION_MARGIN * scale).next_up();
        (0..3).any(|i| {
            let gap = (p[i] - self.high[i]).max(self.low[i] - p[i]);
            gap.next_down() > limit
        })
    }
}
