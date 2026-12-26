//! Positive historical capability-gap fixture: Nearest intentionally remained level zero.
#[path = "r62_nearest_mip_support/mod.rs"]
mod support;
use tria_render::Texture;

#[test]
fn r62_legacy_nearest_level_zero_and_independent_mip_reference() {
    support::verify_toggle("legacy", Texture::with_cpu_mip_sampling, false);
    support::exercise(
        "legacy",
        |texture| texture.with_cpu_mip_sampling(true),
        false,
    );
}
