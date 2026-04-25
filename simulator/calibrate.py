from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize, minimize_scalar

from .models import load_params, paper_preview_series, washburn_velocity_um_s


def calibration_rows(params: dict[str, Any]) -> list[dict[str, float]]:
    return params["paperCalibration"]["spontaneousImbibition"]


def predict_rows(params: dict[str, Any], sigma_mn_m: float, angle_bias_deg: float = 0.0) -> np.ndarray:
    geometry = params["geometry"]
    fluids = params["fluids"]
    flow = params["flowControl"]
    return np.array(
        [
            washburn_velocity_um_s(
                row["contactAngleDeg"] + angle_bias_deg,
                geometry["meanApertureUm"],
                sigma_mn_m,
                fluids["waterViscosityCp"],
                flow["sectionLengthUm"],
            )
            for row in calibration_rows(params)
        ],
        dtype=float,
    )


def observed(params: dict[str, Any]) -> np.ndarray:
    return np.array([row["velocityUmS"] for row in calibration_rows(params)], dtype=float)


def fit_effective_sigma(params: dict[str, Any]) -> dict[str, float]:
    y = observed(params)

    def objective(log_sigma: float) -> float:
        sigma = 10**log_sigma
        pred = predict_rows(params, sigma)
        return float(np.mean((pred - y) ** 2))

    result = minimize_scalar(objective, bounds=(-6.0, -1.0), method="bounded")
    sigma = 10 ** float(result.x)
    pred = predict_rows(params, sigma)
    return metrics(y, pred) | {"effectiveInterfacialTensionMnM": sigma}


def fit_sigma_and_angle_bias(params: dict[str, Any]) -> dict[str, float]:
    y = observed(params)

    def objective(values: np.ndarray) -> float:
        log_sigma, angle_bias = values
        sigma = 10**log_sigma
        pred = predict_rows(params, sigma, angle_bias)
        penalty = max(0.0, abs(angle_bias) - 15.0) ** 2 * 0.03
        return float(np.mean((pred - y) ** 2) + penalty)

    result = minimize(objective, x0=np.array([math.log10(params["fluids"]["interfacialTensionMnM"]), 0.0]), method="Nelder-Mead")
    log_sigma, angle_bias = result.x
    sigma = 10 ** float(log_sigma)
    pred = predict_rows(params, sigma, float(angle_bias))
    return metrics(y, pred) | {
        "effectiveInterfacialTensionMnM": sigma,
        "contactAngleBiasDeg": float(angle_bias),
    }


def metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    residual = pred - y
    rmse = float(np.sqrt(np.mean(residual**2)))
    mae = float(np.mean(np.abs(residual)))
    ss_res = float(np.sum(residual**2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot else 0.0
    return {"rmseUmS": rmse, "maeUmS": mae, "r2": float(r2)}


def write_report(params: dict[str, Any], out_dir: Path, apply_best: bool) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    sigma_fit = fit_effective_sigma(params)
    sigma_angle_fit = fit_sigma_and_angle_bias(params)
    best = sigma_angle_fit if sigma_angle_fit["rmseUmS"] < sigma_fit["rmseUmS"] else sigma_fit

    rows = []
    pred = predict_rows(
        params,
        best["effectiveInterfacialTensionMnM"],
        best.get("contactAngleBiasDeg", 0.0),
    )
    for row, predicted in zip(calibration_rows(params), pred):
        rows.append(
            {
                "contactAngleDeg": row["contactAngleDeg"],
                "velocityObservedUmS": row["velocityUmS"],
                "velocityPredictedUmS": float(predicted),
                "residualUmS": float(predicted - row["velocityUmS"]),
            }
        )

    report = {
        "fitPolicy": "Least-squares calibration against Khodadadi et al. 2020 Table 1 spontaneous imbibition velocities.",
        "warning": "This is a calibrated effective model, not a guarantee of engineering-grade prediction outside the calibration domain.",
        "sigmaOnlyFit": sigma_fit,
        "sigmaAndAngleBiasFit": sigma_angle_fit,
        "selectedFit": best,
        "rows": rows,
    }
    (out_dir / "calibration-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown(report, out_dir / "calibration-report.md")
    if apply_best:
        updated = json.loads(json.dumps(params))
        updated["fluids"]["interfacialTensionMnM"] = best["effectiveInterfacialTensionMnM"]
        if "contactAngleBiasDeg" in best:
            updated["wettability"]["calibratedContactAngleBiasDeg"] = best["contactAngleBiasDeg"]
        (out_dir / "calibrated-params.json").write_text(json.dumps(updated, indent=2), encoding="utf-8")
    return report


def write_markdown(report: dict[str, Any], path: Path) -> None:
    lines = [
        "# Calibration Report",
        "",
        report["fitPolicy"],
        "",
        f"Warning: {report['warning']}",
        "",
        "## Selected fit",
        "",
    ]
    for key, value in report["selectedFit"].items():
        lines.append(f"- `{key}`: {value:.6g}" if isinstance(value, float) else f"- `{key}`: {value}")
    lines.extend(["", "## Row residuals", "", "| theta deg | observed um/s | predicted um/s | residual um/s |", "|---:|---:|---:|---:|"])
    for row in report["rows"]:
        lines.append(
            f"| {row['contactAngleDeg']:.2f} | {row['velocityObservedUmS']:.2f} | "
            f"{row['velocityPredictedUmS']:.2f} | {row['residualUmS']:.2f} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate the simplified shale fracture flow model.")
    parser.add_argument("--params", default="config/default-params.json")
    parser.add_argument("--out", default="outputs/calibration")
    parser.add_argument("--apply-best", action="store_true")
    args = parser.parse_args()
    params = load_params(args.params)
    report = write_report(params, Path(args.out), apply_best=args.apply_best)
    selected = report["selectedFit"]
    print(
        "selected fit: "
        f"sigma={selected['effectiveInterfacialTensionMnM']:.6g} mN/m, "
        f"rmse={selected['rmseUmS']:.3f} um/s, "
        f"r2={selected['r2']:.3f}"
    )
    print(f"report: {Path(args.out) / 'calibration-report.md'}")


if __name__ == "__main__":
    main()
