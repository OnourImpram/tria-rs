//! A two-dimensional accumulated Coulomb impulse solve.

/// Project a finite impulse into a circular friction bound. Unlike independent
/// component clamps, the result does not depend on the chosen tangent basis.
fn disk(j: [f64; 2], limit: f64) -> [f64; 2] {
    if !j.iter().all(|x| x.is_finite()) {
        return [0.0; 2];
    }
    let length = j[0].hypot(j[1]);
    if length > limit {
        j.map(|x| x * (limit / length))
    } else {
        j
    }
}

/// Tangential effective mass, prepared once per contact before the solver's
/// velocity iterations. The geometry and inverse inertia are constant there.
#[derive(Clone, Copy, Debug)]
pub(crate) struct TangentialMass {
    a: f64,
    b: f64,
    c: f64,
    scale: f64,
    largest: f64,
    regularization: f64,
}

impl TangentialMass {
    pub(crate) fn new(mass: [f32; 3]) -> Option<Self> {
        if !mass.iter().all(|x| x.is_finite()) {
            return None;
        }
        let [a, b, c] = mass.map(f64::from);
        let scale = a.abs().max(b.abs()).max(c.abs());
        if scale == 0.0 || a < 0.0 || c < 0.0 {
            return None;
        }
        // Normalize the matrix first, so singularity checks and the multiplier
        // search work across mass/inertia scales.
        let (a, b, c) = (a / scale, b / scale, c / scale);
        let largest = (a + c) * 0.5 + ((a - c) * 0.5).hypot(b);
        let smallest = (a * c - b * b) / largest;
        if smallest < -1e-5 * largest {
            return None;
        }
        // Numerical rank deficiency rather than an inverse of a zero determinant.
        let regularization = (1e-12 * largest - smallest).max(0.0);
        Some(Self {
            a,
            b,
            c,
            scale,
            largest,
            regularization,
        })
    }
}

/// Solve the coupled tangential impulse update: minimize the local contact
/// kinetic energy subject to the *accumulated* impulse lying in the disk of
/// radius `mu * J_normal`. The 2×2 tangential mass is symmetric. A singular
/// (locked) direction is regularized; an invalid/nonfinite matrix is skipped.
///
/// Only a sliding, anisotropic contact needs the scalar Lagrange-multiplier
/// search. The unconstrained sticking and isotropic sliding cases are direct.
pub(crate) fn update_prepared(
    mass: Option<TangentialMass>,
    speed: [f32; 2],
    old: [f32; 2],
    limit: f64,
) -> [f32; 2] {
    if !(limit > 0.0 && limit.is_finite()) {
        return [0.0; 2];
    }
    let old = old.map(f64::from);
    let fallback = || disk(old, limit).map(|v| v as f32);
    if !speed.iter().all(|x| x.is_finite()) {
        return fallback();
    }
    // The previous accumulated impulse may already satisfy the sticking or
    // sliding KKT condition to f32 precision. Do not repeat a multiplier solve
    // in every sequential iteration if neither normal load nor slip changed.
    let old_len = old[0].hypot(old[1]);
    let [vx, vy] = speed.map(f64::from);
    let speed_len = vx.hypot(vy);
    if old_len <= limit * (1.0 + 2e-7)
        && (speed_len == 0.0
            || (old_len >= limit * (1.0 - 2e-7)
                && old[0] * vx + old[1] * vy <= 0.0
                && (old[0] * vy - old[1] * vx).abs() <= 2e-7 * old_len * speed_len))
    {
        return fallback();
    }
    let Some(TangentialMass {
        a,
        b,
        c,
        scale,
        largest,
        regularization,
    }) = mass
    else {
        return fallback();
    };
    let q = [
        a * old[0] + b * old[1] - f64::from(speed[0]) / scale,
        b * old[0] + c * old[1] - f64::from(speed[1]) / scale,
    ];
    let q_len = q[0].hypot(q[1]);
    if q_len == 0.0 {
        return [0.0; 2];
    }
    let (a, c) = (a + regularization, c + regularization);
    let solve = |lambda: f64, rhs: [f64; 2]| {
        let aa = a + lambda;
        let cc = c + lambda;
        // Scaling here also covers extremely large multipliers for tiny
        // friction radii without overflowing the determinant.
        let s = aa.max(cc);
        let (aa, bb, cc) = (aa / s, b / s, cc / s);
        let [x, y] = rhs.map(|z| z / s);
        let det = aa * cc - bb * bb;
        [(cc * x - bb * y) / det, (aa * y - bb * x) / det]
    };
    let free = solve(0.0, q);
    let result = if free[0].hypot(free[1]) <= limit {
        free
    } else if (a - c).abs() <= 8.0 * f32::EPSILON as f64 && b.abs() <= 8.0 * f32::EPSILON as f64 {
        // Isotropic effective mass (e.g. an unlocked sphere against a plane).
        q.map(|x| x * (limit / q_len))
    } else {
        // KKT boundary: (K+lambda I) j = q, lambda >= 0, |j| = limit.
        // The magnitude decreases monotonically with lambda. These spectral
        // bounds bracket its root; choose the feasible upper endpoint.
        let target = q_len / limit;
        let mut lo = (target - (largest + regularization)).max(0.0);
        let mut hi = target;
        // Safeguarded Newton usually converges in a few 2x2 solves. A
        // bisection fallback bounds work and keeps the result feasible even
        // under a highly anisotropic or numerically rank-deficient mass.
        let mut lambda = lo + (hi - lo) * 0.5;
        let mut chosen = solve(hi, q);
        for _ in 0..28 {
            let j = solve(lambda, q);
            let length = j[0].hypot(j[1]);
            if (length - limit).abs() <= 2e-7 * limit {
                // The public impulses are f32; radial projection removes the
                // final numerical overshoot without futile extra iterations.
                chosen = disk(j, limit);
                break;
            }
            if length > limit {
                lo = lambda;
            } else {
                hi = lambda;
                chosen = j;
            }
            let inverse_j = solve(lambda, j);
            let slope = (j[0] * inverse_j[0] + j[1] * inverse_j[1]) / length;
            let next = lambda + (length - limit) / slope;
            lambda = if next.is_finite() && next > lo && next < hi {
                next
            } else {
                lo + (hi - lo) * 0.5
            };
        }
        chosen
    };
    let result = disk(result, limit).map(|v| v as f32);
    if result.iter().all(|v| v.is_finite()) {
        result
    } else {
        fallback()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn update(mass: [f32; 3], speed: [f32; 2], old: [f32; 2], limit: f64) -> [f32; 2] {
        update_prepared(TangentialMass::new(mass), speed, old, limit)
    }

    #[test]
    fn coupled_sticking_solves_both_effective_mass_equations() {
        let x = update([2.0, 1.0, 3.0], [-3.0, 2.0], [0.0, 0.0], 10.0);
        assert!((2.0 * x[0] + x[1] - 3.0).abs() < 1e-6, "{x:?}");
        assert!((x[0] + 3.0 * x[1] + 2.0).abs() < 1e-6, "{x:?}");
    }

    #[test]
    fn anisotropic_sliding_respects_disk_and_dissipates_energy() {
        let mass = [2.0, 1.0, 3.0];
        let old = [0.2, 0.1];
        let velocity = [-3.0, 2.0];
        let j = update(mass, velocity, old, 0.6);
        assert!((j[0].hypot(j[1]) - 0.6).abs() < 1e-6, "{j:?}");
        let delta = [j[0] - old[0], j[1] - old[1]];
        let response = [2.0 * delta[0] + delta[1], delta[0] + 3.0 * delta[1]];
        let vf = [velocity[0] + response[0], velocity[1] + response[1]];
        // KKT at the friction disk: the final slip opposes the impulse.
        assert!((vf[0] * j[1] - vf[1] * j[0]).abs() < 1e-5, "{vf:?} {j:?}");
        assert!(vf[0] * j[0] + vf[1] * j[1] < 0.0);
        let change = velocity[0] * delta[0]
            + velocity[1] * delta[1]
            + 0.5 * (delta[0] * response[0] + delta[1] * response[1]);
        assert!(change <= 0.0, "energy change {change}");
    }

    #[test]
    fn rotated_mass_and_slip_give_the_same_world_impulse() {
        let (a, b, c) = (2.0, 1.0, 3.0);
        let old = [0.2, -0.1];
        let v = [-3.0, 2.0];
        let given = update([a, b, c], v, old, 0.6);
        let (y, x) = 0.73_f32.sin_cos();
        let local = |u: [f32; 2]| [x * u[0] + y * u[1], -y * u[0] + x * u[1]];
        let world = |u: [f32; 2]| [x * u[0] - y * u[1], y * u[0] + x * u[1]];
        let kx = local([a * x + b * y, b * x + c * y]);
        let ky = local([-a * y + b * x, -b * y + c * x]);
        let other = world(update([kx[0], kx[1], ky[1]], local(v), local(old), 0.6));
        assert!(
            (other[0] - given[0]).hypot(other[1] - given[1]) < 1e-5,
            "{given:?} {other:?}"
        );
    }

    #[test]
    fn randomized_positive_mass_updates_are_bounded_and_dissipative() {
        let mut seed = 0x4422_u32;
        let mut rand = || {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (seed >> 8) as f32 / (1_u32 << 24) as f32
        };
        for i in 0..1500 {
            let theta = rand() * core::f32::consts::TAU;
            let (s, c) = theta.sin_cos();
            let eig1 = 10.0_f32.powf(rand() * 6.0 - 3.0);
            let eig2 = 10.0_f32.powf(rand() * 6.0 - 3.0);
            let a = eig1 * c * c + eig2 * s * s;
            let b = (eig1 - eig2) * c * s;
            let d = eig1 * s * s + eig2 * c * c;
            let limit = 0.1 + rand();
            let angle = rand() * core::f32::consts::TAU;
            let old_size = limit * rand();
            let old = [old_size * angle.cos(), old_size * angle.sin()];
            let v = [rand() * 2.0 - 1.0, rand() * 2.0 - 1.0];
            let j = update([a, b, d], v, old, f64::from(limit));
            assert!(j.iter().all(|v| v.is_finite()) && j[0].hypot(j[1]) <= limit * 1.000001);
            let dx = f64::from(j[0]) - f64::from(old[0]);
            let dy = f64::from(j[1]) - f64::from(old[1]);
            let change = f64::from(v[0]) * dx
                + f64::from(v[1]) * dy
                + 0.5
                    * (f64::from(a) * dx * dx
                        + 2.0 * f64::from(b) * dx * dy
                        + f64::from(d) * dy * dy);
            assert!(
                change < 1e-6,
                "case {i}, energy change {change}; mass {a} {b} {d}"
            );
        }
        let shrunk = update([1.0, 0.0, 1.0], [0.0; 2], [0.5, 0.5], 0.1);
        assert!((shrunk[0].hypot(shrunk[1]) - 0.1).abs() < 1e-6);
    }

    #[test]
    fn tiny_and_rank_deficient_matrices_stay_finite_and_bounded() {
        for scale in [1e-20, 1.0, 1e20] {
            let j = update([scale, scale, scale], [scale, -scale], [0.0, 0.0], 0.4);
            assert!(j.iter().all(|x| x.is_finite()), "{j:?}");
            assert!(j[0].hypot(j[1]) <= 0.400001, "{j:?}");
        }
        assert_eq!(update([0.0; 3], [0.0; 2], [0.5, 0.5], 0.0), [0.0; 2]);
    }
}
