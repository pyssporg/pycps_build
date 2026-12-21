"""Build-graph planning: nodes, scope, composition and inheritance edges."""

from __future__ import annotations

from pathlib import Path

from pycps_sysml import core_definitions, load

from pycps_build import BuildScope, plan_build

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = REPO_ROOT / "examples" / "basic-system" / "model.sysml"


def example_architecture():
    return load(EXAMPLE, core_definitions())


def test_example_plan_order_and_scope() -> None:
    plan = plan_build(example_architecture(), "ExampleAnalysis")
    assert plan.composition == "ExampleAnalysis"
    assert plan.keys == (
        "Controller",
        "DetailedController",
        "LookupTable",
        "ExampleSystem",
        "ExampleAnalysis",
    )
    assert [node.scope for node in plan.nodes] == [
        BuildScope.LEAF,
        BuildScope.LEAF,
        BuildScope.LEAF,
        BuildScope.COMPOSITE,
        BuildScope.ANALYSIS,
    ]


def test_example_plan_dependencies() -> None:
    plan = plan_build(example_architecture(), "ExampleSystem")
    assert plan.keys == (
        "Controller",
        "DetailedController",
        "LookupTable",
        "ExampleSystem",
    )
    assert plan.node("DetailedController").dependencies == ("Controller",)
    assert plan.node("ExampleSystem").dependencies == (
        "Controller",
        "DetailedController",
        "LookupTable",
    )


def test_analysis_depends_on_composed_model() -> None:
    plan = plan_build(example_architecture(), "ExampleAnalysis")
    assert plan.node("ExampleAnalysis").dependencies == ("ExampleSystem",)


def test_structural_grouping_is_transparent(tmp_path: Path) -> None:
    model = tmp_path / "model.sysml"
    model.write_text(
        "package Nested {\n"
        "  private import PysspCore::*;\n"
        "  part def Leaf :> FmuModel;\n"
        "  part def Subsystem { part leaf : Leaf; }\n"
        "  part def System :> SspModel { part sub : Subsystem; }\n"
        "}\n",
        encoding="utf-8",
    )
    plan = plan_build(load(model, core_definitions()), "System")
    assert plan.keys == ("Leaf", "System")
    assert plan.node("System").dependencies == ("Leaf",)


def test_buildable_supertype_precedes_subtype(tmp_path: Path) -> None:
    model = tmp_path / "model.sysml"
    model.write_text(
        "package Chain {\n"
        "  private import PysspCore::*;\n"
        "  part def Base :> FmuModel;\n"
        "  part def Derived :> Base;\n"
        "  part def Top :> SspModel { part instance : Derived; }\n"
        "}\n",
        encoding="utf-8",
    )
    plan = plan_build(load(model, core_definitions()), "Top")
    assert plan.keys.index("Base") < plan.keys.index("Derived")
    assert plan.node("Derived").dependencies == ("Base",)
    assert plan.node("Top").dependencies == ("Derived",)
