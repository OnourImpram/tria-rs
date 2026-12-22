//! Bounded parallel rendering of independent cameras or animation frames.
use crate::{Frame, FrameError, SoftwareFramebuffer, bands::auto_workers};

/// Frame-level parallelism. Each worker receives disjoint caller-owned targets,
/// with stable result order and no implicit framebuffer allocations. On WebAssembly
/// this API executes serially. All inputs are validated before writing a pixel.
/// If a later allocation fails, discard the affected batch.
pub fn render_batch(
    frames: &[Frame],
    targets: &mut [SoftwareFramebuffer],
    workers: usize,
) -> Result<(), FrameError> {
    if workers == 0 || targets.len() != frames.len() {
        return Err(FrameError::Size);
    }
    if frames.is_empty() {
        return Ok(());
    }
    for frame in frames {
        frame.validate()?
    }
    #[cfg(not(target_arch = "wasm32"))]
    {
        let limit = workers
            .min(std::thread::available_parallelism().map_or(1, usize::from))
            .min(32);
        if limit > 1 && frames.len() > 1 {
            return std::thread::scope(|scope| {
                let mut joins = Vec::new();
                let n = frames.len().div_ceil(limit);
                for (f, t) in frames.chunks(n).zip(targets.chunks_mut(n)) {
                    let job = std::thread::Builder::new()
                        .spawn_scoped(scope, move || serial(f, t, 1))
                        .map_err(|_| FrameError::Size)?;
                    joins.push(job);
                }
                for job in joins {
                    job.join()
                        .unwrap_or_else(|panic| std::panic::resume_unwind(panic))?
                }
                Ok(())
            });
        }
    }
    let each = targets[0].pixels().len();
    serial(frames, targets, workers.min(auto_workers(each)))
}
fn serial(
    frames: &[Frame],
    targets: &mut [SoftwareFramebuffer],
    workers: usize,
) -> Result<(), FrameError> {
    for (f, t) in frames.iter().zip(targets) {
        t.render_with_workers(f, workers)?
    }
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    use tria_math::{Mat4, Vec3};
    #[test]
    fn ordered_same_as_serial() {
        let mut f = vec![Frame::new(Mat4::IDENTITY, Vec3::Z); 11];
        for (i, frame) in f.iter_mut().enumerate() {
            frame.clear[0] = i as f32 / 10.;
        }
        let mut a = vec![SoftwareFramebuffer::new(45, 21).unwrap(); 11];
        let mut b = a.clone();
        render_batch(&f, &mut a, 4).unwrap();
        render_batch(&f, &mut b, 1).unwrap();
        assert_eq!(a, b);
        f[0].clear[0] = 1.;
        f[10].sun.direction = Vec3::ZERO;
        assert!(render_batch(&f, &mut a, 5).is_err());
        assert_eq!(a, b);
        assert!(render_batch(&[], &mut a, 1).is_err());
    }
}
