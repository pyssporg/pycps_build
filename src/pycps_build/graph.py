"""Build-graph construction and ordering.

Nodes are buildable part definitions reachable from a composition root. Edges
are composition (children before parent) and inheritance (supertype before
subtype, when both are build nodes). Order is a deterministic topological sort.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from pycps_sysml.metadata.roles import (
    ANALYSIS_MARKER,
    FMU_MODEL_MARKER,
    SSP_MODEL_MARKER,
    is_analysis,
    is_fmu_model,
    is_ssp_model,
)
from pycps_sysml.model import Architecture, PartDefinition, effective_members

from pycps_build.contract import BuildNode, BuildScope

_MARKER_NAMES = frozenset(
    {SSP_MODEL_MARKER, ANALYSIS_MARKER, FMU_MODEL_MARKER}
)


class GraphError(RuntimeError):
    """Base error for build-graph construction."""


class UnknownCompositionError(GraphError):
    """The requested composition root is not a part definition."""


class UnresolvedPartError(GraphError):
    """A part usage does not resolve to a definition."""


class BuildCycleError(GraphError):
    """Composition and inheritance edges contain a cycle."""


@dataclass(frozen=True)
class BuildGraph:
    composition: str
    nodes: tuple[BuildNode, ...]

    def node(self, key: str) -> BuildNode:
        for node in self.nodes:
            if node.key == key:
                return node
        raise KeyError(key)

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(node.key for node in self.nodes)


def _scope(architecture: Architecture, part_def: PartDefinition) -> BuildScope | None:
    """Return the build scope for a definition, or None for structural parts."""
    key = architecture.stored_key(part_def)
    if key in architecture.included_definitions:
        return None
    if part_def.name in _MARKER_NAMES:
        return None
    if is_analysis(architecture, part_def):
        return BuildScope.ANALYSIS
    if is_ssp_model(architecture, part_def):
        return BuildScope.COMPOSITE
    if is_fmu_model(architecture, part_def):
        return BuildScope.LEAF
    return None


def _resolve_root(
    architecture: Architecture, composition: str | PartDefinition
) -> PartDefinition:
    if isinstance(composition, PartDefinition):
        return composition
    try:
        return architecture.get_part_def(composition)
    except KeyError:
        raise UnknownCompositionError(
            f"unknown composition {composition!r}"
        ) from None


def build_graph(
    architecture: Architecture,
    composition: str | PartDefinition,
) -> BuildGraph:
    """Collect build nodes reachable from ``composition`` in build order."""
    root = _resolve_root(architecture, composition)

    definitions: dict[str, PartDefinition] = {}
    scopes: dict[str, BuildScope] = {}
    dependencies: dict[str, set[str]] = {}
    # (definition key, owner key or None) already expanded
    visited: set[tuple[str, str | None]] = set()
    queue: list[tuple[PartDefinition, str | None]] = [(root, None)]

    def enqueue(part_def: PartDefinition, owner: str | None) -> None:
        queue.append((part_def, owner))

    while queue:
        part_def, owner = queue.pop()
        key = architecture.stored_key(part_def)
        marker = (key, owner)
        if marker in visited:
            continue
        visited.add(marker)

        scope = _scope(architecture, part_def)
        if scope is None:
            # Structural grouping or marker: walk through to buildable leaves.
            for usage in effective_members(architecture, part_def).parts.values():
                child = architecture.resolve_part(usage)
                if child is None:
                    raise UnresolvedPartError(
                        f"{part_def.name}.{usage.name}: unresolved type "
                        f"{usage.type_name!r}"
                    )
                enqueue(child, owner)
            continue

        definitions[key] = part_def
        scopes[key] = scope
        dependencies.setdefault(key, set())
        if owner is not None:
            dependencies[owner].add(key)

        for supertype_name in part_def.specializes:
            supertype = architecture.resolve_part(supertype_name)
            if supertype is None:
                continue
            supertype_key = architecture.stored_key(supertype)
            if _scope(architecture, supertype) is None:
                continue
            dependencies[key].add(supertype_key)
            enqueue(supertype, None)

        for usage in effective_members(architecture, part_def).parts.values():
            child = architecture.resolve_part(usage)
            if child is None:
                raise UnresolvedPartError(
                    f"{part_def.name}.{usage.name}: unresolved type "
                    f"{usage.type_name!r}"
                )
            enqueue(child, key)

    ordered = _topological_order(definitions, dependencies)
    nodes = tuple(
        BuildNode(
            key=key,
            part_def=definitions[key],
            scope=scopes[key],
            dependencies=tuple(sorted(dependencies[key])),
        )
        for key in ordered
    )
    return BuildGraph(composition=root.name, nodes=nodes)


def _topological_order(
    definitions: dict[str, PartDefinition],
    dependencies: dict[str, set[str]],
) -> list[str]:
    remaining = {key: len(deps) for key, deps in dependencies.items()}
    dependents: dict[str, list[str]] = {key: [] for key in definitions}
    for key, deps in dependencies.items():
        for dep in deps:
            dependents[dep].append(key)

    ready = [key for key, count in remaining.items() if count == 0]
    heapq.heapify(ready)
    ordered: list[str] = []
    while ready:
        key = heapq.heappop(ready)
        ordered.append(key)
        for dependent in dependents[key]:
            remaining[dependent] -= 1
            if remaining[dependent] == 0:
                heapq.heappush(ready, dependent)

    if len(ordered) != len(definitions):
        cycle = sorted(key for key, count in remaining.items() if count > 0)
        raise BuildCycleError(f"build graph cycle among: {cycle}")
    return ordered
