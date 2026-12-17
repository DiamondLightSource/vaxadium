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

When the data are already-reduced 1D patterns (for example from
eiger-correction), set the datasets' ``source_type`` and point the simulations
at g4diffsim scoring-shell files::

    [sample.dataset]
    source_type = "eiger_correction"   # or "reduced_pattern" for the contract
    path = "pattern.h5"

    [sample.simulation]
    path = "sample_shell.nxs"

    [[containers]]
    # ...
    [containers.dataset]
    source_type = "eiger_correction"
    path = "capillary_patterns.h5"
    key = "point_02_100C"               # one entry of a multi-point file

    [background]
    source_type = "eiger_correction"
    path = "empty.h5"

No detector configuration is needed: the reduction applied the detector
corrections, and the pattern records which (``applied``), so vaxadium does not
repeat them. The simulation is treated the same way as the data: the same
polarisation factor, energies weighted by the sensor's R(E)/ε(E₀), and the
same azimuthal wedge. Every sample pattern in the file is processed (e.g. a
temperature series). See ``vaxadium.oned`` and the reduced pattern contract
(``packages/i15-1-processing-configuration/docs/reduced-pattern.md``).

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

The number of photons and the seeds are given to g4diffsim's runner. When the
data are processed, the simulations' energy and polarisation f must match the
beam's, and the data's polarisation correction must use the same f.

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
