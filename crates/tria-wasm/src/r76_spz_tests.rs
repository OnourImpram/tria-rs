//! Test-only desired explicit standalone SPZ v3 adoption. Old missing method
//! is a sole E0599; retain the independent prior parser controls separately.
use super::r76_spz_controls::*;
use super::*;

fn load(e: &mut TriaEngine, data: &[u8], cap: u32) -> Result<Vec<u32>> {
    e.load_splats_spz_v3(data, cap)
}

#[test]
fn r76_spz_native_new_adoption_metadata_and_complete_projection() {
    let mut desired = engine();
    let mut prior = engine();
    let blank = desired.render_cpu().unwrap();
    let mut hashes = Vec::new();
    for degree in 0..=3 {
        for aa in [false, true] {
            let data = gzip(&wire(degree, aa));
            let decoded = SplatCloud::parse_spz_v3(&data, 2).unwrap();
            check_numeric(decoded.cloud(), degree);
            // The previously available native data-only parser is the exact
            // independent route to this represented cloud, not another SDK call.
            prior.splat_cloud = Some(decoded.into_cloud());
            prior.stage.splat_batches.clear();
            assert_eq!(load(&mut desired, &data, 2).unwrap(), [2, 3, u32::from(aa)]);
            assert_eq!(desired.splat_sh_degree(), degree);
            assert_eq!(
                desired.splat_cloud.as_ref().unwrap().splats(),
                prior.splat_cloud.as_ref().unwrap().splats()
            );
            assert_eq!(
                desired.splat_cloud.as_ref().unwrap().sh_rest(),
                prior.splat_cloud.as_ref().unwrap().sh_rest()
            );
            assert!(desired.stage.splat_batches.is_empty());
            assert_eq!(desired.render_cpu().unwrap(), blank);
            for z in [4., -4.] {
                view(&mut desired, z);
                view(&mut prior, z);
                assert_eq!(desired.project_splats_batch().unwrap(), 2);
                assert_eq!(prior.project_splats_batch().unwrap(), 2);
                assert_eq!(
                    &*desired.stage.splat_batches[0].splats,
                    &*prior.stage.splat_batches[0].splats
                );
                let image = desired.render_cpu().unwrap();
                assert_ne!(image, blank);
                assert_eq!(image, prior.render_cpu().unwrap());
                hashes.push(hash(&image));
            }
        }
        let at = usize::from(degree) * 4;
        assert_eq!(&hashes[at..at + 2], &hashes[at + 2..at + 4]);
    }
    assert_ne!(hashes[0], hashes[12]);
    println!(
        "R76_SPZ_NATIVE desired=adopt degrees=4 flags=2 views=2 exact_cloud=true full_cpu=true projection_reset=true metadata_only=true hashes={hashes:016x?}"
    );
}
#[test]
fn r76_spz_native_new_atomic_denials_and_perspective_boundary() {
    let mut e = engine();
    assert_eq!(e.load_splats_ply(&ply(2), 2).unwrap(), 2);
    assert_eq!(e.project_splats_batch().unwrap(), 2);
    let before = e.render_cpu().unwrap();
    let good = gzip(&wire(3, true));
    let mut wrong = Vec::new();
    for (at, v) in [(4, 2), (8, 0), (12, 4), (13, 11), (14, 2), (15, 1)] {
        let mut w = wire(3, true);
        w[at] = v;
        wrong.push(gzip(&w));
    }
    let mut rot = wire(3, true);
    rot[48..52].copy_from_slice(&0xdff7_fdff_u32.to_le_bytes());
    wrong.push(gzip(&rot));
    let mut bad_crc = good.clone();
    let at = bad_crc.len() - 8;
    bad_crc[at] ^= 1;
    wrong.push(bad_crc);
    wrong.push(good[..good.len() - 1].to_vec());
    wrong.push([good.as_slice(), good.as_slice()].concat());
    wrong.push([good.as_slice(), b"x"].concat());
    wrong.push(b"not gzip".to_vec());
    for bad in &wrong {
        let state = e.telemetry_json();
        assert!(load(&mut e, bad, 2).is_err());
        assert_eq!(e.telemetry_json(), state);
        assert_eq!(e.splat_sh_degree(), 2);
        assert_eq!(e.render_cpu().unwrap(), before);
        assert_eq!(e.project_splats_batch().unwrap(), 2);
        assert_eq!(e.render_cpu().unwrap(), before);
    }
    for cap in [0, 1, 2_000_001, u32::MAX] {
        let state = e.telemetry_json();
        assert!(load(&mut e, &good, cap).is_err());
        assert_eq!(e.telemetry_json(), state);
        assert_eq!(e.render_cpu().unwrap(), before);
    }
    assert_eq!(load(&mut e, &good, 2).unwrap(), [2, 3, 1]);
    assert!(e.stage.splat_batches.is_empty());
    let eye = [0., 0., 4.];
    let target = [0.; 3];
    let up = [0., 1., 0.];
    e.set_orthographic_camera(&eye, &target, &up, 2., 2., 0.1, 20.)
        .unwrap();
    let state = e.telemetry_json();
    assert!(e.project_splats_batch().is_err());
    assert_eq!(e.telemetry_json(), state);
    assert!(e.stage.splat_batches.is_empty());
    view(&mut e, 4.);
    assert_eq!(e.project_splats_batch().unwrap(), 2);
    let json = e.export_scene_json().unwrap();
    e.import_scene_json(&json).unwrap();
    assert_eq!(e.project_splats_batch().unwrap(), 0);
    assert!(e.splat_cloud.is_none());
    println!(
        "R76_SPZ_NATIVE desired=denials malformed=12 caps=4 atomic=true prior_ply_exact=true restored=true ortho_boundary=true retirement=true"
    );
}
