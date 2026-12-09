# Maritime Scanning Experiment Report — `eval_high_load`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_high_load` — High-load stress scenario: 16 simultaneous maritime targets across all azimuths to evaluate scheduler scaling, revisit staleness, and runtime.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `505`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `direct_drive_bldc` (v_max=90.0 deg/s, a_max=180.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 23.9 | 76.1 | 83.5 | 7/16 | 28.67 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 95.0 | 5.0 | 85.1 | 16/16 | 0.03 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 15.9 | 84.1 | 85.0 | 16/16 | 1.86 | 5.00 | 7198.8 | 0 | 748.0 |
| D | 16.7 | 100.0 | 18.9 | 81.1 | 75.0 | 16/16 | 12.57 | 22.20 | 4305.0 | 11 | 745.1 |

## Monte Carlo Summary (n=30 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 16.45% +/- 6.47% | 43.18 +/- 18.12 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 97.91% +/- 2.41% | 0.02 +/- 0.01 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.33% +/- 0.41% | 2.28 +/- 0.34 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 17.66% +/- 1.08% | 12.25 +/- 1.97 | 21.80 +/- 1.88 | 746.4 +/- 1.2 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 30 | 0.0133 | 6.557 | 3.501e-07 |
| `overall_detection_rate` | 30 | -0.0050 | -3.454 | 0.00172 |
| `mean_first_detection_latency_s` | 30 | 9.9763 | 27.551 | 2.394e-22 |
| `max_sector_staleness_s` | 30 | 16.8000 | 48.816 | 2.136e-29 |
| `mechanical_burden_index` | 30 | 0.1169 | 2.946 | 0.006283 |
