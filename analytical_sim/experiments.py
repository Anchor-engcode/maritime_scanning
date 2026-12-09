"""Reproducible experiment orchestration, Monte Carlo statistics, and sensitivity sweeps.

Ensures fair paired comparisons across all four architectures:
- Identical precomputed world trajectories (from a dedicated motion RNG stream).
- Independent sensor-noise RNG streams per run spawned from numpy SeedSequence.
- Paired Monte Carlo trials with mean, std, median, 95% t-confidence intervals,
  and two-sided paired t-tests (scipy.stats.ttest_rel) where n >= 2.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import platform
import sys
from typing import Any, Dict, List, Optional, Sequence
import numpy as np
from scipy import stats

from analytical_sim import __version__
from analytical_sim.architectures import create_architecture
from analytical_sim.config import ExperimentConfig, ProceduralVesselsConfig
from analytical_sim.metrics import MetricsCollector, SimulationMetrics
from analytical_sim.scheduler import SectorDecision
from analytical_sim.sensor import CameraSensorModel
from analytical_sim.threat_assessment import assess_all_tracks
from analytical_sim.tracking import TargetTracker
from analytical_sim.world import MaritimeWorld, WorldSnapshot


ALL_ARCHITECTURES = ("A", "B", "C", "D")


@dataclass
class RunResult:
    """Complete output of a single architecture simulation run."""

    metrics: SimulationMetrics
    decision_log: List[SectorDecision]
    metadata: Dict[str, Any]


@dataclass
class MetricSummaryStats:
    """Statistical summary across Monte Carlo runs."""

    n: int
    mean: Optional[float]
    std: Optional[float]
    median: Optional[float]
    ci95_low: Optional[float]
    ci95_high: Optional[float]


def summarize_samples(values: Sequence[Optional[float]]) -> MetricSummaryStats:
    """Compute mean, sample std, median, and 95% Student-t CI for numeric samples."""
    clean = [float(v) for v in values if v is not None and np.isfinite(v)]
    n = len(clean)
    if n == 0:
        return MetricSummaryStats(0, None, None, None, None, None)
    arr = np.array(clean, dtype=float)
    mean = float(np.mean(arr))
    median = float(np.median(arr))
    if n == 1:
        return MetricSummaryStats(1, mean, 0.0, median, mean, mean)
    std = float(np.std(arr, ddof=1))
    se = std / np.sqrt(n)
    t_crit = float(stats.t.ppf(0.975, df=n - 1))
    return MetricSummaryStats(
        n=n,
        mean=mean,
        std=std,
        median=median,
        ci95_low=mean - t_crit * se,
        ci95_high=mean + t_crit * se,
    )


def _build_metadata(config: ExperimentConfig, seed: int, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    meta: Dict[str, Any] = {
        "software_version": __version__,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "scenario_name": config.scenario.name,
        "seed": seed,
        "actuator_profile": config.actuator.name,
        "dt_s": config.simulation.dt_s,
        "duration_s": config.simulation.duration_s,
        "data_provenance": "SIMULATED_ANALYTICAL_OUTPUT",
    }
    if extra:
        meta.update(extra)
    return meta


def run_single_architecture(
    config: ExperimentConfig,
    architecture_code: str,
    seed: Optional[int] = None,
    precomputed_snapshots: Optional[List[WorldSnapshot]] = None,
    sensor_seed_seq: Optional[np.random.SeedSequence] = None,
) -> RunResult:
    """Execute one deterministic simulation run for a single architecture."""
    run_seed = config.simulation.seed if seed is None else seed
    if precomputed_snapshots is None:
        master_ss = np.random.SeedSequence(run_seed)
        motion_ss, s_ss = master_ss.spawn(2)
        world = MaritimeWorld(config, motion_rng=np.random.default_rng(motion_ss))
        snapshots = world.precompute_trajectory()
        sensor_rng = np.random.default_rng(s_ss if sensor_seed_seq is None else sensor_seed_seq)
    else:
        snapshots = precomputed_snapshots
        if sensor_seed_seq is None:
            master_ss = np.random.SeedSequence(run_seed)
            _, s_ss = master_ss.spawn(2)
            sensor_rng = np.random.default_rng(s_ss)
        else:
            sensor_rng = np.random.default_rng(sensor_seed_seq)

    arch = create_architecture(architecture_code, config)
    sensor = CameraSensorModel(config.sensor, sensor_rng=sensor_rng)
    tracker = TargetTracker(config.tracking, config.sensor)
    vessel_ids = sorted(snapshots[0].vessels.keys())
    collector = MetricsCollector(arch, config.scenario.name, run_seed, vessel_ids)
    dt_s = config.simulation.dt_s

    for snap in snapshots:
        threats = assess_all_tracks(
            tracker.tracks,
            own_pos_m=snap.own_position_m,
            own_vel_mps=snap.own_velocity_mps,
            config=config.threat_assessment,
        )
        arch_out = arch.step(
            t_s=snap.t_s,
            dt_s=dt_s,
            own_pos_m=snap.own_position_m,
            tracks=tracker.tracks,
            threats=threats,
        )
        vessels_ordered = [snap.vessels[vid] for vid in vessel_ids]
        observations = sensor.observe_targets(
            t_s=snap.t_s,
            own_pos=snap.own_position_m,
            vessels=vessels_ordered,
            camera_azimuths_deg=arch_out.camera_azimuths_deg,
            occlusions=snap.occlusions,
            sensor_active=arch_out.sensor_active,
        )
        tracker.step(snap.t_s, dt_s, observations)
        collector.record_step(
            t_s=snap.t_s,
            camera_azimuths_deg=arch_out.camera_azimuths_deg,
            sensor_active=arch_out.sensor_active,
            observations=observations,
            telemetry=arch_out.actuator_telemetry,
        )

    metrics = collector.finalize()
    return RunResult(
        metrics=metrics,
        decision_log=arch.decision_log(),
        metadata=_build_metadata(config, run_seed, {"architecture": arch.code}),
    )


def compare_architectures(
    config: ExperimentConfig,
    architectures: Sequence[str] = ALL_ARCHITECTURES,
    seed: Optional[int] = None,
) -> Dict[str, RunResult]:
    """Compare selected architectures under identical world trajectories and paired RNG streams."""
    run_seed = config.simulation.seed if seed is None else seed
    master_ss = np.random.SeedSequence(run_seed)
    motion_ss, sensor_ss = master_ss.spawn(2)
    world = MaritimeWorld(config, motion_rng=np.random.default_rng(motion_ss))
    snapshots = world.precompute_trajectory()

    results: Dict[str, RunResult] = {}
    for code in architectures:
        # Each architecture receives an identical copy of the sensor SeedSequence for paired comparison
        results[code.upper()] = run_single_architecture(
            config=config,
            architecture_code=code,
            seed=run_seed,
            precomputed_snapshots=snapshots,
            sensor_seed_seq=copy.deepcopy(sensor_ss),
        )
    return results


SUMMARY_METRIC_KEYS = [
    "simultaneous_spatial_coverage_frac",
    "cumulative_angular_coverage_frac",
    "temporal_observation_coverage_frac",
    "spatial_absence_rate",
    "conditional_detection_rate",
    "overall_detection_rate",
    "mean_first_detection_latency_s",
    "max_first_detection_latency_s",
    "vessels_detected_frac",
    "mean_sector_revisit_time_s",
    "max_sector_staleness_s",
    "mean_sector_staleness_s",
    "mean_target_observation_freq_hz",
    "actuator_total_travel_deg",
    "actuator_slew_time_s",
    "actuator_settling_time_s",
    "actuator_reversal_count",
    "actuator_mean_power_w",
    "actuator_total_energy_j",
    "mechanical_burden_index",
]


def run_monte_carlo(
    config: ExperimentConfig,
    n_runs: int = 10,
    base_seed: Optional[int] = None,
    architectures: Sequence[str] = ALL_ARCHITECTURES,
) -> Dict[str, Any]:
    """Run paired Monte Carlo trials across architectures with statistical summaries."""
    if n_runs < 1:
        raise ValueError(f"n_runs must be >= 1, got {n_runs}.")
    seed0 = config.simulation.seed if base_seed is None else base_seed
    per_arch_runs: Dict[str, List[SimulationMetrics]] = {a.upper(): [] for a in architectures}
    seeds_used: List[int] = []

    for i in range(n_runs):
        trial_seed = seed0 + i
        seeds_used.append(trial_seed)
        comp = compare_architectures(config, architectures=architectures, seed=trial_seed)
        for code, res in comp.items():
            per_arch_runs[code].append(res.metrics)

    aggregated: Dict[str, Dict[str, Any]] = {}
    for code, metric_list in per_arch_runs.items():
        aggregated[code] = {}
        for key in SUMMARY_METRIC_KEYS:
            vals = [getattr(m, key) for m in metric_list]
            aggregated[code][key] = asdict(summarize_samples(vals))

    # Paired statistical comparison between Architecture D and Architecture C (if both run and n >= 2)
    paired_c_vs_d: Dict[str, Any] = {}
    if "C" in per_arch_runs and "D" in per_arch_runs and n_runs >= 2:
        for key in [
            "temporal_observation_coverage_frac",
            "overall_detection_rate",
            "mean_first_detection_latency_s",
            "max_sector_staleness_s",
            "mechanical_burden_index",
        ]:
            c_vals = [getattr(m, key) for m in per_arch_runs["C"]]
            d_vals = [getattr(m, key) for m in per_arch_runs["D"]]
            pairs = [(c, d) for c, d in zip(c_vals, d_vals) if c is not None and d is not None]
            if len(pairs) >= 2:
                c_arr = np.array([p[0] for p in pairs], dtype=float)
                d_arr = np.array([p[1] for p in pairs], dtype=float)
                diff = d_arr - c_arr
                std_diff = float(np.std(diff, ddof=1))
                mean_diff = float(np.mean(diff))
                if std_diff < 1e-12:
                    t_stat = 0.0 if abs(mean_diff) < 1e-12 else float(np.sign(mean_diff) * 1e6)
                    p_val = 1.0 if abs(mean_diff) < 1e-12 else 0.0
                else:
                    t_res = stats.ttest_rel(d_arr, c_arr)
                    t_stat = float(t_res.statistic)
                    p_val = float(t_res.pvalue)
                paired_c_vs_d[key] = {
                    "n_pairs": len(pairs),
                    "mean_diff_D_minus_C": float(np.mean(diff)),
                    "std_diff": float(np.std(diff, ddof=1)),
                    "t_statistic": t_stat,
                    "p_value_two_sided": p_val,
                }

    return {
        "metadata": _build_metadata(config, seed0, {"n_runs": n_runs, "seeds": seeds_used}),
        "raw_runs": {code: [m.to_dict() for m in mlist] for code, mlist in per_arch_runs.items()},
        "summary": aggregated,
        "paired_tests_D_vs_C": paired_c_vs_d,
    }


def run_sensitivity_sweep(
    base_config: ExperimentConfig,
    parameter: str,
    values: Sequence[float],
    architectures: Sequence[str] = ("B", "C", "D"),
    seed: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Run a 1D sensitivity sweep over a key operational or mechanical parameter.

    Supported parameters:
      - 'target_speed_scale'
      - 'target_density'
      - 'horizontal_fov_deg'
      - 'angular_velocity_deg_s'
      - 'angular_acceleration_deg_s2'
      - 'warning_horizon_s'
      - 'base_detection_prob'
    """
    rows: List[Dict[str, Any]] = []
    run_seed = base_config.simulation.seed if seed is None else seed

    for val in values:
        cfg = copy.deepcopy(base_config)
        if parameter == "target_speed_scale":
            for v in cfg.scenario.vessels:
                v.speed_mps = max(0.0, v.speed_mps * float(val))
            if cfg.scenario.procedural_vessels is not None:
                cfg.scenario.procedural_vessels.min_speed_mps *= float(val)
                cfg.scenario.procedural_vessels.max_speed_mps *= float(val)
        elif parameter == "target_density":
            count = max(0, int(val) - len(cfg.scenario.vessels))
            cfg.scenario.procedural_vessels = ProceduralVesselsConfig(
                count=count,
                min_range_m=800.0,
                max_range_m=2200.0,
                min_speed_mps=6.0,
                max_speed_mps=14.0,
                inbound_fraction=0.65,
            )
        elif parameter == "horizontal_fov_deg":
            cfg.sensor.horizontal_fov_deg = float(val)
        elif parameter == "angular_velocity_deg_s":
            v_lim = float(val)
            cfg.actuator.max_velocity_deg_s = max(v_lim, cfg.actuator.max_velocity_deg_s)
            cfg.architectures.constant_rate_deg_per_s = v_lim
            cfg.actuator.max_velocity_deg_s = v_lim
        elif parameter == "angular_acceleration_deg_s2":
            cfg.actuator.max_acceleration_deg_s2 = float(val)
        elif parameter == "warning_horizon_s":
            cfg.threat_assessment.tcpa_warning_horizon_s = float(val)
        elif parameter == "base_detection_prob":
            cfg.sensor.base_detection_prob = float(val)
        else:
            raise ValueError(f"Unsupported sensitivity parameter: '{parameter}'.")

        cfg.validate()
        comp = compare_architectures(cfg, architectures=architectures, seed=run_seed)
        for code, res in comp.items():
            row = res.metrics.to_dict()
            row["sweep_parameter"] = parameter
            row["sweep_value"] = val
            rows.append(row)

    return rows
