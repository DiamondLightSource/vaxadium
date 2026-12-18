"""The counting response of a photon-counting pixel detector: R(E) v2.

v1 (:func:`vaxadium.physics.detector_efficiency`) counts a photon whenever it
is stopped in the sensor and its energy is above the threshold. In a
small-pixel, high-Z sensor that badly overestimates the counting of photons
not far above the threshold:

- **fluorescence escape**: after a K-shell photoabsorption the sensor's own K
  X-ray (Cd ~23, Te ~27 keV) often leaves the pixel, and what is left of the
  photon's energy may then fall below the threshold;
- **charge sharing**: the charge cloud spreads over neighbouring pixels, and a
  photon just above the threshold needs almost all of it in one pixel.

:class:`CountingModel` estimates R(E, α), the mean number of counts per photon
entering a pixel at incidence α, by Monte Carlo:

- transport through the sensor: photoabsorption, Compton scattering
  (Klein–Nishina, free electrons; the scattered photon is followed) and
  Rayleigh scattering (kept forward);
- K fluorescence of the sensor's elements (xraydb yields, jump ratios and
  lines), emitted isotropically and followed;
- a Gaussian charge cloud (``charge_cloud_um``, which also stands in for the
  electron ranges) over the pixel grid;
- a pixel counts once if its energy plus Gaussian noise
  (``threshold_noise_kev``) reaches the threshold.

The charge cloud size is the main unknown: it should be calibrated against
data. See https://github.com/DiamondLightSource/vaxadium/issues/43 and the
plan's open decision 4.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, Tuple

import numpy as np
import xraydb

ELECTRON_KEV = 510.99895
#: Energy grid of the tabulated cross-sections (keV)
_GRID_STEP = 0.02
#: Pixels beyond this distance from the entry pixel are folded back (a photon
#: rarely travels that far laterally; only the count matters, not where)
_HALF_WIDTH = 4096


@dataclass(frozen=True)
class CountingModel:
    """A photon-counting pixel sensor, for :meth:`response`"""

    material: str
    density: float  # g/cm³
    thickness_mm: float
    threshold_kev: float
    pixel_size_um: float = 75.0
    charge_cloud_um: float = 8.0  # Gaussian σ (see the detector schema)
    threshold_noise_kev: float = 1.0  # rms
    photons: int = 50_000
    seed: int = 1
    # for testing: everything but absorption switched off
    absorption_only: bool = field(default=False, compare=True)

    def response(self, energy_kev, cos_incidence: float = 1.0) -> np.ndarray:
        """R(E, α): mean counts per photon entering a pixel, at each energy
        (keV), from a tabulation on energy nodes (:meth:`table`)"""
        nodes, values = self.table(round(float(cos_incidence), 6))
        energy = np.asarray(energy_kev, dtype=float)
        result = np.interp(energy, nodes, values, left=0.0, right=values[-1])
        return result

    def table(self, cos_incidence: float, top_kev: float = None):
        """(energy nodes, R at each): 0.5 keV steps from just below the
        threshold (four noise widths) up to ``top_kev`` (default: twice the
        threshold, roughly the beam energy an EIGER is set for)"""
        top = 2 * self.threshold_kev if top_kev is None else top_kev
        return _table(self, float(cos_incidence), float(top))

    def ratio(self, beam_energy_kev: float, cos_incidence: float = 1.0):
        """E ↦ R(E, α)/R(E₀, α): how much more or less likely than an elastic
        photon a photon of energy E is to be counted. Exactly 1 at E₀; the
        absolute counting efficiency at E₀ is the data's normalisation."""
        cos_incidence = round(float(cos_incidence), 6)
        top = max(float(beam_energy_kev), 2 * self.threshold_kev)
        nodes, values = _table(self, cos_incidence, top)
        r0 = float(np.interp(beam_energy_kev, nodes, values))
        if r0 <= 0:
            raise ValueError(
                f"no photons at the beam energy {beam_energy_kev} keV are counted"
                f" with a {self.threshold_kev} keV threshold"
            )

        def ratio(energy_kev):
            e = np.asarray(energy_kev, dtype=float)
            return np.interp(e, nodes, values, left=0.0, right=values[-1]) / r0

        return ratio


@lru_cache(maxsize=64)
def _table(model: CountingModel, cos_incidence: float, top_kev: float):
    low = max(model.threshold_kev - 4 * model.threshold_noise_kev, 1.0)
    nodes = np.arange(low, top_kev, 0.5)
    nodes = np.append(nodes, top_kev)
    sensor = _Sensor.of(model.material, model.density, top_kev)
    values = np.array(
        [_counts_per_photon(model, sensor, e, cos_incidence) for e in nodes]
    )
    return nodes, values


class _Sensor:
    """Cross-sections (per µm) of the sensor material on a fine energy grid"""

    _cache: Dict[Tuple[str, float, float], "_Sensor"] = {}

    @classmethod
    def of(cls, material: str, density: float, top_kev: float) -> "_Sensor":
        key = (material, density, top_kev)
        if key not in cls._cache:
            cls._cache[key] = cls(material, density, top_kev)
        return cls._cache[key]

    def __init__(self, material: str, density: float, top_kev: float):
        counts = xraydb.chemparse(material)
        mass = {el: n * xraydb.atomic_mass(el) for el, n in counts.items()}
        total = sum(mass.values())
        self.elements = list(counts)
        self.energy = np.arange(1.0, top_kev + 1.0, _GRID_STEP)
        ev = self.energy * 1000
        per_um = density * 1e-4  # cm²/g → 1/cm → 1/µm
        photo, compton, rayleigh = [], [], []
        k_shell, self.fyield, self.lines = [], [], []
        for el in self.elements:
            w = mass[el] / total
            photo.append(w * xraydb.mu_elam(el, ev, kind="photo") * per_um)
            compton.append(w * xraydb.mu_elam(el, ev, kind="incoh") * per_um)
            rayleigh.append(w * xraydb.mu_elam(el, ev, kind="coh") * per_um)
            edge = xraydb.xray_edge(el, "K")
            # the K shell's share of photoabsorption above its edge
            k_shell.append(np.where(ev > edge.energy, 1 - 1 / edge.jump_ratio, 0.0))
            self.fyield.append(edge.fyield)
            lines = [
                (line.energy / 1000, line.intensity)
                for line in xraydb.xray_lines(el, "K").values()
                if line.intensity > 0
            ]
            energies = np.array([e for e, _ in lines])
            weights = np.array([i for _, i in lines])
            self.lines.append((energies, np.cumsum(weights) / weights.sum()))
        self.photo = np.array(photo)  # [element, energy]
        self.mu_photo = self.photo.sum(0)
        self.mu_compton = np.sum(compton, 0)
        self.mu_total = self.mu_photo + self.mu_compton + np.sum(rayleigh, 0)
        self.k_shell = np.array(k_shell)

    def index(self, e: np.ndarray) -> np.ndarray:
        i = np.rint((e - 1.0) / _GRID_STEP).astype(int)
        return np.clip(i, 0, self.energy.size - 1)


def _counts_per_photon(model: CountingModel, sensor: _Sensor, energy, cos_a):
    """Monte Carlo estimate of R at one energy and incidence"""
    rng = np.random.default_rng(model.seed)  # the same draws at every node
    n = model.photons
    pitch, thickness = model.pixel_size_um, model.thickness_mm * 1000
    sin_a = np.sqrt(max(0.0, 1 - cos_a * cos_a))
    photon = {
        "id": np.arange(n),
        "e": np.full(n, float(energy)),
        "x": rng.random(n) * pitch,
        "y": rng.random(n) * pitch,
        "z": np.zeros(n),
        "u": np.tile([sin_a, 0.0, cos_a], (n, 1)),
    }
    deposits = []  # (id, x, y, keV)
    while photon["id"].size:
        photon = _transport(photon, model, sensor, rng, deposits, thickness)
    if not deposits:
        return 0.0
    ids, x, y, e = (np.concatenate(a) for a in zip(*deposits))
    return _count(ids, x, y, e, model, rng) / n


def _transport(photon, model, sensor: _Sensor, rng, deposits, thickness):
    """Follow photons to their end; returns the fluorescence photons born"""
    born = {"id": [], "e": [], "x": [], "y": [], "z": [], "u": []}
    ids, e, x, y, z, u = (photon[k] for k in ("id", "e", "x", "y", "z", "u"))
    while ids.size:
        i = sensor.index(e)
        mu = sensor.mu_total[i]
        s = -np.log1p(-rng.random(ids.size)) / mu
        x, y, z = x + s * u[:, 0], y + s * u[:, 1], z + s * u[:, 2]
        inside = (z >= 0) & (z <= thickness)
        ids, e, x, y, z, u, i = (a[inside] for a in (ids, e, x, y, z, u, i))
        if not ids.size:
            break
        if model.absorption_only:
            deposits.append((ids, x, y, e))
            break
        r = rng.random(ids.size) * sensor.mu_total[i]
        photo = r < sensor.mu_photo[i]
        compton = ~photo & (r < sensor.mu_photo[i] + sensor.mu_compton[i])

        # photoabsorption, with K fluorescence of the sensor's elements
        if photo.any():
            ip, ep = i[photo], e[photo]
            pick = rng.random(ip.size) * sensor.mu_photo[ip]
            element = np.argmax(np.cumsum(sensor.photo[:, ip], 0) > pick, 0)
            k = rng.random(ip.size) < sensor.k_shell[element, ip]
            fluoresce = k & (rng.random(ip.size) < np.take(sensor.fyield, element))
            line = np.zeros(ip.size)
            for j, (energies, cumulative) in enumerate(sensor.lines):
                sel = fluoresce & (element == j)
                if sel.any():
                    which = np.searchsorted(cumulative, rng.random(sel.sum()))
                    line[sel] = energies[np.minimum(which, energies.size - 1)]
            xp, yp, zp = x[photo], y[photo], z[photo]
            deposits.append((ids[photo], xp, yp, ep - line))
            if fluoresce.any():
                m = int(fluoresce.sum())
                born["id"].append(ids[photo][fluoresce])
                born["e"].append(line[fluoresce])
                born["x"].append(xp[fluoresce])
                born["y"].append(yp[fluoresce])
                born["z"].append(zp[fluoresce])
                born["u"].append(_isotropic(rng, m))

        # Compton scattering: the electron's energy stays, the photon goes on
        if compton.any():
            ec = e[compton]
            scattered, cos_t = _klein_nishina(ec, rng)
            deposits.append((ids[compton], x[compton], y[compton], ec - scattered))
            e = e.copy()
            u = u.copy()
            e[compton] = scattered
            u[compton] = _rotate(u[compton], cos_t, 2 * np.pi * rng.random(ec.size))

        # Rayleigh: kept forward, nothing deposited
        alive = ~photo
        ids, e, x, y, z, u = (a[alive] for a in (ids, e, x, y, z, u))
    if not born["id"]:
        return {k: np.empty((0, 3)) if k == "u" else np.empty(0) for k in born}
    out = {k: np.concatenate(v) for k, v in born.items()}
    out["id"] = out["id"].astype(int)
    return out


def _isotropic(rng, n):
    cos_t = 2 * rng.random(n) - 1
    sin_t = np.sqrt(1 - cos_t**2)
    phi = 2 * np.pi * rng.random(n)
    return np.column_stack([sin_t * np.cos(phi), sin_t * np.sin(phi), cos_t])


def _klein_nishina(energy, rng):
    """(scattered energy, cos θ) for free electrons, by rejection"""
    k = energy / ELECTRON_KEV
    cos_t = np.empty(energy.size)
    todo = np.arange(energy.size)
    while todo.size:
        c = 2 * rng.random(todo.size) - 1
        ratio = 1 / (1 + k[todo] * (1 - c))
        f = ratio**2 * (ratio + 1 / ratio - (1 - c**2)) / 2
        ok = rng.random(todo.size) < f
        cos_t[todo[ok]] = c[ok]
        todo = todo[~ok]
    return energy / (1 + k * (1 - cos_t)), cos_t


def _rotate(u, cos_t, phi):
    """Directions u turned by polar angles acos(cos_t) and azimuths phi"""
    sin_t = np.sqrt(np.maximum(0.0, 1 - cos_t**2))
    cp, sp = np.cos(phi), np.sin(phi)
    ux, uy, uz = u[:, 0], u[:, 1], u[:, 2]
    d = np.sqrt(np.maximum(1e-12, 1 - uz**2))
    out = np.column_stack(
        [
            sin_t * (ux * uz * cp - uy * sp) / d + ux * cos_t,
            sin_t * (uy * uz * cp + ux * sp) / d + uy * cos_t,
            -sin_t * cp * d + uz * cos_t,
        ]
    )
    along = np.abs(uz) > 0.999999
    if along.any():
        sign = np.sign(uz[along])
        out[along] = np.column_stack(
            [
                sin_t[along] * cp[along],
                sin_t[along] * sp[along],
                cos_t[along] * sign,
            ]
        )
    return out


def _count(ids, x, y, e, model: CountingModel, rng) -> int:
    """Counts over all photons: charge shared over the 3 × 3 pixels around
    each deposit, summed per photon and pixel, plus noise, against the
    threshold"""
    keep = e > 0
    ids, x, y, e = ids[keep], x[keep], y[keep], e[keep]
    pitch, sigma = model.pixel_size_um, model.charge_cloud_um
    ix, iy = np.floor(x / pitch).astype(np.int64), np.floor(y / pitch).astype(np.int64)
    if sigma > 0 and not model.absorption_only:
        from scipy.special import erf

        scale = 1 / (sigma * np.sqrt(2))
        offsets = (-1, 0, 1)
        fx = [
            0.5
            * (
                erf(((ix + d + 1) * pitch - x) * scale)
                - erf(((ix + d) * pitch - x) * scale)
            )
            for d in offsets
        ]
        fy = [
            0.5
            * (
                erf(((iy + d + 1) * pitch - y) * scale)
                - erf(((iy + d) * pitch - y) * scale)
            )
            for d in offsets
        ]
        parts = [
            (ids, ix + dx, iy + dy, e * fx[a] * fy[b])
            for a, dx in enumerate(offsets)
            for b, dy in enumerate(offsets)
        ]
        ids, ix, iy, e = (np.concatenate(p) for p in zip(*parts))
    width = 2 * _HALF_WIDTH + 1
    ix = np.mod(ix + _HALF_WIDTH, width)
    iy = np.mod(iy + _HALF_WIDTH, width)
    key = (ids.astype(np.int64) * width + ix) * width + iy
    pixels, inverse = np.unique(key, return_inverse=True)
    energy = np.bincount(inverse, weights=e, minlength=pixels.size)
    if model.threshold_noise_kev > 0 and not model.absorption_only:
        energy = energy + rng.normal(0.0, model.threshold_noise_kev, pixels.size)
    return int(np.count_nonzero(energy >= model.threshold_kev))
