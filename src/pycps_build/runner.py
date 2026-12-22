"""Run a build graph against a builder registry, in build order."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping

from pycps_build.contract import (
    ArtifactReceipt,
    BuildContext,
)
from pycps_build.graph import BuildGraph
from pycps_build.registry import BuilderRegistry


@dataclass(frozen=True)
class ExecutionResult:
    outputs: Mapping[str, ArtifactReceipt]
    builders: Mapping[str, str]


def execute_graph(
    graph: BuildGraph,
    registry: BuilderRegistry,
    context: BuildContext,
) -> ExecutionResult:
    outputs: dict[str, ArtifactReceipt] = dict(context.outputs)
    chosen: dict[str, str] = {}
    for node in graph.nodes:
        if node.key in outputs:
            continue
        builder = registry.select(
            node,
            context.architecture,
            producer_config=context.producer_config,
        )
        missing = [
            key
            for key in node.dependencies
            if key not in outputs
        ]
        if missing:
            raise RuntimeError(
                f"{node.key}: dependencies not built: {missing}"
            )
        node_context = replace(context, outputs=dict(outputs))
        output = builder.build(node, node_context)
        if not isinstance(output, ArtifactReceipt):
            raise TypeError(
                f"{builder.id} returned {type(output).__name__}, "
                "expected ArtifactReceipt"
            )
        outputs[node.key] = output
        chosen[node.key] = builder.id
    return ExecutionResult(outputs=outputs, builders=chosen)
