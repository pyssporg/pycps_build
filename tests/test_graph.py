"""Build-graph construction: nodes, scope, composition and inheritance edges."""

from __future__ import annotations

from pathlib import Path

from pycps_sysml import core_definitions, load

from pycps_build import BuildScope, build_graph

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = REPO_ROOT / "examples" / "basic-system" / "model.sysml"


def example_architecture():
    return load(EXAMPLE, core_definitions())


def test_example_graph_order_and_scope() -> None:
    graph = build_graph(example_architecture(), "ExampleAnalysis")
    assert graph.composition == "ExampleAnalysis"
    assert graph.keys == (
        "Controller",
        "DetailedController",
        "LookupTable",
        "ExampleSystem",
        "ExampleAnalysis",
    )
    assert [node.scope for node in graph.nodes] == [
        BuildScope.LEAF,
        BuildScope.LEAF,
        BuildScope.LEAF,
        BuildScope.COMPOSITE,
        BuildScope.ANALYSIS,
    ]


def test_example_graph_dependencies() -> None:
    graph = build_graph(example_architecture(), "ExampleSystem")
    assert graph.keys == (
        "Controller",
        "DetailedController",
        "LookupTable",
        "ExampleSystem",
    )
    assert graph.node("DetailedController").dependencies == ("Controller",)
    assert graph.node("ExampleSystem").dependencies == (
        "Controller",
        "DetailedController",
        "LookupTable",
    )


def test_analysis_depends_on_composed_model() -> None:
    graph = build_graph(example_architecture(), "ExampleAnalysis")
    assert graph.node("ExampleAnalysis").dependencies == ("ExampleSystem",)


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
    graph = build_graph(load(model, core_definitions()), "System")
    assert graph.keys == ("Leaf", "System")
    assert graph.node("System").dependencies == ("Leaf",)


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
    graph = build_graph(load(model, core_definitions()), "Top")
    assert graph.keys.index("Base") < graph.keys.index("Derived")
    assert graph.node("Derived").dependencies == ("Base",)
    assert graph.node("Top").dependencies == ("Derived",)


def test_included_definitions_are_not_nodes(tmp_path: Path) -> None:
    included = tmp_path / "vocabulary.sysml"
    included.write_text(
        "package Vocabulary {\n"
        "  private import PysspCore::*;\n"
        "  part def SharedComponent :> FmuModel;\n"
        "}\n",
        encoding="utf-8",
    )
    model = tmp_path / "model.sysml"
    model.write_text(
        "package Root {\n"
        "  private import PysspCore::*;\n"
        "  private import Vocabulary::*;\n"
        "  part def Leaf :> SharedComponent;\n"
        "  part def System :> SspModel { part leaf : Leaf; }\n"
        "}\n",
        encoding="utf-8",
    )
    graph = build_graph(load(model, core_definitions(), included), "System")
    assert graph.keys == ("Leaf", "System")
