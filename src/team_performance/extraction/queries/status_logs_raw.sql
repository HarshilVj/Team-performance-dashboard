WITH base_actions AS (
    SELECT DISTINCT
        soa.trip_id,
        soa.aduserid,
        soa.action_time
    FROM state_operations_audits soa
    WHERE soa.action_time >= :start_time
      AND soa.action_time < :end_time
      AND soa.trip_id IS NOT NULL
      AND soa.action_type = 4
)
SELECT
    vtsl.trip_id,
    vtsl.aduserid,
    vtsl.addtime,
    vtsl.status
FROM vehicle_trip_statuses_logs vtsl
INNER JOIN base_actions ba
    ON ba.trip_id = vtsl.trip_id
   AND ba.aduserid = vtsl.aduserid
   AND ba.action_time = vtsl.addtime;

