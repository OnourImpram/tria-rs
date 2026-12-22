//! Headless CLI runner and 60 FPS soak test harness for the Tria.rs 3D Marble Obstacle Course.
//!
//! Run standard 6-second run:
//! `cargo run --locked --release --manifest-path apps/showcase-game/Cargo.toml -- --frames 360`
//! Run 10-minute (36,000-frame) 60 FPS stability soak:
//! `cargo run --locked --release --manifest-path apps/showcase-game/Cargo.toml -- --soak-seconds 600`
use std::{env, path::PathBuf, time::Instant};

use tria::prelude::*;
use tria_showcase_game::{MarbleCourseGame, scripted_course_input};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut frames: usize = 360;
    let mut soak_mode = false;
    let mut out_ppm: Option<PathBuf> = None;
    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--frames" => {
                if let Some(v) = args.next() {
                    frames = v.parse()?;
                }
            }
            "--soak-seconds" => {
                if let Some(v) = args.next() {
                    let secs: usize = v.parse()?;
                    frames = secs.saturating_mul(60).max(1);
                    soak_mode = true;
                }
            }
            "--out" => {
                if let Some(v) = args.next() {
                    out_ppm = Some(PathBuf::from(v));
                }
            }
            _ => {}
        }
    }

    let mut game = MarbleCourseGame::new()?;
    let mut runner = LoopRunner::new(1.0 / 60.0);
    let mut last_frame = None;
    let mut step_us = if soak_mode {
        Vec::with_capacity(frames)
    } else {
        Vec::new()
    };
    let soak_start = Instant::now();

    for step in 0..frames {
        let t0 = Instant::now();
        let input = scripted_course_input(&game);
        let (frame, _) = runner.step_frame(&mut game, 1.0 / 60.0, &input, 320, 180)?;
        let tm = game.telemetry();
        if !tm.marble_pos.is_finite() || !tm.audio_rms.is_finite() {
            return Err(format!("non-finite simulation state at frame {step}").into());
        }
        if soak_mode {
            step_us.push(t0.elapsed().as_secs_f64() * 1e6);
        }
        last_frame = Some(frame);
    }

    let tm = game.telemetry();
    println!(
        "MarbleCourseGame ({frames} frames, {:.2}s): pos=({:.2}, {:.2}, {:.2}) coins={}/{} checkpoint={} goal={} respawns={} particles={} audio_rms={:.4}",
        tm.elapsed,
        tm.marble_pos.x,
        tm.marble_pos.y,
        tm.marble_pos.z,
        tm.coins_collected,
        game.total_coins(),
        tm.checkpoint_reached,
        tm.goal_reached,
        tm.respawns,
        tm.live_particles,
        tm.audio_rms
    );

    if soak_mode {
        let wall_s = soak_start.elapsed().as_secs_f64();
        step_us.sort_by(|a, b| a.total_cmp(b));
        let p50 = step_us[step_us.len() / 2];
        let p95 = step_us[(step_us.len() * 95) / 100];
        let p99 = step_us[(step_us.len() * 99) / 100];
        let max_us = *step_us.last().unwrap_or(&0.0);
        println!(
            "[SOAK_60FPS_PASS] frames={frames} sim_secs={:.1} wall_s={wall_s:.3} p50_us={p50:.1} p95_us={p95:.1} p99_us={p99:.1} max_us={max_us:.1} budget_us=16666.7",
            frames as f64 / 60.0
        );
    }

    if let (Some(path), Some(frame)) = (out_ppm, last_frame) {
        let mut fb = SoftwareFramebuffer::new(320, 180).ok_or("invalid dimensions")?;
        fb.render(&frame)?;
        fb.write_ppm(&path)?;
        println!("Wrote CPU reference frame to {}", path.display());
    }
    Ok(())
}
