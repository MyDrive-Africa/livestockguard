"""Unit tests for drone handling in the assigner and command bridge (no DB/network)."""
from app.assigner import RobotState, assign, assign_stations
from app.commands import CommandBridge
from app.planner import HerdingTarget

C_LAT, C_LON = -25.358056, 25.361275


def _target(lat: float = C_LAT, lon: float = C_LON, job_type: str = "shepherd") -> HerdingTarget:
    return HerdingTarget(
        animal_id="a1", animal_name="a1", animal_lat=lat, animal_lon=lon,
        intercept_lat=lat, intercept_lon=lon, priority=100,
        job_type=job_type, reason="test", members=["a1"],
    )


def _drone(rid: str = "d1", battery: int = 90, status: str = "docked", lat: float = C_LAT) -> RobotState:
    return RobotState(rid, f"DRONE-{rid}", lat, C_LON, battery_pct=battery, status=status,
                      max_speed_mps=12.0, model="drone", can_push=False)


def _rover(rid: str = "r1", battery: int = 90, lat: float = C_LAT + 0.01) -> RobotState:
    return RobotState(rid, f"ROBO-{rid}", lat, C_LON, battery_pct=battery)


def test_pushing_robot_preferred_over_nearer_drone():
    drone = _drone(lat=C_LAT)            # right on top of the target
    rover = _rover(lat=C_LAT + 0.01)     # ~1 km away
    by_id = {a.robot_id: a for a in assign([drone, rover], [_target()])}
    assert by_id["r1"].action == "shepherd"
    assert by_id["r1"].deter_only is False
    assert by_id["d1"].action == "patrol"


def test_drone_covers_job_in_deter_only_mode_when_no_rover():
    by_id = {a.robot_id: a for a in assign([_drone()], [_target()])}
    assert by_id["d1"].action == "shepherd"
    assert by_id["d1"].is_drone is True
    assert by_id["d1"].deter_only is True


def test_drone_needs_higher_battery_than_rover():
    drone = _drone(battery=30)            # above the rover floor (20), below the drone floor (35)
    by_id = {a.robot_id: a for a in assign([drone], [_target()])}
    assert by_id["d1"].action == "return_home"
    rover = _rover(battery=30, lat=C_LAT)
    by_id = {a.robot_id: a for a in assign([rover], [_target()])}
    assert by_id["r1"].action == "shepherd"


def test_grounded_drone_goes_home_and_takes_no_job():
    drone = _drone(status="grounded_weather")
    by_id = {a.robot_id: a for a in assign([drone], [_target()])}
    assert by_id["d1"].action == "return_home"


def test_drones_are_not_placed_on_the_ground_ring():
    drone = _drone()
    rover = _rover()
    assignments = assign([drone, rover], [])
    stations = [(C_LAT + 0.001, C_LON), (C_LAT - 0.001, C_LON)]
    result = {a.robot_id: a for a in assign_stations(assignments, [drone, rover], stations)}
    assert result["r1"].action == "formation"
    assert result["d1"].action == "patrol"


def test_rover_behaviour_unchanged_without_drones():
    rovers = [_rover("r1", lat=C_LAT), _rover("r2", lat=C_LAT + 0.02)]
    by_id = {a.robot_id: a for a in assign(rovers, [_target()])}
    assert by_id["r1"].action == "shepherd"
    assert by_id["r2"].action == "patrol"
    assert by_id["r1"].is_drone is False


def test_drone_commands_use_drone_vocabulary():
    bridge = CommandBridge()
    drone = _drone()
    work = assign([drone], [_target()])[0]
    payload = bridge.build_command(work)
    assert payload["cmd"] == "deter"
    assert payload["mode"] == "deter_only"
    assert payload["target"]["alt_m"] > 0

    home = assign([_drone(battery=10)], [])[0]
    assert bridge.build_command(home)["cmd"] == "land_dock"


def test_rover_commands_have_no_drone_fields():
    bridge = CommandBridge()
    work = assign([_rover(lat=C_LAT)], [_target()])[0]
    payload = bridge.build_command(work)
    assert payload["cmd"] == "shepherd"
    assert "mode" not in payload
    assert "alt_m" not in payload["target"]


def test_camera_robot_on_a_job_gets_a_record_command():
    bridge = CommandBridge()
    rover = _rover(lat=C_LAT)
    rover.camera = "360"
    work = assign([rover], [_target()])[0]
    rec = bridge.build_record_command(work)
    assert rec is not None
    assert rec["cmd"] == "record"
    assert rec["animal_id"] == "a1"
    assert rec["duration_s"] > 0


def test_no_record_without_camera_or_without_a_job():
    bridge = CommandBridge()
    no_cam = assign([_rover(lat=C_LAT)], [_target()])[0]
    assert bridge.build_record_command(no_cam) is None
    cam = _rover(lat=C_LAT)
    cam.camera = "360"
    patrol = assign([cam], [])[0]
    assert bridge.build_record_command(patrol) is None


def test_drone_with_camera_records_its_deter_job():
    drone = _drone()
    drone.camera = "down"
    work = assign([drone], [_target()])[0]
    assert CommandBridge().build_record_command(work)["cmd"] == "record"
