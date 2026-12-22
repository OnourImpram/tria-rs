//! Copy-on-write buffers that a stage and its frames can share.
use std::{
    fmt,
    ops::Deref,
    sync::{
        Arc, OnceLock,
        atomic::{AtomicU64, Ordering},
    },
};

/// Large per-frame payload (HDR texels, splats, particles) shared by reference count.
///
/// Cloning costs one atomic increment, so extracting a [`crate::Frame`] never copies
/// the data. It reads like a slice. Build one with `Vec::into`, `collect` or
/// [`Self::default`], and edit it through [`Self::to_mut`], which copies only when a
/// frame still holds the old contents.
///
/// ```
/// use tria_render::SharedBuffer;
/// let mut live: SharedBuffer<f32> = vec![1.0, 2.0].into();
/// let snapshot = live.clone();
/// live.to_mut().push(3.0);
/// assert_eq!(live.len(), 3);
/// assert_eq!(snapshot[..], [1.0, 2.0]);
/// assert_ne!(live.revision(), snapshot.revision());
/// ```
pub struct SharedBuffer<T>(Arc<Inner<T>>);

struct Inner<T> {
    data: Vec<T>,
    revision: u64,
    valid: OnceLock<bool>,
}

impl<T> Inner<T> {
    fn new(data: Vec<T>) -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(1);
        Self {
            data,
            revision: NEXT.fetch_add(1, Ordering::Relaxed),
            valid: OnceLock::new(),
        }
    }
}

impl<T> SharedBuffer<T> {
    /// Process-unique number of this content. It changes with every [`Self::to_mut`],
    /// so a GPU cache can compare revisions instead of hashing the data.
    #[must_use]
    pub fn revision(&self) -> u64 {
        self.0.revision
    }

    /// Runs `check` on the contents once and remembers the answer for every clone.
    pub(crate) fn validate_once(&self, check: impl FnOnce(&[T]) -> bool) -> bool {
        *self.0.valid.get_or_init(|| check(&self.0.data))
    }
}

impl<T: Clone> SharedBuffer<T> {
    /// Mutable access. Copies the data first if another clone is alive.
    pub fn to_mut(&mut self) -> &mut Vec<T> {
        let data = match Arc::get_mut(&mut self.0) {
            Some(inner) => std::mem::take(&mut inner.data),
            None => self.0.data.clone(),
        };
        self.0 = Arc::new(Inner::new(data));
        let inner = Arc::get_mut(&mut self.0).expect("newly created buffer has one owner");
        &mut inner.data
    }
}

impl<T> Clone for SharedBuffer<T> {
    fn clone(&self) -> Self {
        Self(self.0.clone())
    }
}
impl<T> Default for SharedBuffer<T> {
    fn default() -> Self {
        Vec::new().into()
    }
}
impl<T> Deref for SharedBuffer<T> {
    type Target = [T];
    fn deref(&self) -> &[T] {
        &self.0.data
    }
}
impl<T> From<Vec<T>> for SharedBuffer<T> {
    fn from(data: Vec<T>) -> Self {
        Self(Arc::new(Inner::new(data)))
    }
}
impl<T> FromIterator<T> for SharedBuffer<T> {
    fn from_iter<I: IntoIterator<Item = T>>(iter: I) -> Self {
        iter.into_iter().collect::<Vec<T>>().into()
    }
}
impl<'a, T> IntoIterator for &'a SharedBuffer<T> {
    type Item = &'a T;
    type IntoIter = std::slice::Iter<'a, T>;
    fn into_iter(self) -> Self::IntoIter {
        self.iter()
    }
}
impl<T: PartialEq> PartialEq for SharedBuffer<T> {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0) || self[..] == other[..]
    }
}
impl<T> fmt::Debug for SharedBuffer<T> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "SharedBuffer({} items)", self.len())
    }
}

#[cfg(test)]
mod tests {
    use super::SharedBuffer;

    #[test]
    fn edits_copy_only_when_shared_and_reset_validation() {
        let mut live: SharedBuffer<f32> = vec![1.0; 4].into();
        let address = live.as_ptr();
        live.to_mut()[0] = 2.0;
        assert_eq!(live.as_ptr(), address, "sole owner must edit in place");

        let finite = |all: &[f32]| all.iter().all(|v| v.is_finite());
        assert!(live.validate_once(finite));
        let frame = live.clone();
        assert!(frame.validate_once(|_| panic!("already checked")));
        live.to_mut()[1] = f32::NAN;
        assert!(!live.validate_once(finite));
        assert!(frame.validate_once(finite));
        assert_eq!(frame[..], [2.0, 1.0, 1.0, 1.0]);
    }
}
