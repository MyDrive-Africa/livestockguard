"""Unit tests for the surround formation: ring planning, station matching, wire payload."""
import math

from app.assigner import Assignment, RobotState, assign, assign_stations
from app.commands import CommandBridge
from app.containment import Containment, ContainmentResult, haversine_m
from app.planner import AnimalState, plan_formation

C_LAT, C_LON = -25.358056, 25.361275
SAFE = ContainmentResult(Containment.SAFE, 100.0)


def _herd(offsets_m: list[tuple[float, float]]) -> tuple[list[AnimalState], dict]:
    """Animals placed at (north_m, east_m) offsets from the centre, all SAFE."""
    animals = []
    for i, (n, e) in enumerate(offsets_m):
        lat = C_LAT + n / 111_320.0
        lon = C_LON + e / (111_320.0 * math.cos(math.radians(C_LAT)))
        animals.append(AnimalState(f"a{i}", f"Cow {i}", lat, lon))
    return animals, {a.animal_id: SAFE for a in animals}


def test_stations_evenly_surround_the_herd():
    animals, results = _herd([(0, 0), (20, 0), (-20, 0), (0, 20), (0, -20)])
    f = plan_formation(animals, results, robot_count=4, standoff_m=15, min_radius_m=10)
    assert f is not None and len(f.stations) == 4
    # Every station is on the ring, outside every animal.
    for lat, lon in f.stations:
        assert abs(haversine_m(f.center_lat, f.center_lon, lat, lon) - f.radius_m) < 1.0
    assert f.radius_m >= 20 + 15 - 0.5
    # Evenly spaced: neighbours are the same distance apart (a square for 4 robots).
    gaps = [haversine_m(*f.stations[i], *f.stations[(i + 1) % 4]) for i in range(4)]
    assert max(gaps) - min(gaps) < 1.0


def test_breached_stray_does_not_drag_the_ring():
    animals, results = _herd([(0, 0), (10, 0), (-10, 0), (0, 10), (0, -10), (2000, 0)])
    results["a5"] = ContainmentResult(Containment.BREACHED, -1500.0)
    f = plan_formation(animals, results, robot_count=3, standoff_m=15, min_radius_m=10)
    assert haversine_m(f.center_lat, f.center_lon, C_LAT, C_LON) < 5.0
    assert f.radius_m < 50


def test_min_radius_for_tight_group_and_none_without_robots():
    animals, results = _herd([(0, 0), (1, 1)])
    assert plan_formation(animals, results, robot_count=4, min_radius_m=30).radius_m == 30
    assert plan_formation(animals, results, robot_count=0) is None
    assert plan_formation([], {}, robot_count=4) is None


def test_free_robots_take_nearest_stations_jobs_untouched():
    animals, results = _herd([(0, 0), (20, 0), (-20, 0), (0, 20), (0, -20)])
    robots = [
        RobotState("north", "R-N", C_LAT + 0.004, C_LON, battery_pct=90),
        RobotState("south", "R-S", C_LAT - 0.004, C_LON, battery_pct=90),
        RobotState("weak", "R-W", C_LAT, C_LON, battery_pct=5),
    ]
    assignments = assign(robots, [])  # no jobs: two patrol, weak goes home
    f = plan_formation(animals, results, robot_count=2, standoff_m=15, min_radius_m=10)
    out = {a.robot_id: a for a in assign_stations(assignments, robots, f.stations)}
    assert out["weak"].action == "return_home"
    assert out["north"].action == "formation" and out["south"].action == "formation"
    # Station 0 is due north of the centre, station 1 due south.
    assert out["north"].station == f.stations[0]
    assert out["south"].station == f.stations[1]


def test_formation_command_is_quiet_move_to():
    bridge = CommandBridge(host="localhost", port=1)
    payload = bridge.build_command(Assignment("r1", "R-1", "formation", station=(C_LAT, C_LON)))
    assert payload["cmd"] == "move_to"
    assert payload["target"] == {"lat": C_LAT, "lon": C_LON}
    assert payload["job_type"] == "formation"
    assert "deterrent" not in payload
