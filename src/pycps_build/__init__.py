"""Builder contract, registry, build-graph planner, and plan runner."""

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
from pycps_build.planner import (
    BuildCycleError,
    BuildPlan,
    PlanError,
    UnknownCompositionError,
    UnresolvedPartError,
    plan_build,
)
from pycps_build.registry import (
    BuilderError,
    BuilderRegistry,
    BuilderSelectionError,
    DuplicateBuilderError,
    UnknownBuilderError,
    default_registry,
)
from pycps_build.runner import ExecutionResult, execute_plan

__version__ = "0.2.0"

__all__ = [
    "ArtifactReceipt",
    "BuildContext",
    "BuildCycleError",
    "BuildNode",
    "BuildPlan",
    "BuildScope",
    "Builder",
    "BuilderError",
    "BuilderRegistry",
    "BuilderSelectionError",
    "DEFAULT_BUILDER_ID",
    "DuplicateBuilderError",
    "ENTRY_POINT_GROUP",
    "ExecutionResult",
    "PlanError",
    "UnknownBuilderError",
    "UnknownCompositionError",
    "UnresolvedPartError",
    "__version__",
    "default_registry",
    "execute_plan",
    "plan_build",
]
