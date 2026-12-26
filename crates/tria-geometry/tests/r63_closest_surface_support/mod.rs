//! Independent dyadic/rational closest-surface cases and old geometry controls.
use tria_geometry::{MeshData, Vertex};
use tria_math::Vec3;

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    pub vertices: [[f32; 3]; 3],
    pub query: [f32; 3],
    pub point: [f32; 3],
    pub bary: [f32; 3],
    pub distance2: f64,
}

const XY: [[f32; 3]; 3] = [[0., 0., 0.], [4., 0., 0.], [0., 4., 0.]];
const SLANT: [[f32; 3]; 3] = [[0., 0., 0.], [4., 0., 0.], [0., 3., 4.]];
pub const CASES: [Case; 13] = [
    Case {
        name: "face-positive",
        vertices: XY,
        query: [1., 1., 3.],
        point: [1., 1., 0.],
        bary: [0.5, 0.25, 0.25],
        distance2: 9.,
    },
    Case {
        name: "face-negative",
        vertices: XY,
        query: [1., 1., -2.],
        point: [1., 1., 0.],
        bary: [0.5, 0.25, 0.25],
        distance2: 4.,
    },
    Case {
        name: "edge-ab",
        vertices: XY,
        query: [2., -1., 0.],
        point: [2., 0., 0.],
        bary: [0.5, 0.5, 0.],
        distance2: 1.,
    },
    Case {
        name: "edge-ac",
        vertices: XY,
        query: [-1., 2., 0.],
        point: [0., 2., 0.],
        bary: [0.5, 0., 0.5],
        distance2: 1.,
    },
    Case {
        name: "edge-bc",
        vertices: XY,
        query: [3., 3., 0.],
        point: [2., 2., 0.],
        bary: [0., 0.5, 0.5],
        distance2: 2.,
    },
    Case {
        name: "vertex-a",
        vertices: XY,
        query: [-3., -4., 0.],
        point: [0., 0., 0.],
        bary: [1., 0., 0.],
        distance2: 25.,
    },
    Case {
        name: "vertex-b",
        vertices: XY,
        query: [6., -1., 0.],
        point: [4., 0., 0.],
        bary: [0., 1., 0.],
        distance2: 5.,
    },
    Case {
        name: "vertex-c",
        vertices: XY,
        query: [-1., 6., 0.],
        point: [0., 4., 0.],
        bary: [0., 0., 1.],
        distance2: 5.,
    },
    Case {
        name: "zero-face",
        vertices: XY,
        query: [1., 1., 0.],
        point: [1., 1., 0.],
        bary: [0.5, 0.25, 0.25],
        distance2: 0.,
    },
    Case {
        name: "zero-edge",
        vertices: XY,
        query: [0.5, 0., 0.],
        point: [0.5, 0., 0.],
        bary: [0.875, 0.125, 0.],
        distance2: 0.,
    },
    Case {
        name: "slant-face",
        vertices: SLANT,
        query: [1., -3.25, 4.],
        point: [1., 0.75, 1.],
        bary: [0.5, 0.25, 0.25],
        distance2: 25.,
    },
    Case {
        name: "slant-edge",
        vertices: SLANT,
        query: [2., -3., -4.],
        point: [2., 0., 0.],
        bary: [0.5, 0.5, 0.],
        distance2: 25.,
    },
    Case {
        name: "slant-vertex",
        vertices: SLANT,
        query: [0., 6., 8.],
        point: [0., 3., 4.],
        bary: [0., 0., 1.],
        distance2: 25.,
    },
];
pub fn v([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}

pub fn mesh(positions: &[[f32; 3]], indices: Vec<u32>) -> MeshData {
    MeshData::from_vertices(
        positions
            .iter()
            .map(|&p| Vertex {
                position: v(p),
                normal: Vec3::Z,
                uv: [0., 0.],
            })
            .collect(),
        indices,
    )
    .unwrap()
}
pub fn triangle(case: Case, order: [u32; 3]) -> MeshData {
    mesh(&case.vertices, order.to_vec())
}

// Independent convex projection certificate: expected barycentric point is
// feasible and every triangle vertex lies behind the residual supporting plane.
// All fixtures below make these computations exact as dyadic f64 values.
pub fn assert_analytic(case: Case) {
    let b = case.bary.map(f64::from);
    assert!(b.into_iter().all(|w| w >= 0.) && b.into_iter().sum::<f64>() == 1.);
    let p = case.point.map(f64::from);
    let q = case.query.map(f64::from);
    let residual: [f64; 3] = std::array::from_fn(|k| q[k] - p[k]);
    for (k, &coordinate) in p.iter().enumerate() {
        let reconstructed = (0..3)
            .map(|i| f64::from(case.vertices[i][k]) * b[i])
            .sum::<f64>();
        assert_eq!(reconstructed, coordinate);
    }
    assert_eq!(
        residual.into_iter().map(|x| x * x).sum::<f64>(),
        case.distance2
    );
    for x in case.vertices {
        let dot = (0..3)
            .map(|k| residual[k] * (f64::from(x[k]) - p[k]))
            .sum::<f64>();
        assert!(dot <= 0., "{} invalid supporting plane", case.name);
    }
}

fn word(x: f32) -> String {
    format!("{:08x}", (x + 0.).to_bits())
}
fn words(x: [f32; 3]) -> String {
    x.map(word).join(",")
}
pub fn emit(
    kind: &str,
    case: Case,
    position: [f32; 3],
    bary: [f32; 3],
    distance: f32,
    triangle: usize,
) {
    println!(
        "R63_SURFACE_{kind} case={} point={} bary={} distance={} triangle={triangle}",
        case.name,
        words(position),
        words(bary),
        word(distance)
    );
}

// The two closest triangles deliberately occupy opposite tree partitions.
// Original ordinal zero may be on either side. An unused twenty-fifth vertex is
// exactly the query, so only indexed triangle geometry is eligible.
pub fn stack_mesh(lower_positive: bool) -> MeshData {
    let sign = if lower_positive { 1. } else { -1. };
    let planes = [sign, -9., -7., -5., 5., 7., 9., -sign];
    let mut positions = Vec::new();
    let mut indices = Vec::new();
    for z in planes {
        let i = u32::try_from(positions.len()).unwrap();
        positions.extend([[0., 0., z], [4., 0., z], [0., 4., z]]);
        indices.extend([i, i + 1, i + 2]);
    }
    positions.push([1., 1., 0.]);
    mesh(&positions, indices)
}
