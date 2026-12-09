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

## Monte Carlo Summary (n=30 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 26.94% +/- 0.00% | 0.02 +/- 0.03 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 64.63% +/- 0.00% | 23.39 +/- 0.02 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 10.85% +/- 0.00% | 23.84 +/- 0.02 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 15.56% +/- 0.46% | 28.93 +/- 0.89 | 20.68 +/- 0.47 | 747.9 +/- 0.5 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 30 | 0.0472 | 56.197 | 3.753e-31 |
| `overall_detection_rate` | 30 | 0.0228 | 35.950 | 1.322e-25 |
| `mean_first_detection_latency_s` | 30 | 5.0908 | 31.095 | 8.01e-24 |
| `max_sector_staleness_s` | 30 | 15.6767 | 181.455 | 7.28e-46 |
| `mechanical_burden_index` | 30 | 1.6538 | 55.061 | 6.75e-31 |
