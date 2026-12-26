//! Explicit native GPU completed display LUT opt-in and portable typed preflight.
#![cfg(not(target_arch = "wasm32"))]
mod r74_display_lut_support;
use r74_display_lut_support::Rejection;
use tria_wgpu::GpuDisplayColorLutError;

#[test]
#[ignore = "requires actual software Vulkan; desired bounded Full1/4 implementation"]
fn r74_gpu_display_lut_desired() {
    r74_display_lut_support::exercise(
        "desired",
        Some(|renderer, source, destination, lut, intensity| {
            renderer
                .apply_display_color_lut(source, destination, lut, intensity)
                .map_err(|e| match e {
                    GpuDisplayColorLutError::UnsupportedTier => Rejection::UnsupportedTier,
                    GpuDisplayColorLutError::InvalidIntensity => Rejection::InvalidIntensity,
                    GpuDisplayColorLutError::InvalidSource => Rejection::InvalidSource,
                    GpuDisplayColorLutError::InvalidDestination => Rejection::InvalidDestination,
                    GpuDisplayColorLutError::ExtentMismatch => Rejection::ExtentMismatch,
                    GpuDisplayColorLutError::Aliased => Rejection::Aliased,
                    GpuDisplayColorLutError::LimitExceeded => Rejection::LimitExceeded,
                    _ => Rejection::Backend,
                })
        }),
    );
}
