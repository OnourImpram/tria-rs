//! Small buffers that are written only when their numbers change.
//!
//! Most of the numbers around a frame stay the same: lights, materials, the settings of the
//! shadows and of the last pass. Each write is a command of its own to the browser and a copy
//! with a barrier on the card, so a frame of a still scene should have none.

/// Larger writes go through: comparing and keeping them costs more than it saves.
const LARGEST: usize = 16 * 1024;

struct Entry {
    label: &'static str,
    buffer: wgpu::Buffer,
    bytes: Vec<u8>,
}

/// What small buffers hold, by label. One label stands for one buffer of a renderer at a time.
#[derive(Default)]
pub(crate) struct Sent {
    entries: Vec<Entry>,
    /// Writes every time, for the test that compares the two ways.
    #[cfg(test)]
    pub always: bool,
    #[cfg(test)]
    pub writes: u32,
}

impl Sent {
    /// Writes `bytes` to the start of `buffer` unless it holds them. Says whether it wrote.
    pub fn write(
        &mut self,
        queue: &wgpu::Queue,
        label: &'static str,
        buffer: &wgpu::Buffer,
        bytes: &[u8],
    ) -> bool {
        // Another label would not learn of this write and trust what it remembers.
        debug_assert!(
            (self.entries.iter()).all(|e| e.label == label || e.buffer != *buffer),
            "{label} shares its buffer with another label"
        );
        #[cfg(test)]
        if self.always {
            self.entries.clear();
        }
        let wrote = self.write_if_new(queue, label, buffer, bytes);
        #[cfg(test)]
        {
            self.writes += u32::from(wrote);
        }
        wrote
    }

    fn write_if_new(
        &mut self,
        queue: &wgpu::Queue,
        label: &'static str,
        buffer: &wgpu::Buffer,
        bytes: &[u8],
    ) -> bool {
        let known = self.entries.iter().position(|e| e.label == label);
        if bytes.len() > LARGEST {
            known.map(|i| self.entries.swap_remove(i));
            queue.write_buffer(buffer, 0, bytes);
            return true;
        }
        if let Some(i) = known {
            let entry = &mut self.entries[i];
            if entry.buffer == *buffer && entry.bytes.starts_with(bytes) {
                return false;
            }
            entry.buffer = buffer.clone();
            entry.bytes.clear();
            entry.bytes.extend_from_slice(bytes);
        } else {
            self.entries.push(Entry {
                label,
                buffer: buffer.clone(),
                bytes: bytes.to_vec(),
            });
        }
        queue.write_buffer(buffer, 0, bytes);
        true
    }

    /// Forgets everything: a frame failed, and what of it arrived is not known.
    pub fn clear(&mut self) {
        self.entries.clear();
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
mod tests {
    use super::*;

    #[test]
    #[ignore = "requires WebGPU adapter"]
    fn a_buffer_is_written_when_its_numbers_or_the_buffer_change() {
        let gpu = pollster::block_on(crate::Renderer::headless(Default::default())).unwrap();
        let (device, queue) = (gpu.device(), gpu.queue());
        let buffer = || {
            device.create_buffer(&wgpu::BufferDescriptor {
                label: None,
                size: 64 * 1024,
                usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::COPY_SRC,
                mapped_at_creation: false,
            })
        };
        let (first, second, other) = (buffer(), buffer(), buffer());
        let mut sent = Sent::default();
        assert!(sent.write(queue, "a", &first, &[1; 16]));
        assert!(!sent.write(queue, "a", &first, &[1; 16]));
        // The start of what is there is there as well.
        assert!(!sent.write(queue, "a", &first, &[1; 8]));
        assert!(sent.write(queue, "a", &first, &[1; 20]));
        assert!(sent.write(queue, "b", &other, &[1; 20]));
        assert!(sent.write(queue, "a", &second, &[1; 20]));
        assert!(sent.write(queue, "a", &second, &[2; 20]));
        assert!(!sent.write(queue, "a", &second, &[2; 20]));
        // A large write is not kept, and what was known before it is out of date.
        let large = vec![2; LARGEST + 4];
        assert!(sent.write(queue, "a", &second, &large));
        assert!(sent.write(queue, "a", &second, &large));
        assert!(sent.write(queue, "a", &second, &[2; 20]));
        sent.clear();
        assert!(sent.write(queue, "a", &second, &[2; 20]));
    }
}
