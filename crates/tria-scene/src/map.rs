use std::{
    collections::HashMap,
    hash::{BuildHasherDefault, Hasher},
};

use crate::NodeId;

/// Hash map keyed by [`NodeId`], used for every per-frame node lookup.
///
/// Identifiers are issued by this process, so they need no protection against
/// crafted collisions and a single multiply replaces the default SipHash.
pub type NodeMap<V> = HashMap<NodeId, V, BuildHasherDefault<NodeIdHasher>>;

/// Multiplicative hasher for the sequential integers behind [`NodeId`].
#[derive(Clone, Copy, Debug, Default)]
pub struct NodeIdHasher(u64);

impl Hasher for NodeIdHasher {
    fn finish(&self) -> u64 {
        self.0
    }

    fn write(&mut self, bytes: &[u8]) {
        for byte in bytes {
            self.write_u64(u64::from(*byte));
        }
    }

    fn write_u64(&mut self, value: u64) {
        let mixed = (self.0 ^ value).wrapping_mul(0x9E37_79B9_7F4A_7C15);
        // The table index comes from the low bits, which a multiply mixes least.
        self.0 = mixed ^ (mixed >> 32);
    }
}

#[cfg(test)]
mod tests {
    use super::{NodeId, NodeIdHasher, NodeMap};
    use std::{collections::HashSet, hash::Hasher};

    #[test]
    fn strided_ids_spread_over_low_bits() {
        for stride in [1_u64, 64, 1024, 1 << 20] {
            let buckets: HashSet<u64> = (0..1024)
                .map(|i| {
                    let mut hasher = NodeIdHasher::default();
                    hasher.write_u64(i * stride);
                    hasher.finish() & 1023
                })
                .collect();
            assert!(buckets.len() > 400, "stride {stride}: {}", buckets.len());
        }
    }

    #[test]
    fn behaves_as_a_map() {
        let mut map = NodeMap::default();
        for i in 0..100 {
            map.insert(NodeId(i), i);
        }
        assert!((0..100).all(|i| map.get(&NodeId(i)) == Some(&i)));
        assert_eq!(map.get(&NodeId(100)), None);
    }
}
