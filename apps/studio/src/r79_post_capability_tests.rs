//! Native CPU post-process request retention, without a GPU effectiveness claim.
use super::*;

fn save(out: &Option<std::path::PathBuf>, name: &str, data: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, data).unwrap();
    }
}

fn capture(
    exhibit: &mut Exhibit,
    cfg: PostProcessConfig,
    out: &Option<std::path::PathBuf>,
    name: &str,
) -> (Vec<u8>, String) {
    exhibit.set_post_process(cfg).unwrap();
    let (frame, _) = exhibit
        .frame_sized(128, 96, 0.0, 0.08, 0.08, 1.0, -0.28)
        .unwrap();
    assert_eq!(frame.post_process, cfg);
    assert!(!frame.draws.is_empty());
    assert_eq!(exhibit.selected_name(), "");
    assert!(!exhibit.can_undo() && !exhibit.can_redo());
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&frame).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = exhibit.export_scene_json().unwrap();
    let decoded = SceneDocument::from_json(&doc).unwrap();
    assert_eq!(decoded.post_process, cfg);
    assert_eq!(decoded.time, 0.0);
    save(out, &format!("{name}.rgba"), &pixels);
    save(out, &format!("{name}.json"), doc.as_bytes());
    println!(
        "R79_POST_NATIVE {name} {} {} {} {}",
        cfg.taa_enabled, cfg.ssr_enabled, cfg.volumetric_fog_enabled, cfg.exposure
    );
    (pixels, doc)
}

#[test]
fn r79_native_cpu_advanced_requests_and_effective_exposure() {
    let out = std::env::var_os("TRIA_R79_POST_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let mut exhibit = Exhibit::new(1).unwrap(); // Existing Physical PBR Matrix.
    let base = PostProcessConfig {
        exposure: 1.05,
        taa_enabled: false,
        ssr_enabled: false,
        volumetric_fog_enabled: false,
        ..exhibit.settings.post
    };
    // Non-neutral exposure makes the same HDR post path active in every row.
    let all = PostProcessConfig {
        taa_enabled: true,
        ssr_enabled: true,
        volumetric_fog_enabled: true,
        ..base
    };
    let (before, before_doc) = capture(&mut exhibit, base, &out, "before");
    let (taa, _) = capture(
        &mut exhibit,
        PostProcessConfig {
            taa_enabled: true,
            ..base
        },
        &out,
        "taa",
    );
    let (requested, requested_doc) = capture(&mut exhibit, all, &out, "all-requested");
    let (exposed, _) = capture(
        &mut exhibit,
        PostProcessConfig {
            exposure: 0.2,
            ..all
        },
        &out,
        "exposure-low",
    );
    let (restored, restored_doc) = capture(&mut exhibit, all, &out, "exposure-restored");
    let (after, after_doc) = capture(&mut exhibit, base, &out, "all-off");
    assert_eq!(before, taa);
    assert_eq!(before, requested);
    assert_ne!(before, exposed);
    assert_eq!(requested, restored);
    assert_eq!(requested_doc, restored_doc);
    assert_eq!(before, after);
    assert_eq!(before_doc, after_doc);
    let oracle = r#"{"schema":"tria-r79-native-post-capability-v1","scene":"physical-pbr-matrix","viewport":[128,96],"cpuFallbackOnly":true,"rows":["before","taa","all-requested","exposure-low","exposure-restored","all-off"],"advancedFlagsStored":true,"advancedFullCpuFramesEqual":true,"exposureChangesFullCpuFrame":true,"exactRestore":true}"#;
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R79_POST_CONTROL {oracle}");
}
