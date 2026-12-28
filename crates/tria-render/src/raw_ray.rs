//! Additive native world-space selection of retained unstyled indexed raw primitives.
use crate::world_clip::{is_kept, kept_part};
use crate::{Frame, FrameError};
use tria_geometry::{Ray, Topology};
use tria_math::Vec3;
use tria_scene::NodeId;

/// Finite, nonnegative world-unit radius and closed forward ray interval.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RawRayPickSettings {
    radius: f32,
    near: f32,
    far: f32,
}

impl RawRayPickSettings {
    /// Rejects nonfinite values, negative radius/near, and reversed intervals.
    /// Zero radius and a single-distance interval are allowed.
    #[must_use]
    pub fn new(radius: f32, near: f32, far: f32) -> Option<Self> {
        (radius.is_finite()
            && near.is_finite()
            && far.is_finite()
            && radius >= 0.0
            && near >= 0.0
            && far >= near)
            .then_some(Self { radius, near, far })
    }

    /// Inclusive maximum world-space separation.
    #[must_use]
    pub const fn radius(self) -> f32 {
        self.radius
    }

    /// Inclusive nearest ray distance.
    #[must_use]
    pub const fn near(self) -> f32 {
        self.near
    }

    /// Inclusive farthest ray distance.
    #[must_use]
    pub const fn far(self) -> f32 {
        self.far
    }
}

/// Original indexed primitive identity; independent of screen picking.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RawRayPrimitive {
    /// A LineList segment in original index-pair order.
    Line {
        /// Zero-based index-pair ordinal.
        segment: usize,
        /// Original endpoint indices in their authored order.
        vertices: [u32; 2],
    },
    /// A PointList occurrence; repeated indices retain distinct ordinals.
    Point {
        /// Zero-based index occurrence.
        occurrence: usize,
        /// Original vertex index.
        vertex: u32,
    },
}

/// Closest-pair hit on a raw source primitive.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RawRayPick {
    /// Source node.
    pub node: NodeId,
    /// Original retained draw index.
    pub draw: usize,
    /// Original indexed primitive identity.
    pub primitive: RawRayPrimitive,
    /// Represented posed world position on the source primitive (not the ray).
    pub position: Vec3,
    /// Original source UV, interpolated along the segment before material transforms.
    pub uv: [f32; 2],
    /// Distance from ray origin to the closest point on its bounded interval.
    pub ray_distance: f64,
    /// World-space distance between the source and ray points.
    pub separation: f64,
    /// Fraction along the original ordered endpoint pair; None for a point.
    pub segment_fraction: Option<f64>,
}

type Wide = [f64; 3];

fn wide(v: Vec3) -> Wide {
    v.to_array().map(f64::from)
}

fn sub(a: Wide, b: Wide) -> Wide {
    std::array::from_fn(|i| a[i] - b[i])
}

fn dot(a: Wide, b: Wide) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross(a: Wide, b: Wide) -> Wide {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn interpolate(a: Wide, delta: Wide, u: f64) -> Wide {
    std::array::from_fn(|i| a[i] + delta[i] * u)
}

// Error-free subtraction and product residuals are used only to certify an
// interior line crossing when ordinary division leaves a spurious residual.
// Refuse operations whose residuals could underflow or whose result is not
// exactly represented. Never enlarge the caller's radius.
fn exact_sub(a: f64, b: f64) -> Option<f64> {
    let hi = a - b;
    let b_virtual = hi - a;
    let lo = (a - (hi - b_virtual)) + (-b - b_virtual);
    (hi.is_finite() && lo == 0.0).then_some(hi)
}

fn product_parts(a: f64, b: f64) -> Option<(f64, f64)> {
    let hi = a * b;
    if !hi.is_finite() || (a != 0.0 && b != 0.0 && hi.abs() < f64::MIN_POSITIVE * 2f64.powi(106)) {
        return None;
    }
    let lo = a.mul_add(b, -hi);
    lo.is_finite().then_some((hi, lo))
}

fn exact_product(a: f64, b: f64) -> Option<f64> {
    let (hi, lo) = product_parts(a, b)?;
    (lo == 0.0).then_some(hi)
}

fn equal_products(a: f64, b: f64, c: f64, d: f64) -> bool {
    match (product_parts(a, b), product_parts(c, d)) {
        (Some(lhs), Some(rhs)) => lhs == rhs,
        _ => false,
    }
}

fn exact_difference(a: Wide, b: Wide) -> Option<Wide> {
    Some([
        exact_sub(a[0], b[0])?,
        exact_sub(a[1], b[1])?,
        exact_sub(a[2], b[2])?,
    ])
}

fn exact_cross(a: Wide, b: Wide) -> Option<Wide> {
    let component =
        |i: usize, j: usize| exact_sub(exact_product(a[i], b[j])?, exact_product(a[j], b[i])?);
    Some([component(1, 2)?, component(2, 0)?, component(0, 1)?])
}

fn exact_linear_numerator(a: f64, delta: f64, num: f64, denom: f64) -> Option<f64> {
    exact_sub(exact_product(a, denom)?, -exact_product(delta, num)?)
}

#[derive(Clone, Copy)]
struct ClosestPair {
    distance: f64,
    separation_squared: f64,
    fraction: f64,
    source_position: Option<Vec3>,
}

impl ClosestPair {
    fn precedes(self, other: Self) -> bool {
        self.separation_squared < other.separation_squared
            || (self.separation_squared == other.separation_squared
                && (self.distance < other.distance
                    || (self.distance == other.distance && self.fraction < other.fraction)))
    }
}

struct WorldRay {
    origin: Wide,
    direction: Wide,
    squared_length: f64,
    length: f64,
    near: f64,
    far: f64,
}

impl WorldRay {
    fn new(ray: Ray, settings: RawRayPickSettings) -> Self {
        let direction = wide(ray.direction());
        let squared_length = dot(direction, direction);
        Self {
            origin: wide(ray.origin()),
            direction,
            squared_length,
            length: squared_length.sqrt(),
            near: f64::from(settings.near),
            far: f64::from(settings.far),
        }
    }

    fn axial(&self, relative: Wide) -> f64 {
        dot(relative, self.direction) / self.length
    }

    fn pair(
        &self,
        cross_offset: Wide,
        axial: f64,
        distance: f64,
        fraction: f64,
    ) -> Option<ClosestPair> {
        let separation_squared =
            dot(cross_offset, cross_offset) / self.squared_length + (axial - distance).powi(2);
        (separation_squared.is_finite() && distance.is_finite() && fraction.is_finite()).then_some(
            ClosestPair {
                distance,
                separation_squared,
                fraction,
                source_position: None,
            },
        )
    }

    fn point(&self, position: Wide) -> Option<ClosestPair> {
        let relative = sub(position, self.origin);
        let axial = self.axial(relative);
        self.pair(
            cross(relative, self.direction),
            axial,
            axial.clamp(self.near, self.far),
            0.0,
        )
    }

    // Certify a rational interior intersection with the represented ray, even
    // if the rounded segment fraction cannot reconstruct a zero cross product.
    // A nonzero pivot plus three exact product equalities proves all components
    // of c0 + (num/denom)c1 vanish. Uncertain arithmetic falls back, not a hit.
    fn certified_interior_crossing(&self, a: Wide, b: Wide) -> Option<ClosestPair> {
        let relative = exact_difference(a, self.origin)?;
        let delta = exact_difference(b, a)?;
        let c0 = exact_cross(relative, self.direction)?;
        let c1 = exact_cross(delta, self.direction)?;
        let pivot = c1.iter().position(|&v| v != 0.0)?;
        let mut denom = c1[pivot];
        let mut num = -c0[pivot];
        if denom < 0.0 {
            denom = -denom;
            num = -num;
        }
        if !(num > 0.0 && num < denom) || !(0..3).all(|i| equal_products(c0[i], denom, -c1[i], num))
        {
            return None;
        }
        let fraction = num / denom;
        let numerator = [
            exact_linear_numerator(relative[0], delta[0], num, denom)?,
            exact_linear_numerator(relative[1], delta[1], num, denom)?,
            exact_linear_numerator(relative[2], delta[2], num, denom)?,
        ];
        let distance = if let Some(axis) = self.direction.iter().position(|&v| v.abs() == 1.0)
            && self
                .direction
                .iter()
                .enumerate()
                .all(|(i, &v)| i == axis || v == 0.0)
        {
            // On a signed coordinate axis, compare the rational distance to
            // both bounds without rounding, including a closed single cap.
            let axial_numerator = numerator[axis] * self.direction[axis];
            if axial_numerator < exact_product(self.near, denom)?
                || axial_numerator > exact_product(self.far, denom)?
            {
                return None;
            }
            (axial_numerator / denom).clamp(self.near, self.far)
        } else {
            let point = numerator.map(|v| v / denom);
            let distance = self.axial(point);
            // For non-axis directions, only certify strictly away from the
            // interval caps. The margin guards the axial calculation, not radius.
            let magnitude = dot(point.map(f64::abs), self.direction.map(f64::abs)) / self.length;
            let margin = (magnitude + distance.abs() + self.far.abs()) * 64.0 * f64::EPSILON;
            if !(distance > self.near + margin && distance < self.far - margin) {
                return None;
            }
            distance
        };
        let position = Vec3::from_array(
            [
                exact_linear_numerator(a[0], delta[0], num, denom)?,
                exact_linear_numerator(a[1], delta[1], num, denom)?,
                exact_linear_numerator(a[2], delta[2], num, denom)?,
            ]
            .map(|v| (v / denom) as f32),
        );
        (position.is_finite() && distance.is_finite()).then_some(ClosestPair {
            distance,
            separation_squared: 0.0,
            fraction,
            source_position: Some(position),
        })
    }

    fn segment(&self, a: Wide, b: Wide) -> Option<ClosestPair> {
        let relative = sub(a, self.origin);
        let delta = sub(b, a);
        if delta == [0.0; 3] {
            return self.point(a);
        }
        let c0 = cross(relative, self.direction);
        let c1 = cross(delta, self.direction);
        let p0 = self.axial(relative);
        let p1 = self.axial(delta);
        let cross_squared = dot(c1, c1);
        let cross_dot = dot(c0, c1);
        let mut best = None;
        let mut consider = |fraction: f64, fixed_distance: Option<f64>| {
            // Rounded delta reconstruction can erase a represented small
            // endpoint next to a huge one. Evaluate closed endpoints directly.
            let (offset, axial) = if fraction == 0.0 {
                (c0, p0)
            } else if fraction == 1.0 {
                let relative_b = sub(b, self.origin);
                (cross(relative_b, self.direction), self.axial(relative_b))
            } else {
                (interpolate(c0, c1, fraction), p0 + fraction * p1)
            };
            let distance = fixed_distance.unwrap_or_else(|| axial.clamp(self.near, self.far));
            if let Some(candidate) = self.pair(offset, axial, distance, fraction)
                && best.is_none_or(|old| candidate.precedes(old))
            {
                best = Some(candidate);
            }
        };

        // The minimum of the convex squared distance on this rectangle lies
        // at an admissible interior stationary point or on one of four edges.
        if cross_squared > 0.0 {
            let fraction = -cross_dot / cross_squared;
            let axial = p0 + fraction * p1;
            if (0.0..=1.0).contains(&fraction) && (self.near..=self.far).contains(&axial) {
                consider(fraction, None);
            }
        }
        consider(0.0, None);
        consider(1.0, None);
        let denominator = cross_squared / self.squared_length + p1 * p1;
        if denominator > 0.0 {
            for distance in [self.near, self.far] {
                let fraction = (-(cross_dot / self.squared_length + (p0 - distance) * p1)
                    / denominator)
                    .clamp(0.0, 1.0);
                consider(fraction, Some(distance));
            }
        }
        // An exactly certified crossing is a better closest pair than any
        // positive residual left by rounded fraction reconstruction.
        if best.is_none_or(|old| old.separation_squared > 0.0)
            && let Some(exact) = self.certified_interior_crossing(a, b)
        {
            best = Some(exact);
        }
        best
    }
}

impl Frame {
    /// Nearest retained unstyled indexed LineList or PointList hit at an
    /// inclusive world-space radius from a closed forward ray interval.
    ///
    /// Each primitive uses its closest pair with the bounded interval.
    /// Equal separations within a primitive prefer lower ray distance, then
    /// lower endpoint fraction. Across primitives the nearest ray distance
    /// wins, with ties preferring earlier retained draw and index occurrence.
    ///
    /// This validates the entire snapshot, respects active layers, and
    /// measures represented current CPU morph/skin and affine model positions.
    /// What [`Self::clip_planes`] cut away is left out.
    /// Alpha, camera clipping, shader displacement, styled primitives,
    /// triangles, shadow-only draws, particles and splats are not evaluated.
    /// This is a one-off geometric query, not swept-radius entry, framebuffer
    /// visibility, the existing triangle picker, or a prepared acceleration API.
    pub fn pick_raw_ray(
        &self,
        ray: Ray,
        settings: RawRayPickSettings,
    ) -> Result<Option<RawRayPick>, FrameError> {
        self.validate()?;
        let ray = WorldRay::new(ray, settings);
        let max_squared = f64::from(settings.radius).powi(2);
        let mut best: Option<RawRayPick> = None;
        for (draw_index, draw) in self.draws.iter().enumerate() {
            let topology = draw.mesh.topology();
            let indices = draw.mesh.indices();
            if draw.layer_mask & self.layer_mask == 0
                || indices.is_empty()
                || !matches!(topology, Topology::LineList | Topology::PointList)
                || draw.spread().is_some()
            {
                continue;
            }
            let vertices = draw.mesh.vertices();
            let active_skin = draw.skin_index.is_some()
                && draw.mesh.joints().is_some()
                && draw.mesh.weights().is_some();
            let active_morph = draw
                .morph_weights
                .iter()
                .zip(draw.mesh.morph_targets())
                .any(|(&weight, target)| weight != 0.0 && !target.position_deltas.is_empty());
            let posed =
                (active_skin || active_morph).then(|| crate::raster::deform_vertices(self, draw));
            let mut world = Vec::new();
            world
                .try_reserve_exact(vertices.len())
                .map_err(|_| FrameError::Size)?;
            world.resize(vertices.len(), None);
            for &index in indices {
                let i = index as usize;
                if world[i].is_some() {
                    continue;
                }
                let local = posed.as_ref().map_or(vertices[i].position, |p| p[i].0);
                if !local.is_finite() {
                    return Err(FrameError::InvalidBatch);
                }
                let position = draw
                    .model
                    .transform_point(local)
                    .ok_or(FrameError::Transform(draw.node))?;
                world[i] = Some(position);
            }
            let mut admit = |primitive, pair: ClosestPair, position, uv, segment_fraction| {
                if pair.separation_squared <= max_squared
                    && best.is_none_or(|old| pair.distance < old.ray_distance)
                {
                    best = Some(RawRayPick {
                        node: draw.node,
                        draw: draw_index,
                        primitive,
                        position,
                        uv,
                        ray_distance: pair.distance,
                        separation: pair.separation_squared.sqrt(),
                        segment_fraction,
                    });
                }
            };
            match topology {
                Topology::PointList => {
                    for (occurrence, &vertex) in indices.iter().enumerate() {
                        let position = world[vertex as usize].ok_or(FrameError::InvalidBatch)?;
                        if !is_kept(&self.clip_planes, position) {
                            continue;
                        }
                        if let Some(pair) = ray.point(wide(position)) {
                            admit(
                                RawRayPrimitive::Point { occurrence, vertex },
                                pair,
                                position,
                                vertices[vertex as usize].uv,
                                None,
                            );
                        }
                    }
                }
                Topology::LineList => {
                    for (segment, ids) in indices.as_chunks::<2>().0.iter().enumerate() {
                        let [a, b] = [ids[0], ids[1]].map(|i| i as usize);
                        let [Some(a_kept), Some(b_kept)] = [world[a], world[b]] else {
                            return Err(FrameError::InvalidBatch);
                        };
                        let Some([from, to]) = kept_part(&self.clip_planes, a_kept, b_kept) else {
                            continue;
                        };
                        let (a_world, b_world) = (wide(a_kept), wide(b_kept));
                        let way = sub(b_world, a_world);
                        let kept = [
                            if from == 0.0 {
                                a_world
                            } else {
                                interpolate(a_world, way, from)
                            },
                            if to == 1.0 {
                                b_world
                            } else {
                                interpolate(a_world, way, to)
                            },
                        ];
                        if let Some(pair) = ray.segment(kept[0], kept[1]) {
                            let u = if [from, to] == [0.0, 1.0] {
                                pair.fraction
                            } else {
                                from + (to - from) * pair.fraction
                            };
                            let (position, uv) = if u == 0.0 {
                                (Vec3::from_array(a_world.map(|x| x as f32)), vertices[a].uv)
                            } else if u == 1.0 {
                                (Vec3::from_array(b_world.map(|x| x as f32)), vertices[b].uv)
                            } else {
                                let position = pair.source_position.unwrap_or_else(|| {
                                    Vec3::from_array(
                                        interpolate(a_world, sub(b_world, a_world), u)
                                            .map(|x| x as f32),
                                    )
                                });
                                let uv = std::array::from_fn(|i| {
                                    let start = f64::from(vertices[a].uv[i]);
                                    let end = f64::from(vertices[b].uv[i]);
                                    (start + (end - start) * u) as f32
                                });
                                (position, uv)
                            };
                            admit(
                                RawRayPrimitive::Line {
                                    segment,
                                    vertices: [ids[0], ids[1]],
                                },
                                pair,
                                position,
                                uv,
                                Some(u),
                            );
                        }
                    }
                }
                _ => unreachable!("raw topology was admitted above"),
            }
        }
        Ok(best)
    }
}
