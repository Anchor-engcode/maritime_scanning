#!/usr/bin/env python3
"""Command-line interface for running maritime scanning simulations and sensitivity sweeps."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import List

from analytical_sim.config import load_experiment_config
from analytical_sim.experiments import (
    ALL_ARCHITECTURES,
    compare_architectures,
    run_monte_carlo,
    run_sensitivity_sweep,
)
from analytical_sim.reporting import (
    export_experiment_bundle,
    generate_sensitivity_plot,
    save_metrics_csv,
)


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Single-Camera Mechanical Scanning for Maritime Situational Awareness"
    )
    parser.add_argument(
        "--architecture",
        default="all",
        choices=["A", "B", "C", "D", "all"],
        help="Camera architecture to run (A, B, C, D, or all).",
    )
    parser.add_argument(
        "--baseline",
        default="configs/sensor_baseline.yaml",
        help="Path to baseline sensor/actuator YAML config.",
    )
    parser.add_argument(
        "--scenario",
        default="configs/scenarios/eval_crossing.yaml",
        help="Path to scenario YAML config.",
    )
    parser.add_argument(
        "--actuator-profile",
        default=None,
        help="Optional override for actuator profile (direct_drive_bldc, geared_stepper, slip_ring_continuous, oscillating_pan).",
    )
    parser.add_argument("--seed", type=int, default=None, help="Override deterministic master seed.")
    parser.add_argument(
        "--monte-carlo",
        type=int,
        default=0,
        help="Number of paired Monte Carlo runs (0 disables Monte Carlo).",
    )
    parser.add_argument(
        "--sensitivity",
        default=None,
        choices=[
            "target_speed_scale",
            "target_density",
            "horizontal_fov_deg",
            "angular_velocity_deg_s",
            "angular_acceleration_deg_s2",
            "warning_horizon_s",
            "base_detection_prob",
        ],
        help="Optional 1D parameter sensitivity sweep to execute.",
    )
    parser.add_argument(
        "--output-dir",
        default="results",
        help="Base directory for structured experiment outputs.",
    )
    parser.add_argument("--no-plots", action="store_true", help="Disable matplotlib chart generation.")
    return parser.parse_args(argv)


DEFAULT_SWEEP_VALUES = {
    "target_speed_scale": [0.5, 1.0, 1.5, 2.0],
    "target_density": [4, 8, 12, 16],
    "horizontal_fov_deg": [30.0, 45.0, 60.0, 90.0],
    "angular_velocity_deg_s": [30.0, 60.0, 90.0, 120.0],
    "angular_acceleration_deg_s2": [60.0, 120.0, 180.0, 240.0],
    "warning_horizon_s": [60.0, 120.0, 180.0, 240.0],
    "base_detection_prob": [0.65, 0.80, 0.92, 0.98],
}


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = load_experiment_config(
        baseline_path=args.baseline,
        scenario_path=args.scenario,
        actuator_profile_override=args.actuator_profile,
        seed_override=args.seed,
    )

    archs = list(ALL_ARCHITECTURES) if args.architecture == "all" else [args.architecture]
    results = compare_architectures(cfg, architectures=archs, seed=cfg.simulation.seed)

    mc_summary = None
    if args.monte_carlo > 0:
        mc_summary = run_monte_carlo(
            cfg,
            n_runs=args.monte_carlo,
            base_seed=cfg.simulation.seed,
            architectures=archs,
        )

    exp_name = f"{cfg.scenario.name}_{args.architecture}_{cfg.actuator.name}"
    exp_dir = export_experiment_bundle(
        config=cfg,
        results=results,
        base_results_dir=args.output_dir,
        experiment_name=exp_name,
        monte_carlo=mc_summary,
        generate_plots=not args.no_plots,
    )

    if args.sensitivity is not None:
        sweep_vals = DEFAULT_SWEEP_VALUES[args.sensitivity]
        sweep_rows = run_sensitivity_sweep(
            cfg,
            parameter=args.sensitivity,
            values=sweep_vals,
            architectures=archs,
            seed=cfg.simulation.seed,
        )
        save_metrics_csv(sweep_rows, exp_dir / f"sensitivity_{args.sensitivity}.csv")
        if not args.no_plots:
            generate_sensitivity_plot(sweep_rows, args.sensitivity, exp_dir / "plots")

    print(f"\n=== Maritime Scanning Analytical Simulation ({cfg.scenario.name}) ===")
    print(f"Actuator: {cfg.actuator.name} | Seed: {cfg.simulation.seed} | Duration: {cfg.simulation.duration_s}s")
    print(
        f"{'Arch':<5} {'SimCov%':>8} {'CumCov%':>8} {'TempCov%':>9} "
        f"{'CondPd%':>8} {'DetVess':>8} {'MeanLat(s)':>11} {'MaxStale(s)':>12} {'Energy(J)':>10}"
    )
    for code in sorted(results.keys()):
        m = results[code].metrics
        lat_s = f"{m.mean_first_detection_latency_s:11.2f}" if m.mean_first_detection_latency_s is not None else f"{'N/A':>11}"
        print(
            f"{code:<5} {m.simultaneous_spatial_coverage_frac*100:8.1f} "
            f"{m.cumulative_angular_coverage_frac*100:8.1f} "
            f"{m.temporal_observation_coverage_frac*100:9.1f} "
            f"{m.conditional_detection_rate*100:8.1f} "
            f"{m.vessels_detected_count:>4}/{m.num_vessels:<3} "
            f"{lat_s} {m.max_sector_staleness_s:12.2f} {m.actuator_total_energy_j:10.1f}"
        )
    print(f"\nResults saved to: {Path(exp_dir).resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
