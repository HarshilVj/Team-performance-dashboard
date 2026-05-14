WITH base_trips AS (
    SELECT DISTINCT soa.trip_id
    FROM state_operations_audits soa
    WHERE soa.action_time >= :start_time
      AND soa.action_time < :end_time
      AND soa.trip_id IS NOT NULL
)
SELECT DISTINCT
    lr.vehicle_trip_id,
    TRUE AS is_sow
FROM lorry_receipts lr
INNER JOIN base_trips bt
    ON bt.trip_id = lr.vehicle_trip_id
WHERE lr.is_wh = TRUE;

