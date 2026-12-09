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

## Monte Carlo Summary (n=5 Paired Trials)

| Arch | Temp Obs Cov Mean +/- SD | Mean Latency (s) Mean +/- SD | Max Staleness (s) Mean +/- SD | Energy (J) Mean +/- SD |
| --- | ---: | ---: | ---: | ---: |
| A | 16.67% +/- 0.00% | 0.04 +/- 0.09 | 120.00 +/- 0.00 | 0.0 +/- 0.0 |
| B | 100.00% +/- 0.00% | 0.05 +/- 0.04 | 0.00 +/- 0.00 | 0.0 +/- 0.0 |
| C | 16.69% +/- 0.00% | 2.26 +/- 0.03 | 5.00 +/- 0.00 | 748.0 +/- 0.0 |
| D | 20.37% +/- 0.38% | 10.32 +/- 0.29 | 20.12 +/- 0.16 | 747.4 +/- 0.4 |

### Paired Two-Sided t-Test: Architecture D minus Architecture C

| Metric | n | Mean Diff (D - C) | t-statistic | p-value (two-sided) |
| --- | ---: | ---: | ---: | ---: |
| `temporal_observation_coverage_frac` | 5 | 0.0368 | 21.473 | 2.782e-05 |
| `overall_detection_rate` | 5 | 0.0122 | 7.393 | 0.001785 |
| `mean_first_detection_latency_s` | 5 | 8.0567 | 62.637 | 3.891e-07 |
| `max_sector_staleness_s` | 5 | 15.1200 | 205.757 | 3.347e-09 |
| `mechanical_burden_index` | 5 | 1.3389 | 40.257 | 2.275e-06 |
