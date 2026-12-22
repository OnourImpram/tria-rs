//! Headless CLI runner for the Tria.rs 3D Marble Obstacle Course vertical slice.
//!
//! Run with:
//! `cargo run --locked --release --manifest-path apps/showcase-game/Cargo.toml -- --frames 360`
use std::{env, path::PathBuf};

use tria::prelude::*;
use tria_showcase_game::{MarbleCourseGame, scripted_course_input};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut frames: usize = 360;
    let mut out_ppm: Option<PathBuf> = None;
    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--frames" => {
                if let Some(v) = args.next() {
                    frames = v.parse()?;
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
    for _ in 0..frames {
        let input = scripted_course_input(&game);
        let (frame, _) = runner.step_frame(&mut game, 1.0 / 60.0, &input, 320, 180)?;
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

    if let (Some(path), Some(frame)) = (out_ppm, last_frame) {
        let mut fb = SoftwareFramebuffer::new(320, 180).ok_or("invalid dimensions")?;
        fb.render(&frame)?;
        fb.write_ppm(&path)?;
        println!("Wrote CPU reference frame to {}", path.display());
    }
    Ok(())
}
