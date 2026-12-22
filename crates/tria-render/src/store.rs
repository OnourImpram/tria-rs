//! Typed resources with store provenance and generation-checked slot reuse.
use std::{
    marker::PhantomData,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
};
static NEXT: AtomicUsize = AtomicUsize::new(1);

/// Typed token. A key from another store can never index this store.
pub struct Handle<T> {
    owner: usize,
    slot: usize,
    generation: u64,
    tag: PhantomData<fn() -> T>,
}
impl<T> Copy for Handle<T> {}
impl<T> Clone for Handle<T> {
    fn clone(&self) -> Self {
        *self
    }
}
impl<T> std::fmt::Debug for Handle<T> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{}:{}@{}", self.owner, self.slot, self.generation)
    }
}
impl<T> PartialEq for Handle<T> {
    fn eq(&self, r: &Self) -> bool {
        (self.owner, self.slot, self.generation) == (r.owner, r.slot, r.generation)
    }
}
impl<T> Eq for Handle<T> {}
impl<T> std::hash::Hash for Handle<T> {
    fn hash<H: std::hash::Hasher>(&self, state: &mut H) {
        (self.owner, self.slot, self.generation).hash(state)
    }
}
struct Slot<T> {
    generation: u64,
    value: Option<Arc<T>>,
}
/// Resource table. A snapshot holds strong references across removals and hot replacement.
pub struct Store<T> {
    id: usize,
    slots: Vec<Slot<T>>,
    free: Vec<usize>,
    len: usize,
    edits: u64,
}
impl<T> Default for Store<T> {
    fn default() -> Self {
        let mut current = NEXT.load(Ordering::Relaxed);
        let id = loop {
            let next = current.checked_add(1).expect("store id space exhausted");
            match NEXT.compare_exchange_weak(current, next, Ordering::Relaxed, Ordering::Relaxed) {
                Ok(_) => break current,
                Err(observed) => current = observed,
            }
        };
        Self {
            id,
            slots: vec![],
            free: vec![],
            len: 0,
            edits: 0,
        }
    }
}
impl<T> Store<T> {
    /// Store and number of edits. Equal pairs stand for equal contents.
    pub(crate) fn revision(&self) -> (usize, u64) {
        (self.id, self.edits)
    }
    /// Occupied slots.
    pub fn len(&self) -> usize {
        self.len
    }
    /// True if no resources are live.
    pub fn is_empty(&self) -> bool {
        self.len == 0
    }
    /// Add a new resource.
    pub fn insert(&mut self, value: T) -> Handle<T> {
        self.share(Arc::new(value))
    }
    /// Attach an existing allocation.
    pub fn share(&mut self, value: Arc<T>) -> Handle<T> {
        let slot = self.free.pop().unwrap_or_else(|| {
            self.slots.push(Slot {
                generation: 1,
                value: None,
            });
            self.slots.len() - 1
        });
        self.edits += 1;
        let target = &mut self.slots[slot];
        target.value = Some(value);
        self.len += 1;
        Handle {
            owner: self.id,
            slot,
            generation: target.generation,
            tag: PhantomData,
        }
    }
    /// Look up a live resource.
    pub fn get(&self, key: Handle<T>) -> Option<&Arc<T>> {
        let slot = self.slots.get(key.slot)?;
        if key.owner == self.id && key.generation == slot.generation {
            slot.value.as_ref()
        } else {
            None
        }
    }
    /// Replace in place, preserving all handles. Earlier frames keep the old value.
    pub fn replace(&mut self, key: Handle<T>, value: T) -> Option<Arc<T>> {
        self.get(key)?;
        self.edits += 1;
        self.slots[key.slot].value.replace(Arc::new(value))
    }
    /// Retire the key. A generation that would wrap retires the slot permanently.
    pub fn remove(&mut self, key: Handle<T>) -> Option<Arc<T>> {
        self.get(key)?;
        self.len -= 1;
        self.edits += 1;
        let slot = &mut self.slots[key.slot];
        if let Some(next) = slot.generation.checked_add(1) {
            slot.generation = next;
            self.free.push(key.slot)
        }
        slot.value.take()
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stale_and_foreign_keys_never_alias() {
        let mut a = Store::default();
        let mut b = Store::default();
        let k = a.insert(3);
        let j = b.insert(5);
        assert!(a.remove(j).is_none());
        let copy = a.get(k).unwrap().clone();
        a.replace(k, 7);
        assert_eq!(*copy, 3);
        assert_eq!(*a.remove(k).unwrap(), 7);
        let k2 = a.insert(4);
        assert_ne!(k, k2);
        assert!(a.get(k).is_none());
        assert_eq!(a.len(), 1);
    }
}
