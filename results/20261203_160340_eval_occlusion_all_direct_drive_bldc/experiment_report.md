# Maritime Scanning Experiment Report — `eval_occlusion`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_occlusion` — Occlusion evaluation: simplified structural obstructions (e.g., offshore wind turbine masts or headland sectors) blocking optical line-of-sight.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `404`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `direct_drive_bldc` (v_max=90.0 deg/s, a_max=180.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 26.9 | 73.1 | 84.2 | 2/4 | 0.00 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 64.6 | 0.0 | 85.6 | 4/4 | 23.38 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 10.8 | 83.2 | 85.4 | 4/4 | 23.82 | 5.00 | 7198.8 | 0 | 748.0 |
| D | 16.7 | 100.0 | 15.9 | 79.7 | 75.0 | 4/4 | 27.68 | 21.10 | 4992.1 | 23 | 747.9 |

## Monte Carlo Summary (n=5 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 26.94% +/- 0.00% | 0.03 +/- 0.03 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 64.63% +/- 0.00% | 23.40 +/- 0.03 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 10.85% +/- 0.00% | 23.84 +/- 0.01 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 15.51% +/- 0.42% | 28.71 +/- 1.15 | 20.72 +/- 0.38 | 747.7 +/- 0.6 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 5 | 0.0467 | 24.618 | 1.616e-05 |
| `overall_detection_rate` | 5 | 0.0228 | 21.470 | 2.784e-05 |
| `mean_first_detection_latency_s` | 5 | 4.8750 | 9.531 | 0.0006767 |
| `max_sector_staleness_s` | 5 | 15.7200 | 93.281 | 7.919e-08 |
| `mechanical_burden_index` | 5 | 1.6497 | 32.027 | 5.666e-06 |
