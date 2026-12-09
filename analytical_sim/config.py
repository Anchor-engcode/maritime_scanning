"""Configuration dataclasses, YAML loading, and physical/type validation."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import yaml


class ConfigValidationError(ValueError):
    """Raised when a configuration file violates type or physical constraints."""


def _require_number(val: Any, name: str, *, gt: Optional[float] = None,
                    ge: Optional[float] = None, lt: Optional[float] = None,
                    le: Optional[float] = None) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ConfigValidationError(f"Parameter '{name}' must be a number, got {type(val).__name__}.")
    fval = float(val)
    if gt is not None and not (fval > gt):
        raise ConfigValidationError(f"Parameter '{name}' must be > {gt}, got {fval}.")
    if ge is not None and not (fval >= ge):
        raise ConfigValidationError(f"Parameter '{name}' must be >= {ge}, got {fval}.")
    if lt is not None and not (fval < lt):
        raise ConfigValidationError(f"Parameter '{name}' must be < {lt}, got {fval}.")
    if le is not None and not (fval <= le):
        raise ConfigValidationError(f"Parameter '{name}' must be <= {le}, got {fval}.")
    return fval


def _require_int(val: Any, name: str, *, ge: Optional[int] = None, le: Optional[int] = None) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ConfigValidationError(f"Parameter '{name}' must be an integer, got {type(val).__name__}.")
    if ge is not None and val < ge:
        raise ConfigValidationError(f"Parameter '{name}' must be >= {ge}, got {val}.")
    if le is not None and val > le:
        raise ConfigValidationError(f"Parameter '{name}' must be <= {le}, got {val}.")
    return val


@dataclass
class SimulationConfig:
    dt_s: float = 0.1
    duration_s: float = 120.0
    seed: int = 42
    world_radius_m: float = 3000.0
    own_position_m: Tuple[float, float] = (0.0, 0.0)
    own_velocity_mps: Tuple[float, float] = (0.0, 0.0)

    def validate(self) -> None:
        _require_number(self.dt_s, "simulation.dt_s", gt=0.0, le=10.0)
        _require_number(self.duration_s, "simulation.duration_s", gt=0.0)
        if self.dt_s > self.duration_s:
            raise ConfigValidationError("simulation.dt_s cannot exceed simulation.duration_s.")
        _require_int(self.seed, "simulation.seed", ge=0)
        _require_number(self.world_radius_m, "simulation.world_radius_m", gt=0.0)
        if len(self.own_position_m) != 2 or len(self.own_velocity_mps) != 2:
            raise ConfigValidationError("own_position_m and own_velocity_mps must be 2D vectors.")


@dataclass
class SensorConfig:
    horizontal_fov_deg: float = 60.0
    max_range_m: float = 2500.0
    min_range_m: float = 15.0
    base_detection_prob: float = 0.92
    range_decay_factor: float = 0.18
    bearing_noise_std_deg: float = 0.35
    range_noise_std_m: float = 12.0
    num_sectors: int = 12

    def validate(self) -> None:
        _require_number(self.horizontal_fov_deg, "sensor.horizontal_fov_deg", gt=0.0, le=360.0)
        _require_number(self.max_range_m, "sensor.max_range_m", gt=0.0)
        _require_number(self.min_range_m, "sensor.min_range_m", ge=0.0, lt=self.max_range_m)
        _require_number(self.base_detection_prob, "sensor.base_detection_prob", ge=0.0, le=1.0)
        _require_number(self.range_decay_factor, "sensor.range_decay_factor", ge=0.0, le=1.0)
        _require_number(self.bearing_noise_std_deg, "sensor.bearing_noise_std_deg", ge=0.0)
        _require_number(self.range_noise_std_m, "sensor.range_noise_std_m", ge=0.0)
        _require_int(self.num_sectors, "sensor.num_sectors", ge=2, le=360)


@dataclass
class ArchitecturesConfig:
    fixed_azimuth_deg: float = 0.0
    multi_fixed_count: int = 6
    multi_fixed_spacing_deg: float = 60.0
    constant_rate_deg_per_s: float = 60.0

    def validate(self) -> None:
        _require_number(self.fixed_azimuth_deg, "architectures.fixed_azimuth_deg")
        _require_int(self.multi_fixed_count, "architectures.multi_fixed_count", ge=1, le=36)
        _require_number(self.multi_fixed_spacing_deg, "architectures.multi_fixed_spacing_deg", gt=0.0, le=360.0)
        _require_number(self.constant_rate_deg_per_s, "architectures.constant_rate_deg_per_s", gt=0.0)


@dataclass
class ActuatorProfileConfig:
    name: str = "direct_drive_bldc"
    max_velocity_deg_s: float = 90.0
    max_acceleration_deg_s2: float = 180.0
    settling_time_s: float = 0.18
    backlash_deg: float = 0.05
    reversal_delay_s: float = 0.06
    inertia_kg_m2: float = 0.085
    coulomb_friction_nm: float = 0.12
    viscous_friction_nm_s_rad: float = 0.04
    aero_drag_coeff_nm_s2_rad2: float = 0.015
    motor_efficiency: float = 0.82
    quiescent_power_w: float = 6.0
    continuous_rotation: bool = True
    min_angle_deg: float = -180.0
    max_angle_deg: float = 180.0

    def validate(self) -> None:
        _require_number(self.max_velocity_deg_s, f"actuator.{self.name}.max_velocity_deg_s", gt=0.0)
        _require_number(self.max_acceleration_deg_s2, f"actuator.{self.name}.max_acceleration_deg_s2", gt=0.0)
        _require_number(self.settling_time_s, f"actuator.{self.name}.settling_time_s", ge=0.0)
        _require_number(self.backlash_deg, f"actuator.{self.name}.backlash_deg", ge=0.0, le=30.0)
        _require_number(self.reversal_delay_s, f"actuator.{self.name}.reversal_delay_s", ge=0.0)
        _require_number(self.inertia_kg_m2, f"actuator.{self.name}.inertia_kg_m2", gt=0.0)
        _require_number(self.coulomb_friction_nm, f"actuator.{self.name}.coulomb_friction_nm", ge=0.0)
        _require_number(self.viscous_friction_nm_s_rad, f"actuator.{self.name}.viscous_friction_nm_s_rad", ge=0.0)
        _require_number(self.aero_drag_coeff_nm_s2_rad2, f"actuator.{self.name}.aero_drag_coeff_nm_s2_rad2", ge=0.0)
        _require_number(self.motor_efficiency, f"actuator.{self.name}.motor_efficiency", gt=0.0, le=1.0)
        _require_number(self.quiescent_power_w, f"actuator.{self.name}.quiescent_power_w", ge=0.0)
        if not self.continuous_rotation and self.min_angle_deg >= self.max_angle_deg:
            raise ConfigValidationError(
                f"Non-continuous actuator '{self.name}' requires min_angle_deg < max_angle_deg."
            )


@dataclass
class TrackingConfig:
    process_noise_std_mps2: float = 0.15
    initial_pos_std_m: float = 25.0
    initial_vel_std_mps: float = 5.0
    track_coast_timeout_s: float = 45.0

    def validate(self) -> None:
        _require_number(self.process_noise_std_mps2, "tracking.process_noise_std_mps2", ge=0.0)
        _require_number(self.initial_pos_std_m, "tracking.initial_pos_std_m", gt=0.0)
        _require_number(self.initial_vel_std_mps, "tracking.initial_vel_std_mps", gt=0.0)
        _require_number(self.track_coast_timeout_s, "tracking.track_coast_timeout_s", gt=0.0)


@dataclass
class ThreatConfig:
    dcpa_critical_m: float = 250.0
    dcpa_warning_m: float = 800.0
    tcpa_warning_horizon_s: float = 180.0
    weight_dcpa: float = 0.45
    weight_tcpa: float = 0.35
    weight_uncertainty: float = 0.20

    def validate(self) -> None:
        _require_number(self.dcpa_critical_m, "threat.dcpa_critical_m", gt=0.0)
        _require_number(self.dcpa_warning_m, "threat.dcpa_warning_m", gt=self.dcpa_critical_m)
        _require_number(self.tcpa_warning_horizon_s, "threat.tcpa_warning_horizon_s", gt=0.0)
        wsum = (
            _require_number(self.weight_dcpa, "threat.weight_dcpa", ge=0.0)
            + _require_number(self.weight_tcpa, "threat.weight_tcpa", ge=0.0)
            + _require_number(self.weight_uncertainty, "threat.weight_uncertainty", ge=0.0)
        )
        if wsum <= 0.0:
            raise ConfigValidationError("Threat assessment weights must sum to a positive value.")


@dataclass
class SchedulerConfig:
    dwell_time_s: float = 0.40
    weight_threat: float = 0.50
    weight_uncertainty: float = 0.25
    weight_staleness: float = 0.25
    max_staleness_cap_s: float = 15.0
    slew_cost_weight: float = 0.15
    reversal_penalty: float = 0.10
    staleness_normalization_s: float = 12.0

    def validate(self) -> None:
        _require_number(self.dwell_time_s, "scheduler.dwell_time_s", ge=0.0)
        _require_number(self.weight_threat, "scheduler.weight_threat", ge=0.0)
        _require_number(self.weight_uncertainty, "scheduler.weight_uncertainty", ge=0.0)
        _require_number(self.weight_staleness, "scheduler.weight_staleness", ge=0.0)
        if (self.weight_threat + self.weight_uncertainty + self.weight_staleness) <= 0.0:
            raise ConfigValidationError("Scheduler priority weights must sum to > 0.")
        _require_number(self.max_staleness_cap_s, "scheduler.max_staleness_cap_s", gt=0.0)
        _require_number(self.slew_cost_weight, "scheduler.slew_cost_weight", ge=0.0)
        _require_number(self.reversal_penalty, "scheduler.reversal_penalty", ge=0.0)
        _require_number(self.staleness_normalization_s, "scheduler.staleness_normalization_s", gt=0.0)


@dataclass
class ManeuverSpec:
    time_s: float
    new_heading_deg: float
    new_speed_mps: Optional[float] = None

    def validate(self) -> None:
        _require_number(self.time_s, "maneuver.time_s", ge=0.0)
        _require_number(self.new_heading_deg, "maneuver.new_heading_deg")
        if self.new_speed_mps is not None:
            _require_number(self.new_speed_mps, "maneuver.new_speed_mps", ge=0.0)


@dataclass
class VesselSpec:
    vessel_id: str
    name: str
    initial_position_m: Tuple[float, float]
    speed_mps: float
    heading_deg: float
    maneuvers: List[ManeuverSpec] = field(default_factory=list)

    def validate(self) -> None:
        if not self.vessel_id or not isinstance(self.vessel_id, str):
            raise ConfigValidationError("vessel_id must be a non-empty string.")
        if len(self.initial_position_m) != 2:
            raise ConfigValidationError(f"Vessel '{self.vessel_id}' initial_position_m must have 2 elements.")
        _require_number(self.initial_position_m[0], f"vessel.{self.vessel_id}.x")
        _require_number(self.initial_position_m[1], f"vessel.{self.vessel_id}.y")
        _require_number(self.speed_mps, f"vessel.{self.vessel_id}.speed_mps", ge=0.0, le=60.0)
        _require_number(self.heading_deg, f"vessel.{self.vessel_id}.heading_deg")
        for m in self.maneuvers:
            m.validate()


@dataclass
class OcclusionZone:
    name: str
    azimuth_start_deg: float
    azimuth_end_deg: float
    min_range_m: float = 0.0

    def validate(self) -> None:
        _require_number(self.azimuth_start_deg, f"occlusion.{self.name}.azimuth_start_deg")
        _require_number(self.azimuth_end_deg, f"occlusion.{self.name}.azimuth_end_deg")
        _require_number(self.min_range_m, f"occlusion.{self.name}.min_range_m", ge=0.0)


@dataclass
class ProceduralVesselsConfig:
    count: int = 0
    min_range_m: float = 800.0
    max_range_m: float = 2200.0
    min_speed_mps: float = 4.0
    max_speed_mps: float = 14.0
    inbound_fraction: float = 0.6

    def validate(self) -> None:
        _require_int(self.count, "procedural_vessels.count", ge=0, le=500)
        _require_number(self.min_range_m, "procedural_vessels.min_range_m", gt=0.0)
        _require_number(self.max_range_m, "procedural_vessels.max_range_m", gt=self.min_range_m)
        _require_number(self.min_speed_mps, "procedural_vessels.min_speed_mps", ge=0.0)
        _require_number(self.max_speed_mps, "procedural_vessels.max_speed_mps", ge=self.min_speed_mps)
        _require_number(self.inbound_fraction, "procedural_vessels.inbound_fraction", ge=0.0, le=1.0)


@dataclass
class ScenarioConfig:
    name: str = "unnamed_scenario"
    description: str = ""
    vessels: List[VesselSpec] = field(default_factory=list)
    occlusions: List[OcclusionZone] = field(default_factory=list)
    procedural_vessels: Optional[ProceduralVesselsConfig] = None

    def validate(self) -> None:
        if not self.name:
            raise ConfigValidationError("Scenario name must be non-empty.")
        ids = set()
        for v in self.vessels:
            v.validate()
            if v.vessel_id in ids:
                raise ConfigValidationError(f"Duplicate vessel_id '{v.vessel_id}' in scenario '{self.name}'.")
            ids.add(v.vessel_id)
        for o in self.occlusions:
            o.validate()
        if self.procedural_vessels is not None:
            self.procedural_vessels.validate()
        total = len(self.vessels) + (self.procedural_vessels.count if self.procedural_vessels else 0)
        if total == 0:
            raise ConfigValidationError(f"Scenario '{self.name}' defines zero vessels.")


@dataclass
class ExperimentConfig:
    simulation: SimulationConfig
    sensor: SensorConfig
    architectures: ArchitecturesConfig
    actuator: ActuatorProfileConfig
    actuator_profiles: Dict[str, ActuatorProfileConfig]
    tracking: TrackingConfig
    threat_assessment: ThreatConfig
    scheduler: SchedulerConfig
    scenario: ScenarioConfig

    def validate(self) -> None:
        self.simulation.validate()
        self.sensor.validate()
        self.architectures.validate()
        self.actuator.validate()
        for prof in self.actuator_profiles.values():
            prof.validate()
        self.tracking.validate()
        self.threat_assessment.validate()
        self.scheduler.validate()
        self.scenario.validate()
        if self.architectures.constant_rate_deg_per_s > self.actuator.max_velocity_deg_s:
            raise ConfigValidationError(
                f"architectures.constant_rate_deg_per_s ({self.architectures.constant_rate_deg_per_s}) "
                f"exceeds active actuator max_velocity_deg_s ({self.actuator.max_velocity_deg_s})."
            )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise ConfigValidationError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ConfigValidationError(f"Configuration file {path} must parse to a YAML mapping.")
    return data


def load_experiment_config(
    baseline_path: str | Path,
    scenario_path: str | Path,
    actuator_profile_override: Optional[str] = None,
    seed_override: Optional[int] = None,
) -> ExperimentConfig:
    """Load and validate a combined baseline + scenario configuration."""
    base_data = _load_yaml(Path(baseline_path))
    scen_data = _load_yaml(Path(scenario_path))

    sim_raw = dict(base_data.get("simulation", {}))
    sim_raw.update(scen_data.get("simulation", {}))
    if seed_override is not None:
        sim_raw["seed"] = seed_override
    sim_cfg = SimulationConfig(
        dt_s=sim_raw.get("dt_s", 0.1),
        duration_s=sim_raw.get("duration_s", 120.0),
        seed=sim_raw.get("seed", 42),
        world_radius_m=sim_raw.get("world_radius_m", 3000.0),
        own_position_m=tuple(sim_raw.get("own_position_m", [0.0, 0.0])),
        own_velocity_mps=tuple(sim_raw.get("own_velocity_mps", [0.0, 0.0])),
    )

    sensor_cfg = SensorConfig(**base_data.get("sensor", {}))
    arch_cfg = ArchitecturesConfig(**base_data.get("architectures", {}))

    act_raw = base_data.get("actuator", {})
    profiles_raw = act_raw.get("profiles", {})
    if not profiles_raw:
        raise ConfigValidationError("Baseline config must define at least one actuator profile.")
    profiles: Dict[str, ActuatorProfileConfig] = {}
    for pname, pvals in profiles_raw.items():
        profiles[pname] = ActuatorProfileConfig(name=pname, **pvals)

    active_name = actuator_profile_override or act_raw.get("active_profile", next(iter(profiles)))
    if active_name not in profiles:
        raise ConfigValidationError(
            f"Unknown actuator profile '{active_name}'. Available: {sorted(profiles.keys())}."
        )

    tracking_cfg = TrackingConfig(**base_data.get("tracking", {}))
    threat_cfg = ThreatConfig(**base_data.get("threat_assessment", {}))
    sched_cfg = SchedulerConfig(**base_data.get("scheduler", {}))

    vessels: List[VesselSpec] = []
    for vraw in scen_data.get("vessels", []):
        maneuvers = [ManeuverSpec(**m) for m in vraw.get("maneuvers", [])]
        vessels.append(
            VesselSpec(
                vessel_id=vraw["vessel_id"],
                name=vraw.get("name", vraw["vessel_id"]),
                initial_position_m=tuple(vraw["initial_position_m"]),
                speed_mps=vraw["speed_mps"],
                heading_deg=vraw["heading_deg"],
                maneuvers=maneuvers,
            )
        )

    occlusions = [OcclusionZone(**o) for o in scen_data.get("occlusions", [])]
    proc_raw = scen_data.get("procedural_vessels")
    proc_cfg = ProceduralVesselsConfig(**proc_raw) if proc_raw else None

    scen_cfg = ScenarioConfig(
        name=scen_data.get("name", Path(scenario_path).stem),
        description=scen_data.get("description", ""),
        vessels=vessels,
        occlusions=occlusions,
        procedural_vessels=proc_cfg,
    )

    exp_cfg = ExperimentConfig(
        simulation=sim_cfg,
        sensor=sensor_cfg,
        architectures=arch_cfg,
        actuator=profiles[active_name],
        actuator_profiles=profiles,
        tracking=tracking_cfg,
        threat_assessment=threat_cfg,
        scheduler=sched_cfg,
        scenario=scen_cfg,
    )
    exp_cfg.validate()
    return exp_cfg
