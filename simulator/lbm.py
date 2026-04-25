from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .models import deform_aperture, front_position_um, generate_fracture


C = np.array(
    [
        [0, 0],
        [1, 0],
        [0, 1],
        [-1, 0],
        [0, -1],
        [1, 1],
        [-1, 1],
        [-1, -1],
        [1, -1],
    ],
    dtype=int,
)
W = np.array([4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36])
OPP = np.array([0, 3, 4, 1, 2, 7, 8, 5, 6])


def equilibrium(rho: np.ndarray, ux: np.ndarray, uy: np.ndarray) -> np.ndarray:
    rho = np.nan_to_num(rho, nan=1e-8, posinf=5.0, neginf=1e-8)
    rho = np.clip(rho, 1e-8, 5.0)
    ux = np.clip(np.nan_to_num(ux, nan=0.0, posinf=0.08, neginf=-0.08), -0.08, 0.08)
    uy = np.clip(np.nan_to_num(uy, nan=0.0, posinf=0.08, neginf=-0.08), -0.08, 0.08)
    usq = ux * ux + uy * uy
    feq = np.empty((9, *rho.shape), dtype=float)
    for i, (cx, cy) in enumerate(C):
        cu = cx * ux + cy * uy
        feq[i] = W[i] * rho * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * usq)
    return feq


def psi(rho: np.ndarray) -> np.ndarray:
    return 1.0 - np.exp(-np.maximum(rho, 0.0))


def interaction_force(rho_self: np.ndarray, rho_other: np.ndarray, solid: np.ndarray, g: float, wall_g: float) -> tuple[np.ndarray, np.ndarray]:
    ps = psi(rho_self)
    po = psi(rho_other)
    fx = np.zeros_like(rho_self)
    fy = np.zeros_like(rho_self)
    for i, (cx, cy) in enumerate(C[1:], start=1):
        shifted = np.roll(np.roll(po, cy, axis=0), cx, axis=1)
        shifted_solid = np.roll(np.roll(solid.astype(float), cy, axis=0), cx, axis=1)
        fx += -g * W[i] * ps * shifted * cx
        fy += -g * W[i] * ps * shifted * cy
        fx += -wall_g * W[i] * ps * shifted_solid * cx
        fy += -wall_g * W[i] * ps * shifted_solid * cy
    fx[solid] = 0.0
    fy[solid] = 0.0
    return np.clip(fx, -0.02, 0.02), np.clip(fy, -0.02, 0.02)


def stream(distribution: np.ndarray, solid: np.ndarray) -> np.ndarray:
    streamed = np.empty_like(distribution)
    for i, (cx, cy) in enumerate(C):
        streamed[i] = np.roll(np.roll(distribution[i], cy, axis=0), cx, axis=1)
    bounced = streamed.copy()
    for i in range(9):
        bounced[i, solid] = streamed[OPP[i], solid]
    return bounced


def run(params: dict[str, Any], out_dir: str | Path, steps: int | None = None) -> dict[str, Path]:
    out_path = Path(out_dir)
    frames_path = out_path / "frames"
    frames_path.mkdir(parents=True, exist_ok=True)
    fracture = generate_fracture(params)
    solid = fracture["solid"]
    ny, nx = solid.shape
    mode = params["flowControl"]["mode"]
    steps = int(steps or params["numerics"]["steps"])
    save_every = int(params["numerics"]["saveEvery"])
    omega = float(params["numerics"]["omega"])
    g = float(params["numerics"]["shanChenG"])
    pressure_gradient = float(params["numerics"]["pressureGradient"])
    wall_g = float(params["wettability"]["wallAdhesion"])
    frame_rate = float(params["flowControl"]["frameRateFps"])

    water = np.where(solid, 0.0, 0.05)
    oil = np.where(solid, 0.0, 1.0)
    inlet_width = max(4, nx // 18)
    if mode == "oilDriveWater":
        water[:, :] = np.where(solid, 0.0, 1.0)
        oil[:, :] = np.where(solid, 0.0, 0.05)
        oil[:, -inlet_width:] = np.where(solid[:, -inlet_width:], 0.0, 1.2)
    else:
        water[:, :inlet_width] = np.where(solid[:, :inlet_width], 0.0, 1.2)

    f_w = equilibrium(water, np.zeros((ny, nx)), np.zeros((ny, nx)))
    f_o = equilibrium(oil, np.zeros((ny, nx)), np.zeros((ny, nx)))
    metrics = []
    pngs: list[Path] = []

    for step in range(steps + 1):
        f_w = np.clip(np.nan_to_num(f_w, nan=0.0, posinf=5.0, neginf=0.0), 0.0, 5.0)
        f_o = np.clip(np.nan_to_num(f_o, nan=0.0, posinf=5.0, neginf=0.0), 0.0, 5.0)
        rho_w = np.clip(f_w.sum(axis=0), 1e-8, 5.0)
        rho_o = np.clip(f_o.sum(axis=0), 1e-8, 5.0)
        rho_total = np.maximum(rho_w + rho_o, 1e-8)
        ux = np.clip(sum(C[i, 0] * (f_w[i] + f_o[i]) for i in range(9)) / rho_total, -0.06, 0.06)
        uy = np.clip(sum(C[i, 1] * (f_w[i] + f_o[i]) for i in range(9)) / rho_total, -0.06, 0.06)

        fx_w, fy_w = interaction_force(rho_w, rho_o, solid, g, wall_g)
        fx_o, fy_o = interaction_force(rho_o, rho_w, solid, g, -wall_g)
        drive = pressure_gradient + float(params["flowControl"]["flowRateUlMin"]) * 2e-6
        if mode == "oilDriveWater":
            drive *= -1
        if mode == "pressurizedDeformation":
            drive += float(params["flowControl"]["backPressurePsi"]) * 2e-6
        ux_w = ux + (fx_w + drive) / rho_total
        uy_w = uy + fy_w / rho_total
        ux_o = ux + fx_o / rho_total
        uy_o = uy + fy_o / rho_total

        f_w += -omega * (f_w - equilibrium(rho_w, ux_w, uy_w))
        f_o += -omega * (f_o - equilibrium(rho_o, ux_o, uy_o))
        f_w = stream(f_w, solid)
        f_o = stream(f_o, solid)
        f_w = np.clip(np.nan_to_num(f_w, nan=0.0, posinf=5.0, neginf=0.0), 0.0, 5.0)
        f_o = np.clip(np.nan_to_num(f_o, nan=0.0, posinf=5.0, neginf=0.0), 0.0, 5.0)

        if mode == "oilDriveWater":
            f_o[:, :, -inlet_width:] = equilibrium(
                np.where(solid[:, -inlet_width:], 0.0, 1.2),
                np.full((ny, inlet_width), -0.02),
                np.zeros((ny, inlet_width)),
            )
            f_w[:, :, -inlet_width:] = equilibrium(
                np.where(solid[:, -inlet_width:], 0.0, 0.05),
                np.zeros((ny, inlet_width)),
                np.zeros((ny, inlet_width)),
            )
        else:
            f_w[:, :, :inlet_width] = equilibrium(
                np.where(solid[:, :inlet_width], 0.0, 1.2),
                np.full((ny, inlet_width), 0.02),
                np.zeros((ny, inlet_width)),
            )
            f_o[:, :, :inlet_width] = equilibrium(
                np.where(solid[:, :inlet_width], 0.0, 0.05),
                np.zeros((ny, inlet_width)),
                np.zeros((ny, inlet_width)),
            )

        if step % save_every == 0 or step == steps:
            rho_w = np.maximum(f_w.sum(axis=0), 0.0)
            rho_o = np.maximum(f_o.sum(axis=0), 0.0)
            water_fraction = rho_w / np.maximum(rho_w + rho_o, 1e-8)
            pressure_psi = float(params["flowControl"]["backPressurePsi"]) if mode == "pressurizedDeformation" else 0.0
            aperture = deform_aperture(fracture["aperture_um"], pressure_psi, params)
            front_um = front_position_um(water_fraction, solid, float(params["geometry"]["fractureLengthUm"]))
            metrics.append(
                {
                    "step": step,
                    "time_s": step / frame_rate,
                    "front_um": front_um,
                    "water_saturation": float(water_fraction[~solid].mean()),
                    "mean_aperture_um": float(aperture.mean()),
                    "pressure_psi": pressure_psi,
                }
            )
            png_path = frames_path / f"frame_{step:05d}.png"
            render_frame(water_fraction, solid, aperture, png_path)
            pngs.append(png_path)

    csv_path = out_path / "metrics.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(metrics[0].keys()))
        writer.writeheader()
        writer.writerows(metrics)

    gif_path = out_path / "simulation.gif"
    images = [Image.open(path).convert("P") for path in pngs]
    images[0].save(gif_path, save_all=True, append_images=images[1:], duration=140, loop=0)
    return {"metrics": csv_path, "gif": gif_path, "frames": frames_path}


def render_frame(water_fraction: np.ndarray, solid: np.ndarray, aperture_um: np.ndarray, path: Path) -> None:
    ny, nx = water_fraction.shape
    scale = 4
    rgb = np.zeros((ny, nx, 3), dtype=np.uint8)
    oil = np.array([232, 170, 71], dtype=np.uint8)
    water = np.array([204, 54, 64], dtype=np.uint8)
    shale = np.array([112, 103, 91], dtype=np.uint8)
    heat = np.interp(aperture_um, [aperture_um.min(), aperture_um.max() + 1e-8], [0, 1])
    heat_map = np.tile(heat, (ny, 1))
    frac = water_fraction[..., None]
    rgb[:] = (oil * (1 - frac) + water * frac).astype(np.uint8)
    rgb[..., 2] = np.clip(rgb[..., 2] + heat_map * 70, 0, 255)
    rgb[solid] = shale
    image = Image.fromarray(rgb).resize((nx * scale, ny * scale), Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, image.width - 1, image.height - 1), outline=(30, 42, 49), width=2)
    draw.text((8, 8), "water red / oil amber / aperture blue", fill=(255, 255, 255))
    image.save(path)
