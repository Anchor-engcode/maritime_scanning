"""Closest Point of Approach (CPA) and Time to CPA (TCPA) calculations.

Mathematical Formulation:
Let own-ship / station position and velocity be p_o, v_o in R^2,
and target position and velocity be p_t, v_t in R^2.
Define relative position r = p_t - p_o and relative velocity v_r = v_t - v_o.

The squared separation at time t >= 0 is:
    d^2(t) = ||r + v_r * t||^2 = ||r||^2 + 2 (r . v_r) t + ||v_r||^2 t^2

Minimizing d^2(t) with respect to t yields:
    t* = - (r . v_r) / ||v_r||^2   (for ||v_r|| > 0)

- If ||v_r|| <= eps: relative motion is stationary, so TCPA = 0.0 and DCPA = ||r||.
- If t* < 0: the vessels are diverging (closest approach occurred in the past),
  so future TCPA is clamped to 0.0, DCPA_future = ||r||, and is_approaching = False.
- Otherwise (t* >= 0): TCPA = t*, DCPA = ||r + v_r * t*||, and is_approaching = True.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class CPAResult:
    """Result of a 2D relative-motion CPA/TCPA computation."""

    dcpa_m: float
    tcpa_s: float
    raw_tcpa_s: float
    current_range_m: float
    relative_speed_mps: float
    closing_speed_mps: float
    is_approaching: bool
    cpa_relative_pos_m: tuple[float, float]


def compute_cpa_tcpa(
    own_pos_m: Sequence[float],
    own_vel_mps: Sequence[float],
    target_pos_m: Sequence[float],
    target_vel_mps: Sequence[float],
    eps: float = 1e-9,
) -> CPAResult:
    """Compute exact 2D DCPA and TCPA with safe handling of edge cases.

    Raises:
        ValueError: If any input vector does not have length 2 or contains NaN/Inf.
    """
    for name, vec in [
        ("own_pos_m", own_pos_m),
        ("own_vel_mps", own_vel_mps),
        ("target_pos_m", target_pos_m),
        ("target_vel_mps", target_vel_mps),
    ]:
        if len(vec) != 2:
            raise ValueError(f"'{name}' must be a 2D vector, got length {len(vec)}.")
        if not (math.isfinite(vec[0]) and math.isfinite(vec[1])):
            raise ValueError(f"'{name}' contains non-finite values: {vec}.")

    rx = float(target_pos_m[0]) - float(own_pos_m[0])
    ry = float(target_pos_m[1]) - float(own_pos_m[1])
    vx = float(target_vel_mps[0]) - float(own_vel_mps[0])
    vy = float(target_vel_mps[1]) - float(own_vel_mps[1])

    current_range = math.hypot(rx, ry)
    rel_speed_sq = vx * vx + vy * vy
    rel_speed = math.sqrt(rel_speed_sq)

    if rel_speed_sq <= eps:
        return CPAResult(
            dcpa_m=current_range,
            tcpa_s=0.0,
            raw_tcpa_s=0.0,
            current_range_m=current_range,
            relative_speed_mps=0.0,
            closing_speed_mps=0.0,
            is_approaching=False,
            cpa_relative_pos_m=(rx, ry),
        )

    dot_rv = rx * vx + ry * vy
    raw_tcpa = -dot_rv / rel_speed_sq
    closing_speed = -dot_rv / current_range if current_range > eps else 0.0

    if raw_tcpa <= 0.0:
        return CPAResult(
            dcpa_m=current_range,
            tcpa_s=0.0,
            raw_tcpa_s=raw_tcpa,
            current_range_m=current_range,
            relative_speed_mps=rel_speed,
            closing_speed_mps=closing_speed,
            is_approaching=False,
            cpa_relative_pos_m=(rx, ry),
        )

    cpa_x = rx + vx * raw_tcpa
    cpa_y = ry + vy * raw_tcpa
    dcpa = math.hypot(cpa_x, cpa_y)

    return CPAResult(
        dcpa_m=dcpa,
        tcpa_s=raw_tcpa,
        raw_tcpa_s=raw_tcpa,
        current_range_m=current_range,
        relative_speed_mps=rel_speed,
        closing_speed_mps=closing_speed,
        is_approaching=True,
        cpa_relative_pos_m=(cpa_x, cpa_y),
    )
