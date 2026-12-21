//! Packed-batch WASM benchmark workloads matching the `tria-bench-harness-v1`
//! (`batch_sweep_bench.mjs`) contract. All persistent scene, instance, and particle
//! buffers stay resident in Rust/WASM memory across frames.

use std::cell::RefCell;

use tria::math::{Mat4, Quat, Vec3};
use tria::scene::{Node, Scene, Transform};
use wasm_bindgen::prelude::*;

const N_NODES: usize = 10_000;
const N_INST: usize = 10_000;
const N_PART: usize = 100_000;
const MAX_SCRATCH_CURVES: usize = 4096;

/// Deterministic Mulberry32 PRNG identical to `batch_sweep_bench.mjs`.
struct Mulberry32 {
    state: u32,
}

impl Mulberry32 {
    fn new(seed: u32) -> Self {
        Self { state: seed }
    }

    fn next_f64(&mut self) -> f64 {
        self.state = self.state.wrapping_add(0x6d2b_79f5);
        let mut t = (self.state ^ (self.state >> 15)).wrapping_mul(1 | self.state);
        t = (t.wrapping_add((t ^ (t >> 7)).wrapping_mul(61 | t))) ^ t;
        f64::from(t ^ (t >> 14)) / 4_294_967_296.0
    }

    fn range_f32(&mut self, lo: f32, hi: f32) -> f32 {
        (f64::from(lo) + f64::from(hi - lo) * self.next_f64()) as f32
    }
}

/// Bit-exact IEEE-754 f64 CSS cubic-bezier 1D solver matching `batch_sweep_bench.mjs::sampleCurve1D`.
#[inline(always)]
pub(crate) fn solve_cubic_bezier_1d(t: f64, x1: f64, y1: f64, x2: f64, y2: f64) -> f64 {
    if t <= 0.0 {
        return 0.0;
    }
    if t >= 1.0 {
        return 1.0;
    }
    let cx = 3.0 * x1;
    let bx = 3.0 * (x2 - x1) - cx;
    let ax = 1.0 - cx - bx;
    let cy = 3.0 * y1;
    let by = 3.0 * (y2 - y1) - cy;
    let ay = 1.0 - cy - by;
    let mut u = t;
    for _ in 0..8 {
        let x = ((ax * u + bx) * u + cx) * u - t;
        if x.abs() < 1e-12 {
            return ((ay * u + by) * u + cy) * u;
        }
        let d = (3.0 * ax * u + 2.0 * bx) * u + cx;
        if d.abs() < 1e-12 {
            break;
        }
        u -= x / d;
        if !(0.0..=1.0).contains(&u) {
            break;
        }
    }
    let mut lo = 0.0_f64;
    let mut hi = 1.0_f64;
    u = t;
    for _ in 0..52 {
        let x = ((ax * u + bx) * u + cx) * u;
        if x < t {
            lo = u;
        } else if x > t {
            hi = u;
        } else {
            break;
        }
        u = 0.5 * (lo + hi);
        if hi - lo < 1e-13 {
            break;
        }
    }
    ((ay * u + by) * u + cy) * u
}

/// Packed 1D CSS cubic-bezier batch evaluator (`5` `f64`s per curve: `[t, x1, y1, x2, y2]`).
///
/// Returns one `f64` per curve with exact IEEE-754 parity against Three.js / `rust-anything`.
#[wasm_bindgen]
#[must_use]
pub fn sample_curves_batch(params: &[f64]) -> Vec<f64> {
    let count = params.len() / 5;
    let mut out = Vec::with_capacity(count);
    for chunk in params.as_chunks::<5>().0 {
        out.push(solve_cubic_bezier_1d(
            chunk[0], chunk[1], chunk[2], chunk[3], chunk[4],
        ));
    }
    out
}

/// Packed 3D cubic Bezier batch evaluator (`13` `f64`s per curve: `[t, p0..p3]`).
///
/// Returns `N * 3` `f64`s (`[x, y, z, ...]`).
#[wasm_bindgen]
#[must_use]
pub fn bezier3d_batch(params: &[f64]) -> Vec<f64> {
    let count = params.len() / 13;
    let mut out = Vec::with_capacity(count * 3);
    for c in params.as_chunks::<13>().0 {
        let t = c[0];
        let inv = 1.0 - t;
        let inv2 = inv * inv;
        let t2 = t * t;
        let k0 = inv2 * inv;
        let k1 = 3.0 * inv2 * t;
        let k2 = 3.0 * inv * t2;
        let k3 = t2 * t;
        out.push(k0 * c[1] + k1 * c[4] + k2 * c[7] + k3 * c[10]);
        out.push(k0 * c[2] + k1 * c[5] + k2 * c[8] + k3 * c[11]);
        out.push(k0 * c[3] + k1 * c[6] + k2 * c[9] + k3 * c[12]);
    }
    out
}

/// Persistent WASM-resident state for the 10k-node traversal, 10k-instance update,
/// and 100k-particle simulation benchmarks.
struct BenchResidentState {
    flat_scene: Scene,
    hier_scene: Scene,
    inst_pos: Vec<f32>,
    inst_speed: Vec<f32>,
    inst_matrices: Vec<f32>,
    p_x: Vec<f32>,
    p_y: Vec<f32>,
    p_z: Vec<f32>,
    v_x: Vec<f32>,
    v_y: Vec<f32>,
    v_z: Vec<f32>,
    curve_in: Vec<f64>,
    curve_out: Vec<f64>,
    bezier3d_in: Vec<f64>,
    bezier3d_out: Vec<f64>,
}

impl BenchResidentState {
    fn new() -> Self {
        // 1. 10,000-node flat scene built on real `tria::scene::Scene`
        let mut flat_scene = Scene::new();
        let flat_root = flat_scene.add_root(Node::new("flat_root")).unwrap();
        for i in 0..N_NODES {
            let mut node = Node::new("");
            node.transform_mut().set_translation(Vec3::new(
                ((i % 100) as i32 - 50) as f32,
                ((i / 100) as i32 - 50) as f32,
                -20.0,
            ));
            let _ = flat_scene.add_child(flat_root, node);
        }

        // 2. 10,000-node depth-4 hierarchical scene (fanout 10, seed 18707)
        let mut hier_scene = Scene::new();
        let hier_root = hier_scene.add_root(Node::new("hier_root")).unwrap();
        {
            let mut rng = Mulberry32::new(18707);
            let mut queue = std::collections::VecDeque::new();
            queue.push_back(hier_root);
            let mut created = 0usize;
            while created < N_NODES {
                let Some(parent) = queue.pop_front() else {
                    break;
                };
                let fanout = 10.min(N_NODES - created);
                for _ in 0..fanout {
                    let pos = Vec3::new(
                        rng.range_f32(-2.0, 2.0),
                        rng.range_f32(-2.0, 2.0),
                        rng.range_f32(-2.0, 2.0),
                    );
                    let axis = Vec3::new(
                        rng.range_f32(-1.0, 1.0),
                        rng.range_f32(-1.0, 1.0),
                        rng.range_f32(-1.0, 1.0),
                    )
                    .try_normalize()
                    .unwrap_or(Vec3::Y);
                    let angle = rng.range_f32(-0.5, 0.5);
                    let rot = Quat::from_axis_angle(axis, angle).unwrap_or(Quat::IDENTITY);
                    let s = rng.range_f32(0.9, 1.1);
                    let mut node = Node::new("");
                    *node.transform_mut() = Transform::new(pos, rot, Vec3::new(s, s, s));
                    if let Ok(id) = hier_scene.add_child(parent, node) {
                        queue.push_back(id);
                    }
                    created += 1;
                }
            }
        }

        // 3. 10,000 instances (seed 18708)
        let mut inst_pos = vec![0.0_f32; N_INST * 3];
        let mut inst_speed = vec![0.0_f32; N_INST];
        {
            let mut rng = Mulberry32::new(18708);
            for i in 0..N_INST {
                inst_pos[i * 3] = rng.range_f32(-50.0, 50.0);
                inst_pos[i * 3 + 1] = rng.range_f32(-10.0, 10.0);
                inst_pos[i * 3 + 2] = rng.range_f32(-50.0, 50.0);
                inst_speed[i] = rng.range_f32(0.2, 2.0);
            }
        }
        let inst_matrices = vec![0.0_f32; N_INST * 16];

        let mut p_x = vec![0.0_f32; N_PART];
        let mut p_y = vec![0.0_f32; N_PART];
        let mut p_z = vec![0.0_f32; N_PART];
        let mut v_x = vec![0.0_f32; N_PART];
        let mut v_y = vec![0.0_f32; N_PART];
        let mut v_z = vec![0.0_f32; N_PART];
        init_particles(&mut p_x, &mut p_y, &mut p_z, &mut v_x, &mut v_y, &mut v_z);

        Self {
            flat_scene,
            hier_scene,
            inst_pos,
            inst_speed,
            inst_matrices,
            p_x,
            p_y,
            p_z,
            v_x,
            v_y,
            v_z,
            curve_in: vec![0.0_f64; MAX_SCRATCH_CURVES * 5],
            curve_out: vec![0.0_f64; MAX_SCRATCH_CURVES],
            bezier3d_in: vec![0.0_f64; MAX_SCRATCH_CURVES * 13],
            bezier3d_out: vec![0.0_f64; MAX_SCRATCH_CURVES * 3],
        }
    }
}

fn init_particles(
    p_x: &mut [f32],
    p_y: &mut [f32],
    p_z: &mut [f32],
    v_x: &mut [f32],
    v_y: &mut [f32],
    v_z: &mut [f32],
) {
    let mut rng = Mulberry32::new(18709);
    for i in 0..N_PART {
        p_x[i] = rng.range_f32(-25.0, 25.0);
        p_y[i] = rng.range_f32(0.0, 50.0);
        p_z[i] = rng.range_f32(-25.0, 25.0);
        v_x[i] = rng.range_f32(-5.0, 5.0);
        v_y[i] = rng.range_f32(-5.0, 10.0);
        v_z[i] = rng.range_f32(-5.0, 5.0);
    }
}

thread_local! {
    static BENCH_STATE: RefCell<Option<BenchResidentState>> = const { RefCell::new(None) };
}

/// Resets the resident 100,000-particle SoA benchmark buffers to deterministic seed `18709`.
#[wasm_bindgen]
pub fn reset_particles_100k() {
    with_bench(|st| {
        init_particles(
            &mut st.p_x,
            &mut st.p_y,
            &mut st.p_z,
            &mut st.v_x,
            &mut st.v_y,
            &mut st.v_z,
        );
    });
}

fn with_bench<R>(f: impl FnOnce(&mut BenchResidentState) -> R) -> R {
    BENCH_STATE.with(|cell| {
        let mut guard = cell.borrow_mut();
        let state = guard.get_or_insert_with(BenchResidentState::new);
        f(state)
    })
}

/// Traverses a persistent 10,000-node flat `tria::scene::Scene` and returns the sum of world X translations.
#[wasm_bindgen]
#[must_use]
pub fn traverse_flat_10k() -> f64 {
    with_bench(|st| {
        let mut sum = 0.0_f64;
        let _ = st.flat_scene.visit_world(|wn, _| {
            if wn.parent.is_some() {
                sum += f64::from(wn.world.elements[12]);
            }
        });
        sum
    })
}

/// Traverses a persistent 10,000-node depth-4 hierarchical `tria::scene::Scene` and returns the sum of world X translations.
#[wasm_bindgen]
#[must_use]
pub fn traverse_hier_10k() -> f64 {
    with_bench(|st| {
        let mut sum = 0.0_f64;
        let _ = st.hier_scene.visit_world(|wn, _| {
            if wn.parent.is_some() {
                sum += f64::from(wn.world.elements[12]);
            }
        });
        sum
    })
}

/// Updates all 10,000 instance world matrices inside WASM linear memory using `tria::math::Mat4`
/// and returns the X-translation checksum. Use [`bench_instances_ptr`] for zero-copy readback.
#[wasm_bindgen]
#[must_use]
pub fn update_instances_10k(time: f32) -> f64 {
    with_bench(|st| {
        let mut sum = 0.0_f64;
        for i in 0..N_INST {
            let i3 = i * 3;
            let sp = st.inst_speed[i];
            let angle = time * sp;
            let (s, c) = angle.sin_cos();
            let px = st.inst_pos[i3];
            let py = st.inst_pos[i3 + 1] + (angle + (i as f32) * 0.01).sin() * 2.0;
            let pz = st.inst_pos[i3 + 2];

            // Column-major Y-rotation + translation matrix (exact match to Mat4::from_trs)
            let mat = Mat4 {
                elements: [
                    c, 0.0, -s, 0.0, 0.0, 1.0, 0.0, 0.0, s, 0.0, c, 0.0, px, py, pz, 1.0,
                ],
            };
            let base = i * 16;
            st.inst_matrices[base..base + 16].copy_from_slice(&mat.elements);
            sum += f64::from(mat.elements[12]);
        }
        sum
    })
}

/// Returns the byte offset of the resident 10,000-instance `Float32Array` (`160,000` floats)
/// inside WASM linear memory for zero-copy JS `Float32Array` transfer.
#[wasm_bindgen]
#[must_use]
pub fn bench_instances_ptr() -> usize {
    with_bench(|st| st.inst_matrices.as_ptr() as usize)
}

/// Returns the byte offset of the resident `Float64Array` input scratch buffer for 1D curves (`4096 * 5` f64s).
#[wasm_bindgen]
#[must_use]
pub fn bench_curve_in_ptr() -> usize {
    with_bench(|st| st.curve_in.as_ptr() as usize)
}

/// Returns the byte offset of the resident `Float64Array` output scratch buffer for 1D curves (`4096` f64s).
#[wasm_bindgen]
#[must_use]
pub fn bench_curve_out_ptr() -> usize {
    with_bench(|st| st.curve_out.as_ptr() as usize)
}

/// Evaluates `count` 1D cubic-bezier curves in-place from the resident input scratch buffer
/// into the resident output scratch buffer with zero allocations.
#[wasm_bindgen]
pub fn sample_curves_scratch(count: usize) {
    let n = count.min(MAX_SCRATCH_CURVES);
    with_bench(|st| {
        let inp = &st.curve_in[..n * 5];
        let out = &mut st.curve_out[..n];
        for (dst, c) in out.iter_mut().zip(inp.as_chunks::<5>().0.iter()) {
            *dst = solve_cubic_bezier_1d(c[0], c[1], c[2], c[3], c[4]);
        }
    });
}

/// Returns the byte offset of the resident `Float64Array` input scratch buffer for 3D Beziers (`4096 * 13` f64s).
#[wasm_bindgen]
#[must_use]
pub fn bench_bezier3d_in_ptr() -> usize {
    with_bench(|st| st.bezier3d_in.as_ptr() as usize)
}

/// Returns the byte offset of the resident `Float64Array` output scratch buffer for 3D Beziers (`4096 * 3` f64s).
#[wasm_bindgen]
#[must_use]
pub fn bench_bezier3d_out_ptr() -> usize {
    with_bench(|st| st.bezier3d_out.as_ptr() as usize)
}

/// Evaluates `count` 3D cubic Bezier points in-place from the resident input scratch buffer
/// into the resident output scratch buffer with zero allocations.
#[wasm_bindgen]
pub fn bezier3d_scratch(count: usize) {
    let n = count.min(MAX_SCRATCH_CURVES);
    with_bench(|st| {
        let inp = &st.bezier3d_in[..n * 13];
        let out = &mut st.bezier3d_out[..n * 3];
        for (dst, c) in out
            .as_chunks_mut::<3>()
            .0
            .iter_mut()
            .zip(inp.as_chunks::<13>().0.iter())
        {
            let t = c[0];
            let inv = 1.0 - t;
            let inv2 = inv * inv;
            let t2 = t * t;
            let k0 = inv2 * inv;
            let k1 = 3.0 * inv2 * t;
            let k2 = 3.0 * inv * t2;
            let k3 = t2 * t;
            dst[0] = k0 * c[1] + k1 * c[4] + k2 * c[7] + k3 * c[10];
            dst[1] = k0 * c[2] + k1 * c[5] + k2 * c[8] + k3 * c[11];
            dst[2] = k0 * c[3] + k1 * c[6] + k2 * c[9] + k3 * c[12];
        }
    });
}

/// Steps 100,000 WASM-resident SoA particles with gravity, drag, and ground bounce;
/// returns the sum of Y coordinates.
#[wasm_bindgen]
#[must_use]
pub fn step_particles_100k(dt: f32) -> f64 {
    with_bench(|st| {
        let gravity = -9.81_f32 * dt;
        let drag = 0.995_f32;
        let mut sum = 0.0_f64;
        for ((px, vx), ((py, vy), (pz, vz))) in st.p_x.iter_mut().zip(st.v_x.iter_mut()).zip(
            st.p_y
                .iter_mut()
                .zip(st.v_y.iter_mut())
                .zip(st.p_z.iter_mut().zip(st.v_z.iter_mut())),
        ) {
            let nvx = *vx * drag;
            let mut nvy = (*vy + gravity) * drag;
            let nvz = *vz * drag;
            let nx = *px + nvx * dt;
            let mut ny = *py + nvy * dt;
            let nz = *pz + nvz * dt;
            if ny < 0.0 {
                ny = -ny;
                nvy = -nvy * 0.6;
            }
            *px = nx;
            *py = ny;
            *pz = nz;
            *vx = nvx;
            *vy = nvy;
            *vz = nvz;
            sum += f64::from(ny);
        }
        sum
    })
}
