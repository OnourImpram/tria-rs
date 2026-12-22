//! Deterministic, seed-reproducible 3D particle simulation engine for Tria.rs.
//!
//! Powered by an explicit `Xoshiro256++` PRNG seeded via `SplitMix64`, two
//! [`ParticleSystem`] instances initialized with the same seed and stepped with
//! identical `dt` sequences produce bitwise-identical positions, velocities,
//! sizes, and colors on every platform.

use std::f32::consts::TAU;

use tria_math::Vec3;

/// Deterministic 256-bit `Xoshiro256++` pseudo-random number generator.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DeterministicRng {
    s: [u64; 4],
}

impl DeterministicRng {
    /// Seeds the generator from a 64-bit seed via SplitMix64 expansion.
    #[must_use]
    pub fn from_seed(mut seed: u64) -> Self {
        let mut next_splitmix = || {
            seed = seed.wrapping_add(0x9E37_79B9_7F4A_7C15);
            let mut z = seed;
            z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
            z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
            z ^ (z >> 31)
        };
        Self {
            s: [
                next_splitmix(),
                next_splitmix(),
                next_splitmix(),
                next_splitmix(),
            ],
        }
    }

    /// Generates the next 64-bit random integer.
    pub fn next_u64(&mut self) -> u64 {
        let result = self.s[0]
            .wrapping_add(self.s[3])
            .rotate_left(23)
            .wrapping_add(self.s[0]);
        let t = self.s[1] << 17;
        self.s[2] ^= self.s[0];
        self.s[3] ^= self.s[1];
        self.s[1] ^= self.s[2];
        self.s[0] ^= self.s[3];
        self.s[2] ^= t;
        self.s[3] = self.s[3].rotate_left(45);
        result
    }

    /// Generates a uniform float in `[0.0, 1.0)`.
    pub fn next_f32(&mut self) -> f32 {
        ((self.next_u64() >> 40) as f32) * (1.0 / ((1_u32 << 24) as f32))
    }

    /// Generates a uniform float in `[min, max)`.
    pub fn range_f32(&mut self, min: f32, max: f32) -> f32 {
        min + (max - min) * self.next_f32()
    }
}

/// Spatial volume from which new particles are spawned.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum EmitterShape {
    /// Spawn from a single point.
    Point,
    /// Spawn uniformly inside a sphere of `radius`.
    Sphere {
        /// Sphere radius.
        radius: f32,
    },
    /// Spawn inside an axis-aligned box with half-extents.
    Box {
        /// Box half-extents.
        half_extents: Vec3,
    },
    /// Spawn from a cone pointing along `+Y`.
    Cone {
        /// Half-angle in radians.
        angle: f32,
        /// Base disk radius.
        radius: f32,
    },
    /// Spawn along a horizontal ring in the XZ plane.
    Ring {
        /// Ring radius.
        radius: f32,
    },
}

/// Force field applied to active particles during each simulation step.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ForceField {
    /// Constant acceleration vector (e.g. gravity).
    Gravity(Vec3),
    /// Linear aerodynamic drag proportional to velocity.
    Drag(f32),
    /// Radial point attractor (positive) or repulsor (negative).
    Attractor {
        /// World-space position of the attractor.
        position: Vec3,
        /// Acceleration strength.
        strength: f32,
        /// Softening radius to avoid singularities.
        softening: f32,
    },
    /// Swirling vortex around a vertical axis.
    Vortex {
        /// Center of the vortex in world space.
        center: Vec3,
        /// Tangential swirl strength.
        strength: f32,
    },
    /// Deterministic trigonometric curl-like turbulence.
    Turbulence {
        /// Spatial frequency.
        frequency: f32,
        /// Force amplitude.
        amplitude: f32,
    },
}

/// Configuration for a [`ParticleSystem`].
#[derive(Clone, Debug, PartialEq)]
pub struct ParticleConfig {
    /// Maximum simultaneous live particles (hard memory bound).
    pub max_particles: usize,
    /// Continuous spawn rate in particles per second.
    pub emission_rate: f32,
    /// Emission volume.
    pub shape: EmitterShape,
    /// Emitter origin in world space.
    pub origin: Vec3,
    /// Minimum and maximum initial speed.
    pub initial_speed: [f32; 2],
    /// Minimum and maximum particle lifetime in seconds.
    pub lifetime: [f32; 2],
    /// Start and end particle size over normalized lifetime.
    pub size_over_life: [f32; 2],
    /// Start RGBA color (linear).
    pub color_start: [f32; 4],
    /// End RGBA color (linear).
    pub color_end: [f32; 4],
    /// Active force fields.
    pub forces: Vec<ForceField>,
}

/// A single simulated particle.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Particle {
    /// World-space position.
    pub position: Vec3,
    /// World-space velocity.
    pub velocity: Vec3,
    /// Age in seconds.
    pub age: f32,
    /// Total lifetime in seconds.
    pub max_age: f32,
    /// Current billboard size.
    pub size: f32,
    /// Current RGBA color.
    pub color: [f32; 4],
}

/// Compact GPU-ready instance record for instanced billboard rendering.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ParticleRenderInstance {
    /// World position + size in `w`.
    pub position_size: [f32; 4],
    /// Linear RGBA color.
    pub color: [f32; 4],
}

/// Deterministic, bounded-memory 3D particle system.
#[derive(Clone, Debug)]
pub struct ParticleSystem {
    config: ParticleConfig,
    rng: DeterministicRng,
    particles: Vec<Particle>,
    emit_accumulator: f32,
    elapsed: f32,
}

impl ParticleSystem {
    /// Creates a new deterministic particle system with an explicit 64-bit `seed`.
    #[must_use]
    pub fn new(config: ParticleConfig, seed: u64) -> Self {
        let cap = config.max_particles.min(1_000_000);
        Self {
            config,
            rng: DeterministicRng::from_seed(seed),
            particles: Vec::with_capacity(cap.min(4096)),
            emit_accumulator: 0.0,
            elapsed: 0.0,
        }
    }

    /// Returns the currently live particles.
    #[must_use]
    pub fn particles(&self) -> &[Particle] {
        &self.particles
    }

    /// Returns the count of live particles.
    #[must_use]
    pub fn active_count(&self) -> usize {
        self.particles.len()
    }

    /// Elapsed simulation time in seconds.
    #[must_use]
    pub const fn elapsed(&self) -> f32 {
        self.elapsed
    }

    /// Read-only configuration snapshot.
    #[must_use]
    pub const fn config(&self) -> &ParticleConfig {
        &self.config
    }

    /// Moves the emitter origin for subsequent spawns.
    pub fn set_origin(&mut self, origin: Vec3) {
        if origin.is_finite() {
            self.config.origin = origin;
        }
    }

    /// Clears live particles and resets PRNG and accumulators with `seed`.
    pub fn reset(&mut self, seed: u64) {
        self.particles.clear();
        self.rng = DeterministicRng::from_seed(seed);
        self.emit_accumulator = 0.0;
        self.elapsed = 0.0;
    }

    /// Returns a slice of GPU-ready render instances.
    #[must_use]
    pub fn render_instances(&self) -> Vec<ParticleRenderInstance> {
        self.to_gpu_instances()
    }

    /// Packs live particles into compact GPU-ready billboard instances `(position_size, color)`.
    #[must_use]
    pub fn to_gpu_instances(&self) -> Vec<ParticleRenderInstance> {
        self.particles
            .iter()
            .map(|p| ParticleRenderInstance {
                position_size: [p.position.x, p.position.y, p.position.z, p.size],
                color: p.color,
            })
            .collect()
    }

    /// Immediately spawns `count` particles (bounded by `max_particles`).
    pub fn burst(&mut self, count: usize) {
        let room = self
            .config
            .max_particles
            .saturating_sub(self.particles.len());
        for _ in 0..count.min(room) {
            self.spawn_one();
        }
    }

    /// Advances the simulation by `dt` seconds. Non-finite or non-positive `dt` is a no-op.
    pub fn step(&mut self, dt: f32) {
        if !dt.is_finite() || dt <= 0.0 {
            return;
        }
        self.elapsed += dt;

        // 1. Spawn new particles
        if self.config.emission_rate > 0.0 {
            self.emit_accumulator += self.config.emission_rate * dt;
            let to_spawn = self.emit_accumulator.floor() as usize;
            self.emit_accumulator -= to_spawn as f32;
            self.burst(to_spawn);
        }

        // 2. Integrate existing particles
        let forces = &self.config.forces;
        let size_range = self.config.size_over_life;
        let c0 = self.config.color_start;
        let c1 = self.config.color_end;
        let elapsed = self.elapsed;

        let mut i = 0;
        while i < self.particles.len() {
            let p = &mut self.particles[i];
            p.age += dt;
            if p.age >= p.max_age {
                self.particles.swap_remove(i);
                continue;
            }

            let mut accel = Vec3::ZERO;
            for &force in forces {
                match force {
                    ForceField::Gravity(g) => accel += g,
                    ForceField::Drag(k) => accel -= p.velocity * k,
                    ForceField::Attractor {
                        position,
                        strength,
                        softening,
                    } => {
                        let d = position - p.position;
                        let dist_sq = d.length_squared() + softening * softening;
                        if let Some(dir) = d.try_normalize() {
                            accel += dir * (strength / dist_sq.max(1e-4));
                        }
                    }
                    ForceField::Vortex { center, strength } => {
                        let offset = p.position - center;
                        let tangent = Vec3::new(-offset.z, 0.0, offset.x);
                        if let Some(dir) = tangent.try_normalize() {
                            accel += dir * strength;
                        }
                    }
                    ForceField::Turbulence {
                        frequency,
                        amplitude,
                    } => {
                        let fx = (p.position.y * frequency + elapsed).sin();
                        let fy = (p.position.z * frequency - elapsed * 0.7).cos();
                        let fz = (p.position.x * frequency + elapsed * 1.3).sin();
                        accel += Vec3::new(fx, fy, fz) * amplitude;
                    }
                }
            }

            p.velocity += accel * dt;
            p.position += p.velocity * dt;

            let t = (p.age / p.max_age).clamp(0.0, 1.0);
            p.size = size_range[0] + (size_range[1] - size_range[0]) * t;
            p.color = [
                c0[0] + (c1[0] - c0[0]) * t,
                c0[1] + (c1[1] - c0[1]) * t,
                c0[2] + (c1[2] - c0[2]) * t,
                c0[3] + (c1[3] - c0[3]) * t,
            ];
            i += 1;
        }
    }

    fn spawn_one(&mut self) {
        let (offset, dir) = match self.config.shape {
            EmitterShape::Point => {
                let theta = self.rng.range_f32(0.0, TAU);
                let z = self.rng.range_f32(-1.0, 1.0);
                let r = (1.0 - z * z).max(0.0).sqrt();
                (Vec3::ZERO, Vec3::new(r * theta.cos(), z, r * theta.sin()))
            }
            EmitterShape::Sphere { radius } => {
                let theta = self.rng.range_f32(0.0, TAU);
                let z = self.rng.range_f32(-1.0, 1.0);
                let r = (1.0 - z * z).max(0.0).sqrt();
                let dir = Vec3::new(r * theta.cos(), z, r * theta.sin());
                let rad = radius * self.rng.next_f32().cbrt();
                (dir * rad, dir)
            }
            EmitterShape::Box { half_extents } => {
                let x = self.rng.range_f32(-half_extents.x, half_extents.x);
                let y = self.rng.range_f32(-half_extents.y, half_extents.y);
                let z = self.rng.range_f32(-half_extents.z, half_extents.z);
                (Vec3::new(x, y, z), Vec3::Y)
            }
            EmitterShape::Cone { angle, radius } => {
                let theta = self.rng.range_f32(0.0, TAU);
                let r = radius * self.rng.next_f32().sqrt();
                let offset = Vec3::new(r * theta.cos(), 0.0, r * theta.sin());
                let spread = self.rng.range_f32(0.0, angle.max(0.0));
                let dir = Vec3::new(
                    spread.sin() * theta.cos(),
                    spread.cos(),
                    spread.sin() * theta.sin(),
                )
                .try_normalize()
                .unwrap_or(Vec3::Y);
                (offset, dir)
            }
            EmitterShape::Ring { radius } => {
                let theta = self.rng.range_f32(0.0, TAU);
                let offset = Vec3::new(radius * theta.cos(), 0.0, radius * theta.sin());
                (offset, Vec3::Y)
            }
        };

        let speed = self
            .rng
            .range_f32(self.config.initial_speed[0], self.config.initial_speed[1]);
        let max_age = self
            .rng
            .range_f32(self.config.lifetime[0], self.config.lifetime[1])
            .max(1e-3);

        self.particles.push(Particle {
            position: self.config.origin + offset,
            velocity: dir * speed,
            age: 0.0,
            max_age,
            size: self.config.size_over_life[0],
            color: self.config.color_start,
        });
    }
}

/// Built-in particle system presets.
pub mod presets {
    use super::*;

    /// Upward-flickering amber fire plume.
    #[must_use]
    pub fn fire(origin: Vec3, seed: u64) -> ParticleSystem {
        ParticleSystem::new(
            ParticleConfig {
                max_particles: 256,
                emission_rate: 90.0,
                shape: EmitterShape::Cone {
                    angle: 0.35,
                    radius: 0.25,
                },
                origin,
                initial_speed: [1.2, 2.6],
                lifetime: [0.6, 1.4],
                size_over_life: [0.22, 0.04],
                color_start: [1.0, 0.72, 0.18, 0.95],
                color_end: [0.85, 0.14, 0.04, 0.0],
                forces: vec![
                    ForceField::Gravity(Vec3::new(0.0, 1.8, 0.0)),
                    ForceField::Turbulence {
                        frequency: 2.5,
                        amplitude: 1.4,
                    },
                ],
            },
            seed,
        )
    }

    /// Billowing soft smoke column.
    #[must_use]
    pub fn smoke(origin: Vec3, seed: u64) -> ParticleSystem {
        ParticleSystem::new(
            ParticleConfig {
                max_particles: 180,
                emission_rate: 35.0,
                shape: EmitterShape::Ring { radius: 0.2 },
                origin,
                initial_speed: [0.4, 0.9],
                lifetime: [2.0, 3.8],
                size_over_life: [0.25, 1.1],
                color_start: [0.35, 0.36, 0.38, 0.5],
                color_end: [0.18, 0.19, 0.20, 0.0],
                forces: vec![
                    ForceField::Gravity(Vec3::new(0.0, 0.35, 0.0)),
                    ForceField::Drag(0.45),
                ],
            },
            seed,
        )
    }

    /// High-energy ballistic sparks with gravity.
    #[must_use]
    pub fn sparks(origin: Vec3, seed: u64) -> ParticleSystem {
        ParticleSystem::new(
            ParticleConfig {
                max_particles: 320,
                emission_rate: 120.0,
                shape: EmitterShape::Sphere { radius: 0.08 },
                origin,
                initial_speed: [3.0, 6.5],
                lifetime: [0.4, 1.1],
                size_over_life: [0.08, 0.02],
                color_start: [1.0, 0.88, 0.45, 1.0],
                color_end: [0.95, 0.32, 0.05, 0.0],
                forces: vec![
                    ForceField::Gravity(Vec3::new(0.0, -9.81, 0.0)),
                    ForceField::Drag(0.6),
                ],
            },
            seed,
        )
    }

    /// Gentle falling snow field.
    #[must_use]
    pub fn snow(origin: Vec3, seed: u64) -> ParticleSystem {
        ParticleSystem::new(
            ParticleConfig {
                max_particles: 512,
                emission_rate: 80.0,
                shape: EmitterShape::Box {
                    half_extents: Vec3::new(6.0, 0.5, 6.0),
                },
                origin,
                initial_speed: [0.05, 0.2],
                lifetime: [4.0, 7.0],
                size_over_life: [0.07, 0.07],
                color_start: [0.95, 0.97, 1.0, 0.9],
                color_end: [0.95, 0.97, 1.0, 0.0],
                forces: vec![
                    ForceField::Gravity(Vec3::new(0.0, -0.8, 0.0)),
                    ForceField::Turbulence {
                        frequency: 0.8,
                        amplitude: 0.6,
                    },
                ],
            },
            seed,
        )
    }

    /// Parabolic water fountain jet with upward cone emission and gravity.
    #[must_use]
    pub fn fountain(origin: Vec3, seed: u64) -> ParticleSystem {
        ParticleSystem::new(
            ParticleConfig {
                max_particles: 640,
                emission_rate: 180.0,
                shape: EmitterShape::Cone {
                    angle: 0.22,
                    radius: 0.12,
                },
                origin,
                initial_speed: [4.2, 6.2],
                lifetime: [1.2, 1.9],
                size_over_life: [0.09, 0.04],
                color_start: [0.35, 0.78, 1.0, 0.9],
                color_end: [0.85, 0.95, 1.0, 0.0],
                forces: vec![
                    ForceField::Gravity(Vec3::new(0.0, -9.81, 0.0)),
                    ForceField::Drag(0.18),
                ],
            },
            seed,
        )
    }

    /// Swirling galactic spiral combining a ring emitter, central attractor, and vortex force.
    #[must_use]
    pub fn galaxy(origin: Vec3, seed: u64) -> ParticleSystem {
        ParticleSystem::new(
            ParticleConfig {
                max_particles: 2_048,
                emission_rate: 420.0,
                shape: EmitterShape::Ring { radius: 2.2 },
                origin,
                initial_speed: [0.15, 0.65],
                lifetime: [3.5, 6.5],
                size_over_life: [0.06, 0.02],
                color_start: [0.42, 0.72, 1.0, 0.92],
                color_end: [0.98, 0.54, 0.22, 0.0],
                forces: vec![
                    ForceField::Attractor {
                        position: origin,
                        strength: 3.2,
                        softening: 0.6,
                    },
                    ForceField::Vortex {
                        center: origin,
                        strength: 4.5,
                    },
                    ForceField::Drag(0.28),
                ],
            },
            seed,
        )
    }
}

/// Maximum particle count permitted in [`create_stress_system`] (1,000,000 live particles).
pub const MAX_STRESS_PARTICLES: usize = 1_000_000;

/// Builds a bounded stress-test emitter capped at [`MAX_STRESS_PARTICLES`] (`1_000_000`) live particles.
#[must_use]
pub fn create_stress_system(seed: u64, count: usize) -> ParticleSystem {
    let cap = count.clamp(1, MAX_STRESS_PARTICLES);
    let mut sys = ParticleSystem::new(
        ParticleConfig {
            max_particles: cap,
            emission_rate: 0.0,
            shape: EmitterShape::Sphere { radius: 2.0 },
            origin: Vec3::ZERO,
            initial_speed: [0.5, 3.0],
            lifetime: [10.0, 20.0],
            size_over_life: [0.04, 0.02],
            color_start: [0.9, 0.6, 0.2, 0.9],
            color_end: [0.2, 0.6, 1.0, 0.0],
            forces: vec![
                ForceField::Vortex {
                    center: Vec3::ZERO,
                    strength: 1.5,
                },
                ForceField::Drag(0.1),
            ],
        },
        seed,
    );
    sys.burst(cap);
    sys
}

/// Steps a bounded particle system (up to `1_000_000`) and returns `(active_count, elapsed_ms)`.
#[cfg(not(target_arch = "wasm32"))]
#[must_use]
pub fn benchmark_step_ms(seed: u64, count: usize, steps: usize, dt: f32) -> (usize, f64) {
    let mut sys = create_stress_system(seed, count);
    let start = std::time::Instant::now();
    for _ in 0..steps {
        sys.step(dt);
    }
    (sys.active_count(), start.elapsed().as_secs_f64() * 1000.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identical_seeds_produce_bitwise_identical_particles() {
        let mut a = presets::fire(Vec3::ZERO, 42);
        let mut b = presets::fire(Vec3::ZERO, 42);
        for _ in 0..120 {
            a.step(1.0 / 60.0);
            b.step(1.0 / 60.0);
        }
        assert_eq!(a.active_count(), b.active_count());
        assert!(a.active_count() > 20);
        for (pa, pb) in a.particles().iter().zip(b.particles().iter()) {
            assert_eq!(pa.position.x.to_bits(), pb.position.x.to_bits());
            assert_eq!(pa.position.y.to_bits(), pb.position.y.to_bits());
            assert_eq!(pa.position.z.to_bits(), pb.position.z.to_bits());
            assert_eq!(pa.size.to_bits(), pb.size.to_bits());
        }
    }

    #[test]
    fn respects_max_particles_bound() {
        let mut sys = presets::sparks(Vec3::ZERO, 7);
        sys.burst(1000);
        assert_eq!(sys.active_count(), 320);
    }

    #[test]
    fn fountain_galaxy_and_gpu_instances_work() {
        let mut fountain = presets::fountain(Vec3::ZERO, 11);
        let mut galaxy = presets::galaxy(Vec3::ZERO, 17);
        for _ in 0..60 {
            fountain.step(1.0 / 60.0);
            galaxy.step(1.0 / 60.0);
        }
        assert!(fountain.active_count() > 50);
        assert!(galaxy.active_count() > 100);
        assert_eq!(galaxy.to_gpu_instances().len(), galaxy.active_count());
    }

    #[cfg(not(target_arch = "wasm32"))]
    #[test]
    fn stress_100k_benchmark_runs_within_cap() {
        let (alive, ms) = benchmark_step_ms(99, 100_000, 1, 1.0 / 60.0);
        assert_eq!(alive, 100_000);
        assert!(ms.is_finite() && ms >= 0.0);
    }

    #[test]
    fn stress_system_supports_one_million_cap() {
        assert_eq!(MAX_STRESS_PARTICLES, 1_000_000);
        let sys = create_stress_system(123, 1_250_000);
        assert_eq!(sys.active_count(), 1_000_000);
    }
}
