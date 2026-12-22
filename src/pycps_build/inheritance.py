"""Generic inheritance-distance ranking for builder selection.

A builder claims a part by naming the marker definition it implements. The
rank is the path from the part to that marker, expressed as
``(distance, specializes-index, ...)``. Lower is more specific. Selection
compares these tuples directly, so declaration order and inheritance depth
are both part of the contract.
"""

from __future__ import annotations

import heapq
import itertools
from typing import TYPE_CHECKING

from pycps_sysml.metadata.helpers import short_name

if TYPE_CHECKING:
    from pycps_sysml.model import Architecture, Definition, PartDefinition


def inheritance_rank(
    architecture: Architecture,
    part: PartDefinition,
    marker: str,
) -> tuple[int, ...] | None:
    """Return the most specific marker-match path for ``part``, or ``None``.

    The first element is the number of inheritance hops to ``marker``; the
    remaining elements are the indices used at each step. ``(0,)`` means the
    part definition itself is the marker.
    """

    marker_name = short_name(marker)
    counter = itertools.count()
    heap: list[tuple[tuple[int, ...], int, Definition, frozenset[str]]] = [
        ((0,), next(counter), part, frozenset({architecture.stored_key(part)}))
    ]
    while heap:
        rank, _, current, seen = heapq.heappop(heap)
        if current is not part and short_name(current.name) == marker_name:
            return rank
        if current is part and marker_name == short_name(part.name):
            return rank
        for index, supertype_name in enumerate(current.specializes):
            base = architecture.resolve_part(supertype_name)
            if base is None:
                continue
            key = architecture.stored_key(base)
            if key in seen:
                continue
            rank_through = rank + (index,)
            if short_name(base.name) == marker_name:
                return rank_through
            heapq.heappush(
                heap,
                (rank_through, next(counter), base, seen | {key}),
            )
    return None
