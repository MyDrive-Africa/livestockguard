"""Robot command emitter — publishes herding commands to robots over MQTT.

The orchestrator gives robots *intent* (go here, shepherd this animal). The robot
(or the robot simulator) subscribes to ``lg/robot/{serial}/cmd``, decides how to
execute safely, and streams telemetry/acks back. Telemetry ingest is handled by
the mqtt_writer service, not here.

Commands are versioned JSON with a TTL so a robot discards stale orders if it was
briefly offline.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

from app import config
from app.assigner import Assignment

logger = logging.getLogger("herding_orchestrator.commands")

# Map an assigner action to the wire ``cmd`` value the robot understands.
_ACTION_TO_CMD = {
    "shepherd": "shepherd",
    "intercept": "move_to",
    "formation": "move_to",   # hold a station on the ring around the herd
    "patrol": "patrol",
    "return_home": "return_home",
    "stop": "stop",
}


# Drone-specific overrides. A drone cannot push cattle, so a shepherd job becomes
# a sound-and-presence "deter", and going home means landing on its dock.
_DRONE_ACTION_TO_CMD = {
    "shepherd": "deter",
    "intercept": "deter",
    "return_home": "land_dock",
}


class CommandBridge:
    """Thin wrapper over a paho MQTT client for publishing robot commands."""

    def __init__(self, host: str | None = None, port: int | None = None):
        self._host = host or config.MQTT_HOST
        self._port = port or config.MQTT_PORT
        self._client = mqtt.Client(client_id="herding_orchestrator")
        self._connected = False

    def connect(self) -> None:
        """Connect to the broker and start the network loop in a background thread."""
        try:
            self._client.connect(self._host, self._port, keepalive=30)
            self._client.loop_start()
            self._connected = True
            logger.info("Command bridge connected to MQTT %s:%s", self._host, self._port)
        except Exception as exc:  # noqa: BLE001 — log and degrade gracefully
            logger.error("MQTT connect failed (%s); commands will be dropped", exc)
            self._connected = False

    def disconnect(self) -> None:
        """Stop the network loop and disconnect."""
        try:
            self._client.loop_stop()
            self._client.disconnect()
        finally:
            self._connected = False

    def build_command(self, assignment: Assignment) -> dict:
        """Serialise an Assignment into a robot command payload."""
        cmd = _ACTION_TO_CMD.get(assignment.action, "patrol")
        if assignment.is_drone:
            cmd = _DRONE_ACTION_TO_CMD.get(assignment.action, cmd)
        payload: dict = {
            "v": 1,
            "cmd": cmd,
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "ttl_sec": config.COMMAND_TTL_SEC,
        }
        target = assignment.target
        if target is not None:
            payload["target"] = {"lat": target.intercept_lat, "lon": target.intercept_lon}
            payload["animal_id"] = target.animal_id
            payload["job_type"] = target.job_type
            # Presence + sound: escalate the deterrent for a breach vs a gentle nudge.
            payload["deterrent"] = "audio_high" if target.job_type == "shepherd" else "audio_low"
        elif assignment.station is not None:
            # Surround formation: quiet presence, no deterrent sound.
            payload["target"] = {"lat": assignment.station[0], "lon": assignment.station[1]}
            payload["job_type"] = "formation"
        if assignment.is_drone and "target" in payload:
            payload["target"]["alt_m"] = config.DRONE_ALT_M
        if assignment.deter_only:
            payload["mode"] = "deter_only"
        return payload

    def build_record_command(self, assignment: Assignment) -> dict | None:
        """A ``record`` command for a camera-equipped robot working a herding job.

        Returned only for jobs with a target (breach or approach), so a robot that
        is patrolling or holding a station does not film. The robot ignores a
        ``record`` while it is already recording, so repeating it each pass is safe.
        """
        if not assignment.record or assignment.target is None:
            return None
        return {
            "v": 1,
            "cmd": "record",
            "animal_id": assignment.target.animal_id,
            "reason": assignment.target.job_type,
            "duration_s": config.RECORD_CLIP_SEC,
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "ttl_sec": config.COMMAND_TTL_SEC,
        }

    def send(self, assignment: Assignment) -> dict:
        """Publish the command for one assignment. Returns the payload sent."""
        payload = self.build_command(assignment)
        topic = config.MQTT_CMD_TOPIC.format(serial=assignment.serial)
        body = json.dumps(payload)
        record = self.build_record_command(assignment)
        if self._connected:
            # QoS 2 for stop (safety-critical), QoS 1 otherwise.
            qos = 2 if payload["cmd"] == "stop" else 1
            self._client.publish(topic, body, qos=qos)
            logger.info("-> %s %s", topic, payload["cmd"])
        else:
            logger.warning("MQTT down; would send %s %s", topic, payload["cmd"])
        if record is not None and self._connected:
            self._client.publish(topic, json.dumps(record), qos=1)
        return payload

    def send_all(self, assignments: list[Assignment]) -> None:
        """Publish commands for every assignment in a planning pass."""
        for a in assignments:
            self.send(a)
