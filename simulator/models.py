from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np


def load_params(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def washburn_velocity_um_s(
    contact_angle_deg: float,
    aperture_um: float,
    sigma_mn_m: float,
    water_viscosity_cp: float,
    section_length_um: float,
) -> float:
    """Simplified paper preview: v = r sigma cos(theta) / (4 mu l)."""
    radius_m = aperture_um * 0.5e-6
    sigma_n_m = sigma_mn_m * 1e-3
    mu_pa_s = water_viscosity_cp * 1e-3
    length_m = section_length_um * 1e-6
    cos_theta = max(0.0, math.cos(math.radians(contact_angle_deg)))
    return radius_m * sigma_n_m * cos_theta / (4.0 * mu_pa_s * length_m) * 1e6


def paper_preview_series(params: dict[str, Any]) -> list[dict[str, float]]:
    geometry = params["geometry"]
    fluids = params["fluids"]
    flow = params["flowControl"]
    angle_bias = float(params["wettability"].get("calibratedContactAngleBiasDeg", 0.0))
    rows = []
    for row in params["paperCalibration"]["spontaneousImbibition"]:
        predicted = washburn_velocity_um_s(
            row["contactAngleDeg"] + angle_bias,
            geometry["meanApertureUm"],
            fluids["interfacialTensionMnM"],
            fluids["waterViscosityCp"],
            flow["sectionLengthUm"],
        )
        rows.append({**row, "predictedUmS": predicted})
    return rows


def smooth_noise(size: int, seed: int, passes: int = 5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    data = rng.normal(0.0, 1.0, size)
    kernel = np.array([0.08, 0.2, 0.44, 0.2, 0.08])
    for _ in range(passes):
        data = np.convolve(np.pad(data, (2, 2), mode="edge"), kernel, mode="valid")
    data -= data.mean()
    peak = np.max(np.abs(data))
    return data / peak if peak else data


def generate_fracture(params: dict[str, Any]) -> dict[str, np.ndarray]:
    geometry = params["geometry"]
    wettability = params["wettability"]
    nx = int(geometry["gridNx"])
    ny = int(geometry["gridNy"])
    seed = int(geometry.get("seed", 42))
    x = np.linspace(0.0, 1.0, nx)
    rough = smooth_noise(nx, seed) * float(geometry["roughnessAmplitudeUm"])
    aperture = float(geometry["meanApertureUm"]) + rough
    aperture = np.clip(aperture, float(geometry["apertureMinUm"]), float(geometry["apertureMaxUm"]))

    aperture_px = np.interp(aperture, [float(geometry["apertureMinUm"]), float(geometry["apertureMaxUm"])], [18, ny - 18])
    center = ny / 2 + smooth_noise(nx, seed + 17, passes=7) * 2.5
    top = np.maximum(3, np.floor(center - aperture_px / 2)).astype(int)
    bottom = np.minimum(ny - 4, np.ceil(center + aperture_px / 2)).astype(int)
    bottom = np.maximum(bottom, top + 4)

    solid = np.ones((ny, nx), dtype=bool)
    for i in range(nx):
        solid[top[i] : bottom[i] + 1, i] = False

    angle_noise = smooth_noise(nx, seed + 101, passes=4) * float(wettability["contactAngleStdDeg"])
    patch_noise = smooth_noise(nx, seed + 503, passes=2)
    patches = patch_noise > np.quantile(patch_noise, 1.0 - float(wettability["mineralPatchFraction"]))
    contact_angle = np.clip(
        float(wettability["meanContactAngleDeg"]) + angle_noise + patches * 22.0,
        float(wettability["minContactAngleDeg"]),
        float(wettability["maxContactAngleDeg"]),
    )
    return {
        "x": x,
        "top": top,
        "bottom": bottom,
        "solid": solid,
        "aperture_um": aperture,
        "contact_angle_deg": contact_angle,
        "patches": patches,
    }


def deform_aperture(aperture_um: np.ndarray, pressure_psi: float, params: dict[str, Any]) -> np.ndarray:
    deformation = params["deformation"]
    if not deformation.get("enabled", True):
        return aperture_um.copy()
    delta = float(deformation["complianceUmPerPsi"]) * max(0.0, pressure_psi - float(deformation["externalPressurePsi"]))
    return np.clip(
        aperture_um + delta,
        float(deformation["minApertureUm"]),
        float(deformation["maxApertureUm"]),
    )


def front_position_um(water: np.ndarray, solid: np.ndarray, fracture_length_um: float) -> float:
    mobile = ~solid
    water_presence = np.where(mobile, water, 0.0).sum(axis=0)
    pore_count = mobile.sum(axis=0)
    fraction = np.divide(water_presence, np.maximum(pore_count, 1), where=pore_count > 0)
    active = np.flatnonzero(fraction > 0.5)
    if active.size == 0:
        return 0.0
    return float(active.max() / max(1, water.shape[1] - 1) * fracture_length_um)
