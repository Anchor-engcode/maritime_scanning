# Research Methodology

## 1. Coordinate System and Geometric Conventions

All analytical and ROS 2 components share a single **2D East-North-Up (ENU / ROS REP-103)** coordinate frame centered at the surveillance station $\mathbf{p}_o = (x_o, y_o)$:

- $+x$: East ($0^\circ$), matching Architecture A's baseline pointing direction.
- $+y$: North ($90^\circ$).
- Azimuth $\theta \in [0^\circ, 360^\circ)$ increases counter-clockwise from $+x$.

The shortest signed angular error from $\theta_1$ to $\theta_2$ is:
$$\Delta\theta(\theta_2, \theta_1) = \left((\theta_2 - \theta_1 + 180^\circ) \bmod 360^\circ\right) - 180^\circ \in [-180^\circ, 180^\circ)$$

---

## 2. Target Kinematics and Scenario Design

Each vessel $i$ propagates in discrete time $\Delta t$ via constant-velocity kinematics with optional scheduled course/speed maneuvers:
$$\mathbf{p}_i(t + \Delta t) = \mathbf{p}_i(t) + \mathbf{v}_i(t)\Delta t, \quad \mathbf{v}_i = v_i \begin{bmatrix} \cos\psi_i \\ \sin\psi_i \end{bmatrix}$$

To guarantee fair multi-architecture comparison, `MaritimeWorld.precompute_trajectory()` generates the complete vessel trajectory once using a dedicated motion `numpy.random.Generator` spawned from the master `SeedSequence`. All four architectures then replay the exact same vessel states while receiving paired copies of an independent sensor-noise `SeedSequence`.

---

## 3. Sensor Visibility and Failure-Mode Separation

At each step $t$, for every vessel $i$ at true bearing $\beta_i$ and range $r_i$, the sensor model classifies the outcome into four mutually exclusive categories:

1. **Spatial Absence (`SPATIAL_ABSENCE`)**: $r_i \notin [r_{\min}, r_{\max}]$ or $|\Delta\theta(\beta_i, \theta_k)| > \text{FOV}/2$ for all active cameras $k$.
2. **Environmental Occlusion (`OCCLUDED`)**: Inside FOV and range, but blocked by an angular occlusion zone $[\theta_{\text{start}}, \theta_{\text{end}}]$ with $r_i \ge r_{\text{occ,min}}$.
3. **Detection Failure (`DETECTION_FAILURE`)**: Inside FOV, within range, unoccluded, but missed by the probabilistic detector ($u \ge P_d(r_i)$).
4. **Detected (`DETECTED`)**: Successfully detected ($u < P_d(r_i)$), producing noisy polar measurements $(\hat{\beta}_i, \hat{r}_i)$ converted to Cartesian $(\hat{x}_i, \hat{y}_i)$.

Range-dependent detection probability is modeled as:
$$P_d(r) = P_{d,0} \left(1 - \gamma \frac{r - r_{\min}}{r_{\max} - r_{\min}}\right)$$
When $m$ overlapping cameras cover a target simultaneously, $P_{d,\text{comb}} = 1 - (1 - P_d)^m$.

---

## 4. Mechanical Pan Actuator Dynamics

The rotating platform obeys bounded angular kinematics and rigid-body dynamics:
$$|\omega(t)| \le \omega_{\max}, \quad |\alpha(t)| \le \alpha_{\max}$$

- **Braking profile**: When slewing to a target azimuth with error $e$, desired velocity is bounded by $v_{\text{brake}} = \sqrt{2 \alpha_{\max} |e|}$ to prevent overshoot.
- **Settling time**: Upon arriving within position/velocity tolerances, the platform enters a settling window $t_{\text{settle}}$ during which mechanical vibration prevents sharp optical detection.
- **Reversal delay & backlash**: Reversing direction increments `reversal_count`, enforces a dead-time `reversal_delay_s`, and introduces a backlash deadband offset $\pm \frac{1}{2}\delta_{\text{backlash}}$ that closes as motion progresses.
- **Torque and electrical power** (preliminary analytical estimates, not hardware-calibrated):
  $$\tau(t) = J\alpha + \tau_c\,\text{sign}(\omega) + b\omega + c_d \omega|\omega|$$
  $$P_{\text{elec}}(t) = P_{\text{quiescent}} + \frac{|\tau(t)\omega(t)|}{\eta_{\text{motor}}}$$

Four modular actuator candidates are parameterized in `configs/sensor_baseline.yaml`: `direct_drive_bldc`, `geared_stepper`, `slip_ring_continuous`, and `oscillating_pan`.

---

## 5. Kalman Tracking, CPA/TCPA, and Advisory Threat Assessment

- **Tracking**: Each detected vessel is tracked with a 2D constant-velocity Kalman filter ($\mathbf{x} = [p_x, p_y, v_x, v_y]^T$) using Joseph-form covariance updates. During missed observations (spatial absence, occlusion, or detection failure), covariance grows via white-noise acceleration process noise $Q(\Delta t, \sigma_a)$.
- **CPA/TCPA**: With relative position $\mathbf{r} = \mathbf{p}_t - \mathbf{p}_o$ and relative velocity $\mathbf{v}_r = \mathbf{v}_t - \mathbf{v}_o$:
  $$t^* = -\frac{\mathbf{r} \cdot \mathbf{v}_r}{\|\mathbf{v}_r\|^2}, \quad \text{TCPA} = \max(0, t^*), \quad \text{DCPA} = \|\mathbf{r} + \mathbf{v}_r \cdot \text{TCPA}\|$$
  Zero relative velocity ($\|\mathbf{v}_r\| \le \epsilon$) safely returns $\text{TCPA} = 0$, $\text{DCPA} = \|\mathbf{r}\|$.
- **Advisory Threat Score**: Combines uncertainty-adjusted DCPA, TCPA relative to `tcpa_warning_horizon_s`, and normalized track position uncertainty into a bounded `[0, 1]` score labeled strictly `advisory_only=True`.

---

## 6. Bounded-Adaptive Sector Scheduler (Architecture D)

The $360^\circ$ horizon is partitioned into $N$ sectors (default $N = 12$, $30^\circ$ each). After completing a minimum observation dwell `dwell_time_s` at the current sector, the scheduler selects the next sector $s^*$ maximizing:
$$U(s) = w_T T(s) + w_U U_{\text{trk}}(s) + w_S \min\!\left(1.5, \frac{\text{stale}(s)}{t_{\text{norm}}}\right) + B_{\text{cap}}(s) - w_{\text{slew}}\frac{\hat{t}_{\text{slew}}(s)}{3.0} - p_{\text{rev}} \mathbb{I}_{\text{rev}}(s)$$
where $B_{\text{cap}}(s) = 0.75$ if $\text{stale}(s) \ge t_{\text{cap}}$ prevents blind-sector starvation. Every decision and its component terms are logged to `logs/scheduler_decisions_arch_D.json`.

---

## 7. Statistical & Sensitivity Experimental Protocol

- **Paired Monte Carlo**: For $n$ trials with seeds $s_0, \dots, s_0 + n - 1$, all architectures share identical trajectories per seed. We report sample mean, sample standard deviation, median, and two-sided 95% Student-$t$ confidence intervals.
- **Hypothesis Testing**: For Architecture D vs. Architecture C, `scipy.stats.ttest_rel` computes paired two-sided $t$-statistics and $p$-values. No significance is claimed without reporting exact $n$, $t$, and $p$.
- **Sensitivity Sweeps**: 1D sweeps vary target speed scale, target density, horizontal FOV, angular velocity, angular acceleration, warning horizon, and base detection probability.
