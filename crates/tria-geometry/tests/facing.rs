//! Triangles must turn counter-clockwise seen from outside, or renderers cull them.
use tria_geometry::{
    Bevel, CylinderOptions, ExtrudeOptions, MeshData, Solid, capsule, cone, cylinder, disc,
    extrude_along_curve, extrude_polygon, extrude_shape, extrude_with, icosahedron, lathe,
    polyhedron, rounded_box, surface_nets_sdf, terrain_from_heightmap, torus, torus_knot,
    tube_along_curve,
};
use tria_math::{CatmullRomCurve3, CatmullRomType, Vec3};

/// Share of triangles whose winding agrees with their vertex normals.
fn agreement(mesh: &MeshData) -> f32 {
    let (mut good, mut all) = (0, 0);
    for t in mesh.indices().as_chunks::<3>().0 {
        let v = t.map(|i| mesh.vertices()[i as usize]);
        let face = (v[1].position - v[0].position).cross(v[2].position - v[0].position);
        if face.length() > 1e-9 {
            all += 1;
            good += u32::from(face.dot(v[0].normal + v[1].normal + v[2].normal) > 0.0);
        }
    }
    good as f32 / all as f32
}

fn volume(mesh: &MeshData) -> f32 {
    let corners = |t: &[u32; 3]| t.map(|i| mesh.vertices()[i as usize].position);
    let faces = mesh.indices().as_chunks::<3>().0.iter().map(corners);
    faces.map(|[a, b, c]| a.dot(b.cross(c)) / 6.0).sum()
}

#[test]
fn every_primitive_faces_outward() {
    let path = CatmullRomCurve3::new(
        vec![Vec3::ZERO, Vec3::new(1., 1., 0.), Vec3::new(2., 0., 1.)],
        false,
        CatmullRomType::Centripetal,
    )
    .unwrap();
    let square = [[0., 0.], [1., 0.], [1., 1.], [0., 1.]];
    let one = Vec3::ONE * 1.5;
    let solids = [
        ("cuboid", MeshData::cuboid(1., 1., 1.)),
        ("uv_sphere", MeshData::uv_sphere(1., 24, 12)),
        ("MeshData::torus", MeshData::torus(1., 0.3, 24, 12)),
        ("cylinder", MeshData::cylinder(1., 1., 24)),
        ("MeshData::cone", MeshData::cone(1., 1., 24)),
        ("torus", torus(1., 0.3, 12, 24)),
        ("torus_knot", torus_knot(1., 0.2, 64, 8, 2, 3)),
        ("icosahedron", icosahedron(1., 2)),
        ("cone", cone(1., 1., 24)),
        ("capsule", capsule(0.5, 1., 6, 12)),
        ("lathe", lathe(&[(0., -1.), (1., 0.), (0., 1.)], 24)),
        ("tube", tube_along_curve(&path, 16, 0.2, 8)),
        ("polyhedron", polyhedron(Solid::Dodecahedron, 1., 2)),
        ("rounded_box", rounded_box(1., 1., 1., 0.2, 3)),
        ("extrude_shape", extrude_shape(&square, &[], 1.)),
        ("extrude_polygon", extrude_polygon(&square, 1.)),
        (
            "extrude_with",
            extrude_with(
                &square,
                &[],
                &ExtrudeOptions {
                    bevel: Some(Bevel::default()),
                    ..Default::default()
                },
            ),
        ),
        (
            "extrude_along_curve",
            extrude_along_curve(&[[0., 0.], [0.2, 0.], [0., 0.2]], &[], &path, 16),
        ),
        (
            "cylinder slice",
            cylinder(&CylinderOptions {
                top: 0.5,
                sweep: 2.,
                ..Default::default()
            }),
        ),
        (
            "surface_nets",
            surface_nets_sdf(|p| p.length() - 1., -one, one, 16),
        ),
    ];
    let mut wrong = Vec::new();
    for (name, mesh) in solids {
        let mesh = mesh.unwrap();
        let (share, volume) = (agreement(&mesh), volume(&mesh));
        if share < 0.999 || volume <= 0.0 {
            wrong.push(format!("{name}: {share} of faces agree, volume {volume}"));
        }
    }
    for (name, mesh, up) in [
        ("plane", MeshData::plane(1., 1.), Vec3::Z),
        ("disc", disc(1., 12), Vec3::Z),
        (
            "terrain",
            terrain_from_heightmap(&[0.; 16], 4, 4, 1., 1.),
            Vec3::Y,
        ),
    ] {
        let mesh = mesh.unwrap();
        if agreement(&mesh) < 0.999 || mesh.vertices()[0].normal.dot(up) < 0.999 {
            wrong.push(name.to_owned());
        }
    }
    assert!(wrong.is_empty(), "{wrong:#?}");
}
