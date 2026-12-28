use super::{Corner, Tables, malformed};
use crate::{AssetError, Result, charge};
use tria_math::Vec3;

// Project onto the dominant plane of the Newell normal. All turn tests run in
// f64 so the winding of a thin face is less sensitive to its world position.
fn turn(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

// Keep the original cumulative ear budget independent from the new pair
// budget. For a successfully clipped n-gon, the old charge is at least
// 4 + ... + n, strictly more than its n(n-3)/2 nonadjacent boundary pairs.
pub(super) struct Work {
    ears: usize,
    crossings: usize,
}

impl Default for Work {
    fn default() -> Self {
        Self {
            ears: 32_000_000,
            crossings: 32_000_000,
        }
    }
}

// The projected coordinates are exact promotions of finite f32 positions.
// Their products are exact in f64, even for subnormals and extreme exponents.
// Using six products instead of coordinate differences avoids losing a small
// represented term before determining the strict orientation sign.
fn orientation_sign([ax, ay]: [f64; 2], [bx, by]: [f64; 2], [cx, cy]: [f64; 2]) -> i8 {
    let terms = [ax * by, bx * cy, cx * ay, -ay * bx, -by * cx, -cy * ax];
    let sum: f64 = terms.iter().sum();
    let magnitude: f64 = terms.iter().map(|v| v.abs()).sum();
    // A conservative summation-error bound certifies an ordinary sign. It
    // is not a geometric tolerance for declaring segments intersecting.
    if sum.abs() > 16.0 * f64::EPSILON * magnitude {
        return if sum > 0.0 { 1 } else { -1 };
    }

    // Six exact scalars require at most six components. Error-free TwoSum
    // grows a nonoverlapping expansion; its largest nonzero term fixes sign.
    let mut expansion = [0.0; 6];
    let mut len = 0;
    for term in terms {
        let previous = expansion;
        let previous_len = len;
        len = 0;
        let mut q = term;
        for &value in &previous[..previous_len] {
            let high = q + value;
            let b = high - q;
            let low = (q - (high - b)) + (value - b);
            if low != 0.0 {
                expansion[len] = low;
                len += 1;
            }
            q = high;
        }
        if q != 0.0 {
            expansion[len] = q;
            len += 1;
        }
    }
    let largest = expansion[..len].last().copied().unwrap_or(0.0);
    if largest > 0.0 {
        1
    } else if largest < 0.0 {
        -1
    } else {
        0
    }
}

fn proper_crossing([a, b]: [[f64; 2]; 2], [c, d]: [[f64; 2]; 2]) -> bool {
    // Inclusive bounds retain interior crossings involving axis-aligned edges.
    if (0..2).any(|k| a[k].max(b[k]) < c[k].min(d[k]) || c[k].max(d[k]) < a[k].min(b[k])) {
        return false;
    }
    orientation_sign(a, b, c) * orientation_sign(a, b, d) < 0
        && orientation_sign(c, d, a) * orientation_sign(c, d, b) < 0
}

fn reject_proper_crossings(plane: &[[f64; 2]], line: usize, remaining: &mut usize) -> Result<()> {
    let n = plane.len();
    // The existing face limit is 256, and triangles bypass this check.
    charge(remaining, n * (n - 3) / 2, "polygon crossing work")?;
    for (i, &a) in plane.iter().enumerate() {
        let b = plane[(i + 1) % n];
        for (j, &c) in plane.iter().enumerate().skip(i + 2) {
            if i == 0 && j == n - 1 {
                continue;
            }
            let d = plane[(j + 1) % n];
            if proper_crossing([a, b], [c, d]) {
                return Err(malformed(line, "self-intersecting polygon"));
            }
        }
    }
    Ok(())
}

pub(super) fn triangulate(
    face: &[Corner],
    src: &Tables,
    line: usize,
    work: &mut Work,
) -> Result<(Vec<[usize; 3]>, Vec3)> {
    let get = |id: usize| src.positions[face[id].position].0.to_array().map(f64::from);
    let mut area = [0.0; 3];
    let origin = get(0);
    for i in 1..face.len() - 1 {
        let a = get(i);
        let b = get(i + 1);
        for (k, value) in area.iter_mut().enumerate() {
            let (u, v) = ((k + 1) % 3, (k + 2) % 3);
            *value +=
                (a[u] - origin[u]) * (b[v] - origin[v]) - (a[v] - origin[v]) * (b[u] - origin[u]);
        }
    }
    let normal = Vec3::new(area[0] as f32, area[1] as f32, area[2] as f32);
    if !normal.is_finite() {
        return Err(AssetError::Invalid("face area overflow"));
    }
    if face.len() == 3 {
        return Ok((vec![[0, 1, 2]], normal));
    }
    let dominant = (0..3).fold(0, |a, b| if area[b].abs() > area[a].abs() { b } else { a });
    if area[dominant] == 0.0 {
        return Err(malformed(line, "zero-area polygon"));
    }
    let winding = area[dominant].signum();
    let plane: Vec<_> = (0..face.len())
        .map(|i| {
            let point = get(i);
            [point[(dominant + 1) % 3], point[(dominant + 2) % 3]]
        })
        .collect();
    reject_proper_crossings(&plane, line, &mut work.crossings)?;
    let mut order: Vec<_> = (0..face.len()).collect();
    let mut out = Vec::with_capacity(face.len() - 2);
    // Ear clipping preserves concavities. The cumulative work budget limits
    // pathological polygons even if a caller raises the global index budget.
    while order.len() > 3 {
        let n = order.len();
        let mut found = false;
        for i in 0..n {
            charge(&mut work.ears, n, "polygon triangulation work")?;
            let a = order[(i + n - 1) % n];
            let b = order[i];
            let c = order[(i + 1) % n];
            let [x, y, z] = [plane[a], plane[b], plane[c]];
            if turn(x, y, z) * winding <= 0. {
                continue;
            }
            if order.iter().any(|&p| {
                p != a
                    && p != b
                    && p != c
                    && turn(x, y, plane[p]) * winding >= 0.
                    && turn(y, z, plane[p]) * winding >= 0.
                    && turn(z, x, plane[p]) * winding >= 0.
            }) {
                continue;
            }
            out.push([a, b, c]);
            order.remove(i);
            found = true;
            break;
        }
        if !found {
            return Err(malformed(line, "cannot triangulate polygon"));
        }
    }
    let [a, b, c] = [order[0], order[1], order[2]];
    if turn(plane[a], plane[b], plane[c]) * winding < 0. {
        return Err(malformed(line, "inconsistent polygon winding"));
    }
    out.push([a, b, c]);
    Ok((out, normal))
}
