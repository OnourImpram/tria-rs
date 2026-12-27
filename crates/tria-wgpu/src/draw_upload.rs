//! Frame-data upload bookkeeping independent of the GPU backend.
use std::ops::Range;

/// The vertex ID stream is always 0,1,... across all draw and caster batches.
/// Keep its initialized high-water count until the buffer changes.
#[derive(Default)]
pub(crate) struct SequentialIds {
    initialized: u32,
}

impl SequentialIds {
    pub fn missing(&self, count: u32) -> Range<u32> {
        self.initialized.min(count)..count
    }

    pub fn written(&mut self, count: u32) {
        self.initialized = self.initialized.max(count);
    }

    pub fn invalidate(&mut self) {
        self.initialized = 0;
    }
}

// Limit the extra host allocation even if an adapter accepts a larger buffer.
// 16 MiB tracks over 104,000 160-byte draw records. Larger scenes still use the
// original full upload path, as do allocations the host cannot reserve.
const HOST_MIRROR_LIMIT: usize = 16 * 1024 * 1024;

/// Exact byte mirror for one full-tier draw-record storage buffer or one downlevel frame
/// table in a texture. It is never populated beyond the current GPU allocation.
#[derive(Default)]
pub(crate) struct DrawRecordMirror<const LIMIT: usize = HOST_MIRROR_LIMIT> {
    previous: Vec<u8>,
}

impl<const LIMIT: usize> DrawRecordMirror<LIMIT> {
    /// Release the mirror on graph-cache clear or buffer/device replacement.
    pub fn invalidate(&mut self) {
        self.previous = Vec::new();
    }

    /// Perform at most one write for a frame, aligned to complete records.
    /// On failure to reserve host mirror storage, forget the mirror and use
    /// the original complete upload. Record the bytes only after issuing the write.
    pub fn upload(
        &mut self,
        next: &[u8],
        record_size: usize,
        allocated_size: u64,
        write: impl FnOnce(usize, &[u8]),
    ) -> bool {
        debug_assert!(record_size > 0 && record_size.is_multiple_of(4));
        debug_assert!(next.len().is_multiple_of(record_size));
        // The caller must first ensure GPU allocation; never write beyond it.
        if next.len() as u64 > allocated_size {
            self.invalidate();
            return false;
        }
        if next.len() > LIMIT
            || (next.len() > self.previous.capacity()
                && self
                    .previous
                    .try_reserve_exact(next.len() - self.previous.len())
                    .is_err())
            || self.previous.capacity() > LIMIT
            || self.previous.capacity() as u64 > allocated_size
        {
            self.invalidate();
            if !next.is_empty() {
                write(0, next);
            }
            return true;
        }
        let Some(span) = changed_record_span(&self.previous, next, record_size) else {
            // The prefix remains valid even when the new draw count is smaller.
            // A later growth must upload newly active rows conservatively.
            self.previous.truncate(next.len());
            return true;
        };
        write(span.start, &next[span.clone()]);
        self.previous.resize(next.len(), 0);
        self.previous[span.clone()].copy_from_slice(&next[span]);
        true
    }
}

/// Exact common prefix and suffix of complete records. A grown suffix is
/// unknown, not equal to memory beyond the previous logical record count.
fn changed_record_span(previous: &[u8], next: &[u8], size: usize) -> Option<Range<usize>> {
    let start = previous
        .chunks_exact(size)
        .zip(next.chunks_exact(size))
        .take_while(|(a, b)| a == b)
        .count()
        * size;
    if start == next.len() {
        return None;
    }
    let end = if previous.len() < next.len() {
        next.len()
    } else {
        next.len()
            - previous[..next.len()]
                .rchunks_exact(size)
                .zip(next.rchunks_exact(size))
                .take_while(|(a, b)| a == b)
                .count()
                * size
    };
    Some(start..end)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sequential_id_prefix_reuses_shrink_and_growth_within_high_water() {
        let mut ids = SequentialIds::default();
        assert_eq!(ids.missing(0), 0..0);
        assert_eq!(ids.missing(128), 0..128);
        ids.written(128);
        assert_eq!(ids.missing(128), 128..128);
        assert_eq!(ids.missing(64), 64..64);
        ids.written(64);
        assert_eq!(ids.missing(128), 128..128);
        assert_eq!(ids.missing(180), 128..180);
        ids.written(180);
        ids.invalidate();
        assert_eq!(ids.missing(180), 0..180);
    }

    #[test]
    fn record_mirror_replays_exactly_one_dirty_span_into_simulated_gpu_memory() {
        // Four bytes per stand-in record, 64 bytes of allocated buffer.
        let mut gpu = [0u8; 64];
        let mut mirror = DrawRecordMirror::<64>::default();
        let mut writes = Vec::new();
        let mut upload = |mirror: &mut DrawRecordMirror<64>, next: &[u8]| {
            writes.clear();
            assert!(mirror.upload(next, 4, 64, |off, data| {
                writes.push((off, data.len()));
                gpu[off..off + data.len()].copy_from_slice(data);
            }));
            assert_eq!(&gpu[..next.len()], next);
            writes.clone()
        };
        let first = [1u8; 32];
        assert_eq!(upload(&mut mirror, &first), [(0, 32)]);
        assert!(upload(&mut mirror, &first).is_empty());

        let mut next = first;
        next[5] = 9;
        assert_eq!(upload(&mut mirror, &next), [(4, 4)]);
        next[22] = 3;
        next[2] = 0;
        assert_eq!(
            upload(&mut mirror, &next),
            [(0, 24)],
            "one span, not two small writes"
        );
        assert!(upload(&mut mirror, &next[..24]).is_empty());
        assert_eq!(
            upload(&mut mirror, &next),
            [(24, 8)],
            "newly active rows are unknown"
        );
        assert!(upload(&mut mirror, &[]).is_empty());
        assert_eq!(upload(&mut mirror, &next), [(0, 32)]);
        mirror.invalidate();
        assert_eq!(
            upload(&mut mirror, &next),
            [(0, 32)],
            "new GPU allocation/clear/device"
        );

        // A cap fallback cannot leave metadata that would make a subsequent
        // smaller draw skip rows which were just replaced by a whole write.
        let mut small = DrawRecordMirror::<16>::default();
        let mut writes = Vec::new();
        let mut push = |mirror: &mut DrawRecordMirror<16>, bytes: &[u8]| {
            writes.clear();
            assert!(mirror.upload(bytes, 4, 64, |off, data| writes.push((off, data.len()))));
            writes.clone()
        };
        assert_eq!(push(&mut small, &[1; 16]), [(0, 16)]);
        assert!(push(&mut small, &[1; 16]).is_empty());
        assert_eq!(push(&mut small, &[2; 32]), [(0, 32)]);
        assert!(small.previous.is_empty());
        assert_eq!(push(&mut small, &[1; 16]), [(0, 16)]);
        // A buffer capacity mismatch must never issue an out-of-bounds write.
        assert!(!small.upload(&[2; 16], 4, 8, |_, _| {
            panic!("undersized GPU allocation must not be written")
        }));
        assert!(small.previous.is_empty());
        assert_eq!(push(&mut small, &[1; 16]), [(0, 16)]);
    }

    #[test]
    fn randomized_dirty_records_never_leave_stale_bytes_or_split_writes() {
        let mut mirror = DrawRecordMirror::<512>::default();
        let mut device = [0u8; 1024];
        let mut input = Vec::new();
        let mut seed = 0xa7773b29u32;
        let mut next = || {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            seed
        };
        for i in 0..512 {
            if i % 13 == 0 {
                mirror.invalidate();
                device.fill(99);
            }
            let len = (next() as usize % 250) * 4;
            input.resize(len, 0);
            if len > 0 {
                for _ in 0..(next() % 20) {
                    let pos = next() as usize % len;
                    input[pos] = next() as u8;
                }
            }
            let mut calls = 0;
            assert!(mirror.upload(&input, 4, 1024, |off, data| {
                calls += 1;
                assert_eq!(off % 4, 0);
                assert_eq!(data.len() % 4, 0);
                device[off..off + data.len()].copy_from_slice(data);
            }));
            assert!(calls <= 1);
            assert_eq!(&device[..input.len()], input.as_slice());
            assert!(mirror.previous.capacity() <= 512);
            if input.len() > 512 {
                assert!(mirror.previous.is_empty());
            }
        }
    }
}
