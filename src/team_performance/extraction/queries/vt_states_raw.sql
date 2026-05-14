WITH base_trips AS (
    SELECT DISTINCT soa.trip_id
    FROM state_operations_audits soa
    WHERE soa.action_time >= :start_time
      AND soa.action_time < :end_time
      AND soa.trip_id IS NOT NULL
)
SELECT DISTINCT
    vs.vehicle_trip_id,
    TRUE AS has_vehicle_state
FROM vt_states vs
INNER JOIN base_trips bt
    ON bt.trip_id = vs.vehicle_trip_id
WHERE vs.vehicle_state_id IS NOT NULL;

