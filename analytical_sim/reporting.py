"""Structured reporting, CSV/JSON export, config snapshots, and matplotlib visualisations."""

from __future__ import annotations

import csv
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
import yaml

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analytical_sim.config import ExperimentConfig
from analytical_sim.experiments import RunResult


def create_experiment_dir(base_results_dir: str | Path, experiment_name: str) -> Path:
    """Create a timestamped experiment results directory with standard subfolders."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in experiment_name)
    exp_dir = Path(base_results_dir) / f"{ts}_{safe_name}"
    (exp_dir / "plots").mkdir(parents=True, exist_ok=True)
    (exp_dir / "logs").mkdir(parents=True, exist_ok=True)
    return exp_dir


def save_config_snapshot(config: ExperimentConfig, exp_dir: Path) -> Path:
    """Save the exact validated configuration used for reproducibility."""
    out = exp_dir / "config_snapshot.yaml"
    with out.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(config.to_dict(), fh, sort_keys=False)
    return out


def save_json(data: Any, path: Path) -> Path:
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)
    return path


def save_metrics_csv(rows: Sequence[Dict[str, Any]], path: Path) -> Path:
    if not rows:
        return path
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return path


def generate_comparison_plots(results: Dict[str, RunResult], plots_dir: Path) -> List[Path]:
    """Generate publication-clean comparison charts for coverage, latency, staleness, and actuator burden."""
    codes = sorted(results.keys())
    if not codes:
        return []
    colors = {"A": "#64748b", "B": "#0f766e", "C": "#2563eb", "D": "#d97706"}
    bar_colors = [colors.get(c, "#475569") for c in codes]
    created: List[Path] = []

    # 1. Coverage & Detection Separation
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=140)
    x = np.arange(len(codes))
    w = 0.25
    sim_cov = [results[c].metrics.simultaneous_spatial_coverage_frac * 100.0 for c in codes]
    cum_cov = [results[c].metrics.cumulative_angular_coverage_frac * 100.0 for c in codes]
    tmp_cov = [results[c].metrics.temporal_observation_coverage_frac * 100.0 for c in codes]

    axes[0].bar(x - w, sim_cov, width=w, label="Simultaneous Spatial", color="#0f766e")
    axes[0].bar(x, cum_cov, width=w, label="Cumulative Angular", color="#2563eb")
    axes[0].bar(x + w, tmp_cov, width=w, label="Temporal Observation", color="#d97706")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"Arch {c}" for c in codes])
    axes[0].set_ylabel("Coverage (%)")
    axes[0].set_ylim(0, 112)
    axes[0].set_title("Spatial vs. Temporal Coverage")
    axes[0].legend(frameon=False, fontsize=8)
    axes[0].grid(axis="y", alpha=0.3)

    cond_det = [results[c].metrics.conditional_detection_rate * 100.0 for c in codes]
    overall_det = [results[c].metrics.overall_detection_rate * 100.0 for c in codes]
    spatial_abs = [results[c].metrics.spatial_absence_rate * 100.0 for c in codes]
    axes[1].bar(x - w, cond_det, width=w, label="Conditional Pd (in FOV)", color="#16a34a")
    axes[1].bar(x, overall_det, width=w, label="Overall Detection Rate", color="#2563eb")
    axes[1].bar(x + w, spatial_abs, width=w, label="Spatial Absence Rate", color="#dc2626")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([f"Arch {c}" for c in codes])
    axes[1].set_ylabel("Percentage of Target Steps (%)")
    axes[1].set_ylim(0, 112)
    axes[1].set_title("Detection Performance vs. Spatial Absence")
    axes[1].legend(frameon=False, fontsize=8)
    axes[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    p1 = plots_dir / "coverage_and_detection.png"
    fig.savefig(p1)
    plt.close(fig)
    created.append(p1)

    # 2. Latency & Sector Staleness
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=140)
    mean_lat = [results[c].metrics.mean_first_detection_latency_s or 0.0 for c in codes]
    max_stale = [results[c].metrics.max_sector_staleness_s for c in codes]
    mean_stale = [results[c].metrics.mean_sector_staleness_s for c in codes]

    axes[0].bar(x, mean_lat, color=bar_colors)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"Arch {c}" for c in codes])
    axes[0].set_ylabel("Seconds (s)")
    axes[0].set_title("Mean First-Detection Latency (Detected Vessels)")
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(x - 0.18, mean_stale, width=0.35, label="Mean Sector Staleness", color="#3b82f6")
    axes[1].bar(x + 0.18, max_stale, width=0.35, label="Max Sector Staleness", color="#ef4444")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([f"Arch {c}" for c in codes])
    axes[1].set_ylabel("Seconds (s)")
    axes[1].set_title("Sector Revisit Staleness")
    axes[1].legend(frameon=False, fontsize=8)
    axes[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    p2 = plots_dir / "latency_and_staleness.png"
    fig.savefig(p2)
    plt.close(fig)
    created.append(p2)

    # 3. Actuator Mechanical Burden
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=140)
    travel = [results[c].metrics.actuator_total_travel_deg for c in codes]
    energy = [results[c].metrics.actuator_total_energy_j for c in codes]
    reversals = [results[c].metrics.actuator_reversal_count for c in codes]

    axes[0].bar(x, travel, color=bar_colors)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"Arch {c}" for c in codes])
    axes[0].set_ylabel("Total Angular Travel (deg)")
    axes[0].set_title("Actuator Cumulative Travel")
    axes[0].grid(axis="y", alpha=0.3)

    ax_e = axes[1]
    ax_e.bar(x - 0.18, energy, width=0.35, label="Electrical Energy (J)", color="#0284c7")
    ax_e.set_xticks(x)
    ax_e.set_xticklabels([f"Arch {c}" for c in codes])
    ax_e.set_ylabel("Energy (J)")
    ax_e.set_title("Actuator Energy & Reversals")
    ax_e.grid(axis="y", alpha=0.3)

    ax_r = ax_e.twinx()
    ax_r.bar(x + 0.18, reversals, width=0.35, label="Reversal Count", color="#f97316", alpha=0.85)
    ax_r.set_ylabel("Reversals (count)")

    fig.tight_layout()
    p3 = plots_dir / "actuator_performance.png"
    fig.savefig(p3)
    plt.close(fig)
    created.append(p3)

    return created


def generate_sensitivity_plot(rows: Sequence[Dict[str, Any]], parameter: str, plots_dir: Path) -> Optional[Path]:
    """Plot sensitivity sweep of temporal coverage and max staleness across architectures."""
    if not rows:
        return None
    archs = sorted({r["architecture_code"] for r in rows})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=140)
    for code in archs:
        sub = sorted([r for r in rows if r["architecture_code"] == code], key=lambda r: float(r["sweep_value"]))
        xs = [float(r["sweep_value"]) for r in sub]
        ys_cov = [float(r["temporal_observation_coverage_frac"]) * 100.0 for r in sub]
        ys_stale = [float(r["max_sector_staleness_s"]) for r in sub]
        axes[0].plot(xs, ys_cov, marker="o", label=f"Arch {code}")
        axes[1].plot(xs, ys_stale, marker="s", label=f"Arch {code}")

    axes[0].set_xlabel(parameter)
    axes[0].set_ylabel("Temporal Observation Coverage (%)")
    axes[0].set_title(f"Coverage vs. {parameter}")
    axes[0].legend(frameon=False)
    axes[0].grid(alpha=0.3)

    axes[1].set_xlabel(parameter)
    axes[1].set_ylabel("Max Sector Staleness (s)")
    axes[1].set_title(f"Max Staleness vs. {parameter}")
    axes[1].legend(frameon=False)
    axes[1].grid(alpha=0.3)

    fig.tight_layout()
    out = plots_dir / f"sensitivity_{parameter}.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def write_markdown_report(
    config: ExperimentConfig,
    results: Dict[str, RunResult],
    exp_dir: Path,
    monte_carlo: Optional[Dict[str, Any]] = None,
) -> Path:
    """Write a readable Markdown summary report with strictly simulated observed values."""
    lines: List[str] = [
        f"# Maritime Scanning Experiment Report — `{config.scenario.name}`",
        "",
        "> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**",
        "> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).",
        "> They are not experimentally validated hardware measurements.",
        "",
        "## Run Configuration",
        f"- **Scenario**: `{config.scenario.name}` — {config.scenario.description}",
        f"- **Duration / Timestep**: `{config.simulation.duration_s} s` / `{config.simulation.dt_s} s`",
        f"- **Master Seed**: `{config.simulation.seed}`",
        f"- **Sensor FOV / Max Range / Base Pd**: `{config.sensor.horizontal_fov_deg} deg` / `{config.sensor.max_range_m} m` / `{config.sensor.base_detection_prob}`",
        f"- **Actuator Profile**: `{config.actuator.name}` (v_max={config.actuator.max_velocity_deg_s} deg/s, a_max={config.actuator.max_acceleration_deg_s2} deg/s^2)",
        "",
        "## Single-Seed Architecture Comparison",
        "",
        "| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for code in sorted(results.keys()):
        m = results[code].metrics
        lat_str = f"{m.mean_first_detection_latency_s:.2f}" if m.mean_first_detection_latency_s is not None else "N/A"
        lines.append(
            f"| {code} | {m.simultaneous_spatial_coverage_frac*100:.1f} | "
            f"{m.cumulative_angular_coverage_frac*100:.1f} | "
            f"{m.temporal_observation_coverage_frac*100:.1f} | "
            f"{m.spatial_absence_rate*100:.1f} | "
            f"{m.conditional_detection_rate*100:.1f} | "
            f"{m.vessels_detected_count}/{m.num_vessels} | {lat_str} | "
            f"{m.max_sector_staleness_s:.2f} | {m.actuator_total_travel_deg:.1f} | "
            f"{m.actuator_reversal_count} | {m.actuator_total_energy_j:.1f} |"
        )

    if monte_carlo is not None:
        n_runs = monte_carlo["metadata"]["n_runs"]
        lines.extend([
            "",
            f"## Monte Carlo Summary (n={n_runs} Paired Trials)",
            "",
            "| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |",
            "| --- | ---: | ---: | ---: | ---: |",
        ])
        for code in sorted(monte_carlo["summary"].keys()):
            s = monte_carlo["summary"][code]
            tc = s["temporal_observation_coverage_frac"]
            ml = s["mean_first_detection_latency_s"]
            ms = s["max_sector_staleness_s"]
            en = s["actuator_total_energy_j"]
            ml_str = f"{ml['mean']:.2f} +/- {ml['std']:.2f}" if ml["mean"] is not None else "N/A"
            lines.append(
                f"| {code} | {tc['mean']*100:.2f}% +/- {tc['std']*100:.2f}% | "
                f"{ml_str} | {ms['mean']:.2f} +/- {ms['std']:.2f} | "
                f"{en['mean']:.1f} +/- {en['std']:.1f} |"
            )

        paired = monte_carlo.get("paired_tests_D_vs_C", {})
        if paired:
            lines.extend([
                "",
                "### Paired Two-Sided t-Test: Architecture D minus Architecture C",
                "",
                "| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |",
                "| --- | ---: | ---: | ---: | ---: |",
            ])
            for k, v in paired.items():
                lines.append(
                    f"| `{k}` | {v['n_pairs']} | {v['mean_diff_D_minus_C']:.4f} | "
                    f"{v['t_statistic']:.3f} | {v['p_value_two_sided']:.4g} |"
                )

    out = exp_dir / "experiment_report.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def export_experiment_bundle(
    config: ExperimentConfig,
    results: Dict[str, RunResult],
    base_results_dir: str | Path,
    experiment_name: str,
    monte_carlo: Optional[Dict[str, Any]] = None,
    generate_plots: bool = True,
) -> Path:
    """Write full reproducible output bundle (config, CSV, JSON, logs, report, plots)."""
    exp_dir = create_experiment_dir(base_results_dir, experiment_name)
    save_config_snapshot(config, exp_dir)

    rows = [results[c].metrics.to_dict() for c in sorted(results.keys())]
    save_metrics_csv(rows, exp_dir / "architecture_comparison.csv")
    save_json(
        {
            "metadata": next(iter(results.values())).metadata if results else {},
            "architectures": {c: results[c].metrics.to_dict() for c in sorted(results.keys())},
        },
        exp_dir / "architecture_comparison.json",
    )

    # Export scheduler decision logs for explainability
    for code, res in results.items():
        if res.decision_log:
            save_json(
                [asdict(d) for d in res.decision_log],
                exp_dir / "logs" / f"scheduler_decisions_arch_{code}.json",
            )

    if monte_carlo is not None:
        save_json(monte_carlo, exp_dir / "monte_carlo_summary.json")

    if generate_plots:
        generate_comparison_plots(results, exp_dir / "plots")

    write_markdown_report(config, results, exp_dir, monte_carlo=monte_carlo)
    return exp_dir
