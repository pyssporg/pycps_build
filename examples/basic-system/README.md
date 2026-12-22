# Basic builder example

`model.sysml` is a small, parseable SysML model that exercises every rule the
builder contract must handle: a composite system, two producer families, one
inheritance edge between two buildable leaves, and one part definition used
twice conceptually (base and subtype).

## Responsibility map

| Owner | Responsibility in this example |
| --- | --- |
| Model package (`BuildExample`) | Declares the composition (`ExampleSystem`), the producer markers (`ModelicaComponent`, `TableComponent`), the leaf definitions, and per-leaf `fmu_meta`. |
| `pycps_sysml` | Parses the model, resolves inheritance (`effective_members`), exposes markers and metadata. Knows nothing about builders. |
| `pycps_build` | Builds the node graph, orders it, selects a builder per node, passes context, collects outputs. |
| Builder packages (custom) | Implement `Builder.rank` for one producer marker (usually through `inheritance_rank`) and `Builder.build` to emit one artifact. Register via entry point. |
| `pyfmi_sysml` | Bridge only: turns a SysML part into `ModelSpec` / `Reduction` for SysML-agnostic generators. No registry. |
| `pyssp_sysml` | Ships the single default builder `ssp`, wrapping `generate_ssp`. Assembler stays builder-blind. |

## Build nodes and order

Nodes are buildable `PartDefinition`s keyed by `Architecture.stored_key`:

- `BuildExample::Controller` (leaf, marker `ModelicaComponent`)
- `BuildExample::DetailedController` (leaf, subtype of `Controller`)
- `BuildExample::LookupTable` (leaf, marker `TableComponent`)
- `BuildExample::ExampleSystem` (composite, marker `SspModel`)
- `BuildExample::ExampleAnalysis` (analysis, marker `Analysis`, composed of
  `sut : ExampleSystem`)

Edges:

- composition: every part usage's resolved type before its owner;
  `ExampleSystem` depends on the three leaves, and `ExampleAnalysis` depends
  on `ExampleSystem` through `part sut : ExampleSystem`;
- inheritance: supertype before subtype when both are build nodes;
  `DetailedController` depends on `Controller`.

Topological order (leaves first, upward):

1. `Controller`
2. `DetailedController`
3. `LookupTable`
4. `ExampleSystem`
5. `ExampleAnalysis`

Sibling order is a deterministic tiebreak (stored key); edges are the only
ordering constraint. A supertype with no independent leaf role is not a node
and only contributes members through inheritance.

## Builder selection per node

1. Explicit producer config keyed by part name, if present.
2. `Builder.handles(part, architecture)` capability query over registered
   builders; exactly one match required.
3. Composite `SspModel` with no match falls back to the default `ssp` builder.
4. Zero or multiple matches is an error; no implicit leaf or analysis builder.

The example's analysis builder is a custom builder matched by the `Analysis`
marker. It wraps `pyssp_sysml.generate_analysis`, has no default, and runs
after its `sut` model so the `target_ssd` it references exists. Its receipt is
the generated analysis bundle (SSV, SSM, `analysis.json`), not an SSP.

`FmuMetadata.implementation` is the FMI interface kind
(`ModelExchange` / `CoSimulation` / ...), not a builder name.

## What a builder receives and returns

Input context:

- architecture, resolved for variation/selection, plus source path and includes;
- the node `PartDefinition` and whether it is `leaf`, `composite`, or
  `analysis`;
- output root and `fmu_root` (where `fmu_meta.source` resolves);
- selection/configuration map and producer config;
- role/dialect policy.

Leaf builder receipt must land at the path the leaf's `fmu_meta.source`
resolves to, so `pyssp_sysml` can package `resources/<PartDefinition>.fmu`.
Composite `ssp` builder then packages `ExampleSystem` from those on-disk FMUs.

The analysis builder receives the `Analysis` definition, the architecture path,
its composition name, and the selected configuration. It reads the composed
`sut` model and the `Experiment` attribute, resolves the analysis selection, and
writes `${output_dir}/{ssv,ssm,analysis.json}`. The descriptor names the
composed SspModel as `composition` and carries the experiment and any scenario
paths.

Receipt: generic `(kind, path, identity)`, no FMI-specific assumptions in the
contract.

## What lives in SysML, what does not

- In SysML: composition tree, inheritance, producer markers, `fmu_meta.source`,
  `fmu_meta.implementation`, signals and parameters; for analyses, the composed
  `sut` usage and the `Experiment` attribute.
- Not in SysML: builder identity, command line, build-only settings. Those live
  in producer config keyed by part name.
- An analysis is never exported as an SSP; the analysis artifact references the
  composed `SspModel` instead. An external checked-in SSP is selected through
  `ssp_meta.source` on an `SspModel` and is an analysis-only boundary rejected
  by `generate_ssp`; built systems carry no `ssp_meta.source`, and the builder
  writes its `.ssp` to the output path from the build context.

## Check

From the workspace root, with `pycps_sysml` and `pycps_sysml_definitions`
installed:

```bash
python -c "from pycps_sysml import core_definitions, load, validate; \
arch = load('repos/pycps_build/examples/basic-system/model.sysml', core_definitions()); \
print([(i.code, i.message) for i in validate(arch, 'ExampleSystem').issues]); \
print([(i.code, i.message) for i in validate(arch, 'ExampleAnalysis').issues])"
```

Expected: `[]` for both. Validation must pass a composition root; without one
the marker part definitions are mistaken for leaf components.

Note: this is the contract target. Current `pyfmi_sysml.fmu_units` sorts
leaves by name and collapses a base definition when a subtype specializes it;
the graph builder described here keeps the base as a node when it is instantiated
directly.
