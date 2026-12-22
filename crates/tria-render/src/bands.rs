//! Deterministic work splitting for the CPU renderer.
use std::sync::Mutex;

/// Worker threads for one image. WebAssembly has no threads to spawn, and small
/// images finish before a thread would start.
pub(crate) fn auto_workers(pixels: usize) -> usize {
    if cfg!(target_arch = "wasm32") || pixels < 128 * 128 {
        return 1;
    }
    std::thread::available_parallelism()
        .map_or(1, usize::from)
        .min(16)
}

/// Runs `work` once per job. Jobs own disjoint data, so the result does not depend
/// on the number of workers or on scheduling.
pub(crate) fn for_each<J: Send>(jobs: Vec<J>, workers: usize, work: impl Fn(J) + Sync) {
    if workers <= 1 || jobs.len() <= 1 {
        jobs.into_iter().for_each(work);
        return;
    }
    let count = workers.min(jobs.len());
    let queue = Mutex::new(jobs.into_iter());
    let run = || {
        loop {
            // Bind the job first, so the lock is released before the work starts.
            let job = queue.lock().map_or(None, |mut jobs| jobs.next());
            match job {
                Some(job) => work(job),
                None => break,
            }
        }
    };
    std::thread::scope(|scope| {
        for _ in 1..count {
            // A machine that refuses a thread still finishes, on fewer workers.
            if std::thread::Builder::new()
                .spawn_scoped(scope, run)
                .is_err()
            {
                break;
            }
        }
        run();
    });
}

/// Rows per band. Several bands per worker balance uneven scenes.
pub(crate) fn band_rows(height: usize, workers: usize) -> usize {
    if workers <= 1 {
        height
    } else {
        height.div_ceil(workers * 4).max(8)
    }
}

/// Full-width strip of the target that one worker owns.
pub(crate) struct Band<'a> {
    pub width: usize,
    /// Height of the whole image, which fixes the viewport transform.
    pub height: usize,
    /// First row of this strip.
    pub top: usize,
    pub depth: &'a mut [f32],
    pub hdr: &'a mut [[f32; 4]],
}

impl Band<'_> {
    /// One past the last row of this strip.
    pub fn bottom(&self) -> usize {
        self.top + self.depth.len() / self.width
    }

    /// Whether this strip owns an image row, which may lie off the image.
    pub fn owns(&self, y: isize) -> bool {
        usize::try_from(y).is_ok_and(|y| (self.top..self.bottom()).contains(&y))
    }

    /// Index into [`Self::depth`] and [`Self::hdr`] for a pixel inside the strip.
    pub fn index(&self, x: usize, y: usize) -> usize {
        (y - self.top) * self.width + x
    }
}

/// Cuts the attachments into strips.
pub(crate) fn split<'a>(
    width: usize,
    height: usize,
    workers: usize,
    depth: &'a mut [f32],
    hdr: &'a mut [[f32; 4]],
) -> Vec<Band<'a>> {
    let rows = band_rows(height, workers);
    depth
        .chunks_mut(rows * width)
        .zip(hdr.chunks_mut(rows * width))
        .enumerate()
        .map(|(i, (depth, hdr))| Band {
            width,
            height,
            top: i * rows,
            depth,
            hdr,
        })
        .collect()
}

/// Calls `work(y, row)` for every image row, split over workers.
pub(crate) fn for_rows<T: Send>(
    pixels: &mut [T],
    width: usize,
    workers: usize,
    work: impl Fn(usize, &mut [T]) + Sync,
) {
    let rows = band_rows(pixels.len() / width, workers);
    let bands = pixels.chunks_mut(rows * width).enumerate().collect();
    for_each(bands, workers, |(band, pixels): (usize, &mut [T])| {
        for (i, row) in pixels.chunks_mut(width).enumerate() {
            work(band * rows + i, row);
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_job_runs_once_for_any_worker_count() {
        for workers in [1, 2, 7] {
            let mut cells = vec![0_u32; 100];
            for_each(cells.iter_mut().collect(), workers, |c| *c += 1);
            assert!(cells.iter().all(|c| *c == 1));
        }
    }

    #[test]
    fn strips_cover_the_image_in_order() {
        let (mut depth, mut hdr) = (vec![0.0; 5 * 37], vec![[0.0; 4]; 5 * 37]);
        let bands = split(5, 37, 3, &mut depth, &mut hdr);
        let mut next = 0;
        for band in &bands {
            assert_eq!(band.top, next);
            next = band.bottom();
        }
        assert_eq!(next, 37);
    }
}
