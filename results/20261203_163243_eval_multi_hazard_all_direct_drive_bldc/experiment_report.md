# Maritime Scanning Experiment Report — `eval_multi_hazard`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_multi_hazard` — Multi-hazard evaluation: six vessels from distinct azimuths with mixed speeds, threat levels, and course changes.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `202`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `direct_drive_bldc` (v_max=90.0 deg/s, a_max=180.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 16.7 | 83.3 | 81.3 | 1/6 | 0.20 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 0.0 | 83.5 | 6/6 | 0.07 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 16.7 | 83.3 | 83.4 | 6/6 | 2.28 | 5.00 | 7198.8 | 0 | 748.0 |
| D | 16.7 | 100.0 | 20.0 | 80.0 | 73.4 | 6/6 | 10.02 | 20.30 | 4783.9 | 19 | 747.3 |

## Monte Carlo Summary (n=30 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 16.67% +/- 0.00% | 0.02 +/- 0.05 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.03 +/- 0.03 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.69% +/- 0.00% | 2.26 +/- 0.02 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 21.11% +/- 0.95% | 8.81 +/- 1.67 | 20.69 +/- 1.13 | 747.4 +/- 0.5 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 30 | 0.0442 | 25.424 | 2.25e-21 |
| `overall_detection_rate` | 30 | 0.0170 | 12.296 | 5.005e-13 |
| `mean_first_detection_latency_s` | 30 | 6.5522 | 21.413 | 2.561e-19 |
| `max_sector_staleness_s` | 30 | 15.6867 | 76.051 | 6.156e-35 |
| `mechanical_burden_index` | 30 | 1.3675 | 50.746 | 7.03e-30 |
