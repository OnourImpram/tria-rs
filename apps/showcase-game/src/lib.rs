//! Playable 3D Marble Obstacle Course vertical slice showcasing Tria.rs's full engine stack:
//! `tria::app::{GameLoop, InputState, LoopRunner}`, deterministic 6-DOF rigid-body physics
//! with kinematic moving platforms, capsule bumpers, and non-solid sensor triggers,
//! seed-deterministic particle trails, 3D spatial audio chimes, 4-cascade CSM, IBL, and
//! Tier1-safe `Fog::Exp2`.

use std::f32::consts::{FRAC_PI_4, PI};

use tria::audio::{AudioClip, AudioListener, AudioSource, SpatialAudioEngine, SpatialSource};
use tria::particles::{EmitterShape, ForceField, ParticleConfig, ParticleSystem};
use tria::physics::{BodyId, PhysicsBridge, PhysicsWorld, RigidBody};
use tria::prelude::*;

/// Live gameplay telemetry reported each frame for HUD overlays and soak assertions.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CourseTelemetry {
    /// Marble world position.
    pub marble_pos: Vec3,
    /// Marble linear speed in units/sec.
    pub marble_speed: f32,
    /// Moving kinematic platform world position.
    pub platform_pos: Vec3,
    /// Coins collected out of [`MarbleCourseGame::total_coins`].
    pub coins_collected: usize,
    /// Whether the mid-course checkpoint sensor has been activated.
    pub checkpoint_reached: bool,
    /// Whether the marble reached the finish portal sensor.
    pub goal_reached: bool,
    /// Number of respawns triggered by falling below the void plane or pressing reset.
    pub respawns: u32,
    /// Solid contacts resolved in the latest physics tick.
    pub last_contacts: usize,
    /// Live trail particles currently active.
    pub live_particles: usize,
    /// Root-mean-square stereo audio level mixed on the latest fixed update.
    pub audio_rms: f32,
    /// Total elapsed fixed-update time in seconds.
    pub elapsed: f32,
}

struct CollectibleCoin {
    body: BodyId,
    node: NodeId,
    collected: bool,
    base_pos: Vec3,
}

/// Complete playable 3D Marble Obstacle Course implementing [`GameLoop`].
pub struct MarbleCourseGame {
    stage: Stage,
    world: PhysicsWorld,
    bridge: PhysicsBridge,
    particles: ParticleSystem,
    audio: SpatialAudioEngine,
    marble_body: BodyId,
    platform_body: BodyId,
    bumper_bodies: Vec<BodyId>,
    coins: Vec<CollectibleCoin>,
    checkpoint_body: BodyId,
    checkpoint_node: NodeId,
    goal_body: BodyId,
    goal_node: NodeId,
    spawn_point: Vec3,
    checkpoint_reached: bool,
    goal_reached: bool,
    respawns: u32,
    elapsed: f32,
    prev_marble_pos: Vec3,
    audio_buf: Vec<f32>,
    last_audio_rms: f32,
    chime_clip: AudioClip,
    goal_clip: AudioClip,
    bump_clip: AudioClip,
}

impl MarbleCourseGame {
    /// Constructs a deterministic new Marble Obstacle Course at `t = 0`.
    pub fn new() -> Result<Self, AppError> {
        let mut stage = Stage::default();
        let sun = Sun {
            direction: Vec3::new(-0.42, 0.84, 0.34),
            color: [3.4, 3.2, 2.95],
        };
        stage.lights.sun = Some(sun);
        stage.lights.fog = Fog::Exp2 {
            color: [0.028, 0.045, 0.082],
            density: 0.018,
        };
        stage.csm = Some(CsmSettings {
            cascade_count: 4,
            resolution: 1024,
            max_distance: 48.0,
            ..Default::default()
        });
        stage.environment = Some(IblData::procedural_studio(0.85));
        stage.post_process = PostProcessConfig {
            exposure: 1.1,
            bloom_enabled: true,
            bloom_intensity: 0.3,
            ssao_enabled: false,
            tone_map: ToneMapMode::Aces,
            fxaa_enabled: true,
            vignette: 0.14,
            ..Default::default()
        };

        // Shared materials
        let mat_marble = stage.materials.insert(Material {
            base_color: [0.92, 0.42, 0.14, 1.0],
            metallic: 0.85,
            roughness: 0.18,
            clearcoat: 0.85,
            clearcoat_roughness: 0.08,
            ..Default::default()
        });
        let mat_deck = stage.materials.insert(Material {
            base_color: [0.22, 0.27, 0.34, 1.0],
            metallic: 0.15,
            roughness: 0.58,
            ..Default::default()
        });
        let mat_ramp = stage.materials.insert(Material {
            base_color: [0.18, 0.36, 0.48, 1.0],
            metallic: 0.25,
            roughness: 0.42,
            ..Default::default()
        });
        let mat_platform = stage.materials.insert(Material {
            base_color: [0.15, 0.72, 0.62, 1.0],
            emissive: [0.04, 0.22, 0.18],
            metallic: 0.45,
            roughness: 0.28,
            ..Default::default()
        });
        let mat_rail = stage.materials.insert(Material {
            base_color: [0.65, 0.68, 0.74, 1.0],
            metallic: 0.75,
            roughness: 0.32,
            ..Default::default()
        });
        let mat_bumper = stage.materials.insert(Material {
            base_color: [0.92, 0.24, 0.32, 1.0],
            emissive: [0.35, 0.06, 0.08],
            metallic: 0.3,
            roughness: 0.25,
            ..Default::default()
        });
        let mat_coin = stage.materials.insert(Material {
            base_color: [1.0, 0.84, 0.18, 1.0],
            emissive: [0.45, 0.32, 0.04],
            metallic: 0.92,
            roughness: 0.16,
            ..Default::default()
        });
        let mat_checkpoint = stage.materials.insert(Material {
            base_color: [0.24, 0.68, 1.0, 0.52],
            emissive: [0.12, 0.36, 0.65],
            roughness: 0.2,
            blend: true,
            ..Default::default()
        });
        let mat_goal = stage.materials.insert(Material {
            base_color: [0.28, 0.95, 0.46, 0.6],
            emissive: [0.16, 0.72, 0.28],
            roughness: 0.15,
            blend: true,
            ..Default::default()
        });

        // Shared meshes
        let mesh_marble = stage.meshes.insert(
            MeshData::uv_sphere(0.45, 28, 18)
                .map_err(|_| AppError::InvalidConfig("marble mesh"))?,
        );
        let mesh_unit_box = stage
            .meshes
            .insert(MeshData::cuboid(2.0, 2.0, 2.0).map_err(|_| AppError::InvalidConfig("box"))?);
        let mesh_bumper = stage.meshes.insert(
            MeshData::cylinder(0.35, 1.1, 20)
                .map_err(|_| AppError::InvalidConfig("bumper mesh"))?,
        );
        let mesh_coin = stage.meshes.insert(
            MeshData::uv_sphere(0.32, 16, 12).map_err(|_| AppError::InvalidConfig("coin mesh"))?,
        );
        let mesh_goal = stage.meshes.insert(
            MeshData::uv_sphere(0.85, 20, 14).map_err(|_| AppError::InvalidConfig("goal mesh"))?,
        );

        let mut world = PhysicsWorld::new(Vec3::new(0.0, -14.0, 0.0), 3.0);
        world.sleep_enabled = false;
        let mut bridge = PhysicsBridge::new();

        let mut add_static_box =
            |name: &str, pos: Vec3, half: Vec3, rot: Quat, mat| -> Result<BodyId, AppError> {
                let mut rb = RigidBody::static_box(pos, half);
                rb.rotation = rot;
                rb.material.friction = 0.42;
                rb.material.restitution = 0.12;
                let bid = world.add_body(rb);
                let nid = stage.scene.add_root(Node::new(name))?;
                *stage.scene.node_mut(nid).unwrap().transform_mut() =
                    Transform::new(pos, rot, half);
                stage.attach(nid, mesh_unit_box, mat)?;
                Ok(bid)
            };

        // 1. Start deck (z: +2 .. -4, top at y = 1.6)
        add_static_box(
            "start_deck",
            Vec3::new(0.0, 1.2, -1.0),
            Vec3::new(2.6, 0.4, 3.0),
            Quat::IDENTITY,
            mat_deck,
        )?;
        // 2. Descending ramp connecting start_deck (z=-4, y=1.6) to mid_deck (z=-9.6, y=0.0)
        // Right-handed +X rotation by -0.278 rad tilts +Z up and -Z down smoothly.
        let ramp_rot = Quat::from_axis_angle(Vec3::X, -0.278).unwrap_or(Quat::IDENTITY);
        add_static_box(
            "start_ramp",
            Vec3::new(0.0, 0.44, -6.8),
            Vec3::new(2.3, 0.35, 3.0),
            ramp_rot,
            mat_ramp,
        )?;
        // 3. Mid deck (z: -9.6 .. -15.6, top at y = 0.0) with capsule bumpers
        add_static_box(
            "mid_deck",
            Vec3::new(0.0, -0.4, -12.6),
            Vec3::new(2.8, 0.4, 3.0),
            Quat::IDENTITY,
            mat_deck,
        )?;
        // Side safety rails on mid deck
        for (idx, sx) in [-2.65_f32, 2.65_f32].iter().enumerate() {
            add_static_box(
                &format!("mid_rail_{idx}"),
                Vec3::new(*sx, 0.35, -12.6),
                Vec3::new(0.18, 0.42, 3.0),
                Quat::IDENTITY,
                mat_rail,
            )?;
        }
        // 4. Goal deck (z: -21.2 .. -27.2, top at y = 0.0)
        add_static_box(
            "goal_deck",
            Vec3::new(0.0, -0.4, -24.2),
            Vec3::new(3.0, 0.4, 3.0),
            Quat::IDENTITY,
            mat_deck,
        )?;

        // 5. Kinematic oscillating bridge across the chasm (z: -15.6 .. -21.2)
        let platform_start = Vec3::new(0.0, -0.4, -18.4);
        let platform_half = Vec3::new(2.4, 0.38, 2.95);
        let mut platform_rb = RigidBody::kinematic_box(platform_start, platform_half);
        platform_rb.material.friction = 0.78;
        platform_rb.material.restitution = 0.05;
        let platform_body = world.add_body(platform_rb);
        let platform_node = stage.scene.add_root(Node::new("kinematic_bridge"))?;
        *stage.scene.node_mut(platform_node).unwrap().transform_mut() =
            Transform::new(platform_start, Quat::IDENTITY, platform_half);
        stage.attach(platform_node, mesh_unit_box, mat_platform)?;
        bridge.bind(platform_body, platform_node);

        // Capsule bumpers flanking the mid deck center line
        let mut bumper_bodies = Vec::new();
        for (i, pos) in [Vec3::new(-1.35, 0.55, -11.8), Vec3::new(1.35, 0.55, -13.4)]
            .iter()
            .enumerate()
        {
            let mut b = RigidBody::kinematic_capsule(*pos, 0.35, 0.4);
            b.material.restitution = 0.85;
            b.material.friction = 0.2;
            let bid = world.add_body(b);
            let nid = stage.scene.add_root(Node::new(format!("bumper_{i}")))?;
            *stage.scene.node_mut(nid).unwrap().transform_mut() =
                Transform::new(*pos, Quat::IDENTITY, Vec3::ONE);
            stage.attach(nid, mesh_bumper, mat_bumper)?;
            bridge.bind(bid, nid);
            bumper_bodies.push(bid);
        }

        // Collectible coin sensors along the course
        let mut coins = Vec::new();
        for (i, pos) in [
            Vec3::new(0.0, 1.25, -6.8),
            Vec3::new(0.0, 0.65, -12.6),
            Vec3::new(0.0, 0.65, -18.4),
        ]
        .iter()
        .enumerate()
        {
            let bid = world.add_body(RigidBody::sensor_sphere(*pos, 0.65));
            let nid = stage.scene.add_root(Node::new(format!("coin_{i}")))?;
            *stage.scene.node_mut(nid).unwrap().transform_mut() =
                Transform::new(*pos, Quat::IDENTITY, Vec3::ONE);
            stage.attach(nid, mesh_coin, mat_coin)?;
            coins.push(CollectibleCoin {
                body: bid,
                node: nid,
                collected: false,
                base_pos: *pos,
            });
        }

        // Mid-course checkpoint sensor
        let cp_pos = Vec3::new(0.0, 0.8, -14.8);
        let cp_half = Vec3::new(2.2, 0.9, 0.55);
        let checkpoint_body = world.add_body(RigidBody::sensor_box(cp_pos, cp_half));
        let checkpoint_node = stage.scene.add_root(Node::new("checkpoint_gate"))?;
        *stage
            .scene
            .node_mut(checkpoint_node)
            .unwrap()
            .transform_mut() = Transform::new(cp_pos, Quat::IDENTITY, cp_half);
        stage.attach(checkpoint_node, mesh_unit_box, mat_checkpoint)?;

        // Goal finish portal sensor
        let goal_pos = Vec3::new(0.0, 0.85, -24.2);
        let goal_body = world.add_body(RigidBody::sensor_sphere(goal_pos, 1.15));
        let goal_node = stage.scene.add_root(Node::new("goal_portal"))?;
        *stage.scene.node_mut(goal_node).unwrap().transform_mut() =
            Transform::new(goal_pos, Quat::IDENTITY, Vec3::ONE);
        stage.attach(goal_node, mesh_goal, mat_goal)?;

        // Accent point lights along the course
        stage.lights.points.push(PointLight {
            position: Vec3::new(0.0, 3.0, -6.5),
            color: [0.35, 0.72, 1.0],
            intensity: 14.0,
            range: 14.0,
        });
        stage.lights.points.push(PointLight {
            position: Vec3::new(0.0, 2.8, -18.4),
            color: [0.22, 1.0, 0.78],
            intensity: 16.0,
            range: 14.0,
        });
        stage.lights.points.push(PointLight {
            position: Vec3::new(0.0, 3.2, -24.2),
            color: [0.35, 1.0, 0.48],
            intensity: 18.0,
            range: 15.0,
        });

        // Player dynamic marble
        let spawn_point = Vec3::new(0.0, 2.25, 0.5);
        let mut marble_rb = RigidBody::dynamic_sphere(spawn_point, 0.45, 1.0);
        marble_rb.material.friction = 0.55;
        marble_rb.material.restitution = 0.25;
        marble_rb.linear_damping = 0.14;
        marble_rb.angular_damping = 0.18;
        let marble_body = world.add_body(marble_rb);
        let marble_node = stage.scene.add_root(Node::new("player_marble"))?;
        *stage.scene.node_mut(marble_node).unwrap().transform_mut() =
            Transform::new(spawn_point, Quat::IDENTITY, Vec3::ONE);
        stage.attach(marble_node, mesh_marble, mat_marble)?;
        bridge.bind(marble_body, marble_node);

        // Deterministic marble spark trail emitter
        let particles = ParticleSystem::new(
            ParticleConfig {
                max_particles: 160,
                emission_rate: 45.0,
                shape: EmitterShape::Sphere { radius: 0.22 },
                origin: spawn_point,
                initial_speed: [0.3, 1.1],
                lifetime: [0.35, 0.75],
                size_over_life: [0.12, 0.02],
                color_start: [1.0, 0.65, 0.22, 0.9],
                color_end: [0.2, 0.65, 1.0, 0.0],
                forces: vec![
                    ForceField::Gravity(Vec3::new(0.0, -2.5, 0.0)),
                    ForceField::Drag(0.35),
                ],
            },
            2026_0508,
        );

        let audio = SpatialAudioEngine::new(AudioListener::default());
        let chime_clip = AudioClip::sine(880.0, 0.18, 48_000, 0.55);
        let goal_clip = AudioClip::sine(1174.66, 0.35, 48_000, 0.7);
        let bump_clip = AudioClip::sine(240.0, 0.12, 48_000, 0.45);

        Ok(Self {
            stage,
            world,
            bridge,
            particles,
            audio,
            marble_body,
            platform_body,
            bumper_bodies,
            coins,
            checkpoint_body,
            checkpoint_node,
            goal_body,
            goal_node,
            spawn_point,
            checkpoint_reached: false,
            goal_reached: false,
            respawns: 0,
            elapsed: 0.0,
            prev_marble_pos: spawn_point,
            audio_buf: vec![0.0_f32; 1600], // 800 stereo frames @ 48kHz (~16.6ms)
            last_audio_rms: 0.0,
            chime_clip,
            goal_clip,
            bump_clip,
        })
    }

    /// Total number of collectible coins in the course.
    #[must_use]
    pub fn total_coins(&self) -> usize {
        self.coins.len()
    }

    /// Snapshot of current course gameplay telemetry.
    #[must_use]
    pub fn telemetry(&self) -> CourseTelemetry {
        let mb = self.world.body(self.marble_body).unwrap();
        let pb = self.world.body(self.platform_body).unwrap();
        CourseTelemetry {
            marble_pos: mb.position,
            marble_speed: mb.velocity.length(),
            platform_pos: pb.position,
            coins_collected: self.coins.iter().filter(|c| c.collected).count(),
            checkpoint_reached: self.checkpoint_reached,
            goal_reached: self.goal_reached,
            respawns: self.respawns,
            last_contacts: self.world.last_contacts().len(),
            live_particles: self.particles.particles().len(),
            audio_rms: self.last_audio_rms,
            elapsed: self.elapsed,
        }
    }

    fn respawn_marble(&mut self) {
        if let Some(m) = self.world.body_mut(self.marble_body) {
            m.position = self.spawn_point;
            m.velocity = Vec3::ZERO;
            m.angular_velocity = Vec3::ZERO;
            m.rotation = Quat::IDENTITY;
        }
        self.prev_marble_pos = self.spawn_point;
        self.respawns += 1;
    }

    fn play_one_shot(&mut self, pos: Vec3, clip: AudioClip) {
        let spatial = SpatialSource {
            position: pos,
            ..Default::default()
        };
        self.audio.add_source(AudioSource::new(spatial, clip));
    }
}

impl GameLoop for MarbleCourseGame {
    fn fixed_update(&mut self, fixed_dt: f32, input: &InputState) {
        self.elapsed += fixed_dt;

        if input.reset_pressed {
            self.respawn_marble();
        }

        // 1. Apply player rolling control force (with realistic top-speed cruise control) & jump
        let [right, forward] = input.normalized_move();
        if let Some(marble) = self.world.body_mut(self.marble_body) {
            self.prev_marble_pos = marble.position;
            let desired_vx = right * 5.5;
            let desired_vz = -forward * 6.8;
            let fx = (desired_vx - marble.velocity.x) * 4.2;
            let fz = (desired_vz - marble.velocity.z) * 3.8;
            marble.apply_force(Vec3::new(fx, 0.0, fz));
            marble.apply_torque(Vec3::new(-forward * 2.4, 0.0, -right * 2.4));
            if input.jump_pressed && marble.velocity.y.abs() < 0.75 {
                marble.apply_impulse(Vec3::new(0.0, 5.8, 0.0));
            }
        }

        // 2. Drive oscillating kinematic bridge platform smoothly along X
        let sway_amp = 0.85_f32;
        let sway_freq = 1.15_f32;
        if let Some(plat) = self.world.body_mut(self.platform_body) {
            let target_vx = sway_amp * sway_freq * (self.elapsed * sway_freq).cos();
            plat.velocity = Vec3::new(target_vx, 0.0, 0.0);
        }

        // 3. Step deterministic physics world
        self.world.step(fixed_dt);

        // 4. Evaluate sensor trigger overlaps (coins, checkpoint, goal)
        let overlaps: Vec<(BodyId, BodyId)> = self.world.trigger_overlaps().to_vec();
        let marble_pos = self.world.body(self.marble_body).unwrap().position;
        for (a, b) in overlaps {
            let other = if a == self.marble_body {
                b
            } else if b == self.marble_body {
                a
            } else {
                continue;
            };

            let mut collected_coin_pos = None;
            for coin in &mut self.coins {
                if !coin.collected && coin.body == other {
                    coin.collected = true;
                    collected_coin_pos = Some(coin.base_pos);
                    if let Some(mut node) = self.stage.scene.node_mut(coin.node) {
                        node.transform_mut()
                            .set_scale(Vec3::new(0.001, 0.001, 0.001));
                    }
                }
            }
            if let Some(pos) = collected_coin_pos {
                self.play_one_shot(pos, self.chime_clip.clone());
            }

            if other == self.checkpoint_body && !self.checkpoint_reached {
                self.checkpoint_reached = true;
                self.spawn_point = Vec3::new(0.0, 0.85, -14.2);
                self.play_one_shot(marble_pos, self.chime_clip.clone());
            }

            if other == self.goal_body && !self.goal_reached {
                self.goal_reached = true;
                self.play_one_shot(marble_pos, self.goal_clip.clone());
            }
        }

        // Detect energetic bumper hits for spatial audio feedback
        let bumper_hit = self.world.last_contacts().iter().any(|c| {
            let touches_marble = c.body_a == self.marble_body || c.body_b == self.marble_body;
            let touches_bumper =
                self.bumper_bodies.contains(&c.body_a) || self.bumper_bodies.contains(&c.body_b);
            touches_marble && touches_bumper
        });
        if bumper_hit {
            self.play_one_shot(marble_pos, self.bump_clip.clone());
        }

        // Void-fall respawn guard
        if marble_pos.y < -6.0 {
            self.respawn_marble();
        }

        // 5. Sync physics poses into Scene, animate collectible bobbing & portal pulse
        self.bridge
            .sync_to_scene(&self.world, &mut self.stage.scene);

        let coin_rot = Quat::from_axis_angle(Vec3::Y, self.elapsed * 2.6).unwrap_or(Quat::IDENTITY);
        for (i, coin) in self.coins.iter().enumerate() {
            if !coin.collected
                && let Some(mut node) = self.stage.scene.node_mut(coin.node)
            {
                let bob = (self.elapsed * 3.0 + i as f32 * 1.1).sin() * 0.14;
                *node.transform_mut() =
                    Transform::new(coin.base_pos + Vec3::Y * bob, coin_rot, Vec3::ONE);
            }
        }
        if let Some(mut node) = self.stage.scene.node_mut(self.checkpoint_node) {
            let s = if self.checkpoint_reached { 0.4 } else { 1.0 };
            node.transform_mut()
                .set_scale(Vec3::new(2.2, 0.9 * s, 0.55));
        }
        if let Some(mut node) = self.stage.scene.node_mut(self.goal_node) {
            let pulse = 1.0 + 0.08 * (self.elapsed * 4.0).sin();
            node.transform_mut()
                .set_scale(Vec3::new(pulse, pulse, pulse));
        }

        // 6. Step marble trail particles
        let m_pos_now = self.world.body(self.marble_body).unwrap().position;
        self.particles.set_origin(m_pos_now);
        self.particles.step(fixed_dt);

        // 7. Update spatial audio listener and mix one fixed-step stereo block
        self.audio.listener = AudioListener {
            position: m_pos_now + Vec3::new(0.0, 2.8, 5.5),
            forward: Vec3::new(0.0, -0.35, -0.94)
                .try_normalize()
                .unwrap_or(-Vec3::Z),
            up: Vec3::Y,
            velocity: self.world.body(self.marble_body).unwrap().velocity,
        };
        let frames = (fixed_dt * 48_000.0).round().clamp(64.0, 800.0) as usize;
        self.audio
            .mix_stereo_f32(&mut self.audio_buf, frames, 48_000);
        let energy: f32 = self.audio_buf[..frames * 2]
            .iter()
            .map(|s| s * s)
            .sum::<f32>();
        self.last_audio_rms = (energy / (frames * 2) as f32).sqrt();
    }

    fn render(&mut self, alpha: f32, width: u32, height: u32) -> Result<Frame, AppError> {
        if width == 0 || height == 0 {
            return Err(AppError::InvalidConfig("viewport dimensions must be > 0"));
        }
        let cur_pos = self.world.body(self.marble_body).unwrap().position;
        let interp = self.prev_marble_pos.lerp(cur_pos, alpha.clamp(0.0, 1.0));
        let eye = interp + Vec3::new(0.0, 4.2, 7.2);
        let target = interp + Vec3::new(0.0, 0.2, -2.5);
        let aspect = width as f32 / height as f32;
        let cam = PerspectiveCamera::new(eye, target, Vec3::Y, FRAC_PI_4, aspect, 0.1, 140.0)?;
        let view = cam.view_matrix()?;
        let proj = cam.projection_matrix()?;
        let mut frame = self.stage.extract_with_camera(view, proj, eye, true)?;
        frame.clear = [0.025, 0.042, 0.075, 1.0];
        frame.time = self.elapsed;
        frame.particle_batches.push(ParticleBatch {
            instances: self
                .particles
                .particles()
                .iter()
                .map(|p| ParticleInstance {
                    position_size: [p.position.x, p.position.y, p.position.z, p.size],
                    color: p.color,
                })
                .collect(),
            texture: None,
            additive: true,
        });
        let _ = PI;
        Ok(frame)
    }
}

/// Scripted autopilot input steering the marble reliably through the entire obstacle course
/// (used by CLI demo and deterministic 600-frame CI soak test).
#[must_use]
pub fn scripted_course_input(game: &MarbleCourseGame) -> InputState {
    let tm = game.telemetry();
    let target_x = if tm.marble_pos.z < -14.5 && tm.marble_pos.z > -21.5 {
        tm.platform_pos.x
    } else {
        0.0
    };
    let steer = ((target_x - tm.marble_pos.x) * 1.1).clamp(-1.0, 1.0);
    let forward = if tm.goal_reached { 0.0 } else { 0.85 };
    InputState {
        move_axis: [steer, forward],
        ..Default::default()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn soak_600_frames_completes_course_with_kinematic_platform_and_triggers() {
        let mut game = MarbleCourseGame::new().unwrap();
        let mut runner = LoopRunner::new(1.0 / 60.0);
        let mut peak_audio_rms = 0.0_f32;
        let mut platform_min_x = f32::INFINITY;
        let mut platform_max_x = f32::NEG_INFINITY;
        let mut last_frame = None;

        for step_idx in 0..600 {
            let input = scripted_course_input(&game);
            let (frame, ticks) = runner
                .step_frame(&mut game, 1.0 / 60.0, &input, 160, 90)
                .unwrap();
            assert_eq!(ticks, 1);
            let tm = game.telemetry();
            assert!(
                tm.marble_pos.is_finite() && tm.platform_pos.is_finite(),
                "non-finite state at frame {step_idx}"
            );
            platform_min_x = platform_min_x.min(tm.platform_pos.x);
            platform_max_x = platform_max_x.max(tm.platform_pos.x);
            peak_audio_rms = peak_audio_rms.max(tm.audio_rms);
            if step_idx == 599 {
                last_frame = Some(frame);
            }
        }

        let tm = game.telemetry();
        assert!(
            platform_max_x - platform_min_x > 1.2,
            "kinematic bridge must oscillate (range [{platform_min_x:.2}, {platform_max_x:.2}])"
        );
        assert!(
            tm.checkpoint_reached,
            "marble failed to activate mid-course checkpoint (pos={:?})",
            tm.marble_pos
        );
        assert!(
            tm.coins_collected >= 2,
            "expected >= 2 coins collected, got {} (pos={:?})",
            tm.coins_collected,
            tm.marble_pos
        );
        assert!(
            tm.goal_reached,
            "marble failed to reach goal portal in 600 frames (pos={:?})",
            tm.marble_pos
        );
        assert!(
            peak_audio_rms > 0.01,
            "expected spatial pickup/goal audio energy > 0.01, got {peak_audio_rms}"
        );
        assert!(tm.live_particles > 0, "expected live spark trail particles");

        // Verify the extracted frame renders cleanly on the deterministic CPU reference rasterizer.
        let frame = last_frame.unwrap();
        let mut fb = SoftwareFramebuffer::new(160, 90).unwrap();
        fb.render(&frame).unwrap();
        assert!(fb.depth().iter().any(|&d| d < 1.0));
    }
}
