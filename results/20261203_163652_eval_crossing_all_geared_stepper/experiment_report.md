# Maritime Scanning Experiment Report — `eval_crossing`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_crossing` — Crossing evaluation: four vessels on intersecting trajectories approaching the surveillance zone from four quadrants.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `303`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `geared_stepper` (v_max=60.0 deg/s, a_max=120.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 25.0 | 75.0 | 85.6 | 1/4 | 0.00 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 0.0 | 86.1 | 4/4 | 0.00 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 16.6 | 83.4 | 84.2 | 4/4 | 1.88 | 5.00 | 7194.0 | 0 | 1747.1 |
| D | 16.7 | 100.0 | 20.0 | 80.0 | 72.8 | 4/4 | 7.53 | 17.30 | 4041.0 | 3 | 1718.9 |

## Monte Carlo Summary (n=10 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 25.00% +/- 0.00% | 0.03 +/- 0.07 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.02 +/- 0.02 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.63% +/- 0.00% | 1.87 +/- 0.03 | 5.00 +/- 0.00 | 1747.1 +/- 0.0 |
| D | 20.01% +/- 0.09% | 7.94 +/- 1.45 | 17.51 +/- 2.75 | 1718.9 +/- 0.4 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 10 | 0.0337 | 119.035 | 1.058e-15 |
| `overall_detection_rate` | 10 | 0.0039 | 10.284 | 2.833e-06 |
| `mean_first_detection_latency_s` | 10 | 6.0750 | 13.272 | 3.25e-07 |
| `max_sector_staleness_s` | 10 | 12.5100 | 14.406 | 1.602e-07 |
| `mechanical_burden_index` | 10 | -0.5102 | -13.392 | 3.009e-07 |
