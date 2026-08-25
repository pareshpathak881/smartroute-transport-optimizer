import time
from typing import Dict, List

import pulp

from src.models import Assignment, Bus, OptimizationConstraints, OptimizationResult, Stop
from src.utils import validate_optimization_input


def _stop_distance(stop: Stop) -> float:
    return float(stop.distance_to_college or 0.0)


def _build_result(
    status: str,
    assignments: List[Assignment],
    buses: List[Bus],
    solver_time: float,
    message: str | None = None,
) -> OptimizationResult:
    bus_map = {bus.bus_id: bus for bus in buses}
    bus_assignments: Dict[int, List[Assignment]] = {}
    for assignment in assignments:
        bus_assignments.setdefault(assignment.bus_id, []).append(assignment)

    utilizations = []
    unused_capacity = 0
    for bus_id, items in bus_assignments.items():
        bus = bus_map[bus_id]
        students = sum(item.student_count for item in items)
        utilizations.append((students / bus.capacity) * 100 if bus.capacity else 0.0)
        unused_capacity += max(0, bus.capacity - students)

    return OptimizationResult(
        status=status,
        total_cost=sum(item.cost for item in assignments),
        total_distance=sum(item.distance for item in assignments),
        buses_used=len(bus_assignments),
        average_utilization=sum(utilizations) / len(utilizations) if utilizations else 0.0,
        assignments=assignments,
        unused_capacity=unused_capacity,
        solver_time=solver_time,
        message=message,
    )


def _greedy_fallback(stops: List[Stop], buses: List[Bus]) -> OptimizationResult:
    assignments: List[Assignment] = []
    remaining = {bus.bus_id: bus.capacity for bus in buses}
    ordered_stops = sorted(stops, key=lambda stop: stop.student_count, reverse=True)
    ordered_buses = sorted(buses, key=lambda bus: (-bus.capacity, bus.cost_per_km))

    for stop in ordered_stops:
        for bus in ordered_buses:
            if remaining[bus.bus_id] >= stop.student_count:
                distance = _stop_distance(stop)
                assignments.append(
                    Assignment(
                        bus_id=bus.bus_id,
                        stop_id=stop.stop_id,
                        student_count=stop.student_count,
                        distance=distance,
                        cost=distance * bus.cost_per_km,
                    )
                )
                remaining[bus.bus_id] -= stop.student_count
                break
        else:
            return OptimizationResult(
                status="Infeasible",
                total_cost=0.0,
                total_distance=0.0,
                buses_used=0,
                average_utilization=0.0,
                assignments=[],
                unused_capacity=0,
                solver_time=0.0,
                message="No available bus capacity can cover all active stops.",
            )

    return _build_result(
        "Optimal (Heuristic)",
        assignments,
        ordered_buses,
        0.0,
        "CBC could not prove an optimal solution, so SmartRoute used the capacity-aware heuristic.",
    )


def optimize_transport(
    stops: List[Stop],
    buses: List[Bus],
    constraints: OptimizationConstraints,
    college_lat: float = 0.0,
    college_lon: float = 0.0,
) -> OptimizationResult:
    errors = validate_optimization_input(stops, buses, constraints)
    if errors:
        return OptimizationResult(
            status="Infeasible",
            total_cost=0.0,
            total_distance=0.0,
            buses_used=0,
            average_utilization=0.0,
            assignments=[],
            unused_capacity=0,
            solver_time=0.0,
            message="; ".join(errors),
        )

    active_stops = [stop for stop in stops if stop.active]
    available_buses = [bus for bus in buses if bus.available and bus.active]

    total_students = sum(stop.student_count for stop in active_stops)
    total_capacity = sum(bus.capacity for bus in available_buses)
    if total_students > total_capacity:
        return OptimizationResult(
            status="Infeasible",
            total_cost=0.0,
            total_distance=0.0,
            buses_used=0,
            average_utilization=0.0,
            assignments=[],
            unused_capacity=0,
            solver_time=0.0,
            message=f"Demand is {total_students} students, but available capacity is only {total_capacity}.",
        )

    stop_ids = [stop.stop_id for stop in active_stops]
    bus_ids = [bus.bus_id for bus in available_buses]
    stop_map = {stop.stop_id: stop for stop in active_stops}
    bus_map = {bus.bus_id: bus for bus in available_buses}

    problem = pulp.LpProblem("SmartRoute", pulp.LpMinimize)
    assign = pulp.LpVariable.dicts("assign", (bus_ids, stop_ids), cat=pulp.LpBinary)
    use_bus = pulp.LpVariable.dicts("use_bus", bus_ids, cat=pulp.LpBinary)

    objective_terms = []
    for bus_id in bus_ids:
        bus = bus_map[bus_id]
        assigned_students = pulp.lpSum(
            assign[bus_id][stop_id] * stop_map[stop_id].student_count for stop_id in stop_ids
        )
        for stop_id in stop_ids:
            stop = stop_map[stop_id]
            distance = _stop_distance(stop)
            cost = distance * bus.cost_per_km
            objective_terms.append(constraints.cost_weight * cost * assign[bus_id][stop_id])
            objective_terms.append(constraints.distance_weight * distance * assign[bus_id][stop_id])
        objective_terms.append(constraints.extra_bus_penalty * use_bus[bus_id])
        objective_terms.append(
            constraints.utilization_weight
            * constraints.unused_capacity_penalty
            * (bus.capacity * use_bus[bus_id] - assigned_students)
        )

    problem += pulp.lpSum(objective_terms)

    for stop_id in stop_ids:
        problem += pulp.lpSum(assign[bus_id][stop_id] for bus_id in bus_ids) == 1

    for bus_id in bus_ids:
        bus = bus_map[bus_id]
        assigned_students = pulp.lpSum(
            assign[bus_id][stop_id] * stop_map[stop_id].student_count for stop_id in stop_ids
        )
        problem += assigned_students <= bus.capacity * use_bus[bus_id]
        problem += pulp.lpSum(assign[bus_id][stop_id] for stop_id in stop_ids) >= use_bus[bus_id]

        if constraints.min_utilization is not None:
            problem += assigned_students >= bus.capacity * (constraints.min_utilization / 100) * use_bus[bus_id]

        if constraints.max_route_distance is not None:
            route_distance = pulp.lpSum(
                _stop_distance(stop_map[stop_id]) * assign[bus_id][stop_id] for stop_id in stop_ids
            )
            problem += route_distance <= constraints.max_route_distance * use_bus[bus_id]

    start_time = time.time()
    problem.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=30))
    solver_time = time.time() - start_time

    if pulp.LpStatus[problem.status] != "Optimal":
        return _greedy_fallback(active_stops, available_buses)

    assignments: List[Assignment] = []
    for bus_id in bus_ids:
        bus = bus_map[bus_id]
        for stop_id in stop_ids:
            value = pulp.value(assign[bus_id][stop_id])
            if value is not None and value > 0.5:
                stop = stop_map[stop_id]
                distance = _stop_distance(stop)
                assignments.append(
                    Assignment(
                        bus_id=bus_id,
                        stop_id=stop_id,
                        student_count=stop.student_count,
                        distance=distance,
                        cost=distance * bus.cost_per_km,
                    )
                )

    return _build_result("Optimal", assignments, available_buses, solver_time)
