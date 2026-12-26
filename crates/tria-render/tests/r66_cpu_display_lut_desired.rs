//! Additive native CPU display-domain LUT capability, missing on the old API.
mod r66_display_lut_support;
use r66_display_lut_support as support;
use tria_render::{DisplayColorLut, DisplayColorLutError, SoftwareFramebuffer};

fn apply(
    fb: &mut SoftwareFramebuffer,
    lut: &DisplayColorLut<'_>,
    intensity: f32,
    workers: usize,
) -> Result<(), DisplayColorLutError> {
    fb.apply_color_lut(lut, intensity, workers)
}

fn grid(mode: support::Mode, size: usize) -> Vec<[f32; 3]> {
    let mut texels = Vec::with_capacity(size * size * size);
    // Authored table storage is R-fastest, then G, then B. The independent
    // oracle instead evaluates functions directly on original display bytes.
    for b in 0..size {
        for g in 0..size {
            for r in 0..size {
                let v = match mode {
                    support::Mode::Identity => [r, g, b].map(|i| i as f32 / (size - 1) as f32),
                    support::Mode::Permutation => [b as f32, r as f32, g as f32],
                    support::Mode::Products => [(r & g) as f32, (g & b) as f32, (r & g & b) as f32],
                    support::Mode::Curves => {
                        [[0., 0.75, 1.][r], [1., 0.25, 0.][g], [0., 0.25, 1.][b]]
                    }
                };
                texels.push(v);
            }
        }
    }
    texels
}

fn tag(error: DisplayColorLutError) -> &'static str {
    match error {
        DisplayColorLutError::InvalidSize => "InvalidSize",
        DisplayColorLutError::InvalidLength => "InvalidLength",
        DisplayColorLutError::InvalidTexel => "InvalidTexel",
        DisplayColorLutError::InvalidIntensity => "InvalidIntensity",
    }
}

#[test]
fn r66_desired_display_lut_profile() {
    support::exercise(
        "desired",
        |fb, case, workers| {
            let texels = grid(case.mode, case.size);
            let lut = DisplayColorLut::new(case.size, &texels).unwrap();
            apply(fb, &lut, case.intensity, workers).unwrap();
        },
        true,
    );

    let texels = grid(support::Mode::Permutation, 2);
    let lut = DisplayColorLut::new(2, &texels).unwrap();
    let (source, depth) = support::reference_chart(false);
    let expected: Vec<_> = source.iter().map(|p| [p[2], p[0], p[1], p[3]]).collect();
    for (name, workers) in [("zero", 0), ("max", usize::MAX)] {
        let mut fb = support::render_chart(1, false);
        apply(&mut fb, &lut, 1., workers).unwrap();
        support::assert_attachments(&fb, &expected, &depth);
        support::record(&format!("worker-{name}"), &fb);
        println!("R66_LUT_WORKER case={name} rgba=exact depth=exact alpha=exact");
    }
}

#[test]
fn r66_desired_display_lut_identity_codes() {
    let texels = grid(support::Mode::Identity, 2);
    let lut = DisplayColorLut::new(2, &texels).unwrap();
    let products = grid(support::Mode::Products, 2);
    let zero = DisplayColorLut::new(2, &products).unwrap();
    let mut identity_pixels = Vec::new();
    let mut zero_pixels = Vec::new();
    let mut identity_depth = Vec::new();
    let mut zero_depth = Vec::new();
    let sentinels = [0_u32, 0x8000_0000, 1, 0x3ec0_0000, 0x3f80_0000, 0x7fc0_1234];
    for code in 0..=255_u8 {
        let rgba = [code, 255 - code, code ^ 0xa5, code];
        let bits = sentinels[usize::from(code) % sentinels.len()];
        let mut fb = SoftwareFramebuffer::new(1, 1).unwrap();
        fb.clear(rgba, f32::from_bits(bits));
        let mut skipped = fb.clone();
        apply(&mut fb, &lut, 1., 4).unwrap();
        apply(&mut skipped, &zero, 0., 4).unwrap();
        support::assert_attachments(&fb, &[rgba], &[bits]);
        support::assert_attachments(&skipped, &[rgba], &[bits]);
        identity_pixels.push(fb.pixels()[0]);
        identity_depth.push(fb.depth()[0].to_bits());
        zero_pixels.push(skipped.pixels()[0]);
        zero_depth.push(skipped.depth()[0].to_bits());
    }
    support::record_raw("identity-all-codes", &identity_pixels, &identity_depth);
    support::record_raw("zero-all-codes", &zero_pixels, &zero_depth);
    println!("R66_LUT_CODES rows=256 identity=exact zero=exact alpha=exact depth_bits=exact");
}

fn rejection(name: &str, size: usize, texels: &[[f32; 3]], expected: &str) {
    // Compare the borrowed input, including every NaN bit, before/after.
    let source: Vec<_> = texels.iter().map(|rgb| rgb.map(f32::to_bits)).collect();
    let err = match DisplayColorLut::new(size, texels) {
        Ok(_) => panic!("invalid authored LUT accepted: {name}"),
        Err(error) => error,
    };
    assert_eq!(tag(err), expected);
    assert_eq!(
        texels
            .iter()
            .map(|rgb| rgb.map(f32::to_bits))
            .collect::<Vec<_>>(),
        source
    );
    println!("R66_LUT_INVALID case={name} reason={expected} borrowed_exact=true");
}

#[test]
fn r66_desired_display_lut_invalid_atomic() {
    let texels = grid(support::Mode::Identity, 2);
    for (name, n) in [
        ("size-zero", 0),
        ("size-one", 1),
        ("size-high", 66),
        ("size-overflow", usize::MAX),
    ] {
        rejection(name, n, &[], "InvalidSize");
    }
    rejection("length-short", 2, &texels[..7], "InvalidLength");
    let mut long = texels.clone();
    long.push([0.; 3]);
    rejection("length-long", 2, &long, "InvalidLength");
    for (name, value) in [
        ("texel-nan", f32::NAN),
        ("texel-infinite", f32::INFINITY),
        ("texel-negative-infinite", f32::NEG_INFINITY),
        ("texel-negative", -0.01),
        ("texel-high", 1.01),
    ] {
        let mut bad = texels.clone();
        bad[7][2] = value; // Last channel of the last entry, not a prefix-only check.
        rejection(name, 2, &bad, "InvalidTexel");
    }

    let lut = DisplayColorLut::new(2, &texels).unwrap();
    let (rgba, depth) = support::reference_chart(false);
    for (name, intensity) in [
        ("intensity-nan", f32::NAN),
        ("intensity-infinite", f32::INFINITY),
        ("intensity-negative-infinite", f32::NEG_INFINITY),
        ("intensity-negative", -0.01),
        ("intensity-high", 1.01),
    ] {
        let mut fb = support::render_chart(1, false);
        let err = apply(&mut fb, &lut, intensity, 4).unwrap_err();
        assert_eq!(tag(err), "InvalidIntensity");
        support::assert_attachments(&fb, &rgba, &depth);
        support::record(&format!("invalid-{name}"), &fb);
        println!("R66_LUT_INVALID case={name} reason=InvalidIntensity atomic=exact");
    }
}
