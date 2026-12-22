//! Pure-Rust, zero-`unsafe` spatial 3D audio engine for Tria.rs.
//!
//! Features listener/source pose tracking, distance attenuation (`Inverse`,
//! `Linear`, `Exponential`), equal-power azimuth/elevation stereo panning,
//! Woodworth spherical-head ITD micro-delay buffers, Doppler pitch-shift ratio,
//! looping/one-shot clip playback, scene-graph synchronization, and deterministic
//! stereo mixing with a smooth soft limiter.

use std::collections::BTreeMap;
use std::f32::consts::{FRAC_PI_2, PI};
use std::sync::Arc;

use tria_math::Vec3;
use tria_scene::{NodeId, Scene};

/// Maximum per-ear ITD micro-delay ring buffer length in samples (supports ~1.33 ms at 48 kHz).
const ITD_BUF_LEN: usize = 64;

/// Distance attenuation curve for a [`SpatialSource`].
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum AttenuationModel {
    /// Inverse-distance falloff (`ref_distance / (ref_distance + rolloff * (d - ref_distance))`).
    #[default]
    Inverse,
    /// Linear ramp from `1.0` at `ref_distance` to `0.0` at `max_distance`.
    Linear,
    /// Exponential power falloff (`(d / ref_distance).powf(-rolloff)`).
    Exponential,
}

/// Alias matching the v1 distance model naming.
pub type DistanceModel = AttenuationModel;

/// Unique identifier for an [`AudioSource`] inside a [`SpatialAudioEngine`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct SourceId(pub usize);

/// World-space audio listener pose (usually synchronized with the active camera).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct AudioListener {
    /// World-space listener position.
    pub position: Vec3,
    /// Normalized forward look direction.
    pub forward: Vec3,
    /// Normalized up vector.
    pub up: Vec3,
    /// World-space velocity for Doppler calculations.
    pub velocity: Vec3,
}

impl Default for AudioListener {
    fn default() -> Self {
        Self {
            position: Vec3::ZERO,
            forward: -Vec3::Z,
            up: Vec3::Y,
            velocity: Vec3::ZERO,
        }
    }
}

impl AudioListener {
    /// Returns the listener's orthonormal right axis (`forward x up`).
    #[must_use]
    pub fn right(&self) -> Vec3 {
        let fwd = self.forward.try_normalize().unwrap_or(-Vec3::Z);
        let up = self.up.try_normalize().unwrap_or(Vec3::Y);
        fwd.cross(up).try_normalize().unwrap_or(Vec3::X)
    }

    /// Extracts an [`AudioListener`] pose from a scene node's world matrix (local `-Z` forward, `+Y` up).
    #[must_use]
    pub fn from_scene_node(scene: &Scene, node: NodeId, velocity: Vec3) -> Option<Self> {
        let world = scene.world_matrix(node).ok()?;
        let position = world.transform_point(Vec3::ZERO)?;
        let forward = world
            .transform_vector(-Vec3::Z)
            .try_normalize()
            .unwrap_or(-Vec3::Z);
        let up = world
            .transform_vector(Vec3::Y)
            .try_normalize()
            .unwrap_or(Vec3::Y);
        Some(Self {
            position,
            forward,
            up,
            velocity,
        })
    }
}

/// World-space positional sound emitter configuration.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SpatialSource {
    /// World-space emitter position.
    pub position: Vec3,
    /// World-space velocity for Doppler calculations.
    pub velocity: Vec3,
    /// Base linear gain in `[0.0, 1.0]`.
    pub gain: f32,
    /// Reference distance where attenuation begins (`> 0.0`).
    pub ref_distance: f32,
    /// Maximum audible distance (`>= ref_distance`).
    pub max_distance: f32,
    /// Attenuation rolloff factor (`>= 0.0`).
    pub rolloff: f32,
    /// Distance attenuation curve.
    pub model: AttenuationModel,
}

impl Default for SpatialSource {
    fn default() -> Self {
        Self {
            position: Vec3::ZERO,
            velocity: Vec3::ZERO,
            gain: 1.0,
            ref_distance: 1.0,
            max_distance: 100.0,
            rolloff: 1.0,
            model: AttenuationModel::Inverse,
        }
    }
}

impl SpatialSource {
    /// Evaluates the linear distance gain at distance `d` from the listener.
    #[must_use]
    pub fn attenuation(&self, distance: f32) -> f32 {
        if !distance.is_finite() || distance < 0.0 || self.ref_distance <= 0.0 {
            return 0.0;
        }
        let d = distance.clamp(self.ref_distance, self.max_distance.max(self.ref_distance));
        let factor = match self.model {
            AttenuationModel::Inverse => {
                self.ref_distance
                    / (self.ref_distance + self.rolloff.max(0.0) * (d - self.ref_distance))
            }
            AttenuationModel::Linear => {
                let span = (self.max_distance - self.ref_distance).max(1e-5);
                1.0 - self.rolloff.max(0.0) * ((d - self.ref_distance) / span)
            }
            AttenuationModel::Exponential => (d / self.ref_distance).powf(-self.rolloff.max(0.0)),
        };
        (factor * self.gain).clamp(0.0, 1.0)
    }

    /// Computes listener-relative `(azimuth, elevation)` in radians.
    ///
    /// Azimuth is `0.0` straight ahead, `+PI/2` right, `-PI/2` left, `+/-PI` behind.
    /// Elevation is `+PI/2` overhead and `-PI/2` below.
    #[must_use]
    pub fn azimuth_elevation(&self, listener: &AudioListener) -> (f32, f32) {
        let to_src = self.position - listener.position;
        let Some(dir) = to_src.try_normalize() else {
            return (0.0, 0.0);
        };
        let fwd = listener.forward.try_normalize().unwrap_or(-Vec3::Z);
        let right = listener.right();
        let up = right.cross(fwd).try_normalize().unwrap_or(Vec3::Y);
        let az = dir.dot(right).atan2(dir.dot(fwd));
        let el = dir.dot(up).clamp(-1.0, 1.0).asin();
        (az, el)
    }

    /// Computes equal-power stereo `(left, right)` gains including distance attenuation
    /// and mild front/back + elevation pinna shading.
    #[must_use]
    pub fn stereo_gains(&self, listener: &AudioListener) -> (f32, f32) {
        let dist = (self.position - listener.position).length();
        let atten = self.attenuation(dist);
        let (az, el) = self.azimuth_elevation(listener);
        let pan = az.sin().clamp(-1.0, 1.0); // -1 = full left, +1 = full right
        let angle = (pan * 0.5 + 0.5) * FRAC_PI_2;
        let mut left = angle.cos();
        let mut right = angle.sin();
        // Subtle cue distinguishing rear/overhead emitters without muting them.
        let rear_shade = 0.88 + 0.12 * az.cos();
        let elev_shade = 0.90 + 0.10 * el.cos();
        let shade = rear_shade * elev_shade * atten;
        left *= shade;
        right *= shade;
        (left, right)
    }

    /// Computes the interaural time difference (Woodworth spherical-head model) in seconds.
    ///
    /// Positive means sound arrives at the right ear first (delay the left ear);
    /// negative means sound arrives at the left ear first (delay the right ear).
    #[must_use]
    pub fn itd_delay_seconds(
        &self,
        listener: &AudioListener,
        head_radius_m: f32,
        speed_of_sound: f32,
    ) -> f32 {
        let c = speed_of_sound.max(1.0);
        let r = head_radius_m.max(0.0);
        let (az, el) = self.azimuth_elevation(listener);
        let lateral = (az.sin() * el.cos()).clamp(-1.0, 1.0);
        let theta = lateral.abs().asin();
        let delay = (r / c) * (theta + theta.sin());
        delay.copysign(lateral)
    }

    /// Computes the Doppler pitch-shift ratio (`> 1.0` when approaching, `< 1.0` when receding).
    #[must_use]
    pub fn doppler_ratio(
        &self,
        listener: &AudioListener,
        speed_of_sound: f32,
        doppler_factor: f32,
    ) -> f32 {
        if doppler_factor <= 0.0 || speed_of_sound <= 1.0 {
            return 1.0;
        }
        let to_src = self.position - listener.position;
        let Some(dir) = to_src.try_normalize() else {
            return 1.0;
        };
        let c = speed_of_sound;
        // Positive when moving closer along the line connecting listener and source.
        let v_listener_toward = listener.velocity.dot(dir) * doppler_factor;
        let v_source_toward = -self.velocity.dot(dir) * doppler_factor;
        let num = (c + v_listener_toward).max(c * 0.1);
        let den = (c - v_source_toward).max(c * 0.1);
        (num / den).clamp(0.25, 4.0)
    }
}

/// Immutable mono `f32` PCM audio clip.
#[derive(Clone, Debug)]
pub struct AudioClip {
    /// Native sample rate in Hertz (`> 0`).
    pub sample_rate: u32,
    /// Mono PCM samples in `[-1.0, 1.0]`.
    pub samples: Arc<[f32]>,
}

impl AudioClip {
    /// Builds a clip from raw mono samples and sample rate.
    #[must_use]
    pub fn from_mono(sample_rate: u32, samples: Vec<f32>) -> Self {
        Self {
            sample_rate: sample_rate.max(1),
            samples: samples.into(),
        }
    }

    /// Generates a deterministic sine-wave clip useful for procedural sound effects and tests.
    #[must_use]
    pub fn sine(freq_hz: f32, duration_s: f32, sample_rate: u32, amplitude: f32) -> Self {
        let sr = sample_rate.max(1);
        let frames = (duration_s.max(0.0) * sr as f32).round() as usize;
        let amp = amplitude.clamp(0.0, 1.0);
        let mut samples = Vec::with_capacity(frames);
        for i in 0..frames {
            let phase = (i as f32 / sr as f32) * freq_hz * 2.0 * PI;
            samples.push(phase.sin() * amp);
        }
        Self::from_mono(sr, samples)
    }

    /// Duration in seconds.
    #[must_use]
    pub fn duration_seconds(&self) -> f32 {
        self.samples.len() as f32 / self.sample_rate as f32
    }

    /// Linearly interpolates a sample at fractional index `cursor`.
    #[must_use]
    pub fn sample_linear(&self, cursor: f64, looping: bool) -> f32 {
        let len = self.samples.len();
        if len == 0 || cursor < 0.0 {
            return 0.0;
        }
        let idx = cursor.floor() as usize;
        let frac = (cursor - idx as f64) as f32;
        if idx >= len {
            return 0.0;
        }
        let s0 = self.samples[idx];
        let s1 = if idx + 1 < len {
            self.samples[idx + 1]
        } else if looping {
            self.samples[0]
        } else {
            0.0
        };
        s0 + (s1 - s0) * frac
    }
}

/// Active spatialized sound playback instance.
#[derive(Clone, Debug)]
pub struct AudioSource {
    /// Spatial pose and attenuation parameters.
    pub spatial: SpatialSource,
    /// Mono PCM source clip.
    pub clip: AudioClip,
    /// Playback position in clip samples.
    pub cursor: f64,
    /// Playback active flag.
    pub playing: bool,
    /// Loop back to sample 0 at clip end.
    pub looping: bool,
    /// Extra pitch multiplier (`> 0.0`).
    pub pitch: f32,
    /// Per-source linear mix volume (`>= 0.0`).
    pub volume: f32,
    /// Optional scene node whose world transform drives `spatial.position`.
    pub node: Option<NodeId>,
    delay_l: [f32; ITD_BUF_LEN],
    delay_r: [f32; ITD_BUF_LEN],
    delay_pos: usize,
}

impl AudioSource {
    /// Creates a playing or paused source backed by `clip`.
    #[must_use]
    pub fn new(spatial: SpatialSource, clip: AudioClip) -> Self {
        Self {
            spatial,
            clip,
            cursor: 0.0,
            playing: true,
            looping: false,
            pitch: 1.0,
            volume: 1.0,
            node: None,
            delay_l: [0.0; ITD_BUF_LEN],
            delay_r: [0.0; ITD_BUF_LEN],
            delay_pos: 0,
        }
    }

    /// Builder setting `looping`.
    #[must_use]
    pub const fn with_looping(mut self, looping: bool) -> Self {
        self.looping = looping;
        self
    }

    /// Builder attaching a scene [`NodeId`] for automatic position/velocity sync.
    #[must_use]
    pub const fn with_node(mut self, node: NodeId) -> Self {
        self.node = Some(node);
        self
    }

    /// Resets playback cursor and ITD delay lines.
    pub fn restart(&mut self) {
        self.cursor = 0.0;
        self.playing = true;
        self.delay_l = [0.0; ITD_BUF_LEN];
        self.delay_r = [0.0; ITD_BUF_LEN];
        self.delay_pos = 0;
    }

    fn push_read_delay(
        buf: &mut [f32; ITD_BUF_LEN],
        pos: usize,
        sample: f32,
        delay_samples: usize,
    ) -> f32 {
        buf[pos] = sample;
        let d = delay_samples.min(ITD_BUF_LEN - 1);
        let read_idx = (pos + ITD_BUF_LEN - d) % ITD_BUF_LEN;
        buf[read_idx]
    }
}

/// Deterministic, zero-`unsafe` 3D spatial audio mixer.
#[derive(Clone, Debug)]
pub struct SpatialAudioEngine {
    /// Active listener pose.
    pub listener: AudioListener,
    /// Speed of sound in meters per second (default `343.0`).
    pub speed_of_sound: f32,
    /// Doppler pitch-shift scale factor (`0.0` disables Doppler, default `1.0`).
    pub doppler_factor: f32,
    /// Spherical head radius for ITD delay in meters (default `0.0875`).
    pub head_radius: f32,
    /// Master output gain multiplier (default `1.0`).
    pub master_gain: f32,
    /// Enables Woodworth interaural time difference micro-delay lines.
    pub enable_itd: bool,
    next_id: usize,
    sources: BTreeMap<SourceId, AudioSource>,
}

impl Default for SpatialAudioEngine {
    fn default() -> Self {
        Self::new(AudioListener::default())
    }
}

impl SpatialAudioEngine {
    /// Creates an empty mixer anchored at `listener`.
    #[must_use]
    pub fn new(listener: AudioListener) -> Self {
        Self {
            listener,
            speed_of_sound: 343.0,
            doppler_factor: 1.0,
            head_radius: 0.0875,
            master_gain: 1.0,
            enable_itd: true,
            next_id: 0,
            sources: BTreeMap::new(),
        }
    }

    /// Registers a spatial audio source and returns its [`SourceId`].
    pub fn add_source(&mut self, source: AudioSource) -> SourceId {
        let id = SourceId(self.next_id);
        self.next_id += 1;
        self.sources.insert(id, source);
        id
    }

    /// Looks up a source by ID.
    #[must_use]
    pub fn source(&self, id: SourceId) -> Option<&AudioSource> {
        self.sources.get(&id)
    }

    /// Looks up a mutable source by ID.
    pub fn source_mut(&mut self, id: SourceId) -> Option<&mut AudioSource> {
        self.sources.get_mut(&id)
    }

    /// Removes a source from the mixer.
    pub fn remove_source(&mut self, id: SourceId) -> Option<AudioSource> {
        self.sources.remove(&id)
    }

    /// Synchronizes the listener (if `listener_node` is provided) and all node-bound sources
    /// from `scene`, estimating velocities via finite difference when `dt > 0`.
    pub fn sync_from_scene(&mut self, scene: &Scene, listener_node: Option<NodeId>, dt: f32) {
        let valid_dt = dt.is_finite() && dt > 1e-6;
        if let Some(node) = listener_node
            && let Some(pose) = AudioListener::from_scene_node(scene, node, Vec3::ZERO)
        {
            let vel = if valid_dt {
                (pose.position - self.listener.position) / dt
            } else {
                self.listener.velocity
            };
            self.listener = AudioListener {
                velocity: vel,
                ..pose
            };
        }
        for src in self.sources.values_mut() {
            let Some(node) = src.node else { continue };
            let Ok(world) = scene.world_matrix(node) else {
                continue;
            };
            let Some(new_pos) = world.transform_point(Vec3::ZERO) else {
                continue;
            };
            if valid_dt {
                src.spatial.velocity = (new_pos - src.spatial.position) / dt;
            }
            src.spatial.position = new_pos;
        }
    }

    /// Mixes all active sources into interleaved stereo `f32` frames `[L0, R0, L1, R1, ...]`
    /// and applies a smooth soft limiter guaranteeing output stays within `[-1.0, 1.0]`.
    pub fn mix_stereo_f32(&mut self, out: &mut [f32], frames: usize, sample_rate: u32) {
        let sr = sample_rate.max(1);
        let n_frames = frames.min(out.len() / 2);
        for s in &mut out[..n_frames * 2] {
            *s = 0.0;
        }
        if n_frames == 0 {
            return;
        }

        let listener = self.listener;
        let speed_of_sound = self.speed_of_sound;
        let doppler_factor = self.doppler_factor;
        let head_radius = self.head_radius;
        let enable_itd = self.enable_itd;

        for src in self.sources.values_mut() {
            if !src.playing || src.clip.samples.is_empty() {
                continue;
            }
            let (gain_l, gain_r) = src.spatial.stereo_gains(&listener);
            let doppler = src
                .spatial
                .doppler_ratio(&listener, speed_of_sound, doppler_factor);
            let step = (src.clip.sample_rate as f64 / sr as f64)
                * f64::from(src.pitch.max(0.01) * doppler);
            let (delay_l_samp, delay_r_samp) = if enable_itd {
                let itd_s = src
                    .spatial
                    .itd_delay_seconds(&listener, head_radius, speed_of_sound);
                let samp = (itd_s.abs() * sr as f32).round() as usize;
                if itd_s > 0.0 {
                    (samp, 0) // right ear closer -> delay left
                } else {
                    (0, samp) // left ear closer -> delay right
                }
            } else {
                (0, 0)
            };

            let len = src.clip.samples.len() as f64;
            let vol = src.volume.max(0.0);
            for f in 0..n_frames {
                if !src.playing {
                    break;
                }
                let raw = src.clip.sample_linear(src.cursor, src.looping) * vol;
                let pos = src.delay_pos;
                let dl = AudioSource::push_read_delay(&mut src.delay_l, pos, raw, delay_l_samp);
                let dr = AudioSource::push_read_delay(&mut src.delay_r, pos, raw, delay_r_samp);
                src.delay_pos = (pos + 1) % ITD_BUF_LEN;

                out[f * 2] += dl * gain_l;
                out[f * 2 + 1] += dr * gain_r;

                src.cursor += step;
                if src.cursor >= len {
                    if src.looping {
                        src.cursor %= len;
                    } else {
                        src.playing = false;
                        src.cursor = len;
                    }
                }
            }
        }

        // Master gain + smooth soft limiter (`tanh`) guaranteeing finite output in [-1, 1].
        let master = if self.master_gain.is_finite() {
            self.master_gain.max(0.0)
        } else {
            1.0
        };
        for s in &mut out[..n_frames * 2] {
            let scaled = *s * master;
            *s = if scaled.is_finite() {
                scaled.tanh()
            } else {
                0.0
            };
        }
    }

    /// Mixes `frames` stereo frames into an interleaved buffer and writes them to `sink`.
    pub fn render_to_sink<S: AudioOutputSink>(
        &mut self,
        sink: &mut S,
        frames: usize,
        sample_rate: u32,
    ) {
        let mut buf = vec![0.0_f32; frames.saturating_mul(2)];
        self.mix_stereo_f32(&mut buf, frames, sample_rate);
        sink.write_interleaved_stereo(&buf, sample_rate);
    }
}

/// Device-agnostic stereo PCM sink consumed by WebAudio `AudioWorklet`, native OS audio adapters,
/// or headless test harnesses while keeping core `tria-audio` 100% `#![forbid(unsafe_code)]`.
pub trait AudioOutputSink {
    /// Consumes interleaved stereo `f32` PCM samples `[L0, R0, L1, R1, ...]` in `[-1.0, 1.0]`.
    fn write_interleaved_stereo(&mut self, samples: &[f32], sample_rate: u32);
}

/// Bounded pure-Rust stereo PCM ring buffer implementing [`AudioOutputSink`] for pull-based
/// audio callbacks (`AudioWorkletNode`, native adapters, or offline diagnostics).
#[derive(Clone, Debug)]
pub struct PcmRingSink {
    buffer: Vec<f32>,
    capacity_samples: usize,
    sample_rate: u32,
}

impl PcmRingSink {
    /// Creates a ring sink holding at most `max_frames` interleaved stereo frames.
    #[must_use]
    pub fn new(max_frames: usize) -> Self {
        let cap = max_frames.max(1).saturating_mul(2);
        Self {
            buffer: Vec::with_capacity(cap),
            capacity_samples: cap,
            sample_rate: 48_000,
        }
    }

    /// Sample rate of the most recent block delivered to this sink.
    #[must_use]
    pub const fn sample_rate(&self) -> u32 {
        self.sample_rate
    }

    /// Number of complete stereo frames currently buffered.
    #[must_use]
    pub fn available_frames(&self) -> usize {
        self.buffer.len() / 2
    }

    /// Pops up to `frames` interleaved stereo frames into `dst` (zero-padding any underrun)
    /// and returns the number of frames pulled from the queue.
    pub fn pop_stereo(&mut self, dst: &mut [f32], frames: usize) -> usize {
        let want_frames = frames.min(dst.len() / 2);
        let avail_frames = self.available_frames().min(want_frames);
        let copy_samples = avail_frames * 2;
        dst[..copy_samples].copy_from_slice(&self.buffer[..copy_samples]);
        self.buffer.drain(..copy_samples);
        for s in &mut dst[copy_samples..want_frames * 2] {
            *s = 0.0;
        }
        avail_frames
    }
}

impl AudioOutputSink for PcmRingSink {
    fn write_interleaved_stereo(&mut self, samples: &[f32], sample_rate: u32) {
        self.sample_rate = sample_rate.max(1);
        let aligned = samples.len() & !1;
        if aligned == 0 {
            return;
        }
        if aligned >= self.capacity_samples {
            self.buffer.clear();
            self.buffer
                .extend_from_slice(&samples[aligned - self.capacity_samples..aligned]);
            return;
        }
        let overflow = (self.buffer.len() + aligned).saturating_sub(self.capacity_samples);
        if overflow > 0 {
            self.buffer.drain(..(overflow & !1));
        }
        self.buffer.extend_from_slice(&samples[..aligned]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tria_scene::Node;

    #[test]
    fn spatial_source_attenuation_decreases_with_distance() {
        let listener = AudioListener::default();
        let src = SpatialSource {
            model: AttenuationModel::Inverse,
            ..Default::default()
        };
        let near = src.attenuation((src.position - listener.position).length() + 1.0);
        let far = src.attenuation(10.0);
        assert!((near - 1.0).abs() < 1e-6);
        assert!(far < near && far > 0.0);
    }

    #[test]
    fn panning_doppler_and_itd_behave_physically() {
        let listener = AudioListener::default();
        let right = SpatialSource {
            position: Vec3::new(5.0, 0.0, 0.0),
            ..Default::default()
        };
        let (gl, gr) = right.stereo_gains(&listener);
        assert!(gr > gl * 5.0, "expected strong right pan: l={gl} r={gr}");
        assert!(right.itd_delay_seconds(&listener, 0.0875, 343.0) > 0.0003);

        let approaching = SpatialSource {
            position: Vec3::new(0.0, 0.0, -10.0),
            velocity: Vec3::new(0.0, 0.0, 34.3),
            ..Default::default()
        };
        let receding = SpatialSource {
            position: Vec3::new(0.0, 0.0, -10.0),
            velocity: Vec3::new(0.0, 0.0, -34.3),
            ..Default::default()
        };
        assert!(approaching.doppler_ratio(&listener, 343.0, 1.0) > 1.05);
        assert!(receding.doppler_ratio(&listener, 343.0, 1.0) < 0.95);
    }

    #[test]
    fn engine_mixes_deterministically_with_limiter_and_scene_sync() {
        let mut scene = Scene::new();
        let ear = scene.add_root(Node::new("listener")).unwrap();
        let bell = scene.add_root(Node::new("bell")).unwrap();
        scene
            .node_mut(bell)
            .unwrap()
            .transform_mut()
            .set_translation(Vec3::new(4.0, 0.0, -1.0));

        let clip = AudioClip::sine(440.0, 0.25, 48_000, 0.9);
        let build = || {
            let mut eng = SpatialAudioEngine {
                master_gain: 3.0, // exercises soft limiter
                ..Default::default()
            };
            let src = AudioSource::new(SpatialSource::default(), clip.clone())
                .with_looping(true)
                .with_node(bell);
            eng.add_source(src);
            eng.sync_from_scene(&scene, Some(ear), 1.0 / 60.0);
            eng
        };

        let mut e1 = build();
        let mut e2 = build();
        let mut b1 = vec![0.0_f32; 512 * 2];
        let mut b2 = vec![0.0_f32; 512 * 2];
        e1.mix_stereo_f32(&mut b1, 512, 48_000);
        e2.mix_stereo_f32(&mut b2, 512, 48_000);

        for (x, y) in b1.iter().zip(b2.iter()) {
            assert_eq!(x.to_bits(), y.to_bits());
            assert!(x.is_finite() && x.abs() <= 1.0);
        }
        let rms_l: f32 = b1.iter().step_by(2).map(|v| v * v).sum();
        let rms_r: f32 = b1.iter().skip(1).step_by(2).map(|v| v * v).sum();
        assert!(rms_r > rms_l * 4.0, "expected louder right channel");
    }

    #[test]
    fn pcm_ring_sink_streams_bounded_stereo_frames() {
        let mut eng = SpatialAudioEngine::default();
        let clip = AudioClip::sine(440.0, 0.2, 48_000, 0.6);
        eng.add_source(AudioSource::new(SpatialSource::default(), clip).with_looping(true));
        let mut sink = PcmRingSink::new(256);
        eng.render_to_sink(&mut sink, 512, 48_000);
        assert_eq!(sink.sample_rate(), 48_000);
        assert_eq!(sink.available_frames(), 256);
        let mut pulled = vec![0.0_f32; 300 * 2];
        let got = sink.pop_stereo(&mut pulled, 300);
        assert_eq!(got, 256);
        assert_eq!(sink.available_frames(), 0);
        assert!(pulled[..256 * 2].iter().any(|&v| v.abs() > 1e-3));
        assert!(pulled[256 * 2..].iter().all(|&v| v == 0.0));
    }
}
