"""
SQLAlchemy ORM models matching the database schema.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Organisation(Base):
    __tablename__ = "organisations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    plan = Column(String(50), nullable=False, default="basic")
    max_devices = Column(Integer, nullable=False, default=50)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farms = relationship("Farm", back_populates="organisation")
    users = relationship("User", back_populates="organisation")


class Farm(Base):
    __tablename__ = "farms"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organisation_id = Column(UUID(as_uuid=True), ForeignKey("organisations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    timezone = Column(String(50), nullable=False, default="Africa/Johannesburg")
    # Location details (migration 004)
    province = Column(String(100))
    district = Column(String(255))
    plot_number = Column(String(50))
    address = Column(Text)
    latitude = Column(Float)
    longitude = Column(Float)
    area_hectares = Column(Float)
    contact_name = Column(String(255))
    contact_phone = Column(String(50))
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    organisation = relationship("Organisation", back_populates="farms")
    animals = relationship("Animal", back_populates="farm")
    devices = relationship("Device", back_populates="farm")
    geofences = relationship("Geofence", back_populates="farm")
    alerts = relationship("Alert", back_populates="farm")
    user_assignments = relationship("UserFarmAssignment", back_populates="farm")


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organisation_id = Column(UUID(as_uuid=True), ForeignKey("organisations.id"), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="viewer")  # admin, farm_owner, herdsman, viewer
    active = Column(Boolean, nullable=False, default=True)
    last_login = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    organisation = relationship("Organisation", back_populates="users")
    farm_assignments = relationship("UserFarmAssignment", back_populates="user", foreign_keys="UserFarmAssignment.user_id")


class UserFarmAssignment(Base):
    """Links a user to a specific farm with a scoped role.
    Admin users bypass this table — they have access to all farms in their org.
    """
    __tablename__ = "user_farm_assignments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    role_at_farm = Column(String(50), nullable=False)  # farm_owner, herdsman, viewer
    assigned_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    assigned_at = Column(DateTime(timezone=True), default=func.now())
    revoked_at = Column(DateTime(timezone=True))  # NULL = active

    user = relationship("User", back_populates="farm_assignments", foreign_keys=[user_id])
    farm = relationship("Farm", back_populates="user_assignments")
    assigner = relationship("User", foreign_keys=[assigned_by], uselist=False)

    __table_args__ = (
        Index("idx_user_farm_assign_active", user_id, farm_id, postgresql_where=(revoked_at.is_(None))),
    )


class Device(Base):
    __tablename__ = "devices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    serial_number = Column(String(100), unique=True, nullable=False)
    device_type = Column(String(50), nullable=False)
    firmware_version = Column(String(50))
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id"))
    animal_id = Column(UUID(as_uuid=True), ForeignKey("animals.id"))
    status = Column(String(50), nullable=False, default="inactive")
    last_seen = Column(DateTime(timezone=True))
    battery_level = Column(Integer)
    config = Column(JSONB, nullable=False, default=dict)
    activated_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm", back_populates="devices")
    animal = relationship("Animal", foreign_keys=[animal_id], uselist=False)


class Animal(Base):
    __tablename__ = "animals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id"), nullable=False)
    device_id = Column(UUID(as_uuid=True), ForeignKey("devices.id"))
    name = Column(String(255), nullable=False)
    tag_id = Column(String(100), nullable=False)
    species = Column(String(50), nullable=False, default="cattle")
    breed = Column(String(100))
    date_of_birth = Column(Date)
    notes = Column(Text)
    # Inventory fields (migration 003)
    gender = Column(String(10))  # 'male' or 'female'
    photo_url = Column(Text)
    description = Column(Text)
    colour = Column(String(100))
    weight_kg = Column(Float)
    status = Column(String(20), nullable=False, default="active")  # active/sold/deceased/transferred
    mother_id = Column(UUID(as_uuid=True), ForeignKey("animals.id"))
    father_id = Column(UUID(as_uuid=True), ForeignKey("animals.id"))
    acquired_date = Column(Date)
    removed_date = Column(Date)
    removal_reason = Column(Text)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm", back_populates="animals")
    device = relationship("Device", foreign_keys=[device_id], uselist=False)
    mother = relationship("Animal", foreign_keys=[mother_id], remote_side="Animal.id", uselist=False)
    father = relationship("Animal", foreign_keys=[father_id], remote_side="Animal.id", uselist=False)


class Geofence(Base):
    __tablename__ = "geofences"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id"), nullable=False)
    name = Column(String(255), nullable=False)
    fence_type = Column(String(50), nullable=False, default="inclusion")
    active = Column(Boolean, nullable=False, default=True)
    alert_on_breach = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm", back_populates="geofences")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id"), nullable=False)
    device_id = Column(UUID(as_uuid=True), ForeignKey("devices.id"))
    animal_id = Column(UUID(as_uuid=True), ForeignKey("animals.id"))
    geofence_id = Column(UUID(as_uuid=True), ForeignKey("geofences.id"))
    alert_type = Column(String(50), nullable=False)
    severity = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    message = Column(Text)
    metadata_ = Column("metadata", JSONB, nullable=False, default=dict)
    acknowledged_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    acknowledged_at = Column(DateTime(timezone=True))
    resolved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    resolved_at = Column(DateTime(timezone=True))
    resolution_notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=func.now())

    farm = relationship("Farm", back_populates="alerts")


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)

    # Channel toggles
    push_enabled = Column(Boolean, nullable=False, default=True)
    email_enabled = Column(Boolean, nullable=False, default=True)
    sms_enabled = Column(Boolean, nullable=False, default=False)
    webhook_enabled = Column(Boolean, nullable=False, default=False)

    # Severity filter
    min_severity = Column(String(20), nullable=False, default="medium")

    # Quiet hours
    quiet_start = Column(String(5))  # HH:MM
    quiet_end = Column(String(5))    # HH:MM

    # Contact overrides
    sms_phone = Column(String(20))
    webhook_url = Column(Text)

    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())


# ─── Herdsman Gateway Models (Migration 007) ─────────────────────────────────


class GatewayDevice(Base):
    """Gateway device carried by a herdsman — collects BLE pings from ear tags."""
    __tablename__ = "gateway_devices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    serial_number = Column(String(100), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    device_type = Column(String(50), nullable=False, default="phone")
    herdsman_name = Column(String(255))
    herdsman_phone = Column(String(50))
    status = Column(String(50), nullable=False, default="active")
    firmware_version = Column(String(50))
    last_seen = Column(DateTime(timezone=True))
    last_latitude = Column(Float)
    last_longitude = Column(Float)
    last_battery_pct = Column(Integer)
    ble_scan_interval_ms = Column(Integer, nullable=False, default=5000)
    report_interval_sec = Column(Integer, nullable=False, default=30)
    max_ble_range_m = Column(Integer, nullable=False, default=100)
    config = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm")
    sessions = relationship("HerdsmanSession", back_populates="gateway")


class BleEarTag(Base):
    """Passive BLE beacon attached to cattle — cheap, long battery, no GPS."""
    __tablename__ = "ble_ear_tags"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    animal_id = Column(UUID(as_uuid=True), ForeignKey("animals.id", ondelete="SET NULL"))
    mac_address = Column(String(17), unique=True, nullable=False)
    tag_name = Column(String(100))
    manufacturer = Column(String(100))
    battery_type = Column(String(50), default="CR2032")
    estimated_battery_months = Column(Integer, default=36)
    installed_date = Column(Date)
    status = Column(String(50), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm")
    animal = relationship("Animal")


class BleSighting(Base):
    """Single BLE advertisement received by a gateway — stored as time-series."""
    __tablename__ = "ble_sightings"

    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    gateway_id = Column(UUID(as_uuid=True), ForeignKey("gateway_devices.id", ondelete="CASCADE"), primary_key=True, nullable=False)
    ble_tag_id = Column(UUID(as_uuid=True), ForeignKey("ble_ear_tags.id", ondelete="SET NULL"))
    mac_address = Column(String(17), nullable=False)
    animal_id = Column(UUID(as_uuid=True), ForeignKey("animals.id", ondelete="SET NULL"))
    rssi = Column(Integer, nullable=False)
    estimated_distance_m = Column(Float)
    gateway_latitude = Column(Float, nullable=False)
    gateway_longitude = Column(Float, nullable=False)
    gateway_altitude = Column(Float)
    gateway_speed = Column(Float)
    gateway_battery_pct = Column(Integer)
    estimated_latitude = Column(Float)
    estimated_longitude = Column(Float)


class HerdsmanSession(Base):
    """Tracks a herdsman patrol shift — start/end, animals seen, distance."""
    __tablename__ = "herdsman_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    gateway_id = Column(UUID(as_uuid=True), ForeignKey("gateway_devices.id", ondelete="CASCADE"), nullable=False)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    herdsman_name = Column(String(255))
    started_at = Column(DateTime(timezone=True), default=func.now())
    ended_at = Column(DateTime(timezone=True))
    start_latitude = Column(Float)
    start_longitude = Column(Float)
    end_latitude = Column(Float)
    end_longitude = Column(Float)
    animals_seen = Column(Integer, default=0)
    total_sightings = Column(Integer, default=0)
    distance_walked_m = Column(Float)
    notes = Column(Text)
    status = Column(String(20), nullable=False, default="active")

    gateway = relationship("GatewayDevice", back_populates="sessions")
    farm = relationship("Farm")


# ─── Beam Sensor Perimeter Models (Migration 012) ────────────────────────────


class BeamSensor(Base):
    """Fixed perimeter break-beam sensor guarding one crossing line (gate/gap).

    Unlike collars/ear tags this is NOT attached to an animal — like a gateway
    it is a fixed-location device. It detects a line-crossing event rather than
    polygon containment, complementing the virtual geofence.
    """
    __tablename__ = "beam_sensors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    geofence_id = Column(UUID(as_uuid=True), ForeignKey("geofences.id", ondelete="SET NULL"))
    serial_number = Column(String(100), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    beam_type = Column(String(50), nullable=False, default="infrared")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    span_start_latitude = Column(Float)
    span_start_longitude = Column(Float)
    span_end_latitude = Column(Float)
    span_end_longitude = Column(Float)
    orientation_deg = Column(Float)
    span_length_m = Column(Float)
    breach_severity = Column(String(20), nullable=False, default="high")
    alert_on_crossing = Column(Boolean, nullable=False, default=True)
    status = Column(String(50), nullable=False, default="active")
    firmware_version = Column(String(50))
    last_seen = Column(DateTime(timezone=True))
    last_battery_pct = Column(Integer)
    config = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm")
    geofence = relationship("Geofence")


class BeamCrossing(Base):
    """A single crossing event detected by a beam sensor — stored as time-series.

    The beam usually cannot identify which animal crossed, so animal_id is
    nullable and only set when a crossing is later attributed to a nearby
    GPS/BLE position.
    """
    __tablename__ = "beam_crossings"

    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    beam_sensor_id = Column(UUID(as_uuid=True), ForeignKey("beam_sensors.id", ondelete="CASCADE"), primary_key=True, nullable=False)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    direction = Column(String(10), nullable=False, default="unknown")
    confidence = Column(Float)
    animal_id = Column(UUID(as_uuid=True), ForeignKey("animals.id", ondelete="SET NULL"))
    beam_battery_pct = Column(Integer)
    metadata_ = Column("metadata", JSONB, nullable=False, default=dict)


class HerdingRobot(Base):
    """An autonomous herding robot — a mobile, non-animal device.

    A small fleet (typically 4 per farm) keeps cattle inside their boundary by
    driving to a straying animal and nudging it back with presence and sound
    (non-contact), the way a human herdsman would. Body-agnostic: the model may
    be humanoid, wheeled, quadruped or a drone — the orchestrator only needs mobility,
    presence, and a speaker.
    """
    __tablename__ = "herding_robots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    serial_number = Column(String(100), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    model = Column(String(50), nullable=False, default="wheeled")
    status = Column(String(50), nullable=False, default="offline")
    last_latitude = Column(Float)
    last_longitude = Column(Float)
    heading_deg = Column(Float)
    battery_pct = Column(Integer)
    # use_alter=True: herding_robots <-> herding_jobs form an intentional FK cycle
    # (a robot points at its current job; a job points at its robot). This mirrors
    # migration 013, which adds this constraint after both tables exist.
    current_job_id = Column(UUID(as_uuid=True), ForeignKey("herding_jobs.id", ondelete="SET NULL", use_alter=True, name="fk_herding_robots_current_job"))
    home_latitude = Column(Float)
    home_longitude = Column(Float)
    max_speed_mps = Column(Float, nullable=False, default=2.0)
    capabilities = Column(JSONB, nullable=False, default=dict)
    firmware_version = Column(String(50))
    last_seen = Column(DateTime(timezone=True))
    config = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    farm = relationship("Farm")


class HerdingJob(Base):
    """A unit of herding work the orchestrator created and assigned to a robot."""
    __tablename__ = "herding_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    robot_id = Column(UUID(as_uuid=True), ForeignKey("herding_robots.id", ondelete="SET NULL"))
    job_type = Column(String(30), nullable=False, default="intercept")
    target_animal_id = Column(UUID(as_uuid=True), ForeignKey("animals.id", ondelete="SET NULL"))
    target_latitude = Column(Float)
    target_longitude = Column(Float)
    priority = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="pending")
    reason = Column(String(255))
    metadata_ = Column("metadata", JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=func.now())
    assigned_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))


class RobotTelemetry(Base):
    """High-frequency robot pose/state sample — stored as time-series."""
    __tablename__ = "robot_telemetry"

    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    robot_id = Column(UUID(as_uuid=True), ForeignKey("herding_robots.id", ondelete="CASCADE"), primary_key=True, nullable=False)
    farm_id = Column(UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    latitude = Column(Float)
    longitude = Column(Float)
    heading_deg = Column(Float)
    speed_mps = Column(Float)
    battery_pct = Column(Integer)
    state = Column(String(50))
    job_id = Column(UUID(as_uuid=True), ForeignKey("herding_jobs.id", ondelete="SET NULL"))
    metadata_ = Column("metadata", JSONB, nullable=False, default=dict)
