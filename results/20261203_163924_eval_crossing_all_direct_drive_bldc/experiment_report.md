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
