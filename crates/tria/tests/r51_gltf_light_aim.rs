//! Independent glTF KHR_lights_punctual orientation witness. Near-antipodal
//! rotations are authored via f64 half angles, not the Tria exporter's aim.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, AssetError, Limits},
    export::{ExportError, GlbExport},
    prelude::*,
};

const NEAR: [[f64; 3]; 7] = [
    [0.001, -0.0003, 1.],
    [-0.0004, 0.0008, 1.],
    [0., 0.0002, 1.],
    [-0.0001, -0.0002, 1.],
    [0.0016, -0.0008, 1.],
    [-0.003, -0.001, 1.],
    [0.008, 0.003, 1.],
];
const ORDINARY: [[f64; 3]; 8] = [
    [0., 0., 1.],
    [0., 0., -1.],
    [1., 0., 0.],
    [-1., 0., 0.],
    [0., 1., 0.],
    [0., -1., 0.],
    [0.3, -0.8, 0.52],
    [-0.7, 0.6, -0.2],
];
const SPOT_POSITION: Vec3 = Vec3::new(-2., 1., 4.);
const POINT_POSITION: Vec3 = Vec3::new(1., 2., 3.);
const TINT: [f32; 3] = [0.25, 0.5, 1.];
const CONE: [f32; 2] = [0.0004, 0.0007];
const TOL: f64 = 2e-6;

fn unit(v: [f64; 3]) -> [f64; 3] {
    let len = v[0].hypot(v[1]).hypot(v[2]);
    v.map(|n| n / len)
}

// Rotate glTF's -Z through the angle between -Z and the expected direction.
// Use f64 atan2, not the exporter's 1+dot construction.
fn rotation(direction: [f64; 3]) -> [f64; 4] {
    let [x, y, z] = unit(direction);
    let sine = x.hypot(y);
    if sine == 0. {
        return if z > 0. {
            [1., 0., 0., 0.]
        } else {
            [0., 0., 0., 1.]
        };
    }
    let (s, c) = (sine.atan2(-z) * 0.5).sin_cos();
    [s * y / sine, -s * x / sine, 0., c]
}
fn fixture(direction: [f64; 3]) -> String {
    let q = rotation(direction);
    format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_lights_punctual"],"extensionsRequired":["KHR_lights_punctual"],
"extensions":{{"KHR_lights_punctual":{{"lights":[
{{"name":"authored sun","type":"directional","color":{TINT:?},"intensity":2}},
{{"name":"authored directional","type":"directional","color":{TINT:?},"intensity":3}},
{{"name":"authored spot","type":"spot","color":{TINT:?},"intensity":4,"range":2000,"spot":{{"innerConeAngle":{},"outerConeAngle":{}}}}},
{{"name":"authored point","type":"point","color":{TINT:?},"intensity":5,"range":17}}]}}}},
"nodes":[{{"name":"light source 0","rotation":{q:?},"extensions":{{"KHR_lights_punctual":{{"light":0}}}}}},
{{"name":"light source 1","rotation":{q:?},"extensions":{{"KHR_lights_punctual":{{"light":1}}}}}},
{{"name":"light source 2","rotation":{q:?},"translation":[-2,1,4],"extensions":{{"KHR_lights_punctual":{{"light":2}}}}}},
{{"name":"light source 3","translation":[1,2,3],"extensions":{{"KHR_lights_punctual":{{"light":3}}}}}}],
"scenes":[{{"nodes":[0,1,2,3]}}],"scene":0}}"#,
        CONE[0], CONE[1]
    )
}
fn glb(json: &str) -> Vec<u8> {
    let mut json = json.as_bytes().to_vec();
    json.resize(json.len().next_multiple_of(4), b' ');
    let total = 20 + json.len();
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend((total as u32).to_le_bytes());
    out.extend((json.len() as u32).to_le_bytes());
    out.extend(b"JSON");
    out.extend(json);
    assert_eq!(out.len(), total);
    out
}
fn error(value: Vec3, direction: [f64; 3]) -> f64 {
    let [x, y, z] = unit(direction);
    (f64::from(value.x) - x)
        .hypot(f64::from(value.y) - y)
        .hypot(f64::from(value.z) - z)
}
fn check_payload(stage: &Stage) {
    let rig = &stage.lights;
    assert_eq!(rig.directionals.len(), 1);
    assert_eq!(rig.spots.len(), 1);
    assert_eq!(rig.points.len(), 1);
    assert_eq!(rig.sun.unwrap().color, TINT.map(|v| 2. * v));
    let dir = rig.directionals[0];
    assert_eq!(dir.radiance(), TINT.map(|v| 3. * v));
    let spot = rig.spots[0];
    assert_eq!(spot.position, SPOT_POSITION);
    assert_eq!(spot.range, 2000.);
    assert_eq!([spot.inner_angle, spot.outer_angle], CONE);
    assert_eq!(spot.color.map(|v| v * spot.intensity), TINT.map(|v| 4. * v));
    let point = rig.points[0];
    assert_eq!(point.position, POINT_POSITION);
    assert_eq!(point.range, 17.);
    assert_eq!(
        point.color.map(|v| v * point.intensity),
        TINT.map(|v| 5. * v)
    );
}
fn errors(stage: &Stage, direction: [f64; 3]) -> [f64; 3] {
    // Tria's directional/sun directions point towards the source, unlike spot.
    [
        error(-stage.lights.sun.unwrap().direction, direction),
        error(-stage.lights.directionals[0].direction, direction),
        error(stage.lights.spots[0].direction, direction),
    ]
}
fn check_import(stage: &Stage, direction: [f64; 3]) {
    check_payload(stage);
    assert!(errors(stage, direction).into_iter().all(|e| e < TOL));
}

#[test]
fn r51_prior_source_light_directions_and_import_budget_are_correct() {
    for direction in NEAR {
        let source = fixture(direction);
        let bytes = glb(&source);
        let json = Imported::gltf(&source, |_| panic!("self-contained light document")).unwrap();
        let binary = Imported::glb(&bytes).unwrap();
        check_import(&json.stage, direction);
        check_import(&binary.stage, direction);
        let limits = Limits {
            max_file_bytes: bytes.len() - 1,
            ..Default::default()
        };
        assert!(matches!(
            assets::load_gltf_with(&bytes, limits, |_| panic!("self-contained")),
            Err(AssetError::Limit("source bytes"))
        ));
        let limits = Limits {
            max_file_bytes: bytes.len(),
            ..limits
        };
        assert!(assets::load_gltf_with(&bytes, limits, |_| panic!("self-contained")).is_ok());
    }
    println!("R51_LIGHT/source rows=7 json=7 glb=7 direct_axes=42 budget=14");
}

#[test]
fn r51_prior_exact_axial_and_ordinary_light_roundtrips_are_correct() {
    for direction in ORDINARY {
        let input = Imported::glb(&glb(&fixture(direction))).unwrap();
        check_import(&input.stage, direction);
        let exported = GlbExport::new(&input.stage).to_bytes().unwrap();
        let back = Imported::glb(&exported).unwrap();
        check_import(&back.stage, direction);
    }
    println!("R51_LIGHT/ordinary rows=8 axes=6 oblique=2 roundtrip=24 payload=true");
}

#[test]
fn r51_prior_zero_and_nonfinite_light_directions_and_ranges_are_named() {
    let mut cases = 0;
    for invalid in [
        Vec3::ZERO,
        Vec3::new(f32::NAN, 0., 1.),
        Vec3::new(0., f32::INFINITY, 1.),
    ] {
        for kind in 0..3 {
            let mut stage = Imported::glb(&glb(&fixture(ORDINARY[6]))).unwrap().stage;
            let node = match kind {
                0 => {
                    stage.lights.sun.as_mut().unwrap().direction = invalid;
                    "lights.sun"
                }
                1 => {
                    stage.lights.directionals[0].direction = invalid;
                    "lights.directionals[0]"
                }
                2 => {
                    stage.lights.spots[0].direction = invalid;
                    "lights.spots[0]"
                }
                _ => unreachable!(),
            };
            let error = GlbExport::new(&stage).to_bytes().unwrap_err();
            assert!(matches!(
                error,
                ExportError::Invalid { node: owner, field: "direction", .. } if owner == node
            ));
            cases += 1;
        }
    }
    for point in [false, true] {
        let mut stage = Imported::glb(&glb(&fixture(ORDINARY[6]))).unwrap().stage;
        let node = if point {
            stage.lights.points[0].range = 0.;
            "lights.points[0]"
        } else {
            stage.lights.spots[0].range = 0.;
            "lights.spots[0]"
        };
        assert!(matches!(
            GlbExport::new(&stage).to_bytes(),
            Err(ExportError::Invalid { node: owner, field: "range", .. }) if owner == node
        ));
    }
    println!("R51_LIGHT/invalid directions={cases} ranges=2");
}

#[test]
fn r51_desired_near_antipodal_light_orientation_survives_glb_export() {
    let mut accepted = 0;
    let mut on_axis = None;
    for (i, direction) in NEAR.into_iter().enumerate() {
        let source = glb(&fixture(direction));
        let imported = Imported::glb(&source).unwrap();
        check_import(&imported.stage, direction);
        let exported = GlbExport::new(&imported.stage).to_bytes().unwrap();
        let back = Imported::glb(&exported).unwrap();
        check_payload(&back.stage);
        let errs = errors(&back.stage, direction);
        let pass = errs.into_iter().all(|e| e < TOL);
        accepted += usize::from(pass);
        println!(
            "R51_LIGHT/case{i} sun={:.9e} directional={:.9e} spot={:.9e} pass={pass}",
            errs[0], errs[1], errs[2]
        );
        if i == 0 {
            // Actual native spot attenuation on the independently expected axis
            // at half range. This is a practical angular witness, not a renderer
            // quality or light-profile comparison.
            let [x, y, z] = unit(direction);
            let target = SPOT_POSITION + Vec3::new(x as f32, y as f32, z as f32) * 1000.;
            let src = imported.stage.lights.spots[0].attenuation_at(target);
            let dst = back.stage.lights.spots[0].attenuation_at(target);
            assert!(src > 0., "source spotlight has no on-axis contribution");
            on_axis = Some((src, dst));
            if let Some(dir) = std::env::var_os("TRIA_R51_WITNESS_DIR") {
                let dir = std::path::PathBuf::from(dir);
                std::fs::write(dir.join("authored-light.glb"), &source).unwrap();
                std::fs::write(dir.join("exported-light.glb"), &exported).unwrap();
            }
        }
    }
    let (src, dst) = on_axis.unwrap();
    println!(
        "R51_LIGHT/desired accepted={accepted} total=7 spot_axis_before={src:.9e} spot_axis_after={dst:.9e}"
    );
    assert_eq!(
        accepted,
        NEAR.len(),
        "R51 desired near-antipodal light axes survive GLB export"
    );
    assert!(
        dst > 0.,
        "R51 desired spotlight contribution preserved on authored axis"
    );
}
