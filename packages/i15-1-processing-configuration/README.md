# i15-1-processing-configuration

Experiment configuration shared by the I15-1 total scattering processing
backends (vaxadium, and others to come).

`ExperimentConfiguration` describes what was measured: the beam, detector,
sample, containers and background. It is read and written as a documented TOML
file (`experiment.toml`), and can export a JSON schema that editors use for
completion and validation. Each backend keeps its own processing settings in a
separate file that refers to the experiment file. vaxadium's `vaxadium.toml`
does this with an `experiment_file` key.

```python
from i15_1_processing_configuration import ExperimentConfiguration

experiment = ExperimentConfiguration.from_toml("experiment.toml")
for component in experiment.components:
    beam = experiment.beam_for(component)  # top-level beam + overrides
```

This package lives in the vaxadium repository as a uv workspace member for
now. It has no dependency on vaxadium, so it can move to its own repository
later.

Run its tests from the repository root with:

```
uv run --group testing pytest packages/i15-1-processing-configuration/tests
```
