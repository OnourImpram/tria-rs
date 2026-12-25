//! Two small, host-only CPU recipes using the same built-in scenes as Studio.
//! No GPU adapter, browser, or external model is required.
use std::fs::{self, OpenOptions};
use std::io::{BufWriter, Write};
use std::path::Path;
use tria::prelude::*;
use tria_studio::{Exhibit, SCENE_SPECS};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const WIDTH: u32 = 160;
const HEIGHT: u32 = 120;
const PBR: &str = "physical-pbr-matrix";
const PHYSICS: &str = "physics-sandbox";
const GROUPS: [&str; 5] = [
    "EON Copper",
    "Clearcoat",
    "Sheen Velvet",
    "Iridescence",
    "Transmission ·",
];
const DROPPED: [&str; 3] = ["Dropped Sphere 1", "Dropped Box 2", "Dropped Capsule 3"];

#[derive(Debug, PartialEq, Eq)]
struct Capture {
    name: &'static str,
    rgba: Vec<u8>,
    covered: usize,
    draws: usize,
}

struct Recipe {
    slug: &'static str,
    id: u32,
    notes: String,
    captures: Vec<Capture>,
}

fn frame(exhibit: &mut Exhibit, id: u32, time: f32, light: f32) -> Result<Frame> {
    let spec = SCENE_SPECS[id as usize];
    let (f, _) = exhibit.frame_sized(
        WIDTH,
        HEIGHT,
        time,
        spec.default_yaw,
        spec.default_pitch,
        spec.default_zoom,
        light,
    )?;
    Ok(f)
}

fn capture(name: &'static str, f: &Frame) -> Result<Capture> {
    let mut buf = SoftwareFramebuffer::new(WIDTH, HEIGHT).ok_or("Invalid framebuffer")?;
    buf.render(f)?;
    let rgba = buf.rgba8().to_vec();
    let covered = buf.depth().iter().filter(|&&d| d < 1.0).count();
    let bg = &rgba[..3];
    let varied = rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| (0..3).any(|i| p[i].abs_diff(bg[i]) > 6))
        .count();
    if covered < 120 || varied < 120 || f.draws.is_empty() {
        return Err("Recipe unexpectedly produced a blank CPU frame".into());
    }
    Ok(Capture {
        name,
        rgba,
        covered,
        draws: f.draws.len(),
    })
}

fn changed(a: &Capture, b: &Capture) -> usize {
    a.rgba
        .as_chunks::<4>()
        .0
        .iter()
        .zip(b.rgba.as_chunks::<4>().0.iter())
        .filter(|(x, y)| x != y)
        .count()
}

fn names(exhibit: &Exhibit) -> Result<Vec<String>> {
    let scene = &exhibit.stage().scene;
    Ok(scene
        .world_nodes()?
        .iter()
        .filter_map(|n| scene.node(n.id))
        .map(|n| n.name().to_owned())
        .collect())
}

fn recipe(slug: &str) -> Result<Recipe> {
    match slug {
        PBR => {
            let mut exhibit = Exhibit::new(1)?;
            let scene_names = names(&exhibit)?;
            let groups: Vec<_> = GROUPS
                .iter()
                .map(|prefix| scene_names.iter().filter(|n| n.starts_with(prefix)).count())
                .collect();
            if groups != [7; 5] {
                return Err("PBR matrix no longer contains five seven-sphere rows".into());
            }
            let before = capture("before", &frame(&mut exhibit, 1, 0.35, -0.28)?)?;
            let after = capture("after", &frame(&mut exhibit, 1, 0.35, 0.9)?)?;
            let diff = changed(&before, &after);
            if diff < 120 {
                return Err("Changing only sun azimuth did not change the CPU image".into());
            }
            Ok(Recipe {
                slug: PBR,
                id: 1,
                notes: format!(
                    "sphere_rows=7,7,7,7,7\nspheres=35\ntime=0.35\nsun_azimuth=-0.28,0.9\nchanged_pixels={diff}\n"
                ),
                captures: vec![before, after],
            })
        }
        PHYSICS => {
            let mut exhibit = Exhibit::new(5)?;
            let initial = exhibit.telemetry().physics_bodies;
            let before = capture("before", &frame(&mut exhibit, 5, 0.0, -0.28)?)?;
            let mut counts = vec![initial];
            for kind in 0..3 {
                counts.push(exhibit.drop_physics_body(kind)?);
            }
            if counts != [initial, initial + 1, initial + 2, initial + 3]
                || exhibit.telemetry().physics_bodies != initial + 3
            {
                return Err("Physics drop counts did not advance by one each".into());
            }
            let scene_names = names(&exhibit)?;
            if !DROPPED
                .iter()
                .all(|expected| scene_names.iter().any(|name| name == expected))
            {
                return Err("Physics drops did not create the expected named scene nodes".into());
            }
            let mut f = frame(&mut exhibit, 5, 0.0, -0.28)?;
            let spawned = capture("spawned", &f)?;
            for step in 1..=10 {
                f = frame(&mut exhibit, 5, step as f32 / 60.0, -0.28)?;
            }
            let after = capture("after", &f)?;
            let spawn_diff = changed(&before, &spawned);
            let step_diff = changed(&spawned, &after);
            if spawn_diff < 120
                || step_diff < 120
                || exhibit.telemetry().physics_bodies != initial + 3
            {
                return Err(
                    "Physics spawn or ordered stepping did not retain a changed CPU image".into(),
                );
            }
            Ok(Recipe {
                slug: PHYSICS,
                id: 5,
                notes: format!(
                    "body_counts={},{},{},{}\ndropped_nodes={}\nsteps=10\nstep_hz=60\nspawn_changed_pixels={spawn_diff}\nstep_changed_pixels={step_diff}\n",
                    counts[0],
                    counts[1],
                    counts[2],
                    counts[3],
                    DROPPED.join(",")
                ),
                captures: vec![before, spawned, after],
            })
        }
        _ => Err(format!("Unknown recipe {slug:?}; choose {PBR} or {PHYSICS}").into()),
    }
}

fn new_file(path: &Path) -> Result<std::fs::File> {
    Ok(OpenOptions::new().write(true).create_new(true).open(path)?)
}

fn save(output: &Path, recipe: Recipe) -> Result<()> {
    // The caller chooses a new child directory. Never overwrite/reuse an
    // existing path, including a symlink. All images are prepared before this.
    fs::create_dir(output)?;
    let mut receipt = format!(
        "scene={}\nid={}\nbackend=cpu\nwidth={WIDTH}\nheight={HEIGHT}\n{}",
        recipe.slug, recipe.id, recipe.notes
    );
    for c in recipe.captures {
        let mut encoder = png::Encoder::new(
            BufWriter::new(new_file(&output.join(format!("{}.png", c.name)))?),
            WIDTH,
            HEIGHT,
        );
        encoder.set_color(png::ColorType::Rgba);
        encoder.set_depth(png::BitDepth::Eight);
        let mut writer = encoder.write_header()?;
        writer.write_image_data(&c.rgba)?;
        writer.finish()?;
        new_file(&output.join(format!("{}.rgba", c.name)))?.write_all(&c.rgba)?;
        receipt.push_str(&format!(
            "{}.covered={}\n{}.draws={}\n",
            c.name, c.covered, c.name, c.draws
        ));
    }
    new_file(&output.join("receipt.txt"))?.write_all(receipt.as_bytes())?;
    print!("{receipt}");
    Ok(())
}

fn run(slug: &str, output: &Path) -> Result<()> {
    if !matches!(slug, PBR | PHYSICS) {
        return Err(format!("Unknown recipe {slug:?}; choose {PBR} or {PHYSICS}").into());
    }
    // Check even dangling symlinks, before the expensive scene build.
    match fs::symlink_metadata(output) {
        Ok(_) => return Err("Recipe output must be a new directory".into()),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
        Err(e) => return Err(e.into()),
    }
    save(output, recipe(slug)?)
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 2 {
        return Err(format!("Usage: scene_recipe <{PBR}|{PHYSICS}> <new-output-directory>").into());
    }
    let slug = args[0].to_str().ok_or("Scene slug must be UTF-8")?;
    run(slug, Path::new(&args[1]))
}

#[cfg(test)]
mod tests {
    use super::*;

    // A separate direct frame call, without the recipe's frame/capture helpers.
    fn direct(exhibit: &mut Exhibit, id: usize, time: f32, light: f32) -> Vec<u8> {
        let spec = SCENE_SPECS[id];
        let (frame, _) = exhibit
            .frame_sized(
                160,
                120,
                time,
                spec.default_yaw,
                spec.default_pitch,
                spec.default_zoom,
                light,
            )
            .unwrap();
        let mut buf = SoftwareFramebuffer::new(160, 120).unwrap();
        buf.render(&frame).unwrap();
        buf.rgba8().to_vec()
    }

    #[test]
    fn pbr_recipe_matches_direct_studio_frames() {
        let actual = recipe(PBR).unwrap();
        let mut ex = Exhibit::new(1).unwrap();
        assert_eq!(actual.captures[0].rgba, direct(&mut ex, 1, 0.35, -0.28));
        assert_eq!(actual.captures[1].rgba, direct(&mut ex, 1, 0.35, 0.9));
        assert!(actual.notes.contains("spheres=35"));
    }

    #[test]
    fn physics_recipe_matches_direct_studio_frames() {
        let actual = recipe(PHYSICS).unwrap();
        let mut ex = Exhibit::new(5).unwrap();
        assert_eq!(ex.telemetry().physics_bodies, 12);
        assert_eq!(actual.captures[0].rgba, direct(&mut ex, 5, 0.0, -0.28));
        assert_eq!(ex.drop_physics_body(0).unwrap(), 13);
        assert_eq!(ex.drop_physics_body(1).unwrap(), 14);
        assert_eq!(ex.drop_physics_body(2).unwrap(), 15);
        assert_eq!(actual.captures[1].rgba, direct(&mut ex, 5, 0.0, -0.28));
        let mut bytes = Vec::new();
        for step in 1..=10 {
            bytes = direct(&mut ex, 5, step as f32 / 60.0, -0.28);
        }
        assert_eq!(actual.captures[2].rgba, bytes);
        assert_eq!(ex.telemetry().physics_bodies, 15);
    }

    #[test]
    fn invalid_slug_and_existing_directory_preserve_sentinel() {
        let path =
            std::env::temp_dir().join(format!("tria-scene-recipe-test-{}", std::process::id()));
        fs::create_dir(&path).unwrap();
        let sentinel = path.join("sentinel");
        fs::write(&sentinel, b"untouched").unwrap();
        let missing = path.join("not-created");
        assert!(run("not-a-scene", &missing).is_err());
        assert!(!missing.exists());
        assert!(run(PBR, &path).is_err());
        assert!(run(PBR, &sentinel).is_err());
        #[cfg(unix)]
        {
            let link = path.join("existing-link");
            std::os::unix::fs::symlink(&sentinel, &link).unwrap();
            assert!(run(PBR, &link).is_err());
            assert!(
                fs::symlink_metadata(&link)
                    .unwrap()
                    .file_type()
                    .is_symlink()
            );
            assert_eq!(fs::read(&link).unwrap(), b"untouched");
        }
        assert_eq!(fs::read(&sentinel).unwrap(), b"untouched");
        fs::remove_dir_all(path).unwrap();
    }
}
