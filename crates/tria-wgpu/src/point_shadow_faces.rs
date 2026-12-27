//! Conservative whole-batch rejection for one native point-shadow map set.
//! A proof uses represented shader operands, not a guessed sample cone.
use super::{Batch, mat4_cols};
use crate::gpu_types_v5::CsmUniformV5;
use tria_geometry::Topology;
use tria_render::{Draw, Frame, LightShadowView, ShadingModel, ShadowedLight};

#[derive(Clone, Copy)]
struct Interval {
    lo: f64,
    hi: f64,
}

impl Interval {
    const ONE: Self = Self { lo: 1.0, hi: 1.0 };

    // GPU arithmetic may flush subnormal position operands to zero.
    // An AABB already encloses every immutable rest vertex, including
    // unreferenced vertices. Widen just the affected end through zero.
    fn local(lo: f32, hi: f32) -> Self {
        Self {
            lo: if lo.is_subnormal() && lo > 0.0 {
                0.0
            } else {
                f64::from(lo)
            },
            hi: if hi.is_subnormal() && hi < 0.0 {
                0.0
            } else {
                f64::from(hi)
            },
        }
    }

    fn union(self, other: Self) -> Self {
        Self {
            lo: self.lo.min(other.lo),
            hi: self.hi.max(other.hi),
        }
    }
}

type Bounds = [Interval; 3];

/// Outward interval for a represented four-term f32 matrix row. It covers
/// separate multiply/add and fused/reassociated evaluation. Reject a row
/// whose magnitude could make an intermediate overflow, or whose matrix
/// coefficient could flush to zero; no inference from an invalid clip value.
fn row(bounds: Bounds, coeffs: [f32; 4]) -> Option<Interval> {
    let inputs = [bounds[0], bounds[1], bounds[2], Interval::ONE];
    let mut lo = 0.0;
    let mut hi = 0.0;
    let mut magnitude = 0.0;
    for (input, coefficient) in inputs.into_iter().zip(coeffs) {
        if !coefficient.is_finite() || coefficient.is_subnormal() {
            return None;
        }
        let a = input.lo * f64::from(coefficient);
        let b = input.hi * f64::from(coefficient);
        lo += a.min(b);
        hi += a.max(b);
        magnitude += a.abs().max(b.abs());
    }
    // Half of MAX leaves ample headroom for any rounded partial sum.
    // The relative allowance exceeds the rounding of all four products
    // and additions, including the f64 endpoint evaluation; the absolute
    // allowance also encloses flushed subnormal intermediate results.
    if !magnitude.is_finite() || magnitude > 0.5 * f64::from(f32::MAX) {
        return None;
    }
    let pad = 64.0 * (f64::from(f32::EPSILON) * magnitude + f64::from(f32::MIN_POSITIVE));
    Some(Interval {
        lo: lo - pad,
        hi: hi + pad,
    })
}

fn matrix_row(bounds: Bounds, cols: &[[f32; 4]; 4], index: usize) -> Option<Interval> {
    row(
        bounds,
        [
            cols[0][index],
            cols[1][index],
            cols[2][index],
            cols[3][index],
        ],
    )
}

fn world_bounds(draw: &Draw) -> Option<Bounds> {
    let m = &draw.material;
    if draw.mesh.topology() != Topology::TriangleList
        || !matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Physical | ShadingModel::Unlit
        )
        || m.transparent()
        || m.alpha_cutoff.is_some()
        || m.transmission != 0.0
        || draw.selected
        || draw.skin_index.is_some()
        || draw.mesh.joints().is_some()
        || draw.mesh.weights().is_some()
        || !draw.morph_weights.is_empty()
        || !draw.mesh.morph_targets().is_empty()
        || !draw.model.is_affine()
    {
        return None;
    }
    let local = draw.mesh.bounds()?;
    let lo = local.min().to_array();
    let hi = local.max().to_array();
    let bounds = std::array::from_fn(|i| Interval::local(lo[i], hi[i]));
    // This is exactly the existing packed model used by vs_csm_depth.
    // Affine admission proves its fourth row is (0,0,0,1).
    let cols = mat4_cols(draw.model);
    Some([
        matrix_row(bounds, &cols, 0)?,
        matrix_row(bounds, &cols, 1)?,
        matrix_row(bounds, &cols, 2)?,
    ])
}

fn outside_face(bounds: Bounds, cols: &[[f32; 4]; 4]) -> bool {
    // All clip components must be finite under the proof, even Z which is
    // deliberately not used for rejection. Never divide by W, use near/far,
    // or assume that a normalized direction cone is the actual padded map.
    let (Some(x), Some(y), Some(_), Some(w)) = (
        matrix_row(bounds, cols, 0),
        matrix_row(bounds, cols, 1),
        matrix_row(bounds, cols, 2),
        matrix_row(bounds, cols, 3),
    ) else {
        return false;
    };
    // Strict upper bound outside one common homogeneous side plane for
    // every vertex: w+x, w-x, w+y, or w-y < 0. Compare bounds directly
    // rather than add/subtract near-canceling numbers. Touching retains.
    w.hi < -x.hi || w.hi < x.lo || w.hi < -y.hi || w.hi < y.lo
}

#[derive(Clone, Copy, Default)]
struct GroupProof {
    observed: usize,
    bounds: Option<Bounds>,
}

impl GroupProof {
    fn observe(&mut self, draw: &Draw) {
        if self.observed == 0 {
            self.bounds = world_bounds(draw);
        } else if let Some(previous) = self.bounds {
            self.bounds =
                world_bounds(draw).map(|next| std::array::from_fn(|i| previous[i].union(next[i])));
        }
        // A missing bound is sticky for the whole original group.
        self.observed += 1;
    }

    fn mask(self, expected: usize, csm: &CsmUniformV5) -> u8 {
        if self.observed != expected || expected == 0 {
            return 0;
        }
        let Some(bounds) = self.bounds else {
            return 0;
        };
        let mut mask = 0;
        for (face, cols) in csm.local_vp[..6].iter().enumerate() {
            if outside_face(bounds, cols) {
                mask |= 1 << face;
            }
        }
        mask
    }
}

/// Optional per-frame collector aligned with the two existing group indices.
/// Never splits, reorders or changes a visible or caster-only batch.
pub(super) struct FrameProof {
    visible: Vec<GroupProof>,
    hidden: Vec<GroupProof>,
}

impl FrameProof {
    pub(super) fn new(frame: &Frame, default_shadow_size: u32) -> Option<Self> {
        // Keep every mixed, spot, CSM and legacy directional frame on the
        // original all-submissions path. Verify the *actual* six local
        // views again before using the collected bounds.
        if default_shadow_size != 0 || frame.csm.is_some() || !frame.lights.spot_shadows.is_empty()
        {
            return None;
        }
        let [shadow] = frame.lights.point_shadows.as_slice() else {
            return None;
        };
        if frame.lights.points.get(shadow.light)?.range <= 0.0 {
            return None;
        }
        Some(Self {
            visible: Vec::new(),
            hidden: Vec::new(),
        })
    }

    pub(super) fn observe(&mut self, index: usize, caster_only: bool, draw: &Draw) {
        let groups = if caster_only {
            &mut self.hidden
        } else {
            &mut self.visible
        };
        if groups.len() <= index {
            groups.resize(index + 1, GroupProof::default());
        }
        groups[index].observe(draw);
    }

    pub(super) fn finish(
        self,
        cascade_count: u32,
        local_views: &[LightShadowView],
        csm: &CsmUniformV5,
        batches: &[Batch],
        caster_batches: &[Batch],
        legacy_draws: u32,
    ) -> Option<(Vec<u8>, u32)> {
        let light = local_views.first()?.light;
        if cascade_count != 0
            || local_views.len() != 6
            || !matches!(light, ShadowedLight::Point(_))
            || local_views.iter().any(|view| view.light != light)
        {
            return None;
        }
        // Original shadow iteration is precisely visible opaque casts,
        // then the separate caster-only list. One mask per original range,
        // including zero (keep all faces) for uncertain groups.
        let visible = batches
            .iter()
            .take_while(|batch| !batch.transparent)
            .enumerate()
            .filter(|(_, batch)| batch.key.casts)
            .map(|(i, batch)| (self.visible.get(i), batch));
        let hidden = caster_batches
            .iter()
            .enumerate()
            .map(|(i, batch)| (self.hidden.get(i), batch));
        let mut masks = Vec::new();
        let mut omitted = 0_u32;
        for (proof, batch) in visible.chain(hidden) {
            let expected = batch.range.end.checked_sub(batch.range.start)? as usize;
            let mask = proof.map_or(0, |proof| proof.mask(expected, csm));
            omitted = omitted.checked_add(mask.count_ones())?;
            masks.push(mask);
        }
        if omitted == 0 || u32::try_from(masks.len()).ok()?.checked_mul(6)? != legacy_draws {
            return None;
        }
        Some((masks, legacy_draws.checked_sub(omitted)?))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn represented_bounds_keep_touching_uncertain_and_overflowing_faces() {
        // Both separated and fused represented arithmetic must fit the
        // outward ranges, even with mixed signs and cancellation.
        let bounds = [
            Interval::local(-2.0, 3.0),
            Interval::local(-5.0, 7.0),
            Interval::local(0.25, 8.0),
        ];
        let coeffs = [3.25_f32, -0.5, 0.125, -9.0];
        let interval = row(bounds, coeffs).unwrap();
        for x in [-2.0_f32, 3.0] {
            for y in [-5.0_f32, 7.0] {
                for z in [0.25_f32, 8.0] {
                    let separated = ((x * coeffs[0] + y * coeffs[1]) + z * coeffs[2]) + coeffs[3];
                    let fused = x.mul_add(
                        coeffs[0],
                        y.mul_add(coeffs[1], z.mul_add(coeffs[2], coeffs[3])),
                    );
                    for value in [separated, fused].map(f64::from) {
                        assert!(interval.lo <= value && value <= interval.hi);
                    }
                }
            }
        }
        assert!(row(bounds, [f32::from_bits(1), 1.0, 0.0, 0.0]).is_none());
        assert!(row(bounds, [f32::MAX, 0.0, 0.0, 0.0]).is_none());
        let small = Interval::local(f32::from_bits(1), 1.0);
        assert_eq!(small.lo, 0.0);
        // A represented clip matrix with x=X, y=Y, z=0, w=Z.
        let cols = [
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
            [0.0; 4],
        ];
        let point = |x, z| {
            [
                Interval::local(x, x),
                Interval::local(0.0, 0.0),
                Interval::local(z, z),
            ]
        };
        assert!(outside_face(point(2.0, 1.0), &cols));
        assert!(!outside_face(point(1.0, 1.0), &cols));
        assert!(!outside_face(point(0.0, 0.0), &cols));
        let mut uncertain = cols;
        uncertain[0][2] = f32::MAX;
        assert!(!outside_face(point(2.0, 1.0), &uncertain));
    }
}
