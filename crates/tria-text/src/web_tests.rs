use super::*;
const FONT: &[u8] = &[
    0, 1, 0, 0, 0, 7, 0, 64, 0, 2, 0, 48, 99, 109, 97, 112, 0, 103, 0, 128, 0, 0, 0, 124, 0, 0, 0,
    52, 103, 108, 121, 102, 11, 117, 8, 129, 0, 0, 0, 176, 0, 0, 0, 92, 104, 101, 97, 100, 97, 204,
    67, 154, 0, 0, 1, 12, 0, 0, 0, 54, 104, 104, 101, 97, 3, 33, 255, 59, 0, 0, 1, 68, 0, 0, 0, 36,
    104, 109, 116, 120, 6, 64, 0, 150, 0, 0, 1, 104, 0, 0, 0, 12, 108, 111, 99, 97, 0, 0, 0, 128,
    0, 0, 1, 116, 0, 0, 0, 16, 109, 97, 120, 112, 0, 8, 0, 16, 0, 0, 1, 132, 0, 0, 0, 32, 0, 0, 0,
    1, 0, 3, 0, 1, 0, 0, 0, 12, 0, 4, 0, 40, 0, 0, 0, 6, 0, 4, 0, 1, 0, 2, 0, 73, 0, 79, 255, 255,
    0, 0, 0, 73, 0, 79, 255, 255, 255, 184, 255, 179, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 100, 0, 0,
    1, 44, 2, 188, 0, 3, 0, 0, 1, 1, 1, 1, 0, 100, 0, 0, 0, 200, 0, 0, 0, 0, 2, 188, 0, 0, 253, 68,
    0, 0, 0, 2, 0, 50, 0, 0, 2, 138, 2, 188, 0, 3, 0, 7, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 50, 0, 0,
    2, 88, 0, 0, 254, 62, 1, 44, 0, 0, 254, 212, 0, 0, 2, 188, 0, 0, 253, 68, 0, 150, 0, 0, 1, 144,
    0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 95, 15, 60, 245, 0, 0, 3, 232, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 188, 2, 188, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0,
    1, 0, 0, 3, 32, 255, 56, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 3, 1, 244, 0, 0, 1, 144, 0, 100, 2, 188, 0, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    36, 0, 0, 0, 92, 0, 1, 0, 0, 0, 3, 0, 16, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0,
];

fn circle(n: usize) -> Vec<[f32; 2]> {
    (0..n)
        .map(|i| {
            let a = i as f32 * std::f32::consts::TAU / n as f32;
            [a.cos() * 0.3 + 0.35, a.sin() * 0.3 + 0.35]
        })
        .collect()
}

#[test]
fn r109_web_native_i_o_and_exact_output_caps() {
    let flat = [1.0, 0.0, 0.0, 0.0];
    let solid = [1.0, 0.2, 0.0, 0.0];
    // The actual V1 Web snapshot matched legacy mesh equality but exposed
    // pixel-grid quantization. Keep exact legacy bytes as an independent
    // historical control; Web correctness is now analytic, not legacy parity.
    for (text, depth, expected_hash) in [
        ("I", 0.0, 0x55df_6474_7cf5_d1ac_u64),
        ("I", 0.2, 0x698b_7754_7c1e_ef98),
        ("O", 0.0, 0xe0d6_614d_ac38_2191),
        ("O", 0.2, 0x36ec_e56d_dd64_8bb0),
    ] {
        let legacy = extrude_text(
            FONT,
            text,
            TextOptions {
                depth,
                ..TextOptions::default()
            },
        )
        .unwrap();
        assert_eq!(attribute_packet_fingerprint(&legacy), expected_hash);
        let got = extrude_web_text(
            FONT,
            text,
            &[1.0, f64::from(depth), 0.0, 0.0],
            OUTPUT_BYTES as f64,
        )
        .unwrap();
        assert_eq!(got.topology(), legacy.topology());
        assert_eq!(got.vertices().len(), legacy.vertices().len());
        assert_eq!(got.indices().len(), legacy.indices().len());
        let expected = if text == "I" {
            [0.1, 0.3, 0.0, 0.7]
        } else {
            [0.05, 0.65, 0.0, 0.7]
        };
        check_world_mesh(&got, text, 1.0, depth, expected);
    }
    let mesh = extrude_web_text(FONT, "I", &solid, 912.0).unwrap();
    assert_eq!(mesh.vertices().len(), 24);
    assert_eq!(mesh.indices().len(), 36);
    assert_eq!(std::mem::size_of::<Vertex>(), 32);
    let err = extrude_web_text(FONT, "I", &solid, 911.0).unwrap_err();
    assert!(err.to_string().contains("output maxBytes"));
    let long = extrude_web_text(FONT, &"I".repeat(1024), &flat, OUTPUT_BYTES as f64).unwrap();
    assert_eq!(long.vertices().len(), 4096);
    assert_eq!(long.indices().len(), 6144);
    let mut work = Budget::new(WORK);
    assert!(
        bounded(
            FONT,
            &"I".repeat(1025),
            &flat,
            OUTPUT_BYTES as f64,
            &mut work
        )
        .is_err()
    );
    assert_eq!(work.attempted, 0);
    assert_eq!(work.units, [0; 6]);
}

#[test]
fn r109_web_work_budget_exact_and_one_under() {
    let opt = [1.0, 0.2, 0.0, 0.0];
    let mut first = Budget::new(WORK);
    let out = bounded(FONT, "I", &opt, 912.0, &mut first).unwrap();
    let exact: usize = first.units.iter().sum();
    let mut again = Budget::new(exact);
    assert_eq!(bounded(FONT, "I", &opt, 912.0, &mut again).unwrap(), out);
    assert_eq!(again.units, first.units);
    assert_eq!(again.left, 0);
    let mut short = Budget::new(exact - 1);
    assert_eq!(
        bounded(FONT, "I", &opt, 912.0, &mut short)
            .unwrap_err()
            .to_string(),
        Phase::Output.reason()
    );
    assert!(short.units.iter().sum::<usize>() < exact);
    assert!(short.units[Phase::Output as usize] < first.units[Phase::Output as usize]);
}

#[test]
fn r109_web_classification_pair_and_containment_accounting() {
    let nested: Vec<Contour> = (0..32)
        .map(|i| {
            let a = i as f32 * 0.01;
            let b = 1.0 - a;
            vec![[a, a], [b, a], [b, b], [a, b]]
        })
        .collect();
    let mut work = Budget::new(WORK);
    let groups = classify(nested.clone(), &mut work).unwrap();
    assert_eq!(groups.len(), 16);
    assert_eq!(groups.iter().map(|g| g.1.len()).sum::<usize>(), 16);
    assert_eq!(work.pairs, 1024);
    assert_eq!(work.containment_edges, 1984);
    let exact = work.units[Phase::Classify as usize];
    let mut exact_work = Budget::new(exact);
    assert_eq!(classify(nested.clone(), &mut exact_work).unwrap(), groups);
    assert_eq!(exact_work.left, 0);
    let mut short = Budget::new(exact - 1);
    assert_eq!(
        classify(nested, &mut short).unwrap_err().to_string(),
        Phase::Classify.reason()
    );
    assert!(short.units[Phase::Classify as usize] < exact);
}

#[test]
fn r109_web_flatten_bridge_ear_limits() {
    let mut work = Budget::new(3);
    let mut pen = BoundedPen {
        pen: FlattenPen {
            segments: 6,
            offset: [0.0, 0.0],
            current: Vec::new(),
            contours: Vec::new(),
            cursor: [0.0, 0.0],
        },
        scale: 1.0,
        budget: &mut work,
        glyph_attempts: 0,
        contour_attempts: 0,
        error: None,
    };
    pen.move_to(0.0, 0.0);
    assert_eq!(pen.pen.current.len(), 1);
    pen.line_to(1.0, 0.0);
    assert_eq!(
        pen.error.as_ref().unwrap().to_string(),
        Phase::Flatten.reason()
    );
    pen.line_to(1.0, 1.0);
    assert_eq!(pen.pen.current.len(), 1);
    assert_eq!(pen.budget.units[Phase::Flatten as usize], 3);

    let outer = vec![[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]];
    let hole = vec![[0.25, 0.25], [0.25, 0.75], [0.75, 0.75], [0.75, 0.25]];
    let mut first = Budget::new(WORK);
    let merged = bridge(&outer, std::slice::from_ref(&hole), &mut first).unwrap();
    let exact = first.units[Phase::Bridge as usize];
    let mut exact_work = Budget::new(exact);
    assert_eq!(
        bridge(&outer, std::slice::from_ref(&hole), &mut exact_work).unwrap(),
        merged
    );
    assert_eq!(exact_work.left, 0);
    let mut short = Budget::new(exact - 1);
    assert_eq!(
        bridge(&outer, &[hole], &mut short).unwrap_err().to_string(),
        Phase::Bridge.reason()
    );

    let points = circle(128);
    let mut first = Budget::new(WORK);
    let triangles = ears(&points, &mut first).unwrap();
    assert_eq!(triangles.len(), 126);
    let exact = first.units[Phase::Ear as usize];
    let mut again = Budget::new(exact);
    assert_eq!(ears(&points, &mut again).unwrap(), triangles);
    assert_eq!(again.left, 0);
    let mut short = Budget::new(exact - 1);
    assert_eq!(
        ears(&points, &mut short).unwrap_err().to_string(),
        Phase::Ear.reason()
    );
}

#[test]
fn r109_web_source_glyf_complexity_rejected_before_draw() {
    let n = 1025;
    let points: Vec<(i16, i16)> = (0..n)
        .map(|i| {
            let a = i as f64 * std::f64::consts::TAU / n as f64;
            (
                (a.cos() * 12000.0).round() as i16,
                (a.sin() * 12000.0).round() as i16,
            )
        })
        .collect();
    let font = super::super::tests::build_minimal_ttf(&points);
    let mut work = Budget::new(WORK);
    let err = bounded(
        &font,
        "I",
        &[1.0, 0.0, 0.0, 0.0],
        OUTPUT_BYTES as f64,
        &mut work,
    )
    .unwrap_err();
    assert!(err.to_string().contains("source point limit"));
    assert_eq!(work.attempted, 0);
    assert_eq!(work.units[Phase::Flatten as usize], 0);
}

// Literal old raw V1 packet FNV-1a64 observations were independently joined
// to the actual provider SHA-256 I/O/depth parity markers. Serialize the
// complete base static attributes (positions, normals, UVs, indices).
fn attribute_packet_fingerprint(mesh: &MeshData) -> u64 {
    let mut hash = 0xcbf2_9ce4_8422_2325_u64;
    let mut feed = |bytes: [u8; 4]| {
        for byte in bytes {
            hash = (hash ^ u64::from(byte)).wrapping_mul(0x0000_0100_0000_01b3);
        }
    };
    assert_eq!(mesh.topology(), tria_geometry::Topology::TriangleList);
    for n in [
        1,
        0,
        mesh.vertices().len() as u32,
        mesh.indices().len() as u32,
        0,
    ] {
        feed(n.to_le_bytes());
    }
    for v in mesh.vertices() {
        for n in v.position.to_array() {
            feed(n.to_le_bytes());
        }
    }
    for v in mesh.vertices() {
        for n in v.normal.to_array() {
            feed(n.to_le_bytes());
        }
    }
    for v in mesh.vertices() {
        for n in v.uv {
            feed(n.to_le_bytes());
        }
    }
    for n in mesh.indices() {
        feed(n.to_le_bytes());
    }
    hash
}

fn check_world_mesh(mesh: &MeshData, text: &str, size: f32, depth: f32, expected: [f32; 4]) {
    assert_eq!(mesh.topology(), tria_geometry::Topology::TriangleList);
    mesh.validate().unwrap();
    let vertices = mesh.vertices();
    let mut bounds = [
        f32::INFINITY,
        f32::NEG_INFINITY,
        f32::INFINITY,
        f32::NEG_INFINITY,
    ];
    for v in vertices {
        let p = v.position;
        bounds[0] = bounds[0].min(p.x);
        bounds[1] = bounds[1].max(p.x);
        bounds[2] = bounds[2].min(p.y);
        bounds[3] = bounds[3].max(p.y);
        assert!((p.z.abs() - depth * 0.5).abs() < 1e-6 * size);
        let n = v.normal;
        assert!((n.x * n.x + n.y * n.y + n.z * n.z - 1.0).abs() < 1e-6);
        assert!(v.uv.into_iter().all(|x| (-1e-6..=1.0 + 1e-6).contains(&x)));
    }
    for (got, normalized) in bounds.into_iter().zip(expected) {
        assert!((got - normalized * size).abs() < 1e-6 * size);
    }
    let mut cap_area = 0.0;
    for i in mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = [
            vertices[i[0] as usize].position,
            vertices[i[1] as usize].position,
            vertices[i[2] as usize].position,
        ];
        if [a, b, c]
            .iter()
            .all(|p| (p.z - depth * 0.5).abs() < 1e-6 * size)
        {
            let twice_area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
            assert!(twice_area > 0.0);
            cap_area += twice_area * 0.5;
            if text == "O" {
                let x = (a.x + b.x + c.x) / (3.0 * size);
                let y = (a.y + b.y + c.y) / (3.0 * size);
                assert!(!(x > 0.2 + 1e-6 && x < 0.5 - 1e-6 && y > 0.15 + 1e-6 && y < 0.55 - 1e-6));
            }
        }
    }
    let area = match text {
        "I" => 0.14,
        "O" => 0.3,
        _ => 0.28,
    };
    assert!((cap_area - area * size * size).abs() < 1e-6 * size * size);
}

#[test]
fn r109_web_design_units_preserve_small_world_geometry() {
    for size in [0.01_f64, 0.125, 1.0, 2.5] {
        for (text, expected) in [
            ("I", [0.1, 0.3, 0.0, 0.7]),
            ("O", [0.05, 0.65, 0.0, 0.7]),
            ("II", [0.1, 0.7, 0.0, 0.7]),
            ("I\nI", [0.1, 0.3, -1.25, 0.7]),
        ] {
            let mesh =
                extrude_web_text(FONT, text, &[size, 0.0, 0.0, 0.0], OUTPUT_BYTES as f64).unwrap();
            check_world_mesh(&mesh, text, size as f32, 0.0, expected);
        }
    }
}
