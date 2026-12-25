//! Distinguish an unavailable native adapter from a regression before running the CI test suite.
#[cfg(not(target_arch = "wasm32"))]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    use tria_wgpu::{GpuError, Options, RenderTier, Renderer};
    match pollster::block_on(Renderer::headless(Options::default())) {
        Err(GpuError::AdapterUnavailable) => println!("TRIA_ADAPTER_UNAVAILABLE"),
        Err(error) => return Err(error.into()),
        Ok(renderer) => {
            let info = renderer.adapter_info();
            eprintln!("Readback adapter: {:?} ({:?})", info.name, info.backend);
            if renderer.tier() != RenderTier::WebGpuFull {
                return Err("selected adapter is not Tier 0".into());
            }
            println!("TRIA_ADAPTER_AVAILABLE");
        }
    }
    Ok(())
}

#[cfg(target_arch = "wasm32")]
fn main() {}
