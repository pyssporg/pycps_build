"""Execute a build plan in order against a builder registry."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping

from pycps_build.contract import (
    ArtifactReceipt,
    BuildContext,
    BuildNode,
)
from pycps_build.planner import BuildPlan
from pycps_build.registry import BuilderRegistry


@dataclass(frozen=True)
class ExecutionResult:
    receipts: Mapping[str, ArtifactReceipt]
    builders: Mapping[str, str]


def execute_plan(
    plan: BuildPlan,
    registry: BuilderRegistry,
    context: BuildContext,
) -> ExecutionResult:
    receipts: dict[str, ArtifactReceipt] = dict(context.receipts)
    chosen: dict[str, str] = {}
    for node in order_ready(plan):
        builder = registry.select(
            node,
            context.architecture,
            producer_config=context.producer_config,
        )
        missing = [
            key
            for key in node.dependencies
            if key not in receipts
        ]
        if missing:
            raise RuntimeError(
                f"{node.key}: dependencies not built: {missing}"
            )
        node_context = replace(context, receipts=dict(receipts))
        receipt = builder.build(node, node_context)
        if not isinstance(receipt, ArtifactReceipt):
            raise TypeError(
                f"{builder.id} returned {type(receipt).__name__}, "
                "expected ArtifactReceipt"
            )
        receipts[node.key] = receipt
        chosen[node.key] = builder.id
    return ExecutionResult(receipts=receipts, builders=chosen)


def order_ready(plan: BuildPlan) -> tuple[BuildNode, ...]:
    """Return plan nodes; the planner already orders dependencies first."""
    return plan.nodes
