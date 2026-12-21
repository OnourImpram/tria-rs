//! Render a still with no display server. Arg 1 selects the binary PPM path.
use std::{
    error::Error,
    fs::File,
    io::{BufWriter, Write},
};
use tria_wgpu::{
    Options, Renderer,
    demo::{Orbit, Orrery},
};

fn main() -> Result<(), Box<dyn Error>> {
    let path = std::env::args_os()
        .nth(1)
        .unwrap_or_else(|| "orrery.ppm".into());
    let mut renderer = pollster::block_on(Renderer::headless(Options {
        sample_count: 4,
        shadow_size: 2048,
        ..Default::default()
    }))?;
    let (width, height) = (1280, 800);
    let frame = Orrery::new()?.frame(width as f32 / height as f32, 0.0, Orbit::default())?;
    let image = renderer.render_to_rgba(&frame, width, height)?;
    let mut output = BufWriter::new(File::create(&path)?);
    writeln!(output, "P6\n{width} {height}\n255")?;
    for pixel in image.rgba.as_chunks::<4>().0 {
        output.write_all(&pixel[..3])?;
    }
    output.flush()?;
    println!(
        "Rendered {path:?} using {:?} with {:?}",
        renderer.adapter_info(),
        image.stats
    );
    Ok(())
}
