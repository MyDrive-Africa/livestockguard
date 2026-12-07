-- LivestockGuard Migration 014
-- Description: Drone herdsman (lean)
--
-- Lets the herding robot fleet include drones. A drone is just another body type
-- behind the same robot contract (see docs/DRONE_HERDSMAN_SPEC.md): it senses,
-- deters with sound and presence, and films, but it cannot push or block cattle.
--
-- Deliberately minimal to keep cost down:
--   - no docks table: a drone's dock is its home_latitude / home_longitude
--   - no media table yet: event clips come later, once there is funding
--   - altitude and wind ride in robot_telemetry.metadata (JSONB), no new columns
--   - capabilities (JSONB, already present) carry the drone flags
--
-- Safe to re-run.
-- ============================================================================

-- Allow 'drone' as a robot body type.
ALTER TABLE herding_robots DROP CONSTRAINT IF EXISTS herding_robots_model_check;
ALTER TABLE herding_robots ADD CONSTRAINT herding_robots_model_check
    CHECK (model IN ('humanoid', 'wheeled', 'quadruped', 'drone'));

-- Flight states are reported through the same `state` field the writer copies to status.
ALTER TABLE herding_robots DROP CONSTRAINT IF EXISTS herding_robots_status_check;
ALTER TABLE herding_robots ADD CONSTRAINT herding_robots_status_check
    CHECK (status IN ('idle', 'patrolling', 'enroute', 'shepherding',
                      'charging', 'fault', 'offline',
                      'docked', 'airborne', 'grounded_weather'));

DO $$ BEGIN
    RAISE NOTICE 'Migration 014 applied: Drone herdsman';
    RAISE NOTICE '  - herding_robots.model allows drone';
    RAISE NOTICE '  - herding_robots.status allows docked, airborne, grounded_weather';
END $$;
