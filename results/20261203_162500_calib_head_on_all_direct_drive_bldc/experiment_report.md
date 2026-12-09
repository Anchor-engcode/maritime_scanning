# Maritime Scanning Experiment Report — `calib_head_on`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `calib_head_on` — Calibration scenario: single vessel on a controlled head-on approach from East (0 deg) to validate motion, FOV observation, and CPA/TCPA equations.
- **Duration / Timestep**: `100.0 s` / `0.1 s`
- **Master Seed**: `101`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `direct_drive_bldc` (v_max=90.0 deg/s, a_max=180.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 100.0 | 0.0 | 83.6 | 1/1 | 0.10 | 100.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 0.0 | 83.6 | 1/1 | 0.10 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 16.6 | 83.4 | 86.1 | 1/1 | 0.10 | 5.00 | 5998.8 | 0 | 623.4 |
| D | 16.7 | 100.0 | 43.6 | 56.4 | 70.0 | 1/1 | 0.10 | 19.80 | 3252.7 | 26 | 619.6 |

## Monte Carlo Summary (n=30 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 100.00% +/- 0.00% | 0.02 +/- 0.05 | 100.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.02 +/- 0.05 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.58% +/- 0.00% | 0.02 +/- 0.05 | 5.00 +/- 0.00 | 623.4 +/- 0.0 |
| D | 37.23% +/- 3.42% | 0.02 +/- 0.05 | 20.34 +/- 0.76 | 621.1 +/- 1.0 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 30 | 0.2064 | 33.020 | 1.469e-24 |
| `overall_detection_rate` | 30 | 0.1301 | 29.847 | 2.536e-23 |
| `mean_first_detection_latency_s` | 30 | 0.0000 | 0.000 | 1 |
| `max_sector_staleness_s` | 30 | 15.3400 | 110.285 | 1.331e-39 |
| `mechanical_burden_index` | 30 | 1.6052 | 37.128 | 5.293e-26 |
