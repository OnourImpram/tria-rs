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

    #[test]
    fn cpu_reference_renders_multilight_physical_csm_splats_particles_lines_and_tonemap() {
        use std::sync::Arc;
        use tria_geometry::{MeshData, Vertex};
        use tria_math::{Mat4, Vec3};
        use tria_scene::{Node, Scene};

        use crate::{
            ColorSpace, CsmSettings, DebugLineBatch, Draw, Fog, Frame, IblData, Material,
            ParticleBatch, ParticleInstance, PointLight, PostProcessConfig, ShadingModel,
            SplatBatch, SplatRecord, SpotLight, Texture, ToneMapMode,
        };

        let view = Mat4::look_at_rh(Vec3::new(0.0, 2.5, 5.0), Vec3::ZERO, Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 50.0).unwrap();
        let mut frame = Frame::new_with_camera(view, proj, Vec3::new(0.0, 2.5, 5.0));
        frame.clear = [0.01, 0.01, 0.02, 1.0];
        frame.ambient = [0.05; 3];
        frame.sun.direction = Vec3::new(0.3, 1.0, 0.2).try_normalize().unwrap();
        frame.sun.color = [3.5, 3.3, 3.0];
        frame.csm = Some(CsmSettings {
            cascade_count: 2,
            resolution: 128,
            ..Default::default()
        });
        frame.environment = Some(IblData::procedural_studio(0.4));
        frame.lights.points.push(PointLight {
            position: Vec3::new(-1.2, 1.2, 1.2),
            color: [1.0, 0.3, 0.1],
            intensity: 8.0,
            range: 8.0,
        });
        frame.lights.spots.push(SpotLight {
            position: Vec3::new(1.2, 2.5, 1.2),
            direction: Vec3::new(-0.3, -1.0, -0.3),
            color: [0.2, 0.7, 1.0],
            intensity: 8.0,
            range: 10.0,
            inner_angle: 0.25,
            outer_angle: 0.75,
        });
        frame.lights.fog = Fog::Exp2 {
            color: [0.02, 0.03, 0.05],
            density: 0.04,
        };

        let mut scene = Scene::new();
        let n_floor = scene.add_root(Node::new("floor")).unwrap();
        let n_sphere = scene.add_root(Node::new("sphere")).unwrap();
        let n_line = scene.add_root(Node::new("line")).unwrap();
        let n_pts = scene.add_root(Node::new("pts")).unwrap();

        let normal_tex = Arc::new(
            Texture::new(1, 1, vec![160, 128, 255, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear),
        );
        let mr_tex = Arc::new(
            Texture::new(1, 1, vec![255, 180, 64, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear),
        );
        let ao_tex = Arc::new(
            Texture::new(1, 1, vec![200, 200, 200, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear),
        );
        let em_tex = Arc::new(Texture::new(1, 1, vec![255, 200, 100, 255]).unwrap());

        let floor_mesh = Arc::new(MeshData::cuboid(6.0, 0.2, 6.0).unwrap());
        let sphere_mesh = Arc::new(MeshData::uv_sphere(0.8, 16, 12).unwrap());
        let line_mesh = Arc::new(
            MeshData::from_lines(
                vec![
                    Vertex {
                        position: Vec3::new(-2.0, 0.5, 0.0),
                        normal: Vec3::Y,
                        uv: [0.0, 0.0],
                    },
                    Vertex {
                        position: Vec3::new(2.0, 0.5, 0.0),
                        normal: Vec3::Y,
                        uv: [1.0, 0.0],
                    },
                ],
                vec![0, 1],
            )
            .unwrap(),
        );
        let pt_mesh = Arc::new(
            MeshData::from_points(
                vec![Vertex {
                    position: Vec3::new(0.0, 1.8, 0.0),
                    normal: Vec3::Y,
                    uv: [0.0, 0.0],
                }],
                vec![0],
            )
            .unwrap(),
        );

        frame.draws.push(
            Draw::new(
                n_floor,
                floor_mesh,
                Arc::new(Material {
                    base_color: [0.7, 0.7, 0.72, 1.0],
                    roughness: 0.7,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::new(0.0, -0.6, 0.0)),
            )
            .unwrap(),
        );
        frame.draws.push(
            Draw::new(
                n_sphere,
                sphere_mesh,
                Arc::new(Material {
                    base_color: [0.9, 0.5, 0.3, 1.0],
                    metallic: 0.4,
                    roughness: 0.35,
                    clearcoat: 0.6,
                    clearcoat_roughness: 0.1,
                    sheen_color: [0.4, 0.3, 0.6],
                    sheen_roughness: 0.5,
                    iridescence: 0.5,
                    normal_texture: Some(normal_tex),
                    metallic_roughness_texture: Some(mr_tex),
                    occlusion_texture: Some(ao_tex),
                    emissive: [0.2, 0.1, 0.0],
                    emissive_texture: Some(em_tex),
                    emissive_strength: 1.5,
                    shading_model: ShadingModel::Physical,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::new(0.0, 0.6, 0.0)),
            )
            .unwrap(),
        );
        frame.draws.push(
            Draw::new(
                n_line,
                line_mesh,
                Arc::new(Material {
                    base_color: [0.0, 1.0, 0.4, 1.0],
                    unlit: true,
                    ..Default::default()
                }),
                Mat4::IDENTITY,
            )
            .unwrap(),
        );
        frame.draws.push(
            Draw::new(
                n_pts,
                pt_mesh,
                Arc::new(Material {
                    base_color: [1.0, 1.0, 0.0, 1.0],
                    unlit: true,
                    ..Default::default()
                }),
                Mat4::IDENTITY,
            )
            .unwrap(),
        );

        frame.splat_batches.push(SplatBatch {
            splats: vec![SplatRecord {
                position: [-1.4, 0.8, 0.5],
                opacity: 0.85,
                scale_or_conic: [0.25, 0.25, 0.25],
                radius_px: 10.0,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: [0.1, 0.9, 1.0, 0.85],
            }]
            .into(),
            projected: false,
            model: Mat4::IDENTITY,
        });
        frame.particle_batches.push(ParticleBatch {
            instances: vec![ParticleInstance {
                position_size: [1.4, 0.8, 0.5, 0.3],
                color: [1.0, 0.6, 0.1, 0.9],
            }]
            .into(),
            additive: true,
            texture: None,
        });
        let mut dbg = DebugLineBatch {
            vertices: Vec::new(),
            depth_test: false,
        };
        dbg.push_line(
            Vec3::new(-1.5, -0.4, 1.5),
            Vec3::new(1.5, -0.4, 1.5),
            [1.0, 0.2, 0.8, 1.0],
        );
        frame.debug_lines.push(dbg);

        for mode in [ToneMapMode::Aces, ToneMapMode::AgX, ToneMapMode::Reinhard] {
            frame.post_process = PostProcessConfig {
                bloom_enabled: true,
                bloom_threshold: 0.8,
                bloom_intensity: 0.3,
                ssao_enabled: true,
                vignette: 0.15,
                tone_map: mode,
                fxaa_enabled: true,
                ..PostProcessConfig::default()
            };
            let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
            fb.render(&frame).unwrap();
            let non_bg = fb
                .pixels()
                .iter()
                .filter(|p| p[0] > 30 || p[1] > 30 || p[2] > 30)
                .count();
            assert!(
                non_bg > 400,
                "mode {mode:?} rendered too few lit pixels: {non_bg}"
            );
        }
    }
}
