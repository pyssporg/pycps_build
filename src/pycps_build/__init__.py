"""Builder contract, registry, and build graph."""

from __future__ import annotations

from pycps_build.contract import (
    DEFAULT_BUILDER_ID,
    ENTRY_POINT_GROUP,
    ArtifactReceipt,
    BuildContext,
    Builder,
    BuildNode,
    BuildScope,
)
from pycps_build.inheritance import inheritance_rank
from pycps_build.graph import (
    BuildCycleError,
    BuildGraph,
    GraphError,
    UnknownCompositionError,
    UnresolvedPartError,
    build_graph,
)
from pycps_build.registry import (
    BuilderError,
    BuilderRegistry,
    BuilderSelectionError,
    DuplicateBuilderError,
    UnknownBuilderError,
    default_registry,
)
from pycps_build.runner import ExecutionResult, execute_graph

__version__ = "0.2.0"

__all__ = [
    "ArtifactReceipt",
    "BuildContext",
    "BuildCycleError",
    "BuildGraph",
    "BuildNode",
    "BuildScope",
    "Builder",
    "BuilderError",
    "BuilderRegistry",
    "BuilderSelectionError",
    "DEFAULT_BUILDER_ID",
    "DuplicateBuilderError",
    "ENTRY_POINT_GROUP",
    "ExecutionResult",
    "GraphError",
    "UnknownBuilderError",
    "UnknownCompositionError",
    "UnresolvedPartError",
    "__version__",
    "build_graph",
    "default_registry",
    "execute_graph",
    "inheritance_rank",
]
