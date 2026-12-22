"""Register stub builders, graph the example, and execute stub builds."""

from __future__ import annotations

from pathlib import Path

from pycps_build import (
    ArtifactReceipt,
    BuildContext,
    BuilderRegistry,
    execute_graph,
    build_graph,
    inheritance_rank,
)
from pycps_sysml import core_definitions, load
from pycps_sysml.metadata.roles import is_analysis, is_ssp_model
from pycps_sysml.model import Architecture, PartDefinition

HERE = Path(__file__).resolve().parent
MODEL = HERE / "model.sysml"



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

    def rank(self, part: PartDefinition, architecture: Architecture):
        if self._predicate is not None:
            return (0,) if self._predicate(architecture, part) else None
        if self._marker is None:
            return None
        return inheritance_rank(architecture, part, self._marker)

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node, context: BuildContext) -> ArtifactReceipt:
        path = context.output_dir / f"{node.part_def.name}{self.suffix}"
        return ArtifactReceipt(
            kind=self.kind, path=path, identity=node.part_def.name
        )


def main() -> None:
    architecture = load(MODEL, core_definitions())
    graph = build_graph(architecture, "ExampleAnalysis")

    print("graph order:")
    for node in graph.nodes:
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
        composition=graph.composition,
        output_dir=Path("build"),
        architecture_path=MODEL,
        fmu_root=Path("build/fmus"),
    )
    result = execute_graph(graph, registry, context)

    print("builders:")
    for key in graph.keys:
        receipt = result.outputs[key]
        print(
            f"  {key} -> {result.builders[key]} -> "
            f"{receipt.kind}: {receipt.path}"
        )


if __name__ == "__main__":
    main()
