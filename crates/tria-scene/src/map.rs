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

/// Keeps neighboring identifiers in neighboring buckets.
///
/// Nodes made together are visited together, so walking a scene reads the table almost in
/// order instead of missing the cache on every node. The table picks its bucket from the
/// low bits, which hold the identifier, and compares a tag of 7 high bits, which come from
/// a multiply. The tag is stored where 64-bit and where 32-bit targets look for it.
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
        let value = self.0 ^ value;
        let tag = value.wrapping_mul(0x9E37_79B9_7F4A_7C15) >> 57;
        self.0 = (value & 0x01FF_FFFF_01FF_FFFF) ^ (tag << 57) ^ (tag << 25);
    }
}

#[cfg(test)]
mod tests {
    use super::{NodeId, NodeIdHasher, NodeMap};
    use std::{collections::HashSet, hash::Hasher};

    fn hash(id: u64) -> u64 {
        let mut hasher = NodeIdHasher::default();
        hasher.write_u64(id);
        hasher.finish()
    }

    #[test]
    fn neighbors_stay_neighbors_and_tags_differ() {
        let start = 123_456;
        let mut tags = [HashSet::new(), HashSet::new()];
        for i in 0..4096 {
            let value = hash(start + i);
            assert_eq!(value & 0xFFFF, (start + i) & 0xFFFF);
            tags[0].insert(value >> 57);
            tags[1].insert(u64::from(value as u32 >> 25));
        }
        assert_eq!(tags.map(|t| t.len()), [128, 128]);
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
