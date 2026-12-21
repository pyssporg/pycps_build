"""Plan execution: ordering, selection, and receipt propagation."""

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
    execute_plan,
    plan_build,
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
    seen_receipts: list[tuple[str, ...]] = field(default_factory=list)

    def handles(self, part, architecture) -> bool:
        return bool(self.predicate(part, architecture))

    def build(self, node, context) -> ArtifactReceipt:
        self.calls.append(node.key)
        self.seen_receipts.append(tuple(sorted(context.receipts)))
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


def test_execute_example_plan() -> None:
    architecture = load(EXAMPLE, core_definitions())
    plan = plan_build(architecture, "ExampleAnalysis")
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
        composition=plan.composition,
        output_dir=Path("build"),
        architecture_path=EXAMPLE,
    )
    result = execute_plan(plan, registry, context)

    assert isinstance(result, ExecutionResult)
    assert modelica.calls == ["Controller", "DetailedController"]
    assert table.calls == ["LookupTable"]
    assert ssp.calls == ["ExampleSystem"]
    assert analysis.calls == ["ExampleAnalysis"]
    assert modelica.seen_receipts == [(), ("Controller",)]
    assert analysis.seen_receipts == [
        (
            "Controller",
            "DetailedController",
            "ExampleSystem",
            "LookupTable",
        )
    ]
    assert result.builders["ExampleAnalysis"] == "analysis"
    assert result.receipts["ExampleSystem"].kind == "ssp"


def test_override_reaches_registry_select() -> None:
    architecture = load(EXAMPLE, core_definitions())
    plan = plan_build(architecture, "ExampleSystem")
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
        composition=plan.composition,
        output_dir=Path("build"),
        producer_config={"Controller": "override"},
    )
    result = execute_plan(plan, registry, context)
    assert result.builders["Controller"] == "override"
    assert result.builders["DetailedController"] == "first"
    assert first.calls == ["DetailedController"]


class FailingRecorder(Recorder):
    def build(self, node, context):
        return None


def test_builder_must_return_receipt() -> None:
    architecture = load(EXAMPLE, core_definitions())
    plan = plan_build(architecture, "ExampleSystem")
    registry = BuilderRegistry()
    registry.register(
        FailingRecorder(
            "ssp", lambda part, arch: is_ssp_model(arch, part), "ssp"
        )
    )
    for marker in ("ModelicaComponent", "TableComponent"):
        registry.register(Recorder(marker, is_marker(marker), "fmu"))
    with pytest.raises(TypeError, match="expected ArtifactReceipt"):
        execute_plan(
            plan,
            registry,
            BuildContext(
                architecture=architecture,
                composition=plan.composition,
                output_dir=Path("build"),
            ),
        )
