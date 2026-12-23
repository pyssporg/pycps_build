# AGENTS

## What this repository is

`pycps_build` is the thin builder contract, registry, and build graph
for pyssp SysML models. It owns:

- the `Builder` protocol, `BuildContext`, `ArtifactReceipt`, and `BuildNode`
  types;
- the build graph: composition edges plus inheritance edges, leaves
  first, deterministic topological order;
- builder discovery and selection through the `pyssp.builders` entry-point
  group.

It owns no concrete builder, no artifact format, and no parser.
`pycps_build` depends on `pycps_sysml` only. It must not import concrete
builders or producers, and must not depend on `pyssp_sysml`,
`pyfmi_sysml`, or `pycps_sysml_definitions`.

## Hard constraints

- **Complete distance from concrete builders.** Registered graph adapters
  implement the protocol and register themselves; standard and custom differ
  only by what is installed. `ssp` is a reserved default id, not a builtin
  object.
- **Standalone construction is not graph adaptation.** Prefer artifact generators
  and standalone builders that accept explicit domain inputs and return native
  results such as `Path` or `list[Path]`, without importing `pycps_build`. A local
  registered adapter translates `BuildContext` and native results into
  `ArtifactReceipt`; registered `Builder.build` still must return
  `ArtifactReceipt`, not a bare `Path`. Do not assume existing implementations
  already follow this separation.
- **No registry elsewhere.** `pyssp_sysml` and `pyfmi_sysml` never gain a
  registry or builder discovery; they only expose builder implementations or
  bridge helpers.
- **Dialect imports come from `pycps_sysml` directly.** Never import
  `sysmlpy` or re-declare role markers or metadata fields.
- **One build node per definition.** Ordering is driven by composition and
  inheritance edges; do not add ad-hoc unordered iteration.

## Environment

- Python >= 3.11.
- Tests: `python -m pytest -m "not slow"`.
- Lint: `ruff check src tests` and `ruff check examples`.
- Build: `python -m build --wheel --sdist`.

## Conventions

- `README.md` is the landing page.
- `examples/basic-system/` is the living example for the contract and graph builder
  order.
- Version lives in `src/pycps_build/__init__.py` only; `pyproject.toml` is
  dynamic.
