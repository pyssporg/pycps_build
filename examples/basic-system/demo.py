"""Register stub builders, plan the example, and execute stub builds."""

from __future__ import annotations

from pathlib import Path

from pycps_build import (
    ArtifactReceipt,
    BuildContext,
    BuilderRegistry,
    execute_plan,
    plan_build,
)
from pycps_sysml import core_definitions, load
from pycps_sysml.metadata.roles import is_analysis, is_ssp_model
from pycps_sysml.model import Architecture, PartDefinition

HERE = Path(__file__).resolve().parent
MODEL = HERE / "model.sysml"


def specializes(architecture: Architecture, part: PartDefinition, marker: str) -> bool:
    stack = [part]
    seen: set[str] = set()
    while stack:
        definition = stack.pop()
        key = architecture.stored_key(definition)
        if key in seen:
            continue
        seen.add(key)
        for name in definition.specializes:
            if name.split("::")[-1] == marker:
                return True
            parent = architecture.resolve_part(name)
            if parent is not None:
                stack.append(parent)
    return False


class StubBuilder:
    def __init__(
        self,
        builder_id: str,
        *,
        marker: str | None = None,
        predicate=None,
        kind: str = "artifact",
        suffix: str = ".out",
    ) -> None:
        self.id = builder_id
        self._marker = marker
        self._predicate = predicate
        self.kind = kind
        self.suffix = suffix

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        if self._predicate is not None:
            return self._predicate(architecture, part)
        return self._marker is not None and specializes(
            architecture, part, self._marker
        )

    def build(self, node, context: BuildContext) -> ArtifactReceipt:
        path = context.output_dir / f"{node.part_def.name}{self.suffix}"
        return ArtifactReceipt(
            kind=self.kind, path=path, identity=node.part_def.name
        )


def main() -> None:
    architecture = load(MODEL, core_definitions())
    plan = plan_build(architecture, "ExampleAnalysis")

    print("plan order:")
    for node in plan.nodes:
        dependencies = ", ".join(node.dependencies) or "-"
        print(
            f"  {node.key} [{node.scope.value}] dependencies={dependencies}"
        )

    registry = BuilderRegistry()
    registry.register(StubBuilder("modelica", marker="ModelicaComponent", kind="fmu", suffix=".fmu"))
    registry.register(StubBuilder("table", marker="TableComponent", kind="fmu", suffix=".fmu"))
    registry.register(StubBuilder("ssp", predicate=is_ssp_model, kind="ssp", suffix=".ssp"))
    registry.register(StubBuilder("analysis", predicate=is_analysis, kind="analysis", suffix=".json"))

    context = BuildContext(
        architecture=architecture,
        composition=plan.composition,
        output_dir=Path("build"),
        architecture_path=MODEL,
        fmu_root=Path("build/fmus"),
    )
    result = execute_plan(plan, registry, context)

    print("builders:")
    for key in plan.keys:
        receipt = result.receipts[key]
        print(
            f"  {key} -> {result.builders[key]} -> "
            f"{receipt.kind}: {receipt.path}"
        )


if __name__ == "__main__":
    main()
