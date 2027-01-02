//! Terrain normals on finite planar ramps must agree with every incident face.
use tria_geometry::{MeshData, MeshError, terrain_from_heightmap};

fn words(rows: &[[f32; 3]]) -> String {
    rows.iter()
        .flatten()
        .map(|value| format!("{:08x}", value.to_bits()))
        .collect::<Vec<_>>()
        .join(" ")
}

fn unit(v: [f64; 3]) -> [f64; 3] {
    let norm = v[0].hypot(v[1]).hypot(v[2]);
    assert!(norm.is_finite() && norm > 0.0);
    v.map(|component| component / norm)
}

fn close(a: [f64; 3], b: [f64; 3]) -> bool {
    a.into_iter().zip(b).all(|(x, y)| (x - y).abs() <= 2e-7)
}

// Verify every authored height, regular grid footprint, UV and index order
// independently of the normal algorithm. Fixtures have exact dyadic sizes.
fn grid(mesh: &MeshData, heights: &[f32], width: u32, depth: u32, sx: f32, sz: f32) {
    mesh.validate().unwrap();
    assert_eq!(mesh.vertices().len(), (width * depth) as usize);
    assert_eq!(
        mesh.triangle_count(),
        ((width - 1) * (depth - 1) * 2) as usize
    );
    let mut indices = Vec::new();
    for z in 0..depth {
        for x in 0..width {
            let vertex = mesh.vertices()[(z * width + x) as usize];
            let u = x as f32 / (width - 1) as f32;
            let v = z as f32 / (depth - 1) as f32;
            assert_eq!(
                vertex.position.to_array(),
                [
                    (u - 0.5) * sx,
                    heights[(z * width + x) as usize],
                    (v - 0.5) * sz
                ]
            );
            assert_eq!(vertex.uv.map(f32::to_bits), [u, v].map(f32::to_bits));
            if x + 1 < width && z + 1 < depth {
                let a = z * width + x;
                indices.extend([a, a + width, a + 1, a + 1, a + width, a + width + 1]);
            }
        }
    }
    assert_eq!(mesh.indices(), indices);
}

fn plane(mesh: &MeshData, normal: [f64; 3], name: &str, width: u32, depth: u32) {
    // The face normal is independently computed from represented positions,
    // not from the authored neighbor stencil or the generated vertex normal.
    for triangle in mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = triangle.map(|i| {
            mesh.vertices()[i as usize]
                .position
                .to_array()
                .map(f64::from)
        });
        let u = std::array::from_fn::<_, 3, _>(|i| b[i] - a[i]);
        let v = std::array::from_fn::<_, 3, _>(|i| c[i] - a[i]);
        let face = unit([
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        ]);
        assert!(close(face, normal), "analytic planar face {name}");
    }
    let rows: Vec<_> = mesh
        .vertices()
        .iter()
        .map(|v| v.normal.to_array())
        .collect();
    let mut mismatch = 0;
    let mut interior_mismatch = 0;
    for (index, row) in rows.iter().enumerate() {
        let x = index as u32 % width;
        let z = index as u32 / width;
        let wide = row.map(f64::from);
        assert!(close(unit(wide), wide));
        if !close(wide, normal) {
            mismatch += 1;
            if x > 0 && x + 1 < width && z > 0 && z + 1 < depth {
                interior_mismatch += 1;
            }
        }
    }
    println!(
        "R112_TERRAIN {name} {} {} {mismatch} {interior_mismatch} {}",
        rows.len(),
        mesh.triangle_count(),
        words(&rows)
    );
    assert_eq!(interior_mismatch, 0, "interior centered stencil");
    assert!(mismatch == 0, "R112_TERRAIN_PLANAR_BOUNDARY_NORMAL");
}

#[test]
fn anisotropic_planar_dual_slope() {
    // World x step=2, world z step=1: h=x+2*z+4, all positions dyadic.
    let heights = [0.0, 2.0, 4.0, 2.0, 4.0, 6.0, 4.0, 6.0, 8.0];
    let mesh = terrain_from_heightmap(&heights, 3, 3, 4.0, 2.0).unwrap();
    grid(&mesh, &heights, 3, 3, 4.0, 2.0);
    plane(&mesh, unit([-1.0, 1.0, -2.0]), "dual", 3, 3);
}

#[test]
fn two_by_two_reflected_single_slope() {
    // Both x neighbors are boundaries: h=-2*x, z gradient is exactly zero.
    let heights = [2.0, -2.0, 2.0, -2.0];
    let mesh = terrain_from_heightmap(&heights, 2, 2, 2.0, 4.0).unwrap();
    grid(&mesh, &heights, 2, 2, 2.0, 4.0);
    plane(&mesh, unit([2.0, 1.0, 0.0]), "reflected", 2, 2);
}

#[test]
fn flat_grid_exact_control() {
    let heights = [3.0; 12];
    let mesh = terrain_from_heightmap(&heights, 3, 4, 4.0, 3.0).unwrap();
    grid(&mesh, &heights, 3, 4, 4.0, 3.0);
    let rows: Vec<_> = mesh
        .vertices()
        .iter()
        .map(|v| v.normal.to_array())
        .collect();
    assert!(
        rows.iter()
            .all(|r| r.map(f32::to_bits) == [0, 0x3f80_0000, 0])
    );
    plane(&mesh, [0.0, 1.0, 0.0], "flat", 3, 4);
}

#[test]
fn nonlinear_interior_centered_stencil_control() {
    // h(index_x,index_z)=x²+2z²; step x=2 and step z=1.
    let heights = [
        0.0, 1.0, 4.0, 9.0, 2.0, 3.0, 6.0, 11.0, 8.0, 9.0, 12.0, 17.0, 18.0, 19.0, 22.0, 27.0,
    ];
    let mesh = terrain_from_heightmap(&heights, 4, 4, 6.0, 3.0).unwrap();
    grid(&mesh, &heights, 4, 4, 6.0, 3.0);
    let mut rows = Vec::new();
    for z in 1..=2 {
        for x in 1..=2 {
            let row = mesh.vertices()[z * 4 + x].normal.to_array();
            // Exact centered differences of the authored quadratic.
            let want = [-f64::from(x as u32), 1.0, -4.0 * f64::from(z as u32)];
            assert!(close(row.map(f64::from), unit(want)));
            rows.push(row);
        }
    }
    println!("R112_TERRAIN interior 4 18 0 0 {}", words(&rows));
}

#[test]
fn invalid_terrain_inputs_control() {
    for result in [
        terrain_from_heightmap(&[0.0; 4], 1, 4, 1.0, 1.0),
        terrain_from_heightmap(&[0.0; 4], 4, 1, 1.0, 1.0),
        terrain_from_heightmap(&[0.0; 3], 2, 2, 1.0, 1.0),
        terrain_from_heightmap(&[0.0; 4], 2, 2, 0.0, 1.0),
        terrain_from_heightmap(&[0.0; 4], 2, 2, 1.0, f32::INFINITY),
    ] {
        assert_eq!(result.err(), Some(MeshError::InvalidPrimitive));
    }
    for bad in [f32::NAN, f32::INFINITY] {
        assert_eq!(
            terrain_from_heightmap(&[0.0, bad, 0.0, 0.0], 2, 2, 1.0, 1.0).err(),
            Some(MeshError::NonFiniteVertex)
        );
    }
    println!("R112_TERRAIN invalid OK 5 InvalidPrimitive 2 NonFiniteVertex");
}
