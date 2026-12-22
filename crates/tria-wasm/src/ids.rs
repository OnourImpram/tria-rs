//! Numbers that JavaScript holds in place of nodes, geometries, materials and textures.
use std::{collections::HashMap, hash::BuildHasherDefault};

use tria::scene::NodeIdHasher;

use crate::{Failure, Result};

/// Live objects of one kind by their number.
///
/// A number is not given out again after a removal, so an old one is an error and never
/// another object. The table shrinks with the scene, so creating and removing for hours
/// takes no memory.
pub(crate) struct Ids<T> {
    /// Argument name in messages.
    what: &'static str,
    next: u32,
    items: HashMap<u64, T, BuildHasherDefault<NodeIdHasher>>,
}

impl<T> Ids<T> {
    pub(crate) fn new(what: &'static str) -> Self {
        Self {
            what,
            next: 0,
            items: HashMap::default(),
        }
    }

    pub(crate) fn insert(&mut self, item: T) -> u32 {
        // Only after 4 billion objects does this meet a number again, and skips the live ones.
        while self.items.contains_key(&u64::from(self.next)) {
            self.next = self.next.wrapping_add(1);
        }
        let id = self.next;
        self.items.insert(u64::from(id), item);
        self.next = self.next.wrapping_add(1);
        id
    }

    fn missing(&self, id: u32) -> Failure {
        let what = self.what;
        Failure(format!(
            "`{what}` is {id}, but this engine has no such object. It was removed, or the id \
             belongs to another engine or an earlier scene"
        ))
    }

    pub(crate) fn get(&self, id: u32) -> Result<&T> {
        self.items
            .get(&u64::from(id))
            .ok_or_else(|| self.missing(id))
    }

    pub(crate) fn get_mut(&mut self, id: u32) -> Result<&mut T> {
        if !self.items.contains_key(&u64::from(id)) {
            return Err(self.missing(id));
        }
        self.items
            .get_mut(&u64::from(id))
            .ok_or_else(|| Failure(String::new()))
    }

    pub(crate) fn remove(&mut self, id: u32) -> Option<T> {
        let item = self.items.remove(&u64::from(id));
        // A table that was once large would keep its memory.
        if self.items.capacity() > 64 && self.items.len() < self.items.capacity() / 8 {
            self.items.shrink_to_fit();
        }
        item
    }

    /// Forgets all objects, but not which numbers were used.
    pub(crate) fn clear(&mut self) {
        self.items = HashMap::default();
    }

    pub(crate) fn len(&self) -> usize {
        self.items.len()
    }

    /// In no particular order.
    pub(crate) fn iter(&self) -> impl Iterator<Item = (u32, &T)> {
        self.items.iter().map(|(&id, item)| (id as u32, item))
    }

    /// Number of the first object that `test` accepts. Looks at all of them.
    pub(crate) fn find(&self, mut test: impl FnMut(&T) -> bool) -> Option<u32> {
        self.iter().find(|(_, item)| test(item)).map(|(id, _)| id)
    }
}

#[cfg(test)]
mod tests {
    use super::Ids;

    #[test]
    fn a_removed_number_stays_unused_and_the_table_shrinks() {
        let mut ids = Ids::new("nodeId");
        for i in 0..1000 {
            assert_eq!(ids.insert(i), i);
        }
        for i in 0..999 {
            assert_eq!(ids.remove(i), Some(i));
        }
        assert!(ids.items.capacity() < 100);
        assert_eq!(ids.insert(5), 1000);
        assert!(ids.get(3).unwrap_err().0.starts_with("`nodeId` is 3, "));
        ids.next = u32::MAX;
        assert_eq!(ids.insert(1), u32::MAX);
        assert_eq!(ids.insert(2), 0);
        ids.next = 999;
        assert_eq!(ids.insert(3), 1001, "live numbers are skipped");
    }
}
