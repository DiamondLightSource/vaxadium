# Reduced pattern contract (`i15-1-reduced-pattern` 1.0)

The boundary between **reduction** (e.g. eiger-correction) and **PDF
backends** (vaxadium, pdfgetx3, ...). A reduced pattern is a 1D intensity
against 2θ that says what was measured *and which corrections were already
applied*. Backends read `applied/*` and skip anything already done, so no
correction is applied twice.

The Python reference implementation is
`i15_1_processing_configuration.reduced_pattern` (`read`, `write`, and
`from_eiger_correction` for eiger-correction's current files).

## Layout

HDF5 / NeXus. One pattern per `NXentry`; a multi-point scan (e.g. a
temperature series) is several entries in one file. Every dimensioned value
has a `units` attribute.

```
/<label>                                NXentry    @default = "pattern"
  definition         = "i15-1-reduced-pattern"
  contract_version   = "1.0"

  /pattern                              NXdata     @signal = "intensity", @axes = ["two_theta"]
    two_theta    float64 [n]   @units = "deg"          bin centres
    q            float64 [n]   @units = "1/angstrom"   derived from two_theta and the wavelength
    intensity    float64 [n]                           NaN where there is no data
    sigma        float64 [n]                           NaN where there is no data

  /instrument/beam                      NXbeam
    wavelength   float64       @units = "angstrom"
    energy       float64       @units = "keV"

  /azimuth                              NXcollection
    phi_max      float64       @units = "deg"   half-width of the wedge about the vertical plane
    side         string        "up" | "down" | "both"

  /applied                              NXcollection   (what was already corrected)
    polarization_factor  float64   pyFAI f divided out; absent = no polarisation correction
    solid_angle          bool
    monitor              bool      normalised by the incident-beam monitor (I0)
    /detector_efficiency           absent = no sensor efficiency correction
      material           string    e.g. "CdTe"
      thickness          float64   @units = "mm"
      density            float64   @units = "g/cm**3"
      energy             float64   @units = "keV"   the energy the efficiency was evaluated at
      cross_section      string    "total" | "photo"  (which attenuation coefficient)

  /provenance                           NXcollection   strings: producer, versions, source scans, ...

  /data_point                           NXcollection   (optional, for multi-point scans)
    setpoint     float64       @units
    measured     float64       @units      e.g. the mean measured temperature
```

The root `@default` names the first entry.

### Angles

The lab frame is shared with g4diffsim's scoring shell: +z along the beam,
+y up, +x horizontal, beam polarised along +x. φ is the angle out of the
vertical (y–z) plane, so a wedge `phi_max = 22.5`, `side = "up"` is the
upward 45° wedge around vertical. A full ring is `phi_max = 90`,
`side = "both"`. Producers convert their own azimuth convention (e.g. pyFAI χ,
which depends on detector orientation) into these terms.

### What backends must do

- Not repeat anything listed in `applied/`.
- Treat a simulation the same way the data were treated. In particular,
  divide the simulation by the same polarisation factor, and weight its
  energies by R(E)/ε(E₀) using the `detector_efficiency` model, so that the
  ratio is exactly 1 at the beam energy (vaxadium plan §2.4).
- Average any simulation over the same wedge (`phi_max`, `side`).

## Versioning

`contract_version` is `MAJOR.MINOR`; minor versions only add fields. Readers
check `definition` and the major version.

## eiger-correction's current files

Until eiger-correction writes this format itself,
`from_eiger_correction(path)` reads its `pattern.h5` (one pattern) and
`patterns.h5` (one entry per processed data point; points skipped for lack of
beam have no entry):

| contract | from eiger-correction |
|---|---|
| `two_theta`, `intensity`, `sigma` | `entry/merged_2theta/{two_theta_deg, intensity, sigma}` |
| `wavelength` | `physical_corrections@wavelength_m` |
| `phi_max`, `side` | `calibration@azimuth_range_deg_json` (pyFAI χ): must be centred on ±90°; `null` (all azimuths) is the full ring |
| `polarization_factor` | `physical_corrections@polarization_factor` |
| `solid_angle` | `physical_corrections@absolute_solid_angle` |
| `monitor` | always true (eiger-correction normalises by I0) |
| `detector_efficiency` | `physical_corrections@{material, sensor_thickness_m, density_g_cm3, energy_kev}`, cross-section "total" (xraylib `CS_Total_CP`) |
| `setpoint`, `measured` | `data_point/{setpoint, measured_mean}` |
