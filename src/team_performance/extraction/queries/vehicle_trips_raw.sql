WITH base_trips AS (
    SELECT DISTINCT soa.trip_id
    FROM state_operations_audits soa
    WHERE soa.action_time >= :start_time
      AND soa.action_time < :end_time
      AND soa.trip_id IS NOT NULL
)
SELECT vt.id
FROM vehicle_trips vt
INNER JOIN base_trips bt
    ON bt.trip_id = vt.id;

