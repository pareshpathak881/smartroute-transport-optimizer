import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from src.models import Bus, CurrentAllocation, OptimizationResult, Stop


DB_PATH = "smartroute.db"


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS stops (
            stop_id INTEGER PRIMARY KEY,
            stop_name TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            student_count INTEGER NOT NULL,
            distance_to_college REAL,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS buses (
            bus_id INTEGER PRIMARY KEY,
            bus_name TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            cost_per_km REAL NOT NULL,
            available INTEGER NOT NULL DEFAULT 1,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS current_allocations (
            bus_id INTEGER NOT NULL,
            stop_id INTEGER NOT NULL,
            PRIMARY KEY (bus_id, stop_id)
        );
        CREATE TABLE IF NOT EXISTS optimization_runs (
            run_id INTEGER PRIMARY KEY AUTOINCREMENT,
            scenario_id INTEGER,
            started_at TEXT NOT NULL,
            completed_at TEXT NOT NULL,
            status TEXT NOT NULL,
            total_cost REAL NOT NULL,
            total_distance REAL NOT NULL,
            buses_used INTEGER NOT NULL,
            average_utilization REAL NOT NULL,
            solver_time REAL NOT NULL,
            message TEXT
        );
        CREATE TABLE IF NOT EXISTS assignments (
            assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            bus_id INTEGER NOT NULL,
            stop_id INTEGER NOT NULL,
            student_count INTEGER NOT NULL,
            distance REAL NOT NULL,
            cost REAL NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


def upsert_stop(stop: Stop, db_path: str = DB_PATH) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO stops (stop_id, stop_name, latitude, longitude, student_count, distance_to_college, active)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(stop_id) DO UPDATE SET
            stop_name=excluded.stop_name,
            latitude=excluded.latitude,
            longitude=excluded.longitude,
            student_count=excluded.student_count,
            distance_to_college=excluded.distance_to_college,
            active=excluded.active
        """,
        (
            stop.stop_id,
            stop.stop_name,
            stop.latitude,
            stop.longitude,
            stop.student_count,
            stop.distance_to_college,
            1 if stop.active else 0,
        ),
    )
    conn.commit()
    conn.close()


def upsert_bus(bus: Bus, db_path: str = DB_PATH) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO buses (bus_id, bus_name, capacity, cost_per_km, available, active)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(bus_id) DO UPDATE SET
            bus_name=excluded.bus_name,
            capacity=excluded.capacity,
            cost_per_km=excluded.cost_per_km,
            available=excluded.available,
            active=excluded.active
        """,
        (
            bus.bus_id,
            bus.bus_name,
            bus.capacity,
            bus.cost_per_km,
            1 if bus.available else 0,
            1 if bus.active else 0,
        ),
    )
    conn.commit()
    conn.close()


def delete_stop(stop_id: int, db_path: str = DB_PATH) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM stops WHERE stop_id = ?", (stop_id,))
    cursor.execute("DELETE FROM current_allocations WHERE stop_id = ?", (stop_id,))
    conn.commit()
    conn.close()


def delete_bus(bus_id: int, db_path: str = DB_PATH) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM buses WHERE bus_id = ?", (bus_id,))
    cursor.execute("DELETE FROM current_allocations WHERE bus_id = ?", (bus_id,))
    conn.commit()
    conn.close()


def load_stops(db_path: str = DB_PATH) -> List[Stop]:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM stops")
    rows = cursor.fetchall()
    conn.close()
    return [
        Stop(
            stop_id=row["stop_id"],
            stop_name=row["stop_name"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            student_count=row["student_count"],
            distance_to_college=row["distance_to_college"],
            active=bool(row["active"]),
        )
        for row in rows
    ]


def load_buses(db_path: str = DB_PATH) -> List[Bus]:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM buses")
    rows = cursor.fetchall()
    conn.close()
    return [
        Bus(
            bus_id=row["bus_id"],
            bus_name=row["bus_name"],
            capacity=row["capacity"],
            cost_per_km=row["cost_per_km"],
            available=bool(row["available"]),
            active=bool(row["active"]),
        )
        for row in rows
    ]


def save_current_allocations(
    allocations: List[CurrentAllocation], db_path: str = DB_PATH
) -> None:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM current_allocations")
    for alloc in allocations:
        for sid in alloc.stop_ids:
            cursor.execute(
                "INSERT INTO current_allocations (bus_id, stop_id) VALUES (?, ?)",
                (alloc.bus_id, sid),
            )
    conn.commit()
    conn.close()


def load_current_allocations(db_path: str = DB_PATH) -> Dict[int, List[int]]:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT bus_id, stop_id FROM current_allocations")
    rows = cursor.fetchall()
    conn.close()
    alloc: Dict[int, List[int]] = {}
    for row in rows:
        alloc.setdefault(row["bus_id"], []).append(row["stop_id"])
    return alloc


def save_optimization_run(
    result: OptimizationResult, scenario_id: Optional[int], db_path: str = DB_PATH
) -> int:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()
    cursor.execute(
        """
        INSERT INTO optimization_runs
            (scenario_id, started_at, completed_at, status, total_cost, total_distance, buses_used, average_utilization, solver_time, message)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            scenario_id,
            now,
            now,
            result.status,
            result.total_cost,
            result.total_distance,
            result.buses_used,
            result.average_utilization,
            result.solver_time,
            result.message,
        ),
    )
    run_id = cursor.lastrowid
    for a in result.assignments:
        cursor.execute(
            """
            INSERT INTO assignments (run_id, bus_id, stop_id, student_count, distance, cost)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (run_id, a.bus_id, a.stop_id, a.student_count, a.distance, a.cost),
        )
    conn.commit()
    conn.close()
    return run_id


def load_optimization_runs(db_path: str = DB_PATH) -> List[dict]:
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM optimization_runs ORDER BY run_id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
