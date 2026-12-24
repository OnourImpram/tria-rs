//! Retention policy for the five-slot material groups. A fixed pool of textures
//! can form many historical combinations, although just a few are drawn now.
use std::{collections::HashMap, ops::Index};

use crate::scene::MaterialTexKey;

/// Keep a small warm cache in addition to **every** current-frame group. This
/// is an entry count, not a driver memory estimate or a limit on active draws.
const INACTIVE_LIMIT: usize = 256;

struct Group<G> {
    value: G,
    last_used: u64,
}

pub(crate) struct MaterialGroups<G, const LIMIT: usize = INACTIVE_LIMIT> {
    groups: HashMap<MaterialTexKey, Group<G>>,
    epoch: u64,
    active: usize,
}

impl<G, const LIMIT: usize> Default for MaterialGroups<G, LIMIT> {
    fn default() -> Self {
        Self {
            groups: HashMap::new(),
            epoch: 0,
            active: 0,
        }
    }
}

impl<G, const LIMIT: usize> MaterialGroups<G, LIMIT> {
    /// Call after immediate dead-texture retirement and before marking all the
    /// groups needed by the prepared color, caster and outline batches.
    pub fn begin_frame(&mut self) {
        if self.epoch == u64::MAX {
            // Reset stamps coherently instead of treating very old epochs as
            // the future. Relative age is lost only at the integer rollover.
            for group in self.groups.values_mut() {
                group.last_used = 0;
            }
            self.epoch = 1;
        } else {
            self.epoch += 1;
        }
        self.active = 0;
    }

    /// Marks an existing group current. Repeated references in multiple passes
    /// count the key only once. On a miss the caller creates and inserts it.
    pub fn touch(&mut self, key: MaterialTexKey) -> bool {
        let Some(group) = self.groups.get_mut(&key) else {
            return false;
        };
        if group.last_used != self.epoch {
            group.last_used = self.epoch;
            self.active += 1;
        }
        true
    }

    pub fn insert(&mut self, key: MaterialTexKey, value: G) {
        let old = self.groups.insert(
            key,
            Group {
                value,
                last_used: self.epoch,
            },
        );
        debug_assert!(old.is_none(), "insert only after a miss");
        if old.is_none_or(|group| group.last_used != self.epoch) {
            self.active += 1;
        }
    }

    /// Retain all current-frame groups and up to LIMIT inactive groups, newest
    /// first. Only when over budget do we scan inactive entries. A deterministic
    /// key tie-break means eviction does not depend on HashMap iteration order.
    pub fn finish_frame(&mut self) {
        let excess = self
            .groups
            .len()
            .saturating_sub(self.active.saturating_add(LIMIT));
        if excess > 0 {
            let mut inactive: Vec<_> = self
                .groups
                .iter()
                .filter(|(_, group)| group.last_used != self.epoch)
                .map(|(&key, group)| (group.last_used, key))
                .collect();
            debug_assert!(excess <= inactive.len());
            // No full sort: select the oldest excess keys in linear time.
            if excess < inactive.len() {
                inactive.select_nth_unstable(excess - 1);
            }
            for (_, key) in inactive.into_iter().take(excess) {
                self.groups.remove(&key);
            }
        }
        // Avoid retaining a huge hash allocation after a one-off large scene.
        // The threshold avoids repeated reallocations around the cache budget.
        if self.groups.capacity() > self.groups.len().saturating_mul(4).saturating_add(LIMIT) {
            self.groups.shrink_to_fit();
        }
    }

    /// Retire groups referring to a dead texture, independently of the frame
    /// retention budget. Caller checks residency before inserting new Arcs.
    pub fn retain_resident(&mut self, resident: impl Fn(usize) -> bool) {
        self.groups
            .retain(|keys, _| keys.iter().copied().all(&resident));
    }

    pub fn clear(&mut self) {
        *self = Self::default();
    }

    #[cfg(test)]
    pub fn len(&self) -> usize {
        self.groups.len()
    }

    #[cfg(test)]
    pub fn contains_key(&self, key: &MaterialTexKey) -> bool {
        self.groups.contains_key(key)
    }
}

impl<G, const LIMIT: usize> Index<&MaterialTexKey> for MaterialGroups<G, LIMIT> {
    type Output = G;

    fn index(&self, key: &MaterialTexKey) -> &Self::Output {
        &self.groups[key].value
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn key(i: usize) -> MaterialTexKey {
        [i, 0, 0, 0, 0]
    }

    fn frame<const N: usize>(
        cache: &mut MaterialGroups<usize, N>,
        keys: &[MaterialTexKey],
    ) -> usize {
        cache.begin_frame();
        let mut misses = 0;
        for &k in keys {
            if !cache.touch(k) {
                cache.insert(k, k[0]);
                misses += 1;
            }
        }
        cache.finish_frame();
        for k in keys {
            assert!(cache.contains_key(k), "every current group must survive");
        }
        misses
    }

    #[test]
    fn inactive_budget_never_evicts_active_groups_and_counts_duplicate_passes_once() {
        let mut cache = MaterialGroups::<usize, 4>::default();
        let all: Vec<_> = (1..=32).map(key).collect();
        assert_eq!(frame(&mut cache, &all), 32);
        assert_eq!(cache.len(), 32, "not an active-draw limit");
        assert_eq!(frame(&mut cache, &all), 0);
        assert_eq!(frame(&mut cache, &[key(1), key(1)]), 0);
        assert_eq!(cache.len(), 5);
        assert_eq!(cache.active, 1);
        assert_eq!(frame(&mut cache, &[]), 0);
        assert_eq!(cache.len(), 4);
        assert!(
            cache.contains_key(&key(1)),
            "most recently used remains warm"
        );
        assert_eq!(frame(&mut cache, &[key(1)]), 0);
    }

    #[test]
    fn oldest_inactive_groups_are_evicted_and_recent_revisits_are_reused() {
        let mut cache = MaterialGroups::<usize, 4>::default();
        for i in 1..=12 {
            assert_eq!(frame(&mut cache, &[key(i)]), 1);
            assert!(cache.len() <= 5);
        }
        assert_eq!(frame(&mut cache, &[key(8)]), 0);
        assert_eq!(frame(&mut cache, &[key(1)]), 1);
        assert!(cache.contains_key(&key(8)));
        assert!(!cache.contains_key(&key(9)));
        assert_eq!(cache.len(), 5);
        assert_eq!(cache[&key(1)], 1);
    }

    #[test]
    fn immediate_retirement_in_every_slot_and_reset_work_across_frames() {
        let mut cache = MaterialGroups::<usize, 16>::default();
        let mut dependent = [[1, 1, 1, 1, 1]; 5];
        for (i, k) in dependent.iter_mut().enumerate() {
            k[i] = 2;
        }
        let fallback = [0; 5];
        let unrelated = [1; 5];
        let all = [fallback, unrelated]
            .into_iter()
            .chain(dependent)
            .collect::<Vec<_>>();
        frame(&mut cache, &all);
        frame(&mut cache, &[unrelated]);
        cache.retain_resident(|id| id == 0 || id == 1);
        assert_eq!(cache.len(), 2);
        assert!(cache.contains_key(&fallback));
        assert!(cache.contains_key(&unrelated));
        assert_eq!(
            frame(&mut cache, &all),
            5,
            "address reuse must miss retired groups"
        );
        cache.clear();
        assert_eq!(cache.len(), 0);
        assert_eq!(cache.epoch, 0);
        assert_eq!(frame(&mut cache, &all), 7);
    }

    #[test]
    fn rollover_never_mistakes_old_groups_for_current_and_ties_are_deterministic() {
        let mut cache = MaterialGroups::<usize, 2>::default();
        frame(&mut cache, &[key(5), key(2), key(9), key(1)]);
        cache.epoch = u64::MAX;
        assert_eq!(frame(&mut cache, &[key(5), key(5)]), 0);
        assert_eq!(cache.active, 1);
        assert_eq!(cache.epoch, 1);
        assert_eq!(cache.len(), 3);
        assert!(!cache.contains_key(&key(1)), "equal age evicts lowest key");
        assert!(cache.contains_key(&key(2)));
        assert!(cache.contains_key(&key(9)));
    }
}
