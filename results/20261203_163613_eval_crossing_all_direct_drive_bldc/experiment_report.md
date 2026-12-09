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

## Monte Carlo Summary (n=10 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 25.00% +/- 0.00% | 0.03 +/- 0.07 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.02 +/- 0.02 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.59% +/- 0.00% | 1.80 +/- 0.02 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 20.69% +/- 0.13% | 9.68 +/- 0.54 | 19.92 +/- 0.62 | 748.7 +/- 0.4 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 10 | 0.0410 | 101.356 | 4.495e-15 |
| `overall_detection_rate` | 10 | 0.0149 | 20.693 | 6.722e-09 |
| `mean_first_detection_latency_s` | 10 | 7.8725 | 46.571 | 4.858e-12 |
| `max_sector_staleness_s` | 10 | 14.9200 | 76.138 | 5.884e-14 |
| `mechanical_burden_index` | 10 | 0.1068 | 3.948 | 0.003367 |
