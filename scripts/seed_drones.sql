-- LivestockGuard demo seed: herding drones at Sibanyoni (lean pilot fleet)
--
-- 2 drones docked just inside the 400 m herding boundary (320 m from centre, NE and SW).
-- Run AFTER scripts/seed_robots.sql, which creates the Sibanyoni farm and boundary.
-- Matches the positions tools/simulator/robot_simulator.py computes for --drones 2.
--   NE post: -25.356023, 25.363525   SW post: -25.360089, 25.359025
-- Safe to re-run.
INSERT INTO herding_robots
    (id, farm_id, serial_number, name, model, status,
     last_latitude, last_longitude, home_latitude, home_longitude,
     battery_pct, max_speed_mps, capabilities) VALUES
    ('d20ee000-0000-0000-0000-0000000000a1', 'dddddddd-1111-2222-3333-555555555555',
     'DRONE-SI-01', 'Sky Herder 1', 'drone', 'docked',
     -25.356023, 25.363525, -25.356023, 25.363525, 100, 12.0,
     '{"audio": true, "presence": true, "flight": true, "camera": "down", "ble_scanner": true, "can_push": false}'),
    ('d20ee000-0000-0000-0000-0000000000a2', 'dddddddd-1111-2222-3333-555555555555',
     'DRONE-SI-02', 'Sky Herder 2', 'drone', 'docked',
     -25.360089, 25.359025, -25.360089, 25.359025, 100, 12.0,
     '{"audio": true, "presence": true, "flight": true, "camera": "down", "ble_scanner": true, "can_push": false}')
ON CONFLICT (serial_number) DO NOTHING;

-- Rows seeded before the camera view existed: set the view without touching other flags.
UPDATE herding_robots SET capabilities = capabilities || '{"camera": "down"}'::jsonb
WHERE model = 'drone' AND serial_number IN ('DRONE-SI-01', 'DRONE-SI-02');

DO $$ BEGIN
    RAISE NOTICE 'Drone seed loaded: Sibanyoni DRONE-SI-01..02 (docked, deter-only)';
END $$;
