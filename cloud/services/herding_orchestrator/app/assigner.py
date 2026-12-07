"""Robot-to-job assignment for the Herding Orchestrator.

Pure logic (no DB/network) so it is unit-testable. Given the fleet's current state
and a prioritised list of herding targets, decide which robot goes to which job.

Strategy (greedy, cost-based — good enough for a 4-robot fleet):
  - Process targets from highest priority to lowest.
  - For each target, pick the cheapest *available* robot, where
        cost = travel_distance_m / max_speed_mps  (i.e. ETA seconds)
    with a mild penalty for low battery.
  - A robot below MIN_BATTERY_FOR_JOB_PCT is not eligible (it should charge).
  - Robots not assigned a job are told to PATROL (or return home to charge if low).
Drones (model == 'drone') follow the same flow with three differences, because they
sense and deter but cannot push cattle (see docs/DRONE_HERDSMAN_SPEC.md):
  - Robots that can push are preferred for every job; a drone takes a job only when
    no pushing robot is free, and the assignment is flagged ``deter_only``.
  - A drone needs a higher battery reserve (``drone_min_battery_pct``) so it can
    fly back to its dock.
  - A drone that reports ``grounded_weather`` is sent home and never given a job.
  - Drones are not placed on the surround ring; they patrol overhead instead.

This keeps at least the most urgent breaches covered first, and never double-books
a robot within a single planning pass.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations

from app.containment import haversine_m
from app.planner import HerdingTarget


@dataclass
class RobotState:
    """Minimal robot snapshot the assigner needs."""

    robot_id: str
    serial: str
    lat: float
    lon: float
    battery_pct: int
    max_speed_mps: float = 2.0
    status: str = "idle"
    model: str = "wheeled"           # 'wheeled' | 'quadruped' | 'humanoid' | 'drone'
    can_push: bool = True            # False for drones: presence and sound only
    camera: str | None = None        # None, 'forward', '360' or 'down' (drones)

    @property
    def is_drone(self) -> bool:
        """True for aerial robots."""
        return self.model == "drone"


@dataclass
class Assignment:
    """A robot paired with the target it should service (or a patrol/charge order)."""

    robot_id: str
    serial: str
    action: str                      # 'shepherd' | 'intercept' | 'formation' | 'patrol' | 'return_home'
    target: HerdingTarget | None = None
    station: tuple[float, float] | None = None  # (lat, lon) for 'formation'
    is_drone: bool = False
    deter_only: bool = False         # a drone covering a job it cannot physically push
    record: bool = False             # film the job (robot has a camera and is on a target)


def _eta_seconds(robot: RobotState, lat: float, lon: float) -> float:
    """Rough travel time for a robot to reach a point."""
    dist = haversine_m(robot.lat, robot.lon, lat, lon)
    speed = max(0.1, robot.max_speed_mps)
    return dist / speed


def assign(
    robots: list[RobotState],
    targets: list[HerdingTarget],
    min_battery_for_job_pct: int = 20,
    drone_min_battery_pct: int = 35,
) -> list[Assignment]:
    """Assign robots to the highest-priority targets they can reach.

    Args:
        robots: Current fleet snapshot.
        targets: Prioritised herding targets (highest priority first).
        min_battery_for_job_pct: Robots below this are routed home to charge.
        drone_min_battery_pct: Same, for drones, which must keep enough charge to
            fly back to the dock.

    Returns:
        One Assignment per robot. Unused robots get 'patrol' (or 'return_home'
        if their battery is too low for a job, or a drone is grounded by weather).
    """
    assignments: list[Assignment] = []
    available: dict[str, RobotState] = {}

    for r in robots:
        floor = drone_min_battery_pct if r.is_drone else min_battery_for_job_pct
        grounded = r.is_drone and r.status == "grounded_weather"
        if grounded or r.battery_pct < floor:
            # Charge (or shelter) instead of working. Drones land at their dock.
            assignments.append(
                Assignment(r.robot_id, r.serial, "return_home", is_drone=r.is_drone)
            )
        else:
            available[r.robot_id] = r

    for target in sorted(targets, key=lambda t: t.priority, reverse=True):
        if not available:
            break  # no more free robots; remaining targets wait for the next loop
        # Prefer robots that can physically push; drones are the fallback.
        pool = {rid: r for rid, r in available.items() if r.can_push} or available
        best_id = min(
            pool,
            key=lambda rid: _eta_seconds(pool[rid], target.intercept_lat, target.intercept_lon)
            + (100 - pool[rid].battery_pct) * 0.2,  # mild low-battery penalty
        )
        robot = available.pop(best_id)
        assignments.append(
            Assignment(
                robot.robot_id, robot.serial, target.job_type, target=target,
                is_drone=robot.is_drone, deter_only=not robot.can_push,
                record=robot.camera is not None,
            )
        )

    # Any still-available robots patrol.
    for robot in available.values():
        assignments.append(
            Assignment(robot.robot_id, robot.serial, "patrol", is_drone=robot.is_drone)
        )
    return assignments


# Above this many robots, fall back from trying every pairing to a greedy match.
_MAX_EXACT_STATIONS = 6


def assign_stations(
    assignments: list[Assignment],
    robots: list[RobotState],
    stations: list[tuple[float, float]],
) -> list[Assignment]:
    """Turn 'patrol' assignments into 'formation' orders, one robot per station.

    Robots are matched to stations so the total travel is as small as possible,
    which keeps the ring from rotating every pass. Jobs and return_home orders
    are left untouched.

    Args:
        assignments: Output of :func:`assign`.
        robots: The same fleet snapshot passed to :func:`assign`.
        stations: (lat, lon) ring positions, at least one per patrolling robot.

    Returns:
        The assignments with patrolling robots given a station.
    """
    by_id = {r.robot_id: r for r in robots}
    # Drones patrol overhead rather than holding a ground station.
    free = [
        a for a in assignments
        if a.action == "patrol" and a.robot_id in by_id and not a.is_drone
    ]
    if not free or len(stations) < len(free):
        return assignments

    def dist(a: Assignment, st: tuple[float, float]) -> float:
        r = by_id[a.robot_id]
        return haversine_m(r.lat, r.lon, st[0], st[1])

    if len(free) <= _MAX_EXACT_STATIONS:
        best = min(
            permutations(range(len(stations)), len(free)),
            key=lambda perm: sum(dist(a, stations[i]) for a, i in zip(free, perm)),
        )
        pairing = {a.robot_id: stations[i] for a, i in zip(free, best)}
    else:
        remaining = list(stations)
        pairing = {}
        for a in free:
            st = min(remaining, key=lambda s: dist(a, s))
            remaining.remove(st)
            pairing[a.robot_id] = st

    return [
        Assignment(a.robot_id, a.serial, "formation", station=pairing[a.robot_id])
        if a.robot_id in pairing else a
        for a in assignments
    ]
