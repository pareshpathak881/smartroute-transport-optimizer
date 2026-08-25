from typing import Dict, List

from src.models import Bus, OptimizationConstraints, OptimizationResult, Stop


def compute_current_plan_cost(
    stops: List[Stop],
    buses: List[Bus],
    current_allocations: Dict[int, List[int]],
    college_lat: float,
    college_lon: float,
) -> Dict[str, any]:
    stop_map = {s.stop_id: s for s in stops}
    bus_map = {b.bus_id: b for b in buses}
    total_cost = 0.0
    total_distance = 0.0
    total_students = 0
    buses_used = 0
    bus_details = []

    for bus_id, stop_ids in current_allocations.items():
        bus = bus_map.get(bus_id)
        if not bus:
            continue
        assigned = [stop_map[sid] for sid in stop_ids if sid in stop_map]
        if not assigned:
            continue
        buses_used += 1
        distance = sum(s.distance_to_college for s in assigned if s.distance_to_college is not None)
        cost = distance * bus.cost_per_km
        students = sum(s.student_count for s in assigned)
        total_cost += cost
        total_distance += distance
        total_students += students
        bus_details.append({
            "bus_id": bus_id,
            "bus_name": bus.bus_name,
            "capacity": bus.capacity,
            "assigned_students": students,
            "utilization": (students / bus.capacity * 100) if bus.capacity else 0,
            "distance": distance,
            "cost": cost,
            "stops": [s.stop_name for s in assigned],
        })

    avg_util = 0.0
    if bus_details:
        avg_util = sum(b["utilization"] for b in bus_details) / len(bus_details)

    return {
        "total_cost": total_cost,
        "total_distance": total_distance,
        "buses_used": buses_used,
        "average_utilization": avg_util,
        "unused_capacity": sum(
            b["capacity"] - b["assigned_students"] for b in bus_details if b["assigned_students"] <= b["capacity"]
        ),
        "bus_details": bus_details,
        "total_students": total_students,
    }


def compute_optimized_plan_cost(
    result: OptimizationResult,
    buses: List[Bus],
) -> Dict[str, any]:
    bus_map = {b.bus_id: b for b in buses}
    bus_details = []
    total_cost = result.total_cost
    total_distance = result.total_distance
    total_students = sum(a.student_count for a in result.assignments)
    buses_used = result.buses_used
    avg_util = result.average_utilization

    bus_assignments: Dict[int, List[any]] = {}
    for a in result.assignments:
        bus_assignments.setdefault(a.bus_id, []).append(a)

    for bus_id, assignments in bus_assignments.items():
        bus = bus_map.get(bus_id)
        if not bus:
            continue
        students = sum(a.student_count for a in assignments)
        distance = sum(a.distance for a in assignments)
        cost = sum(a.cost for a in assignments)
        bus_details.append({
            "bus_id": bus_id,
            "bus_name": bus.bus_name,
            "capacity": bus.capacity,
            "assigned_students": students,
            "utilization": (students / bus.capacity * 100) if bus.capacity else 0,
            "distance": distance,
            "cost": cost,
            "stops": [f"Stop {a.stop_id}" for a in assignments],
        })

    return {
        "total_cost": total_cost,
        "total_distance": total_distance,
        "buses_used": buses_used,
        "average_utilization": avg_util,
        "unused_capacity": result.unused_capacity,
        "bus_details": bus_details,
        "total_students": total_students,
    }
