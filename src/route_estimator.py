import random
from typing import Dict, List, Optional, Tuple

from src.models import Stop, Bus
from src.utils import haversine_distance


def _nearest_neighbor_route(
    college_lat: float,
    college_lon: float,
    stops: List[Stop],
    matrix: Optional[Dict[Tuple[int, int], float]] = None,
    seed: int = 42,
) -> List[Stop]:
    if not stops:
        return []
    rng = random.Random(seed)
    unvisited = stops[:]
    route: List[Stop] = []
    current_lat = college_lat
    current_lon = college_lon
    while unvisited:
        best_idx = 0
        best_dist = float("inf")
        for idx, stop in enumerate(unvisited):
            if matrix and (0, stop.stop_id) in matrix:
                d = matrix[(0, stop.stop_id)]
            elif stop.latitude is not None and stop.longitude is not None:
                d = haversine_distance(current_lat, current_lon, stop.latitude, stop.longitude)
            else:
                d = stop.distance_to_college if stop.distance_to_college is not None else float("inf")
            if d < best_dist:
                best_dist = d
                best_idx = idx
        chosen = unvisited.pop(best_idx)
        route.append(chosen)
        if chosen.latitude is not None and chosen.longitude is not None:
            current_lat = chosen.latitude
            current_lon = chosen.longitude
    return route


def estimate_route_distance(
    college_lat: float,
    college_lon: float,
    assigned_stops: List[Stop],
    matrix: Optional[Dict[Tuple[int, int], float]] = None,
    seed: int = 42,
) -> float:
    route = _nearest_neighbor_route(college_lat, college_lon, assigned_stops, matrix, seed)
    total = 0.0
    prev_lat = college_lat
    prev_lon = college_lon
    for stop in route:
        if matrix and (0, stop.stop_id) in matrix:
            total += matrix[(0, stop.stop_id)]
        elif stop.latitude is not None and stop.longitude is not None:
            total += haversine_distance(prev_lat, prev_lon, stop.latitude, stop.longitude)
        else:
            total += stop.distance_to_college if stop.distance_to_college is not None else 0.0
        if stop.latitude is not None and stop.longitude is not None:
            prev_lat = stop.latitude
            prev_lon = stop.longitude
    if route and matrix and (0, 0) in matrix:
        total += matrix[(0, 0)]
    elif route and college_lat is not None and college_lon is not None:
        last = route[-1]
        if last.latitude is not None and last.longitude is not None:
            total += haversine_distance(last.latitude, last.longitude, college_lat, college_lon)
    return total


def compute_bus_routes(
    college_lat: float,
    college_lon: float,
    assignments: Dict[int, List[Stop]],
    matrix: Optional[Dict[Tuple[int, int], float]] = None,
    seed: int = 42,
) -> Dict[int, Tuple[List[Stop], float]]:
    routes: Dict[int, Tuple[List[Stop], float]] = {}
    for bus_id, stops in assignments.items():
        route = _nearest_neighbor_route(college_lat, college_lon, stops, matrix, seed)
        distance = estimate_route_distance(college_lat, college_lon, stops, matrix, seed)
        routes[bus_id] = (route, distance)
    return routes
