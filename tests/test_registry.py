"""Registry registration, discovery, and per-node selection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from pycps_sysml import core_definitions, load

from pycps_build import (
    ArtifactReceipt,
    BuildContext,
    BuilderRegistry,
    BuilderSelectionError,
    BuildNode,
    BuildScope,
    DuplicateBuilderError,
    UnknownBuilderError,
    inheritance_rank,
)
import pycps_build.registry as registry_module
from pycps_build.registry import default_registry


@dataclass
class StubBuilder:
    id: str
    claim: str = ""
    kind: str = "artifact"

    def rank(self, part, architecture):
        return (0,) if part.name == self.claim else None

    def handles(self, part, architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node, context) -> ArtifactReceipt:
        return ArtifactReceipt(
            kind=self.kind,
            path=context.output_dir / f"{node.part_def.name}.{self.kind}",
            identity=node.part_def.name,
        )


class NamedBuilder(StubBuilder):
    def __init__(self) -> None:
        super().__init__("from-class")


def marker_rank(part, architecture, marker: str):
    return inheritance_rank(architecture, part, marker)


REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def architecture():
    return load(
        REPO_ROOT / "examples" / "basic-system" / "model.sysml",
        core_definitions(),
    )


def node(architecture, name: str, scope: BuildScope) -> BuildNode:
    return BuildNode(
        key=name,
        part_def=architecture.get_part_def(name),
        scope=scope,
    )


def test_register_and_duplicate() -> None:
    registry = BuilderRegistry()
    registry.register(StubBuilder("a"))
    with pytest.raises(DuplicateBuilderError):
        registry.register(StubBuilder("a"))
    assert registry.ids() == ("a",)


def test_register_rejects_incomplete_object() -> None:
    registry = BuilderRegistry()
    with pytest.raises(TypeError):
        registry.register(object())


def test_handles_selects_unique_match(architecture) -> None:
    registry = BuilderRegistry()
    registry.register(StubBuilder("modelica", "Controller"))
    registry.register(StubBuilder("table", "LookupTable"))
    selected = registry.select(
        node(architecture, "Controller", BuildScope.LEAF),
        architecture,
    )
    assert selected.id == "modelica"


def test_override_wins_and_unknown_fails(architecture) -> None:
    registry = BuilderRegistry()
    registry.register(StubBuilder("modelica", "Controller"))
    registry.register(StubBuilder("override"))
    selected = registry.select(
        node(architecture, "Controller", BuildScope.LEAF),
        architecture,
        producer_config={"Controller": "override"},
    )
    assert selected.id == "override"
    with pytest.raises(UnknownBuilderError):
        registry.select(
            node(architecture, "Controller", BuildScope.LEAF),
            architecture,
            producer_config={"Controller": "missing"},
        )


def test_multiple_matches_fail(architecture) -> None:
    registry = BuilderRegistry()
    registry.register(StubBuilder("a", "Controller"))
    registry.register(StubBuilder("b", "Controller"))
    with pytest.raises(BuilderSelectionError, match="multiple builders"):
        registry.select(
            node(architecture, "Controller", BuildScope.LEAF),
            architecture,
        )


def test_default_ssp_only_for_composite(architecture) -> None:
    registry = BuilderRegistry()
    registry.register(StubBuilder("ssp"))
    composite = node(architecture, "ExampleSystem", BuildScope.COMPOSITE)
    assert registry.select(composite, architecture).id == "ssp"
    leaf = node(architecture, "Controller", BuildScope.LEAF)
    with pytest.raises(BuilderSelectionError):
        registry.select(leaf, architecture)


def test_no_builder_fails(architecture) -> None:
    registry = BuilderRegistry()
    with pytest.raises(BuilderSelectionError, match="no builder claims"):
        registry.select(
            node(architecture, "ExampleSystem", BuildScope.COMPOSITE),
            architecture,
        )


def test_discover_loads_instances_and_classes(monkeypatch) -> None:
    class EntryPoint:
        def __init__(self, loaded):
            self._loaded = loaded

        def load(self):
            return self._loaded

    monkeypatch.setattr(
        registry_module,
        "entry_points",
        lambda group: [EntryPoint(StubBuilder("instance")), EntryPoint(NamedBuilder)],
    )
    registry = default_registry(discover=True)
    assert registry.ids() == ("from-class", "instance")


def test_default_registry_without_discovery() -> None:
    registry = default_registry([StubBuilder("a")], discover=False)
    assert registry.ids() == ("a",)


def test_context_defaults() -> None:
    context = BuildContext(
        architecture=object(),
        composition="X",
        output_dir=Path("build"),
    )
    assert context.architecture_path is None
    assert context.builder_options == {}
    assert context.outputs == {}


@dataclass
class MarkerStub(StubBuilder):
    marker: str = ""

    def rank(self, part, architecture):
        if not self.marker:
            return None
        return inheritance_rank(architecture, part, self.marker)

    def handles(self, part, architecture) -> bool:
        return self.rank(part, architecture) is not None


RANK_MODEL = """package Ranking {
  private import PysspCore::*;

  part def ScoreComponent;
  part def DirectLeaf :> ScoreComponent, FmuModel;
  part def ReversedLeaf :> FmuModel, ScoreComponent;
}
"""


def test_lowest_inheritance_rank_wins(tmp_path: Path) -> None:
    model = tmp_path / "rank.sysml"
    model.write_text(RANK_MODEL, encoding="utf-8")
    architecture = load(model, core_definitions())
    registry = BuilderRegistry()
    registry.register(MarkerStub("specific", marker="ScoreComponent"))
    registry.register(MarkerStub("fmu", marker="FmuModel"))

    direct = node(architecture, "DirectLeaf", BuildScope.LEAF)
    assert registry.select(direct, architecture).id == "specific"

    reversed_leaf = node(architecture, "ReversedLeaf", BuildScope.LEAF)
    assert registry.select(reversed_leaf, architecture).id == "fmu"
