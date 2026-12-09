# Maritime Scanning Experiment Report — `eval_crossing`

> **Data Provenance Notice**: All numerical metrics below are **simulated analytical outputs**
> produced by `analytical_sim` under the snapshotted configuration (`config_snapshot.yaml`).
> They are not experimentally validated hardware measurements.

## Run Configuration
- **Scenario**: `eval_crossing` — Crossing evaluation: four vessels on intersecting trajectories approaching the surveillance zone from four quadrants.
- **Duration / Timestep**: `120.0 s` / `0.1 s`
- **Master Seed**: `303`
- **Sensor FOV / Max Range / Base Pd**: `60.0 deg` / `2500.0 m` / `0.92`
- **Actuator Profile**: `slip_ring_continuous` (v_max=110.0 deg/s, a_max=200.0 deg/s^2)

## Single-Seed Architecture Comparison

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Spatial Absence (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Travel (deg) | Reversals | Energy (J) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 25.0 | 75.0 | 85.6 | 1/4 | 0.00 | 120.00 | 0.0 | 0 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 0.0 | 86.1 | 4/4 | 0.00 | 0.00 | 0.0 | 0 | 0.0 |
| C | 16.7 | 100.0 | 16.6 | 83.4 | 84.2 | 4/4 | 1.77 | 5.00 | 7200.0 | 0 | 946.2 |
| D | 16.7 | 100.0 | 21.4 | 78.6 | 75.3 | 4/4 | 8.15 | 18.60 | 5085.0 | 8 | 943.6 |

## Monte Carlo Summary (n=10 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 25.00% +/- 0.00% | 0.03 +/- 0.07 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.02 +/- 0.02 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.63% +/- 0.00% | 1.80 +/- 0.02 | 5.00 +/- 0.00 | 946.2 +/- 0.0 |
| D | 21.23% +/- 0.17% | 7.23 +/- 1.21 | 17.27 +/- 2.35 | 944.3 +/- 0.6 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 10 | 0.0460 | 84.451 | 2.318e-14 |
| `overall_detection_rate` | 10 | 0.0188 | 24.072 | 1.762e-09 |
| `mean_first_detection_latency_s` | 10 | 5.4275 | 14.250 | 1.76e-07 |
| `max_sector_staleness_s` | 10 | 12.2700 | 16.518 | 4.871e-08 |
| `mechanical_burden_index` | 10 | 0.0737 | 1.385 | 0.1994 |
