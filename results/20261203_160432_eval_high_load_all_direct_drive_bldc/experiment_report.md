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

## Monte Carlo Summary (n=5 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 15.97% +/- 6.44% | 38.43 +/- 13.41 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 98.04% +/- 2.42% | 0.02 +/- 0.01 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.37% +/- 0.37% | 2.26 +/- 0.27 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 17.52% +/- 0.91% | 13.63 +/- 1.73 | 22.38 +/- 1.73 | 745.6 +/- 1.2 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 5 | 0.0116 | 2.166 | 0.09624 |
| `overall_detection_rate` | 5 | -0.0068 | -1.645 | 0.1754 |
| `mean_first_detection_latency_s` | 5 | 11.3675 | 16.279 | 8.332e-05 |
| `max_sector_staleness_s` | 5 | 17.3800 | 22.524 | 2.301e-05 |
| `mechanical_burden_index` | 5 | 0.1377 | 1.524 | 0.2021 |
