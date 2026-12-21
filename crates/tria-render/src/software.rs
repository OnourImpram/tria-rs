/// Raster vertex in normalized device coordinates and linear RGBA.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RasterVertex {
    /// NDC position: x/y in [-1, 1], z in [0, 1].
    pub position: [f32; 3],
    /// Linear RGBA color in [0, 1].
    pub color: [f32; 4],
}

/// Deterministic CPU reference framebuffer; not a production GPU renderer.
#[derive(Clone, Debug, PartialEq)]
pub struct SoftwareFramebuffer {
    width: u32,
    height: u32,
    pub(crate) color: Vec<[u8; 4]>,
    pub(crate) depth: Vec<f32>,
}

impl SoftwareFramebuffer {
    /// Creates a framebuffer, rejecting zero dimensions and size overflow.
    #[must_use]
    pub fn new(width: u32, height: u32) -> Option<Self> {
        if width == 0 || height == 0 || u64::from(width) * u64::from(height) > 16_777_216 {
            return None;
        }

        let len = (width as usize).checked_mul(height as usize)?;
        let mut color = Vec::new();
        let mut depth = Vec::new();
        color.try_reserve_exact(len).ok()?;
        depth.try_reserve_exact(len).ok()?;
        color.resize(len, [0, 0, 0, 255]);
        depth.resize(len, 1.0);
        Some(Self {
            width,
            height,
            color,
            depth,
        })
    }

    /// Width in pixels.
    #[must_use]
    pub const fn width(&self) -> u32 {
        self.width
    }

    /// Height in pixels.
    #[must_use]
    pub const fn height(&self) -> u32 {
        self.height
    }

    /// RGBA8 pixels in row-major order.
    #[must_use]
    pub fn pixels(&self) -> &[[u8; 4]] {
        &self.color
    }

    /// Depth values in row-major order.
    #[must_use]
    pub fn depth(&self) -> &[f32] {
        &self.depth
    }

    /// Clears color and depth attachments.
    pub fn clear(&mut self, color: [u8; 4], depth: f32) {
        self.color.fill(color);
        self.depth.fill(depth);
    }

    /// Rasterizes a triangle with affine color interpolation and a less-than depth test.
    ///
    /// No homogeneous clipping, perspective correction, blending, MSAA, culling or texturing.
    pub fn draw_triangle(&mut self, a: RasterVertex, b: RasterVertex, c: RasterVertex) -> bool {
        let vertices = [a, b, c];
        let has_non_finite_attribute = vertices.iter().any(|vertex| {
            vertex
                .position
                .iter()
                .chain(vertex.color.iter())
                .any(|value| !value.is_finite())
        });
        if has_non_finite_attribute {
            return false;
        }

        let screen = vertices.map(|vertex| {
            [
                (vertex.position[0] * 0.5 + 0.5) * self.width as f32,
                (0.5 - vertex.position[1] * 0.5) * self.height as f32,
                vertex.position[2],
            ]
        });
        let edge = |p0: [f32; 3], p1: [f32; 3], x: f32, y: f32| {
            (x - p0[0]) * (p1[1] - p0[1]) - (y - p0[1]) * (p1[0] - p0[0])
        };

        let area = edge(screen[0], screen[1], screen[2][0], screen[2][1]);
        if area.abs() <= f32::EPSILON {
            return false;
        }

        let min_x = screen
            .iter()
            .map(|vertex| vertex[0])
            .fold(f32::INFINITY, f32::min)
            .floor()
            .max(0.0) as u32;
        let max_x = screen
            .iter()
            .map(|vertex| vertex[0])
            .fold(f32::NEG_INFINITY, f32::max)
            .ceil()
            .min(self.width as f32) as u32;
        let min_y = screen
            .iter()
            .map(|vertex| vertex[1])
            .fold(f32::INFINITY, f32::min)
            .floor()
            .max(0.0) as u32;
        let max_y = screen
            .iter()
            .map(|vertex| vertex[1])
            .fold(f32::NEG_INFINITY, f32::max)
            .ceil()
            .min(self.height as f32) as u32;

        if min_x >= max_x || min_y >= max_y {
            return false;
        }

        let mut wrote_pixel = false;
        for y in min_y..max_y {
            for x in min_x..max_x {
                let pixel_x = x as f32 + 0.5;
                let pixel_y = y as f32 + 0.5;
                let w0 = edge(screen[1], screen[2], pixel_x, pixel_y) / area;
                let w1 = edge(screen[2], screen[0], pixel_x, pixel_y) / area;
                let w2 = edge(screen[0], screen[1], pixel_x, pixel_y) / area;

                if w0 < 0.0 || w1 < 0.0 || w2 < 0.0 {
                    continue;
                }

                let depth = w0 * screen[0][2] + w1 * screen[1][2] + w2 * screen[2][2];
                if !(0.0..=1.0).contains(&depth) {
                    continue;
                }

                let index = y as usize * self.width as usize + x as usize;
                if depth >= self.depth[index] {
                    continue;
                }

                let mut rgba = [0u8; 4];
                for (channel, output) in rgba.iter_mut().enumerate() {
                    let value =
                        w0 * a.color[channel] + w1 * b.color[channel] + w2 * c.color[channel];
                    *output = (value.clamp(0.0, 1.0) * 255.0).round() as u8;
                }

                self.color[index] = rgba;
                self.depth[index] = depth;
                wrote_pixel = true;
            }
        }

        wrote_pixel
    }

    /// Writes the color attachment as binary PPM (P6), dropping alpha.
    pub fn write_ppm(&self, path: impl AsRef<std::path::Path>) -> std::io::Result<()> {
        use std::io::Write;

        let mut file = std::fs::File::create(path)?;
        write!(file, "P6\n{} {}\n255\n", self.width, self.height)?;
        for pixel in &self.color {
            file.write_all(&pixel[..3])?;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::{RasterVertex, SoftwareFramebuffer};

    fn vertex(position: [f32; 3], color: [f32; 4]) -> RasterVertex {
        RasterVertex { position, color }
    }

    #[test]
    fn draws_triangle() {
        let mut framebuffer = SoftwareFramebuffer::new(32, 32).unwrap();
        let drawn = framebuffer.draw_triangle(
            vertex([-0.8, -0.8, 0.4], [1.0, 0.0, 0.0, 1.0]),
            vertex([0.8, -0.8, 0.4], [0.0, 1.0, 0.0, 1.0]),
            vertex([0.0, 0.8, 0.4], [0.0, 0.0, 1.0, 1.0]),
        );

        assert!(drawn);
        assert!(
            framebuffer
                .pixels()
                .iter()
                .any(|pixel| *pixel != [0, 0, 0, 255])
        );
    }

    #[test]
    fn depth_test_prefers_nearer_triangle() {
        let mut framebuffer = SoftwareFramebuffer::new(16, 16).unwrap();
        let triangle = |depth, color| {
            [
                vertex([-1.0, -1.0, depth], color),
                vertex([1.0, -1.0, depth], color),
                vertex([0.0, 1.0, depth], color),
            ]
        };
        let far = triangle(0.8, [0.0, 0.0, 1.0, 1.0]);
        let near = triangle(0.2, [1.0, 0.0, 0.0, 1.0]);

        framebuffer.draw_triangle(far[0], far[1], far[2]);
        framebuffer.draw_triangle(near[0], near[1], near[2]);
        assert_eq!(framebuffer.pixels()[8 * 16 + 8], [255, 0, 0, 255]);
    }

    #[test]
    fn rejects_degenerate_and_zero_sized_targets() {
        assert!(SoftwareFramebuffer::new(0, 8).is_none());
        let mut framebuffer = SoftwareFramebuffer::new(8, 8).unwrap();
        let vertex = vertex([0.0, 0.0, 0.5], [1.0; 4]);

        assert!(!framebuffer.draw_triangle(vertex, vertex, vertex));
    }
}
