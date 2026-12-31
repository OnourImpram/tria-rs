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

/// Exact byte mirror for one full-tier draw-record storage buffer. It is never
/// populated for the downlevel texture path or beyond the current GPU allocation.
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

    /// Native Full draw-record upload. Retain at most the three largest
    /// internal clean gaps of at least 64 rows, so the coarse dirty interval
    /// becomes at most four ascending whole-record writes. The generic
    /// material/Wasm upload above intentionally keeps its single-span API.
    #[cfg(not(target_arch = "wasm32"))]
    pub fn upload_sparse_native(
        &mut self,
        next: &[u8],
        record_size: usize,
        allocated_size: u64,
        mut write: impl FnMut(usize, &[u8]),
    ) -> bool {
        debug_assert!(record_size > 0 && record_size.is_multiple_of(4));
        debug_assert!(next.len().is_multiple_of(record_size));
        if next.len() as u64 > allocated_size {
            self.invalidate();
            return false;
        }
        // Keep the same bounded mirror and original full-write fallback as
        // the single-span route. In particular, a failed host reservation
        // must discard trust in the old mirror before returning.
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

        let spans = sparse_draw_spans(&self.previous, next, record_size);
        if spans[0].is_none() {
            // Shrinking forgets inactive rows; a later grown suffix is unknown.
            self.previous.truncate(next.len());
            return true;
        }
        for span in spans.iter().flatten() {
            write(span.start, &next[span.start..span.end]);
        }

        // Copy only after every requested queue write was issued. Skipped
        // gaps were byte-identical within the previous logical prefix;
        // growth is always written and capacity was reserved above.
        self.previous.resize(next.len(), 0);
        for span in spans.iter().flatten() {
            self.previous[span.start..span.end].copy_from_slice(&next[span.start..span.end]);
        }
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

// Native Full draw records are 160 bytes. A gap of 64 complete rows
// saves at least 10 KiB on that path; smaller gaps stay coalesced.
#[cfg(not(target_arch = "wasm32"))]
const MIN_CLEAN_GAP_ROWS: usize = 64;

#[cfg(not(target_arch = "wasm32"))]
fn sparse_draw_spans(previous: &[u8], next: &[u8], size: usize) -> [Option<Range<usize>>; 4] {
    let mut spans = [None, None, None, None];
    let Some(dirty) = changed_record_span(previous, next, size) else {
        return spans;
    };

    // Bounded storage, never one range allocation per changed record. Rank
    // internal clean gaps longest first, then leftmost on an exact tie.
    // Prefix/suffix trimming is inherited from the existing byte mirror.
    let mut best: [Option<Range<usize>>; 3] = [None, None, None];
    let clean =
        |at: usize| at + size <= previous.len() && previous[at..at + size] == next[at..at + size];
    let mut cursor = dirty.start;
    while cursor < dirty.end {
        if cursor >= previous.len() {
            // Newly active rows are unknown, never a clean gap.
            break;
        }
        if !clean(cursor) {
            cursor += size;
            continue;
        }
        let start = cursor;
        cursor += size;
        while cursor < dirty.end && clean(cursor) {
            cursor += size;
        }
        let gap = start..cursor;
        if gap.len() / size < MIN_CLEAN_GAP_ROWS || gap.start == dirty.start || gap.end == dirty.end
        {
            continue;
        }
        if let Some(slot) = best.iter().position(|other| {
            other.as_ref().is_none_or(|other| {
                gap.len() > other.len() || (gap.len() == other.len() && gap.start < other.start)
            })
        }) {
            for index in (slot + 1..best.len()).rev() {
                let previous = best[index - 1].take();
                best[index] = previous;
            }
            best[slot] = Some(gap);
        }
    }

    // Emit nonoverlapping ascending writes even when rank order differed
    // from address order. Empty slots sort after the selected gaps.
    best.sort_unstable_by_key(|gap| gap.as_ref().map_or(usize::MAX, |gap| gap.start));
    let mut start = dirty.start;
    let mut count = 0;
    for gap in best.into_iter().flatten() {
        spans[count] = Some(start..gap.start);
        count += 1;
        start = gap.end;
    }
    spans[count] = Some(start..dirty.end);
    spans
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

    #[cfg(not(target_arch = "wasm32"))]
    #[test]
    fn native_skin_matrix_mirror_preserves_exact_64_byte_rows_and_cap() {
        const ROW: usize = 64;
        const CAP: usize = 2 * 1024 * 1024;
        let mut mirror = DrawRecordMirror::<CAP>::default();
        let mut device = vec![0xcd; CAP + ROW];
        let mut table = vec![0; 4096 * ROW];
        let upload = |mirror: &mut DrawRecordMirror<CAP>, device: &mut [u8], next: &[u8]| {
            let mut writes = Vec::new();
            assert!(
                mirror.upload(next, ROW, device.len() as u64, |offset, bytes| {
                    assert!(offset.is_multiple_of(ROW) && bytes.len().is_multiple_of(ROW));
                    writes.push((offset, bytes.len()));
                    device[offset..offset + bytes.len()].copy_from_slice(bytes);
                })
            );
            assert!(writes.len() <= 1);
            assert_eq!(&device[..next.len()], next);
            assert!(mirror.previous.capacity() <= CAP);
            writes
        };

        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, 4096 * ROW)]);
        assert!(upload(&mut mirror, &mut device, &table).is_empty());
        let at = 2047 * ROW + 48;
        table[at..at + 4].copy_from_slice(&(-0.0_f32).to_le_bytes());
        assert_eq!(
            upload(&mut mirror, &mut device, &table),
            [(2047 * ROW, ROW)]
        );
        // Even arithmetically equivalent signed zeros are distinct bytes.
        assert!(upload(&mut mirror, &mut device, &table).is_empty());
        table[at..at + 4].copy_from_slice(&0.0_f32.to_le_bytes());
        table[2111 * ROW + 48] = 1;
        assert_eq!(
            upload(&mut mirror, &mut device, &table),
            [(2047 * ROW, 65 * ROW)],
            "skin upload retains one coarse span, not sparse draw splitting"
        );

        let saved = table.clone();
        table.truncate(2048 * ROW);
        assert!(upload(&mut mirror, &mut device, &table).is_empty());
        table = saved;
        assert_eq!(
            upload(&mut mirror, &mut device, &table),
            [(2048 * ROW, 2048 * ROW)],
            "newly active suffix is unknown despite retained GPU capacity"
        );

        mirror.invalidate();
        table.resize(CAP, 3);
        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, CAP)]);
        assert!(upload(&mut mirror, &mut device, &table).is_empty());
        table.resize(CAP + ROW, 7);
        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, CAP + ROW)]);
        assert!(mirror.previous.is_empty());
        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, CAP + ROW)]);
        table.truncate(4096 * ROW);
        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, table.len())]);
        assert!(upload(&mut mirror, &mut device, &table).is_empty());

        assert!(
            !mirror.upload(&table, ROW, (table.len() - ROW) as u64, |_, _| {
                panic!("undersized allocation must never be written")
            })
        );
        assert!(mirror.previous.is_empty());
        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, table.len())]);
        mirror.invalidate();
        assert_eq!(upload(&mut mirror, &mut device, &table), [(0, table.len())]);
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn sparse_upload<const LIMIT: usize>(
        mirror: &mut DrawRecordMirror<LIMIT>,
        device: &mut [u8],
        next: &[u8],
        size: usize,
    ) -> Vec<(usize, usize)> {
        let mut writes = Vec::new();
        assert!(
            mirror.upload_sparse_native(next, size, device.len() as u64, |off, bytes| {
                assert!(off.is_multiple_of(size) && bytes.len().is_multiple_of(size));
                if let Some(&(start, count)) = writes.last() {
                    assert!(off >= start + count);
                }
                writes.push((off, bytes.len()));
                device[off..off + bytes.len()].copy_from_slice(bytes);
            })
        );
        assert!(writes.len() <= 4);
        assert_eq!(&device[..next.len()], next);
        writes
    }

    #[cfg(not(target_arch = "wasm32"))]
    #[test]
    fn native_sparse_draw_upload_gaps_rank_by_length_then_leftmost() {
        const SIZE: usize = 160;
        let mut mirror = DrawRecordMirror::<{ 4096 * SIZE }>::default();
        let mut device = vec![0xcd; 4096 * SIZE];
        let mut records = vec![0x37; 4096 * SIZE];
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &records, SIZE),
            [(0, 4096 * SIZE)]
        );
        assert!(sparse_upload(&mut mirror, &mut device, &records, SIZE).is_empty());

        for i in [100, 164] {
            records[i * SIZE] ^= 1;
        }
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &records, SIZE),
            [(100 * SIZE, 65 * SIZE)],
            "63 clean rows stay coalesced"
        );
        for i in [300, 365] {
            records[i * SIZE] ^= 1;
        }
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &records, SIZE),
            [(300 * SIZE, SIZE), (365 * SIZE, SIZE)],
            "64 clean rows split"
        );
        for i in [0, 4095] {
            records[i * SIZE] ^= 1;
        }
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &records, SIZE),
            [(0, SIZE), (4095 * SIZE, SIZE)]
        );
        for i in [20, 85, 150, 215, 416, 617] {
            records[i * SIZE] ^= 1;
        }
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &records, SIZE),
            [
                (20 * SIZE, SIZE),
                (85 * SIZE, 131 * SIZE),
                (416 * SIZE, SIZE),
                (617 * SIZE, SIZE),
            ],
            "skip two 200-row gaps and the leftmost of three tied 64-row gaps"
        );
        assert!(sparse_upload(&mut mirror, &mut device, &records, SIZE).is_empty());
    }

    #[cfg(not(target_arch = "wasm32"))]
    #[test]
    fn native_sparse_draw_upload_growth_shrink_and_clear_are_conservative() {
        const SIZE: usize = 4;
        let mut mirror = DrawRecordMirror::<{ 2048 * SIZE }>::default();
        let mut device = vec![0xcd; 2048 * SIZE];
        let mut rows = vec![9; 1024 * SIZE];
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &rows, SIZE),
            [(0, rows.len())]
        );
        rows.truncate(512 * SIZE);
        assert!(sparse_upload(&mut mirror, &mut device, &rows, SIZE).is_empty());
        // Retained device capacity is not proof of newly active row contents.
        rows.resize(768 * SIZE, 9);
        rows[0] ^= 1;
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &rows, SIZE),
            [(0, SIZE), (512 * SIZE, 256 * SIZE)]
        );
        assert!(sparse_upload(&mut mirror, &mut device, &rows, SIZE).is_empty());
        mirror.invalidate();
        device.fill(0xcd);
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &rows, SIZE),
            [(0, rows.len())]
        );
        assert!(sparse_upload(&mut mirror, &mut device, &[], SIZE).is_empty());
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &rows, SIZE),
            [(0, rows.len())]
        );
    }

    #[cfg(not(target_arch = "wasm32"))]
    #[test]
    fn native_sparse_draw_upload_cap_and_allocation_failure_drop_mirror() {
        let mut mirror = DrawRecordMirror::<16>::default();
        let mut device = [0xcd; 64];
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &[1; 16], 4),
            [(0, 16)]
        );
        assert!(sparse_upload(&mut mirror, &mut device, &[1; 16], 4).is_empty());
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &[2; 32], 4),
            [(0, 32)]
        );
        assert!(mirror.previous.is_empty());
        assert_eq!(mirror.previous.capacity(), 0);
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &[1; 16], 4),
            [(0, 16)]
        );
        assert!(!mirror.upload_sparse_native(&[2; 16], 4, 8, |_, _| {
            panic!("undersized GPU allocation must not be written")
        }));
        assert!(mirror.previous.is_empty());
        assert_eq!(
            sparse_upload(&mut mirror, &mut device, &[1; 16], 4),
            [(0, 16)]
        );
    }

    #[cfg(not(target_arch = "wasm32"))]
    #[test]
    fn native_sparse_draw_upload_matches_independent_random_gap_oracle() {
        // Independent (allocated, test-only) oracle first identifies dirty
        // rows, then ranks the intervals between successive dirty records.
        fn oracle(prev: &[u8], next: &[u8]) -> Vec<(usize, usize)> {
            let dirty: Vec<_> = next
                .as_chunks::<4>()
                .0
                .iter()
                .enumerate()
                .filter_map(|(i, row)| {
                    let off = i * 4;
                    (prev.get(off..off + 4) != Some(row.as_slice())).then_some(i)
                })
                .collect();
            if dirty.is_empty() {
                return Vec::new();
            }
            let mut gaps: Vec<_> = dirty
                .windows(2)
                .filter_map(|w| {
                    let clean = w[1] - w[0] - 1;
                    (clean >= 64).then_some((w[0] + 1..w[1], clean))
                })
                .collect();
            gaps.sort_by_key(|(gap, len)| (std::cmp::Reverse(*len), gap.start));
            gaps.truncate(3);
            gaps.sort_by_key(|(gap, _)| gap.start);
            let mut spans = Vec::new();
            let mut start = dirty[0];
            for (gap, _) in gaps {
                spans.push((start * 4, (gap.start - start) * 4));
                start = gap.end;
            }
            spans.push((start * 4, (*dirty.last().unwrap() + 1 - start) * 4));
            spans
        }

        const LIMIT: usize = 8192;
        let mut mirror = DrawRecordMirror::<LIMIT>::default();
        let mut device = vec![0xcd; 16_384];
        let mut records = Vec::new();
        let mut known = Vec::new();
        let mut state = 0x100d12u32;
        let mut random = || {
            state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            state as usize
        };
        for i in 0..512 {
            if i % 13 == 0 {
                mirror.invalidate();
                known.clear();
                device.fill(0xcd);
            }
            if i % 4 == 0 {
                records.resize((random() % 4097) * 4, 9);
            }
            if !records.is_empty() {
                for _ in 0..(random() % 24) {
                    let pos = random() % records.len();
                    records[pos] ^= (random() | 1) as u8;
                }
            }
            let expected = if records.len() > LIMIT {
                vec![(0, records.len())]
            } else {
                oracle(&known, &records)
            };
            assert_eq!(
                sparse_upload(&mut mirror, &mut device, &records, 4),
                expected
            );
            if records.len() > LIMIT {
                known.clear();
                assert!(mirror.previous.is_empty());
            } else {
                known.clone_from(&records);
            }
            assert!(mirror.previous.capacity() <= LIMIT);
        }
    }
}
