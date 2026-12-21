//! Minimal example of the Tria.rs rendering API.
use tria_render::{RasterVertex, SoftwareFramebuffer};

fn main() -> std::io::Result<()> {
    let mut framebuffer = SoftwareFramebuffer::new(640, 480).expect("valid target dimensions");
    framebuffer.clear([18, 22, 32, 255], 1.0);

    let a = RasterVertex {
        position: [-0.75, -0.65, 0.35],
        color: [1.0, 0.15, 0.1, 1.0],
    };
    let b = RasterVertex {
        position: [0.75, -0.65, 0.35],
        color: [0.1, 0.9, 0.3, 1.0],
    };
    let c = RasterVertex {
        position: [0.0, 0.75, 0.35],
        color: [0.15, 0.35, 1.0, 1.0],
    };

    framebuffer.draw_triangle(a, b, c);
    framebuffer.write_ppm("tria-software-triangle.ppm")
}
