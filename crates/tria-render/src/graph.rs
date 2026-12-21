use std::collections::{BTreeSet, HashMap};

// Fresh token for each declaration. Even divergent clones may append at the same index.
fn token() -> u64 {
    use std::sync::atomic::{AtomicU64, Ordering};
    static COUNTER: AtomicU64 = AtomicU64::new(1);
    let mut current = COUNTER.load(Ordering::Relaxed);
    loop {
        let next = current.checked_add(1).expect("graph ID space exhausted");
        match COUNTER.compare_exchange_weak(current, next, Ordering::Relaxed, Ordering::Relaxed) {
            Ok(_) => break current,
            Err(observed) => current = observed,
        }
    }
}

/// Stable graph resource identifier.
#[derive(Clone, Copy, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct ResourceId(u32, u64);

impl ResourceId {
    /// Numeric identifier.
    #[must_use]
    pub const fn get(self) -> u32 {
        self.0
    }
}

/// Stable render-pass identifier.
#[derive(Clone, Copy, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct PassId(u32, u64);

impl PassId {
    /// Numeric identifier.
    #[must_use]
    pub const fn get(self) -> u32 {
        self.0
    }
}

/// Declared access to a logical graph resource.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AccessMode {
    /// Read without modifying.
    Read,
    /// Write without depending on previous contents.
    Write,
    /// Read and then write.
    ReadWrite,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ResourceAccess {
    resource: ResourceId,
    mode: AccessMode,
}

/// Render-pass declaration.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RenderPass {
    name: String,
    after: Vec<PassId>,
    accesses: Vec<ResourceAccess>,
}

impl RenderPass {
    /// Creates a named pass.
    #[must_use]
    pub fn new(name: impl Into<String>) -> Self {
        Self {
            name: name.into(),
            after: Vec::new(),
            accesses: Vec::new(),
        }
    }

    /// Adds an explicit pass dependency.
    #[must_use]
    pub fn after(mut self, id: PassId) -> Self {
        self.after.push(id);
        self
    }

    /// Declares a resource read.
    #[must_use]
    pub fn reads(mut self, id: ResourceId) -> Self {
        self.accesses.push(ResourceAccess {
            resource: id,
            mode: AccessMode::Read,
        });
        self
    }

    /// Declares a resource write.
    #[must_use]
    pub fn writes(mut self, id: ResourceId) -> Self {
        self.accesses.push(ResourceAccess {
            resource: id,
            mode: AccessMode::Write,
        });
        self
    }

    /// Declares a resource read-modify-write.
    #[must_use]
    pub fn read_writes(mut self, id: ResourceId) -> Self {
        self.accesses.push(ResourceAccess {
            resource: id,
            mode: AccessMode::ReadWrite,
        });
        self
    }

    /// Name.
    #[must_use]
    pub fn name(&self) -> &str {
        &self.name
    }

    /// Explicit dependencies.
    #[must_use]
    pub fn dependencies(&self) -> &[PassId] {
        &self.after
    }
}

/// Render graph validation error.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RenderGraphError {
    /// A destination pass belongs to a different graph.
    ForeignPass(PassId),
    /// A transient attachment must be written before any read.
    Uninitialized(ResourceId),
    /// Name is empty.
    EmptyName,
    /// Duplicate pass name.
    DuplicateName(String),
    /// Duplicate resource name.
    DuplicateResourceName(String),
    /// Unknown pass dependency.
    MissingDependency {
        /// Name of the pass declaring the invalid dependency.
        pass: String,
        /// Referenced pass identifier.
        dependency: PassId,
    },
    /// Unknown resource access.
    MissingResource {
        /// Name of the pass declaring the invalid resource access.
        pass: String,
        /// Referenced resource identifier.
        resource: ResourceId,
    },
    /// Multiple declarations for one resource in one pass.
    DuplicateResourceAccess {
        /// Name of the pass declaring duplicate access.
        pass: String,
        /// Resource declared more than once by the pass.
        resource: ResourceId,
    },
    /// Self-dependency.
    SelfDependency {
        /// Name of the pass that depends on itself.
        pass: String,
    },
    /// Dependency cycle.
    Cycle {
        /// Names of passes that could not be scheduled because of the cycle.
        blocked_passes: Vec<String>,
    },
}

/// Mutable render graph builder.
#[derive(Clone, Debug, Default)]
pub struct RenderGraph {
    passes: Vec<RenderPass>,
    ids: Vec<PassId>,
    resource_ids: Vec<ResourceId>,
    classes: Vec<Option<u64>>,
    names: HashMap<String, PassId>,
    resources: Vec<String>,
    resource_names: HashMap<String, ResourceId>,
}

impl RenderGraph {
    /// Creates an empty graph.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Declares a logical resource.
    pub fn add_resource(
        &mut self,
        name: impl Into<String>,
    ) -> Result<ResourceId, RenderGraphError> {
        let name = name.into();
        if name.trim().is_empty() {
            return Err(RenderGraphError::EmptyName);
        }
        if self.resource_names.contains_key(&name) {
            return Err(RenderGraphError::DuplicateResourceName(name));
        }

        let id = ResourceId(
            u32::try_from(self.resources.len()).expect("resource id capacity exceeded"),
            token(),
        );
        self.resource_ids.push(id);
        self.classes.push(None);
        self.resource_names.insert(name.clone(), id);
        self.resources.push(name);
        Ok(id)
    }

    /// Allocate a logical scratch resource. Class values are application-defined
    /// equivalence keys for identical size, format, samples and usages. Disjoint
    /// lifetimes of the same class may reuse one backend allocation.
    pub fn transient(
        &mut self,
        name: impl Into<String>,
        class: u64,
    ) -> Result<ResourceId, RenderGraphError> {
        let id = self.add_resource(name)?;
        self.classes[id.0 as usize] = Some(class);
        Ok(id)
    }

    /// Add a dependency after both passes are declared, including forward references.
    pub fn depends_on(&mut self, pass: PassId, before: PassId) -> Result<(), RenderGraphError> {
        for id in [pass, before] {
            if self.ids.get(id.0 as usize) != Some(&id) {
                return Err(RenderGraphError::ForeignPass(id));
            }
        }
        self.passes[pass.0 as usize].after.push(before);
        Ok(())
    }

    /// Looks up a resource by name.
    #[must_use]
    pub fn resource_id(&self, name: &str) -> Option<ResourceId> {
        self.resource_names.get(name).copied()
    }

    /// Adds a pass.
    pub fn add_pass(&mut self, pass: RenderPass) -> Result<PassId, RenderGraphError> {
        if pass.name.trim().is_empty() {
            return Err(RenderGraphError::EmptyName);
        }
        if self.names.contains_key(&pass.name) {
            return Err(RenderGraphError::DuplicateName(pass.name));
        }

        let id = PassId(
            u32::try_from(self.passes.len()).expect("pass id capacity exceeded"),
            token(),
        );
        self.ids.push(id);
        self.names.insert(pass.name.clone(), id);
        self.passes.push(pass);
        Ok(id)
    }

    /// Number of passes.
    #[must_use]
    pub fn len(&self) -> usize {
        self.passes.len()
    }

    /// Whether no passes exist.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.passes.is_empty()
    }

    /// Looks up a pass by name.
    #[must_use]
    pub fn pass_id(&self, name: &str) -> Option<PassId> {
        self.names.get(name).copied()
    }

    /// Compiles explicit dependencies and insertion-ordered RAW/WAR/WAW resource hazards.
    ///
    /// Ready passes are selected by insertion order. GPU barriers are not emitted yet.
    pub fn compile(&self) -> Result<CompiledGraph, RenderGraphError> {
        let pass_count = self.passes.len();
        let mut edges = vec![BTreeSet::<usize>::new(); pass_count];
        let mut indegree = vec![0usize; pass_count];

        for (pass_index, pass) in self.passes.iter().enumerate() {
            for dependency in &pass.after {
                let dependency_index = dependency.0 as usize;
                if self.ids[pass_index] == *dependency {
                    return Err(RenderGraphError::SelfDependency {
                        pass: pass.name.clone(),
                    });
                }
                if self.ids.get(dependency_index) != Some(dependency) {
                    return Err(RenderGraphError::MissingDependency {
                        pass: pass.name.clone(),
                        dependency: *dependency,
                    });
                }
                if edges[dependency_index].insert(pass_index) {
                    indegree[pass_index] += 1;
                }
            }

            let mut seen_resources = BTreeSet::new();
            for access in &pass.accesses {
                let resource_index = access.resource.0 as usize;
                if self.resource_ids.get(resource_index) != Some(&access.resource) {
                    return Err(RenderGraphError::MissingResource {
                        pass: pass.name.clone(),
                        resource: access.resource,
                    });
                }
                if !seen_resources.insert(resource_index) {
                    return Err(RenderGraphError::DuplicateResourceAccess {
                        pass: pass.name.clone(),
                        resource: access.resource,
                    });
                }
            }
        }

        let mut last_writer = vec![None::<usize>; self.resources.len()];
        let mut readers = vec![Vec::<usize>::new(); self.resources.len()];

        for (pass_index, pass) in self.passes.iter().enumerate() {
            for access in &pass.accesses {
                let resource_index = access.resource.0 as usize;
                let mut dependencies = Vec::new();

                if self.classes[resource_index].is_some()
                    && last_writer[resource_index].is_none()
                    && access.mode != AccessMode::Write
                {
                    return Err(RenderGraphError::Uninitialized(access.resource));
                }
                match access.mode {
                    AccessMode::Read => {
                        if let Some(writer) = last_writer[resource_index] {
                            dependencies.push(writer);
                        }
                        readers[resource_index].push(pass_index);
                    }
                    AccessMode::Write | AccessMode::ReadWrite => {
                        if let Some(writer) = last_writer[resource_index] {
                            dependencies.push(writer);
                        }
                        dependencies.extend(readers[resource_index].iter().copied());
                        readers[resource_index].clear();
                        last_writer[resource_index] = Some(pass_index);
                    }
                }

                for dependency in dependencies {
                    if edges[dependency].insert(pass_index) {
                        indegree[pass_index] += 1;
                    }
                }
            }
        }

        let mut ready: BTreeSet<usize> = indegree
            .iter()
            .enumerate()
            .filter_map(|(index, degree)| (*degree == 0).then_some(index))
            .collect();
        let mut order = Vec::with_capacity(pass_count);

        while let Some(index) = ready.pop_first() {
            order.push(self.ids[index]);
            for next in &edges[index] {
                indegree[*next] -= 1;
                if indegree[*next] == 0 {
                    ready.insert(*next);
                }
            }
        }

        if order.len() != pass_count {
            let blocked_passes = indegree
                .iter()
                .enumerate()
                .filter(|(_, degree)| **degree > 0)
                .map(|(index, _)| self.passes[index].name.clone())
                .collect();
            return Err(RenderGraphError::Cycle { blocked_passes });
        }

        let mut ranges = vec![None::<(usize, usize)>; self.resources.len()];
        for (step, id) in order.iter().enumerate() {
            for access in &self.passes[id.0 as usize].accesses {
                let slot = &mut ranges[access.resource.0 as usize];
                slot.get_or_insert((step, step)).1 = step;
            }
        }
        let mut events = ranges
            .into_iter()
            .enumerate()
            .filter_map(|(index, r)| {
                let (first, last) = r?;
                Some((first, last, index, self.classes[index]?))
            })
            .collect::<Vec<_>>();
        events.sort_unstable();
        let mut available = HashMap::<u64, BTreeSet<(usize, usize)>>::new();
        let mut scratch = HashMap::new();
        let mut slot_count = 0;
        for (first, last, index, class) in events {
            let pool = available.entry(class).or_default();
            let slot = if pool.first().is_some_and(|(end, _)| *end < first) {
                pool.pop_first().unwrap().1
            } else {
                let s = slot_count;
                slot_count += 1;
                s
            };
            pool.insert((last, slot));
            scratch.insert(
                self.resource_ids[index],
                Lifetime {
                    first,
                    last,
                    slot,
                    class,
                },
            );
        }
        Ok(CompiledGraph {
            scratch,
            slot_count,
            order,
            names: self.passes.iter().map(|pass| pass.name.clone()).collect(),
        })
    }
}

/// Inclusive pass interval and reusable physical attachment index.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Lifetime {
    /// First pass index in execution order.
    pub first: usize,
    /// Last pass index in execution order.
    pub last: usize,
    /// Backend scratch allocation index.
    pub slot: usize,
    /// Descriptor class supplied by the application.
    pub class: u64,
}

/// Immutable validated render execution plan.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompiledGraph {
    order: Vec<PassId>,
    scratch: HashMap<ResourceId, Lifetime>,
    slot_count: usize,
    names: Vec<String>,
}

impl CompiledGraph {
    /// Number of scratch slots required for sequential execution.
    pub fn scratch_slots(&self) -> usize {
        self.slot_count
    }
    /// Physical plan for a used transient resource. Persistent resources have no slot.
    pub fn lifetime(&self, id: ResourceId) -> Option<Lifetime> {
        self.scratch.get(&id).copied()
    }
    /// Execute one callback per pass in dependency order. Abort on the first error.
    pub fn execute<E>(&self, mut f: impl FnMut(PassId, &str) -> Result<(), E>) -> Result<(), E> {
        for &id in &self.order {
            f(id, &self.names[id.0 as usize])?;
        }
        Ok(())
    }

    /// Pass identifiers in execution order.
    #[must_use]
    pub fn order(&self) -> &[PassId] {
        &self.order
    }

    /// Pass names in execution order.
    pub fn ordered_names(&self) -> impl Iterator<Item = &str> {
        self.order
            .iter()
            .map(|id| self.names[id.0 as usize].as_str())
    }
}

#[cfg(test)]
mod tests {
    use super::{RenderGraph, RenderGraphError, RenderPass};

    #[test]
    fn explicit_order_is_stable() {
        let mut graph = RenderGraph::new();
        let first = graph.add_pass(RenderPass::new("first")).unwrap();
        let second = graph
            .add_pass(RenderPass::new("second").after(first))
            .unwrap();
        graph
            .add_pass(RenderPass::new("third").after(second))
            .unwrap();
        graph.add_pass(RenderPass::new("ui")).unwrap();

        let plan = graph.compile().unwrap();
        let names: Vec<_> = plan.ordered_names().collect();
        assert_eq!(names, vec!["first", "second", "third", "ui"]);
    }

    #[test]
    fn resource_hazards_order_passes() {
        let mut graph = RenderGraph::new();
        let color = graph.add_resource("color").unwrap();
        graph
            .add_pass(RenderPass::new("clear").writes(color))
            .unwrap();
        graph
            .add_pass(RenderPass::new("sample").reads(color))
            .unwrap();
        graph
            .add_pass(RenderPass::new("blend").read_writes(color))
            .unwrap();

        let plan = graph.compile().unwrap();
        let names: Vec<_> = plan.ordered_names().collect();
        assert_eq!(names, vec!["clear", "sample", "blend"]);
    }

    #[test]
    fn rejects_cycle() {
        let mut graph = RenderGraph::new();
        let first = graph.add_pass(RenderPass::new("first")).unwrap();
        let second = graph
            .add_pass(RenderPass::new("second").after(first))
            .unwrap();
        graph.depends_on(first, second).unwrap();

        assert!(matches!(
            graph.compile(),
            Err(RenderGraphError::Cycle { .. })
        ));
    }

    #[test]
    fn rejects_duplicate_pass() {
        let mut graph = RenderGraph::new();
        graph.add_pass(RenderPass::new("main")).unwrap();

        assert_eq!(
            graph.add_pass(RenderPass::new("main")),
            Err(RenderGraphError::DuplicateName("main".into()))
        );
    }

    #[test]
    fn rejects_missing_resource() {
        let mut graph = RenderGraph::new();
        graph
            .add_pass(RenderPass::new("read").reads(super::ResourceId(5, 0)))
            .unwrap();

        assert!(matches!(
            graph.compile(),
            Err(RenderGraphError::MissingResource { .. })
        ));
    }

    #[test]
    fn rejects_foreign_handles_even_across_clones() {
        let mut a = RenderGraph::new();
        let mut b = a.clone();
        let r = a.add_resource("A").unwrap();
        b.add_resource("A").unwrap();
        let id = a.add_pass(RenderPass::new("p")).unwrap();
        let other = b.add_pass(RenderPass::new("q").reads(r)).unwrap();
        assert!(b.depends_on(other, id).is_err());
        assert!(matches!(
            b.compile(),
            Err(RenderGraphError::MissingResource { .. })
        ));
    }
    #[test]
    fn lifetime_allocation_excludes_touching_passes() {
        let mut g = RenderGraph::new();
        let a = g.transient("a", 1).unwrap();
        let b = g.transient("b", 1).unwrap();
        let c = g.transient("c", 1).unwrap();
        let d = g.transient("d", 2).unwrap();
        g.add_pass(RenderPass::new("seed").writes(a)).unwrap();
        g.add_pass(RenderPass::new("h").reads(a).writes(b)).unwrap();
        g.add_pass(RenderPass::new("v").reads(b).writes(c)).unwrap();
        g.add_pass(RenderPass::new("resolve").writes(d).reads(c))
            .unwrap();
        let p = g.compile().unwrap();
        assert_eq!(p.scratch_slots(), 3);
        assert_eq!(p.lifetime(a).unwrap().slot, p.lifetime(c).unwrap().slot);
        assert_ne!(p.lifetime(a).unwrap().slot, p.lifetime(b).unwrap().slot);
        let mut n = 0;
        assert_eq!(
            p.execute(|_, name| {
                n += 1;
                if name == "v" { Err(7) } else { Ok(()) }
            }),
            Err(7)
        );
        assert_eq!(n, 3);
    }
    #[test]
    fn first_read_requires_external_or_prior_write() {
        let mut g = RenderGraph::new();
        let r = g.transient("depth", 3).unwrap();
        g.add_pass(RenderPass::new("bad").read_writes(r)).unwrap();
        assert_eq!(g.compile(), Err(RenderGraphError::Uninitialized(r)));
    }
}
