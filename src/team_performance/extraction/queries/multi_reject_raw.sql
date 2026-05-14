SELECT
    soa.aduserid,
    soa.action_time,
    soa.action_type
FROM state_operations_audits soa
WHERE soa.action_time >= :start_time
  AND soa.action_time < :end_time
  AND soa.action_type = 8;

