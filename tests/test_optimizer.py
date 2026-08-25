import math

import pytest

from src.models import Bus, OptimizationConstraints, Stop
from src.optimizer import optimize_transport
from src.utils import (
    build_distance_matrix,
    haversine_distance,
    validate_buses,
    validate_optimization_input,
    validate_stops,
)
from src.route_estimator import estimate_route_distance


def test_haversine_distance():
    dist = haversine_distance(0.0, 0.0, 0.0, 1.0)
    assert dist > 0
    assert dist < 200


def test_validate_stops_ok():
    stops = [Stop(stop_id=1, stop_name="A", student_count=10, distance_to_college=5.0, active=True)]
    assert validate_stops(stops) == []


def test_validate_stops_missing_distance():
    stops = [Stop(stop_id=1, stop_name="A", latitude=None, longitude=None, student_count=10, active=True)]
    assert any("missing both coordinates" in e for e in validate_stops(stops))


def test_validate_buses_ok():
    buses = [Bus(bus_id=1, bus_name="B1", capacity=40, cost_per_km=10.0, available=True)]
    assert validate_buses(buses) == []


def test_validate_buses_bad_capacity():
    buses = [Bus(bus_id=1, bus_name="B1", capacity=0, cost_per_km=10.0, available=True)]
    assert any("non-positive capacity" in e for e in validate_buses(buses))


def test_optimizer_all_stops_assigned():
    stops = [
        Stop(stop_id=1, stop_name="A", latitude=0.0, longitude=0.0, student_count=10, distance_to_college=10.0, active=True),
        Stop(stop_id=2, stop_name="B", latitude=0.0, longitude=1.0, student_count=15, distance_to_college=15.0, active=True),
    ]
    buses = [
        Bus(bus_id=1, bus_name="B1", capacity=50, cost_per_km=10.0, available=True),
    ]
    result = optimize_transport(stops, buses, OptimizationConstraints())
    assert result.status == "Optimal"
    assert len(result.assignments) == 2
    assigned_stops = {a.stop_id for a in result.assignments}
    assert assigned_stops == {1, 2}


def test_optimizer_capacity_not_exceeded():
    stops = [
        Stop(stop_id=1, stop_name="A", latitude=0.0, longitude=0.0, student_count=10, distance_to_college=10.0, active=True),
        Stop(stop_id=2, stop_name="B", latitude=0.0, longitude=1.0, student_count=15, distance_to_college=15.0, active=True),
    ]
    buses = [
        Bus(bus_id=1, bus_name="B1", capacity=20, cost_per_km=10.0, available=True),
    ]
    result = optimize_transport(stops, buses, OptimizationConstraints())
    if result.status == "Optimal":
        bus_assignments = {}
        for a in result.assignments:
            bus_assignments.setdefault(a.bus_id, []).append(a)
        for bus_id, assigns in bus_assignments.items():
            students = sum(a.student_count for a in assigns)
            assert students <= 20


def test_optimizer_unavailable_bus_excluded():
    stops = [
        Stop(stop_id=1, stop_name="A", latitude=0.0, longitude=0.0, student_count=10, distance_to_college=10.0, active=True),
    ]
    buses = [
        Bus(bus_id=1, bus_name="B1", capacity=50, cost_per_km=10.0, available=False),
        Bus(bus_id=2, bus_name="B2", capacity=50, cost_per_km=10.0, available=True),
    ]
    result = optimize_transport(stops, buses, OptimizationConstraints())
    if result.status == "Optimal":
        assert all(a.bus_id == 2 for a in result.assignments)


def test_route_estimator_closed_loop():
    stops = [
        Stop(stop_id=1, stop_name="A", latitude=0.0, longitude=0.0, student_count=10, distance_to_college=10.0, active=True),
    ]
    distance = estimate_route_distance(0.0, 0.0, stops)
    assert distance >= 0


def test_distance_matrix():
    stops = [
        Stop(stop_id=1, stop_name="A", latitude=0.0, longitude=0.0, student_count=10, distance_to_college=10.0, active=True),
        Stop(stop_id=2, stop_name="B", latitude=0.0, longitude=1.0, student_count=10, distance_to_college=15.0, active=True),
    ]
    matrix = build_distance_matrix(stops)
    assert matrix[(1, 2)] > 0
