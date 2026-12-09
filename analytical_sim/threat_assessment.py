"""Explainable advisory maritime threat assessment based on CPA/TCPA and uncertainty.

All outputs are strictly ADVISORY research metrics intended for sensor scheduling
prioritization and situational awareness, NOT autonomous collision avoidance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Sequence

from analytical_sim.config import ThreatConfig
from analytical_sim.cpa_tcpa import CPAResult, compute_cpa_tcpa
from analytical_sim.tracking import TrackState


@dataclass(frozen=True)
class AdvisoryThreatAssessment:
    """Explainable advisory threat score and contributing components for a tracked vessel."""

    vessel_id: str
    advisory_score: float          # Normalized [0, 1]
    advisory_level: str            # "LOW", "MODERATE", "ELEVATED", "HIGH"
    dcpa_component: float          # Normalized [0, 1]
    tcpa_component: float          # Normalized [0, 1]
    uncertainty_component: float   # Normalized [0, 1]
    cpa: CPAResult
    position_uncertainty_m: float
    advisory_only: bool = True


def _normalize_dcpa(dcpa_m: float, critical_m: float, warning_m: float) -> float:
    if dcpa_m <= critical_m:
        return 1.0
    if dcpa_m >= warning_m:
        return 0.0
    return float((warning_m - dcpa_m) / (warning_m - critical_m))


def _normalize_tcpa(tcpa_s: float, is_approaching: bool, horizon_s: float) -> float:
    if not is_approaching:
        return 0.0
    if tcpa_s <= 0.0:
        return 1.0
    if tcpa_s >= horizon_s:
        return 0.0
    return float(1.0 - tcpa_s / horizon_s)


def assess_track_threat(
    track: TrackState,
    own_pos_m: Sequence[float],
    own_vel_mps: Sequence[float],
    config: ThreatConfig,
) -> AdvisoryThreatAssessment:
    """Compute an explainable advisory threat score for a single vessel track."""
    cpa = compute_cpa_tcpa(
        own_pos_m=own_pos_m,
        own_vel_mps=own_vel_mps,
        target_pos_m=track.position_m,
        target_vel_mps=track.velocity_mps,
    )

    # Conservative DCPA accounts for 1-sigma track position uncertainty
    pos_unc = track.position_uncertainty_m
    effective_dcpa = max(0.0, cpa.dcpa_m - pos_unc)
    dcpa_comp = _normalize_dcpa(effective_dcpa, config.dcpa_critical_m, config.dcpa_warning_m)
    tcpa_comp = _normalize_tcpa(cpa.tcpa_s, cpa.is_approaching, config.tcpa_warning_horizon_s)
    # Normalize uncertainty against warning distance scale
    unc_comp = min(1.0, pos_unc / max(1.0, config.dcpa_critical_m))

    w_sum = config.weight_dcpa + config.weight_tcpa + config.weight_uncertainty
    raw_score = (
        config.weight_dcpa * dcpa_comp
        + config.weight_tcpa * tcpa_comp
        + config.weight_uncertainty * unc_comp
    ) / w_sum

    # If target is clearly diverging and outside critical zone, cap advisory score
    if not cpa.is_approaching and cpa.current_range_m > config.dcpa_warning_m:
        raw_score *= 0.25

    score = max(0.0, min(1.0, float(raw_score)))
    if score >= 0.75:
        level = "HIGH"
    elif score >= 0.50:
        level = "ELEVATED"
    elif score >= 0.25:
        level = "MODERATE"
    else:
        level = "LOW"

    return AdvisoryThreatAssessment(
        vessel_id=track.vessel_id,
        advisory_score=score,
        advisory_level=level,
        dcpa_component=dcpa_comp,
        tcpa_component=tcpa_comp,
        uncertainty_component=unc_comp,
        cpa=cpa,
        position_uncertainty_m=pos_unc,
        advisory_only=True,
    )


def assess_all_tracks(
    tracks: Dict[str, TrackState],
    own_pos_m: Sequence[float],
    own_vel_mps: Sequence[float],
    config: ThreatConfig,
) -> Dict[str, AdvisoryThreatAssessment]:
    """Evaluate advisory threat scores for all active tracks."""
    return {
        vid: assess_track_threat(trk, own_pos_m, own_vel_mps, config)
        for vid, trk in tracks.items()
        if not trk.is_stale
    }
