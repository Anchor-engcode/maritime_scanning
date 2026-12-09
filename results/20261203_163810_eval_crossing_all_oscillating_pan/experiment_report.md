# Maritime Scanning Experiment Report — `eval_crossing`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_crossing` — Crossing evaluation: four vessels on intersecting trajectories approaching the surveillance zone from four quadrants.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `303`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `oscillating_pan` (v_max=75.0 deg/s, a_max=150.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 25.0 | 75.0 | 85.6 | 1/4 | 0.00 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 0.0 | 86.1 | 4/4 | 0.00 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 17.1 | 82.9 | 83.8 | 4/4 | 2.75 | 9.90 | 6741.0 | 19 | 693.3 |
| D | 16.7 | 65.0 | 23.5 | 76.5 | 81.2 | 3/4 | 2.10 | 120.00 | 1710.0 | 15 | 669.9 |

## Monte Carlo Summary (n=10 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 25.00% +/- 0.00% | 0.03 +/- 0.07 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.02 +/- 0.02 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 17.07% +/- 0.00% | 2.77 +/- 0.03 | 9.90 +/- 0.00 | 693.3 +/- 0.0 |
| D | 23.44% +/- 0.17% | 2.24 +/- 0.49 | 120.00 +/- 0.00 | 669.8 +/- 0.6 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 10 | 0.0637 | 115.720 | 1.365e-15 |
| `overall_detection_rate` | 10 | 0.0465 | 58.070 | 6.707e-13 |
| `mean_first_detection_latency_s` | 10 | -0.5383 | -3.452 | 0.007253 |
| `max_sector_staleness_s` | 10 | 110.1000 | 1000000.000 | 0 |
| `mechanical_burden_index` | 10 | -1.6669 | -28.457 | 3.976e-10 |
