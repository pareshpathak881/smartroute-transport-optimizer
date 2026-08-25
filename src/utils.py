import math
from typing import Dict, List, Optional, Tuple

from src.models import Stop, Bus


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def validate_stops(stops: List[Stop]) -> List[str]:
    errors = []
    if not stops:
        errors.append("No stops provided.")
        return errors
    for stop in stops:
        if not stop.stop_name:
            errors.append(f"Stop {stop.stop_id} has empty name.")
        if stop.student_count < 0:
            errors.append(f"Stop {stop.stop_id} has negative student count.")
        if stop.latitude is None or stop.longitude is None:
            if stop.distance_to_college is None:
                errors.append(
                    f"Stop {stop.stop_id} missing both coordinates and distance_to_college."
                )
    return errors


def validate_buses(buses: List[Bus]) -> List[str]:
    errors = []
    if not buses:
        errors.append("No buses provided.")
        return errors
    for bus in buses:
        if not bus.bus_name:
            errors.append(f"Bus {bus.bus_id} has empty name.")
        if bus.capacity <= 0:
            errors.append(f"Bus {bus.bus_id} has non-positive capacity.")
        if bus.cost_per_km < 0:
            errors.append(f"Bus {bus.bus_id} has negative cost_per_km.")
    return errors


def validate_optimization_input(
    stops: List[Stop], buses: List[Bus], constraints: "OptimizationConstraints"
) -> List[str]:
    from src.models import OptimizationConstraints

    errors = []
    errors.extend(validate_stops(stops))
    errors.extend(validate_buses(buses))
    active_stops = [s for s in stops if s.active]
    available_buses = [b for b in buses if b.available and b.active]
    if not active_stops:
        errors.append("No active stops to optimize.")
    if not available_buses:
        errors.append("No available buses to optimize.")
    if constraints.min_utilization is not None and (
        constraints.min_utilization < 0 or constraints.min_utilization > 100
    ):
        errors.append("Minimum utilization must be between 0 and 100.")
    if constraints.max_route_distance is not None and constraints.max_route_distance <= 0:
        errors.append("Maximum route distance must be positive.")
    return errors


def build_distance_matrix(stops: List[Stop]) -> Dict[Tuple[int, int], float]:
    matrix: Dict[Tuple[int, int], float] = {}
    for i, s1 in enumerate(stops):
        for j, s2 in enumerate(stops):
            if s1.latitude is not None and s1.longitude is not None and s2.latitude is not None and s2.longitude is not None:
                dist = haversine_distance(s1.latitude, s1.longitude, s2.latitude, s2.longitude)
            elif s1.distance_to_college is not None and s2.distance_to_college is not None:
                dist = abs(s1.distance_to_college - s2.distance_to_college)
            else:
                dist = 0.0
            matrix[(s1.stop_id, s2.stop_id)] = dist
    return matrix


def estimate_total_students(stops: List[Stop]) -> int:
    return sum(s.student_count for s in stops if s.active)


def estimate_total_capacity(buses: List[Bus]) -> int:
    return sum(b.capacity for b in buses if b.available and b.active)


def format_currency(value: float) -> str:
    return f"₹{value:,.2f}"
