# Maritime Scanning Experiment Report — `eval_crossing`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_crossing` — Crossing evaluation: four vessels on intersecting trajectories approaching the surveillance zone from four quadrants.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `303`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `direct_drive_bldc` (v_max=90.0 deg/s, a_max=180.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 25.0 | 75.0 | 85.6 | 1/4 | 0.00 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 0.0 | 86.1 | 4/4 | 0.00 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 16.6 | 83.4 | 84.2 | 4/4 | 1.77 | 5.00 | 7198.8 | 0 | 748.0 |
| D | 16.7 | 100.0 | 20.5 | 79.5 | 76.1 | 4/4 | 8.35 | 19.20 | 4983.6 | 5 | 748.9 |

## Monte Carlo Summary (n=5 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 25.00% +/- 0.00% | 0.04 +/- 0.09 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.02 +/- 0.02 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.59% +/- 0.00% | 1.81 +/- 0.03 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 20.62% +/- 0.12% | 9.45 +/- 0.61 | 19.68 +/- 0.27 | 748.9 +/- 0.2 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 5 | 0.0403 | 75.018 | 1.892e-07 |
| `overall_detection_rate` | 5 | 0.0150 | 11.497 | 0.0003268 |
| `mean_first_detection_latency_s` | 5 | 7.6350 | 28.760 | 8.699e-06 |
| `max_sector_staleness_s` | 5 | 14.6800 | 122.333 | 2.678e-08 |
| `mechanical_burden_index` | 5 | 0.0651 | 1.354 | 0.2471 |
