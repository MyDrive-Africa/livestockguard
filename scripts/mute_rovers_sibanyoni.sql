-- Take the Sibanyoni ground robots out of the fleet for a drone-only demo.
-- The orchestrator skips robots in status 'fault'. A rover that later reports
-- telemetry (for example from `make simulate-robots-sibanyoni`) sets its own status again.
UPDATE herding_robots SET status = 'fault', updated_at = NOW()
WHERE serial_number IN ('ROBO-SI-01', 'ROBO-SI-02', 'ROBO-SI-03', 'ROBO-SI-04');
