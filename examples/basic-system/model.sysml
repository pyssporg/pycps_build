package BuildExample {
  private import PysspCore::*;

  // Producer markers: owned by the model package and matched by a builder's
  // handles(part, architecture) predicate. They name the producer family, not
  // the concrete command line.
  part def ModelicaComponent;
  part def TableComponent;

  port def RealSignal {
    attribute value : Real;
  }

  attribute def ControllerFmu :> FmuMetadata {
    attribute source = "build/fmus/Controller.fmu";
    attribute implementation = "CoSimulation";
  }

  attribute def DetailedControllerFmu :> FmuMetadata {
    attribute source = "build/fmus/DetailedController.fmu";
    attribute implementation = "CoSimulation";
  }

  attribute def LookupTableFmu :> FmuMetadata {
    attribute source = "build/fmus/LookupTable.fmu";
    attribute implementation = "ModelExchange";
  }

  attribute def BaselineExperiment :> Experiment {
    attribute startTime = 0.0;
    attribute stopTime = 10.0;
    attribute stepSize = 0.01;
  }

  // Base leaf, also instantiated directly in the system: build node.
  part def Controller :> ModelicaComponent, FmuModel {
    attribute fmu_meta : ControllerFmu;
    in port reference : RealSignal;
    out port command : RealSignal;
  }

  // Subtype leaf: builds after Controller because Controller is buildable too.
  part def DetailedController :> Controller {
    attribute fmu_meta : DetailedControllerFmu;
    in port disturbance : RealSignal;
  }

  // Leaf handled by a different producer builder.
  part def LookupTable :> TableComponent, FmuModel {
    attribute fmu_meta : LookupTableFmu;
    in port command : RealSignal;
    out port output : RealSignal;
  }

  // Composite root: default ssp builder; children build before it.
  part def ExampleSystem :> SspModel {
    part controller : Controller;
    part detailed : DetailedController;
    part table : LookupTable;
  }

  // Analysis: custom analysis builder; composes exactly one SspModel usage
  // and declares exactly one Experiment attribute.
  part def ExampleAnalysis :> Analysis {
    attribute experiment_baseline : BaselineExperiment;
    part sut : ExampleSystem;
  }
}
