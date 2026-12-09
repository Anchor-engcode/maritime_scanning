"""Physically constrained mechanical pan actuator model.

Models:
- Bounded angular velocity and angular acceleration (no teleportation)
- Settling time after reaching a target azimuth
- Reversal delay and backlash deadband upon direction change
- Rigid-body inertial torque, Coulomb bearing friction, viscous damping, aerodynamic drag
- Mechanical and electrical power consumption

All parameters are preliminary analytical estimates unless explicitly calibrated.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Optional

from analytical_sim.config import ActuatorProfileConfig
from analytical_sim.dynamics import shortest_angular_diff_deg, wrap_angle_deg


@dataclass
class ActuatorTelemetry:
    """Instantaneous mechanical and electrical telemetry of the pan actuator."""

    t_s: float
    position_deg: float
    effective_optical_deg: float
    velocity_deg_s: float
    acceleration_deg_s2: float
    target_deg: Optional[float]
    is_slewing: bool
    is_settling: bool
    in_reversal_delay: bool
    reversal_occurred: bool
    torque_nm: float
    electrical_power_w: float
    cumulative_travel_deg: float
    reversal_count: int


class PanActuator:
    """Modular pan actuator with velocity, acceleration, settling, backlash, and torque dynamics."""

    def __init__(self, profile: ActuatorProfileConfig, initial_angle_deg: float = 0.0) -> None:
        self.profile = profile
        self.position_deg: float = (
            wrap_angle_deg(initial_angle_deg)
            if profile.continuous_rotation
            else float(max(profile.min_angle_deg, min(profile.max_angle_deg, initial_angle_deg)))
        )
        self.velocity_deg_s: float = 0.0
        self.acceleration_deg_s2: float = 0.0
        self._last_direction: int = 0  # -1, 0, +1
        self._backlash_offset_deg: float = 0.0
        self._reversal_timer_s: float = 0.0
        self._settling_timer_s: float = 0.0
        self._was_moving_to_target: bool = False
        self.cumulative_travel_deg: float = 0.0
        self.reversal_count: int = 0
        self.total_slew_time_s: float = 0.0
        self.total_settling_time_s: float = 0.0
        self.total_energy_j: float = 0.0
        self.peak_torque_nm: float = 0.0

    @property
    def effective_optical_azimuth_deg(self) -> float:
        """Actual optical axis azimuth including mechanical backlash error."""
        return wrap_angle_deg(self.position_deg + self._backlash_offset_deg)

    def _compute_torque_and_power(self, omega_deg_s: float, alpha_deg_s2: float) -> tuple[float, float]:
        """Compute motor torque (N*m) and electrical power (W) from rotational dynamics."""
        p = self.profile
        omega = math.radians(omega_deg_s)
        alpha = math.radians(alpha_deg_s2)

        tau_inertia = p.inertia_kg_m2 * alpha
        tau_coulomb = p.coulomb_friction_nm * (1.0 if omega > 1e-6 else (-1.0 if omega < -1e-6 else 0.0))
        tau_viscous = p.viscous_friction_nm_s_rad * omega
        tau_aero = p.aero_drag_coeff_nm_s2_rad2 * omega * abs(omega)
        tau_total = tau_inertia + tau_coulomb + tau_viscous + tau_aero

        mech_power_w = abs(tau_total * omega)
        elec_power_w = p.quiescent_power_w + mech_power_w / p.motor_efficiency
        return float(tau_total), float(elec_power_w)

    def estimate_slew_time_s(self, target_deg: float) -> float:
        """Analytically estimate minimum slew + settling time to reach target_deg."""
        if self.profile.continuous_rotation:
            dist = abs(shortest_angular_diff_deg(target_deg, self.position_deg))
        else:
            clamped = max(self.profile.min_angle_deg, min(self.profile.max_angle_deg, target_deg))
            dist = abs(clamped - self.position_deg)
        if dist < 1e-3:
            return 0.0
        v_max = self.profile.max_velocity_deg_s
        a_max = self.profile.max_acceleration_deg_s2
        # Triangular vs trapezoidal profile
        d_tri = (v_max * v_max) / a_max
        if dist <= d_tri:
            t_move = 2.0 * math.sqrt(dist / a_max)
        else:
            t_move = 2.0 * (v_max / a_max) + (dist - d_tri) / v_max
        return t_move + self.profile.settling_time_s

    def step_constant_velocity(self, desired_vel_deg_s: float, dt_s: float, t_s: float) -> ActuatorTelemetry:
        """Advance actuator under a bounded velocity command (Architecture C)."""
        p = self.profile
        cmd_vel = max(-p.max_velocity_deg_s, min(p.max_velocity_deg_s, desired_vel_deg_s))
        reversal_occurred = False

        # Handle non-continuous oscillating pan limits by reversing at soft stops
        if not p.continuous_rotation:
            if self.position_deg >= p.max_angle_deg - 1e-3 and cmd_vel > 0:
                cmd_vel = -abs(cmd_vel)
            elif self.position_deg <= p.min_angle_deg + 1e-3 and cmd_vel < 0:
                cmd_vel = abs(cmd_vel)

        desired_dir = 1 if cmd_vel > 1e-6 else (-1 if cmd_vel < -1e-6 else 0)
        if desired_dir != 0 and self._last_direction != 0 and desired_dir != self._last_direction:
            self.reversal_count += 1
            reversal_occurred = True
            self._reversal_timer_s = p.reversal_delay_s
            self._backlash_offset_deg = -0.5 * p.backlash_deg * desired_dir
            self._last_direction = desired_dir
        elif desired_dir != 0 and self._last_direction == 0:
            self._last_direction = desired_dir

        if self._reversal_timer_s > 0.0:
            self._reversal_timer_s = max(0.0, self._reversal_timer_s - dt_s)
            dv = -self.velocity_deg_s
            max_dv = p.max_acceleration_deg_s2 * dt_s
            dv = max(-max_dv, min(max_dv, dv))
            self.acceleration_deg_s2 = dv / dt_s
            self.velocity_deg_s += dv
            in_rev = True
        else:
            in_rev = False
            dv = cmd_vel - self.velocity_deg_s
            max_dv = p.max_acceleration_deg_s2 * dt_s
            dv = max(-max_dv, min(max_dv, dv))
            self.acceleration_deg_s2 = dv / dt_s
            self.velocity_deg_s += dv
            self.velocity_deg_s = max(-p.max_velocity_deg_s, min(p.max_velocity_deg_s, self.velocity_deg_s))

        d_theta = self.velocity_deg_s * dt_s
        self.cumulative_travel_deg += abs(d_theta)
        if p.continuous_rotation:
            self.position_deg = wrap_angle_deg(self.position_deg + d_theta)
        else:
            self.position_deg = max(p.min_angle_deg, min(p.max_angle_deg, self.position_deg + d_theta))

        # Backlash closes as motion proceeds in new direction
        if abs(self._backlash_offset_deg) > 0.0 and abs(d_theta) > 0.0:
            takeup = min(abs(self._backlash_offset_deg), abs(d_theta))
            self._backlash_offset_deg -= math.copysign(takeup, self._backlash_offset_deg)

        is_slewing = abs(self.velocity_deg_s) > 1e-3
        if is_slewing:
            self.total_slew_time_s += dt_s

        torque, power = self._compute_torque_and_power(self.velocity_deg_s, self.acceleration_deg_s2)
        self.peak_torque_nm = max(self.peak_torque_nm, abs(torque))
        self.total_energy_j += power * dt_s

        return ActuatorTelemetry(
            t_s=t_s,
            position_deg=self.position_deg,
            effective_optical_deg=self.effective_optical_azimuth_deg,
            velocity_deg_s=self.velocity_deg_s,
            acceleration_deg_s2=self.acceleration_deg_s2,
            target_deg=None,
            is_slewing=is_slewing,
            is_settling=False,
            in_reversal_delay=in_rev,
            reversal_occurred=reversal_occurred,
            torque_nm=torque,
            electrical_power_w=power,
            cumulative_travel_deg=self.cumulative_travel_deg,
            reversal_count=self.reversal_count,
        )

    def step_to_target(self, target_deg: float, dt_s: float, t_s: float) -> ActuatorTelemetry:
        """Advance actuator toward target_deg obeying velocity, acceleration, backlash, and settling."""
        p = self.profile
        if p.continuous_rotation:
            err = shortest_angular_diff_deg(target_deg, self.position_deg)
        else:
            clamped_target = max(p.min_angle_deg, min(p.max_angle_deg, target_deg))
            err = clamped_target - self.position_deg

        pos_tol = 0.25  # deg
        vel_tol = 1.0   # deg/s
        reversal_occurred = False

        # Check if already at target
        if abs(err) <= pos_tol and abs(self.velocity_deg_s) <= vel_tol:
            if self._was_moving_to_target:
                self._settling_timer_s = p.settling_time_s
                self._was_moving_to_target = False
            self.acceleration_deg_s2 = -self.velocity_deg_s / dt_s
            self.velocity_deg_s = 0.0
            is_settling = self._settling_timer_s > 0.0
            if is_settling:
                self._settling_timer_s = max(0.0, self._settling_timer_s - dt_s)
                self.total_settling_time_s += dt_s
            torque, power = self._compute_torque_and_power(0.0, self.acceleration_deg_s2)
            self.peak_torque_nm = max(self.peak_torque_nm, abs(torque))
            self.total_energy_j += power * dt_s
            return ActuatorTelemetry(
                t_s=t_s,
                position_deg=self.position_deg,
                effective_optical_deg=self.effective_optical_azimuth_deg,
                velocity_deg_s=0.0,
                acceleration_deg_s2=self.acceleration_deg_s2,
                target_deg=wrap_angle_deg(target_deg) if p.continuous_rotation else target_deg,
                is_slewing=False,
                is_settling=is_settling,
                in_reversal_delay=False,
                reversal_occurred=False,
                torque_nm=torque,
                electrical_power_w=power,
                cumulative_travel_deg=self.cumulative_travel_deg,
                reversal_count=self.reversal_count,
            )

        self._was_moving_to_target = True
        self._settling_timer_s = 0.0
        desired_dir = 1 if err > pos_tol else (-1 if err < -pos_tol else 0)

        if desired_dir != 0 and self._last_direction != 0 and desired_dir != self._last_direction:
            self.reversal_count += 1
            reversal_occurred = True
            self._reversal_timer_s = p.reversal_delay_s
            self._backlash_offset_deg = -0.5 * p.backlash_deg * desired_dir
            self._last_direction = desired_dir
        elif desired_dir != 0 and self._last_direction == 0:
            self._last_direction = desired_dir

        if self._reversal_timer_s > 0.0:
            self._reversal_timer_s = max(0.0, self._reversal_timer_s - dt_s)
            max_dv = p.max_acceleration_deg_s2 * dt_s
            dv = max(-max_dv, min(max_dv, -self.velocity_deg_s))
            self.acceleration_deg_s2 = dv / dt_s
            self.velocity_deg_s += dv
            in_rev = True
        else:
            in_rev = False
            # Discrete-safe braking speed curve preventing overshoot & spurious micro-reversals
            v_brake = math.sqrt(2.0 * p.max_acceleration_deg_s2 * max(0.0, abs(err) - 0.5 * abs(self.velocity_deg_s) * dt_s))
            v_des = math.copysign(min(p.max_velocity_deg_s, v_brake, abs(err) / dt_s), err)
            max_dv = p.max_acceleration_deg_s2 * dt_s
            dv = max(-max_dv, min(max_dv, v_des - self.velocity_deg_s))
            self.acceleration_deg_s2 = dv / dt_s
            self.velocity_deg_s += dv
            self.velocity_deg_s = max(-p.max_velocity_deg_s, min(p.max_velocity_deg_s, self.velocity_deg_s))

        d_theta = self.velocity_deg_s * dt_s
        # Prevent single-step overshoot past target when decelerating close to target
        if not in_rev and abs(d_theta) >= abs(err) and (d_theta * err > 0):
            d_theta = err
            self.velocity_deg_s = 0.0

        self.cumulative_travel_deg += abs(d_theta)
        if p.continuous_rotation:
            self.position_deg = wrap_angle_deg(self.position_deg + d_theta)
        else:
            self.position_deg = max(p.min_angle_deg, min(p.max_angle_deg, self.position_deg + d_theta))

        if abs(self._backlash_offset_deg) > 0.0 and abs(d_theta) > 0.0:
            takeup = min(abs(self._backlash_offset_deg), abs(d_theta))
            self._backlash_offset_deg -= math.copysign(takeup, self._backlash_offset_deg)

        self.total_slew_time_s += dt_s
        torque, power = self._compute_torque_and_power(self.velocity_deg_s, self.acceleration_deg_s2)
        self.peak_torque_nm = max(self.peak_torque_nm, abs(torque))
        self.total_energy_j += power * dt_s

        return ActuatorTelemetry(
            t_s=t_s,
            position_deg=self.position_deg,
            effective_optical_deg=self.effective_optical_azimuth_deg,
            velocity_deg_s=self.velocity_deg_s,
            acceleration_deg_s2=self.acceleration_deg_s2,
            target_deg=wrap_angle_deg(target_deg) if p.continuous_rotation else target_deg,
            is_slewing=True,
            is_settling=False,
            in_reversal_delay=in_rev,
            reversal_occurred=reversal_occurred,
            torque_nm=torque,
            electrical_power_w=power,
            cumulative_travel_deg=self.cumulative_travel_deg,
            reversal_count=self.reversal_count,
        )
