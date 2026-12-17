========
Vaxadium
========


Vaxadium uses simulations to normalise x-ray scattering data.


* Free software: BSD license
* Documentation: https://DiamondLightSource.github.io/vaxadium/


Features
--------

* TODO

Processing reduced 1D patterns
------------------------------

When the data are already-reduced 1D patterns in the reduced pattern contract
(for example eiger-correction's ``reduced_pattern.h5``, from 0.4.0), set the
datasets' ``source_type`` and point the simulations at g4diffsim scoring-shell
files::

    [sample.dataset]
    source_type = "reduced_pattern"
    path = "reduced_pattern.h5"

    [sample.simulation]
    path = "sample_shell.nxs"

    [[containers]]
    # ...
    [containers.dataset]
    source_type = "reduced_pattern"
    path = "capillary/reduced_pattern.h5"
    key = "point_02_100C"               # one entry of a multi-point file

    [background]
    source_type = "reduced_pattern"
    path = "empty/reduced_pattern.h5"

For a temperature series, each sample point can have its own empty-container
point (e.g. the nearest in measured temperature), listed in
``[[container_points]]``; without it, one container pattern is used for every
point::

    [[container_points]]
    sample = "point_01_50C"
    container = "point_01_50C"
    sample_temperature = 50.2
    container_temperature = 49.8

No detector configuration is needed: the reduction applied the detector
corrections, and the pattern records which (``applied``), so vaxadium does not
repeat them. The simulation is treated the same way as the data: the same
polarisation factor, energies weighted by the sensor's R(E)/ε(E₀) (and none
counted below the detector's energy threshold, when the pattern records one),
and the same azimuthal wedge. Every sample pattern in the file is processed (e.g. a
temperature series). See ``vaxadium.oned`` and the reduced pattern contract
(``packages/i15-1-processing-configuration/docs/reduced-pattern.md``).

Diagnostics
-----------

vaxadium has no knobs to make a result look right (no container or background
scale, no fudge factors). Instead the 1D path writes a report of what should
not be trusted: ``output.diagnostics_filepath``, or ``<results>.diagnostics.json``
next to the results. It holds every warning logged during the run, and these
checks per sample point (level 0 fine, 1 look at this, 2 do not trust):

- **negative intensity after subtraction**: points more than 3σ below zero
  after the background and container subtractions (an over-subtraction);
- **high-Q limit**: S(Q) − 1 over the top fifth of the Q range should average
  to 0, checked before the top-hat, which would hide an offset;
- **low-r D(r)**: below ``rmin``, D(r) should follow −4πρ₀r. Judged before the
  top-hat, which forces the final D(r) there and so hides offsets and slowly
  varying errors; the final departure is reported too;
- **gain across a series**: points whose relative scale is fixed by I0 should
  share a gain.

The limits are fixed in ``vaxadium.checks.results``. The report never changes
the result or stops the run; mismatched inputs (energy, polarisation, grids,
corrections) are refused before processing instead.

Simulation macros
-----------------

The g4diffsim simulations are made from the same configuration, so the sample
is described once::

    vxdm-macros vaxadium.toml -o macros/

writes ``sample.mac`` (the sample in its containers) and ``container1.mac``
(the empty container; with more containers, ``container2.mac`` and so on, each
holding that container and the ones outside it). The composition, density ×
volume fraction, capillary geometry, beam energy and size, polarisation f and
shell radius (``detector.distance``, or the poni file's distance) come from the
experiment; the shell binning comes from the optional ``[simulation]`` section::

    [simulation]
    two_theta_min = 0.0     # deg
    two_theta_max = 150.0
    two_theta_step = 1.0
    phi_max = 45.0          # must reach the data's wedge
    phi_step = 5.0          # the data's phi_max must be a bin edge
    fold = true
    energy_step = 1.0       # keV, from 0 to just above the beam energy

The number of photons and the seeds are given to g4diffsim's runner. Merge each
macro's batches into ``<label>.nxs`` in one directory and name it in
``[simulation]``; every component without an explicit ``simulation.path`` then
reads its own (``sample.nxs``, ``container1.nxs``, ...)::

    [simulation]
    directory = "simulations"   # relative to this file

That keeps the simulations out of a shared ``experiment.toml``: they belong to
vaxadium, not to the experiment. When the
data are processed, the simulations' energy and polarisation f must match the
beam's, and the data's polarisation correction must use the same f.

Both paths use the same shell simulations (``vaxadium.simulation``). The 1D
path averages them over the data's wedge. The 2D path (2D frames) looks every
pixel up by its 2θ, its φ out of the vertical plane and its angle of incidence
on the sensor, so the simulation must be folded and cover every unmasked
pixel: for a flat panel with the beam at a corner, set ``phi_max = 90``.

Container image
---------------

Every push to ``main`` and every tag publishes
``ghcr.io/diamondlightsource/vaxadium``. Tags get the tag name and ``latest``;
``main`` gets ``sha-<commit>``. The image has no fixed entrypoint, so name the
command::

    docker run --rm -v "$PWD":/data -w /data ghcr.io/diamondlightsource/vaxadium:latest \
        vxdm-run -c config.toml

Credits
-------

This package was created with Cookiecutter_ and the `audreyr/cookiecutter-pypackage`_ project template.

.. _Cookiecutter: https://github.com/audreyr/cookiecutter
.. _`audreyr/cookiecutter-pypackage`: https://github.com/audreyr/cookiecutter-pypackage
