"""Builder contract shared by all producers.

A builder is one registered object that claims a set of part definitions via
``handles`` and turns one build node into one artifact receipt. The contract
knows nothing about concrete artifact formats.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Mapping, Protocol, runtime_checkable

from pycps_sysml.model import Architecture, PartDefinition

ENTRY_POINT_GROUP = "pyssp.builders"
DEFAULT_BUILDER_ID = "ssp"


class BuildScope(str, Enum):
    """Where a build node sits in the composition graph."""

    LEAF = "leaf"
    COMPOSITE = "composite"
    ANALYSIS = "analysis"


@dataclass(frozen=True)
class ArtifactReceipt:
    """One built artifact. ``kind`` is free-form, e.g. ``fmu`` or ``ssp``."""

    kind: str
    path: Path
    identity: str | None = None


@dataclass(frozen=True)
class BuildContext:
    """Everything a builder may read besides its own node."""

    architecture: Architecture
    composition: str
    output_dir: Path
    architecture_path: Path | None = None
    fmu_root: Path | None = None
    includes: tuple[Path, ...] = ()
    selections: Mapping[str, str] = field(default_factory=dict)
    configuration: str | None = None
    producer_config: Mapping[str, str] = field(default_factory=dict)
    # Per-part build-only settings, keyed by part name. Selection override
    # stays in ``producer_config``; builders read their own keys here.
    builder_options: Mapping[str, Mapping[str, object]] = field(
        default_factory=dict
    )
    # Outputs built so far, keyed by node key; callers may seed entries for
    # prebuilt artifacts.
    outputs: Mapping[str, ArtifactReceipt] = field(default_factory=dict)
    # Optional orchestrator-owned destination published after execution. Builders
    # can reject read-only inputs that overlap it before publication resets it.
    publication_root: Path | None = None


@dataclass(frozen=True)
class BuildNode:
    """One build unit in topological order.

    ``dependencies`` holds the keys of nodes that must finish before this node.
    """

    key: str
    part_def: PartDefinition
    scope: BuildScope
    dependencies: tuple[str, ...] = ()


@runtime_checkable
class Builder(Protocol):
    """Contract implemented by every registered builder.

    ``rank`` is the selection key: lower tuples win. Use
    :func:`pycps_build.inheritance.inheritance_rank` for marker-based builders
    so inheritance distance and declaration order are compared generically.
    """

    id: str

    def rank(
        self, part: PartDefinition, architecture: Architecture
    ) -> tuple[int, ...] | None:
        """Return this builder's specificity for ``part``, or ``None``."""

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        """Return True when this builder claims ``part``."""

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        """Build ``node`` and return its artifact receipt."""
