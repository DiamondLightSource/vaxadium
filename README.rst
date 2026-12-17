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
