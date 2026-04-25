from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .models import load_params, washburn_velocity_um_s


COLUMN_ALIASES = {
    "sampleId": ["sampleId", "sample_id", "id"],
    "contactAngleDeg": ["contactAngleDeg", "contact_angle_deg", "theta_deg", "theta"],
    "velocityUmS": ["velocityUmS", "velocity_um_s", "velocity", "front_velocity_um_s"],
    "apertureUm": ["apertureUm", "aperture_um", "mean_aperture_um"],
    "pressurePsi": ["pressurePsi", "pressure_psi", "backPressurePsi", "back_pressure_psi"],
    "flowRateUlMin": ["flowRateUlMin", "flow_rate_ul_min", "flowrate_ul_min"],
    "note": ["note", "notes", "comment"],
}


def load_engineering_data(path: str | Path) -> pd.DataFrame:
    source = Path(path)
    if source.suffix.lower() == ".json":
        payload = json.loads(source.read_text(encoding="utf-8"))
        rows = payload if isinstance(payload, list) else payload.get("rows", [])
        data = pd.DataFrame(rows)
    else:
        data = pd.read_csv(source)
    return normalize_columns(data)


def normalize_columns(data: pd.DataFrame) -> pd.DataFrame:
    output = pd.DataFrame()
    for canonical, aliases in COLUMN_ALIASES.items():
        match = next((name for name in aliases if name in data.columns), None)
        if match is None:
            output[canonical] = pd.NA
        else:
            output[canonical] = data[match]
    for column in ["contactAngleDeg", "velocityUmS", "apertureUm", "pressurePsi", "flowRateUlMin"]:
        output[column] = pd.to_numeric(output[column], errors="coerce")
    output["sampleId"] = output["sampleId"].fillna("").astype(str)
    output["note"] = output["note"].fillna("").astype(str)
    return output


def build_report(data: pd.DataFrame, params: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    usable = data.dropna(subset=["contactAngleDeg", "velocityUmS"]).copy()
    usable["predictedVelocityUmS"] = usable["contactAngleDeg"].apply(
        lambda theta: washburn_velocity_um_s(
            float(theta) + float(params["wettability"].get("calibratedContactAngleBiasDeg", 0.0)),
            float(params["geometry"]["meanApertureUm"]),
            float(params["fluids"]["interfacialTensionMnM"]),
            float(params["fluids"]["waterViscosityCp"]),
            float(params["flowControl"]["sectionLengthUm"]),
        )
    )
    usable["residualUmS"] = usable["predictedVelocityUmS"] - usable["velocityUmS"]
    residual = usable["residualUmS"]
    rmse = float(math.sqrt((residual**2).mean())) if len(residual) else float("nan")
    mae = float(residual.abs().mean()) if len(residual) else float("nan")
    summary = {
        "rowCount": int(len(data)),
        "usableRows": int(len(usable)),
        "rmseUmS": rmse,
        "maeUmS": mae,
        "meanVelocityUmS": safe_float(usable["velocityUmS"].mean()),
        "meanApertureUm": safe_float(data["apertureUm"].mean()),
        "meanPressurePsi": safe_float(data["pressurePsi"].mean()),
        "recommendations": recommendations(data, usable, mae),
    }
    return usable, summary


def recommendations(raw: pd.DataFrame, usable: pd.DataFrame, mae: float) -> list[str]:
    items: list[str] = []
    if usable.empty:
        return ["No usable rows. Provide contactAngleDeg and velocityUmS columns first."]
    if mae > 3:
        items.append("Residuals are high. Recalibrate effective interfacial tension/contact-angle bias with this engineering dataset.")
    else:
        items.append("Residuals are moderate for the current calibrated fast model; use this dataset for trend comparison.")
    if raw["apertureUm"].isna().all():
        items.append("Add apertureUm to support fracture conductivity and deformation analysis.")
    if raw["pressurePsi"].isna().all():
        items.append("Add pressurePsi/backPressurePsi to calibrate pressure-aperture coupling.")
    if raw["flowRateUlMin"].isna().all():
        items.append("Add flowRateUlMin for forced displacement mode comparison.")
    return items


def safe_float(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except TypeError:
        return None


def write_outputs(usable: pd.DataFrame, summary: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    usable.to_csv(out_dir / "engineering-report-data.csv", index=False)
    (out_dir / "engineering-report.json").write_text(
        json.dumps({"summary": summary, "rows": usable.to_dict(orient="records")}, indent=2),
        encoding="utf-8",
    )
    write_markdown(usable, summary, out_dir / "engineering-report.md")
    if not usable.empty:
        plot_scatter(usable, out_dir / "observed-vs-predicted.png")
        plot_residuals(usable, out_dir / "residual-bars.png")
        plot_parameter_summary(usable, out_dir / "parameter-summary.png")


def write_markdown(usable: pd.DataFrame, summary: dict[str, Any], path: Path) -> None:
    lines = [
        "# Engineering Data Interpretation Report",
        "",
        "This report compares uploaded engineering measurements against the current calibrated fast model.",
        "",
        "## Summary",
        "",
        f"- Rows: `{summary['rowCount']}`",
        f"- Usable rows: `{summary['usableRows']}`",
        f"- RMSE: `{summary['rmseUmS']:.3f} um/s`" if math.isfinite(summary["rmseUmS"]) else "- RMSE: `n/a`",
        f"- MAE: `{summary['maeUmS']:.3f} um/s`" if math.isfinite(summary["maeUmS"]) else "- MAE: `n/a`",
        f"- Mean velocity: `{summary['meanVelocityUmS']}`",
        f"- Mean aperture: `{summary['meanApertureUm']}`",
        f"- Mean pressure: `{summary['meanPressurePsi']}`",
        "",
        "## Recommendations",
        "",
    ]
    lines.extend(f"- {item}" for item in summary["recommendations"])
    lines.extend(["", "## Row Residuals", "", "| sample | theta deg | observed um/s | predicted um/s | residual um/s |", "|---|---:|---:|---:|---:|"])
    for index, row in usable.iterrows():
        sample = row["sampleId"] or str(index)
        lines.append(
            f"| {sample} | {row['contactAngleDeg']:.2f} | {row['velocityUmS']:.2f} | "
            f"{row['predictedVelocityUmS']:.2f} | {row['residualUmS']:.2f} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_scatter(data: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 4.2), dpi=150)
    ax.scatter(data["velocityUmS"], data["predictedVelocityUmS"], color="#cc3640", edgecolor="white", linewidth=0.8)
    limit = max(data["velocityUmS"].max(), data["predictedVelocityUmS"].max()) * 1.1
    ax.plot([0, limit], [0, limit], color="#147b7e", linewidth=2, alpha=0.7)
    ax.set_xlabel("Observed velocity (um/s)")
    ax.set_ylabel("Predicted velocity (um/s)")
    ax.set_title("Observed vs predicted velocity")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_residuals(data: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.0, 4.0), dpi=150)
    labels = data["sampleId"].where(data["sampleId"].astype(bool), data.index.astype(str))
    colors = ["#cc3640" if value >= 0 else "#2977b8" for value in data["residualUmS"]]
    ax.bar(labels, data["residualUmS"], color=colors)
    ax.axhline(0, color="#18252d", linewidth=1)
    ax.set_xlabel("Sample")
    ax.set_ylabel("Residual (um/s)")
    ax.set_title("Velocity residuals")
    ax.tick_params(axis="x", rotation=35)
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_parameter_summary(data: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 4.0), dpi=150)
    means = data[["contactAngleDeg", "velocityUmS", "apertureUm", "pressurePsi"]].mean(numeric_only=True)
    means = means.dropna()
    ax.bar(means.index, means.values, color=["#147b7e", "#cc3640", "#2977b8", "#e8aa47"][: len(means)])
    ax.set_title("Engineering dataset mean values")
    ax.set_ylabel("Mean value")
    ax.tick_params(axis="x", rotation=20)
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate engineering data interpretation report and charts.")
    parser.add_argument("--data", required=True, help="CSV or JSON engineering measurements.")
    parser.add_argument("--params", default="config/default-params.json", help="Parameter JSON.")
    parser.add_argument("--out", default="outputs/engineering-report", help="Output directory.")
    args = parser.parse_args()
    params = load_params(args.params)
    raw = load_engineering_data(args.data)
    usable, summary = build_report(raw, params)
    write_outputs(usable, summary, Path(args.out))
    print(f"report: {Path(args.out) / 'engineering-report.md'}")
    print(f"charts: {Path(args.out)}")


if __name__ == "__main__":
    main()
