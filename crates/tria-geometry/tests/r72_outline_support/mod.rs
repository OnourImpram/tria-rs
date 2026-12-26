use tria_geometry::{MeshData, MorphTarget, Topology};
use tria_math::Vec3;

pub const QUAD: [u32; 6] = [0, 1, 2, 0, 2, 3];
pub const FOLD: [u32; 6] = [0, 1, 2, 1, 0, 3];
pub const QUAD_WIRE: [[usize; 2]; 5] = [[0, 1], [1, 2], [2, 0], [2, 3], [3, 0]];
pub const QUAD_BORDER: [[usize; 2]; 4] = [[0, 1], [1, 2], [2, 3], [3, 0]];
pub const FOLD_WIRE: [[usize; 2]; 5] = [[0, 1], [1, 2], [2, 0], [0, 3], [3, 1]];

pub fn square(s: f32) -> [Vec3; 4] {
    [
        Vec3::ZERO,
        Vec3::new(s, 0., 0.),
        Vec3::new(s, s, 0.),
        Vec3::new(0., s, 0.),
    ]
}

pub fn fold(s: f32) -> [Vec3; 4] {
    [Vec3::ZERO, Vec3::X * s, Vec3::Y * s, Vec3::Z * s]
}

pub fn decorated(positions: &[Vec3], indices: &[u32]) -> MeshData {
    let n = positions.len();
    let mut mesh = MeshData::from_positions(positions.to_vec(), indices.to_vec())
        .unwrap()
        .with_tangents(vec![[1., -0., 0., 1.]; n])
        .unwrap()
        .with_uv1(vec![[0.25, -0.]; n])
        .unwrap()
        .with_colors(vec![[0.25, -0., 0.5, 1.]; n])
        .unwrap()
        .with_skinning(vec![[0, 1, 2, 3]; n], vec![[1., 0., -0., 0.]; n])
        .unwrap()
        .with_morph_targets(vec![MorphTarget {
            name: Some("rest-outline-control".into()),
            position_deltas: vec![[0., 1., -0.]; n],
            ..Default::default()
        }])
        .unwrap();
    mesh.set_source_uv0(Some(vec![[-0., 0.75]; n])).unwrap();
    mesh.validate().unwrap();
    mesh
}

fn append_stream<const N: usize>(out: &mut Vec<u32>, stream: Option<&[[f32; N]]>) {
    out.push(u32::from(stream.is_some()));
    if let Some(stream) = stream {
        out.extend(
            stream
                .iter()
                .flat_map(|value| value.map(f32::to_bits)),
        );
    }
}

fn source_words(mesh: &MeshData) -> Vec<u32> {
    let mut words = mesh.indices().to_vec();
    for v in mesh.vertices() {
        words.extend(v.position.to_array().map(f32::to_bits));
        words.extend(v.normal.to_array().map(f32::to_bits));
        words.extend(v.uv.map(f32::to_bits));
    }
    append_stream(&mut words, mesh.tangents());
    append_stream(&mut words, mesh.uv1());
    append_stream(&mut words, mesh.source_uv0());
    append_stream(&mut words, mesh.colors());
    append_stream(&mut words, mesh.weights());
    if let Some(joints) = mesh.joints() {
        words.extend(joints.iter().flat_map(|j| j.map(u32::from)));
    }
    for target in mesh.morph_targets() {
        append_stream(&mut words, Some(&target.position_deltas));
        append_stream(&mut words, Some(&target.normal_deltas));
        append_stream(&mut words, Some(&target.tangent_deltas));
    }
    words
}

type Segment = [[u32; 3]; 2];

fn position_bits(p: Vec3) -> [u32; 3] {
    p.to_array().map(f32::to_bits)
}

fn raw_segments(mesh: &MeshData) -> Vec<Segment> {
    mesh.validate().unwrap();
    assert_eq!(mesh.topology(), Topology::LineList);
    assert_eq!(mesh.indices().len(), mesh.vertices().len());
    assert_eq!(mesh.primitive_count() * 2, mesh.vertices().len());
    for (i, &index) in mesh.indices().iter().enumerate() {
        assert_eq!(index as usize, i);
    }
    for vertex in mesh.vertices() {
        assert_eq!(position_bits(vertex.normal), [0; 3]);
        assert_eq!(vertex.uv.map(f32::to_bits), [0; 2]);
    }
    assert!(mesh.tangents().is_none());
    assert!(mesh.uv1().is_none());
    assert!(mesh.source_uv0().is_none());
    assert!(mesh.colors().is_none());
    assert!(mesh.joints().is_none());
    assert!(mesh.weights().is_none());
    assert!(mesh.morph_targets().is_empty());
    mesh.vertices()
        .as_chunks::<2>()
        .0
        .iter()
        .map(|pair| pair.map(|v| position_bits(v.position)))
        .collect()
}

fn encode(segments: &[Segment]) -> String {
    if segments.is_empty() {
        return "-".into();
    }
    segments
        .iter()
        .map(|[[ax, ay, az], [bx, by, bz]]| {
            format!("{ax:08x},{ay:08x},{az:08x}>{bx:08x},{by:08x},{bz:08x}")
        })
        .collect::<Vec<_>>()
        .join(";")
}

fn expected(positions: &[Vec3], pairs: &[[usize; 2]]) -> Vec<Segment> {
    pairs
        .iter()
        .map(|pair| pair.map(|i| position_bits(positions[i])))
        .collect()
}

// A measured row includes the complete actual ordered endpoint bits from both
// methods even when the final frozen expected-value assertion will fail.
pub fn observe(
    case: &str,
    source: &MeshData,
    expected_wire: &[[usize; 2]],
    expected_sharp: &[[usize; 2]],
    angle: f32,
) -> bool {
    let before = source.clone();
    let before_words = source_words(source);
    let wire = raw_segments(&source.wireframe().unwrap());
    let sharp = raw_segments(&source.edges(angle).unwrap());
    assert_eq!(source, &before);
    assert_eq!(source_words(source), before_words);
    println!(
        "R72_OUTLINE_ROW case={case} wire={} sharp={} wire_bits={} sharp_bits={} line_layout=true source_exact=true",
        wire.len(),
        sharp.len(),
        encode(&wire),
        encode(&sharp),
    );
    let positions: Vec<_> = source.vertices().iter().map(|v| v.position).collect();
    wire == expected(&positions, expected_wire) && sharp == expected(&positions, expected_sharp)
}
