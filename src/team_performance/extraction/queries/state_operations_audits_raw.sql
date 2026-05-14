SELECT
    soa.id,
    soa.aduserid,
    soa.trip_id,
    soa.action_type,
    soa.action_time
FROM state_operations_audits soa
WHERE soa.action_time >= :start_time
  AND soa.action_time < :end_time
  AND soa.trip_id IS NOT NULL;

