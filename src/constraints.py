from typing import Dict, List, Optional, Tuple

from src.models import Bus, OptimizationConstraints, OptimizationResult, Stop, Assignment
from src.route_estimator import estimate_route_distance


def validate_post_solution_constraints(
    result: OptimizationResult,
    buses: List[Bus],
    stops: List[Stop],
    constraints: OptimizationConstraints,
    college_lat: float,
    college_lon: float,
    matrix: Optional[Dict[Tuple[int, int], float]] = None,
) -> Tuple[bool, Optional[str]]:
    if result.status != "Optimal":
        return False, result.message or "Solver did not find an optimal solution."

    bus_map = {b.bus_id: b for b in buses}
    stop_map = {s.stop_id: s for s in stops}

    bus_assignments: Dict[int, List[Assignment]] = {}
    for a in result.assignments:
        bus_assignments.setdefault(a.bus_id, []).append(a)

    for bus_id, assignments in bus_assignments.items():
        bus = bus_map.get(bus_id)
        if not bus:
            return False, f"Assignment references unknown bus {bus_id}."
        assigned_stops = [stop_map[a.stop_id] for a in assignments if a.stop_id in stop_map]
        route_distance = estimate_route_distance(college_lat, college_lon, assigned_stops, matrix)
        if constraints.max_route_distance is not None and route_distance > constraints.max_route_distance:
            return False, (
                f"Bus {bus.bus_name} estimated route distance {route_distance:.2f} km exceeds "
                f"configured maximum {constraints.max_route_distance} km."
            )
    return True, None
