# Evaluation Metrics Specification

Every metric implemented in `analytical_sim/metrics.py` is formally defined below. Spatial absence, environmental occlusion, and detector failure are strictly separated and never merged.

## 1. Spatial and Temporal Coverage

| Metric | Symbol / Formula | Units | Interpretation |
| :--- | :--- | :--- | :--- |
| **Simultaneous Spatial Coverage** | $C_{\text{sim}} = \left|\bigcup_{k} \text{FOV}_k\right|$ | deg / fraction | Instantaneous angular span observed at a single timestep ($60^\circ$ for A/C/D; up to $360^\circ$ for B). |
| **Cumulative Angular Coverage** | $C_{\text{cum}} = \left|\bigcup_{t,k} \text{FOV}_k(t)\right|$ | deg / fraction | Total unique azimuth degrees swept during the episode ($1^\circ$ bin resolution). |
| **Temporal Observation Coverage** | $C_{\text{temp}} = \frac{N_{\text{opp}}}{N_{\text{total}}}$ | fraction $[0,1]$ | Fraction of all target-timesteps where a target is inside FOV, within range, and unoccluded. |

## 2. Failure-Mode Accounting

For $N_{\text{total}} = \sum_t |\mathcal{V}(t)|$ total target-timesteps:
$$N_{\text{total}} = N_{\text{abs}} + N_{\text{occ}} + N_{\text{det}} + N_{\text{miss}}$$
where $N_{\text{opp}} = N_{\text{det}} + N_{\text{miss}}$ is the count of valid observation opportunities.

| Metric | Formula | Units | Interpretation |
| :--- | :--- | :--- | :--- |
| **Spatial Absence Rate** | $R_{\text{abs}} = N_{\text{abs}} / N_{\text{total}}$ | fraction $[0,1]$ | Target steps lost purely because the camera was not pointing at the target (or target out of range). |
| **Occlusion Count** | $N_{\text{occ}}$ | count | Target steps inside FOV but blocked by environmental obstructions. |
| **Conditional Detection Rate** | $P_{d,\text{cond}} = N_{\text{det}} / N_{\text{opp}}$ | fraction $[0,1]$ | Detector success rate *given* a valid unoccluded observation opportunity. |
| **Overall Detection Rate** | $R_{\text{det}} = N_{\text{det}} / N_{\text{total}}$ | fraction $[0,1]$ | End-to-end fraction of target-timesteps yielding a detection. |

## 3. Latency, Revisit, and Staleness

| Metric | Formula | Units | Interpretation |
| :--- | :--- | :--- | :--- |
| **Mean / Max First-Detection Latency** | $\frac{1}{|\mathcal{V}_{\text{det}}|}\sum_{i \in \mathcal{V}_{\text{det}}} t_{\text{first}, i}$ | s | Time from simulation start until first detection among detected vessels. Always read alongside `vessels_detected_frac`. |
| **Vessels Detected Fraction** | $|\mathcal{V}_{\text{det}}| / |\mathcal{V}|$ | fraction $[0,1]$ | Proportion of scenario vessels detected at least once. |
| **Mean Sector Revisit Time** | Mean of all completed sector revisit intervals $\Delta t_{\text{rev}}$ | s | Average interval between consecutive FOV visits to a sector center. |
| **Max / Mean Sector Staleness** | $\max_{t, s}(t - t_{\text{last}}(s))$ | s | Worst-case (and average) blind duration across all $N$ azimuth sectors. |
| **Mean Target Observation Frequency** | $\frac{1}{|\mathcal{V}|}\sum_i \frac{N_{\text{det}, i}}{T_{\text{sim}}}$ | Hz | Average rate at which each vessel receives confirmed detections. |

## 4. Actuator & Mechanical Burden

| Metric | Formula | Units | Interpretation |
| :--- | :--- | :--- | :--- |
| **Total Angular Travel** | $\sum_t |\Delta\theta(t)|$ | deg | Cumulative mechanical rotation distance (wear proxy). |
| **Slew Time** | $\sum_t \mathbb{I}[\text{slewing}] \Delta t$ | s | Total time spent actively rotating. |
| **Settling Time** | $\sum_t \mathbb{I}[\text{settling}] \Delta t$ | s | Total time spent waiting for vibration settling after stopping. |
| **Reversal Count** | Count of direction sign changes | count | Number of mechanical reversals (gear/backlash stress proxy). |
| **Peak Torque** | $\max_t |\tau(t)|$ | N$\cdot$m | Maximum required motor torque during episode. |
| **Mean Electrical Power / Total Energy** | $\bar{P}_{\text{elec}}$, $E = \sum_t P_{\text{elec}}(t)\Delta t$ | W / J | Estimated electrical consumption (preliminary analytical model). |
| **Mechanical Burden Index** | $\frac{\text{Travel}}{3600} + 0.1 N_{\text{rev}} + \frac{E}{5000}$ | dimensionless | Composite comparative index combining travel, reversals, and energy. |
