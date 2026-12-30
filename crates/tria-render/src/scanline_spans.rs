//! Exact conservative row intervals for the ordinary biased edge equations.
//! The certificate uses actual clipped/snapped triangle points, not the
//! authored mesh, an approximate screen-space line or floating-point epsilon.
use std::{cell::Cell, ops::Range};

use tria_math::Mat4;

use crate::{Draw, Frame, bump_map, frustum_culling, raster::plain_unlit_triangle};

const MAX_VIEWPORT: usize = 4096;
const MIN_COLUMNS: usize = 128;
const MIN_ROWS: usize = 16;
const SUBPIXEL: i128 = 1 << 16;
const MAX_COMPONENT: f32 = 65_536.0;

/// Actual main-color triangle-loop work for a successful explicit
/// conservative scanline-span render, including ordinary fallback loops.
/// Counts are occurrences, saturating at `u64::MAX`, not timings or memory.
/// Shadow/selection/overlay and non-triangle sample loops are excluded.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CpuScanlineSpanReport {
    /// Actual candidates tested against the three biased triangle edges.
    pub candidate_edge_visits: u64,
    /// Actual inside candidates, before depth or any shading test.
    pub covered_edge_visits: u64,
    /// Actual row classification attempts, including empty rows.
    pub classified_rows: u64,
    /// Actual edge inequalities examined by those classification attempts.
    pub edge_constraints: u64,
}

impl CpuScanlineSpanReport {
    pub(crate) fn accumulate(&mut self, rhs: Self) {
        self.candidate_edge_visits = self
            .candidate_edge_visits
            .saturating_add(rhs.candidate_edge_visits);
        self.covered_edge_visits = self
            .covered_edge_visits
            .saturating_add(rhs.covered_edge_visits);
        self.classified_rows = self.classified_rows.saturating_add(rhs.classified_rows);
        self.edge_constraints = self.edge_constraints.saturating_add(rhs.edge_constraints);
    }
}

fn add(slot: &Cell<u64>, n: u64) {
    slot.set(slot.get().saturating_add(n));
}

/// Main-color strip-local observations, folded once per batch/band.
#[derive(Default)]
pub(crate) struct SpanWork {
    candidate: Cell<u64>,
    covered: Cell<u64>,
    rows: Cell<u64>,
    constraints: Cell<u64>,
}

impl SpanWork {
    #[inline]
    pub(crate) fn candidate(&self) {
        add(&self.candidate, 1);
    }

    #[inline]
    pub(crate) fn covered(&self) {
        add(&self.covered, 1);
    }

    pub(crate) fn classify(&self, constraints: u64) {
        add(&self.rows, 1);
        add(&self.constraints, constraints);
    }

    pub(crate) fn report(&self) -> CpuScanlineSpanReport {
        CpuScanlineSpanReport {
            candidate_edge_visits: self.candidate.get(),
            covered_edge_visits: self.covered.get(),
            classified_rows: self.rows.get(),
            edge_constraints: self.constraints.get(),
        }
    }
}

pub(crate) fn frame_eligible(frame: &Frame, vp: Mat4, size: [usize; 2]) -> bool {
    size.into_iter().all(|n| (1..=MAX_VIEWPORT).contains(&n))
        && frustum_culling::frame_eligible(frame, vp)
}

pub(crate) fn draw_eligible(draw: &Draw) -> bool {
    plain_unlit_triangle(draw)
        && draw.material.transmission == 0.0
        && draw.material.line.is_none()
        && draw.material.point.is_none()
        && !draw.selected
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw
            .model
            .elements
            .into_iter()
            .all(|x| x.is_finite() && x.abs() <= MAX_COMPONENT)
        && bump_map::positive_static_model(draw)
}

pub(crate) fn triangle_eligible(
    p: [[i64; 2]; 3],
    doubled_area: i64,
    size: [usize; 2],
    [columns, rows]: [usize; 2],
) -> bool {
    if size.into_iter().any(|n| !(1..=MAX_VIEWPORT).contains(&n))
        || columns < MIN_COLUMNS
        || rows < MIN_ROWS
        || columns > size[0]
        || rows > size[1]
        || doubled_area <= 0
        || p.iter().any(|point| {
            point
                .iter()
                .zip(size)
                .any(|(&v, n)| !(0..=n as i128 * SUBPIXEL).contains(&i128::from(v)))
        })
    {
        return false;
    }
    // A cheap density gate, not a coverage approximation. Actual triangle
    // area is half the signed edge determinant. Use the full raster bounds
    // to keep admission and classification independent of strip partition.
    let box_area = columns as i128 * rows as i128 * SUBPIXEL * SUBPIXEL;
    i128::from(doubled_area) * 4 <= box_area
}

/// Intersection of the three integral inequalities e[i] + d[i] * k >= 0
/// with 0 <= k < n. Every tested edge is counted even if it empties the
/// interval. Widen first so even i64::MIN inputs never negate in i64.
/// Positive slopes need a ceiling lower bound; negative slopes need a
/// floor inclusive upper bound (plus one for the half-open interval).
pub(crate) fn interval(e: [i64; 3], d: [i64; 3], n: usize) -> (Range<usize>, u64) {
    let mut lo = 0_i128;
    let mut hi = n as i128;
    let mut constraints = 0_u64;
    for (value, delta) in e.into_iter().zip(d) {
        constraints += 1;
        let (value, delta) = (i128::from(value), i128::from(delta));
        if delta > 0 {
            if value < 0 {
                lo = lo.max((-value + delta - 1) / delta);
            }
        } else if delta < 0 {
            if value < 0 {
                return (0..0, constraints);
            }
            hi = hi.min(value / (-delta) + 1);
        } else if value < 0 {
            return (0..0, constraints);
        }
        if lo >= hi {
            return (0..0, constraints);
        }
    }
    // The intersection only increases lo and decreases hi. A non-empty
    // result is within the original half-open usize range.
    (lo as usize..hi as usize, constraints)
}

/// Reconstitute the literal biased values at the first retained candidate.
/// At admission all corners and all pixel centers (including the x step
/// past the rightmost pixel) are between 0 and 4096 * 2^16 + 2^15, hence
/// products and differences fit comfortably in i64 for the existing loop.
/// The widened initialization nevertheless checks conversion, and callers
/// preserve the original row if it is ever unrepresentable.
pub(crate) fn advance(e: [i64; 3], d: [i64; 3], k: usize) -> Option<[i64; 3]> {
    let [Some(a), Some(b), Some(c)] = std::array::from_fn(|i| {
        i64::try_from(i128::from(e[i]) + i128::from(d[i]) * k as i128).ok()
    }) else {
        return None;
    };
    Some([a, b, c])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r100_scanline_span_production_integer_intervals() {
        let extrema = [
            i64::MIN,
            -65_537,
            -1,
            0,
            1,
            65_537,
            i64::MAX,
        ];
        let mut seed = 0xb30c_4821_u32;
        for _ in 0..4096 {
            let mut next = || {
                seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                extrema[(seed >> 16) as usize % extrema.len()]
            };
            let e = [next(), next(), next()];
            let d = [next(), next(), next()];
            for n in [0, 1, 7, 64] {
                let (actual, constraints) = interval(e, d, n);
                let brute: Vec<_> = (0..n)
                    .filter(|&k| {
                        (0..3).all(|i| {
                            i128::from(e[i]) + i128::from(d[i]) * k as i128 >= 0
                        })
                    })
                    .collect();
                assert_eq!(actual.clone().collect::<Vec<_>>(), brute);
                assert!((1..=3).contains(&constraints));
                if !actual.is_empty() {
                    let widened: [i128; 3] = std::array::from_fn(|i| {
                        i128::from(e[i]) + i128::from(d[i]) * actual.start as i128
                    });
                    let actual_start = advance(e, d, actual.start);
                    if let [Ok(a), Ok(b), Ok(c)] = widened.map(i64::try_from) {
                        assert_eq!(actual_start, Some([a, b, c]));
                    } else {
                        assert_eq!(actual_start, None);
                    }
                }
            }
        }
    }

    #[test]
    fn r100_scanline_span_production_density_and_boundaries() {
        let s = 1_i64 << 16;
        let thin = [[s, s], [1023 * s, 1022 * s], [1022 * s, 1023 * s]];
        let box_size = [1022, 1022];
        let area = 2043 * s * s;
        assert!(triangle_eligible(thin, area, [1024, 1024], box_size));
        let mut outside = thin;
        outside[0][0] = -1;
        assert!(!triangle_eligible(outside, area, [1024, 1024], box_size));
        outside[0][0] = 1024 * s + 1;
        assert!(!triangle_eligible(outside, area, [1024, 1024], box_size));
        assert!(!triangle_eligible(thin, area, [4097, 1024], box_size));
        assert!(!triangle_eligible(thin, area, [1024, 1024], [1022, 1]));
        assert!(!triangle_eligible(thin, area, [1024, 1024], [1, 1022]));
        assert!(!triangle_eligible(thin, area, [1024, 1024], [127, 1022]));
        assert!(!triangle_eligible(thin, 0, [1024, 1024], box_size));
        assert!(!triangle_eligible(
            thin,
            1022 * 1022 * s * s,
            [1024, 1024],
            box_size,
        ));
        assert_eq!(interval([-1, 1, 0], [2, -1, 0], 8), (1..2, 3));
        assert_eq!(interval([0, 2, 0], [0, -1, 0], 8), (0..3, 3));
        assert_eq!(interval([0, -1, 0], [0, 0, 0], 8), (0..0, 2));
        assert_eq!(advance([i64::MAX, 0, 0], [1, 0, 0], 1), None);
    }
}
