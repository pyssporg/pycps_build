# pycps_build

Draft. Finish first.

`pycps_build` is the thin builder contract and resolver for pyssp SysML models.
It owns:

- the `Builder` protocol, `BuildContext`, and `ArtifactReceipt` types;
- the build graph: composition edges plus inheritance edges, leaves
  first, deterministic topological order;
- builder discovery and selection (entry points, inheritance-based rank,
  explicit per-part overrides).

It owns no concrete builder and no artifact format. `pycps_build` depends on
`pycps_sysml` only; it does not import producers or `pycps_sysml_definitions`.

## Distance from concrete builders

`pycps_build` imports no concrete builder and declares no dependency, hard or
optional, on a producer or assembler package.

`Builder`, `BuildContext`, and `ArtifactReceipt` are contracts for registered
graph adapters and orchestration, not standalone artifact construction. Prefer
generators and standalone builders that accept explicit domain inputs and return
native results such as `Path` or `list[Path]` without importing `pycps_build`; a
local registered adapter translates context and native results into
`ArtifactReceipt`. A registered `Builder.build` must still return
`ArtifactReceipt`, never a bare
`Path`. This preferred separation is not a claim about every current
implementation.

- Discovery is the integration point. An installed builder package advertises
  its `pyssp.builders` entry point; the registry loads it without core naming
  the package. Standard and custom builders differ only by what is installed.
- `ssp` is a reserved default builder id, not a builtin object. `pyssp_sysml`
  registers it through its own entry point. When `pyssp_sysml` is not installed
  or does not register `ssp`, composite selection fails with an explicit
  `BuilderSelectionError`.
- Importing `ssp` here would create a cycle: `pyssp_sysml` imports
  `pycps_build` to implement `Builder`, so `pycps_build` cannot depend on
  `pyssp_sysml`, and an optional extra would still couple install metadata to
  the assembler.
- If a convenient standard bundle is ever needed, use a separate aggregator
  package (for example `pyssp_builders`) that depends on the standard builder
  packages. Do not add it as an extra on `pycps_build`.

## Layout

- `src/pycps_build/contract.py` - `Builder` protocol, `BuildNode`,
  `BuildContext`, `ArtifactReceipt`, `BuildScope`, entry-point group constant.
- `src/pycps_build/inheritance.py` - inheritance-distance rank for
  marker-based builders.
- `src/pycps_build/registry.py` - registration, entry-point discovery, and
  per-node selection precedence.
- `src/pycps_build/graph.py` - composition and inheritance graph, deterministic
  topological order; included vocabulary definitions are not build nodes.
- `src/pycps_build/runner.py` - execute a graph in order, passing outputs to
  dependent builders.
- `examples/basic-system/` - SysML example, responsibility map, and stub
  builders (`demo.py`) showing registration and execution.

## Registering a builder

A builder package declares an entry point in its `pyproject.toml`:

```toml
[project.entry-points."pyssp.builders"]
ssp = "pyssp_sysml.builder:SspBuilder"
```

The entry point may resolve to a ready builder object or to a class with a
zero-argument constructor. `BuilderRegistry.discover()` loads every entry point
in the group; `BuilderRegistry.select()` picks one per node using explicit
producer config, then the lowest `rank` among claimants, then the default
`ssp` id for composite nodes only. Equal lowest ranks are an error; the
registry never guesses.

A builder implements `rank(part, architecture) -> tuple[int, ...] | None`.
Lower ranks are more specific. Marker-based builders normally return
`inheritance_rank(architecture, part, marker)`: the first element is the
distance to the marker and the remaining elements preserve specializes-list
order. Specific declarations therefore beat generic bases such as `FmuModel`.

`producer_config` maps a part name to a builder id override.
`builder_options` maps a part name to a builder-specific settings mapping, so a
builder receives build-only values (for example a CSV path) without touching
`FmuMetadata` or the SysML model.

## Related

- Default builder `ssp` belongs to `pyssp_sysml` and wraps `generate_ssp`;
  `pyssp_sysml.builder:SspBuilder` remains the current graph adapter until its
  candidate adapter is implemented.
- `pyfmi_sysml` is the bridge from SysML to SysML-agnostic FMI generators; it
  hosts no registry.
- Each producer builder registers itself through the entry-point group defined
  here.
