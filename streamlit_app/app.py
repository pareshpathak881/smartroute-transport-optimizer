import os
import sys
from dataclasses import replace
from io import StringIO

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.constraints import validate_post_solution_constraints
from src.cost_calculator import compute_current_plan_cost, compute_optimized_plan_cost
from src.data_loader import get_sample_buses, get_sample_stops
from src.database import (
    delete_bus,
    delete_stop,
    init_db,
    load_buses,
    load_current_allocations,
    load_optimization_runs,
    load_stops,
    save_current_allocations,
    save_optimization_run,
    upsert_bus,
    upsert_stop,
)
from src.models import Bus, CurrentAllocation, OptimizationConstraints, Stop
from src.optimizer import optimize_transport
from src.route_estimator import compute_bus_routes


COLLEGE_LAT = 19.9975
COLLEGE_LON = 73.7908


st.set_page_config(
    page_title="SmartRoute Transport Optimizer",
    page_icon="SR",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --ink: #18212f;
            --muted: #667085;
            --line: #d8dee8;
            --panel: #ffffff;
            --soft: #f4f7fb;
            --green: #0f9f6e;
            --blue: #2864d8;
            --red: #c83b3b;
        }
        .stApp {
            background: linear-gradient(180deg, #f7f9fc 0%, #eef3f8 100%);
            color: var(--ink);
        }
        [data-testid="stSidebar"] {
            background: #172033;
        }
        [data-testid="stSidebar"] * {
            color: #edf2f7;
        }
        .app-title {
            font-size: 2rem;
            font-weight: 750;
            margin: 0 0 .2rem 0;
        }
        .app-subtitle {
            color: var(--muted);
            font-size: .98rem;
            margin: 0 0 1.2rem 0;
        }
        .metric-tile {
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 1rem;
            min-height: 92px;
        }
        .metric-label {
            color: var(--muted);
            font-size: .78rem;
            font-weight: 700;
            text-transform: uppercase;
        }
        .metric-value {
            color: var(--ink);
            font-size: 1.55rem;
            font-weight: 750;
            margin-top: .25rem;
        }
        .section-title {
            font-size: 1.2rem;
            font-weight: 750;
            margin: .5rem 0 .25rem 0;
        }
        .status-good {
            color: var(--green);
            font-weight: 700;
        }
        .status-bad {
            color: var(--red);
            font-weight: 700;
        }
        div[data-testid="stMetric"] {
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: .85rem 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def seed_if_empty() -> None:
    if not load_stops():
        for stop in get_sample_stops():
            upsert_stop(stop)
    if not load_buses():
        for bus in get_sample_buses():
            upsert_bus(bus)


def refresh_data() -> None:
    st.session_state.stops = load_stops()
    st.session_state.buses = load_buses()
    st.session_state.current_allocations = load_current_allocations()
    st.session_state.history = load_optimization_runs()


def init_state() -> None:
    init_db()
    seed_if_empty()
    defaults = {
        "optimization_result": None,
        "scenario_results": [],
        "current_page": "Dashboard",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
    refresh_data()


def money(value: float) -> str:
    return f"Rs {value:,.2f}"


def metric_tile(label: str, value: str) -> None:
    st.markdown(
        f"""
        <div class="metric-tile">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def active_stops() -> list[Stop]:
    return [stop for stop in st.session_state.stops if stop.active]


def active_buses() -> list[Bus]:
    return [bus for bus in st.session_state.buses if bus.active and bus.available]


def run_optimizer(constraints: OptimizationConstraints):
    result = optimize_transport(
        st.session_state.stops,
        st.session_state.buses,
        constraints,
        COLLEGE_LAT,
        COLLEGE_LON,
    )
    if result.status == "Optimal":
        valid, message = validate_post_solution_constraints(
            result,
            st.session_state.buses,
            st.session_state.stops,
            constraints,
            COLLEGE_LAT,
            COLLEGE_LON,
        )
        if not valid:
            result.status = "Infeasible"
            result.message = message or "The generated route violates the selected constraints."
    st.session_state.optimization_result = result
    save_optimization_run(result, None)
    refresh_data()
    return result


def sidebar() -> None:
    with st.sidebar:
        st.markdown("## SmartRoute")
        st.caption("College transport optimizer")
        pages = ["Dashboard", "Data", "Optimize", "Scenarios", "Results", "History"]
        st.session_state.current_page = st.radio(
            "Go to",
            pages,
            index=pages.index(st.session_state.current_page),
            label_visibility="collapsed",
        )
        st.divider()
        metric_tile("Students", str(sum(stop.student_count for stop in active_stops())))
        metric_tile("Active stops", str(len(active_stops())))
        metric_tile("Available buses", str(len(active_buses())))
        if st.button("Reload database", width="stretch"):
            refresh_data()
            st.rerun()


def dashboard_page() -> None:
    stops = active_stops()
    buses = active_buses()
    total_students = sum(stop.student_count for stop in stops)
    total_capacity = sum(bus.capacity for bus in buses)
    capacity_gap = total_capacity - total_students

    st.markdown('<div class="app-title">SmartRoute Transport Optimizer</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Plan buses, assign stops, compare current routes, and run what-if scenarios from one working dashboard.</div>',
        unsafe_allow_html=True,
    )

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_tile("Total demand", f"{total_students} students")
    with col2:
        metric_tile("Fleet capacity", f"{total_capacity} seats")
    with col3:
        metric_tile("Capacity margin", f"{capacity_gap:+d} seats")
    with col4:
        status = st.session_state.optimization_result.status if st.session_state.optimization_result else "Not run"
        metric_tile("Last run", status)

    left, right = st.columns([1.5, 1])
    with left:
        st.markdown('<div class="section-title">Demand by stop</div>', unsafe_allow_html=True)
        if stops:
            df = pd.DataFrame([stop.to_dict() for stop in stops])
            fig = px.bar(
                df,
                x="stop_name",
                y="student_count",
                color="distance_to_college",
                color_continuous_scale="Tealrose",
                labels={"stop_name": "Stop", "student_count": "Students", "distance_to_college": "Distance km"},
            )
            fig.update_layout(height=360, margin=dict(l=10, r=10, t=15, b=20), plot_bgcolor="white")
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Add or load stops to begin.")

    with right:
        st.markdown('<div class="section-title">Fleet readiness</div>', unsafe_allow_html=True)
        if buses:
            df = pd.DataFrame([bus.to_dict() for bus in st.session_state.buses])
            fig = px.pie(df, names="bus_name", values="capacity", hole=.45)
            fig.update_layout(height=360, margin=dict(l=10, r=10, t=15, b=20))
            st.plotly_chart(fig, width="stretch")
        else:
            st.warning("No available buses.")

    mapped = [
        {"lat": stop.latitude, "lon": stop.longitude, "stop": stop.stop_name}
        for stop in stops
        if stop.latitude is not None and stop.longitude is not None
    ]
    if mapped:
        st.markdown('<div class="section-title">Stop map</div>', unsafe_allow_html=True)
        st.map(pd.DataFrame(mapped), latitude="lat", longitude="lon", size=60)


def stop_editor() -> None:
    st.markdown('<div class="section-title">Stops</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader("Import stops CSV", type="csv", key="stops_csv")
    if uploaded:
        df = pd.read_csv(uploaded)
        for row in df.to_dict("records"):
            upsert_stop(
                Stop(
                    stop_id=int(row["stop_id"]),
                    stop_name=str(row["stop_name"]),
                    latitude=None if pd.isna(row.get("latitude")) else float(row.get("latitude")),
                    longitude=None if pd.isna(row.get("longitude")) else float(row.get("longitude")),
                    student_count=int(row.get("student_count", 0)),
                    distance_to_college=None
                    if pd.isna(row.get("distance_to_college"))
                    else float(row.get("distance_to_college")),
                    active=str(row.get("active", "true")).lower() in ("true", "1", "yes"),
                )
            )
        refresh_data()
        st.success("Stops imported.")
        st.rerun()

    with st.form("new_stop", clear_on_submit=True):
        col1, col2, col3 = st.columns([1.4, .8, .8])
        name = col1.text_input("Stop name")
        students = col2.number_input("Students", min_value=0, value=20)
        distance = col3.number_input("Distance to college km", min_value=0.0, value=10.0, step=0.5)
        col4, col5, col6 = st.columns(3)
        lat = col4.number_input("Latitude", value=0.0, format="%.6f")
        lon = col5.number_input("Longitude", value=0.0, format="%.6f")
        active = col6.checkbox("Active", value=True)
        if st.form_submit_button("Add stop", width="stretch", type="primary") and name.strip():
            stop_id = max((stop.stop_id for stop in st.session_state.stops), default=0) + 1
            upsert_stop(
                Stop(
                    stop_id=stop_id,
                    stop_name=name.strip(),
                    latitude=lat if lat else None,
                    longitude=lon if lon else None,
                    student_count=int(students),
                    distance_to_college=distance if distance else None,
                    active=active,
                )
            )
            refresh_data()
            st.rerun()

    if st.session_state.stops:
        df = pd.DataFrame([stop.to_dict() for stop in st.session_state.stops])
        edited = st.data_editor(
            df,
            hide_index=True,
            width="stretch",
            num_rows="fixed",
            key="stop_editor",
        )
        col1, col2, col3 = st.columns(3)
        if col1.button("Save stop table", width="stretch", type="primary"):
            for row in edited.to_dict("records"):
                upsert_stop(
                    Stop(
                        stop_id=int(row["stop_id"]),
                        stop_name=str(row["stop_name"]),
                        latitude=None if pd.isna(row["latitude"]) else float(row["latitude"]),
                        longitude=None if pd.isna(row["longitude"]) else float(row["longitude"]),
                        student_count=int(row["student_count"]),
                        distance_to_college=None
                        if pd.isna(row["distance_to_college"])
                        else float(row["distance_to_college"]),
                        active=bool(row["active"]),
                    )
                )
            refresh_data()
            st.success("Stops saved.")
        remove_id = col2.selectbox("Delete stop", [""] + [str(stop.stop_id) for stop in st.session_state.stops])
        if col3.button("Delete selected stop", width="stretch") and remove_id:
            delete_stop(int(remove_id))
            refresh_data()
            st.rerun()
        st.download_button(
            "Download stops CSV",
            edited.to_csv(index=False),
            "stops.csv",
            "text/csv",
            width="stretch",
        )


def bus_editor() -> None:
    st.markdown('<div class="section-title">Buses</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader("Import buses CSV", type="csv", key="buses_csv")
    if uploaded:
        df = pd.read_csv(uploaded)
        for row in df.to_dict("records"):
            upsert_bus(
                Bus(
                    bus_id=int(row["bus_id"]),
                    bus_name=str(row["bus_name"]),
                    capacity=int(row["capacity"]),
                    cost_per_km=float(row["cost_per_km"]),
                    available=str(row.get("available", "true")).lower() in ("true", "1", "yes"),
                    active=str(row.get("active", "true")).lower() in ("true", "1", "yes"),
                )
            )
        refresh_data()
        st.success("Buses imported.")
        st.rerun()

    with st.form("new_bus", clear_on_submit=True):
        col1, col2, col3 = st.columns([1.4, .8, .8])
        name = col1.text_input("Bus name")
        capacity = col2.number_input("Capacity", min_value=1, value=50)
        cost = col3.number_input("Cost per km", min_value=0.0, value=25.0, step=1.0)
        col4, col5 = st.columns(2)
        available = col4.checkbox("Available", value=True)
        active = col5.checkbox("Active", value=True)
        if st.form_submit_button("Add bus", width="stretch", type="primary") and name.strip():
            bus_id = max((bus.bus_id for bus in st.session_state.buses), default=0) + 1
            upsert_bus(Bus(bus_id, name.strip(), int(capacity), float(cost), available, active))
            refresh_data()
            st.rerun()

    if st.session_state.buses:
        df = pd.DataFrame([bus.to_dict() for bus in st.session_state.buses])
        edited = st.data_editor(df, hide_index=True, width="stretch", num_rows="fixed", key="bus_editor")
        col1, col2, col3 = st.columns(3)
        if col1.button("Save bus table", width="stretch", type="primary"):
            for row in edited.to_dict("records"):
                upsert_bus(
                    Bus(
                        bus_id=int(row["bus_id"]),
                        bus_name=str(row["bus_name"]),
                        capacity=int(row["capacity"]),
                        cost_per_km=float(row["cost_per_km"]),
                        available=bool(row["available"]),
                        active=bool(row["active"]),
                    )
                )
            refresh_data()
            st.success("Buses saved.")
        remove_id = col2.selectbox("Delete bus", [""] + [str(bus.bus_id) for bus in st.session_state.buses])
        if col3.button("Delete selected bus", width="stretch") and remove_id:
            delete_bus(int(remove_id))
            refresh_data()
            st.rerun()
        st.download_button("Download buses CSV", edited.to_csv(index=False), "buses.csv", "text/csv", width="stretch")


def allocation_editor() -> None:
    st.markdown('<div class="section-title">Current allocation baseline</div>', unsafe_allow_html=True)
    stop_options = {stop.stop_name: stop.stop_id for stop in active_stops()}
    allocations: dict[int, list[int]] = {}
    for bus in [item for item in st.session_state.buses if item.active]:
        current_ids = st.session_state.current_allocations.get(bus.bus_id, [])
        current_names = [stop.stop_name for stop in st.session_state.stops if stop.stop_id in current_ids]
        selected = st.multiselect(
            bus.bus_name,
            list(stop_options.keys()),
            default=[name for name in current_names if name in stop_options],
            key=f"allocation_{bus.bus_id}",
        )
        allocations[bus.bus_id] = [stop_options[name] for name in selected]
    if st.button("Save all current allocations", type="primary", width="stretch"):
        save_current_allocations([CurrentAllocation(bus_id, stop_ids) for bus_id, stop_ids in allocations.items()])
        refresh_data()
        st.success("Current allocation saved.")


def data_page() -> None:
    tab1, tab2, tab3 = st.tabs(["Stops", "Buses", "Current allocation"])
    with tab1:
        stop_editor()
    with tab2:
        bus_editor()
    with tab3:
        allocation_editor()


def optimize_page() -> None:
    st.markdown('<div class="app-title">Optimize allocation</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Tune constraints, run the solver, and immediately inspect the generated bus plan.</div>',
        unsafe_allow_html=True,
    )

    demand = sum(stop.student_count for stop in active_stops())
    capacity = sum(bus.capacity for bus in active_buses())
    col1, col2, col3 = st.columns(3)
    col1.metric("Demand", f"{demand} students")
    col2.metric("Available capacity", f"{capacity} seats")
    col3.metric("Headroom", f"{capacity - demand:+d} seats")

    with st.form("optimizer_controls"):
        col1, col2, col3 = st.columns(3)
        with col1:
            cost_weight = st.slider("Cost priority", 0.0, 5.0, 1.0, 0.1)
            distance_weight = st.slider("Distance priority", 0.0, 5.0, 0.3, 0.1)
        with col2:
            utilization_weight = st.slider("Utilization priority", 0.0, 5.0, 1.0, 0.1)
            min_utilization = st.number_input("Minimum bus utilization percent", 0.0, 100.0, 0.0)
        with col3:
            max_route_distance = st.number_input("Maximum route distance per bus km", 0.0, 500.0, 0.0)
            extra_bus_penalty = st.number_input("Extra bus penalty", 0.0, 10000.0, 500.0)
        submitted = st.form_submit_button("Run optimization", type="primary", width="stretch")

    if submitted:
        constraints = OptimizationConstraints(
            max_route_distance=max_route_distance or None,
            min_utilization=min_utilization or None,
            cost_weight=cost_weight,
            distance_weight=distance_weight,
            utilization_weight=utilization_weight,
            extra_bus_penalty=extra_bus_penalty,
        )
        with st.spinner("Solving allocation model..."):
            run_optimizer(constraints)
        st.rerun()

    render_latest_result(compact=False)


def result_tables(result) -> None:
    stop_map = {stop.stop_id: stop for stop in st.session_state.stops}
    bus_map = {bus.bus_id: bus for bus in st.session_state.buses}
    rows = []
    for assignment in result.assignments:
        stop = stop_map.get(assignment.stop_id)
        bus = bus_map.get(assignment.bus_id)
        rows.append(
            {
                "Bus": bus.bus_name if bus else f"Bus {assignment.bus_id}",
                "Stop": stop.stop_name if stop else f"Stop {assignment.stop_id}",
                "Students": assignment.student_count,
                "Distance km": round(assignment.distance, 2),
                "Cost": round(assignment.cost, 2),
            }
        )
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("Download optimized assignments", df.to_csv(index=False), "optimized_assignments.csv", "text/csv")


def render_latest_result(compact: bool = True) -> None:
    result = st.session_state.optimization_result
    if not result:
        st.info("No optimization result yet. Run the optimizer when your stops and buses are ready.")
        return

    if result.status == "Optimal":
        st.success("Optimal solution found.")
    elif result.status.startswith("Optimal"):
        st.warning(result.message or result.status)
    else:
        st.error(result.message or result.status)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total cost", money(result.total_cost))
    col2.metric("Total distance", f"{result.total_distance:.1f} km")
    col3.metric("Buses used", str(result.buses_used))
    col4.metric("Average utilization", f"{result.average_utilization:.1f}%")

    if compact or not result.assignments:
        return
    st.markdown('<div class="section-title">Assignments</div>', unsafe_allow_html=True)
    result_tables(result)


def scenarios_page() -> None:
    st.markdown('<div class="app-title">Scenario analysis</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-subtitle">Test breakdowns and demand changes without modifying your saved data.</div>',
        unsafe_allow_html=True,
    )
    with st.form("scenario_form"):
        col1, col2, col3 = st.columns(3)
        name = col1.text_input("Scenario name", value="What-if run")
        unavailable = col2.multiselect("Unavailable buses", [bus.bus_name for bus in st.session_state.buses])
        demand_change = col3.slider("Demand change percent", -50, 100, 0)
        submitted = st.form_submit_button("Run scenario", type="primary", width="stretch")

    if submitted:
        stops = [
            replace(stop, student_count=max(0, round(stop.student_count * (1 + demand_change / 100))))
            for stop in st.session_state.stops
        ]
        buses = [
            replace(bus, available=False if bus.bus_name in unavailable else bus.available)
            for bus in st.session_state.buses
        ]
        result = optimize_transport(stops, buses, OptimizationConstraints(), COLLEGE_LAT, COLLEGE_LON)
        st.session_state.scenario_results.append((name, unavailable, demand_change, result))
        save_optimization_run(result, len(st.session_state.scenario_results))
        refresh_data()
        st.rerun()

    if not st.session_state.scenario_results:
        st.info("Run a scenario to compare resilience options.")
        return

    rows = []
    for name, unavailable, demand_change, result in st.session_state.scenario_results:
        rows.append(
            {
                "Scenario": name,
                "Unavailable buses": ", ".join(unavailable) or "None",
                "Demand change": f"{demand_change:+d}%",
                "Status": result.status,
                "Cost": round(result.total_cost, 2),
                "Buses used": result.buses_used,
                "Utilization": round(result.average_utilization, 1),
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def results_page() -> None:
    st.markdown('<div class="app-title">Results</div>', unsafe_allow_html=True)
    render_latest_result(compact=False)
    result = st.session_state.optimization_result
    if not result or not result.assignments:
        return

    bus_assignments = {}
    stop_map = {stop.stop_id: stop for stop in st.session_state.stops}
    bus_map = {bus.bus_id: bus for bus in st.session_state.buses}
    for assignment in result.assignments:
        stop = stop_map.get(assignment.stop_id)
        if stop:
            bus_assignments.setdefault(assignment.bus_id, []).append(stop)
    routes = compute_bus_routes(COLLEGE_LAT, COLLEGE_LON, bus_assignments)

    st.markdown('<div class="section-title">Route cards</div>', unsafe_allow_html=True)
    for bus_id, (route, distance) in routes.items():
        bus = bus_map.get(bus_id)
        students = sum(stop.student_count for stop in route)
        utilization = (students / bus.capacity * 100) if bus and bus.capacity else 0
        with st.expander(f"{bus.bus_name if bus else bus_id}: {students} students, {utilization:.1f}% used"):
            st.write(f"Estimated loop distance: {distance:.1f} km")
            st.write(" -> ".join(["College"] + [stop.stop_name for stop in route] + ["College"]))

    if st.session_state.current_allocations:
        current = compute_current_plan_cost(
            st.session_state.stops,
            st.session_state.buses,
            st.session_state.current_allocations,
            COLLEGE_LAT,
            COLLEGE_LON,
        )
        optimized = compute_optimized_plan_cost(result, st.session_state.buses)
        comparison = pd.DataFrame(
            [
                {"Metric": "Cost", "Current": money(current["total_cost"]), "Optimized": money(optimized["total_cost"])},
                {
                    "Metric": "Distance",
                    "Current": f'{current["total_distance"]:.1f} km',
                    "Optimized": f'{optimized["total_distance"]:.1f} km',
                },
                {"Metric": "Buses used", "Current": current["buses_used"], "Optimized": optimized["buses_used"]},
                {
                    "Metric": "Utilization",
                    "Current": f'{current["average_utilization"]:.1f}%',
                    "Optimized": f'{optimized["average_utilization"]:.1f}%',
                },
            ]
        )
        st.markdown('<div class="section-title">Current vs optimized</div>', unsafe_allow_html=True)
        st.dataframe(comparison, hide_index=True, width="stretch")


def history_page() -> None:
    st.markdown('<div class="app-title">Run history</div>', unsafe_allow_html=True)
    history = st.session_state.history
    if not history:
        st.info("No saved optimization runs yet.")
        return
    df = pd.DataFrame(history)
    st.dataframe(df, hide_index=True, width="stretch")
    if {"run_id", "total_cost"}.issubset(df.columns):
        fig = px.line(df.sort_values("run_id"), x="run_id", y="total_cost", markers=True)
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=20))
        st.plotly_chart(fig, width="stretch")
    st.download_button("Download run history", df.to_csv(index=False), "optimization_history.csv", "text/csv")


def main() -> None:
    init_state()
    load_css()
    sidebar()

    page = st.session_state.current_page
    if page == "Dashboard":
        dashboard_page()
    elif page == "Data":
        data_page()
    elif page == "Optimize":
        optimize_page()
    elif page == "Scenarios":
        scenarios_page()
    elif page == "Results":
        results_page()
    elif page == "History":
        history_page()


if __name__ == "__main__":
    main()
