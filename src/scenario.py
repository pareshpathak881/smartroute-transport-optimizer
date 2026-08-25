from typing import Dict, List, Optional

from src.models import Bus, OptimizationConstraints, OptimizationResult, Stop
from src.optimizer import optimize_transport


class Scenario:
    def __init__(
        self,
        scenario_id: int,
        name: str,
        stops: List[Stop],
        buses: List[Bus],
        constraints: OptimizationConstraints,
        college_lat: float = 0.0,
        college_lon: float = 0.0,
        base_run_id: Optional[int] = None,
    ):
        self.scenario_id = scenario_id
        self.name = name
        self.stops = stops
        self.buses = buses
        self.constraints = constraints
        self.college_lat = college_lat
        self.college_lon = college_lon
        self.base_run_id = base_run_id

    def run(self) -> OptimizationResult:
        return optimize_transport(
            self.stops,
            self.buses,
            self.constraints,
            self.college_lat,
            self.college_lon,
        )
