"""Builder discovery, registration, and per-node selection.

The registry owns no builder. Concrete builders register themselves, normally
through the ``pyssp.builders`` entry-point group.
"""

from __future__ import annotations

from importlib.metadata import entry_points
from typing import Iterable, Mapping

from pycps_sysml.model import Architecture

from pycps_build.contract import (
    DEFAULT_BUILDER_ID,
    ENTRY_POINT_GROUP,
    BuildNode,
    BuildScope,
    Builder,
)


class BuilderError(RuntimeError):
    """Base error for registry and selection failures."""


class DuplicateBuilderError(BuilderError):
    """Two builders registered the same id."""


class UnknownBuilderError(BuilderError):
    """Explicit selection named an unregistered builder id."""


class BuilderSelectionError(BuilderError):
    """Selection found no unique lowest-rank builder for a node."""


class BuilderRegistry:
    def __init__(self) -> None:
        self._builders: dict[str, Builder] = {}

    def register(self, builder: Builder) -> Builder:
        if not isinstance(builder, Builder):
            raise TypeError(
                "builder must provide id, rank, handles, and "
                "build(node, context)"
            )
        if not builder.id:
            raise ValueError("builder id must not be empty")
        if builder.id in self._builders:
            raise DuplicateBuilderError(
                f"builder id already registered: {builder.id}"
            )
        self._builders[builder.id] = builder
        return builder

    def discover(
        self, group: str = ENTRY_POINT_GROUP
    ) -> "BuilderRegistry":
        """Load every entry point in ``group`` and register it.

        An entry point may resolve to a ready builder object or to a builder
        class, which is instantiated with no arguments.
        """
        for entry_point in entry_points(group=group):
            loaded = entry_point.load()
            if isinstance(loaded, type):
                loaded = loaded()
            self.register(loaded)
        return self

    def get(self, builder_id: str) -> Builder:
        try:
            return self._builders[builder_id]
        except KeyError:
            raise UnknownBuilderError(
                f"unknown builder {builder_id!r}; "
                f"registered: {sorted(self._builders)}"
            ) from None

    def ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._builders))

    def select(
        self,
        node: BuildNode,
        architecture: Architecture,
        *,
        producer_config: Mapping[str, str] | None = None,
    ) -> Builder:
        """Pick one builder for ``node``.

        Precedence:
        1. explicit ``producer_config`` keyed by part name;
        2. the unique lowest ``rank`` among registered builders;
        3. default builder id for composite nodes only;
        4. otherwise error; never guess among candidates.

        Equal ranks are ambiguous and raise :class:`BuilderSelectionError`.
        """
        override = (producer_config or {}).get(node.part_def.name)
        if override is not None:
            return self.get(override)

        ranked = []
        for builder in self._builders.values():
            rank = builder.rank(node.part_def, architecture)
            if rank is None:
                continue
            _validate_rank(builder.id, rank, node.part_def.name)
            ranked.append((rank, builder))
        if ranked:
            best = min(rank for rank, _ in ranked)
            winners = [builder for rank, builder in ranked if rank == best]
            if len(winners) == 1:
                return winners[0]
            names = sorted(builder.id for builder in winners)
            raise BuilderSelectionError(
                f"multiple builders claim {node.part_def.name} at rank "
                f"{best}: {names}; set producer_config[part_name] to choose one"
            )

        if (
            node.scope is BuildScope.COMPOSITE
            and DEFAULT_BUILDER_ID in self._builders
        ):
            return self._builders[DEFAULT_BUILDER_ID]

        raise BuilderSelectionError(
            f"no builder claims {node.part_def.name} "
            f"(scope {node.scope.value}, registered {list(self.ids())})"
        )


def default_registry(
    builders: Iterable[Builder] = (),
    *,
    group: str = ENTRY_POINT_GROUP,
    discover: bool = True,
) -> BuilderRegistry:
    registry = BuilderRegistry()
    for builder in builders:
        registry.register(builder)
    if discover:
        registry.discover(group)
    return registry


def _validate_rank(builder_id: str, rank: tuple[int, ...], part_name: str) -> None:
    if (
        not isinstance(rank, tuple)
        or not rank
        or any(not isinstance(item, int) for item in rank)
    ):
        raise TypeError(
            f"builder {builder_id!r} returned invalid rank {rank!r} for "
            f"{part_name!r}; expected a non-empty tuple of ints"
        )
