from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class Stop:
    stop_id: int
    stop_name: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    student_count: int = 0
    distance_to_college: Optional[float] = None
    active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stop_id": self.stop_id,
            "stop_name": self.stop_name,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "student_count": self.student_count,
            "distance_to_college": self.distance_to_college,
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Stop":
        return cls(**data)


@dataclass
class Bus:
    bus_id: int
    bus_name: str
    capacity: int
    cost_per_km: float
    available: bool = True
    active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bus_id": self.bus_id,
            "bus_name": self.bus_name,
            "capacity": self.capacity,
            "cost_per_km": self.cost_per_km,
            "available": self.available,
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Bus":
        return cls(**data)


@dataclass
class Assignment:
    bus_id: int
    stop_id: int
    student_count: int
    distance: float
    cost: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bus_id": self.bus_id,
            "stop_id": self.stop_id,
            "student_count": self.student_count,
            "distance": self.distance,
            "cost": self.cost,
        }


@dataclass
class OptimizationResult:
    status: str
    total_cost: float
    total_distance: float
    buses_used: int
    average_utilization: float
    assignments: List[Assignment]
    unused_capacity: int
    solver_time: float
    message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "total_cost": self.total_cost,
            "total_distance": self.total_distance,
            "buses_used": self.buses_used,
            "average_utilization": self.average_utilization,
            "assignments": [a.to_dict() for a in self.assignments],
            "unused_capacity": self.unused_capacity,
            "solver_time": self.solver_time,
            "message": self.message,
        }


@dataclass
class OptimizationConstraints:
    max_route_distance: Optional[float] = None
    min_utilization: Optional[float] = None
    allow_unused_buses: bool = False
    cost_weight: float = 1.0
    distance_weight: float = 1.0
    utilization_weight: float = 1.0
    unused_capacity_penalty: float = 100.0
    extra_bus_penalty: float = 500.0


@dataclass
class CurrentAllocation:
    bus_id: int
    stop_ids: List[int]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bus_id": self.bus_id,
            "stop_ids": self.stop_ids,
        }
