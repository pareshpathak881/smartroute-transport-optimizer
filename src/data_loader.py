import csv
from typing import List, Optional

from src.models import Stop, Bus


def load_stops_from_csv(path: str) -> List[Stop]:
    stops: List[Stop] = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            stop = Stop(
                stop_id=int(row["stop_id"]),
                stop_name=row["stop_name"],
                latitude=float(row["latitude"]) if row.get("latitude") else None,
                longitude=float(row["longitude"]) if row.get("longitude") else None,
                student_count=int(row.get("student_count", 0)),
                distance_to_college=(
                    float(row["distance_to_college"]) if row.get("distance_to_college") else None
                ),
                active=row.get("active", "true").lower() in ("true", "1", "yes"),
            )
            stops.append(stop)
    return stops


def load_buses_from_csv(path: str) -> List[Bus]:
    buses: List[Bus] = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            bus = Bus(
                bus_id=int(row["bus_id"]),
                bus_name=row["bus_name"],
                capacity=int(row["capacity"]),
                cost_per_km=float(row["cost_per_km"]),
                available=row.get("available", "true").lower() in ("true", "1", "yes"),
                active=row.get("active", "true").lower() in ("true", "1", "yes"),
            )
            buses.append(bus)
    return buses


def save_stops_to_csv(stops: List[Stop], path: str) -> None:
    fieldnames = [
        "stop_id",
        "stop_name",
        "latitude",
        "longitude",
        "student_count",
        "distance_to_college",
        "active",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for stop in stops:
            writer.writerow(stop.to_dict())


def save_buses_to_csv(buses: List[Bus], path: str) -> None:
    fieldnames = ["bus_id", "bus_name", "capacity", "cost_per_km", "available", "active"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for bus in buses:
            writer.writerow(bus.to_dict())


def get_sample_stops() -> List[Stop]:
    return [
        Stop(stop_id=1, stop_name="Nashik Road", latitude=19.9975, longitude=73.7908, student_count=25, distance_to_college=22.0),
        Stop(stop_id=2, stop_name="Chandwad", latitude=20.2500, longitude=74.2333, student_count=30, distance_to_college=5.0),
        Stop(stop_id=3, stop_name="Malegaon", latitude=20.5500, longitude=74.5500, student_count=35, distance_to_college=38.0),
        Stop(stop_id=4, stop_name="Manmad", latitude=20.2500, longitude=74.4333, student_count=20, distance_to_college=27.0),
        Stop(stop_id=5, stop_name="Yeola", latitude=20.4200, longitude=74.4800, student_count=15, distance_to_college=30.0),
    ]


def get_sample_buses() -> List[Bus]:
    return [
        Bus(bus_id=1, bus_name="Bus 01", capacity=50, cost_per_km=25.0, available=True),
        Bus(bus_id=2, bus_name="Bus 02", capacity=50, cost_per_km=22.0, available=True),
        Bus(bus_id=3, bus_name="Bus 03", capacity=60, cost_per_km=30.0, available=True),
    ]
