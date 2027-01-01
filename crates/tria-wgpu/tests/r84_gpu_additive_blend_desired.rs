//! Required explicit native straight-alpha additive mesh profile.
#![cfg(not(target_arch = "wasm32"))]
mod r84_gpu_additive_blend_support;
use tria_wgpu::{GpuAdditiveBlendError, GpuError};

#[test]
#[ignore = "requires actual native software Vulkan Full1/Full4/Tier1"]
fn r84_gpu_additive_blend_desired() {
    r84_gpu_additive_blend_support::run(false, |renderer, frame, target, requests| {
        renderer
            .render_with_additive_blended_draws(frame, target, requests)
            .map_err(|e| match e {
                GpuAdditiveBlendError::TooManyDraws { count } => {
                    assert_eq!(count, requests.len());
                    "TooManyDraws"
                }
                GpuAdditiveBlendError::InvalidDraw { draw_index } => {
                    assert_eq!(draw_index, usize::MAX);
                    "InvalidDraw"
                }
                GpuAdditiveBlendError::DuplicateDraw { draw_index } => {
                    assert_eq!(draw_index, 0);
                    "DuplicateDraw"
                }
                GpuAdditiveBlendError::UnsupportedDraw { draw_index } => {
                    assert_eq!(draw_index, 0);
                    "UnsupportedDraw"
                }
                GpuAdditiveBlendError::UnsupportedTier => "UnsupportedTier",
                GpuAdditiveBlendError::UnsupportedFrame => "UnsupportedFrame",
                GpuAdditiveBlendError::Gpu(GpuError::InvalidTarget) => "InvalidTarget",
                GpuAdditiveBlendError::Gpu(GpuError::Frame(_)) => "Frame",
                other => panic!("unexpected native additive blend error: {other}"),
            })
    });
}

#[test]
fn r84_evidence_phase_isolation_and_exclusive_create() {
    use r84_gpu_additive_blend_support::write_rgba_in;
    use std::io::ErrorKind;
    use std::path::PathBuf;
    use std::time::{SystemTime, UNIX_EPOCH};

    struct TempEvidence(PathBuf);
    impl Drop for TempEvidence {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let path =
        std::env::temp_dir().join(format!("tria-r84-evidence-{}-{nonce}", std::process::id()));
    std::fs::create_dir(&path).unwrap();
    let temp = TempEvidence(path);
    let old = vec![0x31; 64 * 64 * 4];
    let new = vec![0x73; 64 * 64 * 4];
    let mode = "full1";
    let name = "lone";
    let role = "actual";

    let legacy = write_rgba_in(&temp.0, true, mode, name, role, &old).unwrap();
    let desired = write_rgba_in(&temp.0, false, mode, name, role, &new).unwrap();
    assert_eq!(legacy, temp.0.join("legacy/full1-lone-actual.rgba"));
    assert_eq!(desired, temp.0.join("desired/full1-lone-actual.rgba"));
    assert_eq!(std::fs::read(&legacy).unwrap(), old);
    assert_eq!(std::fs::read(&desired).unwrap(), new);

    for (phase, path, retained, conflicting) in
        [(true, &legacy, &old, &new), (false, &desired, &new, &old)]
    {
        let err = write_rgba_in(&temp.0, phase, mode, name, role, conflicting).unwrap_err();
        assert_eq!(err.kind(), ErrorKind::AlreadyExists);
        assert_eq!(&std::fs::read(path).unwrap(), retained);
        assert_eq!(
            std::fs::read_dir(path.parent().unwrap()).unwrap().count(),
            1
        );
    }
    // One same-phase create wins, even if both writers start together.
    let (a, b) = std::thread::scope(|scope| {
        let a = scope.spawn(|| write_rgba_in(&temp.0, true, mode, name, "race", &old));
        let b = scope.spawn(|| write_rgba_in(&temp.0, true, mode, name, "race", &new));
        (a.join().unwrap(), b.join().unwrap())
    });
    let (race, expected, refused) = match (a, b) {
        (Ok(path), Err(err)) => (path, &old, err),
        (Err(err), Ok(path)) => (path, &new, err),
        other => panic!("expected exactly one exclusive writer: {other:?}"),
    };
    assert_eq!(refused.kind(), ErrorKind::AlreadyExists);
    assert_eq!(race, temp.0.join("legacy/full1-lone-race.rgba"));
    assert_eq!(&std::fs::read(race).unwrap(), expected);
    assert_eq!(std::fs::read_dir(temp.0.join("legacy")).unwrap().count(), 2);
    assert_eq!(
        std::fs::read_dir(temp.0.join("desired")).unwrap().count(),
        1
    );
    assert_eq!(std::fs::read_dir(&temp.0).unwrap().count(), 2);
}
