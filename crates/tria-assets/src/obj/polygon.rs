use super::{Corner, Tables, malformed};
use crate::{AssetError, Result, charge};
use tria_math::Vec3;

// Project onto the dominant plane of the Newell normal. All turn tests run in
// f64 so the winding of a thin face is less sensitive to its world position.
fn turn(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

pub(super) fn triangulate(
    face: &[Corner],
    src: &Tables,
    line: usize,
    work: &mut usize,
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
    let mut order: Vec<_> = (0..face.len()).collect();
    let mut out = Vec::with_capacity(face.len() - 2);
    // Ear clipping preserves concavities. The cumulative work budget limits
    // pathological polygons even if a caller raises the global index budget.
    while order.len() > 3 {
        let n = order.len();
        let mut found = false;
        for i in 0..n {
            charge(work, n, "polygon triangulation work")?;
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
