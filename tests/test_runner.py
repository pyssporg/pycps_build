"""Graph execution: ordering, selection, and receipt propagation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest
from pycps_sysml import core_definitions, load
from pycps_sysml.metadata.roles import is_analysis, is_ssp_model

from pycps_build import (
    ArtifactReceipt,
    BuildContext,
    BuilderRegistry,
    execute_graph,
    build_graph,
)
from pycps_build.runner import ExecutionResult

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = REPO_ROOT / "examples" / "basic-system" / "model.sysml"


@dataclass
class Recorder:
    id: str
    predicate: object
    kind: str
    calls: list[str] = field(default_factory=list)
    seen_outputs: list[tuple[str, ...]] = field(default_factory=list)

    def rank(self, part, architecture):
        if not self.predicate(part, architecture):
            return None
        return (0,)

    def handles(self, part, architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node, context) -> ArtifactReceipt:
        self.calls.append(node.key)
        self.seen_outputs.append(tuple(sorted(context.outputs)))
        return ArtifactReceipt(
            kind=self.kind,
            path=context.output_dir / f"{node.part_def.name}.{self.kind}",
            identity=node.part_def.name,
        )


def is_marker(name: str):
    from pycps_sysml.metadata.helpers import specializes_marker_deep

    return lambda part, architecture: specializes_marker_deep(
        architecture, part, name
    )


def test_execute_example_graph() -> None:
    architecture = load(EXAMPLE, core_definitions())
    graph = build_graph(architecture, "ExampleAnalysis")
    modelica = Recorder("modelica", is_marker("ModelicaComponent"), "fmu")
    table = Recorder("table", is_marker("TableComponent"), "fmu")
    ssp = Recorder(
        "ssp", lambda part, arch: is_ssp_model(arch, part), "ssp"
    )
    analysis = Recorder(
        "analysis", lambda part, arch: is_analysis(arch, part), "analysis"
    )
    registry = BuilderRegistry()
    for builder in (modelica, table, ssp, analysis):
        registry.register(builder)

    context = BuildContext(
        architecture=architecture,
        composition=graph.composition,
        output_dir=Path("build"),
        architecture_path=EXAMPLE,
    )
    result = execute_graph(graph, registry, context)

    assert isinstance(result, ExecutionResult)
    assert modelica.calls == ["Controller", "DetailedController"]
    assert table.calls == ["LookupTable"]
    assert ssp.calls == ["ExampleSystem"]
    assert analysis.calls == ["ExampleAnalysis"]
    assert modelica.seen_outputs == [(), ("Controller",)]
    assert analysis.seen_outputs == [
        (
            "Controller",
            "DetailedController",
            "ExampleSystem",
            "LookupTable",
        )
    ]
    assert result.builders["ExampleAnalysis"] == "analysis"
    assert result.outputs["ExampleSystem"].kind == "ssp"


def test_override_reaches_registry_select() -> None:
    architecture = load(EXAMPLE, core_definitions())
    graph = build_graph(architecture, "ExampleSystem")
    first = Recorder("first", is_marker("ModelicaComponent"), "fmu")
    override = Recorder("override", lambda part, arch: False, "other")
    registry = BuilderRegistry()
    registry.register(first)
    registry.register(override)
    registry.register(
        Recorder("table", is_marker("TableComponent"), "fmu")
    )
    registry.register(Recorder("ssp", lambda part, arch: is_ssp_model(arch, part), "ssp"))
    context = BuildContext(
        architecture=architecture,
        composition=graph.composition,
        output_dir=Path("build"),
        producer_config={"Controller": "override"},
    )
    result = execute_graph(graph, registry, context)
    assert result.builders["Controller"] == "override"
    assert result.builders["DetailedController"] == "first"
    assert first.calls == ["DetailedController"]


class FailingRecorder(Recorder):
    def build(self, node, context):
        return None


def test_builder_must_return_receipt() -> None:
    architecture = load(EXAMPLE, core_definitions())
    graph = build_graph(architecture, "ExampleSystem")
    registry = BuilderRegistry()
    registry.register(
        FailingRecorder(
            "ssp", lambda part, arch: is_ssp_model(arch, part), "ssp"
        )
    )
    for marker in ("ModelicaComponent", "TableComponent"):
        registry.register(Recorder(marker, is_marker(marker), "fmu"))
    with pytest.raises(TypeError, match="expected ArtifactReceipt"):
        execute_graph(
            graph,
            registry,
            BuildContext(
                architecture=architecture,
                composition=graph.composition,
                output_dir=Path("build"),
            ),
        )


def test_seeded_outputs_are_skipped() -> None:
    from pycps_build import BuildScope

    architecture = load(EXAMPLE, core_definitions())
    graph = build_graph(architecture, "ExampleSystem")
    seeded = {
        node.key: ArtifactReceipt(
            kind="fmu",
            path=Path(f"build/fmus/{node.key}.fmu"),
            identity=node.key,
        )
        for node in graph.nodes
        if node.scope is BuildScope.LEAF
    }
    registry = BuilderRegistry()
    registry.register(
        Recorder("ssp", lambda part, arch: is_ssp_model(arch, part), "ssp")
    )
    context = BuildContext(
        architecture=architecture,
        composition=graph.composition,
        output_dir=Path("build"),
        outputs=seeded,
    )
    result = execute_graph(graph, registry, context)

    assert result.builders == {"ExampleSystem": "ssp"}
    assert {
        key: receipt
        for key, receipt in result.outputs.items()
        if key in seeded
    } == seeded
